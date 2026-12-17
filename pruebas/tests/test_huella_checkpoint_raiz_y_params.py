"""P20 invoca las huellas de checkpoint con `--root-dir .` y `--params motor/territorios/...` (raíz del repositorio):
las dos formas de ruta (con y sin `motor/`) deben dar la misma huella, sin «motor/motor/» ni componente ausente."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PARAMS = "territorios/aut08/config/aut08_2025.yaml"


def _huella(cmd, params):
    env = {**os.environ, "PYTHONPATH": str(ROOT / "motor")}
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "h.json"
        subprocess.run(cmd + ["--params", params, "--root-dir", ".", "--output", str(out)], cwd=ROOT, env=env,
                       check=True, capture_output=True)
        return json.loads(out.read_text(encoding="utf-8"))


class HuellasConRaizDelRepositorio(unittest.TestCase):
    def test_m05_acepta_params_con_y_sin_motor(self):
        cmd = [sys.executable, "motor/herramientas/huella_checkpoint_m05.py"]
        self.assertEqual(_huella(cmd, PARAMS)["fingerprint"], _huella(cmd, "motor/" + PARAMS)["fingerprint"])

    def test_motor_acepta_params_con_y_sin_motor(self):
        cmd = [sys.executable, "-m", "herramientas.huella_checkpoint_motor", "--motor", "m05"]
        self.assertEqual(_huella(cmd, PARAMS)["m04"]["fingerprint"], _huella(cmd, "motor/" + PARAMS)["m04"]["fingerprint"])


if __name__ == "__main__":
    unittest.main()
