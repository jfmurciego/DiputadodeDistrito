#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: contraste con el BOE del histórico reagregado de las seis generales (M-A5-12, auditoría 18-12-2026)
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: (1) `fuente_nazioenbehatokia.OFICIALES` cablea los seis CSV del BOE del espejo, cada uno con el sha256 de su ficha; (2) el contraste de una
  provincia (valores escritos a mano) y el control negativo de un CSV alterado o de lo reagregado por encima del BOE; (3) el manifiesto versionado
  de la reagregación ya no dice «sin fuente oficial local» en ningún par y lo que lleva coincide con lo recalculado desde los ficheros versionados;
  (4) la homologación de siglas sigue corroborándose solo con 2019-11 y 2023.
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import contraste_boe_historico as cb  # noqa: E402
import fuente_nazioenbehatokia as fnb  # noqa: E402
import homologacion_siglas as hs  # noqa: E402

MANIFIESTO = ROOT / "datos/resultados/historico/MANIFEST.json"
# BOE de cada resultado oficial (literales de la ficha de cada CSV, motor/configuracion/resultados_oficiales_congreso_*.json)
BOE = {"201111": "BOE-A-2011-19391", "201512": "BOE-A-2016-867", "201606": "BOE-A-2016-7133", "201904": "BOE-A-2019-8070"}


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


