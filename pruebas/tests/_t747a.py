"""T-747a (p70-archivo 1.6.0): deshace en memoria SOLO la acción nueva «P77 Reagregar votos aut con el mapa vigente» (su opción del botón y el
job `reagregar_votos_aut`) para comparar el P70 vigente con las copias congeladas anteriores. Si no está exactamente una vez, falla (control
negativo). Su detalle lo fija pruebas/tests/test_t747a_job_p77.py."""
import copy

ACCION = "P77 Reagregar votos aut con el mapa vigente"
JOB = "reagregar_votos_aut"


def deshacer(p70: dict) -> dict:
    d = copy.deepcopy(p70)
    opciones = (d.get("on") or d[True])["workflow_dispatch"]["inputs"]["accion"]["options"]
    assert opciones.count(ACCION) == 1, "falta la opción de T-747a en P70"
    opciones.remove(ACCION)
    assert JOB in d["jobs"], "falta el job de T-747a en P70"
    del d["jobs"][JOB]
    return d
