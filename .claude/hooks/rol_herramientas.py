#!/usr/bin/env python3
"""Hook PreToolUse de Claude Code: allowlist de herramientas por rol, aplicada por configuración.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.2.0 · FECHA: 2026-12-12 · ESTADO: candidato
ANTERIOR: archivo/legacy/hooks/rol_herramientas_v1.1.0_20261212.py
CAMBIOS: marca de rol por hilo (`.claude/rol_hilo/<session_id>`, fuera de git): cada hilo declara su rol; la marca de un hilo no vale para otro.
  Antes (1.1.0): T-518. Solo restringe: lanzar workflows exige rol operador y editar documentacion/PLAN.md exige rol planificador.
QUÉ HACE: lee el JSON del hook por stdin y decide según el rol: `--rol X`; si no, el `agent_type` del subagente que
  llama (revisor y forense → solo-lectura); si no, la variable DDD_ROL del entorno de la sesión.
  - `solo-lectura` (subagentes revisor y forense): bloquea las herramientas que escriben
    (Edit, Write, NotebookEdit, Agent…), las MCP que no son de lectura y los Bash que no estén en la lista de
    lectura (git diff/show/log…, gh api GET, gh pr/run/issue view, cat/grep/jq…); bloquea redirecciones a fichero.
  - `operador` (sesión con DDD_ROL=operador en su entorno): bloquea la edición de ficheros (Edit, Write,
    NotebookEdit). Bash no se restringe: el Operador lanza con `gh api -X POST …/dispatches`.
  - Sin rol: deja pasar, salvo los dos límites de T-518 (valen para cualquier rol que no sea el nombrado):
    · lanzar un workflow (`gh workflow run`, `gh api -X POST …/dispatches`, `mcp__github__actions_run_trigger`)
      solo con `DDD_ROL=operador`;
    · editar `documentacion/PLAN.md` (Edit/Write/MultiEdit/NotebookEdit o un Bash que no sea de lectura) solo con
      `DDD_ROL=planificador`.
  Rol del hilo: `--rol`, agent_type, DDD_ROL y, si no hay ninguno, la primera línea de `.claude/rol_hilo/<session_id>`
  (session_id del JSON del hook; o la ruta de DDD_ROL_FICHERO). Es una declaración del propio hilo: frena errores, no impide un engaño.
  Bloquear = salida 2 con el motivo en stderr (Claude Code lo devuelve al modelo).
MOTIVO: T-78, gobierno de agentes en runtime: que la autoridad de cada rol no dependa solo de la instrucción.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import sys

ESCRITURA = {"Edit", "MultiEdit", "Write", "NotebookEdit"}
SOLO_LECTURA_DENEGADAS = ESCRITURA | {"Agent", "Task", "Workflow", "Artifact", "ArtifactData", "SendMessage",
                                      "CronCreate", "CronDelete", "ScheduleWakeup", "PushNotification"}
MCP_LECTURA = re.compile(r"__(get|list|read|search|describe)[a-z_]*$|__(pull_request|issue)_read$")
LECTURA = {"cat", "head", "tail", "grep", "rg", "egrep", "fgrep", "ls", "wc", "sort", "uniq", "cut", "tr", "jq",
           "awk", "sed", "find", "diff", "comm", "column", "echo", "printf", "true", "basename", "dirname",
           "date", "pwd", "file", "stat", "sha256sum", "base64", "zcat", "unzip", "test", "[", "cd", "xargs"}
GIT_LECTURA = {"diff", "show", "log", "status", "fetch", "rev-parse", "ls-files", "ls-tree", "blame", "grep",
               "cat-file", "merge-base", "describe", "shortlog", "branch", "tag", "remote", "config"}
GH_VER = {("pr", "view"), ("pr", "diff"), ("pr", "list"), ("pr", "checks"), ("run", "view"), ("run", "list"),
          ("issue", "view"), ("issue", "list"), ("release", "view"), ("release", "list")}
SUBAGENTES_SOLO_LECTURA = {"revisor", "forense"}
GH_API_ESCRIBE = {"-f", "-F", "--field", "--raw-field", "--input"}


def _segmentos(comando: str) -> list[list[str]]:
    salida = []
    for trozo in re.split(r"&&|\|\||;|\||\n|\$\(|`", comando):
        try:
            tokens = shlex.split(trozo, posix=True)
        except ValueError:
            tokens = trozo.split()
        while tokens and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", tokens[0]):
            tokens = tokens[1:]
        tokens = [t.rstrip(")") for t in tokens if t.rstrip(")")]
        if tokens:
            salida.append(tokens)
    return salida


def _redireccion_a_fichero(comando: str) -> bool:
    sin_comillas = re.sub(r"'[^']*'|\"[^\"]*\"", "", comando)
    for m in re.finditer(r"(\d?)>>?\s*(&?\S+)", sin_comillas):
        destino = m.group(2)
        if destino not in ("/dev/null", "&1", "&2"):
            return True
    return False


def _gh_api_escribe(args: list[str]) -> bool:
    metodo = None
    for i, a in enumerate(args):
        if a in ("-X", "--method") and i + 1 < len(args):
            metodo = args[i + 1].upper()
        elif a.startswith("--method=") or (a.startswith("-X") and len(a) > 2):
            metodo = a.split("=", 1)[-1].removeprefix("-X").upper()
    if metodo and metodo != "GET":
        return True
    # gh api con -f/-F sin -X GET pasa a POST
    return metodo is None and any(a in GH_API_ESCRIBE or a.startswith(("--field=", "--raw-field=", "--input="))
                                  for a in args)


def bash_solo_lectura(comando: str) -> str | None:
    """Devuelve el motivo del bloqueo, o None si el comando es de lectura."""
    if _redireccion_a_fichero(comando) or re.search(r"\btee\b", comando):
        return "redirección o escritura a fichero"
    for tokens in _segmentos(comando):
        prog = tokens[0].rsplit("/", 1)[-1]
        if prog == "git":
            sub = next((t for t in tokens[1:] if not t.startswith("-")), None)
            if "-C" in tokens:
                i = tokens.index("-C")
                sub = next((t for t in tokens[i + 2:] if not t.startswith("-")), None)
            if sub not in GIT_LECTURA:
                return f"git {sub} no es de lectura"
            if sub in ("branch", "tag", "remote", "config") and len([t for t in tokens if not t.startswith("-")]) > 2:
                return f"git {sub} con argumentos modifica el repositorio"
        elif prog == "gh":
            if len(tokens) > 1 and tokens[1] == "api":
                if _gh_api_escribe(tokens[2:]):
                    return "gh api con método de escritura"
            elif tuple(tokens[1:3]) not in GH_VER:
                return f"gh {' '.join(tokens[1:3])} no es de lectura"
        elif prog == "sed" and any(t == "-i" or re.fullmatch(r"-[a-zA-Z]*i\S*", t) or t.startswith("--in-place")
                                   for t in tokens[1:]):
            return "sed -i edita ficheros"
        elif prog == "find" and any(t in ("-delete", "-exec", "-execdir", "-ok", "-fprint") for t in tokens):
            return "find con acción"
        elif prog == "xargs":
            resto = [t for t in tokens[1:] if not t.startswith("-")]
            if resto and bash_solo_lectura(" ".join(resto)):
                return "xargs con un comando que no es de lectura"
        elif prog == "unzip" and not any(t in ("-l", "-p", "-Z", "-v") for t in tokens[1:]):
            return "unzip solo para listar (-l) o volcar (-p)"
        elif prog not in LECTURA:
            return f"{prog} no está en la lista de lectura"
    return None


def _es_plan(ruta: str) -> bool:
    return os.path.normpath(ruta.strip()).replace("\\", "/").endswith("documentacion/PLAN.md")


def _lanza_workflow(comando: str) -> bool:
    """True si algún segmento del comando lanza un workflow de GitHub Actions."""
    for tokens in _segmentos(comando):
        if tokens[0].rsplit("/", 1)[-1] != "gh":
            continue
        if tokens[1:3] == ["workflow", "run"]:
            return True
        if len(tokens) > 1 and tokens[1] == "api" and _gh_api_escribe(tokens[2:]) \
                and any(t.rstrip("/").endswith("/dispatches") for t in tokens[2:]):
            return True
    return False


def limite_por_rol(rol: str | None, entrada: dict) -> str | None:
    """T-518: límites que valen para todo rol distinto del nombrado. Solo restringen."""
    herramienta = entrada.get("tool_name", "")
    datos = entrada.get("tool_input") or {}
    if rol != "operador":
        if herramienta == "mcp__github__actions_run_trigger" or \
                (herramienta == "Bash" and _lanza_workflow(datos.get("command", ""))):
            return f"{herramienta} lanza un workflow: solo el rol operador"
    if rol != "planificador":
        if herramienta in ESCRITURA and _es_plan(str(datos.get("file_path") or datos.get("notebook_path") or "")):
            return f"{herramienta} edita documentacion/PLAN.md: solo el rol planificador"
        comando = datos.get("command", "") if herramienta == "Bash" else ""
        if "PLAN.md" in comando and bash_solo_lectura(comando):
            return "Bash escribe en documentacion/PLAN.md: solo el rol planificador"
    return None


def decidir(rol: str | None, entrada: dict) -> str | None:
    herramienta = entrada.get("tool_name", "")
    limite = limite_por_rol(rol, entrada)
    if limite:
        return limite
    if rol == "solo-lectura":
        if herramienta in SOLO_LECTURA_DENEGADAS:
            return f"{herramienta} denegada al rol solo-lectura"
        if herramienta.startswith("mcp__") and not MCP_LECTURA.search(herramienta):
            return f"{herramienta} no es una herramienta MCP de lectura"
        if herramienta == "Bash":
            motivo = bash_solo_lectura((entrada.get("tool_input") or {}).get("command", ""))
            return f"Bash denegado al rol solo-lectura: {motivo}" if motivo else None
    elif rol == "operador" and herramienta in ESCRITURA:
        return f"{herramienta} denegada al Operador: no edita código ni el plan"
    return None


def rol_de(entrada: dict, rol_arg: str | None) -> str | None:
    if rol_arg:
        return rol_arg
    if entrada.get("agent_type") in SUBAGENTES_SOLO_LECTURA:
        return "solo-lectura"
    return os.environ.get("DDD_ROL") or _rol_de_fichero(entrada.get("session_id"))


def _rol_de_fichero(session_id: str | None) -> str | None:
    ruta = os.environ.get("DDD_ROL_FICHERO")
    if not ruta:
        sid = re.sub(r"[^A-Za-z0-9_-]", "", str(session_id or ""))
        if not sid:
            return None
        ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rol_hilo", sid)
    try:
        with open(ruta, encoding="utf-8") as f:
            rol = f.readline().strip().lower()
    except OSError:
        return None
    return rol if rol in ("operador", "planificador") else None


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--rol", default=None)
    rol_arg = p.parse_args(argv).rol
    try:
        entrada = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0
    rol = rol_de(entrada, rol_arg)
    motivo = decidir(rol, entrada)
    if motivo:
        print(f"Bloqueado por rol_herramientas.py: {motivo}.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