class OficialesCableados(unittest.TestCase):
    def test_hay_un_csv_oficial_por_cada_eleccion_del_espejo(self):
        # las seis elecciones del espejo de la fuente nazioenbehatokia, como literal: el estado vivo de motor/orchestracion no se lee aquí (M-A7-03)
        self.assertEqual(set(fnb.OFICIALES), {"201111", "201512", "201606", "201904", "201911", "202307"})

    def test_cada_csv_es_el_de_su_ficha_con_fuente_y_sha256(self):
        for clave, rel in fnb.OFICIALES.items():
            with self.subTest(clave=clave):
                csv_p = ROOT / rel
                ficha = json.loads(csv_p.with_suffix(".json").read_text(encoding="utf-8"))
                self.assertEqual(_sha(csv_p), ficha["sha256_csv"])
                self.assertTrue(ficha["url"].startswith("https://www.boe.es/"))
                if clave in BOE:
                    self.assertEqual(ficha["boe"], BOE[clave])

    def test_un_csv_alterado_no_se_lee(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            rel = Path(fnb.OFICIALES["201111"])
            (raiz / rel).parent.mkdir(parents=True)
            (raiz / rel).write_bytes((ROOT / rel).read_bytes() + b"01,Alava,3,X,1,0\n")
            (raiz / rel).with_suffix(".json").write_bytes((ROOT / rel).with_suffix(".json").read_bytes())
            with self.assertRaises(ValueError) as cm:
                cb.leer_oficial(raiz, "201111")
            self.assertIn("CSV_BOE_SHA256_DISTINTO", str(cm.exception))

    def test_la_homologacion_sigue_corroborandose_solo_con_2019_11_y_2023(self):
        self.assertEqual(sorted(hs.leer_interior()), ["201911", "202307"])
        self.assertEqual(hs.comprobar(), [])


class ContrasteDeUnaProvincia(unittest.TestCase):
    def test_bloque_con_valores_a_mano(self):
        # PP: (100-90)/100 = 0,1; PSOE: 0; oficial comparado 200 frente a 190: 0,05; PSC no está en el espejo
        b = cb.bloque_oficial({"PP": 90, "PSOE": 100, "OTRO": 5}, {"PP": 100, "PSOE": 100, "PSC": 7}, 0.10)
        self.assertEqual(b, {"partidos_comparados": 2, "sin_homologar": ["PSC"], "defecto_total": 0.05, "defecto_max_partido": 0.1,
                             "tolerancia": 0.1, "errores": [], "avisos": [], "explicacion": cb.EXPLICACION, "base": "distritos"})

    def test_por_encima_del_boe_es_error_y_por_debajo_de_la_tolerancia_es_aviso(self):
        b = cb.bloque_oficial({"PP": 101, "PSOE": 80}, {"PP": 100, "PSOE": 100}, 0.10)
        self.assertEqual(b["errores"], ["PP: secundaria 101 > oficial 100"])
        self.assertEqual(b["avisos"], ["PSOE: defecto 20.0%"])

    def test_coincide_con_el_bloque_que_escribe_la_reagregacion(self):
        try:
            import reagregacion_historico as rh
        except ImportError:  # pragma: no cover
            self.skipTest("sin shapely")
        votos = {"h1": {"censo": 20, "votantes": 15, "votos_candidaturas": 100, "votos": {"PP": 60, "PSOE": 40}},
                 "h2": {"censo": 20, "votantes": 15, "votos_candidaturas": 50, "votos": {"PP": 30, "PSOE": 20}}}
        res = {"distritos": {"0": {"votos": {"PP": 90.0, "PSOE": 60.0}}}, "perdido": {}}
        red = {"0": {"votos": {"PP": 90, "PSOE": 60}}}
        oficial = {"PP": 95, "PSOE": 60, "PSC": 3}
        esperado = rh.cuadre(votos, res, red, oficial, 0.10)["oficial"]
        obtenido = cb.bloque_oficial({"PP": 90, "PSOE": 60}, oficial, 0.10)
        self.assertEqual({k: v for k, v in obtenido.items() if k != "base"}, esperado)


class ManifiestoSintetico(unittest.TestCase):
    def _raiz(self, t: str, reagregado: dict[str, int], clave: str = "201111", oficial_sha_ok: bool = True) -> Path:
        raiz = Path(t)
        rel = Path(fnb.OFICIALES["201111"])
        (raiz / rel).parent.mkdir(parents=True)
        cuerpo = "codigo,provincia,escanos_circunscripcion,partido,votos,escanos\n01,Alava,3,PP,100,1\n01,Alava,3,PSOE,50,1\n02,Albacete,4,PP,9,1\n"
        (raiz / rel).write_text(cuerpo, encoding="utf-8")
        ficha = {"boe": "BOE-A-0000-0", "sha256_csv": hashlib.sha256(cuerpo.encode()).hexdigest() if oficial_sha_ok else "0" * 64}
        (raiz / rel).with_suffix(".json").write_text(json.dumps(ficha), encoding="utf-8")
        carpeta = raiz / "datos/resultados/historico" / clave
        carpeta.mkdir(parents=True)
        with open(carpeta / "t1_partidos.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["distrito", "partido", "votos", "porcentaje"])
            for p, n in reagregado.items():
                w.writerow(["0", p, n, 0.0])
        cuadre = {clave: {"dif_max_partido": 0, "distritos": 1, "oficial": "sin fuente oficial local: AVISO", "ok": True,
                          "votos_distritos": sum(reagregado.values()), "votos_espejo": sum(reagregado.values()), "votos_perdidos": 0}}
        man = {"peso": "poblacion (D-13)", "schema": "ddd.reagregacion-historico/1.0", "tolerancia_cuadre": 0.1,
               "territorios": {"t1": {"provincia": "01", "cuadre": cuadre}}}
        (raiz / cb.MANIFIESTO).parent.mkdir(parents=True, exist_ok=True)
        (raiz / cb.MANIFIESTO).write_text(json.dumps(man, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        return raiz

    def test_el_aviso_pasa_a_contraste_real_y_comprobar_lo_acepta(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = self._raiz(t, {"PP": 98, "PSOE": 50})
            self.assertTrue(any("conserva el aviso" in e for e in cb.comprobar(raiz)))  # antes de escribir
            self.assertEqual(cb.main(["escribir", "--raiz", str(raiz)]), 0)
            man = json.loads((raiz / cb.MANIFIESTO).read_text(encoding="utf-8"))
            par = man["territorios"]["t1"]["cuadre"]["201111"]
            self.assertEqual(par["oficial"], {"partidos_comparados": 2, "sin_homologar": [], "defecto_total": round(2 / 150, 5),
                                              "defecto_max_partido": 0.02, "tolerancia": 0.1, "errores": [], "avisos": [],
                                              "explicacion": cb.EXPLICACION, "base": "distritos"})
            self.assertTrue(par["ok"])
            self.assertNotIn("sin fuente oficial local", (raiz / cb.MANIFIESTO).read_text(encoding="utf-8"))
            self.assertEqual(cb.comprobar(raiz), [])

    def test_lo_reagregado_por_encima_del_boe_falla_y_marca_el_par(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = self._raiz(t, {"PP": 101, "PSOE": 50})
            self.assertEqual(cb.main(["escribir", "--raiz", str(raiz)]), 1)
            par = json.loads((raiz / cb.MANIFIESTO).read_text(encoding="utf-8"))["territorios"]["t1"]["cuadre"]["201111"]
            self.assertEqual(par["oficial"]["errores"], ["PP: secundaria 101 > oficial 100"])
            self.assertFalse(par["ok"])

    def test_un_bloque_distinto_de_lo_recalculado_falla(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = self._raiz(t, {"PP": 98, "PSOE": 50})
            cb.main(["escribir", "--raiz", str(raiz)])
            man = json.loads((raiz / cb.MANIFIESTO).read_text(encoding="utf-8"))
            man["territorios"]["t1"]["cuadre"]["201111"]["oficial"]["defecto_total"] = 0.0
            (raiz / cb.MANIFIESTO).write_text(json.dumps(man, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
            self.assertEqual([e.split(":")[0] for e in cb.comprobar(raiz)], ["t1 201111"])

    def test_csv_con_otro_sha256_que_su_ficha_falla_cerrado(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = self._raiz(t, {"PP": 98, "PSOE": 50}, oficial_sha_ok=False)
            with self.assertRaises(ValueError):
                cb.main(["escribir", "--raiz", str(raiz)])

    def test_una_eleccion_sin_csv_conserva_el_aviso_explicito(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = self._raiz(t, {"PP": 98})
            man = json.loads((raiz / cb.MANIFIESTO).read_text(encoding="utf-8"))
            man["territorios"]["t1"]["cuadre"]["209901"] = {**man["territorios"]["t1"]["cuadre"]["201111"]}
            man["territorios"]["t1"]["cuadre"]["201111"]["oficial"] = "sin fuente oficial local: AVISO"
            (raiz / cb.MANIFIESTO).write_text(json.dumps(man, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
            cb.main(["escribir", "--raiz", str(raiz)])
            cuadre = json.loads((raiz / cb.MANIFIESTO).read_text(encoding="utf-8"))["territorios"]["t1"]["cuadre"]
            self.assertEqual(cuadre["209901"]["oficial"], "sin fuente oficial local: AVISO")
            self.assertIsInstance(cuadre["201111"]["oficial"], dict)


class ManifiestoVersionado(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texto = MANIFIESTO.read_text(encoding="utf-8")
        cls.man = json.loads(cls.texto)["territorios"]

    def test_ningun_par_dice_sin_fuente_oficial_local(self):
        self.assertNotIn("sin fuente oficial local", self.texto)
        pares = [(t, k, c["oficial"]) for t, e in self.man.items() for k, c in e["cuadre"].items()]
        self.assertEqual(len(pares), len(self.man) * len(fnb.OFICIALES))
        self.assertTrue(all(isinstance(o, dict) for _, _, o in pares))

    def test_todos_los_pares_cuadran_sin_pasar_al_boe_ni_la_tolerancia(self):
        for t, e in self.man.items():
            for k, c in e["cuadre"].items():
                with self.subTest(t=t, eleccion=k):
                    self.assertEqual((c["oficial"]["errores"], c["oficial"]["avisos"], c["ok"]), ([], [], True))
                    self.assertGreaterEqual(c["oficial"]["partidos_comparados"], 1)

    def test_el_manifiesto_coincide_con_lo_recalculado_desde_lo_versionado(self):
        self.assertEqual(cb.comprobar(ROOT), [])

    def test_dos_pares_a_mano_contra_el_boe(self):
        # foto: 2026-12-18 contraste de dos pares del manifiesto vigente con la cuenta hecha a mano sobre el CSV del BOE (sha256 de su ficha)
        # Álava 2011-11 (BOE-A-2011-19391): PP 46034, AMAIUR 32439, UPyD 4662, EAJ-PNV 31931 = 115066 frente a lo reagregado 45948 + 32389 + 4647 + 31877 = 114861
        a = self.man["congreso_alava"]["cuadre"]["201111"]["oficial"]  # t220: no es id (clave del manifiesto histórico)
        self.assertEqual((a["partidos_comparados"], a["sin_homologar"], a["defecto_total"], a["defecto_max_partido"]),
                         (4, ["LA IZQUIERDA PLURAL", "PSOE"], round((115066 - 114861) / 115066, 5), 0.00322))
        # Soria 2019-04 (BOE-A-2019-8070): PP oficial 13887 y reagregado 13833 (por debajo, sin sumar PPSO); 43767 frente a 43618
        s = self.man["congreso_soria"]["cuadre"]["201904"]["oficial"]  # t220: no es id (clave del manifiesto histórico)
        self.assertEqual((s["partidos_comparados"], s["sin_homologar"], s["defecto_total"], s["errores"]),
                         (4, ["PODEMOS-IU-EQUO"], round((43767 - 43618) / 43767, 5), []))


if __name__ == "__main__":
    unittest.main()
