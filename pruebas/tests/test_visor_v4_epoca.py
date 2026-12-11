"""T-599 PR 5b (D-125, D-154): el Explorar de la V4 pinta los «distritos de su época» de las cinco generales anteriores a 2023.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-05 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
Lanza pruebas/tests/test_visor_v4_epoca.js (Chromium de Playwright; con DDD_EXIGE_PLAYWRIGHT=1, el job `web` de P90, su falta FALLA; si no, se omite).
Esperados: el número de distritos de cada elección sale del CSV oficial de escaños del BOE (columna `escanos_circunscripcion`), no del contrato ni del código.
"""
import csv
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
ELECCIONES = {"201111": "2011_11", "201512": "2015_12", "201606": "2016_06", "201904": "2019_04", "201911": "2019_11"}
PIE = {"201111": "Distritos de 20 de noviembre de 2011, con datos de esa época", "201512": "Distritos de 20 de diciembre de 2015, con datos de esa época",
       "201606": "Distritos de 26 de junio de 2016, con datos de esa época", "201904": "Distritos de 28 de abril de 2019, con datos de esa época",
       "201911": "Distritos de 10 de noviembre de 2019, con datos de esa época"}


def _k(anio_mes, codigo):
    with open(ROOT / f"motor/configuracion/resultados_oficiales_congreso_{anio_mes}.csv", encoding="utf-8") as f:
        return next(int(r["escanos_circunscripcion"]) for r in csv.DictReader(f) if r["codigo"] == codigo)


def _medir():
    node = shutil.which("node")
    if not node:
        return None
    r = subprocess.run([node, str(ROOT / "pruebas/tests/test_visor_v4_epoca.js")], capture_output=True, text=True, timeout=540)
    if "Cannot find module 'playwright'" in r.stderr:
        return None
    if r.returncode != 0:
        raise AssertionError(r.stderr[-2000:])
    return json.loads(r.stdout.strip().splitlines()[-1])


class DistritosDeSuEpoca(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res = _medir()
        if cls.res is None:
            if os.environ.get("DDD_EXIGE_PLAYWRIGHT") == "1":
                raise AssertionError("DDD_EXIGE_PLAYWRIGHT=1 y no hay node o playwright: el test no puede omitirse en la CI")
            raise unittest.SkipTest("sin node o playwright")

    def _paso(self, paso):
        return {d["eleccion"]: d for d in self.res if d.get("paso") == paso}

    def test_cada_eleccion_pinta_sus_distritos_con_etiqueta_y_color(self):
        v = self._paso("epoca")
        self.assertEqual(list(v), list(ELECCIONES))
        for e, d in v.items():
            esperado = _k(ELECCIONES[e], "01") + _k(ELECCIONES[e], "28")  # Álava y Madrid: las dos provincias con mapa de su época en el sitio sintético
            with self.subTest(e):
                self.assertEqual((d["epoca"], d["n"], d["c"]), ("1", esperado, esperado))
                self.assertEqual(d["pie"], PIE[e])
                self.assertTrue(d["colores"])
                self.assertEqual(d["pulsado"], "true")

    def test_al_elegir_la_eleccion_ya_se_pinta_la_epoca_y_se_dice_la_cobertura(self):
        """D-302: sin pulsar el botón; el pie cuenta las provincias con mapa (2 de 52 en el sitio sintético) y nombra las que faltan."""
        for e, d in self._paso("cobertura").items():
            with self.subTest(e):
                self.assertEqual((d["epoca"], d["pulsado"]), ("1", "true"))
                self.assertIn("Distritos de su época en 2 de 52 provincias; sin mapa: ", d["nota"])
                self.assertIn("y 45 más", d["nota"])

    def test_la_provincia_amber_muestra_su_aviso_y_la_verde_no(self):
        for e, d in self._paso("epoca").items():
            with self.subTest(e):
                self.assertEqual(d["aviso"].count("Aviso:"), 1)
                self.assertIn("Aviso: Madrid: Población estimada en parte de las secciones", d["aviso"])
                self.assertNotIn("Álava", d["aviso"])

    def test_una_provincia_sin_mapa_de_su_epoca_lo_dice_y_no_pinta_nada(self):
        for e, d in self._paso("sin_mapa").items():
            with self.subTest(e):
                self.assertEqual((d["n"], d["c"]), (0, 0))
                self.assertIn("no tiene mapa de su época", d["aviso"])

    def test_sin_activarlo_o_al_desactivarlo_son_los_distritos_de_hoy(self):
        for paso in ("hoy", "vuelta"):
            for e, d in self._paso(paso).items():
                with self.subTest(paso=paso, e=e):
                    self.assertEqual((d["epoca"], d["n"], d["c"]), ("0", 407, 407))
                    self.assertTrue(d["toggle"])
                    self.assertEqual(d["pulsado"], "false")
                    self.assertNotIn("época", d["pie"])

    def test_2023_no_tiene_boton_y_no_hay_errores_de_pagina(self):
        d = self._paso("2023")["202307"]
        self.assertFalse(d["toggle"])
        self.assertEqual(d["epoca"], "0")
        self.assertEqual(next(x for x in self.res if x.get("paso") == "errores")["errores"], [])


class SinProductosDeEpoca(unittest.TestCase):
    """Con el sitio de hoy (sin `historico_m08`) el botón no existe: el código de la capa no cambia nada si no hay datos de época."""

    def test_el_boton_solo_se_crea_con_productos_de_epoca(self):
        js = (ROOT / "web/visor/v4/mapa/explorar.js").read_text(encoding="utf-8")
        self.assertIn('if(!auto&&S.scope==="nacional"&&epocaDisp(S.election))', js)
        self.assertIn("function epocaDisp(id){return id!==\"202307\"&&epocaItems(id).length>0;}", js)


if __name__ == "__main__":
    unittest.main()
