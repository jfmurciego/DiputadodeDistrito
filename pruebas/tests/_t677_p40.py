"""T-677 (p40-publicacion.yml 1.12.1; `_t677.py` es el de P00 Campaña): deshace en memoria SOLO los permisos por job de la P40.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-03 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
Devuelve el bloque `permissions` del workflow a la 1.12.0 y quita los de `preparar` y `publicar`, para que las equivalencias con
versiones congeladas sigan comparando el resto. Se aplica el primero (la más nueva).
"""
from __future__ import annotations

WORKFLOW = {"contents": "write", "actions": "read", "pages": "write", "id-token": "write"}


def deshacer_p40(d: dict) -> dict:
    """Devuelve p40-publicacion.yml como en la 1.12.0 (modifica `d`)."""
    assert d["permissions"] == {"contents": "read", "actions": "read"}, "falta el bloque mínimo de T-677"
    j = d["jobs"]
    assert j["preparar"].pop("permissions") == {"contents": "write", "actions": "read"}, "faltan los permisos de preparar"
    assert j["publicar"].pop("permissions") == WORKFLOW, "faltan los permisos de publicar"
    d["permissions"] = dict(WORKFLOW)
    return d
