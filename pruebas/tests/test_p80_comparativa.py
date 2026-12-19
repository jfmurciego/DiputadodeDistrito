#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba del paso P80 «comparativa GerryChain y redist» (T-777)
VERSIÓN: 1.0.1 · FECHA: 2026-12-19 · ESTADO: candidato
CAMBIOS 1.0.1 (M-A3-06, auditoría 18-12): P80 1.7.0 añade «matriz de pilas» como última opción del botón; la comprobación pasa de buscar el literal `comparativa GerryChain y redist]` (el final de la lista) a leer la lista de opciones del YAML. Misma aserción: la opción sigue en el botón.
ANTERIOR: archivo/legacy/tests/test_p80_comparativa_v1.0.0_20261219.py
FUNCIÓN: `p80_comparativa.sh` falla cerrado: sin pares, con un par mal formado, con un run sin evidencia y con una bajada de R2
  que falla (orden de bajada falsa); cada caso sale con 2 y no sigue con los demás pares como éxito. El alcance está en el botón de P80.
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "motor/herramientas/p80_comparativa.sh"
P80 = ROOT / ".github/workflows/p80-verificacion-motor.yml"


def ejecutar(pares=None, bajar=None):
    env = {**os.environ, "PYTHON": sys.executable, "RUNNER_TEMP": tempfile.mkdtemp(), "GITHUB_STEP_SUMMARY": "/dev/null"}
    env.pop("PARES", None)
    if pares is not None:
        env["PARES"] = pares
    if bajar:
        env["P80_BAJAR"] = bajar
    return subprocess.run(["bash", str(SCRIPT)], cwd=ROOT, env=env, capture_output=True, text=True)


class Paso(unittest.TestCase):
    def test_sin_pares(self):
        r = ejecutar()
        self.assertEqual(r.returncode, 2)
        self.assertIn("P80_COMPARATIVA_SIN_PARES", r.stdout)

    def test_par_mal_formado(self):
        r = ejecutar("nac42-123")
        self.assertEqual(r.returncode, 2)
        self.assertIn("P80_COMPARATIVA_PAR_INVALIDO", r.stdout)

    def test_run_sin_evidencia(self):
        r = ejecutar("aut02:1")
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("COMPARATIVA ", r.stdout)

    def test_bajada_fallida_para_ese_par(self):
        falso = Path(tempfile.mkdtemp()) / "bajar.sh"
        falso.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        falso.chmod(0o755)
        r = ejecutar("aut02:40656036271", str(falso))  # run con evidencia versionada en motor/territorios/aut02
        self.assertEqual(r.returncode, 2)
        self.assertIn("P80_COMPARATIVA_SIN_ESTADO", r.stdout)


class Boton(unittest.TestCase):
    def test_alcance_en_el_boton_y_en_el_job_de_solo_lectura(self):
        t = P80.read_text(encoding="utf-8")
        opciones = yaml.safe_load(t)[True]["workflow_dispatch"]["inputs"]["alcance"]["options"]
        self.assertIn("comparativa GerryChain y redist", opciones)
        job = t[t.index("  comparar_p30:"):]
        self.assertIn("permissions: {contents: read}", job[:200])
        self.assertIn("p80_comparativa.sh", job)


if __name__ == "__main__":
    unittest.main()
