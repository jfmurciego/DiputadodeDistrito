#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: test de la CI por niveles (T-583, D-232; diseño T-547) en «P90 Automático» 1.6.0
VERSIÓN: 1.0.2
CAMBIOS: 1.0.2 (T-770): el job `documentacion` reparte en 3 grupos (`doc_grupo_3`, matriz [1, 2, 3]); las comprobaciones leen los tres. El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t583_ci_niveles_v1.0.1_20261208.py
CAMBIOS: 1.0.1 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR (1.0.1): archivo/legacy/tests/test_t583_ci_niveles_v1.0.1_20261208.py
ANTERIOR (1.0.0): archivo/legacy/tests/test_t583_ci_niveles_v1.0.0_20261207.py
FECHA: 2026-12-07
ANTERIOR (1.0.0): ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: una PR solo de documentación pasa el nivel 1 (los módulos que leen la documentación, en 2 grupos) y un push a `main`
  solo de documentación pasa solo el guardián (opción M). El riesgo grave es un clasificador que deje pasar código por el
  nivel 1: estos tests ejecutan los bloques reales del workflow con `bash -eo pipefail` (como `shell: bash` en GitHub),
  con controles negativos y los casos de fallo cerrado (rc 1 y rc 2 de `grep`, sin base, reparto fallido, grupo vacío).
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WF = ROOT / ".github" / "workflows" / "p90-automatico.yml"


def cargar():
    return yaml.safe_load(WF.read_text(encoding="utf-8"))


def bash(bloque, env, cwd=None):
    return subprocess.run(["bash", "-eo", "pipefail", "-c", bloque], cwd=cwd, env=env, capture_output=True, text=True)


