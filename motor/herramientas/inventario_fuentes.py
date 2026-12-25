#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Inventario de fuentes de ARC-E con estado controlado y copias calculadas (M-A1-11, auditoría 18-12-2026).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Estado enumerado y recuento de copias calculado
FECHA: 2026-12-18
ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: `estado` de las 659 entradas de motor/orchestracion/fuentes_r2.json era texto libre con 16 valores distintos (647 decían «pendiente»)
  y las copias únicas se contaban a mano (`fuentes_solo_ordenador`: «diez piezas»). Un inventario que no distingue «está en R2» de «falta subirlo»
  no sirve de control. Ahora `estado` es un valor de un conjunto cerrado, `nota` guarda el texto libre y el recuento sale de la herramienta.
ANTERIOR: ninguna (fichero nuevo)
QUÉ HACE: valida el índice sin red ni credenciales (no mira R2: «en_r2» es lo que el índice declara, lo contrasta el listado del Operador) y
  calcula los recuentos.
  Estados (`estado`): en_r2 · solo_release · solo_ordenador · pendiente_subir · pendiente_medir.
  Reglas: todo `estado` pertenece al conjunto; `sha256: null` solo con `pendiente_medir` y `pendiente_medir` solo con `sha256: null`; un `sha256`
  tiene 64 hexadecimales; `en_r2` exige `clave`; `nota`, si está, es texto.
  Copias (`copias`): 0 con `pendiente_medir` (nada medido); si no, 1 (la que el estado nombra) más 1 si hay una copia aparte en un release
  del repositorio (campo `release` o `respaldo`) y el estado no es ya `solo_release`. «Una sola copia» = las entradas con exactamente 1.
USO: python motor/herramientas/inventario_fuentes.py [--comprobar] [--indice RUTA] [--raiz DIR]
  sin opciones: imprime el recuento (los errores, como ::warning::); --comprobar: sale con 1 si hay algún error (::error::).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDICE = "motor/orchestracion/fuentes_r2.json"
ESTADOS = ("en_r2", "solo_release", "solo_ordenador", "pendiente_subir", "pendiente_medir")
_SHA256 = re.compile(r"^[0-9a-fA-F]{64}$")


def copias(ficha: dict) -> int:
    """Copias conocidas de una entrada, calculadas de su estado y de sus campos `release` y `respaldo` (nunca escritas a mano)."""
    estado = ficha.get("estado")
    if estado == "pendiente_medir":
        return 0
    aparte = estado != "solo_release" and bool(ficha.get("release") or ficha.get("respaldo"))
    return 1 + (1 if aparte else 0)


def errores(datos: dict) -> list[str]:
    """Incumplimientos del índice (lista vacía = válido)."""
    fuentes = datos.get("fuentes") if isinstance(datos, dict) else None
    if not isinstance(fuentes, dict) or not fuentes:
        return ["`fuentes` debe ser un objeto con al menos una entrada"]
    fallos: list[str] = []
    for nombre, ficha in fuentes.items():
        if not isinstance(ficha, dict):
            fallos.append(f"{nombre}: la entrada debe ser un objeto")
            continue
        estado = ficha.get("estado")
        if estado not in ESTADOS:
            fallos.append(f"{nombre}: estado {estado!r} fuera del conjunto {', '.join(ESTADOS)}")
        sha = ficha.get("sha256")
        if sha is None and estado != "pendiente_medir":
            fallos.append(f"{nombre}: sha256 nulo solo se admite con pendiente_medir (estado {estado!r})")
        if sha is not None and not (isinstance(sha, str) and _SHA256.match(sha)):
            fallos.append(f"{nombre}: sha256 no son 64 hexadecimales")
        if sha is not None and estado == "pendiente_medir":
            fallos.append(f"{nombre}: pendiente_medir exige sha256 nulo (ya está medido: use otro estado)")
        if estado == "en_r2" and not (isinstance(ficha.get("clave"), str) and ficha["clave"].strip()):
            fallos.append(f"{nombre}: en_r2 exige la clave de R2")
        if "nota" in ficha and not isinstance(ficha["nota"], str):
            fallos.append(f"{nombre}: nota debe ser texto")
    return fallos


def resumen(datos: dict) -> dict:
    """Recuentos del índice: por estado, sin copia, una sola copia (con su desglose por estado) y sha256 nulo."""
    fuentes = datos["fuentes"]
    por_estado = {e: sum(1 for f in fuentes.values() if f.get("estado") == e) for e in ESTADOS}
    una_sola = [f for f in fuentes.values() if copias(f) == 1]
    return {
        "entradas": len(fuentes),
        "por_estado": por_estado,
        "sin_copia": sum(1 for f in fuentes.values() if copias(f) == 0),
        "una_sola_copia": len(una_sola),
        "una_sola_copia_por_estado": {e: sum(1 for f in una_sola if f.get("estado") == e) for e in ESTADOS},
        "dos_o_mas_copias": sum(1 for f in fuentes.values() if copias(f) >= 2),
        "sha256_nulo": sum(1 for f in fuentes.values() if f.get("sha256") is None),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raiz", type=Path, default=ROOT)
    ap.add_argument("--indice", default=INDICE)
    ap.add_argument("--comprobar", action="store_true")
    a = ap.parse_args(argv)
    datos = json.loads((a.raiz / a.indice).read_text(encoding="utf-8"))
    fallos = errores(datos)
    for f in fallos:
        print(f"::{'error' if a.comprobar else 'warning'}::{a.indice}: {f}", file=sys.stderr)
    if not fallos:
        print(json.dumps(resumen(datos), ensure_ascii=False, indent=2))
    return 1 if (a.comprobar and fallos) else 0


if __name__ == "__main__":
    sys.exit(main())
