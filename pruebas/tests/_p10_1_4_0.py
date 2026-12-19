"""P10 1.4.0 (M-A1-07 y M-A7-05, consolidación del 19-12-2026): se deshace solo eso para comparar con las copias congeladas anteriores.

Quita el paso «Contraste de la población con el real decreto (M-A1-07; avisa, no bloquea)» y devuelve a los pasos «Validar paquete consumible antes
de promoción» y «Aplicar decisión electoral» el `${{ inputs.allow_source_gap_success }}` dentro del `run:` (quita el `env: ALLOW_SOURCE_GAP_SUCCESS` de
M-A7-05 solo si es exactamente ese). Reconoce los pasos por su nombre, no por el id del job: vale para el workflow entero y para las vistas de
`generar_vistas_p10.py`. Tolerante: sobre un documento que no lleva el cambio (una copia congelada anterior) no hace nada, y deshacer dos veces es lo mismo que una.
El paso final de P12 («Exigir registro cuando la persistencia es obligatoria») ya llevaba esa variable en su `env` antes: no se toca.
Que el cambio exista de verdad lo fija `pruebas/tests/test_p10_p40_consolidado.py` (el paso, los `env` y que ningún `run:` interpole `inputs.*`).
"""
import copy

PASO_POBLACION = "Contraste de la población con el real decreto (M-A1-07; avisa, no bloquea)"
PASOS_CON_ENV = ("Validar paquete consumible antes de promoción", "Aplicar decisión electoral")
VARIABLE = "ALLOW_SOURCE_GAP_SUCCESS"
EXPRESION = "${{ inputs.allow_source_gap_success }}"


# Nombres con los que las pruebas de equivalencia piden «deshacer» una vista o el workflow de P10: el workflow, «vista» (test_t375) y el
# nombre de fichero (sin extensión ni «_» inicial) de las dos vistas de `fixtures/p10_vistas/` que lee test_ensayo_03_t332 con `path.stem`.
NOMBRES = ("p10-fuentes", "vista", "p11-territoriales", "p12-electorales")


def es_p10(nombre):
    return str(nombre).lstrip("_") in NOMBRES


def deshacer(doc):
    if not isinstance(doc, dict) or not isinstance(doc.get("jobs"), dict):
        return doc
    d = copy.deepcopy(doc)
    for job in d["jobs"].values():
        if not isinstance(job, dict) or not isinstance(job.get("steps"), list):
            continue
        job["steps"] = [s for s in job["steps"] if not (isinstance(s, dict) and s.get("name") == PASO_POBLACION)]
        for s in job["steps"]:
            if isinstance(s, dict) and s.get("name") in PASOS_CON_ENV and s.get("env") == {VARIABLE: EXPRESION} and isinstance(s.get("run"), str):
                del s["env"]
                s["run"] = s["run"].replace(f'"${VARIABLE}"', f'"{EXPRESION}"')
    return d
