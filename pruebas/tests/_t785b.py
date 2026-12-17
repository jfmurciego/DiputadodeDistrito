"""P70 1.7.0: deshace en memoria SOLO la acción nueva «P78 Copiar paquetes P10 a su edición» (opción y job `copiar_p10_por_edicion`) para comparar con
las copias congeladas anteriores. Si no está exactamente una vez, falla (control negativo)."""
import copy

ACCION = "P78 Copiar paquetes P10 a su edición"
JOB = "copiar_p10_por_edicion"
DESCRIPCION_ANTERIOR = 'Solo «P73 Podar»: marcado = simulación (no borra); desmarcado = borra de verdad (irreversible, entorno produccion)'


def deshacer(p70: dict) -> dict:
    d = copy.deepcopy(p70)
    opciones = (d.get("on") or d[True])["workflow_dispatch"]["inputs"]["accion"]["options"]
    assert opciones.count(ACCION) == 1, "falta la opción de copias P10 en P70"
    opciones.remove(ACCION)
    d_in = (d.get("on") or d[True])["workflow_dispatch"]["inputs"]["simular"]
    d_in["description"] = DESCRIPCION_ANTERIOR
    assert JOB in d["jobs"], "falta el job de copias P10 en P70"
    del d["jobs"][JOB]
    return d
