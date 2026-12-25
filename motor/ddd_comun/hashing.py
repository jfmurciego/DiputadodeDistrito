#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: sha256 común (bytes, texto y fichero)
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: sha256 en un solo sitio
FECHA: 2026-12-18
ESTADO: candidato — auditoría M-A8-11 (fase 1) y M-A5-16.
QUÉ HACE: `sha256_bytes(datos)`, `sha256_texto(texto, codificacion="utf-8")` y `sha256_fichero(ruta, bloque=BLOQUE)` devuelven el sha256 en
  hexadecimal minúscula (64 caracteres). El fichero se lee por bloques de `BLOQUE` bytes (1 MiB): un fichero grande no entra entero en
  memoria. Es la implementación que sustituye a las `def sha256…` locales de las herramientas; el resultado es el mismo que el de cada
  copia migrada (hexdigest de `hashlib.sha256` sobre los mismos bytes).
FALLA CERRADO: un fichero que no existe, un directorio o un fichero ilegible lanzan `OSError` (`FileNotFoundError`, `IsADirectoryError`…): nunca se
  devuelve el sha256 de «nada». `sha256_bytes` rechaza un `str` (`TypeError`) y `sha256_texto` rechaza `bytes` (`TypeError`): no se adivina la
  codificación. Un `bloque` que no sea un entero positivo lanza `ValueError`.
NO HACE: comparar con un valor esperado ni leer manifiestos (eso es de cada herramienta), ni normalizar saltos de línea: hashea los bytes tal cual.
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: la auditoría a8 (H-A8-03) midió 112 `def *sha256*` locales con 55 cuerpos distintos (unos leen el fichero entero, otros por bloques, otros
  aceptan `str` y otros solo `Path`). Un arreglo transversal exigía tocar 94 ficheros versionados.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import hashlib
from os import PathLike

__all__ = ["BLOQUE", "sha256_bytes", "sha256_fichero", "sha256_texto"]

BLOQUE = 1 << 20  # 1 MiB: el tamaño que ya usaban las copias que leían por bloques


def sha256_bytes(datos: bytes | bytearray | memoryview) -> str:
    """sha256 hexadecimal (minúscula) de unos bytes. Un `str` lanza `TypeError`: codifícalo tú o usa `sha256_texto`."""
    return hashlib.sha256(datos).hexdigest()


def sha256_texto(texto: str, codificacion: str = "utf-8") -> str:
    """sha256 hexadecimal de un texto codificado (UTF-8 por defecto, estricto). Unos `bytes` lanzan `TypeError`: usa `sha256_bytes`."""
    if not isinstance(texto, str):
        raise TypeError(f"sha256_texto espera un str, no {type(texto).__name__}: para bytes usa sha256_bytes")
    return sha256_bytes(texto.encode(codificacion))


def sha256_fichero(ruta: str | PathLike[str], bloque: int = BLOQUE) -> str:
    """sha256 hexadecimal de un fichero, leído por bloques de `bloque` bytes. Falla (OSError) si no se puede leer: nunca devuelve el de «vacío»."""
    if isinstance(bloque, bool) or not isinstance(bloque, int) or bloque < 1:
        raise ValueError(f"bloque debe ser un entero positivo, no {bloque!r}")
    resumen = hashlib.sha256()
    with open(ruta, "rb") as fichero:
        for trozo in iter(lambda: fichero.read(bloque), b""):
            resumen.update(trozo)
    return resumen.hexdigest()
