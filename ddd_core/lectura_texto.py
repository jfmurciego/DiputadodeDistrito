"""PROYECTO: Diputado de Distrito
COMPONENTE: muestra de texto de un fichero binario sin cortar caracteres
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Muestra con decodificador incremental estricto
FECHA: 2026-12-03
ESTADO: candidato
QUÉ HACE: lee los primeros `n` bytes de un flujo binario y los decodifica con un decodificador incremental estricto:
  un carácter multibyte partido por el límite de `n` bytes queda fuera de la muestra en vez de dar UnicodeDecodeError;
  un byte que no es de la codificación declarada sigue fallando (sin errors="ignore" ni "replace").
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: T-714. M01 decodificaba `read(4096)` entero en modo estricto y Toledo (nac45) cayó en el lote 2 de la campaña
  (run 47096278205, job 144244860837): el byte 0xc3 de «sección» estaba en la posición 4092 y su par en la 4096.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import codecs
from typing import BinaryIO

TAMANO_MUESTRA = 4096


def leer_muestra(binario: BinaryIO, encoding: str, n: int = TAMANO_MUESTRA) -> str:
    """Texto de los primeros `n` bytes de `binario`. Si el flujo da menos de `n` bytes (fin del fichero) la
    decodificación es final y una secuencia incompleta falla; si no, el resto de un carácter partido se descarta."""
    bloque = binario.read(n)
    decodificador = codecs.getincrementaldecoder(encoding)(errors="strict")
    return decodificador.decode(bloque, final=len(bloque) < n)
