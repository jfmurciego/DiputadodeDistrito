#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fuentes oficiales permanentes en R2 (ARC-E): bajar y subir con verificación de sha256.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.2.2
CAMBIOS: 1.2.2 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
NOMBRE DE VERSIÓN: Fuentes de ARC-E en R2
FECHA: 2026-12-07
ESTADO: candidato
CAMBIOS: 1.2.1 (T-717): `_cp` usa `aws_r2.ejecutar` (timeouts y reintentos acotados; antes `subprocess.run` sin tope). El resto, idéntico.
CAMBIOS: 1.2.0 (T-443, D-188): transición al árbol nuevo de R2. Una entrada de índice puede llevar `clave_anterior` (la ruta vieja) junto a
  `clave` (la nueva): `bajar` prueba `clave` y, solo si el objeto falta, `clave_anterior`; un sha256 distinto falla cerrado (53) sin probar la
  otra. `claves()` y `cp_primera()` son el mismo respaldo para los demás lectores por índice. Sin `clave_anterior`, todo igual que en 1.1.0.
  1.1.0 (T-354): `traer` (bytes verificados o None) para la 03 de Galicia; una entrada con sha256 null (pendiente del script del propietario) cuenta como
  «no disponible» (rc 3). 1.0.0: fichero nuevo (T-299).
MOTIVO: el ZIP por mesa de Infoelectoral vivía solo en un release del repositorio; pasa a R2 (arc-e/fuentes/interior/) con su sha256 en
  el índice motor/orchestracion/fuentes_r2.json y la 03 lo lee de R2 (el release queda como respaldo hasta confirmación del Operador).
ANTERIOR: archivo/legacy/herramientas/fuente_r2_v1.2.0_20261122.py
QUÉ HACE: `bajar <nombre> <destino>`: baja de R2 la clave del índice y verifica el sha256 (si no cuadra, borra y sale 53; si no hay objeto o
  credenciales, sale 3 sin tocar red externa). `subir <nombre> <fichero>`: verifica el sha256 del índice y sube con metadato sha256.
USO: python motor/herramientas/fuente_r2.py bajar 02202307_MESA.zip infoelectoral-mesas.zip
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
_RAIZ_T717 = str(__import__("pathlib").Path(__file__).resolve().parents[1])
if _RAIZ_T717 not in __import__("sys").path:
    __import__("sys").path.insert(0, _RAIZ_T717)
try:  # T-717: aws con timeouts; copiada sin el paquete (tests, runners), el módulo vecino
    from herramientas import aws_r2  # noqa: E402
except ImportError:
    import aws_r2  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
INDICE = ROOT / "motor/orchestracion" / "fuentes_r2.json"


def sha256(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def ficha(nombre: str, indice: Path = INDICE) -> dict:
    return json.loads(indice.read_text(encoding="utf-8"))["fuentes"][nombre]


def _cp(origen: str, destino: str, extra: list[str] | None = None) -> None:
    ep = f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com"
    aws_r2.ejecutar(["s3", "cp", origen, destino, "--only-show-errors", *(extra or [])], ep, check=True)  # T-717


def claves(entrada: dict, campo: str = "clave") -> list[str]:
    """Claves de una entrada de índice en orden de lectura (T-443): `campo` (nueva) y `<campo>_anterior` (vieja), sin vacías ni repetidas."""
    out: list[str] = []
    for k in (entrada.get(campo), entrada.get(f"{campo}_anterior")):
        if k and k not in out:
            out.append(k)
    return out


def cp_primera(cp, bucket: str, lista, destino: str) -> str:
    """Baja a `destino` el primer objeto de `lista` que exista y devuelve su clave; si ninguno, relanza el último error."""
    lista = [lista] if isinstance(lista, str) else list(lista)
    if not lista:
        raise KeyError("sin clave")
    ultimo: Exception | None = None
    for k in lista:
        try:
            cp(f"s3://{bucket}/{k}", str(destino))
            return k
        except Exception as exc:  # noqa: BLE001 - sin objeto o sin red: se prueba la siguiente
            ultimo = exc
            Path(destino).unlink(missing_ok=True)
    raise ultimo  # type: ignore[misc]


def _pendiente(f: dict) -> bool:
    return not f.get("sha256")


def traer(nombre: str, cp=_cp, indice: Path = INDICE) -> bytes | None:
    """Bytes del objeto de R2 con sha256 verificado, o None (sin entrada, sin huella, sin credenciales, sin objeto o huella distinta)."""
    import tempfile

    try:
        f = ficha(nombre, indice)
    except (KeyError, OSError, ValueError):
        return None
    if _pendiente(f) or not os.environ.get("R2_BUCKET") or not os.environ.get("R2_ACCOUNT_ID"):
        return None
    with tempfile.TemporaryDirectory() as td:
        destino = Path(td) / "objeto"
        if bajar(nombre, destino, cp, indice) != 0:
            return None
        return destino.read_bytes()


def bajar(nombre: str, destino: Path, cp=_cp, indice: Path = INDICE) -> int:
    try:
        f = ficha(nombre, indice)
    except KeyError:
        print(f"fuente_r2: {nombre} no está en el índice", file=sys.stderr)
        return 3
    if _pendiente(f):
        print(f"fuente_r2: {nombre} sin sha256 en el índice (pendiente de subir)", file=sys.stderr)
        return 3
    if not os.environ.get("R2_BUCKET") or not os.environ.get("R2_ACCOUNT_ID"):
        print("fuente_r2: sin credenciales de R2", file=sys.stderr)
        return 3
    try:
        usada = cp_primera(cp, os.environ["R2_BUCKET"], claves(f), str(destino))
    except Exception as exc:  # noqa: BLE001 - sin objeto o sin red: el llamador usa su respaldo
        print(f"fuente_r2: {' ni '.join(claves(f))} no disponible en R2 ({exc})", file=sys.stderr)
        Path(destino).unlink(missing_ok=True)
        return 3
    real = sha256(Path(destino))
    if real != f["sha256"]:
        Path(destino).unlink(missing_ok=True)
        print(f"::error::FUENTE_R2_SHA256 {nombre}: {real} != {f['sha256']}", file=sys.stderr)
        return 53
    print(f"fuente_r2: {nombre} desde R2 ({usada}) sha256 verificado")
    return 0


def subir(nombre: str, fichero: Path, cp=_cp, indice: Path = INDICE) -> int:
    try:
        f = ficha(nombre, indice)
    except KeyError:
        print(f"fuente_r2: {nombre} no está en el índice", file=sys.stderr)
        return 3
    if _pendiente(f):
        print(f"fuente_r2: {nombre} sin sha256 en el índice (pendiente de subir)", file=sys.stderr)
        return 3
    real = sha256(fichero)
    if real != f["sha256"]:
        print(f"::error::FUENTE_R2_SHA256 {nombre}: {real} != {f['sha256']}", file=sys.stderr)
        return 53
    cp(str(fichero), f"s3://{os.environ['R2_BUCKET']}/{f['clave']}", ["--metadata", f"sha256={real}"])
    print(f"fuente_r2: {nombre} subida a {f['clave']}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for c in ("bajar", "subir"):
        p = sub.add_parser(c)
        p.add_argument("nombre")
        p.add_argument("ruta")
    a = ap.parse_args(argv)
    return bajar(a.nombre, Path(a.ruta)) if a.cmd == "bajar" else subir(a.nombre, Path(a.ruta))


if __name__ == "__main__":
    raise SystemExit(main())
