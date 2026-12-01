"""T-614 (P00 antigua 1.12.2, Legislatura 1.0.14), posterior a la 2a: se deshace solo el cambio de nombre visible.

Devuelve `name`, `run-name` y la comprobación de duplicados de la 00 antigua a su forma anterior, para comparar con las copias congeladas.
"""
import copy
import re

N = "_P00 en retirada · 00 antigua"
RUN_NAME_ANTES = "${{ inputs.territory_id && format('P00 Campaña · {0} · {1}', inputs.territory_id, inputs.execution_mode) || 'P00 Campaña' }}"


def deshacer(nombre, d):
    d = copy.deepcopy(d)
    if nombre == "ejecucion-completa-proyecto":
        d["name"], d["run-name"] = "P00 Campaña", RUN_NAME_ANTES
        for job in d["jobs"].values():
            for st in job.get("steps") or []:
                r = st.get("run")
                if isinstance(r, str) and N in r:
                    r = re.sub(r'\n\s*\[\[ -n "\$duplicada" \]\] \|\| duplicada="\$\(en_curso ejecucion-completa-proyecto\.yml "P00 Campaña · \$TERRITORY ·"\)"  # T-614: título anterior', "", r)
                    st["run"] = r.replace(N, "P00 Campaña")
    elif nombre == "preparacion-legislatura-vigente":
        d["name"] = "P00 Campaña — Legislatura"
    return d
