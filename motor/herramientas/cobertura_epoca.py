#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cobertura por época del histórico en el índice público de datos abiertos (M-A5-18).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: H-A5-11 de la auditoría del 18-12-2026: de las 52 provincias, solo 27 a 51 están listas para generar el mapa de su época según la elección (LISTA); el resto se bloquea o se aparta
  (correcto: falla cerrado), pero nada público decía qué provincia falta en qué elección ni por qué.
ANTERIOR: ninguna (fichero nuevo)
QUÉ HACE: lee los contratos por época versionados (`motor/configuracion/historico_epoca/contrato_AAAA_MM.json`, los mismos de los que `catalogo_historico_epoca.py` deriva el
  catálogo) y escribe `datos/abiertos/cobertura_epoca.json`: por elección, cuántas provincias hay en cada estado (con la huella del contrato) y, por provincia (`nacNN`) y elección,
  `estado` (`LISTA`, `BLOQUEADA_RELLENO`, `BLOQUEADA_SIN_DATO`, `APARTADA_VOTOS` o `APARTADA`) y, si no es LISTA, el `motivo`. El motivo sale de una tabla cerrada (`MOTIVOS`) con la regla
  que aplica `contrato_historico_epoca.py`; un estado que la tabla no conoce falla cerrado (nunca se publica un no-LISTA sin motivo). Solo biblioteca estándar, sin red; no toca
  contratos, catálogo, política, huellas ni el visor.
  `comprobar` sale con 1 si el fichero versionado no es el que salen de los contratos.
USO: python motor/herramientas/cobertura_epoca.py generar|comprobar [--raiz DIR]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "ddd.cobertura-epoca/1.0"
CONTRATOS = "motor/configuracion/historico_epoca"
SALIDA = "datos/abiertos/cobertura_epoca.json"
RE_CONTRATO = re.compile(r"^contrato_(\d{4})_(\d{2})\.json$")
ESTADO_LISTA = "LISTA"
# Qué quiere decir LISTA (texto a revisar por el propietario): el contrato de la época la da por lista para generar su mapa; no dice que el mapa esté ya generado ni publicado (ESTADO.md: épocas «sin publicar»).
TEXTO_LISTA = "lista para generar el mapa de la época, según el contrato de esa época; no quiere decir que el mapa esté ya generado ni publicado"
# Estado → motivo (texto a revisar por el propietario). Regla y decisión según `contrato_historico_epoca.py` (estado de cada provincia) y sus contratos.
MOTIVOS = {
    "BLOQUEADA_RELLENO": "más del 1 % de la población de la provincia en esa época es una estimación y no un dato del INE (D-126, D-128): no se publica el mapa de esa época",
    "BLOQUEADA_SIN_DATO": "sin dato de población por sección de esa época en ningún año (D-128): no se publica el mapa de esa época",
    "APARTADA_VOTOS": "votos de secciones que el seccionado de esa época no trae por encima del 0,1 % de los votos de la provincia (D-158): provincia apartada hasta decisión del propietario",
    "APARTADA": "secciones con población cuya sucesora cae en otra provincia (D-153): provincia apartada",
}
ESTADOS = (ESTADO_LISTA, *MOTIVOS)


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def construir(raiz: Path = ROOT) -> dict:
    carpeta = raiz / CONTRATOS
    contratos = sorted(f for f in carpeta.iterdir() if RE_CONTRATO.match(f.name))
    if not contratos:
        raise ValueError(f"COBERTURA_SIN_CONTRATOS {carpeta}")
    elecciones: dict[str, dict] = {}
    provincias: dict[str, dict] = {}
    for f in contratos:
        c = json.loads(f.read_text(encoding="utf-8"))
        eleccion = str(c["eleccion"])
        por_estado: dict[str, int] = {}
        for p in c["provincias"].values():
            estado = p["estado"]
            if estado not in ESTADOS:
                raise ValueError(f"COBERTURA_ESTADO_SIN_MOTIVO {f.name} {p.get('territorio')}: {estado!r} no está en la tabla de motivos")
            por_estado[estado] = por_estado.get(estado, 0) + 1
            fila = {"estado": estado}
            if estado != ESTADO_LISTA:
                fila["motivo"] = MOTIVOS[estado]
            ent = provincias.setdefault(p["territorio"], {"provincia": p["provincia"], "elecciones": {}})
            ent["elecciones"][eleccion] = fila
        elecciones[eleccion] = {"fecha": c["fecha"], "contrato": f"{CONTRATOS}/{f.name}", "contrato_sha256": sha256(f),
                                "provincias": len(c["provincias"]), "por_estado": dict(sorted(por_estado.items()))}
    return {
        "schema": SCHEMA,
        "descripcion": "Cobertura de los mapas por época de las elecciones generales anteriores a 2023: por provincia y elección, si la provincia está lista para generar el mapa de su época (LISTA) o no, y el motivo. Estar lista no quiere decir que el mapa esté ya generado ni publicado.",
        "estados": {ESTADO_LISTA: TEXTO_LISTA, **MOTIVOS},
        "elecciones": elecciones,
        "provincias": dict(sorted(provincias.items())),
    }


def texto(raiz: Path = ROOT) -> str:
    return json.dumps(construir(raiz), ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def comprobar(raiz: Path = ROOT) -> list[str]:
    ruta = raiz / SALIDA
    if not ruta.is_file():
        return [f"falta {SALIDA}"]
    return [] if ruta.read_text(encoding="utf-8") == texto(raiz) else [f"{SALIDA} no coincide con los contratos por época: regenerar con `cobertura_epoca.py generar`"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("orden", choices=["generar", "comprobar"])
    ap.add_argument("--raiz", type=Path, default=ROOT)
    a = ap.parse_args(argv)
    if a.orden == "comprobar":
        errores = comprobar(a.raiz)
        for e in errores:
            print("ERROR", e)
        print("OK" if not errores else f"{len(errores)} errores")
        return 1 if errores else 0
    salida = a.raiz / SALIDA
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(texto(a.raiz), encoding="utf-8")
    print(f"{SALIDA}: {sum(len(e['elecciones']) for e in json.loads(salida.read_text(encoding='utf-8'))['provincias'].values())} pares provincia × elección")
    return 0


if __name__ == "__main__":
    sys.exit(main())
