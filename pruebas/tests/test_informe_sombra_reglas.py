#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
TEST: informe «sombra» de divergencias de reglas (Deslinde `evaluar` frente a `validar_ejecucion`)
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Una divergencia por caso escrito a mano
FECHA: 2026-12-18
ESTADO: vigente
CAMBIOS: fichero nuevo (auditoría 18-12, M-A4CERT-11).
MOTIVO: (lo que lee de disco es una carpeta temporal: los datos versionados de `motor/datos/composicion/runs/` los reescriben las campañas y una prueba bloqueante
  que los lea pondría `main` en rojo; esas comprobaciones sobre datos reales están en `test_informe_sombra_reglas_vivo.py`.) la herramienta `motor/herramientas/informe_sombra_reglas.py` afirma qué divergencias de reglas detecta (exención de suelo «primera» frente a
  «todas», `max_mixed`, provincia única por defecto, reglas solo de producción) y marca «sin explicar» las demás; aquí cada afirmación tiene un plan mínimo
  escrito a mano, con veredictos literales (no recalculados con el código que se prueba) y sin ejecutar el motor real.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

from herramientas import informe_sombra_reglas as S
from deslinde.reglas import Criterio

CONTROLES = {c.nombre: c for c in S.casos_de_control()}
COMPAT = "compatibilidad_produccion()"


def fila(r, perfil):
    return [f for f in r["filas"] if f["perfil"] == perfil]


