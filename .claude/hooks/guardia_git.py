#!/usr/bin/env python3
"""Hook PreToolUse (Bash) de Claude Code: bloquea operaciones de git peligrosas.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.0 · FECHA: 2026-12-18 · ESTADO: candidato
ANTERIOR: archivo/legacy/hooks/guardia_git_v1.0.0_20261218.py
CAMBIOS: 1.1.0 (M-A9GOB-08, auditoría 18-12): cierra las evasiones demostradas en H-A9GOB-04. Analiza también lo que va dentro de
  `bash -c`/`sh -c`/`eval`, de `$(…)` y de comillas invertidas, de envoltorios (`env`, `sudo`, `command`, `nohup`, `xargs`…) y de alias
  (`git -c alias.p=push p -f`, o un alias del propio git). Bloquea además `git push --delete`/`-d`, `git push origin :rama`,
  `git reset --hard`, `git clean -f…`, `git branch -D` y `gh api -X DELETE`. El texto de comillas simples, de mensajes de commit
  (`-m`, `-F`) y de cuerpos de heredoc que no ejecuta un intérprete se trata como dato (sin falsos positivos).
  Antes (1.0.0): solo `git push` forzado y `git commit` con marcas de conflicto, sobre el comando partido a ciegas por `&&`, `;` y `|`.
QUÉ HACE: lee el JSON del hook por stdin y, si el comando Bash es
  - `git push` forzado (--force, -f, --force-with-lease, --force-if-includes o refspec «+rama») o que borra una rama remota
    (--delete, -d o refspec «:rama»), lo bloquea;
  - `git reset --hard`, `git clean` con -f (salvo -n/--dry-run), `git branch -D` (o -d -f), lo bloquea: destruyen trabajo sin
    commit o ramas con commits sin fusionar, y en este repositorio trabajan varias sesiones a la vez;
  - `gh api` con `-X DELETE`/`--method DELETE`, lo bloquea;
  - `git commit`, busca marcas de conflicto en los ficheros preparados (y en los modificados si lleva -a/--all)
    y lo bloquea si las hay.
  Bloquear = salida 2 con el motivo en stderr (Claude Code lo devuelve al modelo). Cualquier otro caso: salida 0.
  Es un freno de errores, no impide un engaño (el propio agente puede componer un comando que el análisis no ve): ante la duda, deja pasar.
  Ningún flujo documentado (CLAUDE.md, `.claude/rules/`, skills) usa lo nuevo que se bloquea; los `git reset --hard` de los workflows
  corren en los runners, donde este hook no existe. Para borrar una rama remota o descartar cambios a mano, que lo haga el propietario.
MOTIVO: plan de agentes, paso 1 (FRAMEWORK_AGENTES_Y_ESTRUCTURA §5 y §12); marcas de conflicto en main (#422)
  y reglas del propietario (sin force push). 1.1.0: H-A9GOB-04 de la auditoría (siete órdenes peligrosas con salida 0).
"""
from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys

_OPEN = re.compile(r"^<{7}(?: |$)")
_BASE = re.compile(r"^\|{7}(?: |$)")
_SEP = re.compile(r"^={7}$")
_CLOSE = re.compile(r"^>{7}(?: |$)")
_FORCE = {"--force", "-f", "--force-with-lease", "--force-if-includes"}
_PROFUNDIDAD_MAXIMA = 6
_INTERPRETES = {"bash", "sh", "zsh", "dash", "ksh", "ash", "fish"}
_ENVOLTORIOS = {"env", "sudo", "doas", "command", "exec", "nohup", "time", "nice", "builtin", "xargs", "timeout", "stdbuf", "setsid"}
_PALABRAS_DE_SHELL = {"then", "do", "else", "elif", "if", "while", "until", "!", "{", "}"}
_ASIGNACION = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
_MENSAJE_DESTRUCTIVO = ("Bloqueado por .claude/hooks/guardia_git.py: {que}. Trabajan varias sesiones a la vez y esto destruye trabajo "
                        "que no se recupera: usa git stash, git restore, git revert o una rama nueva; si de verdad hace falta, "
                        "pídeselo al propietario (CLAUDE.md).")


