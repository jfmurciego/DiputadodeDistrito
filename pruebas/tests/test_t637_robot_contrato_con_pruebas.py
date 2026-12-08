"""PROYECTO: Diputado de Distrito
PRUEBA: T-637 (5), un push de robot que toca un contrato territorial o una declaración de fuentes corre la batería completa.
VERSIÓN: 1.0.0
FECHA: 2026-12-02
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: D-249 metió `nacNN_2025.yaml` y las declaraciones de fuentes en RUTAS_ROBOT para que la captura de «P00 Campaña» las
  admita; con eso, un push de robot que solo tocara esas rutas pasaría con el guardián, sin `pruebas` (el cierre de
  Tarragona, 592d78b3, cambió lo que leen seis tests). RUTAS_ROBOT_CON_PRUEBAS lo impide sin tocar RUTAS_ROBOT.
Ejecuta el bloque `run` REAL del paso «Decidir qué puertas por rutas corresponden» de p90-automatico bajo `bash -eo pipefail`
sobre un repositorio git temporal con dos commits; lee `robot=` de GITHUB_OUTPUT.
"""
from __future__ import annotations

import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WF = ROOT / ".github/workflows/p90-automatico.yml"


def _paso() -> dict:
    w = yaml.safe_load(WF.read_text(encoding="utf-8"))
    return next(s for j in w["jobs"].values() for s in j.get("steps", [])
                if s.get("id") == "f" and "RUTAS_ROBOT" in (s.get("env") or {}))


def _git(d: Path, *a: str) -> str:
    g = ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "-C", str(d)]
    return subprocess.run(g + list(a), check=True, capture_output=True, text=True).stdout.strip()


class RobotConContrato(unittest.TestCase):
    def _robot(self, rutas: list[str], actor: str = "ddd-registro[bot]") -> str:
        paso = _paso()
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "repo"
            (d / "pruebas/tests").mkdir(parents=True)
            (d / "pruebas/tests/test_x.py").write_text("# docs/\n", encoding="utf-8")
            _git(d, "init", "-q")
            _git(d, "add", "-A")
            _git(d, "commit", "-q", "-m", "base")
            base = _git(d, "rev-parse", "HEAD")
            for r in rutas:
                (d / r).parent.mkdir(parents=True, exist_ok=True)
                (d / r).write_text("x\n", encoding="utf-8")
            _git(d, "add", "-A")
            _git(d, "commit", "-q", "-m", "robot")
            out = Path(t) / "out.txt"
            env = {**os.environ, **{k: str(v) for k, v in (paso.get("env") or {}).items() if "${{" not in str(v)},
                   "BASE": base, "EVENTO": "push", "ACTOR": actor, "GITHUB_SHA": _git(d, "rev-parse", "HEAD"),
                   "GITHUB_OUTPUT": str(out)}
            r = subprocess.run(["bash", "-eo", "pipefail", "-c", paso["run"]], cwd=d, env=env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            return re.findall(r"^robot=(\w+)$", out.read_text(encoding="utf-8"), re.M)[-1]

    def test_datos_de_robot_siguen_solo_con_el_guardian(self):
        self.assertEqual(self._robot(["motor/orchestracion/archivo_r2.json", "motor/datos/composicion/MANIFEST.json"]), "true")

    def test_contrato_o_declaracion_de_fuentes_corren_la_bateria(self):
        for rutas in (["motor/territorios/nac43/config/nac43_2025.yaml"],
                      ["motor/territorios/nac43/config/fuentes_oficiales.yaml"],
                      ["motor/territorios/nac43/evidencia/fuentes_territoriales/2025/" + "a" * 64 + "/1/fuentes_oficiales.yaml"],
                      ["motor/orchestracion/archivo_r2.json", "motor/territorios/nac08/config/nac08_2025.yaml"]):
            with self.subTest(rutas=rutas):
                self.assertEqual(self._robot(rutas), "false")

    def test_las_rutas_siguen_en_rutas_robot_para_la_captura(self):
        # Solo restringe: la captura de «P00 Campaña» (campana_estado.rutas_robot) las sigue admitiendo.
        robot = re.compile(_paso()["env"]["RUTAS_ROBOT"])
        for r in ("motor/territorios/nac43/config/nac43_2025.yaml", "motor/territorios/nac43/config/fuentes_oficiales.yaml"):
            self.assertTrue(robot.match(r), r)


if __name__ == "__main__":
    unittest.main()
