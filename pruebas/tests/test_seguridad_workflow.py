#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: test de gobernanza M-A8-19b — `.github/workflows/seguridad.yml` (informe semanal de pip-audit y ruff)
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: el workflow nuevo no puede ejecutarse antes de fusionarlo, así que se vigila lo que lo haría peligroso o inútil: permisos de solo
  lectura, timeout, ni secretos ni entornos, herramientas con versión fija, modo informe (los hallazgos no ponen el job en rojo) y los
  bloques de shell ejecutados de verdad bajo `bash -eo pipefail` con `pip-audit` y `ruff` simulados (lección 11-12: un bloque de shell nuevo
  sin su ejecución bajo pipefail muere en silencio). No cambia ningún criterio del motor.
"""
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WF = ROOT / ".github" / "workflows" / "seguridad.yml"
BASH = shutil.which("bash")


def cargar():
    return yaml.safe_load(WF.read_text(encoding="utf-8"))


def paso(doc, trozo):
    """El bloque `run:` del paso del job `informe` cuyo nombre contiene `trozo`."""
    for p in doc["jobs"]["informe"]["steps"]:
        if trozo in p.get("name", ""):
            return p["run"]
    raise AssertionError(f"sin paso «{trozo}»")


class EstaticoSeguridad(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texto = WF.read_text(encoding="utf-8")
        cls.doc = cargar()
        cls.disparos = cls.doc.get("on") or cls.doc.get(True)

    def test_solo_semanal_y_boton_nunca_pr_ni_workflow_run(self):
        self.assertEqual(set(self.disparos), {"schedule", "workflow_dispatch"})
        crons = [c["cron"] for c in self.disparos["schedule"]]
        self.assertEqual(len(crons), 1)
        self.assertRegex(crons[0], r"^\d{1,2} \d{1,2} \* \* [0-6]$", "una vez por semana: día del mes y mes libres, día de la semana fijo")

    def test_permisos_de_solo_lectura_en_workflow_y_jobs(self):
        self.assertEqual(self.doc["permissions"], {"contents": "read"})
        for nombre, job in self.doc["jobs"].items():
            with self.subTest(job=nombre):
                self.assertEqual(job["permissions"], {"contents": "read"})
                self.assertNotIn("environment", job)
                self.assertNotIn("uses", job)

    def test_todo_job_tiene_timeout_corto(self):
        for nombre, job in self.doc["jobs"].items():
            with self.subTest(job=nombre):
                self.assertIsInstance(job.get("timeout-minutes"), int)
                self.assertLessEqual(job["timeout-minutes"], 30)

    def test_sin_secretos_ni_credenciales_ni_artefactos(self):
        sin_comentarios = "\n".join(l for l in self.texto.splitlines() if not l.lstrip().startswith("#"))
        for prohibido in ("secrets.", "secrets:", "environment:", "github.token", "GH_TOKEN", "upload-artifact", "DDD_REGISTRO_APP_KEY", "R2_"):
            self.assertNotIn(prohibido, sin_comentarios)
        checkout = [p for p in self.doc["jobs"]["informe"]["steps"] if "actions/checkout" in p.get("uses", "")]
        self.assertEqual(len(checkout), 1)
        self.assertIs(checkout[0]["with"]["persist-credentials"], False)

    def test_acciones_por_sha_y_herramientas_con_version_fija(self):
        for p in self.doc["jobs"]["informe"]["steps"]:
            if "uses" in p:
                self.assertRegex(p["uses"], r"@[0-9a-f]{40}$", p["uses"])
        instalar = paso(self.doc, "Instalar")
        self.assertRegex(instalar, r"\bpip-audit==\d+\.\d+\.\d+\b")
        self.assertRegex(instalar, r"\bruff==\d+\.\d+\.\d+\b")

    def test_modo_informe_y_alcance(self):
        self.assertNotIn("continue-on-error", self.texto.replace("# ", "#"))
        ruff = paso(self.doc, "ruff sobre")
        self.assertIn("--select F,B006,S602", ruff)
        self.assertIn("--exit-zero", ruff)
        audit = paso(self.doc, "pip-audit sobre")
        self.assertIn("--no-deps", audit)
        self.assertIn("operacion/requirements*.lock", audit)
        self.assertTrue(sorted((ROOT / "operacion").glob("requirements*.lock")), "no hay locks que el glob del workflow pueda cubrir")

    def test_cada_bloque_run_pasa_bash_n(self):
        self.assertTrue(BASH, "bash es necesario para `bash -n`")
        for p in self.doc["jobs"]["informe"]["steps"]:
            if "run" in p:
                with self.subTest(paso=p.get("name")):
                    r = subprocess.run([BASH, "-n"], input=p["run"], text=True, capture_output=True)
                    self.assertEqual(r.returncode, 0, r.stderr)


def _falso(directorio: Path, nombre: str, cuerpo: str):
    f = directorio / nombre
    f.write_text("#!/usr/bin/env bash\n" + cuerpo, encoding="utf-8")
    f.chmod(f.stat().st_mode | stat.S_IXUSR)


class EjecucionBajoPipefail(unittest.TestCase):
    """Los bloques `run:` ejecutados con `bash -eo pipefail` (como los pasos con `shell: bash`) y las herramientas simuladas."""

    @classmethod
    def setUpClass(cls):
        assert BASH, "bash es necesario: los pasos del workflow son de bash (T-707: sin saltos silenciosos)"
        cls.doc = cargar()

    def ejecutar(self, bloque, falsos, locks=("requirements-a.lock", "requirements-b.lock")):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "bin").mkdir()
            (tmp / "operacion").mkdir()
            for l in locks:
                (tmp / "operacion" / l).write_text("x==1\n", encoding="utf-8")
            for nombre, cuerpo in falsos.items():
                _falso(tmp / "bin", nombre, cuerpo)
            resumen = tmp / "resumen.md"
            entorno = {**os.environ, "PATH": f"{tmp / 'bin'}:{os.environ['PATH']}", "RUNNER_TEMP": str(tmp), "GITHUB_STEP_SUMMARY": str(resumen)}
            r = subprocess.run([BASH, "-eo", "pipefail", "-c", bloque], cwd=tmp, env=entorno, text=True, capture_output=True)
            return r, (resumen.read_text(encoding="utf-8") if resumen.exists() else "")

    def test_pip_audit_con_hallazgos_no_falla_y_los_cuenta(self):
        bloque = paso(self.doc, "pip-audit sobre")
        falso = 'echo "audit $@"; [[ "$2" == *requirements-a.lock ]] && { echo "protobuf 6.31.1 PYSEC-2026-1805"; exit 1; }; exit 0\n'
        r, resumen = self.ejecutar(bloque, {"pip-audit": falso})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("RESUMEN_PIP_AUDIT locks=2 con_avisos_o_error=1", r.stdout)
        self.assertIn("::warning::pip-audit: operacion/requirements-a.lock", r.stdout)
        self.assertNotIn("requirements-b.lock termina", r.stdout)
        self.assertIn("-r operacion/requirements-a.lock --no-deps", r.stdout)
        self.assertIn("con avisos o error: 1", resumen)

    def test_pip_audit_limpio_sale_con_0(self):
        r, _ = self.ejecutar(paso(self.doc, "pip-audit sobre"), {"pip-audit": "exit 0\n"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("RESUMEN_PIP_AUDIT locks=2 con_avisos_o_error=0", r.stdout)

    def test_pip_audit_sin_locks_falla_con_error_claro(self):
        r, _ = self.ejecutar(paso(self.doc, "pip-audit sobre"), {"pip-audit": "exit 0\n"}, locks=())
        self.assertEqual(r.returncode, 1)
        self.assertIn("::error::No hay operacion/requirements*.lock", r.stdout)

    def test_ruff_con_hallazgos_no_falla_y_los_cuenta_por_regla(self):
        falso = ('echo "motor/a.py:1:8: F401 `os` imported but unused"; echo "motor/a.py:9:1: F841 Local variable `x` is assigned to but never used"; '
                 'echo "pruebas/b.py:3:8: F401 `sys` imported but unused"; echo "Found 3 errors."; exit 0\n')
        r, resumen = self.ejecutar(paso(self.doc, "ruff sobre"), {"ruff": falso})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("RESUMEN_RUFF hallazgos=3", r.stdout)
        self.assertRegex(r.stdout, r"2 : F401")
        self.assertRegex(r.stdout, r"1 : F841")
        self.assertIn("Hallazgos: 3", resumen)

    def test_ruff_sin_hallazgos_no_muere_por_el_grep_bajo_pipefail(self):
        r, _ = self.ejecutar(paso(self.doc, "ruff sobre"), {"ruff": 'echo "All checks passed!"\n'})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("RESUMEN_RUFF hallazgos=0", r.stdout)

    def test_ruff_con_error_propio_si_falla(self):
        r, _ = self.ejecutar(paso(self.doc, "ruff sobre"), {"ruff": 'echo "error: configuración inválida" >&2; exit 2\n'})
        self.assertEqual(r.returncode, 1)
        self.assertIn("::error::ruff termina con código 2", r.stdout)


if __name__ == "__main__":
    unittest.main()
