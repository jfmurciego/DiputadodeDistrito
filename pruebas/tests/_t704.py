"""T-704 (P20 1.0.13): deshace en memoria el parche exacto de Python de P26, para las equivalencias.

El paso «P26 entorno del motor 2» (en todos los jobs del motor que comparten la lista de pasos) vuelve de '3.13.18' al
flotante '3.13' de la 1.0.12. Solo se deshace si el valor es exactamente el de T-704.
"""
from __future__ import annotations

import copy

PASO = "P26 entorno del motor 2"
FIJO, FLOTANTE = "3.13.18", "3.13"


def deshacer(nombre, doc):
    if not str(nombre).startswith("p20-distritos"):
        return doc
    d = copy.deepcopy(doc)
    for job in (d.get("jobs") or {}).values():
        for s in job.get("steps") or []:
            if s.get("name") == PASO and str((s.get("with") or {}).get("python-version")) == FIJO:
                s["with"]["python-version"] = FLOTANTE
    return d