class ControlesEscritosAMano(unittest.TestCase):
    """Cada plan activa UNA divergencia; los veredictos esperados son literales de la tabla de D-44 (`NUCLEO_REGLAS.md`)."""

    def test_exencion_de_particion_primera_frente_a_todas(self):
        # Distrito 1 = secciones de las provincias 02 (exenta, la primera ordenada) y 03 (no exenta), 200 hab. frente a un suelo de 340.
        r = S.comparar(CONTROLES["control-exencion-primera-frente-a-todas"])
        self.assertEqual(("PASS", set()), (r["produccion"].estado, set(r["produccion"].clases)))  # producción: «la primera» basta
        self.assertEqual(("FAIL", {"R-POB-SUELO"}), (r["perfiles"]["Criterio()"].estado, set(r["perfiles"]["Criterio()"].clases)))  # D-44: «todas»
        self.assertEqual("PASS", r["perfiles"][COMPAT].estado)
        self.assertEqual([], fila(r, COMPAT))
        (f,) = fila(r, "Criterio()")
        self.assertEqual(("R-POB-SUELO", "Criterio()"), (f["regla"], f["la_marca"]))
        self.assertIn("exencion_particion=primera", f["causa"])
        self.assertIn("«todas»", f["explicacion"])

    def test_max_mixed_del_contrato_igual_a_2(self):
        # Un municipio de 900 hab. repartido en tres distritos, dos de ellos mixtos: vale con máx. 2 (contrato) y no con 1 fijo.
        r = S.comparar(CONTROLES["control-max-mixed-2"])
        self.assertEqual("PASS", r["produccion"].estado)  # validar_ejecucion 1.4.0 lee el máximo del contrato
        self.assertEqual("PASS", r["perfiles"]["Criterio()"].estado)
        self.assertEqual(("FAIL", {"R-MUN-MIXTOS"}), (r["perfiles"][COMPAT].estado, set(r["perfiles"][COMPAT].clases)))
        self.assertEqual([], fila(r, "Criterio()"))
        (f,) = fila(r, COMPAT)
        self.assertEqual(("R-MUN-MIXTOS", "max_mixtos=contrato"), (f["regla"], f["causa"]))

    def test_provincia_unica_ausente_del_contrato(self):
        # Sin `require_single_province_per_district`: producción 1.4.0 y D-44 fallan cerrado; el perfil de compatibilidad la da por False.
        r = S.comparar(CONTROLES["control-provincia-por-defecto"])
        self.assertEqual(("ERROR", {"ERROR-CONTRATO"}), (r["produccion"].estado, set(r["produccion"].clases)))
        self.assertEqual(("ERROR", {"ERROR-CONTRATO"}), (r["perfiles"]["Criterio()"].estado, set(r["perfiles"]["Criterio()"].clases)))
        self.assertEqual("PASS", r["perfiles"][COMPAT].estado)
        self.assertEqual([], fila(r, "Criterio()"))
        (f,) = fila(r, COMPAT)
        self.assertEqual(("ERROR-CONTRATO", "provincia_defecto=obligatoria"), (f["regla"], f["causa"]))

    def test_baseline_del_contrato_solo_existe_en_produccion(self):
        # Plan válido de 800 hab. frente a un `source_baseline.population_total` de 999: solo producción lo comprueba.
        r = S.comparar(CONTROLES["control-baseline-del-contrato"])
        self.assertEqual(("FAIL", {"SOLO-PRODUCCION:baseline"}), (r["produccion"].estado, set(r["produccion"].clases)))
        self.assertEqual("PASS", r["perfiles"]["Criterio()"].estado)
        self.assertEqual({("Criterio()", "SOLO-PRODUCCION:baseline"), (COMPAT, "SOLO-PRODUCCION:baseline")},
                         {(f["perfil"], f["regla"]) for f in r["filas"]})
        self.assertTrue(all(f["causa"] == "regla solo de producción" and "M-A4CERT-02" in f["explicacion"] for f in r["filas"]))

    def test_mismo_estado_pero_otras_clases(self):
        # Los dos lados FALLAN (el mismo PASS/FAIL) por el suelo del distrito 3 (200 hab. frente a 267) y el perfil de compatibilidad añade una clase
        # (dos distritos mixtos con el máximo fijo en 1): comparar solo el estado no vería nada.
        r = S.comparar(CONTROLES["control-mismo-estado-otras-clases"])
        self.assertEqual(("FAIL", {"R-POB-SUELO"}), (r["produccion"].estado, set(r["produccion"].clases)))
        self.assertEqual(("FAIL", {"R-POB-SUELO"}), (r["perfiles"]["Criterio()"].estado, set(r["perfiles"]["Criterio()"].clases)))
        self.assertEqual(("FAIL", {"R-MUN-MIXTOS", "R-POB-SUELO"}), (r["perfiles"][COMPAT].estado, set(r["perfiles"][COMPAT].clases)))
        self.assertEqual([], fila(r, "Criterio()"))
        (f,) = fila(r, COMPAT)
        self.assertEqual(("R-MUN-MIXTOS", "max_mixtos=contrato"), (f["regla"], f["causa"]))

    def test_un_plan_igual_para_los_dos_lados_no_da_filas(self):
        caso = CONTROLES["control-baseline-del-contrato"]
        caso.cfg["validation"]["source_baseline"]["population_total"] = 800  # el padrón sí casa
        try:
            r = S.comparar(caso)
        finally:
            caso.cfg["validation"]["source_baseline"]["population_total"] = 999
        self.assertEqual(("PASS", []), (r["produccion"].estado, r["filas"]))


class SinExplicar(unittest.TestCase):
    def test_una_discrepancia_que_ninguna_decision_explica_se_marca(self):
        # Producción dice «techo» y Deslinde no: ninguna de las cuatro decisiones D-44 toca el techo → «sin explicar».
        caso = CONTROLES["control-baseline-del-contrato"]
        falso = S.Veredicto("FAIL", frozenset({"R-POB-TECHO"}), ("distritos sobre límite poblacional=1",))
        with mock.patch.object(S, "veredicto_produccion", return_value=falso):
            r = S.comparar(caso)
        self.assertEqual({"R-POB-TECHO"}, {f["regla"] for f in r["filas"]})
        self.assertEqual(["sin explicar", "sin explicar"], [f["causa"] for f in r["filas"]])
        self.assertEqual({"producción"}, {f["la_marca"] for f in r["filas"]})

    def test_un_fallo_de_produccion_sin_clase_nunca_se_oculta(self):
        clases, sin = S.clases_produccion({"failures": ["distritos bajo límite poblacional=2", "algo nuevo del validador"]})
        self.assertEqual(frozenset({"R-POB-SUELO", "SIN-CLASE"}), clases)
        self.assertEqual(("algo nuevo del validador",), sin)


