"""T-704B (P20 1.0.18): deshace en memoria el paso de P26 a la imagen de producción, para las equivalencias.

Los pasos de P26 de los jobs de P20 que comparten la lista (M01-M06) vuelven a los de la 1.0.14 (copia (sin la cabecera de comentarios) con sha256 en
`tests/fixtures/t704b/`; en CI no hay `legacy/`): setup-python + pip y competir/verificar en el runner. El paso «parar la imagen» se quita.
Idempotente (sin efecto en un documento que ya no lleva los pasos de T-704B).
"""
from __future__ import annotations

import copy
import hashlib
from pathlib import Path

import yaml

from tests._uses_sin_version import sin_version

FIX = Path(__file__).resolve().parent / "fixtures" / "t704b" / "p20-distritos_1.0.14.yml"
SHA = "ef7f49b4578cbce0cb723bceb4d7299a3deefef2f7afb087d1dc1925703766de"
NUEVOS = {
    "P26 entorno del motor 2 (imagen de producción, T-704B)": "P26 entorno del motor 2",
    "P26 dependencias del motor 2 (las de la batería, dentro de la imagen)": "P26 dependencias del motor 2 (las de la batería)",
    "P26 competición del motor 2": "P26 competición del motor 2",
    "P26 verificar que el M06 es el plan ganador": "P26 verificar que el M06 es el plan ganador",
    "P26 parar la imagen (T-704B)": None,
}


def antes():
    datos = FIX.read_bytes()
    assert hashlib.sha256(datos).hexdigest() == SHA, "la copia congelada de P20 1.0.14 cambió"
    return sin_version(yaml.safe_load(datos.decode("utf-8")))  # como las demás copias congeladas: sin versión de la acción


def _viejos(doc):
    for job in (doc.get("jobs") or {}).values():
        if isinstance(job, dict) and any(s.get("name") == "P26 entorno del motor 2" for s in job.get("steps") or []):
            return {s["name"]: s for s in job["steps"] if "name" in s}
    raise AssertionError("la 1.0.14 no tiene los pasos de P26")


def deshacer(nombre, doc):
    if not str(nombre).startswith("p20-distritos"):
        return doc
    d = copy.deepcopy(doc)
    viejos = _viejos(antes())
    for job in (d.get("jobs") or {}).values():
        if not (isinstance(job, dict) and isinstance(job.get("steps"), list)):
            continue
        if not any(s.get("name") == "P26 parar la imagen (T-704B)" for s in job["steps"]):
            continue
        nuevos = []
        for s in job["steps"]:
            n = s.get("name")
            if n not in NUEVOS:
                nuevos.append(s)
            elif NUEVOS[n] is not None:
                nuevos.append(copy.deepcopy(viejos[NUEVOS[n]]))
        job["steps"] = nuevos
    return d
