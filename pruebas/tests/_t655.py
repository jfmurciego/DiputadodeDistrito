"""T-655: deshace en memoria que la puerta de validación sea una acción compuesta, para las equivalencias con copias congeladas.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-16 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
Restituye los jobs llamadores (`puerta_01` a `puerta_04` de la cadena y `validar_m08` de P70) como llamadas al workflow reutilizable
`_reutilizable-puerta-validacion.yml` (`fixtures/t655/llamadores_previos.json`, volcado de los jobs antes de T-655). Idempotente; es la capa
más reciente de la cadena y de P70: se deshace la primera.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

PREVIOS = json.loads((Path(__file__).parent / "fixtures" / "t655" / "llamadores_previos.json").read_text(encoding="utf-8"))
ACCION = "./.github/actions/puerta-validacion"


def _usa_accion(job) -> bool:
    return any(s.get("uses") == ACCION for s in (job or {}).get("steps") or [])


def deshacer(doc):
    if not isinstance(doc, dict):
        return doc
    jobs = doc.get("jobs") or {}
    tocados = {j for j, job in jobs.items() if _usa_accion(job)}
    if not tocados:
        return doc
    d = copy.deepcopy(doc)
    for fichero in PREVIOS.values():
        for j, previo in fichero.items():
            if j in tocados:
                d["jobs"][j] = copy.deepcopy(previo)
    return d


def con(job):
    """Entradas de una puerta: las del paso con la acción compuesta (o las del `with` de la llamada, antes de T-655)."""
    if "with" in job:
        return job["with"]
    return next(s for s in job["steps"] if s.get("uses") == ACCION)["with"]
