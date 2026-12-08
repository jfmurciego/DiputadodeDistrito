"""T-737 (P10 1.2.0): deshace en memoria SOLO lo que añadió T-737, para las equivalencias con copias congeladas
(`test_t379_3b_workflows`, `test_t379_2b_campana`, …).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-05 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
Deshace: la opción «Snapshot de EleccionesDB y subir a R2» del botón, su caso y su rama en el paso de entrada, su trozo del grupo de
concurrencia y el job `p15_snapshot`. Idempotente; si no hay nada que deshacer, no toca nada. Es la capa más reciente de P10: se
deshace la primera (antes que `_t721`).
"""
from __future__ import annotations

import copy

OPCION = "Snapshot de EleccionesDB y subir a R2"
CASO = '|"Snapshot de EleccionesDB y subir a R2"'
ENTRADA = ('if [[ "$TIPO" == "Snapshot de EleccionesDB"* ]]; then\n'
           '  [[ "$TERRITORIO" == "eleccionesdb" ]] || { echo "::error::Snapshot de EleccionesDB: «territorio» debe ser «eleccionesdb»."; exit 2; }\n'
           'el')
GRUPO = "startsWith(inputs.tipo, 'Snapshot de EleccionesDB') && 'ddd-snapshot-eleccionesdb' || "


def _on(d):
    return d.get("on") if "on" in d else d.get(True)


def tocado(d) -> bool:
    return "p15_snapshot" in (d.get("jobs") or {}) or OPCION in str(d)


def deshacer(nombre, doc):
    if not str(nombre).startswith("p10-fuentes") or not tocado(doc):
        return doc
    return deshacer_en_sitio(copy.deepcopy(doc))


def deshacer_en_sitio(d):
    """Lo mismo sobre `d` (lo usa `_t379_2b.sin_t449`, que muta en sitio y corre antes que la capa de la 3b en la 2a)."""
    (d.get("jobs") or {}).pop("p15_snapshot", None)
    c = d.get("concurrency")
    if isinstance(c, dict):
        c["group"] = str(c.get("group", "")).replace(GRUPO, "")
    tipo = (((_on(d) or {}).get("workflow_dispatch") or {}).get("inputs") or {}).get("tipo") or {}
    if OPCION in (tipo.get("options") or []):
        tipo["options"] = [o for o in tipo["options"] if o != OPCION]
    for paso in ((d.get("jobs") or {}).get("entrada") or {}).get("steps") or []:
        if isinstance(paso.get("run"), str):
            paso["run"] = paso["run"].replace(CASO, "").replace(ENTRADA, "")
    return d