def marcas(texto: str) -> list[int]:
    lineas, abierto = [], False
    for n, linea in enumerate(texto.splitlines(), start=1):
        linea = linea.rstrip("\r")
        if _OPEN.match(linea):
            abierto = True
            lineas.append(n)
        elif _BASE.match(linea) or _CLOSE.match(linea):
            lineas.append(n)
            abierto = abierto and not _CLOSE.match(linea)
        elif abierto and _SEP.match(linea):
            lineas.append(n)
    return lineas


# --- Lectura del comando de shell ------------------------------------------------------------------------------------------------------
def _fin_de_sustitucion(t: str, i: int) -> int:
    """Índice del `)` que cierra un `$(` cuyo contenido empieza en `i` (len(t) si no cierra). Respeta comillas y paréntesis anidados."""
    prof, n = 1, len(t)
    while i < n:
        c = t[i]
        if c == "\\":
            i += 2
            continue
        if c == "'":
            j = t.find("'", i + 1)
            i = n if j < 0 else j + 1
            continue
        if c == '"':
            i += 1
            while i < n and t[i] != '"':
                i += 2 if t[i] == "\\" else 1
            i += 1
            continue
        if c == "<" and t.startswith("<<", i) and not t.startswith("<<<", i):
            m = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1").match(t, i)
            if m:  # cuerpo de heredoc: hasta la línea con la palabra final (sus comillas, paréntesis y apóstrofos no cuentan)
                salto = t.find("\n", m.end())
                if salto < 0:
                    return n
                fin = re.compile(r"(?m)^[ \t]*" + re.escape(m.group(2)) + r"[ \t]*$").search(t, salto + 1)
                if not fin:
                    return n
                i = fin.end()
                continue
        if c == "(":
            prof += 1
        elif c == ")":
            prof -= 1
            if prof == 0:
                return i
        i += 1
    return n


def _escanear(texto: str) -> list[tuple[str, list[tuple[str, bool]]]]:
    """Trozos de un comando de shell: [(orden simple, [(cuerpo de heredoc, citado)])]. Parte por `&&`, `||`, `;`, `|`, `&`, saltos de
    línea y paréntesis fuera de comillas y añade, como trozos aparte, el contenido de `$(…)` y de las comillas invertidas."""
    salida: list[tuple[str, list[tuple[str, bool]]]] = []
    actual: list[str] = []
    cuerpos: list[tuple[str, bool]] = []
    pendientes: list[tuple[str, bool, bool]] = []  # (palabra final, quitar tabuladores, citado)
    t, n, i = texto, len(texto), 0

    def cerrar() -> None:
        nonlocal actual, cuerpos
        s = "".join(actual).strip()
        if s:
            salida.append((s, cuerpos))
        actual, cuerpos = [], []

    def sustitucion(inicio: int) -> int:
        """Analiza el contenido que empieza en `inicio` (tras `$(`); devuelve el índice del cierre."""
        fin = _fin_de_sustitucion(t, inicio)
        salida.extend(_escanear(t[inicio:fin]))
        return fin

    while i < n:
        c = t[i]
        if c == "\\" and i + 1 < n:
            actual.append(t[i:i + 2])
            i += 2
        elif c == "'":
            j = t.find("'", i + 1)
            j = n - 1 if j < 0 else j
            actual.append(t[i:j + 1])
            i = j + 1
        elif c == '"':
            j = i + 1
            while j < n and t[j] != '"':
                if t[j] == "\\":
                    j += 2
                elif t.startswith("$(", j) and not t.startswith("$((", j):
                    j = sustitucion(j + 2) + 1
                elif t[j] == "`":
                    k = t.find("`", j + 1)
                    k = n if k < 0 else k
                    salida.extend(_escanear(t[j + 1:k]))
                    j = k + 1
                else:
                    j += 1
            actual.append(t[i:j + 1])
            i = j + 1
        elif t.startswith("$((", i):
            j = t.find("))", i + 3)
            j = n if j < 0 else j + 2
            actual.append(t[i:j])
            i = j
        elif t.startswith("$(", i) or t.startswith("<(", i) or t.startswith(">(", i):
            fin = sustitucion(i + 2)
            actual.append(t[i:fin + 1])
            i = fin + 1
        elif c == "`":
            k = t.find("`", i + 1)
            k = n if k < 0 else k
            salida.extend(_escanear(t[i + 1:k]))
            actual.append(t[i:k + 1])
            i = k + 1
        elif t.startswith("<<<", i):  # here-string: no abre heredoc
            actual.append("<<<")
            i += 3
        elif t.startswith("<<", i):
            m = re.compile(r"<<(-?)\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\2").match(t, i)
            if m:
                pendientes.append((m.group(3), bool(m.group(1)), bool(m.group(2))))
                actual.append(t[i:m.end()])
                i = m.end()
            else:
                actual.append("<<")
                i += 2
        elif c == "\n":
            cerrar_con = []
            i += 1
            for palabra, tabs, citado in pendientes:
                lineas = []
                while i < n:
                    j = t.find("\n", i)
                    j = n if j < 0 else j
                    linea = t[i:j]
                    i = min(j + 1, n)
                    if linea.strip() == palabra:
                        break
                    lineas.append(linea)
                cerrar_con.append(("\n".join(lineas), citado))
            pendientes = []
            cuerpos = cerrar_con
            cerrar()
        elif t.startswith("&&", i) or t.startswith("||", i):
            cerrar()
            i += 2
        elif c in ";|&()":
            if c == "&" and i + 1 < n and t[i + 1] == ">":  # `&>fichero`
                actual.append("&>")
                i += 2
                continue
            if c in "|&" and i > 0 and t[i - 1] in "<>":  # `>&2`, `2>&1`, `<&-`
                actual.append(c)
                i += 1
                continue
            cerrar()
            i += 1
        else:
            actual.append(c)
            i += 1
    cerrar()
    return salida


