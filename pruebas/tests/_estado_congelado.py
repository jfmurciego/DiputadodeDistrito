"""Versión 1.0.0; ayudante de tests T-253/T-322; 2026-11-30; candidato.
Raíz con copias de contratos y evidencias que las ejecuciones o la planificación reescriben, con sha256 en
MANIFEST.json (verificado al primer uso). Los tests la leen en vez del estado vivo del repositorio.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path

RAIZ = Path(__file__).resolve().parent / "fixtures/estado_congelado_t253"


@lru_cache(maxsize=None)
def raiz() -> Path:
    files = json.loads((RAIZ / "MANIFEST.json").read_text(encoding="utf-8"))["files"]
    for rel, sha in files.items():
        if hashlib.sha256((RAIZ / rel).read_bytes()).hexdigest() != sha:
            raise RuntimeError(f"fixture congelado alterado: {rel}")
    return RAIZ
