# -*- coding: utf-8 -*-
"""T-781: en 2011-11 `bajar_fuentes.sh` deja el Censo 2011 como donante en `fuentes/seccionados/` y `_donantes` lo devuelve el primero.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-09 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: T-781. Sin red ni ZIP reales: árbol sintético con el script copiado (como T-599), `fuente_r2.py` y `curl` simulados. Valores esperados literales
  (nombre del fichero, sha256 y bytes de T-357/INFORME.md: d0151e0c…883acc, 64.103.930 B).
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import contrato_historico_epoca as che  # noqa: E402
from test_t599_bajar_fuentes_r2 import STUB_CURL, STUB_R2  # noqa: E402

SCRIPT_REL = "archivo/docs/ESTUDIOS/T365_HISTORICO_POR_EPOCA/bajar_fuentes.sh"
SCRIPT = ROOT / SCRIPT_REL
CENSO = "cartografia_censo2011_nacional.zip"
SHA_CENSO_REAL = "d0151e0cc126695933bc30a922c803ab09af03fdfb622238b22f769c7a883acc"  # T-357 INFORME.md, literal
BYTES_CENSO_REAL = 64103930
ANIOS = (2012, 2015, 2016, 2019, 2020, 2021, 2022)
VOTOS = "data/201111/sekzioa/22.json"

STUB_TABLA = """#!/usr/bin/env python3
import sys
from pathlib import Path
a = sys.argv
Path(a[a.index("--salida") + 1], "poblacion_seccion_2011-11.csv").write_bytes(b"tabla")
"""


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


CONTENIDO = {CENSO: b"censo-2011-sintetico", "30832.csv": b"atlas", "indicadores_seccion_censal_csv.zip": b"censo-indicadores",
             "29005.csv": b"padron", "1mun00.csv": b"total-municipal", "22.json": b"votos", **{f"seccionado_{y}.zip": f"sec{y}".encode() for y in ANIOS}}


class BajarFuentesDonanteCenso(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        t = Path(self._t.name)
        self.raiz = t / "raiz"
        for d in ("archivo/docs/ESTUDIOS/T365_HISTORICO_POR_EPOCA", "archivo/docs/ESTUDIOS/T357_PADRON_SECCION_2011_2020",
                  "archivo/docs/ESTUDIOS/T364_POBLACION_SECCION_INTERPOLADA", "motor/configuracion/historico_epoca", "motor/herramientas", "motor/orchestracion"):
            (self.raiz / d).mkdir(parents=True)
        shutil.copy(SCRIPT, self.raiz / SCRIPT_REL)
        sumas = "".join(f"{_sha(CONTENIDO[f'seccionado_{y}.zip'])}  1  x/seccionado_{y}.zip\n" for y in ANIOS)
        (self.raiz / "archivo/docs/ESTUDIOS/T357_PADRON_SECCION_2011_2020/SHA256SUMS.txt").write_text(sumas, encoding="utf-8")
        (self.raiz / "archivo/docs/ESTUDIOS/T364_POBLACION_SECCION_INTERPOLADA/SHA256SUMS.txt").write_text("", encoding="utf-8")
        (self.raiz / "motor/orchestracion/fuentes_r2.json").write_text(json.dumps(
            {"fuentes": {"29005.csv": {"sha256": _sha(CONTENIDO["29005.csv"]), "bytes": 6, "origen_url": "https://www.ine.es/x/29005.csv"}}}), encoding="utf-8")
        (self.raiz / "motor/configuracion/historico_epoca/total_municipal_censo_2011.json").write_text(json.dumps(
            {"fuente": {"fichero": "1mun00.csv", "sha256": _sha(CONTENIDO["1mun00.csv"]), "bytes": len(CONTENIDO["1mun00.csv"]), "url": "https://www.ine.es/x/1mun00.csv"},
             "espejo": {"clave": "fuentes/ine/2011/1mun00.csv"}}), encoding="utf-8")
        (self.raiz / "motor/herramientas/fuente_r2.py").write_text(STUB_R2, encoding="utf-8")
        (self.raiz / "motor/herramientas/poblacion_seccion_historica.py").write_text(STUB_TABLA, encoding="utf-8")
        self.bin = t / "bin"
        self.bin.mkdir()
        (self.bin / "curl").write_text(STUB_CURL, encoding="utf-8")
        (self.bin / "curl").chmod(0o755)
        self.r2, self.web = t / "r2", t / "web"
        for d in (self.r2, self.web):
            d.mkdir()
        for n, b in CONTENIDO.items():
            (self.r2 / n).write_bytes(b)
            (self.web / n).write_bytes(b)
        (self.r2 / "nazioenbehatokia" / VOTOS).parent.mkdir(parents=True)
        (self.r2 / "nazioenbehatokia" / VOTOS).write_bytes(CONTENIDO["22.json"])
        self.log = t / "log.txt"
        self.log.write_text("", encoding="utf-8")
        self.contrato(con_censo=True)

    def contrato(self, con_censo: bool, anio_donantes=(2015, 2016)):
        donantes = [{"anio": y, "fichero": f"seccionado_{y}.zip", "sha256": _sha(CONTENIDO[f"seccionado_{y}.zip"]), "origen_url": f"https://www.ine.es/x/seccionado_{y}.zip"}
                    for y in anio_donantes]
        if con_censo:
            donantes.insert(0, {"anio": 2011, "fichero": CENSO, "sha256": _sha(CONTENIDO[CENSO]), "origen_url": f"https://www.ine.es/censos2011_datos/{CENSO}"})
        c = {"seccionado": {"origen_url": "https://www.ine.es/prodyser/cartografia/seccionado_2012.zip", "fichero": "seccionado_2012.zip",
                            "sha256": _sha(CONTENIDO["seccionado_2012.zip"]), "donantes": donantes},
             "provincias": {"22": {"votos": {"ruta": VOTOS, "sha256": _sha(CONTENIDO["22.json"])}}},
             "poblacion": {"fuentes": {"30832.csv": _sha(CONTENIDO["30832.csv"]),
                                       "indicadores_seccion_censal_csv.zip": _sha(CONTENIDO["indicadores_seccion_censal_csv.zip"])},
                           "fichero": "poblacion_seccion_2011-11.csv", "sha256": _sha(b"tabla"), "origen": "T-364b (stub)"}}
        (self.raiz / "motor/configuracion/historico_epoca/contrato_2011_11.json").write_text(json.dumps(c), encoding="utf-8")

    def correr(self, **extra_env):
        import os
        env = {**os.environ, "PATH": f"{self.bin}:{os.environ['PATH']}", "STUB_LOG": str(self.log), "STUB_R2_DIR": str(self.r2), "STUB_WEB_DIR": str(self.web), **extra_env}
        r = subprocess.run(["bash", str(self.raiz / SCRIPT_REL), "2011-11", "22", str(self.raiz / "fuentes")], capture_output=True, text=True, env=env)
        return r, self.log.read_text(encoding="utf-8").splitlines()

    # foto: 2026-12-09 copia el script vivo a un árbol sintético; los años y el sha del contrato son del contrato sintético, no un cierre
    def test_el_dir_de_fuentes_incluye_el_censo_2011_con_su_sha_desde_r2(self):
        r, log = self.correr()
        self.assertEqual(r.returncode, 0, r.stderr)
        f = self.raiz / "fuentes/seccionados" / CENSO
        self.assertTrue(f.is_file())
        self.assertEqual(_sha(f.read_bytes()), _sha(CONTENIDO[CENSO]))
        self.assertIn("R2 " + CENSO, log)
        self.assertEqual([l for l in log if l.startswith("CURL")], [])  # ni el INE vivo
        self.assertNotIn("INSEGURO", log)

    def test_control_negativo_sin_donante_censo_en_el_contrato_no_se_pide(self):
        self.contrato(con_censo=False)
        r, log = self.correr()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse((self.raiz / "fuentes/seccionados" / CENSO).exists())
        self.assertNotIn("R2 " + CENSO, log)
        self.assertIn("R2 seccionado_2015.zip", log)  # los demás donantes siguen llegando

    def test_r2_sin_objeto_para_con_aviso_d198_sin_probar_el_ine(self):
        r, log = self.correr(STUB_RC_cartografia_censo2011_nacional_zip="3")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("ERROR D-198: R2 sin " + CENSO, r.stderr)
        self.assertEqual([l for l in log if l.startswith("CURL") and CENSO in l], [])
        self.assertFalse((self.raiz / "fuentes/seccionados" / CENSO).exists())

    def test_objeto_de_r2_con_otro_contenido_que_el_del_contrato_se_rechaza(self):
        (self.r2 / CENSO).write_bytes(b"otro contenido")
        r, _ = self.correr()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("ERROR sha256", r.stderr)

    def test_el_script_real_declara_el_bloque_y_la_version(self):
        texto = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("VERSIÓN: 1.3.8", texto)
        self.assertRegex(texto, r'"\$D/seccionados/\$CENSO" "\$SHA_CENSO" "\$CENSO" solo_r2')
        self.assertNotRegex(texto, r"curl[^\n]*\s(-k|--insecure)\b")


class ContratoRealYDonantes(unittest.TestCase):
    # foto: 2026-12-09 huella y bytes del Censo 2011: fuente inmutable acreditada por T-357 (INFORME.md), no un dato que cambie con un cierre
    def test_el_contrato_2011_11_lista_el_censo_con_su_huella_y_el_indice_la_misma(self):
        c = json.loads((ROOT / "motor/configuracion/historico_epoca/contrato_2011_11.json").read_text(encoding="utf-8"))
        d = next(x for x in c["seccionado"]["donantes"] if x["fichero"] == CENSO)
        self.assertEqual((d["anio"], d["sha256"]), (2011, SHA_CENSO_REAL))
        i = json.loads((ROOT / "motor/orchestracion/fuentes_r2.json").read_text(encoding="utf-8"))["fuentes"][CENSO]
        self.assertEqual((i["sha256"], i["bytes"], i["clave"]), (SHA_CENSO_REAL, BYTES_CENSO_REAL, "fuentes/ine/2011/" + CENSO))

    def _dir(self, con_censo: bool):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        d, raiz = Path(t.name) / "seccionados", Path(t.name) / "raiz"
        d.mkdir()
        for rel in (che.SUMAS_T357, che.SUMAS_T364):
            (raiz / rel).parent.mkdir(parents=True, exist_ok=True)
            (raiz / rel).write_text("", encoding="utf-8")
        nombres = [f"seccionado_{y}.zip" for y in (2015, 2016, 2022)] + ([CENSO] if con_censo else [])
        fr2 = {}
        for n in nombres:
            (d / n).write_bytes(n.encode())
            fr2[n] = {"sha256": _sha(n.encode())}
        return d, raiz, fr2

    def test_donantes_devuelve_el_censo_2011_en_primer_lugar_para_2011_11(self):
        d, raiz, fr2 = self._dir(con_censo=True)
        out = che._donantes({"seccionado": 2012}, fr2, d, raiz)
        self.assertEqual([x["anio"] for x in out], [2011, 2015, 2016, 2022])
        self.assertEqual(out[0]["fichero"], CENSO)

    def test_control_negativo_sin_el_censo_el_primero_es_2015(self):
        d, raiz, fr2 = self._dir(con_censo=False)
        out = che._donantes({"seccionado": 2012}, fr2, d, raiz)
        self.assertEqual([x["anio"] for x in out], [2015, 2016, 2022])

    def test_censo_con_huella_distinta_falla_cerrado(self):
        d, raiz, fr2 = self._dir(con_censo=True)
        fr2[CENSO] = {"sha256": "0" * 64}
        with self.assertRaises(che.ErrorContrato) as cm:
            che._donantes({"seccionado": 2012}, fr2, d, raiz)
        self.assertIn("DONANTE_HUELLA_DISTINTA " + CENSO, str(cm.exception))

    def test_mutacion_el_orden_sale_de_la_cercania_al_anio_del_seccionado(self):
        """Para un seccionado de 2016 el Censo 2011 (distancia 5) queda tras 2015 (1) y antes que 2022 (6): el orden sale de la distancia, no de una constante."""
        d, raiz, fr2 = self._dir(con_censo=True)
        out = che._donantes({"seccionado": 2016}, fr2, d, raiz)
        self.assertEqual([x["anio"] for x in out], [2015, 2011, 2022])


if __name__ == "__main__":
    unittest.main()
