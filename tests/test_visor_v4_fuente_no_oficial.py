"""T-646 (D-257): el Explorar de la V4 avisa «Fuente no oficial: copia de archivo» solo cuando el INDEX de P40 trae `oficial: false` para la comunidad.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
Lanza tests/test_visor_v4_fuente_no_oficial.js (Chromium de Playwright). Con DDD_EXIGE_PLAYWRIGHT=1 (job `web` de P90) la falta de node o playwright FALLA.
Esperado literal: Castilla-La Mancha (oficial false) con aviso en escritorio y móvil; Andalucía (oficial true) y Castilla y León (sin campo), sin aviso.
"""
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEXTO = "Fuente no oficial: copia de archivo"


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
                self.assertEqual((d["oficial"]["visible"], d["oficial"]["texto"]), (False, ""))
                self.assertEqual((d["sin_campo"]["visible"], d["sin_campo"]["texto"]), (False, ""))


if __name__ == "__main__":
    unittest.main()
