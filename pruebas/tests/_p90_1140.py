"""P90 1.14.0 (auditoría 19-12; M-A8-02, M-A8-16, M-A9GOB-10, M-A2-16, M-A7-03, M-A1-09; y el 20-12 la guardia de VERSIÓN): se deshace en memoria SOLO lo que añadió esa subida, para comparar
con las copias congeladas anteriores (`test_t366_p90_equivalencia`, `test_t379_2a_entorno_registro`, `test_t556_p90_entorno_publicacion`...).

Lo que se deshace (tabla literal, cada pieza exactamente una vez): los jobs `mutacion`, `pesos` y `tableros_cola`; en `cambios`, las tres rutas del esquema del contrato
en el filtro `contratos`; en `contratos`, el paso del esquema formal; en `guardian`, el módulo `test_arbol_fuentes_unico_origen` del paso de la geometría INE (y su nombre) y el paso de la guardia de VERSIÓN;
en `suite`, el `-e DDD_ESTADO_VIVO` del `docker run`; en `estado_vivo`, los seis módulos `*_vivo` de `MODULOS` y la variable `DDD_ESTADO_VIVO`.

Se aplica antes que los demás deshacer (lo engancha `_a704.deshacer_nombre`, el primero de la cadena). Idempotente: un documento sin el job `tableros_cola` (las copias
congeladas de versiones anteriores) pasa sin cambios; uno que lo lleva y no trae TODO lo demás falla (no se compara con una mezcla). Los workflows reales los leen sin deshacer
nada `pruebas/tests/test_p90_1_14_0_jobs.py` y `pruebas/tests/test_t553_permisos_workflows.py`."""
import copy

JOBS_NUEVOS = ("mutacion", "pesos", "tableros_cola")
RUTAS_ESQUEMA = (r"motor/configuracion/esquemas/contrato_territorio\.schema\.json|motor/herramientas/validar_esquema_json\.py|"
                 r"pruebas/tests/test_esquema_contrato_territorio\.py|")
PASO_ESQUEMA = "Validar los contratos contra el esquema formal (M-A2-16)"
PASO_GEOMETRIA_NUEVO = ("Verificar geometría original INE 2025 y un único origen de las fuentes en checkout (M-A1-09)",
                        "python -m unittest tests.test_national_ine_original_parts tests.test_arbol_fuentes_unico_origen -v")
PASO_GEOMETRIA_VIEJO = ("Verificar geometría original INE 2025 en checkout", "python -m unittest tests.test_national_ine_original_parts -v")
PASO_VERSION = "Guardián de la PR — un fichero versionado que cambia sube su VERSIÓN (auditoría 20-12)"
DOCKER_ESTADO_VIVO = " -e DDD_ESTADO_VIVO=${{ github.event_name == 'schedule' && '1' || '' }}"
MODULOS_VIVOS = (" tests.test_t427_p75_aut_vivo tests.test_contrato_epoca_autonomica_vivo tests.test_t527_espejo_registro_vivo"
                 " tests.test_p40_consistencia_vivo tests.test_arbol_fuentes_unico_origen_vivo tests.test_informe_sombra_reglas_vivo")


def _uno(texto, viejo, nuevo, que):
    assert texto.count(viejo) == 1, f"falta {que} de P90 1.14.0"
    return texto.replace(viejo, nuevo)


def _paso(job, nombre):
    pasos = [s for s in job["steps"] if s.get("name") == nombre]
    assert len(pasos) == 1, f"falta el paso «{nombre}» de P90 1.14.0"
    return pasos[0]


def deshacer(doc):
    """Copia del workflow (ya cargado) sin lo añadido por la 1.14.0; sin efecto si no trae el job `tableros_cola`."""
    if not isinstance(doc, dict) or not isinstance(doc.get("jobs"), dict) or "tableros_cola" not in doc["jobs"]:
        return doc
    p = copy.deepcopy(doc)
    for j in JOBS_NUEVOS:
        assert j in p["jobs"], f"falta el job {j} de P90 1.14.0"
        del p["jobs"][j]
    paso = next(s for s in p["jobs"]["cambios"]["steps"] if s.get("id") == "f")
    paso["run"] = _uno(paso["run"], RUTAS_ESQUEMA, "", "las rutas del esquema en el filtro de contratos")
    c = p["jobs"]["contratos"]
    c["steps"].remove(_paso(c, PASO_ESQUEMA))
    g = _paso(p["jobs"]["guardian"], PASO_GEOMETRIA_NUEVO[0])
    assert g["run"] == PASO_GEOMETRIA_NUEVO[1], "el paso de geometría no es el de P90 1.14.0"
    g["name"], g["run"] = PASO_GEOMETRIA_VIEJO
    guardian = p["jobs"]["guardian"]
    guardian["steps"].remove(_paso(guardian, PASO_VERSION))
    s = next(x for x in p["jobs"]["suite"]["steps"] if "repartir_tests.py" in x.get("run", "") and "--grupo " in x.get("run", ""))
    s["run"] = _uno(s["run"], DOCKER_ESTADO_VIVO, "", "el -e DDD_ESTADO_VIVO del docker run de la suite")
    e = p["jobs"]["estado_vivo"]
    e["env"]["MODULOS"] = _uno(e["env"]["MODULOS"], MODULOS_VIVOS, "", "los módulos *_vivo de estado_vivo")
    paso_ev = next(x for x in e["steps"] if x.get("name") == "Probar el estado vivo tras el commit del robot")
    assert paso_ev["env"].pop("DDD_ESTADO_VIVO") == "1", "falta DDD_ESTADO_VIVO en el paso de estado_vivo"
    return p
