"""T-78 y T-518: allowlist de herramientas por rol (`.claude/hooks/rol_herramientas.py` y su cableado).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.2.0 · FECHA: 2026-12-12 · ESTADO: candidato
ANTERIOR: archivo/legacy/tests/test_t78_rol_herramientas_v1.1.0_20261212.py
CAMBIOS: marca de rol por hilo (4 tests, MarcaDeRolPorHilo). Antes: T-518, cuatro tests de los límites de rol: lanzar workflows solo el operador; editar documentacion/PLAN.md solo el planificador.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / ".claude" / "hooks" / "rol_herramientas.py"


def _hook(tool: str, rol: str | None = None, comando: str = "", env_rol: str | None = None,
          agente: str | None = None, ruta: str = "/tmp/x"):
    datos = {"tool_name": tool, "tool_input": {"command": comando, "file_path": ruta}}
    if agente:
        datos["agent_type"] = agente
    entrada = json.dumps(datos)
    env = {k: v for k, v in os.environ.items() if k != "DDD_ROL"}
    env.setdefault("DDD_ROL_FICHERO", "/nonexistent/rol_hilo")
    if env_rol:
        env["DDD_ROL"] = env_rol
    args = [sys.executable, str(HOOK)] + (["--rol", rol] if rol else [])
    return subprocess.run(args, input=entrada, text=True, capture_output=True, env=env, check=False)


class SoloLectura(unittest.TestCase):
    def test_herramientas_de_escritura_bloqueadas(self):
        for tool in ("Edit", "Write", "NotebookEdit", "Agent", "mcp__github__merge_pull_request",
                     "mcp__github__create_or_update_file", "mcp__github__actions_run_trigger"):
            with self.subTest(tool=tool):
                res = _hook(tool, "solo-lectura")
                self.assertEqual(res.returncode, 2, res.stderr)
                self.assertIn("Bloqueado", res.stderr)

    def test_bash_que_escribe_bloqueado(self):
        for comando in ("git commit -m x", "git push -u origin rama", "git checkout main", "git branch -D x",
                        "gh api -X POST repos/o/r/actions/workflows/f.yml/dispatches -f ref=main",
                        "gh api repos/o/r/issues/1/comments -f body=x", "gh api --method=PATCH repos/o/r",
                        "gh pr merge 3", "gh workflow run f.yml", "gh run rerun 1", "rm -rf x",
                        "echo x > f.txt", "cat a | tee b", "sed -i s/a/b/ f", "find . -delete",
                        "python3 -c 'open(1)'", "curl -X POST https://x", "ls $(rm x)",
                        "git -C repo push origin x", "xargs rm < lista"):
            with self.subTest(comando=comando):
                self.assertEqual(_hook("Bash", "solo-lectura", comando).returncode, 2, comando)

    def test_lectura_pasa(self):
        for tool in ("Read", "Grep", "Glob", "mcp__github__get_job_logs", "mcp__github__pull_request_read"):
            self.assertEqual(_hook(tool, "solo-lectura").returncode, 0, tool)
        for comando in ("git diff origin/main...HEAD", "git -C . log --oneline -5", "git show abc:f.py | head",
                        "gh api repos/o/r/pulls/3 -q .head.sha", "gh api -X GET search/code -f q=x",
                        "gh pr diff 3", "gh run view 9 --log-failed 2>&1 | grep -E 'Error' | head",
                        "cat f >/dev/null 2>&1", "jq '.a > 3' f.json", "unzip -l z.zip", "sed -n 1,5p f"):
            with self.subTest(comando=comando):
                res = _hook("Bash", "solo-lectura", comando)
                self.assertEqual(res.returncode, 0, res.stderr)


class PorAgentType(unittest.TestCase):
    """El hook global recibe `agent_type` cuando actúa un subagente (comprobado en Claude Code 2.1.319)."""

    def test_revisor_y_forense_son_solo_lectura_aunque_la_sesion_sea_operador(self):
        for agente in ("revisor", "forense"):
            with self.subTest(agente=agente):
                self.assertEqual(_hook("Bash", comando="git commit -m x", agente=agente).returncode, 2)
                self.assertEqual(_hook("Bash", comando="echo x > f", agente=agente, env_rol="operador").returncode, 2)
                self.assertEqual(_hook("Bash", comando="git log -1", agente=agente).returncode, 0)

    def test_otros_subagentes_no_heredan_solo_lectura(self):
        self.assertEqual(_hook("Bash", comando="git commit -m x", agente="Explore").returncode, 0)


class Operador(unittest.TestCase):
    def test_operador_no_edita_y_si_lanza(self):
        for tool in ("Edit", "Write", "NotebookEdit"):
            self.assertEqual(_hook(tool, env_rol="operador").returncode, 2, tool)
        lanzar = "gh api -X POST repos/o/r/actions/workflows/f.yml/dispatches -f ref=main"
        self.assertEqual(_hook("Bash", env_rol="operador", comando=lanzar).returncode, 0)

    def test_sin_rol_no_restringe(self):
        for tool in ("Edit", "Write"):
            self.assertEqual(_hook(tool).returncode, 0, tool)


LANZAR = (
    "gh workflow run f.yml",
    "gh api -X POST repos/o/r/actions/workflows/f.yml/dispatches -f ref=main",
    'gh api --method POST repos/o/r/actions/workflows/f.yml/dispatches -f "inputs[k]=v"',
    "cd x && gh workflow run f.yml -f k=v",
    "gh api -X POST repos/o/r/dispatches -f event_type=x",
)
SIN_ROL_DE_OPERADOR = (None, "planificador", "coordinador", "implementador", "solo-lectura")
PLAN = "documentacion/PLAN.md"


class LimitesDeRol(unittest.TestCase):
    """T-518: los límites solo restringen; ningún rol gana autoridad."""

    def test_sin_rol_de_operador_no_lanza_workflow(self):
        for rol in SIN_ROL_DE_OPERADOR:
            for comando in LANZAR:
                with self.subTest(rol=rol, comando=comando):
                    res = _hook("Bash", env_rol=rol, comando=comando)
                    self.assertEqual(res.returncode, 2, res.stderr)
            with self.subTest(rol=rol, tool="mcp__github__actions_run_trigger"):
                self.assertEqual(_hook("mcp__github__actions_run_trigger", env_rol=rol).returncode, 2)
        # el rol por --rol y el de subagente tampoco lanzan
        self.assertEqual(_hook("Bash", rol="planificador", comando=LANZAR[0]).returncode, 2)
        self.assertEqual(_hook("Bash", comando=LANZAR[0], agente="revisor").returncode, 2)

    def test_operador_sigue_lanzando_y_leer_runs_no_se_bloquea(self):
        for comando in LANZAR:
            with self.subTest(comando=comando):
                self.assertEqual(_hook("Bash", env_rol="operador", comando=comando).returncode, 0, comando)
        self.assertEqual(_hook("mcp__github__actions_run_trigger", env_rol="operador").returncode, 0)
        for rol in (None, "planificador", "operador"):
            for comando in ("gh run list", "gh run view 9", "gh api repos/o/r/actions/runs/9",
                            "gh api -X GET repos/o/r/actions/workflows/f.yml/runs", "gh workflow view f.yml"):
                with self.subTest(rol=rol, comando=comando):
                    self.assertEqual(_hook("Bash", env_rol=rol, comando=comando).returncode, 0, comando)

    def test_sin_rol_de_planificador_no_edita_el_plan(self):
        rutas = (PLAN, "./" + PLAN, str(ROOT / PLAN), "docs/../documentacion/PLAN.md")
        for rol in (None, "operador", "coordinador", "implementador", "solo-lectura"):
            for tool in ("Edit", "MultiEdit", "Write", "NotebookEdit"):
                for ruta in rutas:
                    with self.subTest(rol=rol, tool=tool, ruta=ruta):
                        self.assertEqual(_hook(tool, env_rol=rol, ruta=ruta).returncode, 2)
            for comando in ("sed -i s/a/b/ documentacion/PLAN.md", "echo x >> documentacion/PLAN.md", "cat a | tee documentacion/PLAN.md",
                            "git checkout origin/main -- documentacion/PLAN.md"):
                with self.subTest(rol=rol, comando=comando):
                    self.assertEqual(_hook("Bash", env_rol=rol, comando=comando).returncode, 2, comando)

    def test_planificador_edita_el_plan_y_todos_leen_y_editan_lo_demas(self):
        for tool in ("Edit", "MultiEdit", "Write"):
            self.assertEqual(_hook(tool, env_rol="planificador", ruta=PLAN).returncode, 0, tool)
        self.assertEqual(_hook("Bash", env_rol="planificador", comando="sed -i s/a/b/ documentacion/PLAN.md").returncode, 0)
        for rol in (None, "operador", "planificador", "solo-lectura"):
            for comando in ("grep T-518 documentacion/PLAN.md", "cat documentacion/PLAN.md | head -5", "sed -n 1,5p documentacion/PLAN.md"):
                with self.subTest(rol=rol, comando=comando):
                    self.assertEqual(_hook("Bash", env_rol=rol, comando=comando).returncode, 0, comando)
        for ruta in ("docs/PLAN_antiguo.md", "documentacion/registro/PLAN.md.txt", "motor/herramientas/x.py"):
            for rol in (None, "planificador"):
                with self.subTest(rol=rol, ruta=ruta):
                    self.assertEqual(_hook("Edit", env_rol=rol, ruta=ruta).returncode, 0, ruta)


class MarcaDeRolPorHilo(unittest.TestCase):
    """Los hilos de un mismo entorno declaran su rol en un fichero local."""

    def _con_marca(self, rol, comando, **kw):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "rol_hilo"
            f.write_text(rol + "\n", encoding="utf-8")
            env = {**os.environ, "DDD_ROL_FICHERO": str(f)}
            env.pop("DDD_ROL", None)
            env.update(kw.get("env", {}))
            datos = {"tool_name": "Bash", "tool_input": {"command": comando}}
            return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(datos), text=True,
                                  capture_output=True, env=env, check=False)

    def test_marca_operador_lanza_y_otras_no(self):
        self.assertEqual(self._con_marca("operador", LANZAR[0]).returncode, 0)
        self.assertEqual(self._con_marca("planificador", LANZAR[0]).returncode, 2)

    def test_marca_planificador_edita_el_plan_y_operador_no(self):
        cmd = "echo x >> documentacion/PLAN.md"
        self.assertEqual(self._con_marca("planificador", cmd).returncode, 0)
        self.assertEqual(self._con_marca("operador", cmd).returncode, 2)

    def test_ddd_rol_manda_sobre_la_marca(self):
        self.assertEqual(self._con_marca("planificador", LANZAR[0], env={"DDD_ROL": "operador"}).returncode, 0)

    def test_marca_de_otro_hilo_o_rol_desconocido_no_vale(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            marcas = Path(d) / ".claude" / "rol_hilo"
            marcas.mkdir(parents=True)
            (marcas / "hiloA").write_text("operador\n")
            hook = Path(d) / ".claude" / "hooks"
            hook.mkdir()
            copia = hook / "rol_herramientas.py"
            copia.write_text(HOOK.read_text(encoding="utf-8"), encoding="utf-8")
            env = {k: v for k, v in os.environ.items() if k not in ("DDD_ROL", "DDD_ROL_FICHERO")}

            def lanza(sid):
                datos = {"tool_name": "Bash", "session_id": sid, "tool_input": {"command": LANZAR[0]}}
                return subprocess.run([sys.executable, str(copia)], input=json.dumps(datos), text=True,
                                      capture_output=True, env=env, check=False).returncode
            self.assertEqual(lanza("hiloA"), 0)
            self.assertEqual(lanza("hiloB"), 2)
            self.assertEqual(lanza(None), 2)
            (marcas / "hiloC").write_text("implementador\n")
            self.assertEqual(lanza("hiloC"), 2)

    def test_sin_marca_ni_rol_sigue_bloqueando_el_lanzamiento(self):
        self.assertEqual(_hook("Bash", comando=LANZAR[0]).returncode, 2)


class Cableado(unittest.TestCase):
    def _frontmatter(self, nombre):
        texto = (ROOT / ".claude" / "agents" / f"{nombre}.md").read_text(encoding="utf-8")
        return yaml.safe_load(texto.split("---")[1])

    def test_subagentes_con_allowlist(self):
        for nombre in ("revisor", "forense"):
            with self.subTest(agente=nombre):
                fm = self._frontmatter(nombre)
                self.assertEqual([t.strip() for t in fm["tools"].split(",")], ["Read", "Grep", "Glob", "Bash"])
                denegadas = {t.strip() for t in fm["disallowedTools"].split(",")}
                self.assertLessEqual({"Edit", "Write", "NotebookEdit", "Agent"}, denegadas)

    def test_settings_cablea_operador_y_deniega(self):
        d = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
        self.assertIn("mcp__github__create_repository", d["permissions"]["deny"])
        self.assertIn("mcp__github__fork_repository", d["permissions"]["deny"])
        # T-411 (propietario, 17-11): solo comunicación entre sesiones, lista cerrada; nada más se amplía.
        self.assertEqual(
            sorted(d["permissions"].get("allow", [])),
            sorted([
                "mcp__claude-code-remote__send_message",
                "mcp__claude-code-remote__get_session",
                "mcp__claude-code-remote__list_sessions",
                "mcp__claude-code-remote__list_events",
                "mcp__claude-code-remote__get_event",
                "ReadNotifications",
            ]),
        )
        prohibidas = ("create_session", "archive_session", "merge", "dispatch", "trigger", "Bash", "Edit", "Write",
                      "Artifact", "update_environment", "create_environment", "push")
        for regla in d["permissions"]["allow"]:
            for p in prohibidas:
                self.assertNotIn(p, regla, f"allow no puede incluir {p}: {regla}")
        entradas = {m["matcher"]: [h["command"] for h in m["hooks"]] for m in d["hooks"]["PreToolUse"]}
        self.assertTrue(any("guardia_git.py" in c for c in entradas["Bash"]))
        self.assertTrue(any("rol_herramientas.py" in c for c in entradas["*"]))


if __name__ == "__main__":
    unittest.main()
