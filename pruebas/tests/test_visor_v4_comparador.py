"""Comparador entre legislaturas del Explorar (panel «Evolución»).

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-12 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
Lanza pruebas/tests/test_visor_v4_comparador.js (Chromium de Playwright; con DDD_EXIGE_PLAYWRIGHT=1 su falta FALLA; si no, se omite).
Los esperados salen de datos/resultados/historico/rotacion/congreso_*.csv, leídos aquí de forma independiente del visor.
"""
import csv
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
ROT = ROOT / "datos/resultados/historico/rotacion"


def _filas(patron="congreso_*.csv"):
    return [r for f in sorted(ROT.glob(patron)) for r in csv.DictReader(f.open(encoding="utf-8"))]


def _medir():
    node = shutil.which("node")
    if not node:
        return None
    r = subprocess.run([node, str(ROOT / "pruebas/tests/test_visor_v4_comparador.js")], capture_output=True, text=True, timeout=420)
    if "Cannot find module 'playwright'" in r.stderr:
        return None
    if r.returncode != 0:
        raise AssertionError(r.stderr[-2000:])
    return json.loads(r.stdout.strip().splitlines()[-1])


class Comparador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res = _medir()
        if cls.res is None:
            if os.environ.get("DDD_EXIGE_PLAYWRIGHT") == "1":
                raise AssertionError("DDD_EXIGE_PLAYWRIGHT=1 y no hay node o playwright: el test no puede omitirse en la CI")
            raise unittest.SkipTest("sin node o playwright")

    def test_espana_cambios_de_ganador(self):
        filas = _filas()
        crudo = sum(1 for r in filas if r["201111"] != r["202307"])  # sin homologar familias: cota superior
        r, m = self.res["resumen_espana"], self.res["mapa_espana"]
        self.assertEqual(r["titulo"], "Cambios entre legislaturas")
        self.assertEqual(r["fuerte"], m["fuerte"])
        self.assertEqual(m["n"], len(filas))
        self.assertEqual(m["c"], len(filas))
        self.assertEqual(int(m["cambios"]), int(m["fuerte"]))  # el mapa y el resumen cuentan lo mismo
        self.assertTrue(0 < int(m["cambios"]) <= crudo)
        self.assertEqual(m["pulsado"], "true")
        self.assertIn("Sin cambio de ganador", m["leyenda"])
        self.assertEqual(r["leyenda"], "")  # sin pintar, el mapa no cambia

    def test_alava(self):
        a = [r for r in _filas("congreso_alava.csv")]
        self.assertEqual(len(a), 3)
        self.assertEqual(self.res["alava_1512_1606"]["cambios"], str(sum(r["201512"] != r["201606"] for r in a)))
        self.assertEqual(self.res["alava_1111_1512"]["cambios"], str(sum(r["201111"] != r["201512"] for r in a)))

    def test_dos_elecciones_iguales_no_inventan_cambios(self):
        self.assertIn("Elige dos elecciones distintas", self.res["iguales"]["panel"])
        self.assertEqual(self.res["iguales"]["cambios"], "0")

    def test_sin_errores_de_pagina(self):
        self.assertEqual(self.res["errores"], [])


if __name__ == "__main__":
    unittest.main()
