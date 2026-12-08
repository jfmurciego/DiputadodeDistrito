"""T-678: el plan B del DOI de la versión (D-270) se EJECUTA en la CI del job `web` (patrón `test_visor_v4*`).

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: lanza pruebas/tests/test_visor_v4_doi.js con node (servicio caído, 404, JSON roto, vacío, solo DOI de prueba, DOI inválido).
  Con DDD_EXIGE_PLAYWRIGHT=1 (la CI) sin node falla en vez de omitirse.
"""
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import doi_versiones as d  # noqa: E402


class DoiVersionSinServicio(unittest.TestCase):
    def test_plan_b_con_el_servicio_caido(self):
        node = shutil.which("node")
        if not node:
            if os.environ.get("DDD_EXIGE_PLAYWRIGHT") == "1":
                self.fail("DDD_EXIGE_PLAYWRIGHT=1 y no hay node: el test no puede omitirse en la CI")
            self.skipTest("sin node")
        r = subprocess.run([node, str(ROOT / "pruebas/tests/test_visor_v4_doi.js")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("OK DOI de la versión", r.stdout)


class FicheroDelRepositorio(unittest.TestCase):
    def test_formato_y_sin_duplicados(self):
        dat = json.loads((ROOT / "web/visor/v4/doi_versiones.json").read_text(encoding="utf-8"))
        self.assertEqual(dat["serie"]["doi"], "10.5281/zenodo.24448721")
        claves = [(f["version"], f["entorno"]) for f in dat["versiones"]]
        self.assertEqual(len(claves), len(set(claves)))
        for f in dat["versiones"]:
            self.assertRegex(f["doi"], d.DOI[f["entorno"]].pattern)

    def test_la_web_lleva_el_doi_de_la_serie_escrito_plan_b(self):
        h = (ROOT / "web/visor/v4/comprender.html").read_text(encoding="utf-8")
        self.assertIn('data-doi-version', h)
        self.assertIn("doi:10.5281/zenodo.24448721", h)  # sin JS ni JSON, la serie se ve
        self.assertIn('<script src="doi.js" defer></script>', h)
        self.assertIn('data-doi-version-valor hidden', h)  # la versión no aparece hasta que haya DOI
