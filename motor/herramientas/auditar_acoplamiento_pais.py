#!/usr/bin/env python3
"""Trinquete de acoplamiento a España: cuenta los tokens ligados al país en el núcleo, los módulos y las herramientas (M-A9GOB-03).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Medida del acoplamiento a España con base que solo baja
FECHA: 2026-12-18
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: la auditoría a9 (H-A9GOB-15) midió que el motor sigue atado a España: campos del INE (`CPRO`, `CUMUN`, `CUSEC_KEY`…)
  y ids de territorio escritos como literales en el núcleo y las herramientas, y páginas del visor con el idioma fijo. Para
  que el motor sirva a otros países hay que ir quitándolos; mientras tanto, que no vuelvan a crecer.
QUÉ HACE: recorre las carpetas de cada alcance (`ALCANCES`), cuenta con una expresión regular cada token de `TOKENS` (apariciones
  y ficheros que lo contienen) y lo compara con la base versionada `motor/configuracion/acoplamiento_base.json`. Solo con la
  biblioteca estándar, sin `git` y sin red (la imagen de CI no lleva `.git`). En los `.py` no cuenta comentarios ni docstrings
  (prosa en español, no acoplamiento); el resto de ficheros se leen enteros. No cuenta nunca `archivo/`, `pruebas/`,
  `documentacion/`, datos ni contratos de territorio (son datos de España legítimos) ni esta misma herramienta.
  Trinquete: si alguna cuenta SUBE, falla (código 1); si alguna BAJA, pide bajar la base (código 2) para que la mejora no se pierda.
  `--actualizar` baja la base y se niega a subirla. No cambia ningún comportamiento del motor.
NO HACE: juzgar si un acoplamiento es legítimo, tocar el motor ni escribir nada que no sea la base.

Uso: python motor/herramientas/auditar_acoplamiento_pais.py                (compara con la base)
     python motor/herramientas/auditar_acoplamiento_pais.py --json         (imprime la medida actual; con ella se generó la base)
     python motor/herramientas/auditar_acoplamiento_pais.py --actualizar   (baja la base a lo medido; nunca la sube)
     python motor/herramientas/auditar_acoplamiento_pais.py --texto-completo   (cuenta también comentarios y docstrings; solo para comparar con la auditoría)
Salida: 0 sin cambios; 1 si alguna cuenta sube; 2 si alguna baja (y ninguna sube) y hay que bajar la base.
"""
from __future__ import annotations

import argparse
import ast
import io
import json
import os
import re
import sys
import tokenize
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
BASE = "motor/configuracion/acoplamiento_base.json"
ESQUEMA = "ddd-acoplamiento-pais/1"
PROPIA = "motor/herramientas/auditar_acoplamiento_pais.py"  # se excluye: su lista de tokens no es acoplamiento
OMITIR_CARPETAS = {"__pycache__", "node_modules"}

# Alcances: carpetas (relativas a la raíz), extensiones leídas y tokens que se miden en cada uno.
_INE = ("CPRO", "CUMUN", "CUSEC_KEY", "CUSEC", "cusec", "NMUN", "POP_2023", "provincia")
_IDS = ("id_entre_comillas", "comparacion_id_literal")
ALCANCES = {
    "nucleo": {"carpetas": ("motor/ddd_core", "motor/ddd_motor2", "motor/ddd_ensemble"), "extensiones": (".py",), "tokens": _INE + _IDS},
    "modulos": {"carpetas": ("motor/modulos",), "extensiones": (".py",), "tokens": _INE + _IDS},
    "herramientas": {"carpetas": ("motor/herramientas",), "extensiones": (".py",), "tokens": _INE + _IDS},
    "visor": {"carpetas": ("web",), "extensiones": (".html", ".js"), "tokens": ("lang_es",)},
}

_ID = r"""["'](?:nac|aut)\d\d["']"""
TOKENS = {
    # Campos del INE y concepto «provincia»: la cadena literal, distingue mayúsculas (`CUSEC` incluye `CUSEC_KEY`; son cuentas distintas).
    **{t: re.compile(re.escape(t)) for t in _INE},
    # Un id de territorio escrito entre comillas (`"nac07"`, `'aut03'`).
    "id_entre_comillas": re.compile(_ID),
    # Un id de territorio comparado con un literal: `== "nac07"`, `"aut03" !=`, `in ("aut06", …`.
    "comparacion_id_literal": re.compile(rf"(?:==|!=)\s*{_ID}|{_ID}\s*(?:==|!=)|\bin\s*[(\[{{]\s*{_ID}"),
    # Página con el idioma fijado a español.
    "lang_es": re.compile(re.escape('lang="es"')),
}


