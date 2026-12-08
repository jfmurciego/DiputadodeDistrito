"""T-612: deshace en memoria el cambio de P10 1.0.10 (paso «Exigir registro…» de p11_resultado) para comparar con
las copias congeladas anteriores. VERSIÓN: 1.0.0 · FECHA: 2026-12-01 · ANTERIOR: ninguna (fichero nuevo)."""
from __future__ import annotations

import copy

NUEVO = (
    'if [[ "$PERSIST_STATE" == true && "$PREPARATION_RESULT" == success && "$REGISTRATION_RESULT" != success ]]; then\n'
    '  echo "::error::La fuente fue preparada, pero falló su registro (p11_registrar: $REGISTRATION_RESULT); el estado PENDING no se evalúa sin registro."\n'
    'elif [[ "$PERSIST_STATE" == true && "$PREPARATION_RESULT" == success && "$GENERATION_PENDING_RESULT" != success ]]; then\n'
)
VIEJO = 'if [[ "$PERSIST_STATE" == true && "$PREPARATION_RESULT" == success && "$GENERATION_PENDING_RESULT" != success ]]; then\n'
PASO = "Exigir registro cuando la persistencia es obligatoria"


def deshacer(nombre, doc):
    # Vale para p10-fuentes y para sus vistas (`vista`): solo cambia el paso exacto, con el texto exacto.
    if not isinstance(doc, dict):
        return doc
    d = copy.deepcopy(doc)
    for job in (d.get("jobs") or {}).values():
        for paso in job.get("steps") or []:
            if paso.get("name") == PASO and NUEVO in str(paso.get("run") or ""):
                paso["run"] = paso["run"].replace(NUEVO, VIEJO, 1)
    return d
