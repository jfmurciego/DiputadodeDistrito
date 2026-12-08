"""T-754 (condición d del Planificador): el paso «Guardián de la mudanza del motor» de P90 bajo `bash -eo pipefail`.

Se extrae el `run:` real del job `guardian` y se ejecuta en un repositorio git temporal con un `motor/herramientas/mudanza.py`
simulado (anota sus argumentos y sale con el código de `MUDANZA_RC`): sin mover nada al motor no llama a la mudanza; al mover
un fichero a motor/ o tocar el mapa llama a `huellas` y a `blobs` con los SHA de la PR, y un fallo de la mudanza deja el paso
en rojo. Requiere git (la imagen de CI lo trae aunque no traiga `.git` del repositorio).

VERSIÓN: 1.0.0
FECHA: 2026-12-07
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
"""
from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github/workflows/p90-automatico.yml"
NOMBRE = "Guardián de la mudanza del motor — huellas y blobs por nombre lógico (T-754)"
STUB = """import os, sys
from pathlib import Path
with open(os.environ["MUDANZA_LOG"], "a", encoding="utf-8") as f:
    f.write(" ".join(sys.argv[1:]) + "\\n")
raise SystemExit(int(os.environ.get("MUDANZA_RC", "0")))
"""


def _paso() -> dict:
    jobs = yaml.safe_load(WF.read_text(encoding="utf-8"))["jobs"]
    pasos = [p for p in jobs["guardian"]["steps"] if p.get("name") == NOMBRE]
    assert len(pasos) == 1, "el paso del guardián de la mudanza debe existir una vez"
    return pasos[0]


def _git(d: Path, *a: str) -> str:
    return subprocess.run(["git", *a], cwd=d, check=True, capture_output=True, text=True,
                          env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                               "GIT_COMMITTER_EMAIL": "t@t"}).stdout.strip()


class GuardianMudanza(unittest.TestCase):
    def _repo(self, td: Path, mover: bool, mapa: bool = False) -> tuple[Path, str, str]:
        d = td / "r"
        (d / "motor/herramientas").mkdir(parents=True)
        (d / "motor/herramientas/mudanza.py").write_text(STUB, encoding="utf-8")
        (d / "configuracion").mkdir()
        (d / "configuracion/x.yaml").write_text("a: 1\n", encoding="utf-8")
        (d / "README.md").write_text("hola\n", encoding="utf-8")
        _git(d, "init", "-q")
        _git(d, "add", "-A")
        _git(d, "commit", "-qm", "base")
        base = _git(d, "rev-parse", "HEAD")
        if mover == "reescrito":  # movido y cambiado del todo: git lo ve como borrado + añadido
            (d / "motor/configuracion").mkdir()
            _git(d, "rm", "-q", "configuracion/x.yaml")
            (d / "motor/configuracion/x.yaml").write_text("otra: cosa\ndistinta: del todo\n", encoding="utf-8")
        elif mover:
            (d / "motor/configuracion").mkdir()
            _git(d, "mv", "configuracion/x.yaml", "motor/configuracion/x.yaml")
        else:
            (d / "README.md").write_text("adiós\n", encoding="utf-8")
        if mapa:
            (d / "motor/herramientas/mudanza_mapa.json").write_text("{}\n", encoding="utf-8")
        _git(d, "add", "-A")
        _git(d, "commit", "-qm", "pr")
        return d, base, _git(d, "rev-parse", "HEAD")

    def _correr(self, d: Path, base: str, head: str, rc: int = 0) -> tuple[subprocess.CompletedProcess, list[str]]:
        log = d.parent / "mudanza.log"
        log.write_text("", encoding="utf-8")
        env = {**os.environ, "BASE_SHA": base, "HEAD_SHA": head, "MUDANZA_LOG": str(log), "MUDANZA_RC": str(rc)}
        p = subprocess.run(["bash", "-eo", "pipefail", "-c", _paso()["run"]], cwd=d, env=env, capture_output=True, text=True)
        return p, [l for l in log.read_text(encoding="utf-8").splitlines() if l]

    def test_sin_mover_no_llama_a_la_mudanza(self):
        with tempfile.TemporaryDirectory() as td:
            d, b, h = self._repo(Path(td), mover=False)
            p, llamadas = self._correr(d, b, h)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual(llamadas, [])
            self.assertIn("sin comprobación de mudanza", p.stdout)

    def test_mover_al_motor_llama_a_huellas_y_blobs(self):
        with tempfile.TemporaryDirectory() as td:
            d, b, h = self._repo(Path(td), mover=True)
            p, llamadas = self._correr(d, b, h)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual(llamadas, [f"huellas --ref {b}", f"blobs --ref {b} --arbol {h}"])

    def test_movido_y_reescrito_tambien_llama_a_la_mudanza(self):
        with tempfile.TemporaryDirectory() as td:
            d, b, h = self._repo(Path(td), mover="reescrito")
            p, llamadas = self._correr(d, b, h)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual(llamadas, [f"huellas --ref {b}", f"blobs --ref {b} --arbol {h}"])

    def test_tocar_el_mapa_llama_a_la_mudanza(self):
        with tempfile.TemporaryDirectory() as td:
            d, b, h = self._repo(Path(td), mover=False, mapa=True)
            p, llamadas = self._correr(d, b, h)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual(len(llamadas), 2)

    def test_un_fallo_de_la_mudanza_deja_el_paso_en_rojo(self):
        with tempfile.TemporaryDirectory() as td:
            d, b, h = self._repo(Path(td), mover=True)
            p, llamadas = self._correr(d, b, h, rc=1)
            self.assertNotEqual(p.returncode, 0)
            self.assertEqual(llamadas, [f"huellas --ref {b}"])

    def test_solo_en_pull_request(self):
        self.assertIn("github.event_name == 'pull_request'", _paso()["if"])


if __name__ == "__main__":
    unittest.main()
