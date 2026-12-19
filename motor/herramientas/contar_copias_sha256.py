#!/usr/bin/env python3
"""Trinquete «no más copias» de sha256: cuenta las funciones `*sha256*` definidas en el motor y las compara con una base que solo baja (M-A8-11).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Medida de las copias locales de sha256 con base que solo baja
FECHA: 2026-12-18
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: la auditoría a8 (H-A8-03) contó 112 `def *sha256*` con solo 55 cuerpos distintos en el motor: cada herramienta reimplementaba cómo se
  calcula (y, sobre todo, cómo se verifica) un sha256. La implementación común vive en `motor/ddd_comun/hashing.py`; mientras las copias
  se van migrando, esta medida impide que vuelvan a crecer.
QUÉ HACE: recorre `CARPETAS` (herramientas, núcleo, módulos, motor 2 y ensemble), analiza cada `.py` con `ast` y cuenta toda definición de
  función (`def`, `async def`, métodos y funciones anidadas) cuyo nombre contiene «sha256» (sin distinguir mayúsculas). No cuenta las
  importaciones (`from ddd_comun.hashing import sha256_fichero as sha256` es justo la migración), ni asignaciones, ni nombres que
  solo aparecen en comentarios o cadenas, ni `motor/ddd_comun/` (la implementación común), ni `pruebas/`, ni `archivo/`. Solo biblioteca estándar
  (sin `git` ni red: la imagen de CI no lleva `.git`). Un fichero que no se puede analizar es un error (nunca se omite en silencio).
  Se compara con `motor/configuracion/copias_sha256_base.json`: si el total o una carpeta SUBE, falla (código 1); si alguno BAJA, pide bajar
  la base (código 2) para que la mejora no se pierda; `--actualizar` baja la base y se niega a subirla.
NO HACE: juzgar si una copia es equivalente a la común, migrarla ni tocar código del motor; solo escribe la base.

Uso: python motor/herramientas/contar_copias_sha256.py                (compara con la base)
     python motor/herramientas/contar_copias_sha256.py --json         (imprime la medida actual; con ella se generó la base)
     python motor/herramientas/contar_copias_sha256.py --actualizar   (baja la base a lo medido; nunca la sube)
Salida: 0 sin cambios; 1 si algo sube o hay ficheros que no se pueden analizar; 2 si algo baja (y nada sube) y hay que bajar la base.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
BASE = "motor/configuracion/copias_sha256_base.json"
ESQUEMA = "ddd-copias-sha256/1"
CARPETAS = ("motor/herramientas", "motor/ddd_core", "motor/modulos", "motor/ddd_motor2", "motor/ddd_ensemble")
OMITIR_CARPETAS = {"__pycache__", "node_modules"}
FRAGMENTO = "sha256"


def copias_de_un_fichero(texto: str) -> list[tuple[str, int]]:
    """[(nombre, línea)] de las definiciones de función con «sha256» en el nombre, en orden de línea. `SyntaxError` si no se puede analizar."""
    arbol = ast.parse(texto)
    hallazgos = [(n.name, n.lineno) for n in ast.walk(arbol) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and FRAGMENTO in n.name.lower()]
    return sorted(hallazgos, key=lambda h: (h[1], h[0]))


def ficheros_de(raiz: Path, carpeta: str) -> list[Path]:
    """`.py` de la carpeta (recursivo), ordenados y sin cachés. Recorre el disco, no `git`."""
    res = []
    for directorio, subcarpetas, nombres in os.walk(raiz / carpeta):
        subcarpetas[:] = sorted(c for c in subcarpetas if c not in OMITIR_CARPETAS)
        res.extend(Path(directorio) / nombre for nombre in sorted(nombres) if nombre.endswith(".py"))
    return sorted(res)


def medir(raiz: Path = RAIZ) -> dict:
    """{"total": n, "por_carpeta": {carpeta: n}, "por_fichero": {ruta: n}, "errores": [ruta: motivo]} sobre el árbol de `raiz`."""
    por_carpeta = {c: 0 for c in CARPETAS}
    por_fichero: dict[str, int] = {}
    errores: list[str] = []
    for carpeta in CARPETAS:
        for ruta in ficheros_de(raiz, carpeta):
            rel = ruta.relative_to(raiz).as_posix()
            try:
                hallazgos = copias_de_un_fichero(ruta.read_text(encoding="utf-8"))
            except (SyntaxError, ValueError, UnicodeDecodeError) as error:  # ValueError: bytes nulos en el fuente
                errores.append(f"{rel}: {type(error).__name__}: {error}")
                continue
            if hallazgos:
                por_fichero[rel] = len(hallazgos)
                por_carpeta[carpeta] += len(hallazgos)
    return {"total": sum(por_carpeta.values()), "por_carpeta": por_carpeta, "por_fichero": dict(sorted(por_fichero.items())), "errores": errores}


def comparar(base: dict, actual: dict) -> tuple[list[str], list[str]]:
    """(subidas, bajadas) de `actual` respecto a `base` (total y cada carpeta), una línea por cuenta que cambia. Una carpeta que falta en la base es un error."""
    subidas, bajadas = [], []
    cuentas = [("total", base["total"], actual["total"])]
    for carpeta, ahora in actual["por_carpeta"].items():
        if carpeta not in base["por_carpeta"]:
            raise KeyError(f"la base no tiene la carpeta {carpeta}: regenérala con --json")
        cuentas.append((carpeta, base["por_carpeta"][carpeta], ahora))
    for nombre, antes, ahora in cuentas:
        if ahora > antes:
            subidas.append(f"{nombre}: {antes} -> {ahora} (+{ahora - antes})")
        elif ahora < antes:
            bajadas.append(f"{nombre}: {antes} -> {ahora} ({ahora - antes})")
    return subidas, bajadas


def ficheros_que_suben(base: dict, actual: dict) -> list[str]:
    """Ficheros con más copias que en la base (o que no estaban): dónde mirar cuando la cuenta sube."""
    previo = base.get("por_fichero", {})
    return [f"{ruta}: {previo.get(ruta, 0)} -> {n}" for ruta, n in sorted(actual["por_fichero"].items()) if n > previo.get(ruta, 0)]


def cargar_base(raiz: Path = RAIZ) -> dict:
    datos = json.loads((raiz / BASE).read_text(encoding="utf-8"))
    if datos.get("esquema") != ESQUEMA:
        raise ValueError(f"{BASE}: esquema {datos.get('esquema')!r}, se esperaba {ESQUEMA!r}")
    return datos


def serializar(datos: dict) -> str:
    """JSON con sangría de un espacio y las claves en el orden dado (la salida es siempre la misma para la misma medida)."""
    return json.dumps(datos, ensure_ascii=False, indent=1) + "\n"


def escribir_base(raiz: Path, datos: dict, actual: dict) -> None:
    nueva = {**datos, "base": {"total": actual["total"], "por_carpeta": actual["por_carpeta"], "por_fichero": actual["por_fichero"]}}
    (raiz / BASE).write_text(serializar(nueva), encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Copias locales de sha256 en el motor: compara con la base (solo puede bajar).")
    ap.add_argument("--raiz", type=Path, default=RAIZ, help="raíz del repositorio (por defecto, la de esta herramienta)")
    ap.add_argument("--json", action="store_true", help="imprime la medida actual y sale")
    ap.add_argument("--actualizar", action="store_true", help="baja la base a lo medido; se niega si algo sube")
    args = ap.parse_args(argv)
    actual = medir(args.raiz)
    if args.json:
        print(json.dumps(actual, ensure_ascii=False, indent=1))
        return 0
    for linea in actual["errores"]:
        print(f"::error::no se puede analizar {linea}")
    if actual["errores"]:
        return 1
    datos = cargar_base(args.raiz)
    try:
        subidas, bajadas = comparar(datos["base"], actual)
    except KeyError as error:
        print(f"::error::{error.args[0]}")
        return 1
    for linea in subidas:
        print(f"::error::copias locales de sha256 SUBEN: {linea}")
    if subidas:
        for linea in ficheros_que_suben(datos["base"], actual):
            print(f"  {linea}")
        print("No definas otra función sha256 en el motor: usa `from ddd_comun.hashing import sha256_bytes, sha256_fichero, sha256_texto` "
              "(con `motor/` en `sys.path`). La base solo puede bajar.")
        return 1
    for linea in bajadas:
        print(f"copias locales de sha256 bajan: {linea}")
    if bajadas and args.actualizar:
        escribir_base(args.raiz, datos, actual)
        print(f"base bajada en {BASE}: súbela en la misma PR")
        return 0
    if bajadas:
        print(f"Han bajado las copias: fija la mejora con `python motor/herramientas/contar_copias_sha256.py --actualizar` y sube {BASE}.")
        return 2
    print(f"copias locales de sha256: {actual['total']}, sin cambios respecto a la base")
    return 0


if __name__ == "__main__":
    sys.exit(main())