class TraduccionDeFallos(unittest.TestCase):
    def test_los_fallos_de_validar_ejecucion_pasan_a_los_codigos_de_deslinde(self):
        informe = {"failures": ["distritos=3, esperados=2", "distritos bajo límite poblacional=1", "distritos sobre límite poblacional=1",
                                "distritos desconectados en grafo=1", "distritos interprovinciales=1", "provincia 07-C02: distritos=0, esperados=1",
                                "municipios con fragmentación inválida=2", "CLAVE_CONTRATO_AUSENTE: validation.require_graph_contiguity"],
                   "municipality_violations": [{"reasons": ["min=2"]}, {"reasons": ["max=1", "mixtos=2>1"]}]}
        clases, sin = S.clases_produccion(informe)
        self.assertEqual({"R-K", "R-POB-SUELO", "R-POB-TECHO", "R-CONTIG", "R-PROV", "R-CUOTA", "R-MUN-MIN", "R-MUN-MAX", "R-MUN-MIXTOS", "ERROR-CONTRATO"},
                         set(clases))
        self.assertEqual((), sin)

    def test_los_valores_de_los_dos_perfiles_de_criterio(self):
        # El perfil de compatibilidad describe validar_ejecucion 1.3.5: sus cuatro campos son los de la cabecera de `Criterio.compatibilidad_produccion`.
        c = Criterio.compatibilidad_produccion()
        self.assertEqual(("metrica", "fijo_1", "no", "primera"), (c.tolerancia, c.max_mixtos, c.provincia_defecto, c.exencion_particion))
        self.assertEqual(("metrica", "contrato", "obligatoria", "todas"),
                         tuple(getattr(Criterio(), d) for d in S.DECISIONES))


