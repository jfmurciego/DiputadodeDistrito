"""T-670 (p70-archivo 1.3.0): deshace en memoria SOLO la acción nueva «P76 Subir al archivo las fuentes del índice que faltan»
(su opción del botón y el job `subir_fuentes_r2`) para comparar el P70 vigente con las copias congeladas anteriores.
Si no está exactamente una vez, falla (control negativo). Su detalle lo fija pruebas/tests/test_t670_subir_fuentes_r2.py."""
import copy

ACCION = "P76 Subir al archivo las fuentes del índice que faltan"
JOB = "subir_fuentes_r2"


def deshacer(p70: dict) -> dict:
    d = copy.deepcopy(p70)
    opciones = (d.get("on") or d[True])["workflow_dispatch"]["inputs"]["accion"]["options"]
    assert opciones.count(ACCION) == 1, "falta la opción de T-670 en P70"
    opciones.remove(ACCION)
    assert JOB in d["jobs"], "falta el job de T-670 en P70"
    del d["jobs"][JOB]
    return d
