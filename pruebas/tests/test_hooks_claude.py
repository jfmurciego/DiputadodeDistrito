"""Pruebas del hook de Claude Code `.claude/hooks/guardia_git.py` (caso que bloquea y caso que pasa)."""
from __future__ import annotations

import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / ".claude" / "hooks" / "guardia_git.py"
OPEN, SEP, CLOSE = "<" * 7, "=" * 7, ">" * 7


def _hook(comando: str, cwd: Path | None = None, tool: str = "Bash") -> subprocess.CompletedProcess[str]:
    entrada = json.dumps({"tool_name": tool, "tool_input": {"command": comando}})
    return subprocess.run([sys.executable, str(HOOK)], input=entrada, text=True,
                          capture_output=True, cwd=cwd, check=False)


@unittest.skipUnless(HOOK.is_file() and shutil.which("git"), "hook o git no disponibles en este entorno")
class GuardiaGit(unittest.TestCase):
    def test_push_forzado_bloqueado(self):
        for comando in ("git push --force origin main", "git push -f", "git push -uf origin x",
                        "git push --force-with-lease origin x", "git push origin +main",
                        "cd repo && git -C . push --force"):
            with self.subTest(comando=comando):
                res = _hook(comando)
                self.assertEqual(res.returncode, 2, res.stderr)
                self.assertIn("push forzado", res.stderr)

    def test_push_normal_y_otras_herramientas_pasan(self):
        self.assertEqual(_hook("git push -u origin claude/rama").returncode, 0)
        self.assertEqual(_hook("echo git push --force", tool="Read").returncode, 0)
        self.assertEqual(_hook("ls -f").returncode, 0)

    def test_commit_con_marcas_bloqueado_y_limpio_pasa(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            git = lambda *a: subprocess.run(["git", "-C", tmp, *a], check=True, capture_output=True)
            git("init", "-q")
            (repo / "limpio.md").write_text(f"Título\n{SEP}\n", encoding="utf-8")
            git("add", "limpio.md")
            self.assertEqual(_hook("git commit -m ok", cwd=repo).returncode, 0)
            (repo / "roto.md").write_text(f"{OPEN} HEAD\na\n{SEP}\nb\n{CLOSE} main\n", encoding="utf-8")
            git("add", "roto.md")
            res = _hook("git add -A && git commit -m roto", cwd=repo)
            self.assertEqual(res.returncode, 2)
            self.assertIn("roto.md:1", res.stderr)
            # Con -a se mira la copia de trabajo aunque no esté preparada.
            git("rm", "-q", "--cached", "roto.md")
            git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "base")
            (repo / "limpio.md").write_text(f"{OPEN} HEAD\n", encoding="utf-8")
            self.assertEqual(_hook("git commit -am x", cwd=repo).returncode, 2)
            self.assertEqual(_hook("git commit -m x", cwd=repo).returncode, 0)


