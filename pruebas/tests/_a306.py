"""M-A3-06 y M-A3-09 (auditoría 18-12; P80 1.7.0): se deshacen el alcance «matriz de pilas» (opción del botón, su texto de ayuda y el job `matriz_pilas`)
y la matriz `huella` (el job `plan` pide `lista --con-huella` y el paso «Huella real» lee `matrix.huella`), para comparar con las copias congeladas anteriores.

Devuelve la forma de P80 1.6.1: sin el job nuevo, con las opciones y la ayuda de antes, `lista` sin `--con-huella` y el `if` a mano por territorio de la
huella real (Soria, Álava y Melilla). Idempotente: sin efecto en un documento que no lleva ninguno de los dos cambios. Lo usa `_t598a.deshacer_auto` (la
capa más nueva, antes que `_a704`); `pruebas/tests/test_p80_matriz_pilas_workflow.py` lee el workflow real, sin deshacer nada."""
import copy

OPCION = "matriz de pilas"
AYUDA = "matriz de pilas = M01-M05 de tres provincias en cada pila de librerías del registro, comparadas con la del lock (solo lectura); "
LISTA_NUEVA = 'bateria_motor.py lista --con-huella "${ts[@]}"'
LISTA_ANTES = 'bateria_motor.py lista "${ts[@]}"'
HUELLA_NOMBRE_NUEVO = "Huella real (territorios de HUELLA_REAL, M-A3-09)"
HUELLA_NOMBRE_ANTES = "Huella real (Soria, Álava y Melilla)"
HUELLA_IF_NUEVO = "${{ matrix.huella }}"
HUELLA_IF_ANTES = "${{ matrix.t == 'nac42' || matrix.t == 'nac01' || matrix.t == 'aut19' }}"


def deshacer(doc):
    if not isinstance(doc, dict) or doc.get("name") != "P80 Verificación del motor":
        return doc
    d = copy.deepcopy(doc)
    jobs = d.get("jobs") or {}
    jobs.pop("matriz_pilas", None)
    ent = (d.get("on") or d.get(True))["workflow_dispatch"]["inputs"]["alcance"]
    ent["options"] = [o for o in ent["options"] if o != OPCION]
    ent["description"] = ent["description"].replace(AYUDA, "")
    for paso in (jobs.get("plan") or {}).get("steps") or []:
        if isinstance(paso.get("run"), str):
            paso["run"] = paso["run"].replace(LISTA_NUEVA, LISTA_ANTES)
    for paso in (jobs.get("competicion") or {}).get("steps") or []:
        if paso.get("name") == HUELLA_NOMBRE_NUEVO and paso.get("if") == HUELLA_IF_NUEVO:
            paso["name"], paso["if"] = HUELLA_NOMBRE_ANTES, HUELLA_IF_ANTES
    return d