def sin_comentarios_ni_docstrings(texto: str) -> str:
    """El código Python sin comentarios ni docstrings (las líneas se conservan en blanco). Si no se puede analizar, el texto entero."""
    texto = texto.replace("\r\n", "\n").replace("\r", "\n")
    try:
        arbol = ast.parse(texto)
        comentarios = [t.start for t in tokenize.generate_tokens(io.StringIO(texto).readline) if t.type == tokenize.COMMENT]
    except (SyntaxError, ValueError, tokenize.TokenError):
        return texto  # se cuenta de más, nunca de menos
    lineas = texto.split("\n")
    for nodo in ast.walk(arbol):
        if isinstance(nodo, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and nodo.body:
            primero = nodo.body[0]
            if isinstance(primero, ast.Expr) and isinstance(primero.value, ast.Constant) and isinstance(primero.value.value, str):
                for i in range(primero.lineno - 1, primero.end_lineno):
                    lineas[i] = ""
    for fila, columna in comentarios:
        lineas[fila - 1] = lineas[fila - 1][:columna]
    return "\n".join(lineas)


def ficheros_del_alcance(raiz: Path, alcance: dict) -> list[Path]:
    """Ficheros del alcance, ordenados, sin cachés ni esta herramienta. Recorre el disco (no `git`): la imagen de CI no lleva `.git`."""
    res = []
    for carpeta in alcance["carpetas"]:
        for directorio, subcarpetas, nombres in os.walk(raiz / carpeta):
            subcarpetas[:] = sorted(c for c in subcarpetas if c not in OMITIR_CARPETAS)
            for nombre in sorted(nombres):
                ruta = Path(directorio) / nombre
                if ruta.suffix in alcance["extensiones"] and ruta.relative_to(raiz).as_posix() != PROPIA:
                    res.append(ruta)
    return sorted(res)


def medir(raiz: Path = RAIZ, solo_codigo: bool = True) -> dict:
    """{alcance: {token: {"apariciones": n, "ficheros": m}}} sobre el árbol de `raiz`."""
    res: dict = {}
    for nombre, alcance in ALCANCES.items():
        cuentas = {t: {"apariciones": 0, "ficheros": 0} for t in alcance["tokens"]}
        for ruta in ficheros_del_alcance(raiz, alcance):
            texto = ruta.read_text(encoding="utf-8", errors="replace")
            if solo_codigo and ruta.suffix == ".py":
                texto = sin_comentarios_ni_docstrings(texto)
            for token in alcance["tokens"]:
                n = len(TOKENS[token].findall(texto))
                if n:
                    cuentas[token]["apariciones"] += n
                    cuentas[token]["ficheros"] += 1
        res[nombre] = cuentas
    return res


def comparar(base: dict, actual: dict) -> tuple[list[str], list[str]]:
    """(subidas, bajadas) de `actual` respecto a `base`, una línea por cuenta que cambia. Un alcance o token que falta en la base es un error."""
    subidas, bajadas = [], []
    for alcance, cuentas in actual.items():
        for token, medida in cuentas.items():
            previa = base.get(alcance, {}).get(token)
            if previa is None:
                raise KeyError(f"la base no tiene {alcance}/{token}: regenérala con --json")
            for clave in ("apariciones", "ficheros"):
                antes, ahora = previa[clave], medida[clave]
                if ahora > antes:
                    subidas.append(f"{alcance}/{token}: {clave} {antes} -> {ahora} (+{ahora - antes})")
                elif ahora < antes:
                    bajadas.append(f"{alcance}/{token}: {clave} {antes} -> {ahora} ({ahora - antes})")
    return subidas, bajadas


def cargar_base(raiz: Path = RAIZ) -> dict:
    datos = json.loads((raiz / BASE).read_text(encoding="utf-8"))
    if datos.get("esquema") != ESQUEMA:
        raise ValueError(f"{BASE}: esquema {datos.get('esquema')!r}, se esperaba {ESQUEMA!r}")
    return datos


def serializar(datos: dict) -> str:
    """JSON con sangría de un espacio y una línea por cuenta (`{"apariciones": n, "ficheros": m}`)."""
    texto = json.dumps(datos, ensure_ascii=False, indent=1)
    return re.sub(r'\{\s+"apariciones": (\d+),\s+"ficheros": (\d+)\s+\}', r'{"apariciones": \1, "ficheros": \2}', texto) + "\n"


def escribir_base(raiz: Path, datos: dict, actual: dict) -> None:
    (raiz / BASE).write_text(serializar({**datos, "base": actual}), encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Acoplamiento a España: compara las cuentas actuales con la base (solo puede bajar).")
    ap.add_argument("--raiz", type=Path, default=RAIZ, help="raíz del repositorio (por defecto, la de esta herramienta)")
    ap.add_argument("--json", action="store_true", help="imprime la medida actual y sale")
    ap.add_argument("--actualizar", action="store_true", help="baja la base a lo medido; se niega si alguna cuenta sube")
    ap.add_argument("--texto-completo", action="store_true", help="cuenta también comentarios y docstrings (para comparar con la auditoría)")
    args = ap.parse_args(argv)
    actual = medir(args.raiz, solo_codigo=not args.texto_completo)
    if args.json:
        print(json.dumps(actual, ensure_ascii=False, indent=1))
        return 0
    datos = cargar_base(args.raiz)
    try:
        subidas, bajadas = comparar(datos["base"], actual)
    except KeyError as error:
        print(f"::error::{error.args[0]}")
        return 1
    for linea in subidas:
        print(f"::error::acoplamiento a España SUBE: {linea}")
    if subidas:
        print("No añadas literales del INE ni ids de territorio al núcleo, los módulos ni las herramientas: lee el campo o el id del contrato "
              "(roles `unit_id_role`, `admin_level_1_role`…). La base solo puede bajar.")
        return 1
    for linea in bajadas:
        print(f"acoplamiento a España baja: {linea}")
    if bajadas and args.actualizar:
        escribir_base(args.raiz, datos, actual)
        print(f"base bajada en {BASE}: súbela en la misma PR")
        return 0
    if bajadas:
        print(f"Ha bajado el acoplamiento: fija la mejora con `python {PROPIA} --actualizar` y sube {BASE}.")
        return 2
    print("acoplamiento a España: sin cambios respecto a la base")
    return 0


if __name__ == "__main__":
    sys.exit(main())
