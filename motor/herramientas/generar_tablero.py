#!/usr/bin/env python3
"""Tablero de tareas generado desde las fichas de `archivo/docs/tareas/` (T-514, D-217).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.1 · FECHA: 2026-12-05 · ESTADO: candidato
CAMBIOS: 1.0.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
CAMBIOS 1.0.0 (T-514): fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: el plan pesa ~210 KB y mezcla qué, estado y criterio; criterio de T-514 (informe T-509, apartado 4): plan y tablero
  al día sin leer 190 KB; la CI falla si el tablero versionado difiere del generado y un test falla si una tarea abierta no
  tiene ficha con criterio. El recorte del plan es del Planificador; aquí solo la ficha, el tablero y las comprobaciones.
QUÉ HACE: lee `archivo/docs/tareas/T-*.md` (líneas `clave: valor` hasta la primera línea en blanco; el resto es texto libre) y
  escribe o comprueba `archivo/docs/TABLERO.md`. Solo biblioteca estándar, sin red, salida determinista.
Ficha: `id`, `estado`, `responsable`, `criterio` (obligatorio si la tarea está abierta) y, opcionales, `bloque`, `refs`.
Uso: python motor/herramientas/generar_tablero.py --escribir | --comprobar
Salida: 0 si todo cuadra; 1 con una línea «::error» por problema; 2 en uso erróneo.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
FICHAS = RAIZ / "archivo" / "docs" / "tareas"
TABLERO = RAIZ / "archivo" / "docs" / "TABLERO.md"
ESTADOS_ABIERTOS = ("PENDIENTE", "EN_CURSO", "REVISION", "RETENIDA", "ESPERA_PROPIETARIO", "ESPERA_CRITERIO")
ESTADOS_CERRADOS = ("HECHA", "CERRADA")
ESTADOS = ESTADOS_ABIERTOS + ESTADOS_CERRADOS
_ID = re.compile(r"^T-\d+[a-z]?$")
MIN_CRITERIO = 20


def _clave_orden(i: str) -> tuple[int, str]:
    m = re.match(r"T-(\d+)(.*)", i)
    return (int(m.group(1)), m.group(2)) if m else (10**9, i)


def leer_ficha(ruta: Path) -> dict[str, str]:
    campos: dict[str, str] = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        if not linea.strip():
            break
        m = re.match(r"^([a-z_]+):\s*(.*)$", linea)
        if m:
            campos[m.group(1)] = m.group(2).strip()
    return campos


def leer_fichas(carpeta: Path = FICHAS) -> list[tuple[Path, dict[str, str]]]:
    return [(p, leer_ficha(p)) for p in sorted(carpeta.glob("T-*.md"), key=lambda p: _clave_orden(p.stem))]


def validar(fichas: list[tuple[Path, dict[str, str]]]) -> list[str]:
    errores, vistos = [], set()
    for ruta, f in fichas:
        n = ruta.name
        i = f.get("id", "")
        if not _ID.match(i) or n != f"{i}.md":
            errores.append(f"{n}: `id` ausente o distinto del nombre del fichero")
        elif i in vistos:
            errores.append(f"{n}: id repetido")
        vistos.add(i)
        if f.get("estado") not in ESTADOS:
            errores.append(f"{n}: `estado` debe ser uno de {', '.join(ESTADOS)}")
        if not f.get("responsable"):
            errores.append(f"{n}: falta `responsable`")
        if f.get("estado") in ESTADOS_ABIERTOS and len(f.get("criterio", "")) < MIN_CRITERIO:
            errores.append(f"{n}: tarea abierta sin `criterio` (mínimo {MIN_CRITERIO} caracteres)")
    return errores


def tablero(fichas: list[tuple[Path, dict[str, str]]]) -> str:
    fs = sorted((f for _, f in fichas), key=lambda f: _clave_orden(f.get("id", "")))
    cuenta = Counter(f.get("estado", "?") for f in fs)
    out = ["# Tablero de tareas", "",
           "Generado por `herramientas/generar_tablero.py` desde `archivo/docs/tareas/` (T-514). No se edita a mano: cambia la ficha y "
           "ejecuta `python herramientas/generar_tablero.py --escribir`.", "",
           "Resumen: " + " · ".join(f"{e} {cuenta[e]}" for e in ESTADOS if cuenta[e]) + f" · total {len(fs)}", "",
           "## Abiertas", "", "| Tarea | Estado | Responsable | Criterio | Refs |", "|---|---|---|---|---|"]
    for f in fs:
        if f.get("estado") in ESTADOS_ABIERTOS:
            out.append(f"| {f['id']} | {f['estado']} | {f.get('responsable', '')} | {f.get('criterio', '')} | {f.get('refs', '')} |")
    out += ["", "## Cerradas", ""]
    cerradas = [f["id"] for f in fs if f.get("estado") in ESTADOS_CERRADOS]
    out.append(", ".join(cerradas) if cerradas else "Ninguna.")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--escribir", action="store_true")
    g.add_argument("--comprobar", action="store_true")
    p.add_argument("--fichas", type=Path, default=FICHAS)
    p.add_argument("--tablero", type=Path, default=TABLERO)
    a = p.parse_args(argv)
    fichas = leer_fichas(a.fichas)
    errores = validar(fichas)
    if not errores:
        nuevo = tablero(fichas)
        if a.escribir:
            a.tablero.write_text(nuevo, encoding="utf-8", newline="\n")
        elif not a.tablero.exists() or a.tablero.read_text(encoding="utf-8") != nuevo:
            errores.append(f"{a.tablero.name} difiere del generado: ejecuta --escribir y súbelo")
    for e in errores:
        print(f"::error::{e}", file=sys.stderr)
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
