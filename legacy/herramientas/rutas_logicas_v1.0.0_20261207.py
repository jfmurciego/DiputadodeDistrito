#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Nombres lógicos de los ficheros del motor (T-754, D-295): la huella depende del nombre y del contenido, no de la ruta.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Mapa nombre lógico → ruta física
FECHA: 2026-12-07
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: D-293 / D-295. Las huellas M04, M05, motor2, la reanudación y el verificador N08 usaban como clave la ruta
  relativa de cada fichero: mover una carpeta cambiaba todas las huellas e invalidaba los checkpoints de R2. Con este
  mapa la clave es el NOMBRE LÓGICO (la ruta de hoy, congelada) y solo se resuelve a ruta física para leer el fichero.
DISEÑO:
  - MAPA: prefijo lógico (una o más carpetas completas) → prefijo físico, relativo a la raíz del repositorio. Hoy es la
    identidad, así que las huellas no cambian; tras mover una carpeta (paso 2) solo cambia aquí su valor.
  - Lo que no está en el mapa se resuelve a sí mismo (datos/, docs/, operacion/: ya están en su sitio, D-293 fase 1).
  - Gana el prefijo más largo (p. ej. «visor/v2» antes que «visor»). Dos prefijos lógicos no pueden ir al mismo destino
    ni un destino puede quedar dentro de otro mapeado (lo exige `comprobar_mapa`, que se ejecuta al importar).
  - Este fichero NO entra en ninguna huella: cambiar el mapa no cambia ninguna (siempre que el contenido sea el mismo).
QUÉ HACE: `fisica`/`ruta` (lógico → físico), `logico` (físico → lógico) y `glob_logico` (glob con patrón lógico que
  devuelve nombres lógicos).
NO HACE: mover ficheros (eso es herramientas/mudanza.py, T-750) ni decidir qué entra en cada huella.
"""
from __future__ import annotations

from pathlib import Path, PurePosixPath

# Prefijo lógico → prefijo físico. Paso 1 (T-754): identidad. Paso 2: solo cambian los valores.
MAPA: dict[str, str] = {
    "modulos": "modulos",
    "ddd_core": "ddd_core",
    "ddd_motor2": "ddd_motor2",
    "ddd_ensemble": "ddd_ensemble",
    "paquetes": "paquetes",
    "configuracion": "configuracion",
    "territorios": "territorios",
    "orchestracion": "orchestracion",
    "inputs": "inputs",
    "herramientas": "herramientas",
    "tests": "tests",
    "legacy": "legacy",
    "visor/v2": "visor/v2",
}


def _partes(ruta: str) -> tuple[str, ...]:
    p = PurePosixPath(str(ruta).replace("\\", "/"))
    if p.is_absolute() or ".." in p.parts:
        raise ValueError(f"RUTA_LOGICA_INVALIDA: {ruta!r} (relativa a la raíz, sin '..')")
    return tuple(x for x in p.parts if x != ".")


def _traducir(ruta: str, mapa: dict[str, str]) -> str:
    partes = _partes(ruta)
    for n in range(len(partes), 0, -1):
        prefijo = "/".join(partes[:n])
        if prefijo in mapa:
            return "/".join((*_partes(mapa[prefijo]), *partes[n:]))
    return "/".join(partes)


def comprobar_mapa(mapa: dict[str, str] = MAPA) -> None:
    """Falla si el mapa no es invertible: destinos repetidos o un destino dentro de otro (sin ser el mismo anidamiento
    que su origen lógico)."""
    destinos = {"/".join(_partes(v)): "/".join(_partes(k)) for k, v in mapa.items()}
    if len(destinos) != len(mapa):
        raise ValueError("RUTAS_LOGICAS_DESTINO_REPETIDO")
    for d, k in destinos.items():
        for d2, k2 in destinos.items():
            if d != d2 and d.startswith(d2 + "/") and not k.startswith(k2 + "/"):
                raise ValueError(f"RUTAS_LOGICAS_AMBIGUO: {k}→{d} queda dentro de {k2}→{d2}")
    for k in mapa:  # la ida y la vuelta deben ser la identidad
        if logico(fisica(k + "/x", mapa), mapa) != k + "/x":
            raise ValueError(f"RUTAS_LOGICAS_NO_INVERTIBLE: {k}")


def fisica(logico_: str, mapa: dict[str, str] | None = None) -> str:
    """Ruta física (relativa a la raíz) del nombre lógico."""
    return _traducir(logico_, MAPA if mapa is None else mapa)


def logico(fisica_: str, mapa: dict[str, str] | None = None) -> str:
    """Nombre lógico de una ruta física (relativa a la raíz)."""
    mapa = MAPA if mapa is None else mapa
    return _traducir(fisica_, {v: k for k, v in mapa.items()})


def ruta(root: Path, logico_: str, mapa: dict[str, str] | None = None) -> Path:
    """Path físico absoluto (bajo `root`) del nombre lógico."""
    return Path(root) / fisica(logico_, mapa)


def glob_logico(root: Path, patron: str, mapa: dict[str, str] | None = None, *, recursivo: bool = False) -> list[str]:
    """Nombres lógicos de los ficheros que casan con el patrón lógico. El tramo inicial sin comodines se traduce con el
    mapa; el resto se aplica tal cual bajo esa carpeta física. Sin orden garantizado (ordena el llamador como antes).
    `recursivo=True` equivale a `rglob(patron_final)` bajo la carpeta lógica `patron` sin su último tramo."""
    root = Path(root)
    partes = _partes(patron)
    n = 0
    while n < len(partes) and not any(c in partes[n] for c in "*?["):
        n += 1
    if n == len(partes) and not recursivo:
        return [patron] if ruta(root, patron, mapa).is_file() else []
    if recursivo:
        n = min(n, len(partes) - 1)
    base_logica = "/".join(partes[:n])
    base_fisica = root / fisica(base_logica, mapa) if base_logica else root
    resto = "/".join(partes[n:])
    candidatos = base_fisica.rglob(resto) if recursivo else base_fisica.glob(resto)
    salida = []
    for p in candidatos:
        if not p.is_file():
            continue
        rel = p.relative_to(base_fisica).as_posix()
        salida.append(f"{base_logica}/{rel}" if base_logica else rel)
    return salida


comprobar_mapa()
