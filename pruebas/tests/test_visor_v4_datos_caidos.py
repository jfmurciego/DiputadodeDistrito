"""T-671: si el servidor de datos (datos.diputadodedistrito.es) falla por red, CORS, formato o huella, el Explorar de la V4 pinta las provincias con los datos del propio sitio y lo avisa.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
Lanza pruebas/tests/test_visor_v4_datos_caidos.js (Chromium de Playwright). Con DDD_EXIGE_PLAYWRIGHT=1 (job `web` de P90) la falta de node o playwright FALLA.
Esperado literal: 52 provincias (50 provincias + Ceuta y Melilla) pintadas, origen «sitio» y el aviso de que los datos se leen del propio sitio, en los tres casos.
"""
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
AVISO = "El servidor de datos no responde; se muestran los datos publicados en este sitio."


def _medir():
    node = shutil.which("node")
    if not node:
        return None
    r = subprocess.run([node, str(ROOT / "pruebas/tests/test_visor_v4_datos_caidos.js")], capture_output=True, text=True, timeout=300)
    if "Cannot find module 'playwright'" in r.stderr:
        return None
    if r.returncode != 0:
        raise AssertionError(r.stderr[-2000:])
    return json.loads(r.stdout.strip().splitlines()[-1])


class DatosCaidos(unittest.TestCase):
    def test_el_mapa_pinta_las_provincias_con_los_datos_del_sitio(self):
        res = _medir()
        if res is None:
            if os.environ.get("DDD_EXIGE_PLAYWRIGHT") == "1":
                self.fail("DDD_EXIGE_PLAYWRIGHT=1 y no hay node o playwright: el test no puede omitirse en la CI")
            self.skipTest("sin node o playwright")
        self.assertEqual([d["caso"] for d in res], ["red", "formato", "huella"])
        for d in res:
            with self.subTest(d["caso"]):
                self.assertTrue(d["listo"], d)
                self.assertEqual(d["provincias"], 52, d)
                self.assertEqual(d["origen"], "sitio", d)
                self.assertIn(AVISO, d["aviso"], d)
                self.assertNotIn("No es posible inicializar el visor", d["aviso"], d)


if __name__ == "__main__":
    unittest.main()
