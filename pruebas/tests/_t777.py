"""T-777 (P80 1.6.0): se deshace el alcance «comparativa GerryChain y redist» del job `comparar_p30`, para comparar con las copias congeladas.

Quita la opción del botón `alcance`, su paso y devuelve a las condiciones de 1.5.0 el `if` del job y el del paso de Python. Idempotente (sin
efecto en un documento sin la opción). Lo usa `_t598a.deshacer_auto` antes que `_t754` (la capa más nueva); `test_p80_comparativa` lee el workflow real.
"""
import copy

OPCION = "comparativa GerryChain y redist"
IF_COMPARATIVA = "${{ inputs.alcance == 'comparativa GerryChain y redist' }}"
IF_JOB_150 = "${{ inputs.alcance == 'comparar con el publicado' || inputs.alcance == 'huellas del motor' }}"
IF_PYTHON_150 = "${{ inputs.alcance == 'huellas del motor' }}"


def deshacer(doc):
    if not isinstance(doc, dict) or doc.get("name") != "P80 Verificación del motor":
        return doc
    jobs = doc.get("jobs") or {}
    if "comparar_p30" not in jobs or OPCION not in str(jobs["comparar_p30"].get("if")):
        return doc
    nuevo = copy.deepcopy(doc)
    cp = nuevo["jobs"]["comparar_p30"]
    cp["if"] = IF_JOB_150
    cp["steps"] = [s for s in cp["steps"] if s.get("if") != IF_COMPARATIVA]
    for s in cp["steps"]:
        if str(s.get("uses", "")).startswith("actions/setup-python"):
            s["if"] = IF_PYTHON_150
    ent = nuevo.get("on", nuevo.get(True))["workflow_dispatch"]["inputs"]["alcance"]
    ent["options"] = [o for o in ent["options"] if o != OPCION]
    return nuevo
