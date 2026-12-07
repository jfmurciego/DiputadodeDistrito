"""T-754: `revisor_comprobar` de P90 ejecuta `exigir_revision.py` de `main`, que antes de fusionar la mudanza está en la raíz.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-07 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
Qué vigila: el `run:` real del paso, con `gh` simulado, decide igual con la herramienta en motor/herramientas/ (main tras la
mudanza) y en herramientas/ (main anterior: la PR de la mudanza); sin ninguna de las dos falla (no se omite en silencio).
"""
from __future__ import annotations

import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.test_t550_enganche_revisor import GH_SIMULADO, ROOT, fichs, paso_comprobar


def ejecutar(destino: str | None, ficheros):
    import json
    run = paso_comprobar()["run"]
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / "bin").mkdir()
        gh = t / "bin" / "gh"
        gh.write_text(GH_SIMULADO, encoding="utf-8")
        gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
        (t / "paginas.txt").write_text(json.dumps(ficheros), encoding="utf-8")
        trabajo = t / "w"
        trabajo.mkdir()
        if destino:
            (trabajo / destino).parent.mkdir(parents=True, exist_ok=True)
            (trabajo / destino).symlink_to(ROOT / "motor/herramientas")
        salida = t / "out.txt"
        salida.write_text("", encoding="utf-8")
        env = {"PATH": f"{t / 'bin'}:{os.environ['PATH']}", "GITHUB_OUTPUT": str(salida), "GITHUB_REPOSITORY": "o/r",
               "TOKEN": "t", "GH_TOKEN": "x", "PR": "7", "ETIQUETA": "false", "HEAD_REPO": "o/r", "ACCION": "synchronize",
               "ETIQUETA_NUEVA": "", "GH_FICHEROS": str(t / "paginas.txt"), "GH_FALLA": "0"}
        p = subprocess.run(["bash", "-eo", "pipefail", "-c", run], cwd=trabajo, env=env, capture_output=True, text=True)
        out = dict(l.split("=", 1) for l in salida.read_text(encoding="utf-8").splitlines() if "=" in l)
        return p.returncode, out


class RevisorMainAnterior(unittest.TestCase):
    def test_herramienta_en_motor(self):
        self.assertEqual(ejecutar("motor/herramientas", fichs(".github/workflows/x.yml")), (0, {"obligatoria": "true", "listo": "true"}))
        self.assertEqual(ejecutar("motor/herramientas", fichs("docs/a.md")), (0, {"obligatoria": "false", "listo": "false"}))

    def test_herramienta_en_la_raiz_main_anterior_a_la_mudanza(self):
        self.assertEqual(ejecutar("herramientas", fichs(".github/workflows/x.yml")), (0, {"obligatoria": "true", "listo": "true"}))
        self.assertEqual(ejecutar("herramientas", fichs("docs/a.md")), (0, {"obligatoria": "false", "listo": "false"}))

    def test_sin_herramienta_falla(self):
        rc, out = ejecutar(None, fichs("docs/a.md"))
        self.assertNotEqual(rc, 0)
        self.assertEqual(out, {})


if __name__ == "__main__":
    unittest.main()
