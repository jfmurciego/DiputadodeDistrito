"""T-684 (P20 1.0.8, P00 cadena 1.6.0): deshace en memoria la ruta «acreditar» para las equivalencias.

P20: quita el `if` de `resolve` y el `!cancelled() && ` de `official_sources` y `m01`. P00 cadena: quita
`generation_preflight_artifact_name` del job `p20`. Solo se deshace un valor si es exactamente el de T-684.
"""
from __future__ import annotations

import copy

RESOLVE_IF = "${{ !cancelled() && needs.entrada.result == 'success' }}"
PREFIJO = "${{ !cancelled() && needs.resolve"
EXPR_P00 = ("${{ needs.plan.outputs.acreditar == 'true' && format('ddd-generation-preflight-{0}-{1}', "
            "needs.plan.outputs.territory_id, github.run_id) || '' }}")


def deshacer(nombre, doc):
    if not str(nombre).startswith("p20-distritos"):
        return doc
    d = copy.deepcopy(doc)
    jobs = d.get("jobs") or {}
    if (jobs.get("resolve") or {}).get("if") == RESOLVE_IF:
        del jobs["resolve"]["if"]
    for j in ("official_sources", "m01"):
        cond = (jobs.get(j) or {}).get("if")
        if isinstance(cond, str) and cond.startswith(PREFIJO):
            jobs[j]["if"] = "${{ needs.resolve" + cond[len(PREFIJO):]
    return d


def deshacer_cadena(d: dict) -> dict:
    """Devuelve p00-cadena.yml sin T-684 (modifica `d`)."""
    w = d["jobs"]["p20"]["with"]
    if w.get("generation_preflight_artifact_name") == EXPR_P00:
        del w["generation_preflight_artifact_name"]
    return d