class Clasificador(unittest.TestCase):
    """Ejecuta el paso real de `cambios` en un repositorio temporal con un `pruebas/tests/` mínimo."""

    LECTOR = 'TEXTO = (ROOT / "documentacion/PLAN.md").read_text()\n'

    def clasificar(self, evento, ficheros, *, actor="persona", base="HEAD~1", lectores=True, repartidor=True, env_extra=None):
        paso = next(s for s in cargar()["jobs"]["cambios"]["steps"] if s.get("id") == "f")
        with tempfile.TemporaryDirectory() as raw:
            repo = Path(raw)
            run = lambda *a: subprocess.run(a, cwd=repo, check=True, capture_output=True, text=True)
            run("git", "init", "-q"); run("git", "config", "user.email", "a@b"); run("git", "config", "user.name", "a")
            (repo / "pruebas/tests").mkdir(parents=True); (repo / "motor/herramientas").mkdir(parents=True)
            if repartidor:
                shutil.copy(ROOT / "motor/herramientas" / "repartir_tests.py", repo / "motor/herramientas" / "repartir_tests.py")
            shutil.copy(ROOT / "pruebas/tests" / "tiempos_ci.json", repo / "pruebas/tests" / "tiempos_ci.json")
            (repo / "pruebas/tests" / "test_lee_docs.py").write_text(self.LECTOR if lectores else "x = 1\n")
            (repo / "pruebas/tests" / "test_lee_claude.py").write_text('R = ROOT / ".claude/rules/workflows.md"\n' if lectores else "y = 1\n")
            (repo / "pruebas/tests" / "test_codigo.py").write_text("import herramientas\n")
            (repo / "pruebas/tests" / "test_partes.py").write_text('P = ROOT / "documentacion" / "PLAN.md"\n' if lectores else "v = 1\n")
            (repo / "pruebas/tests" / "_ayudante.py").write_text('R = ROOT / ".claude" / "rules"\n' if lectores else "u = 1\n")
            (repo / "pruebas/tests" / "test_usa_ayudante.py").write_text("from tests import _ayudante\n")
            (repo / "pruebas/tests" / "test_t220_renombrado.py").write_text("z = 1\n")
            (repo / "pruebas/tests" / "test_r015_invariantes.py").write_text("w = 1\n")
            run("git", "add", "-A"); run("git", "commit", "-qm", "0")
            for f in ficheros:
                p = repo / f; p.parent.mkdir(parents=True, exist_ok=True); p.write_text("1")
            run("git", "add", "-A"); run("git", "commit", "-qm", "1", "--allow-empty")
            out = repo / "salida.txt"; out.write_text("")
            env = {**os.environ, **{k: str(v) for k, v in (paso.get("env") or {}).items() if "${{" not in str(v)},
                   "EVENTO": evento, "ACTOR": actor, "BASE": base, "GITHUB_SHA": "HEAD", "GITHUB_OUTPUT": str(out), **(env_extra or {})}
            r = bash(paso["run"], env, cwd=repo)
            self.assertEqual(r.returncode, 0, r.stderr)
            return dict(l.split("=", 1) for l in out.read_text().splitlines() if "=" in l)

    def test_pr_solo_de_documentacion_nivel_1_con_lectores_y_barridos(self):
        for ficheros in (["docs/ESTUDIOS/a.md"], ["CLAUDE.md"], [".claude/rules/workflows.md", ".claude/skills/x/SKILL.md"],
                         ["archivo/legacy/docs/a.md", "documentacion/registro/2026-11-30_x.md"], ["docs/datos.json"]):
            with self.subTest(ficheros=ficheros):
                o = self.clasificar("pull_request", ficheros)
                self.assertEqual((o["documentacion"], o["robot"], o["web"]), ("true", "false", "false"))
                grupos = [o["doc_grupo_1"].split(), o["doc_grupo_2"].split(), o["doc_grupo_3"].split()]
                todos = sorted(grupos[0] + grupos[1] + grupos[2])
                self.assertEqual(todos, ["test_lee_claude", "test_lee_docs", "test_partes", "test_r015_invariantes", "test_t220_renombrado", "test_usa_ayudante"])
                self.assertTrue(all(grupos))  # tres grupos, ninguno vacío, sin repetidos
                self.assertNotIn("test_codigo", todos)

    def test_control_negativo_todo_lo_demas_bateria_completa(self):
        casos = {
            "docs + código": ("pull_request", ["docs/a.md", "motor/herramientas/x.py"]),
            "docs + test": ("pull_request", ["docs/a.md", "pruebas/tests/test_x.py"]),
            "hook": ("pull_request", [".claude/hooks/guardia_git.py"]),
            "ajustes de .claude": ("pull_request", [".claude/settings.json"]),
            "agente": ("pull_request", [".claude/agents/revisor.md"]),
            "script en reglas": ("pull_request", [".claude/rules/x.py"]),
            "workflow": ("pull_request", ["docs/a.md", ".github/workflows/p90-automatico.yml"]),
            "legacy no md": ("pull_request", ["archivo/legacy/docs/a.py"]),
            "README": ("pull_request", ["README.md"]),
            "visor": ("pull_request", ["web/visor/v3/v3.js"]),
            "código en docs": ("pull_request", ["docs/ESTUDIOS/x.py"]),
            "script en docs": ("push", ["documentacion/registro/x.sh"]),
            "js en docs": ("pull_request", ["docs/a.js"]),
            "push de código": ("push", ["docs/a.md", "motor/modulos/x.py"]),
        }
        for nombre, (evento, ficheros) in casos.items():
            with self.subTest(nombre):
                o = self.clasificar(evento, ficheros)
                self.assertEqual((o["documentacion"], o["doc_grupo_1"], o["doc_grupo_2"]), ("false", "", ""))
                self.assertEqual(o["robot"], "false")

    def test_sin_base_o_diff_vacio_bateria_completa(self):
        for base, ficheros in (("", ["docs/a.md"]), ("0" * 40, ["docs/a.md"]), ("HEAD~1", [])):
            with self.subTest(base=base, ficheros=ficheros):
                for evento in ("pull_request", "push"):
                    o = self.clasificar(evento, ficheros, base=base)
                    self.assertEqual((o["documentacion"], o["robot"]), ("false", "false"))

    def test_nocturna_sin_cambio(self):
        o = self.clasificar("schedule", ["docs/a.md"], base="")
        self.assertEqual((o["documentacion"], o["robot"]), ("false", "false"))

    def test_falla_cerrado_grep_rc_1_rc_2_y_reparto_roto(self):
        self.assertEqual(self.clasificar("pull_request", ["docs/a.md"], lectores=False)["documentacion"], "false")  # rc 1: ningún lector
        self.assertEqual(self.clasificar("pull_request", ["docs/a.md"], env_extra={"RUTAS_DOC": "("})["documentacion"], "false")  # rc 2
        self.assertEqual(self.clasificar("pull_request", ["docs/a.md"], env_extra={"LECTORES_DOC": "("})["documentacion"], "false")
        self.assertEqual(self.clasificar("pull_request", ["docs/a.md"], repartidor=False)["documentacion"], "false")

    def test_push_solo_de_documentacion_solo_guardian_opcion_m(self):
        for actor in ("persona", "ddd-registro[bot]"):
            with self.subTest(actor=actor):
                o = self.clasificar("push", ["documentacion/PLAN.md", "CLAUDE.md"], actor=actor)
                self.assertEqual((o["documentacion"], o["robot"], o["doc_grupo_1"]), ("true", "true", ""))

    def test_push_de_robot_del_registro_sigue_igual(self):
        o = self.clasificar("push", ["documentacion/registro/x.md", "documentacion/REGISTRO_DE_CAMBIOS.md"], actor="ddd-registro[bot]")
        self.assertEqual((o["robot"], o["documentacion"]), ("true", "false"))  # estado_vivo corre como antes


