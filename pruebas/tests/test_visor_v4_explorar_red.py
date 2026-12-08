"""V4 · Explorar: fallos de red (T-537, F-7 de T-509). Lanza pruebas/tests/test_visor_v4_explorar_red.js con node.

VERSIÓN: 1.0.0 · FECHA: 2026-11-28 · ESTADO: candidato · ANTERIOR: (ninguna)
CAMBIOS: 1.0.0: tras un corte de red la provincia se avisa aparte (no «sin distrito certificado») y «Reintentar» la pinta; aviso a los 20 s.
"""
import shutil
import subprocess
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


class ExplorarRed(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "sin node")
    def test_fallo_pasajero_reintentar_y_limite_de_20_s(self):
        r = subprocess.run(["node", str(RAIZ / "pruebas/tests/test_visor_v4_explorar_red.js")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
