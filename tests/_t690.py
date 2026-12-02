"""T-690 (P20 1.0.9): deshace en memoria el `--source-commit` de la acreditación P24 para las equivalencias.

pre_m04_evidence: quita `--source-commit "$SOURCE_REF"` de la orden de materializar. pre_m04_diagnostic: vuelve a
`git rev-parse HEAD` como identidad de la evaluación no habilitante. Solo se deshace un texto si es exactamente el de
T-690.
"""
from __future__ import annotations

import copy

SUSTITUCIONES = (
    ('"${source_args[@]}" --source-commit "$SOURCE_REF" --output', '"${source_args[@]}" --output'),
    ("# T-690: en campaña HEAD es el commit local del ensayo; la identidad es el commit del código.\n"
     'code_commit="$(python3 herramientas/checkout_inmovil.py --esperado "$SOURCE_REF")"\n', ""),
    ('"$capability" "$reason" "$code_commit" <<\'PY\'', '"$capability" "$reason" <<\'PY\''),
    ("territory,edition,run_id,status,stage,capability,reason,code_commit=sys.argv[1:]",
     "territory,edition,run_id,status,stage,capability,reason=sys.argv[1:]"),
    ("    reason=reason,\n    source_commit=code_commit,\n)", "    reason=reason,\n)"),
    ('echo "source_commit=$code_commit"', 'echo "source_commit=$(git rev-parse HEAD)"'),
)


def deshacer(nombre, doc):
    if not str(nombre).startswith("p20-distritos"):
        return doc
    d = copy.deepcopy(doc)
    for j in ("pre_m04_evidence", "pre_m04_diagnostic"):
        for s in ((d.get("jobs") or {}).get(j) or {}).get("steps") or []:
            if isinstance(s.get("run"), str):
                for nuevo, viejo in SUSTITUCIONES:
                    s["run"] = s["run"].replace(nuevo, viejo)
    return d