def _tokens(trozo: str) -> list[str]:
    try:
        return shlex.split(trozo)
    except ValueError:
        return trozo.split()


def _sin_envoltorios(tokens: list[str]) -> list[str]:
    """Quita `VAR=valor`, palabras de shell (`then`, `do`…) y envoltorios (`sudo`, `env -i`, `timeout 5`…) delante de la orden."""
    while tokens:
        t = tokens[0]
        base = t.rsplit("/", 1)[-1]
        if _ASIGNACION.match(t) or t in _PALABRAS_DE_SHELL:
            tokens = tokens[1:]
        elif base in _ENVOLTORIOS:
            tokens = tokens[1:]
            while tokens and (tokens[0].startswith("-") or _ASIGNACION.match(tokens[0]) or re.fullmatch(r"\d+(\.\d+)?[smhd]?", tokens[0])):
                tokens = tokens[1:]
        else:
            break
    return tokens


# --- Git ---------------------------------------------------------------------------------------------------------------------------------
def _subcomando_git(tokens: list[str]) -> tuple[str | None, list[str], str | None]:
    """Devuelve (subcomando, argumentos, directorio de -C) si es una llamada a git. Resuelve los alias de `-c alias.x=…`."""
    tokens = _sin_envoltorios(tokens)
    if not tokens or tokens[0].rsplit("/", 1)[-1] != "git":
        return None, [], None
    i, cwd, alias = 1, None, {}
    while i < len(tokens) and tokens[i].startswith("-"):
        if tokens[i] in ("-C", "-c") and i + 1 < len(tokens):
            if tokens[i] == "-C":
                cwd = tokens[i + 1]
            else:
                m = re.match(r"^alias\.([^=]+)=(.*)$", tokens[i + 1])
                if m:
                    alias[m.group(1)] = m.group(2)
            i += 2
        else:
            i += 1
    if i >= len(tokens):
        return None, [], cwd
    sub, args = tokens[i], tokens[i + 1:]
    for _ in range(3):  # un alias puede apuntar a otro
        valor = alias.get(sub)
        if valor is None and sub not in _GIT_CONOCIDOS:
            valor = _git(cwd, "config", "--get", f"alias.{sub}").strip() or None  # alias de la configuración de git
        if valor is None:
            break
        if valor.startswith("!"):  # alias de shell: se analiza como orden
            return "!", [valor[1:] + " " + " ".join(shlex.quote(a) for a in args)], cwd
        partes = _tokens(valor)
        if not partes:
            break
        sub, args = partes[0], partes[1:] + args
    return sub, args, cwd


