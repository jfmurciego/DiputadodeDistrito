"""T-690 (P20 1.0.9, P10 1.0.11): deshace en memoria la identidad del código en la ruta de campaña, para las equivalencias.

P20 pre_m04_evidence: quita `--source-commit "$SOURCE_REF"` de la orden de materializar. P20 pre_m04_diagnostic y P10
p11_generation_pending (y sus vistas): vuelven a `git rev-parse HEAD` como identidad de la evaluación no habilitante.
Solo se deshace un texto si es exactamente el de T-690 (ninguno existía antes), en cualquier job.
"""
from __future__ import annotations

import copy

SUSTITUCIONES = (
    ('"${source_args[@]}" --source-commit "$SOURCE_REF" --output', '"${source_args[@]}" --output'),
    ("# T-690: en campaña HEAD es el commit local del ensayo; la identidad es el commit del código.\n"
     'code_commit="$(python3 motor/herramientas/checkout_inmovil.py --esperado "$SOURCE_REF")"\n', ""),
    ("# En campaña el checkout es github.sha: otro commit de código encima no se acredita (sin campaña es promotion_sha).\n"
     '[[ -z "${CAMPANA:-}" || "$code_commit" == "$GITHUB_SHA" ]] || {\n'
     '  echo "::error::El checkout de campaña ($code_commit) no es el commit del código ($GITHUB_SHA) ni su ensayo."\n'
     "  exit 58\n}\n", ""),
    ("# T-690: en campaña HEAD es el commit local del ensayo; la identidad es el commit del código.\n"
     'code_commit="$(python3 motor/herramientas/checkout_inmovil.py --esperado "$GITHUB_SHA")"\n', ""),
    ('"$capability" "$reason" "$code_commit" <<\'PY\'', '"$capability" "$reason" <<\'PY\''),
    ('"$contract_path" "$code_commit" <<\'PY\'', '"$contract_path" <<\'PY\''),
    ("territory,edition,run_id,status,stage,capability,reason,code_commit=sys.argv[1:]",
     "territory,edition,run_id,status,stage,capability,reason=sys.argv[1:]"),
    ("territory_id,edition,run_id,contract_path,code_commit=sys.argv[1:]",
     "territory_id,edition,run_id,contract_path=sys.argv[1:]"),
    ("\n    source_commit=code_commit,", ""),
    ('echo "source_commit=$code_commit"', 'echo "source_commit=$(git rev-parse HEAD)"'),
)


def deshacer(nombre, doc):
    if not isinstance(doc, dict):
        return doc
    d = copy.deepcopy(doc)
    for job in (d.get("jobs") or {}).values():
        for s in (job or {}).get("steps") or []:
            if isinstance(s.get("run"), str):
                antes = s["run"]
                for nuevo, viejo in SUSTITUCIONES:
                    s["run"] = s["run"].replace(nuevo, viejo)
                # P10: el paso PENDING recibe CAMPANA solo por T-690.
                if s["run"] != antes and s.get("env") == {"CAMPANA": "${{ inputs.campana }}"} and "exit 58" in antes:
                    del s["env"]
    return d
