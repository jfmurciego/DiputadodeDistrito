"""P70 1.8.0: deshace en memoria SOLO la acción nueva «P79 Publicar paquetes de fuentes de referencia» (opción, job `publicar_paquete_referencia` y
el nombre en la descripción de `simular`) para comparar con las versiones anteriores. Si no está exactamente una vez, falla (control negativo)."""
import copy

ACCION = "P79 Publicar paquetes de fuentes de referencia"
JOB = "publicar_paquete_referencia"
NUEVO = "«P73 Podar», «P78 Copiar paquetes P10 a su edición» y «P79 Publicar paquetes de fuentes de referencia»: marcado"
ANTERIOR = "«P73 Podar» y «P78 Copiar paquetes P10 a su edición»: marcado"


def deshacer(p70: dict) -> dict:
    d = copy.deepcopy(p70)
    entrada = (d.get("on") or d[True])["workflow_dispatch"]["inputs"]
    opciones = entrada["accion"]["options"]
    assert opciones.count(ACCION) == 1, "falta la opción P79 en P70"
    opciones.remove(ACCION)
    desc = entrada["simular"]["description"]
    assert NUEVO in desc, "la descripción de `simular` no nombra la P79"
    entrada["simular"]["description"] = desc.replace(NUEVO, ANTERIOR)
    assert JOB in d["jobs"], "falta el job de la P79 en P70"
    del d["jobs"][JOB]
    return d


def deshacer_con_p78(p70: dict) -> dict:
    """Deshace la P79 y después la P78 (`_t785b`): el orden en que se añadieron."""
    from tests import _t785b
    return _t785b.deshacer(deshacer(p70))
