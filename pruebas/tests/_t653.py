"""T-653 (P20 1.0.11): deshace en memoria los pasos de diagnóstico automático como artefacto, para las equivalencias.

Quita los pasos «Subir diagnóstico automático (…)» y devuelve a «Publicar diagnóstico automático (…)» su forma de 1.0.9
(`GH_TOKEN` y sin `--dry-run --stage-dir`). Solo se deshace un paso si es exactamente el de T-653.
"""
from __future__ import annotations

import copy

SUFIJO = " --dry-run --stage-dir .ddd-diagnostico-auto"
PUBLICAR = "Publicar diagnóstico automático"
SUBIR = "Subir diagnóstico automático"


def deshacer(nombre, doc):
    if not str(nombre).startswith("p20-distritos"):
        return doc
    d = copy.deepcopy(doc)
    for job in (d.get("jobs") or {}).values():
        pasos = job.get("steps")
        if not pasos:
            continue
        nuevos = []
        for s in pasos:
            n = str(s.get("name", ""))
            if n.startswith(SUBIR):
                continue
            if n.startswith(PUBLICAR) and str(s.get("run", "")).endswith(SUFIJO):
                s["run"] = s["run"][: -len(SUFIJO)]
                s["env"] = {"GH_TOKEN": "${{ github.token }}"}
            nuevos.append(s)
        job["steps"] = nuevos
    return d
