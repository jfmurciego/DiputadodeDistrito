"""T-644 (D-254): el Explorar de la V4 pinta las seis generales (2011, 2015, 2016, abr. 2019, nov. 2019 y 2023) por distrito DDD actual.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
Lanza pruebas/tests/test_visor_v4_historico.js (Chromium de Playwright; con DDD_EXIGE_PLAYWRIGHT=1, el job `web` de P90, su falta FALLA; si no, se omite).
Esperados literales, de datos/resultados/historico/rotacion/congreso_alava.csv (Álava, distritos 1..3), congreso_madrid.csv (Cs en 7 distritos, abr. 2019) y congreso_teruel.csv (EXISTE, nov. 2019) y de los colores de la paleta del visor:
PP #1d6fb8, PSOE #d32b2b, EAJ-PNV #2c5e36, EH Bildu #0f7a52, Podemos–Sumar (familia Sumar) #cf2a7b, Cs #e8650f, Teruel Existe #8c5a2b. 2023 sale de datos/abiertos/INDEX.json.
"""
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
ELECCIONES = ["201111", "201512", "201606", "201904", "201911", "202307"]
ETIQUETAS = {"201111": "nov. 2011", "201512": "dic. 2015", "201606": "jun. 2016", "201904": "abr. 2019", "201911": "nov. 2019", "202307": "2023"}
ALAVA = {"201111": "#1d6fb8,#2c5e36", "201512": "#cf2a7b", "201606": "#cf2a7b", "201904": "#2c5e36,#d32b2b", "201911": "#2c5e36,#d32b2b",
         "202307": "#0f7a52,#d32b2b"}


def _medir():
    node = shutil.which("node")
    if not node:
        return None
    r = subprocess.run([node, str(ROOT / "pruebas/tests/test_visor_v4_historico.js")], capture_output=True, text=True, timeout=420)
    if "Cannot find module 'playwright'" in r.stderr:
        return None
    if r.returncode != 0:
        raise AssertionError(r.stderr[-2000:])
    return json.loads(r.stdout.strip().splitlines()[-1])


class SeisGenerales(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res = _medir()
        if cls.res is None:
            if os.environ.get("DDD_EXIGE_PLAYWRIGHT") == "1":
                raise AssertionError("DDD_EXIGE_PLAYWRIGHT=1 y no hay node o playwright: el test no puede omitirse en la CI")
            raise unittest.SkipTest("sin node o playwright")

    def _vista(self, vista):
        return {d["eleccion"]: d for d in self.res if d["vista"] == vista}

    def test_espana_todos_los_distritos_con_ganador_y_color(self):
        v = self._vista("espana")
        self.assertEqual(list(v), ELECCIONES)
        for e, d in v.items():
            self.assertEqual((d["e"], d["n"], d["c"]), (e, 407, 407), e)
            self.assertTrue(d["colores"], e)
            self.assertNotIn("materializada", d["aviso"], e)
            self.assertIn(ETIQUETAS[e], d["pie"], e)
            self.assertEqual(len(d["boton"]), 1, e)
            self.assertIn(ETIQUETAS[e], d["boton"][0], e)

    def test_una_provincia_con_sus_colores(self):
        v = self._vista("cod01")
        self.assertEqual(list(v), ELECCIONES)
        for e, d in v.items():
            self.assertEqual((d["n"], d["c"], d["colores"]), (3, 3, ALAVA[e]), e)
            self.assertNotIn("materializada", d["aviso"], e)

    def test_cs_y_teruel_existe_con_color_propio_y_en_la_leyenda(self):
        # Madrid, abr. 2019: 7 distritos de Cs (rotacion/congreso_madrid.csv) más PP y PSOE; Teruel, nov. 2019: su único distrito es EXISTE.
        m, t = self._vista("cod28"), self._vista("cod44")
        self.assertEqual((m["201904"]["n"], m["201904"]["c"], m["201904"]["colores"]), (59, 59, "#1d6fb8,#d32b2b,#e8650f"))
        self.assertEqual((t["201911"]["n"], t["201911"]["c"], t["201911"]["colores"]), (1, 1, "#8c5a2b"))
        self.assertIn("Cs", m["201904"]["leyenda"])
        self.assertIn("Teruel Existe", t["201911"]["leyenda"])
        self.assertNotIn("Teruel Existe", m["201904"]["leyenda"])  # la leyenda histórica solo lista lo que gana algún distrito mostrado
        for e in ELECCIONES:
            self.assertNotIn("#9aa3ad", m[e]["colores"], e)  # ningún distrito de Madrid cae en el gris de «Otros»
            self.assertEqual((m[e]["n"], m[e]["c"], t[e]["n"], t[e]["c"]), (59, 59, 1, 1), e)

    def test_el_texto_publico_dice_la_fecha_y_no_el_codigo_interno(self):
        # «Resultados de 201904» salía en la ficha de la provincia: ningún texto del panel, la leyenda ni el pie lleva AAAAMM.
        for d in self.res:
            if d["vista"] == "errores":
                continue
            for campo in ("ficha", "leyenda", "pie", "aviso"):
                self.assertNotRegex(d[campo], r"(?<!\d)(2011|2015|2016|2019|2023)(0[1-9]|1[0-2])(?!\d)", f"{d['vista']} {d['eleccion']} {campo}")
        m = self._vista("cod28")
        self.assertIn("Resultados de abr. 2019", m["201904"]["ficha"])
        self.assertIn("Ganador de cada distrito DDD actual, en el mapa", m["201904"]["ficha"])
        self.assertNotIn("elige «Mayoritario DDD»", m["201904"]["ficha"])  # ya está en Mayoritario DDD
        self.assertIn("Resultados de nov. 2011", m["201111"]["ficha"])

    def test_sin_errores_de_pagina(self):
        for d in self.res:
            if d["vista"] == "errores":
                self.assertEqual(d["errores"], [], d["ancho"])


if __name__ == "__main__":
    unittest.main()