_GIT_CONOCIDOS = {"add", "apply", "blame", "branch", "checkout", "cherry-pick", "clean", "clone", "commit", "config", "diff", "fetch", "grep",
                  "init", "log", "ls-files", "ls-remote", "merge", "merge-base", "mv", "pull", "push", "rebase", "remote", "reset", "restore",
                  "revert", "rev-parse", "rm", "show", "stash", "status", "switch", "tag", "worktree", "describe", "bisect", "reflog"}


def _abrevia(arg: str, completo: str, minimo: int) -> bool:
    """`--forc` etc.: git acepta las opciones largas abreviadas si no son ambiguas."""
    return len(arg) >= minimo and completo.startswith(arg) and arg.startswith("--")


def _letras(args: list[str]) -> set[str]:
    """Letras de las opciones cortas agrupadas (`-fdx` → f, d, x) antes de un `--`."""
    out: set[str] = set()
    for a in args:
        if a == "--":
            break
        if re.fullmatch(r"-[A-Za-z]+", a):
            out |= set(a[1:])
    return out


def push_forzado(args: list[str]) -> bool:
    for arg in args:
        if arg in _FORCE or arg.startswith("--force-with-lease=") or arg.startswith("--force-if-includes="):
            return True
        if _abrevia(arg, "--force", 5):
            return True
        if re.fullmatch(r"-[a-zA-Z]*f[a-zA-Z]*", arg):  # -fu, -uf…
            return True
        if arg.startswith("+") and len(arg) > 1:  # refspec forzada
            return True
    return False


def push_borra(args: list[str]) -> bool:
    """`--delete`, `-d` (también agrupado: `-ud`) o un refspec `:rama` que borra la rama remota."""
    for arg in args:
        if arg == "--delete" or _abrevia(arg, "--delete", 5) or re.fullmatch(r"-[a-zA-Z]*d[a-zA-Z]*", arg):
            return True
        if arg.startswith(":") and len(arg) > 1:
            return True
    return False


def reset_duro(args: list[str]) -> bool:
    for a in args:
        if a == "--":  # lo que sigue son rutas
            break
        if a == "--hard" or _abrevia(a, "--hard", 4):
            return True
    return False


def clean_forzado(args: list[str]) -> bool:
    """`git clean -f`/`-fd`/`-xdf`/`--force` borra ficheros sin seguimiento; con -n/--dry-run solo los lista."""
    letras = _letras(args)
    if "--dry-run" in args or "n" in letras:
        return False
    return "--force" in args or "f" in letras


def branch_borra_forzado(args: list[str]) -> bool:
    """`git branch -D` (o `-d -f`, `--delete --force`) borra una rama aunque no esté fusionada."""
    letras = _letras(args)
    borra = "d" in letras or "--delete" in args
    fuerza = "f" in letras or "--force" in args
    return "D" in letras or (borra and fuerza)


def _git(cwd: str | None, *args: str) -> str:
    base = ["git"] + (["-C", cwd] if cwd else [])
    try:
        res = subprocess.run(base + list(args), capture_output=True, text=True, errors="replace")
    except OSError:
        return ""
    return res.stdout if res.returncode == 0 else ""


def marcas_en_commit(args: list[str], cwd: str | None) -> list[str]:
    todos = any(a == "--all" or re.fullmatch(r"-[a-zA-Z]*a[a-zA-Z]*", a) for a in args)
    ficheros = set(_git(cwd, "diff", "--cached", "--name-only", "--diff-filter=ACMR").splitlines())
    if todos:
        ficheros |= set(_git(cwd, "diff", "--name-only", "--diff-filter=ACMR").splitlines())
    raiz = _git(cwd, "rev-parse", "--show-toplevel").strip()
    hallazgos = []
    for rel in sorted(f for f in ficheros if f):
        if todos:  # se confirmará la copia de trabajo
            try:
                with open(f"{raiz}/{rel}", encoding="utf-8", errors="replace") as fh:
                    texto = fh.read()
            except OSError:
                continue
        else:  # se confirmará lo preparado en el índice
            texto = _git(cwd, "show", f":{rel}")
        if "\0" in texto[:8192]:
            continue
        hallazgos += [f"{rel}:{n}" for n in marcas(texto)]
    return hallazgos


