#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
NÚCLEO: Escritura atómica de las salidas de M01-M03
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Escritura a `.tmp` y `os.replace`
FECHA: 2026-12-18
QUÉ HACE: `abrir_atomico` abre `<destino>.tmp` y, solo si el bloque termina sin error, lo mueve sobre `<destino>` con `os.replace`;
  `escribir_texto_atomico` es el atajo para un texto ya construido. `quitar` borra una salida anterior sin fallar si no existe.
POR QUÉ EXISTE: una excepción a mitad de la escritura dejaba el JSONL de M02 o el grafo de M03 a medias, con pinta de válido;
  ahora el destino conserva su contenido anterior (o no existe) y no queda ningún `.tmp` huérfano.
ESTADO: candidato — auditoría P33 (M-A2-08).
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: M-A2-08 de la auditoría del 18-12: «escritura atómica y validar antes de escribir» en M01-M03.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path


def ruta_parcial(destino) -> Path:
    """Ruta del fichero temporal de `destino` (`<nombre>.tmp` en la misma carpeta, para que `os.replace` sea atómico)."""
    destino = Path(destino)
    return destino.with_name(destino.name + ".tmp")


@contextmanager
def abrir_atomico(destino, modo: str = "w", **opciones):
    """Abre `<destino>.tmp`; al salir del bloque sin error lo mueve sobre `destino` (`os.replace`). Con una excepción borra el
    temporal y no toca `destino`. Crea la carpeta si falta. `modo` y `opciones` son los de `open` (por defecto texto)."""
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = ruta_parcial(destino)
    try:
        with open(parcial, modo, **opciones) as fh:
            yield fh
        os.replace(parcial, destino)
    finally:
        parcial.unlink(missing_ok=True)


def escribir_texto_atomico(destino, texto: str, *, encoding: str = "utf-8") -> None:
    """Escribe `texto` en `destino` de una vez (a `.tmp` y `os.replace`)."""
    with abrir_atomico(destino, "w", encoding=encoding) as fh:
        fh.write(texto)


def quitar(destino) -> None:
    """Borra `destino` y su temporal si existen (una salida obsoleta no debe sobrevivir a un fallo que la invalida)."""
    for ruta in (Path(destino), ruta_parcial(destino)):
        ruta.unlink(missing_ok=True)
