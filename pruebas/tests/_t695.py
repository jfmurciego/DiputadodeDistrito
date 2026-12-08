"""T-695 (puerta 1.5.1, P40 1.11.1, P70 1.3.1): deshace en memoria SOLO los listados de artefactos por nombre (`artifacts?name=`).

Cada literal nuevo vuelve al listado `artifacts?per_page=100` sin nombre que tenían las versiones congeladas. Sirve a los tests de
equivalencia con copias anteriores; `pruebas/tests/test_t695_workflows_artefactos.py` lee los workflows reales, sin deshacer nada.
Idempotente: un texto que ya no lleva el literal nuevo queda igual.
"""
from __future__ import annotations

SUSTITUCIONES = (
    ('artifacts?name=$ARTIFACT_NAME&per_page=100")"  # T-695: por nombre', 'artifacts?per_page=100")"'),
    ('artifacts?name=$audit_name&per_page=100")"  # T-695: por nombre', 'artifacts?per_page=100")"'),
    ("artifacts?name=$2&per_page=100", "artifacts?per_page=100"),
    ("artifacts?name=$nombre&per_page=100", "artifacts?per_page=100"),
)
NOMBRES = ("P40 Publicación", "P70 Archivo")


def texto(t: str) -> str:
    for nuevo, viejo in SUSTITUCIONES:
        t = t.replace(nuevo, viejo)
    return t


def deshacer(o):
    """Recorre un documento YAML ya cargado y deshace los literales en todas sus cadenas."""
    if isinstance(o, dict):
        return {k: deshacer(v) for k, v in o.items()}
    if isinstance(o, list):
        return [deshacer(v) for v in o]
    return texto(o) if isinstance(o, str) else o
