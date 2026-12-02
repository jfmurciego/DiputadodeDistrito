"""T-646/T-649 (D-257, D-259): el Explorar de la V4 avisa según la `procedencia` de la comunidad en el INDEX de P40: archivo → aviso fuerte, secundaria → aviso suave, oficial o sin campo → nada.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.1.0 · FECHA: 2026-12-02 · ESTADO: candidato · ANTERIOR: legacy/tests/test_visor_v4_fuente_no_oficial_v1.0.0_20261202.py
Lanza tests/test_visor_v4_fuente_no_oficial.js (Chromium de Playwright). Con DDD_EXIGE_PLAYWRIGHT=1 (job `web` de P90) la falta de node o playwright FALLA.
Esperado literal, en escritorio y móvil: Castilla-La Mancha (archivo) con el aviso fuerte; Castilla y León (secundaria) con el suave; Andalucía (oficial) y Canarias (sin campo), sin aviso.
"""
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEXTO = "Fuente no oficial: copia de archivo"
SUAVE = "Datos por sección de fuente secundaria (Observatorio Electoral de las Naciones)"


def _medir():
    node = shutil.which("node")
    if not node:
        return None
    r = subprocess.run([node, str(ROOT / "tests/test_visor_v4_fuente_no_oficial.js")], capture_output=True, text=True, timeout=300)
    if "Cannot find module 'playwright'" in r.stderr:
        return None
    if r.returncode != 0:
        raise AssertionError(r.stderr[-2000:])
    return json.loads(r.stdout.strip().splitlines()[-1])


class AvisoFuenteNoOficial(unittest.TestCase):
    def test_aviso_solo_en_la_comunidad_marcada(self):
        res = _medir()
        if res is None:
            if os.environ.get("DDD_EXIGE_PLAYWRIGHT") == "1":
                self.fail("DDD_EXIGE_PLAYWRIGHT=1 y no hay node o playwright: el test no puede omitirse en la CI")
            self.skipTest("sin node o playwright")
        self.assertEqual([d["nombre"] for d in res], ["escritorio", "movil"])
        for d in res:
            with self.subTest(d["nombre"]):
                self.assertEqual((d["archivo"]["visible"], d["archivo"]["texto"], d["archivo"]["dentro"]), (True, TEXTO, True))
                self.assertEqual((d["secundaria"]["visible"], d["secundaria"]["texto"], d["secundaria"]["dentro"]), (True, SUAVE, True))
                self.assertEqual((d["oficial"]["visible"], d["oficial"]["texto"]), (False, ""))
                self.assertEqual((d["sin_campo"]["visible"], d["sin_campo"]["texto"]), (False, ""))


if __name__ == "__main__":
    unittest.main()
