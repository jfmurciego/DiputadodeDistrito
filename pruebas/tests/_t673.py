"""P10 1.4.0 (T-673): deshace en memoria la fusión de `p11_generation_pending` en `p11_registrar`, para las equivalencias.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-16 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
Restituye los tres jobs de P11 (registrar, generation_pending y resultado) y la salida `prepared_source_ref` tal como estaban en P10 1.3.0
(`fixtures/t673/previo.json`, volcado de esa versión y de su vista). Idempotente; es la capa más reciente de P10: se deshace la primera.
Sirve al workflow (`p11_*`) y a su vista (`registrar`, `generation_pending`, `resultado`).
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

PREVIO = json.loads((Path(__file__).parent / "fixtures" / "t673" / "previo.json").read_text(encoding="utf-8"))


ORDEN = {"p10": ("p11_registrar", "p11_generation_pending", "p11_resultado"), "vista": ("registrar", "generation_pending", "resultado")}


def _on(d):
    return d.get("on") if "on" in d else d.get(True)


def _forma(d):
    jobs = d.get("jobs") or {}
    if "p11_registrar" in jobs and "p11_generation_pending" not in jobs:
        return "p10"
    if "territoriales" in jobs and "registrar" in jobs and "generation_pending" not in jobs:
        return "vista"
    return None


def _ajustar(job, fijado, entorno=True):
    """Si el documento se cargó sin versiones en `uses` (tests._uses_sin_version), los jobs restituidos también."""
    if not entorno:  # la capa de T-379 2a (entorno `registro`) ya se deshizo en el documento
        job.pop("environment", None)
    if not fijado:
        for paso in job.get("steps") or []:
            if "@" in str(paso.get("uses", "")):
                paso["uses"] = paso["uses"].split("@", 1)[0]
    return job


def deshacer(nombre, doc):
    if not isinstance(doc, dict) or _forma(doc) is None:
        return doc
    d = copy.deepcopy(doc)
    forma = _forma(d)
    previo = PREVIO[forma]
    jobs = d["jobs"]
    fijado = any("@" in str(p.get("uses", "")) for j in jobs.values() for p in (j or {}).get("steps") or [])
    ref = jobs.get("p11_registrar") or jobs.get("registrar") or {}
    entorno = "environment" in ref
    resultado, puesto = {}, False
    for k, job in jobs.items():
        if k in previo["jobs"]:
            if not puesto:  # los tres jobs viejos ocupan el sitio del primero que existía
                for kv in ORDEN[forma]:
                    jv = previo["jobs"][kv]
                    resultado[kv] = _ajustar(copy.deepcopy(jv), fijado, entorno)
                puesto = True
            continue
        resultado[k] = job
    d["jobs"] = resultado
    salidas = (_on(d).get("workflow_call") or {}).get("outputs") or {}
    if "prepared_source_ref" in salidas:
        salidas["prepared_source_ref"] = copy.deepcopy(previo["salida"])
    return d