def _sha(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


class TerritorioDeFixture(unittest.TestCase):
    """Territorios inventados (`nac98`, `nac99`, `aut98`) con composición y contrato escritos en una carpeta temporal: la herramienta corre de punta a
    punta sin leer los datos versionados."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory(prefix="sombra_fixture_")
        cls.raiz = Path(cls._tmp.name)
        runs = cls.raiz / "motor/datos/composicion/runs"
        runs.mkdir(parents=True)
        manifiesto, manifiesto_runs = {}, {}
        # nac99: 4 secciones de 200 hab. en dos municipios de la provincia 01, dos distritos de 400: PASS en los tres lados.
        # nac98: dos distritos de 100 y 700 hab. (suelo 340): FALLA igual en los tres lados, sin discrepancia.
        # aut98: contrato con unidades internas: no evaluable.
        planes = {"nac99": [("0100100101", 1, 200), ("0100100102", 1, 200), ("0100200101", 2, 200), ("0100200102", 2, 200)],
                  "nac98": [("0100100101", 1, 100), ("0100200101", 2, 700)],
                  "aut98": [("0100100101", 1, 400), ("0100200101", 2, 400)]}
        for t, secciones in planes.items():
            texto = "seccion,distrito,poblacion\n" + "".join(f"{s},{d},{p}\n" for s, d, p in secciones)
            (runs / f"{t}_7.csv").write_text(texto, encoding="utf-8")
            manifiesto[f"{t}/7"] = {"sha256_csv": _sha(texto)}
            manifiesto_runs[f"runs/{t}_7.csv"] = {"sha256_csv": _sha(texto)}
            cfg = S._contrato_base(province_districts={"01": 2})
            cfg["validation"]["source_baseline"] = {"population_total": sum(p for _, _, p in secciones), "target_section_count": len(secciones)}
            if t == "aut98":
                cfg["partitioning"] = {"enabled": True, "strategy": "connected_internal_units", "partition_unit_field": "M04_PARTITION_UNIT"}
            carpeta = cls.raiz / "motor/territorios" / t / "config"
            carpeta.mkdir(parents=True)
            (carpeta / f"{t}_2025.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
        (cls.raiz / "motor/datos/composicion/MANIFEST.json").write_text(json.dumps({"schema": "x", "runs": manifiesto}), encoding="utf-8")
        (cls.raiz / "motor/datos/composicion/MANIFEST_RUNS.json").write_text(json.dumps({"schema": "x", "ficheros": manifiesto_runs}), encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def cli(self, *args):
        """(código de salida, salida estándar, salida de errores) de `main` sobre la carpeta temporal."""
        fuera, error = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(fuera), contextlib.redirect_stderr(error):
            codigo = S.main(["--raiz", str(self.raiz), *args])
        return codigo, fuera.getvalue(), error.getvalue()

    def test_un_territorio_valido_da_pass_en_los_tres_lados_y_ninguna_fila(self):
        res = S.ejecutar(["nac99"], self.raiz)
        (r,) = res["territorios"]
        self.assertEqual(["PASS", "PASS", "PASS"], [r["produccion"].estado] + [r["perfiles"][n].estado for n in ("Criterio()", COMPAT)])
        self.assertEqual(([], 4, 2, "7"), (r["filas"], r["secciones"], r["k"], r["run_id"]))
        self.assertTrue(r["manifiesto_ok"], "el sha256 de la composición debe constar en MANIFEST.json o MANIFEST_RUNS.json")
        self.assertEqual("nac99", r["territorio"])

    def test_un_plan_que_falla_igual_en_los_tres_lados_no_es_una_divergencia(self):
        res = S.ejecutar(["nac98"], self.raiz)
        (r,) = res["territorios"]
        self.assertEqual("FAIL", r["produccion"].estado)
        self.assertEqual({"R-POB-SUELO"}, set(r["produccion"].clases))
        self.assertEqual([{"R-POB-SUELO"}] * 2, [set(r["perfiles"][n].clases) for n in ("Criterio()", COMPAT)])
        self.assertEqual([], r["filas"])

    def test_territorio_con_unidades_internas_no_es_evaluable_y_dice_por_que(self):
        res = S.ejecutar(["aut98"], self.raiz)
        self.assertEqual([], res["territorios"])
        (n,) = res["no_evaluables"]
        self.assertEqual("aut98", n["territorio"])
        self.assertIn("M04_PARTITION_UNIT", n["motivo"])

    def test_el_manifiesto_con_otro_sha256_se_nota(self):
        with tempfile.TemporaryDirectory() as tmp:
            copia = Path(tmp) / "raiz"
            shutil.copytree(self.raiz, copia)
            (copia / "motor/datos/composicion/runs/nac99_7.csv").write_text("seccion,distrito,poblacion\n0100100101,1,1\n", encoding="utf-8")
            (r,) = S.ejecutar(["nac99"], copia)["territorios"]
        self.assertFalse(r["manifiesto_ok"])

    def test_cli_escribe_el_informe_y_el_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            md, js = Path(tmp) / "i.md", Path(tmp) / "i.json"
            codigo, _, _ = self.cli("--solo", "nac99", "--salida", str(md), "--json", str(js), "--estricto")
            self.assertEqual(0, codigo)
            texto = md.read_text(encoding="utf-8")
            self.assertIn("## 3. Discrepancias por territorio", texto)
            self.assertIn("| nac99 |", texto)
            self.assertIn("la comparación es por CLASE de regla", texto)
            self.assertEqual("nac99", json.loads(js.read_text(encoding="utf-8"))["territorios"][0]["territorio"])

    def test_un_id_sin_composicion_sale_con_2_y_lo_dice(self):
        codigo, fuera, error = self.cli("--solo", "nac97", "--estricto")
        self.assertEqual((2, ""), (codigo, fuera))
        self.assertIn("sin composición versionada para: nac97", error)
        self.assertEqual(2, self.cli("--solo", "nac99,nac97")[0])  # basta uno desconocido, también sin --estricto

    def test_estricto_con_cero_evaluados_no_se_da_por_bien(self):
        codigo, _, error = self.cli("--solo", "aut98", "--estricto")
        self.assertEqual(2, codigo)
        self.assertIn("ningún territorio evaluado", error)
        self.assertEqual(0, self.cli("--solo", "aut98")[0])  # sin --estricto el informe se escribe igual (con el no evaluable en su sección)

    def test_estricto_sale_con_1_si_queda_una_discrepancia_sin_explicar(self):
        falso = S.Veredicto("FAIL", frozenset({"R-POB-TECHO"}), ("distritos sobre límite poblacional=1",))
        with mock.patch.object(S, "veredicto_produccion", return_value=falso):
            self.assertEqual(1, self.cli("--solo", "nac99", "--estricto")[0])
            self.assertEqual(0, self.cli("--solo", "nac99")[0])  # sin --estricto la discrepancia consta en el informe y la salida es 0


class FotoDelInforme(unittest.TestCase):
    """`--comprobar-foto`: un informe cita el sha256 del código que juzgó; si ese código cambia, el informe lo dice."""

    def _informe(self):
        res = {"validar_ejecucion": {"version": "9.9.9", "sha256": S.sha256_de(S.RAIZ / S.CODIGO_CITADO["validar_ejecucion"])},
               "deslinde_modelo": {"version": "9.9.9", "sha256": S.sha256_de(S.RAIZ / S.CODIGO_CITADO["deslinde_modelo"])},
               "deslinde_evaluar": {"version": "9.9.9", "sha256": S.sha256_de(S.RAIZ / S.CODIGO_CITADO["deslinde_evaluar"])},
               "perfiles": {}, "territorios": [], "no_evaluables": [], "controles": [], "resumen_por_opcion": {}}
        return S.render_markdown(res)

    def test_un_informe_recien_hecho_esta_al_dia(self):
        self.assertEqual([], S.comprobar_foto(self._informe()))

    def test_un_sha256_distinto_se_nota_por_fichero(self):
        texto = self._informe()
        for clave in ("validar_ejecucion", "deslinde_evaluar", "deslinde_modelo"):
            sha = S.sha256_de(S.RAIZ / S.CODIGO_CITADO[clave])
            with self.subTest(clave=clave):
                difs = S.comprobar_foto(texto.replace(sha, "0" * 64))
                self.assertEqual(1, len(difs), difs)
                self.assertTrue(difs[0].startswith(S.CODIGO_CITADO[clave] + ": el informe cita 9.9.9 (sha256 000000000000…)"), difs[0])

    def test_un_texto_que_no_es_de_esta_herramienta_no_pasa(self):
        difs = S.comprobar_foto("# otro informe\n")
        self.assertEqual(3, len(difs))
        self.assertTrue(all("no cita su versión y su sha256" in d for d in difs))

    def test_la_linea_de_ordenes(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "i.md"
            ruta.write_text(self._informe(), encoding="utf-8")
            fuera = io.StringIO()
            with contextlib.redirect_stdout(fuera):
                self.assertEqual(0, S.main(["--comprobar-foto", str(ruta)]))
            self.assertIn("informe al día", fuera.getvalue())
            ruta.write_text("nada", encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(1, S.main(["--comprobar-foto", str(ruta)]))


if __name__ == "__main__":
    unittest.main()