# --- GitHub CLI ----------------------------------------------------------------------------------------------------------------------------
def gh_api_delete(tokens: list[str]) -> bool:
    """`gh api … -X DELETE` / `--method DELETE` / `-XDELETE` / `--method=delete` en cualquier posición."""
    if len(tokens) < 2 or tokens[0].rsplit("/", 1)[-1] != "gh" or "api" not in tokens[1:3]:
        return False
    for k, t in enumerate(tokens):
        if t in ("-X", "--method") and k + 1 < len(tokens) and tokens[k + 1].upper() == "DELETE":
            return True
        if re.fullmatch(r"(?i)(-X|--method=)DELETE", t):
            return True
    return False


def _evaluar_orden(tokens: list[str], cuerpos: list[tuple[str, bool]], profundidad: int) -> str | None:
    tokens = _sin_envoltorios(tokens)
    if not tokens:
        return None
    base = tokens[0].rsplit("/", 1)[-1]
    if base in _INTERPRETES:  # bash -c "…", sh -lc "…"; sin -c, el cuerpo de un heredoc es el guion
        for k, t in enumerate(tokens[1:], start=1):
            if re.fullmatch(r"-[A-Za-z]*c[A-Za-z]*", t) and k + 1 < len(tokens):
                return evaluar(tokens[k + 1], profundidad + 1)
        for cuerpo, _citado in cuerpos:
            motivo = evaluar(cuerpo, profundidad + 1)
            if motivo:
                return motivo
        return None
    if base == "eval":
        return evaluar(" ".join(tokens[1:]), profundidad + 1)
    if base == "gh":
        if gh_api_delete(tokens):
            return _MENSAJE_DESTRUCTIVO.format(que="`gh api -X DELETE` borra recursos del repositorio (ramas, releases, runs, artefactos)")
        return None
    sub, args, cwd = _subcomando_git(tokens)
    if sub is None:
        return None
    if sub == "!":  # alias de shell
        return evaluar(args[0], profundidad + 1)
    if sub == "push":
        if push_forzado(args):
            return ("Bloqueado por .claude/hooks/guardia_git.py: push forzado prohibido en este repositorio. "
                    "Tras un rebase, fusiona origin/main o usa git revert (CLAUDE.md).")
        if push_borra(args):
            return _MENSAJE_DESTRUCTIVO.format(que="`git push --delete` / `git push origin :rama` borra una rama remota")
    if sub == "reset" and reset_duro(args):
        return _MENSAJE_DESTRUCTIVO.format(que="`git reset --hard` descarta los cambios sin commit")
    if sub == "clean" and clean_forzado(args):
        return _MENSAJE_DESTRUCTIVO.format(que="`git clean -f` borra los ficheros sin seguimiento (también los de otras sesiones)")
    if sub == "branch" and branch_borra_forzado(args):
        return _MENSAJE_DESTRUCTIVO.format(que="`git branch -D` borra una rama aunque tenga commits sin fusionar")
    if sub == "commit":
        hallazgos = marcas_en_commit(args, cwd)
        if hallazgos:
            return ("Bloqueado por .claude/hooks/guardia_git.py: marcas de conflicto de Git en "
                    + ", ".join(hallazgos[:10]) + ". Resuelve el conflicto antes de hacer commit.")
    return None


def evaluar(comando: str, profundidad: int = 0) -> str | None:
    """Motivo de bloqueo o None."""
    if profundidad > _PROFUNDIDAD_MAXIMA:
        return None
    for trozo, cuerpos in _escanear(comando):
        motivo = _evaluar_orden(_tokens(trozo), cuerpos, profundidad)
        if motivo:
            return motivo
    return None


def main() -> int:
    try:
        datos = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0
    if datos.get("tool_name") != "Bash":
        return 0
    comando = (datos.get("tool_input") or {}).get("command") or ""
    if "git" not in comando and "gh" not in comando and "eval" not in comando:
        return 0
    try:
        motivo = evaluar(comando)
    except Exception:  # un fallo del análisis nunca debe parar al agente (freno de errores, no barrera)
        return 0
    if motivo:
        print(motivo, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
