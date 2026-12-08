"""T-706: todo módulo de test tiene peso en `pruebas/tests/tiempos_ci.json` (si no, el reparto LPT le da la mediana y desequilibra los grupos).

VERSIÓN: 1.0.0 · FECHA: 2026-12-03
ANTERIOR: — (nuevo; test, sin copia en archivo/legacy/)
CAMBIOS 1.0.0: un módulo nuevo sin peso hace caer este test; se arregla regenerando con `motor/herramientas/tiempos_ci.py`
(o, en una PR, añadiendo a mano una estimación en segundos).
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class PesosCI(unittest.TestCase):
    def test_todo_modulo_tiene_peso(self):
        pesos = json.loads((ROOT / "pruebas/tests" / "tiempos_ci.json").read_text(encoding="utf-8"))["modulos"]
        sin = [p.stem for p in sorted((ROOT / "pruebas/tests").glob("test_*.py")) if p.stem not in pesos]
        self.assertEqual(sin, [], f"{len(sin)} módulos sin peso en pruebas/tests/tiempos_ci.json (pesan la mediana en el reparto)")


if __name__ == "__main__":
    unittest.main()
