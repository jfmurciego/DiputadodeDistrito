"""T-621: el texto de la portada no pisa el mapa de España a ningún ancho de escritorio ni a 390 px.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.1.0 · FECHA: 2026-12-01 · ESTADO: candidato · ANTERIOR: archivo/legacy/tests/test_t621_portada_solape_v1.0.0_20261201.py
CAMBIOS 1.1.0: T-623: con DDD_EXIGE_PLAYWRIGHT=1 (job `web` de P90) la falta de node o playwright FALLA en vez de omitir el test.
Lanza pruebas/tests/test_t621_portada_solape.js (Chromium de Playwright; se omite si no hay node o playwright). Con el styles.css
de antes (D-246, #1159) falla de 1024 a 1440; con el arreglo, ningún ancho cruza.
"""
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
ANCHOS = [1024, 1100, 1280, 1325, 1366, 1440, 1600, 1920, 390]


def _medir():
    node = shutil.which("node")
    if not node:
        return None
    r = subprocess.run([node, str(ROOT / "pruebas/tests/test_t621_portada_solape.js")], capture_output=True, text=True, timeout=300)
    if "Cannot find module 'playwright'" in r.stderr:
        return None
    if r.returncode != 0:
        raise AssertionError(r.stderr[-2000:])
    return json.loads(r.stdout.strip().splitlines()[-1])


class PortadaSinSolape(unittest.TestCase):
    def test_texto_y_mapa_no_se_cruzan(self):
        res = _medir()
        if res is None:
            if os.environ.get("DDD_EXIGE_PLAYWRIGHT") == "1":
                self.fail("DDD_EXIGE_PLAYWRIGHT=1 y no hay node o playwright: el test no puede omitirse en la CI")
            self.skipTest("sin node o playwright")
        self.assertEqual([d["ancho"] for d in res], ANCHOS)
        fallos = {d["ancho"]: d["cruces"] for d in res if d["cruces"]}
        self.assertEqual(fallos, {}, "el texto de la portada cruza el mapa")


if __name__ == "__main__":
    unittest.main()
