"""M-A7-04 y fragmentos (auditoría 18-12; puerta 1.6.2, P10 1.3.1, P20 1.1.2, P30 1.1.2, P40 1.15.3, P50 1.6.1, P70 1.8.1): se deshacen solo los `timeout-minutes`
añadidos a los 24 jobs que no lo tenían, para comparar con las copias congeladas anteriores. Tabla literal (workflow -> job: minutos); solo se quita
si el valor es el añadido por M-A7-04 (un timeout distinto, o un job que ya lo tenía, sigue comparándose). Que todo job lleve timeout lo exige
`pruebas/tests/test_t553_permisos_workflows.py::test_todo_job_tiene_timeout`, que lee los workflows reales sin deshacer nada."""
import copy

TIMEOUTS = {
    "_reutilizable-puerta-validacion": {"validar": 30},
    "p10-fuentes": {"entrada": 10, "p11_resolver": 15, "p11_generation_pending": 30, "p11_resultado": 15,
                    "p12_resolver": 15, "p12_registrar": 60, "p12_resultado": 15},
    "p20-distritos": {"interfaz": 10, "entrada": 10, "resolve": 30},
    "p30-resultados-electorales": {"resolver": 15},
    "p40-publicacion": {"resolver": 15, "preparar": 30, "publicar": 90, "subir_r2": 60},
    "p50-publicacion-academica": {"resolver": 15, "publicar": 60, "zenodo": 60, "registrar_doi": 30},
    "p70-archivo": {"resolver_producto": 15, "acreditar": 30, "registrar": 30, "acreditar_registro": 30},
}
# Cambios de texto de la misma PR (fragmentos de la puerta geométrica y del pin de PyYAML): (nuevo, viejo) por línea de `run:`.
TEXTOS = {
    "p40-publicacion": [("python -m pip install --disable-pip-version-check shapely==2.1.1\nexport DDD_EXIGIR_GEOMETRIA=1\n", "")],
    "p90-automatico": [("grep -oE '^PyYAML==[^ ]+' operacion/requirements.lock", "grep -E '^PyYAML==' operacion/requirements.lock")],
    "p80-verificacion-motor": [("grep -ioE '^PyYAML==[^ ]+' operacion/requirements.lock", "grep -i '^PyYAML==' operacion/requirements.lock")],
}
NOMBRES = {
    "PAUT Automáticos": "p90-automatico", "P80 Verificación del motor": "p80-verificacion-motor",
    "P10 Fuentes": "p10-fuentes", "P20 Distritos": "p20-distritos", "P30 Resultados electorales": "p30-resultados-electorales",
    "P40 Publicación": "p40-publicacion", "P50 Publicación académica": "p50-publicacion-academica", "P70 Archivo": "p70-archivo",
    "_Paso interno · puerta de validación": "_reutilizable-puerta-validacion", "Interno · P40 Puerta de validación": "_reutilizable-puerta-validacion",
}


def deshacer_nombre(nombre, doc):
    """`nombre` = fichero sin extensión (p. ej. 'p40-publicacion'). Devuelve una copia sin los timeouts de M-A7-04; sin efecto si no es uno de los 7.
    Para `p90-automatico` deshace antes lo de la 1.14.0 (`tests._p90_1140`: jobs `mutacion`, `pesos` y `tableros_cola` y sus cinco cableados)."""
    if nombre == "p90-automatico":
        from tests import _p90_1140  # P90 1.14.0 (auditoría 19-12): lo más nuevo se deshace primero
        doc = _p90_1140.deshacer(doc)
    # 19-12 (P10 1.4.0, P40 1.16.0): lo más nuevo se deshace primero. «vista» = las vistas de P10 de test_t375_p10_equivalencia; `_p11-territoriales`/`_p12-electorales` = las de test_ensayo_03_t332.
    from tests import _p10_1_4_0, _p40_1_16_0
    if _p10_1_4_0.es_p10(nombre):
        doc = _p10_1_4_0.deshacer(doc)
    elif nombre == "p40-publicacion":
        doc = _p40_1_16_0.deshacer(doc)
    tabla, textos = TIMEOUTS.get(nombre, {}), TEXTOS.get(nombre, [])
    if not (tabla or textos) or not isinstance(doc, dict) or not isinstance(doc.get("jobs"), dict):
        return doc
    d = copy.deepcopy(doc)
    for job, minutos in tabla.items():
        if isinstance(d["jobs"].get(job), dict) and d["jobs"][job].get("timeout-minutes") == minutos:
            d["jobs"][job].pop("timeout-minutes")
    for job in d["jobs"].values():
        for paso in (job.get("steps") or []) if isinstance(job, dict) else []:
            if isinstance(paso, dict) and isinstance(paso.get("run"), str):
                for nuevo, viejo in textos:
                    paso["run"] = paso["run"].replace(nuevo, viejo)
    return d


def deshacer_auto(doc):
    """Como `deshacer_nombre`, reconociendo el workflow por su `name:`."""
    if isinstance(doc, dict) and doc.get("name") in NOMBRES:
        return deshacer_nombre(NOMBRES[doc["name"]], doc)
    return doc
