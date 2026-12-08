"""T-623: el job `web` de P90 ejecuta los tests de navegador (Playwright) en vez de omitirlos.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-01 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
Esperados literales (sin recalcular del workflow). El paso de instalación se ejecuta bajo `bash -eo pipefail` con `npm` simulado.
"""
import os
import re
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent.parent
WF = yaml.safe_load((ROOT / ".github/workflows/p90-automatico.yml").read_text(encoding="utf-8"))
WEB = WF["jobs"]["web"]
PASO = next(s for s in WEB["steps"] if "(T-623)" in s.get("name", ""))


class JobWeb(unittest.TestCase):
    def test_playwright_fijado_y_antes_de_las_pruebas(self):
        nombres = [s.get("name", "") for s in WEB["steps"]]
        self.assertLess(nombres.index(PASO["name"]), nombres.index("Pruebas de la web"))
        self.assertIn("playwright@1.63.0", PASO["run"])
        self.assertIn("/playwright\" install --with-deps chromium", PASO["run"])
        self.assertIn('NODE_PATH=$pw/node_modules" >> "$GITHUB_ENV"', PASO["run"])

    def test_las_pruebas_exigen_playwright_y_corren_el_solape(self):
        ultimo = WEB["steps"][-1]
        self.assertEqual(ultimo["name"], "Pruebas de la web")
        self.assertEqual(ultimo["env"]["DDD_EXIGE_PLAYWRIGHT"], "1")
        self.assertIn("unittest -v tests.test_t621_portada_solape", ultimo["run"])

    def test_sin_permisos_nuevos_y_acciones_fijadas_por_sha(self):
        self.assertEqual(WEB["permissions"], {"contents": "read"})
        for s in WEB["steps"]:
            if "uses" in s:
                self.assertRegex(s["uses"], r"@[0-9a-f]{40}$")

    def test_rutas_web_admite_el_test_del_solape(self):
        cambios = next(s for s in WF["jobs"]["cambios"]["steps"] if s.get("id") == "f")
        rutas = cambios["env"]["RUTAS_WEB"]
        for f in ("pruebas/tests/test_t621_portada_solape.py", "pruebas/tests/test_t621_portada_solape.js", "pruebas/tests/test_visor_v4_busca.py"):
            self.assertTrue(re.search(rutas, f), f)
        for f in ("pruebas/tests/test_t621_portada_solape.sh", "pruebas/tests/test_t622_otro.py"):
            self.assertFalse(re.search(rutas, f), f)


class ClasificacionWebNavegador(unittest.TestCase):
    """El bloque `web_navegador` de `cambios`, ejecutado bajo `bash -eo pipefail` con distintas listas de ficheros."""

    def _salida(self, files):
        run = next(s for s in WF["jobs"]["cambios"]["steps"] if s.get("id") == "f")["run"]
        ini = run.index("web_navegador=false")
        fin = run.index('echo "web_navegador=$web_navegador"\n', ini)
        bloque = run[ini:fin] + 'echo "web_navegador=$web_navegador"\n'
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "o.txt"
            r = subprocess.run(["bash", "-eo", "pipefail", "-c", 'files="$1"\n' + bloque, "x", files],
                               env={**os.environ, "GITHUB_OUTPUT": str(out)}, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            return out.read_text().strip()

    def test_corre_en_la_web_el_test_del_solape_el_workflow_y_la_nocturna(self):
        for files in ("web/visor/" + "v4/styles.css\nherramientas/x.py", "pruebas/tests/test_t621_portada_solape.py", "pruebas/tests/test_visor_v4_busca.py\nx.py",
                      ".github/workflows/p90-automatico.yml\ndocs/x.md", "todo"):
            with self.subTest(files):
                self.assertEqual(self._salida(files), "web_navegador=true")

    def test_no_corre_sin_nada_de_la_web(self):
        for files in ("motor/herramientas/x.py\ndocs/x.md", "pruebas/tests/test_otro.py", "", "web/visor/v3/v3.js", ".github/workflows/p10-fuentes.yml"):
            with self.subTest(files):
                self.assertEqual(self._salida(files), "web_navegador=false")


class PasoDeInstalacion(unittest.TestCase):
    def _correr(self, falla):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            bin_ = t / "bin"
            bin_.mkdir()
            reg = t / "llamadas.txt"
            npm = bin_ / "npm"
            npm.write_text(f'#!/bin/bash\necho "npm $*" >> "{reg}"\n[ "{falla}" = 1 ] && exit 3\n'
                           'mkdir -p "$3/node_modules/.bin"\n'
                           f'printf \'#!/bin/bash\\necho "pw $*" >> "{reg}"\\n\' > "$3/node_modules/.bin/playwright"\n'
                           'chmod +x "$3/node_modules/.bin/playwright"\nexit 0\n')
            npm.chmod(npm.stat().st_mode | stat.S_IEXEC)
            env_gh = t / "env.txt"
            env = {**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "RUNNER_TEMP": str(t), "GITHUB_ENV": str(env_gh)}
            r = subprocess.run(["bash", "-eo", "pipefail", "-c", PASO["run"]], env=env, capture_output=True, text=True)
            leer = lambda f: f.read_text() if f.exists() else None  # noqa: E731
            return r, leer(reg), leer(env_gh), t

    def test_bajo_pipefail_instala_y_exporta_node_path(self):
        r, reg, env_gh, t = self._correr(0)
        self.assertEqual(r.returncode, 0, r.stderr)
        llamadas = reg
        self.assertIn("playwright@1.63.0", llamadas)
        self.assertIn("pw install --with-deps chromium", llamadas)
        self.assertEqual(env_gh.strip(), f"NODE_PATH={t}/playwright/node_modules")

    def test_si_npm_falla_el_paso_falla(self):
        r, _, env_gh, _ = self._correr(1)
        self.assertEqual(r.returncode, 3)
        self.assertIsNone(env_gh)


if __name__ == "__main__":
    unittest.main()
