"""P10 1.3.0: deshace en memoria SOLO lo que añadió el tipo «Escaños de autonómicas (solo lectura)», para las equivalencias con copias congeladas.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-12 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
Deshace: la opción del botón, su caso y su rama en el paso de entrada y el job `p16_escanos`. Idempotente. Es la capa más reciente de P10: se
deshace la primera (antes que `_t737`).
"""
from __future__ import annotations

import copy

OPCION = "Escaños de autonómicas (solo lectura)"
CASO = '|"Escaños de autonómicas (solo lectura)"'
ENTRADA = ('elif [[ "$TIPO" == "Escaños de autonómicas"* ]]; then\n'
           '  [[ "$TERRITORIO" == "autonomicas-escanos" ]] || { echo "::error::Escaños de autonómicas: «territorio» debe ser «autonomicas-escanos»."; exit 2; }\n')


def _on(d):
    return d.get("on") if "on" in d else d.get(True)


def tocado(d) -> bool:
    return "p16_escanos" in (d.get("jobs") or {}) or OPCION in str(d)


def deshacer(nombre, doc):
    if not str(nombre).startswith("p10-fuentes") or not tocado(doc):
        return doc
    return deshacer_en_sitio(copy.deepcopy(doc))


def deshacer_en_sitio(d):
    (d.get("jobs") or {}).pop("p16_escanos", None)
    tipo = (((_on(d) or {}).get("workflow_dispatch") or {}).get("inputs") or {}).get("tipo") or {}
    if OPCION in (tipo.get("options") or []):
        tipo["options"] = [o for o in tipo["options"] if o != OPCION]
    for paso in ((d.get("jobs") or {}).get("entrada") or {}).get("steps") or []:
        if isinstance(paso.get("run"), str):
            paso["run"] = paso["run"].replace(CASO, "").replace(ENTRADA, "")
    return d
