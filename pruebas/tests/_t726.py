"""T-726 (P20 1.0.14): deshace en memoria el contrato de campaña de M01-M03 y «Preparar unidades internas».

Quita el paso «Contrato registrado en la campaña (T-726)» de todos los jobs de p20-distritos (M01-M06 comparten la lista
de pasos; en M04-M06 no corre). El resto queda como en la 1.0.13.
"""
from __future__ import annotations

import copy

PASO = "Contrato registrado en la campaña (T-726)"


def deshacer(nombre, doc):
    if not str(nombre).startswith("p20-distritos"):
        return doc
    d = copy.deepcopy(doc)
    for job in (d.get("jobs") or {}).values():
        if isinstance(job, dict) and isinstance(job.get("steps"), list):
            job["steps"] = [s for s in job["steps"] if s.get("name") != PASO]
    return d
