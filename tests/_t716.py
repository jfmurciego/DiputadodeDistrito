"""T-716 (P20 1.0.13): deshace en memoria la vista de campaña del paso «Resolver territorio, edición y recorrido necesario»
(resolver_interfaz), para las equivalencias. Devuelve el paso a su forma de 1.0.12 tomándolo de la copia legacy congelada.
"""
from __future__ import annotations

import copy
from pathlib import Path

import yaml

PASO = "Resolver territorio, edición y recorrido necesario"
LEGACY = Path(__file__).resolve().parents[1] / "legacy/workflows/p20-distritos_v1.0.12_20261203.yml"


def deshacer(nombre, doc):
    if not str(nombre).startswith("p20-distritos"):
        return doc
    d = copy.deepcopy(doc)
    viejo = next(s for s in yaml.safe_load(LEGACY.read_text(encoding="utf-8"))["jobs"]["resolver_interfaz"]["steps"]
                 if s.get("name") == PASO)
    for s in d["jobs"]["resolver_interfaz"]["steps"]:
        if s.get("name") == PASO and "VISTA_CAMPANA" in str(s.get("run", "")):
            s["run"], s["env"] = viejo["run"], copy.deepcopy(viejo["env"])
    return d
