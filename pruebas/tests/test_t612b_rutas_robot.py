"""T-612b — RUTAS_ROBOT admite las tres rutas YAML de la preparación territorial de 2025 que la captura rechazaba.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.0 · FECHA: 2026-12-05 · ESTADO: candidato
ANTERIOR: archivo/legacy/tests/test_t612b_rutas_robot_v1.0.0_20261205.py
CAMBIOS 1.1.0: T-735: aut09 deja de ser ruta rechazada (RUTAS_ROBOT admite aut01..aut19 desde P90 1.8.3); el control negativo pasa a aut20.
QUÉ PRUEBA: con P90 1.7.1 (D-249, orden del propietario), la lista que leen la captura y el cierre de «P00 Campaña»
  (`campana_estado.rutas_robot`) y el `grep -E` del job `cambios` admiten `motor/territorios/nacNN/config/nacNN_2025.yaml`,
  `motor/territorios/nacNN/config/fuentes_oficiales.yaml` y `motor/territorios/nacNN/evidencia/fuentes_territoriales/2025/<sha256>/<run>/
  fuentes_oficiales.yaml` (nac01..nac52), y siguen rechazando las rutas vecinas. Rutas literales; Tarragona = nac43.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))

import campana_estado as ce  # noqa: E402

SHA = "0123456789abcdef" * 4
ADMITIDAS = [
    "motor/territorios/nac43/config/nac43_2025.yaml",
    "motor/territorios/nac43/config/fuentes_oficiales.yaml",
    f"motor/territorios/nac43/evidencia/fuentes_territoriales/2025/{SHA}/46600000001/fuentes_oficiales.yaml",
    "motor/territorios/nac01/config/nac01_2025.yaml",
    "motor/territorios/nac52/config/fuentes_oficiales.yaml",
    f"motor/territorios/nac52/evidencia/fuentes_territoriales/2025/{SHA}/1/fuentes_oficiales.yaml",
]
RECHAZADAS = [
    "motor/territorios/aut20/config/aut20_2025.yaml",                      # fuera de aut01..aut19 (aut01..19: T-735)
    "motor/territorios/aut20/config/fuentes_oficiales.yaml",
    "motor/territorios/nac53/config/nac53_2025.yaml",                      # fuera de nac01..nac52
    "motor/territorios/nac00/config/fuentes_oficiales.yaml",
    "motor/territorios/nac43/config/nac43_2023.yaml",                      # otra edición
    "motor/territorios/nac43/config/contrato.yaml",                        # otro fichero de config/
    "motor/territorios/nac43/config/sub/fuentes_oficiales.yaml",
    f"motor/territorios/nac43/evidencia/otra_carpeta/2025/{SHA}/1/fuentes_oficiales.yaml",  # .yaml en otra carpeta de evidencia
    f"motor/territorios/nac43/evidencia/fuentes_territoriales/2023/{SHA}/1/fuentes_oficiales.yaml",
    f"motor/territorios/nac43/evidencia/fuentes_territoriales/2025/{SHA[:-1]}/1/fuentes_oficiales.yaml",
    f"motor/territorios/nac43/evidencia/fuentes_territoriales/2025/{SHA.upper()}/1/fuentes_oficiales.yaml",
    f"motor/territorios/nac43/evidencia/fuentes_territoriales/2025/{SHA}/x1/fuentes_oficiales.yaml",
    f"motor/territorios/nac43/evidencia/fuentes_territoriales/2025/{SHA}/1/otro.yaml",
    "motor/territorios/nac43/evidencia/fuentes_oficiales.yaml",
    "motor/territorios/nac43/config/nac01_2025.yaml",                      # NN del nombre distinto del de la carpeta
    "motor/territorios/nac01/config/nac43_2025.yaml",
    "motor/territorios/nac43/config/../../motor/herramientas/x.yaml",           # salida con «..»
    f"motor/territorios/nac43/evidencia/fuentes_territoriales/2025/{SHA}/1/../../../../../../motor/herramientas/fuentes_oficiales.yaml",
]


class RutasRobotPython(unittest.TestCase):
    """La lista que leen la captura y el cierre (re.match con ^…$)."""

    @classmethod
    def setUpClass(cls):
        cls.patron = ce.rutas_robot(ROOT)

    def test_admite_las_tres_rutas(self):
        for r in ADMITIDAS:
            with self.subTest(r=r):
                self.assertTrue(self.patron.match(r))

    def test_rechaza_las_vecinas(self):
        for r in RECHAZADAS:
            with self.subTest(r=r):
                self.assertIsNone(self.patron.match(r))

    def test_lo_anterior_sigue_igual(self):
        self.assertTrue(self.patron.match("motor/territorios/nac43/evidencia/x/y.json"))
        self.assertIsNone(self.patron.match("motor/configuracion/catalogo_preparacion.yaml"))
        self.assertIsNone(self.patron.match("motor/herramientas/intruso.py"))


@unittest.skipUnless(shutil.which("grep"), "sin grep")
class RutasRobotGrep(unittest.TestCase):
    """El job `cambios` de P90 clasifica con `grep -vE "$RUTAS_ROBOT"`: mismo veredicto que Python."""

    def test_grep_da_lo_mismo(self):
        texto = (ROOT / ".github/workflows/p90-automatico.yml").read_text(encoding="utf-8")
        expr = re.search(r"RUTAS_ROBOT:\s*'([^']+)'", texto).group(1)
        entrada = "\n".join(ADMITIDAS + RECHAZADAS) + "\n"
        r = subprocess.run(["grep", "-vE", expr], input=entrada, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.splitlines(), RECHAZADAS)


if __name__ == "__main__":
    unittest.main()