def lee_la_documentacion(ruta):
    """Detector independiente del `grep` del workflow (AST): alguna cadena es «docs» o «documentacion», empieza por «docs/»,
    «documentacion/» o «archivo/docs/», cita «/docs/», «CLAUDE.md» o «.claude», también como trozo de una ruta compuesta
    (ROOT / "docs" / …) o de un f-string. T-750b2: la documentación vive en documentacion/ y archivo/docs/."""
    import ast
    for n in ast.walk(ast.parse(ruta.read_text(encoding="utf-8"))):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            v = n.value
            if v in ("docs", "documentacion") or v.startswith(("docs/", "documentacion/", "archivo/docs/")) or "/docs/" in v or "CLAUDE.md" in v or v == ".claude" or ".claude/" in v:
                return True
    return False


def importados(ruta):
    import ast
    nombres = set()
    for n in ast.walk(ast.parse(ruta.read_text(encoding="utf-8"))):
        if isinstance(n, ast.Import):
            nombres |= {a.name.rsplit(".", 1)[-1] for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            nombres |= {a.name for a in n.names} | ({n.module.rsplit(".", 1)[-1]} if n.module else set())
    return nombres


class ControlLectores(Clasificador):
    """Todo módulo de pruebas/tests/ que lee la documentación, por literal o por partes, o a través de un ayudante, cae en el nivel 1."""

    def test_todo_lector_real_de_la_documentacion_entra_en_el_nivel_1(self):
        reales = sorted((ROOT / "pruebas/tests").glob("*.py"))
        ayudantes = {p.stem for p in reales if not p.name.startswith("test_") and lee_la_documentacion(p)}
        esperados = {p.stem for p in reales if p.name.startswith("test_")
                     and (lee_la_documentacion(p) or importados(p) & ayudantes)}
        sys.path.insert(0, str(ROOT / "motor/herramientas"))
        from repartir_tests import EXCLUIDOS_DESCUBRIMIENTO  # T-766: los excluidos los ejecuta su envoltorio, no el job `documentacion`
        esperados -= {n[:-3] for n in EXCLUIDOS_DESCUBRIMIENTO}
        self.assertIn("test_corte_5_0_0_equivalencias", esperados)  # usa ROOT / "docs" / …: control de que el detector no es vacío
        self.assertIn("test_m05_real_repro_evidence", esperados)
        paso = next(s for s in cargar()["jobs"]["cambios"]["steps"] if s.get("id") == "f")
        with tempfile.TemporaryDirectory() as raw:
            repo = Path(raw)
            run = lambda *a: subprocess.run(a, cwd=repo, check=True, capture_output=True, text=True)
            run("git", "init", "-q"); run("git", "config", "user.email", "a@b"); run("git", "config", "user.name", "a")
            (repo / "pruebas/tests").mkdir(parents=True); (repo / "motor/herramientas").mkdir(parents=True)
            for p in reales:
                shutil.copy(p, repo / "pruebas/tests" / p.name)
            shutil.copy(ROOT / "pruebas/tests" / "tiempos_ci.json", repo / "pruebas/tests" / "tiempos_ci.json")
            shutil.copy(ROOT / "motor/herramientas" / "repartir_tests.py", repo / "motor/herramientas" / "repartir_tests.py")
            run("git", "add", "-A"); run("git", "commit", "-qm", "0")
            (repo / "docs").mkdir(); (repo / "docs" / "a.md").write_text("1")
            run("git", "add", "-A"); run("git", "commit", "-qm", "1")
            out = repo / "salida.txt"; out.write_text("")
            env = {**os.environ, **{k: str(v) for k, v in (paso.get("env") or {}).items() if "${{" not in str(v)},
                   "EVENTO": "pull_request", "ACTOR": "persona", "BASE": "HEAD~1", "GITHUB_SHA": "HEAD", "GITHUB_OUTPUT": str(out)}
            r = bash(paso["run"], env, cwd=repo)
            self.assertEqual(r.returncode, 0, r.stderr)
            o = dict(l.split("=", 1) for l in out.read_text().splitlines() if "=" in l)
        self.assertEqual(o["documentacion"], "true")
        elegidos = set(o["doc_grupo_1"].split()) | set(o["doc_grupo_2"].split()) | set(o["doc_grupo_3"].split())
        self.assertEqual(sorted(esperados - elegidos), [], "lectores de la documentación fuera del nivel 1")

    def test_el_detector_ve_las_rutas_por_partes(self):
        with tempfile.TemporaryDirectory() as raw:
            for texto, lee in (('ROOT / "docs" / "PLAN.md"', True), ('ROOT / "documentacion" / "PLAN.md"', True), ("f'{R}/docs/x.md'", True), ('R / ".claude" / "rules"', True),  # mudanza:sitio
                               ('"CLAUDE.md"', True), ('"documentacion_publica/a.md"', False), ('"docs_viejos"', False)):  # mudanza:sitio
                f = Path(raw) / "t.py"; f.write_text(f"x = {texto}\n")
                self.assertEqual(lee_la_documentacion(f), lee, texto)


class Jobs(unittest.TestCase):
    def test_condiciones(self):
        j = cargar()["jobs"]
        self.assertIn("needs.cambios.outputs.documentacion != 'true'", j["suite"]["if"])
        self.assertIn("needs.cambios.outputs.documentacion != 'true'", j["estado_vivo"]["if"])
        self.assertEqual(j["documentacion"]["if"],
                         "${{ github.event_name == 'pull_request' && needs.cambios.outputs.documentacion == 'true' }}")
        self.assertEqual(j["documentacion"]["permissions"], {"contents": "read"})
        self.assertEqual(j["documentacion"]["strategy"]["matrix"]["grupo"], [1, 2, 3])
        self.assertIn("documentacion", j["pruebas"]["needs"])
        self.assertTrue(j["pruebas"]["if"].startswith("${{ always() && "))

    def test_pruebas_exige_documentacion_en_verde(self):
        run = next(s for s in cargar()["jobs"]["pruebas"]["steps"] if s["name"].startswith("Agregar"))["run"]
        casos = {  # (suite, robot, es_doc, documentacion) -> rc
            ("skipped", "false", "true", "success"): 0, ("skipped", "false", "true", "failure"): 1,
            ("skipped", "false", "true", "skipped"): 1, ("skipped", "false", "true", "cancelled"): 1,
            ("skipped", "false", "false", "success"): 1, ("skipped", "false", "false", "skipped"): 1,
            ("skipped", "true", "true", "skipped"): 0,  # push a main solo de documentación (opción M)
            ("success", "false", "false", "skipped"): 0, ("failure", "false", "false", "skipped"): 1,
            ("failure", "false", "true", "success"): 1,
        }
        for (suite, robot, es_doc, doc), rc in casos.items():
            env = {**os.environ, "GUARDIAN": "success", "CAMBIOS": "success", "SUITE": suite, "ROBOT": robot, "ES_WEB": "false",
                   "WEB": "skipped", "CONTRATOS": "skipped", "DOCS": "skipped", "PRODUCTOS": "skipped", "ES_DOC": es_doc, "DOCUMENTACION": doc}
            r = bash(run, env)
            self.assertEqual(r.returncode, rc, ((suite, robot, es_doc, doc), r.stdout))

    def test_paso_de_documentacion_con_docker_simulado(self):
        paso = cargar()["jobs"]["documentacion"]["steps"][-1]
        self.assertEqual(paso["shell"], "bash")
        with tempfile.TemporaryDirectory() as raw:
            d = Path(raw)
            docker = d / "docker"
            docker.write_text('#!/bin/bash\necho "$@" > "$SALIDA"\nexit "${RC_DOCKER:-0}"\n'); docker.chmod(0o755)
            base = {**os.environ, "PATH": f"{d}:{os.environ['PATH']}", "SALIDA": str(d / "args"), "GITHUB_SHA": "abc"}
            r = bash(paso["run"], {**base, "MODULOS": "test_a test_b"}, cwd=d)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            args = (d / "args").read_text().split()
            self.assertEqual(args[-4:], ["unittest", "-v", "test_a", "test_b"])
            self.assertIn("PYTHONPATH=/app/motor:/app/pruebas:/app/pruebas/tests", args)  # T-754: los paquetes del motor viven en motor/
            self.assertNotEqual(bash(paso["run"], {**base, "MODULOS": ""}, cwd=d).returncode, 0)  # grupo vacío: falla cerrado
            self.assertNotEqual(bash(paso["run"], {**base, "MODULOS": "test_a", "RC_DOCKER": "1"}, cwd=d).returncode, 0)


if __name__ == "__main__":
    unittest.main()
