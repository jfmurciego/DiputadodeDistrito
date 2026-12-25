#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: Apertura de URL con el esquema acotado
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: `urlopen` solo con https
FECHA: 2026-12-18
ESTADO: candidato — auditoría P40 (M-A8-17).
QUÉ HACE: `abrir_url_https(url, ...)` abre una URL (o una `urllib.request.Request`) con `urllib.request.urlopen` solo si su esquema es
  `https` (por defecto) y, si no lo es, lanza `ValueError` ANTES de abrir nada. `urlopen` acepta también `file:`, `ftp:` y `data:`: una URL
  que viene de configuración o de un fichero descargado podría leer un fichero local. `comprobar_esquema` hace solo la comprobación.
NO HACE: no valida el host ni el destino de una redirección (la biblioteca estándar ya rechaza redirigir a `file:`), no reintenta y no
  añade cabeceras. Solo biblioteca estándar.
USO: `with abrir_url_https(req, timeout=60) as resp:` en lugar de `urllib.request.urlopen(req, timeout=60)`; una herramienta que de verdad
  necesite `http` lo dice con `esquemas=("http", "https")`.
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: la auditoría del 18-12 (H-A8-12) contó 56 avisos S310 de ruff y 28 B310 de bandit: `urlopen` con una URL variable y sin acotar el esquema.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import urllib.request
from typing import Any, Iterable
from urllib.parse import urlsplit

ESQUEMAS_PERMITIDOS = ("https",)


def comprobar_esquema(url: Any, esquemas: Iterable[str] = ESQUEMAS_PERMITIDOS) -> str:
    """Devuelve la URL como texto si su esquema está en `esquemas`; si no, `ValueError` (`file:`, `ftp:`, `data:`, sin esquema…)."""
    texto = url.full_url if isinstance(url, urllib.request.Request) else str(url)
    esquema = urlsplit(texto.strip()).scheme.lower()
    permitidos = tuple(e.lower() for e in esquemas)
    if esquema not in permitidos:
        raise ValueError(f"esquema de URL no permitido ({esquema or 'vacío'}); se admite {'/'.join(permitidos)}: {texto[:120]}")
    return texto


def abrir_url_https(url: Any, *, timeout: float | None = None, data: bytes | None = None, context: Any = None,
                    esquemas: Iterable[str] = ESQUEMAS_PERMITIDOS):
    """`urllib.request.urlopen(url, ...)` con el esquema acotado a `esquemas` (por defecto solo `https`)."""
    comprobar_esquema(url, esquemas)
    kwargs: dict[str, Any] = {}
    if timeout is not None:
        kwargs["timeout"] = timeout
    if data is not None:
        kwargs["data"] = data
    if context is not None:
        kwargs["context"] = context
    return urllib.request.urlopen(url, **kwargs)  # noqa: S310  # nosec B310 - el esquema se acotó arriba