def _modulo():
    """El hook como módulo (para recorrer listas largas sin lanzar un proceso por orden)."""
    spec = importlib.util.spec_from_file_location("guardia_git_bajo_prueba", HOOK)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class GuardiaGitEvasiones(unittest.TestCase):
    """M-A9GOB-08 (auditoría 18-12, H-A9GOB-04): las órdenes de la auditoría que antes salían con 0 ahora salen con 2, las que ya se
    bloqueaban siguen y el flujo normal del repositorio no se toca (un falso positivo para al agente)."""

    # Los 7 casos que la auditoría midió con salida 0 (literales de H-A9GOB-04).
    EVASIONES = (
        'bash -c "git push --force origin main"',
        'sh -c "git push -f origin main"',
        'eval "git push --force"',
        "git push --delete origin main",
        "git push origin :main",
        "git reset --hard origin/main",
        "git -c alias.p=push p -f",
    )
    # Los 4 que ya salían con 2.
    YA_BLOQUEADAS = ("git push --force origin main", "git push origin +main", "git push -f", "git push --force-with-lease origin x")
    # El resto de lo que pide M-A9GOB-08 y variantes de la misma familia.
    DESTRUCTIVAS = (
        "git clean -fd", "git clean -fdx", "git clean --force -d", "git branch -D rama", "git branch -df rama",
        "git branch --delete --force rama", "git push -d origin rama", "git push -ud origin rama", "git push origin --delete rama",
        "git reset --hard", "git reset --hard HEAD~1", "git -C /tmp/x reset --hard",
        "gh api -X DELETE repos/o/r/git/refs/heads/x", "gh api repos/o/r/actions/runs/1 --method DELETE", "gh api -XDELETE repos/o/r",
        "gh api --method=delete repos/o/r/releases/1",
    )
    # Anidamiento, envoltorios y encadenados.
    ANIDADAS = (
        "echo $(git push --force)", "x=`git reset --hard`", 'git fetch && bash -lc "git fetch; git push -f origin x"',
        "sudo git push --force", "env FOO=1 git reset --hard", "command git push -f", "nohup git push --delete origin x &",
        "git branch | xargs git branch -D", "bash -c \"bash -c 'git reset --hard'\"", "(git push --force)",
        "if true; then git push -f; fi", "git status; git reset --hard", "git commit -m x && git reset --hard HEAD~1",
        "timeout 20 git push --force", "bash <<'EOF'\ngit reset --hard\nEOF", "git log | head -1\ngit reset --hard HEAD~1",
        "git push origin --forc", "git reset --har HEAD~1", "diff <(git push --delete origin x) /dev/null",
    )
    # Órdenes del flujo normal (CLAUDE.md, reglas, skills, integrador, auditoría): ninguna se bloquea.
    NORMALES = (
        "git push origin rama", "git push -u origin claude/rama", "git push -q -u origin \"$(cat /tmp/impl/p18/RAMA)\" 2>&1 | tail -3",
        "git reset --soft HEAD~1", "git reset HEAD fichero", "git reset", "git fetch", "git fetch -q origin main", "git fetch --unshallow origin",
        "git checkout -q -B \"claude/x-1\" origin/main", "git checkout origin/rama -- ruta", "git apply --3way --index /tmp/impl/p/parche.diff",
        "git apply --check x.diff", "git worktree remove /tmp/x", "git worktree remove --force /tmp/x", "git worktree add -f /tmp/x base --detach",
        "git revert --no-commit abc", "git merge origin/main", "git merge-base --is-ancestor a b", "git diff a...b", "git commit -am \"msg\"",
        "git commit --amend --no-edit", "git rebase origin/main", "git stash", "git stash pop", "git branch", "git branch -vv", "git branch -d rama",
        "git branch -m a b", "git clean -n", "git clean -nd", "git clean -fdn", "git tag -d v1", "git restore --staged x", "git switch -c rama",
        "git push --dry-run", "git push --follow-tags origin main", "git push origin HEAD:refs/heads/dev-x", "git push origin rama:rama2",
        "git add -A && git diff --cached --binary base > /tmp/impl/p18/parche.diff", "git archive origin/main | tar -x -C /tmp/x",
        "git push origin x 2>&1 | tail -3", "git commit -q -m \"msg\" 2>/dev/null || true", "git log --oneline -5 && git status --short | head",
        "gh api -X POST repos/o/r/actions/workflows/f.yml/dispatches -f ref=main -f \"inputs[k]=v\"", "gh api repos/o/r/pulls/1 -X PATCH -f base=main",
        "gh api repos/o/r/commits", "gh run view 1 --log-failed | grep -E \"::error|Traceback\"", "bash -c \"git status\"", "sh -c 'git fetch origin && git log -1'",
        "time git status", "git config alias.x \"!echo hi\"", "ls -f", "git", "eval \"echo hola\"",
    )
    # Texto que menciona lo peligroso sin ejecutarlo: mensajes, comillas simples, heredocs de datos, comentarios de PR.
    SOLO_TEXTO = (
        'git commit -m "Endurece el hook: bloquea git push --delete y git reset --hard (M-A9GOB-08)"',
        "git commit -F - <<'EOF'\ntitulo\n\ngit reset --hard\ngit push --force\nno es una orden: don't\nEOF\ngit log -1",
        "git commit -q -F - <<MSG\n$(cat /tmp/x/TITULO)\n\nresumen\nMSG",
        "git commit -m \"$(cat <<'EOF'\nmensaje con git reset --hard\nit's fine\nEOF\n)\"",
        'gh pr create --title "x" --body "no usar git reset --hard"', "echo git push --force", "echo '$(git push --force)'",
        'grep -rn "reset --hard" .', "git push origin rama && echo \"listo: nada de git reset --hard\"", 'echo "bash -c \'git reset --hard\'"',
        "cat <<EOF > /tmp/x.sh\ngit reset --hard\nEOF", "python3 - <<'PY'\nprint('git reset --hard')\nPY",
    )

    @classmethod
    def setUpClass(cls):
        # Sin saltos silenciosos (T-707): el hook tiene que existir y git es un requisito de la imagen de CI (operacion/Dockerfile), no una condición.
        assert HOOK.is_file(), f"falta el hook {HOOK}"
        assert shutil.which("git"), "git es necesario para probar los alias de la configuración"
        cls.mod = _modulo()
        # Hermético: `git commit` mira el índice del directorio actual (marcas de conflicto); se evalúa en un repositorio vacío y no en el que
        # tenga el que ejecuta la prueba (con muchos ficheros en el índice tardaba 6 s, y un fichero con «=======» daría un falso rojo).
        cls._tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._tmp.cleanup)
        subprocess.run(["git", "init", "-q", cls._tmp.name], check=True, capture_output=True)
        cls.addClassCleanup(os.chdir, os.getcwd())
        os.chdir(cls._tmp.name)

    def test_las_siete_evasiones_de_la_auditoria_salen_con_2(self):
        self.assertEqual(len(self.EVASIONES), 7)
        for comando in self.EVASIONES:
            with self.subTest(comando=comando):
                res = _hook(comando)
                self.assertEqual(res.returncode, 2, res.stderr)
                self.assertIn("guardia_git.py", res.stderr)

    def test_las_cuatro_ya_bloqueadas_siguen_con_2(self):
        for comando in self.YA_BLOQUEADAS:
            with self.subTest(comando=comando):
                res = _hook(comando)
                self.assertEqual(res.returncode, 2, res.stderr)
                self.assertIn("push forzado", res.stderr)

    def test_destructivas_y_anidadas_bloqueadas(self):
        for comando in self.DESTRUCTIVAS + self.ANIDADAS:
            with self.subTest(comando=comando):
                self.assertIsNotNone(self.mod.evaluar(comando), comando)

    def test_el_flujo_normal_no_se_bloquea(self):
        for comando in self.NORMALES + self.SOLO_TEXTO:
            with self.subTest(comando=comando):
                self.assertIsNone(self.mod.evaluar(comando), comando)

    def test_el_flujo_normal_sale_con_0_por_el_hook_real(self):
        for comando in ("git push origin rama", "git reset --soft HEAD~1", "git push -u origin claude/rama", "git fetch && git checkout -B x origin/main",
                        "git worktree remove /tmp/x", "gh api -X POST repos/o/r/actions/workflows/f.yml/dispatches -f ref=main"):
            with self.subTest(comando=comando):
                self.assertEqual(_hook(comando).returncode, 0)

    def test_el_motivo_dice_que_hacer(self):
        res = _hook("git reset --hard origin/main")
        self.assertIn("git stash", res.stderr)
        self.assertIn("propietario", res.stderr)
        self.assertIn("git revert", _hook("git push --delete origin main").stderr)

    def test_alias_de_la_configuracion_de_git(self):
        with tempfile.TemporaryDirectory() as tmp:
            git = lambda *a: subprocess.run(["git", "-C", tmp, *a], check=True, capture_output=True)
            git("init", "-q")
            git("config", "alias.sube", "push")
            git("config", "alias.limpio", "!git reset --hard")
            self.assertEqual(_hook("git -C %s sube -f origin x" % tmp).returncode, 2)
            self.assertEqual(_hook("git -C %s limpio" % tmp).returncode, 2)
            self.assertEqual(_hook("git -C %s sube origin x" % tmp).returncode, 0)

    def test_un_fallo_del_analisis_no_para_al_agente(self):
        entrada = json.dumps({"tool_name": "Bash", "tool_input": {"command": "git status"}})
        with mock.patch.object(self.mod, "evaluar", side_effect=RuntimeError("fallo")), mock.patch.object(sys, "stdin", io.StringIO(entrada)):
            self.assertEqual(self.mod.main(), 0)

    def test_control_negativo_el_analisis_si_distingue(self):
        """Si el análisis dejara de ver lo anidado, estas dos líneas coincidirían."""
        self.assertIsNone(self.mod.evaluar("echo git reset --hard"))
        self.assertIsNotNone(self.mod.evaluar("echo $(git reset --hard)"))
        self.assertIsNotNone(self.mod.evaluar("bash -c 'git reset --hard'"))
        self.assertIsNone(self.mod.evaluar("bash -c 'git reset --soft HEAD~1'"))


if __name__ == "__main__":
    unittest.main()
