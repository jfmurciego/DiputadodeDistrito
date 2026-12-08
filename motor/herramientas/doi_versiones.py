#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Registro versión → DOI de las versiones que publica P50 (T-678, diseño T-532, D-243, D-271).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.1
NOMBRE DE VERSIÓN: Registro de DOI por versión
FECHA: 2026-12-08
ESTADO: candidato
ANTERIOR: archivo/legacy/herramientas/doi_versiones_v1.0.0_20261202.py
CAMBIOS: 1.0.1 (T-767): SERIE = concepto 24093967 (el 24448721 era DOI de una versión). 1.0.0: fichero nuevo.
QUÉ HACE: `anadir --informe informe_zenodo.json --sumas SHA256SUMS [--ruta web/visor/v4/doi_versiones.json]` añade una fila por versión
  depositada (versión, etiqueta, entorno, DOI de versión y de concepto, fecha, paquetes con su sha256). Solo añade: si la versión ya
  está en ese entorno con otro DOI, falla; si es idéntica, no hace nada. `comprobar --version V --entorno E` falla si falta la fila.
  `faltantes(versiones, filas)` devuelve las versiones publicadas con paquete que no tienen fila (lo usa el test).
ENTORNOS: `prueba` = sandbox de Zenodo (DOI 10.5072/…, solo registro, la web no los muestra); `Zenodo` = real (10.5281/…).
Sin red: lee el informe que ya devolvió el depósito. Nada se inventa: sin DOI en el informe no hay fila.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

RUTA = Path(__file__).resolve().parents[2] / "web/visor" / "v4" / "doi_versiones.json"
SERIE = "10.5281/zenodo.24093967"  # DOI de concepto de la serie (README y CITATION.cff)
DOI = {"Zenodo": re.compile(r"^10\.5281/zenodo\.\d+$"), "prueba": re.compile(r"^10\.5072/zenodo\.\d+$")}
_VERSION = re.compile(r"^\d+\.\d+\.\d+$")
_PAQUETE = re.compile(r"^([0-9a-f]{64})\s+\*?ddd-(.+)-v(\d+\.\d+\.\d+)\.tar\.gz$")


class ErrorDoi(Exception):
    pass


def leer(ruta: Path = RUTA) -> dict:
    if not ruta.exists():
        return {"serie": {"doi": SERIE}, "versiones": []}
    d = json.loads(ruta.read_text(encoding="utf-8"))
    if not isinstance(d, dict) or not isinstance(d.get("versiones"), list):
        raise ErrorDoi("DOI_FORMATO: falta la lista `versiones`")
    return d


def paquetes_de(sumas: str, version: str) -> list[dict]:
    out = []
    for linea in sumas.splitlines():
        m = _PAQUETE.match(linea.strip())
        if m and m.group(3) == version:
            out.append({"territorio": m.group(2), "sha256": m.group(1)})
    return sorted(out, key=lambda p: p["territorio"])


def fila_de(informe: dict, sumas: str, fecha: str) -> dict:
    entorno, version, doi = informe.get("destino"), informe.get("version"), informe.get("doi")
    if entorno not in DOI:
        raise ErrorDoi(f"DOI_ENTORNO: {entorno!r}")
    if not informe.get("publicado") or not doi:
        raise ErrorDoi("DOI_SIN_PUBLICAR: el informe no trae DOI; no se inventa")
    if not (isinstance(version, str) and _VERSION.match(version)) or not DOI[entorno].match(str(doi)):
        raise ErrorDoi(f"DOI_INVALIDO: versión {version!r}, DOI {doi!r}")
    concepto = informe.get("doi_concepto")
    if concepto is not None and not DOI[entorno].match(str(concepto)):
        raise ErrorDoi(f"DOI_INVALIDO: concepto {concepto!r}")
    paquetes = paquetes_de(sumas, version)
    if not paquetes:
        raise ErrorDoi("DOI_SIN_PAQUETES: el SHA256SUMS no trae paquetes de esa versión")
    return {"version": version, "tag": informe.get("tag") or f"mapas-v{version}", "entorno": entorno, "doi": doi,
            "concepto": concepto, "fecha": fecha, "paquetes": paquetes}


def anadir(ruta: Path, fila: dict) -> bool:
    """Añade la fila; True si cambió el fichero. Nunca reescribe una fila existente."""
    d = leer(ruta)
    for f in d["versiones"]:
        if f.get("version") == fila["version"] and f.get("entorno") == fila["entorno"]:
            if f.get("doi") == fila["doi"]:
                return False
            raise ErrorDoi(f"DOI_YA_REGISTRADO: {fila['version']} ({fila['entorno']}) ya tiene {f.get('doi')}; solo se añade")
    d["versiones"].append(fila)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return True


def faltantes(versiones: list[str], filas: list[dict], entorno: str = "Zenodo") -> list[str]:
    con = {f.get("version") for f in filas if f.get("entorno") == entorno and f.get("doi")}
    return sorted(v for v in versiones if v not in con)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a1 = sub.add_parser("anadir")
    a1.add_argument("--informe", required=True)
    a1.add_argument("--sumas", required=True)
    a1.add_argument("--fecha", required=True, help="AAAA-MM-DD")
    a1.add_argument("--ruta", default=str(RUTA))
    c = sub.add_parser("comprobar")
    c.add_argument("--version", required=True)
    c.add_argument("--entorno", required=True, choices=sorted(DOI))
    c.add_argument("--ruta", default=str(RUTA))
    a = ap.parse_args(argv)
    try:
        if a.cmd == "anadir":
            informe = json.loads(Path(a.informe).read_text(encoding="utf-8"))
            fila = fila_de(informe, Path(a.sumas).read_text(encoding="utf-8"), a.fecha)
            print("añadida" if anadir(Path(a.ruta), fila) else "ya estaba")
            return 0
        if faltantes([a.version], leer(Path(a.ruta)).get("versiones", []), a.entorno):
            raise ErrorDoi(f"DOI_FALTA: la versión {a.version} ({a.entorno}) no tiene fila en {a.ruta}")
        return 0
    except (ErrorDoi, OSError, ValueError) as e:
        print(f"::error::{e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
