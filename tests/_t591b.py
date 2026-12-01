# PROYECTO: Diputado de Distrito
# CLASE: ayuda de test (deshace T-591b en p00-cadena.yml para comparar con versiones congeladas)
# VERSIÓN: 1.0.0 · FECHA: 2026-12-01 · ESTADO: candidato
# ANTERIOR: ninguna (fichero nuevo)
# MOTIVO: T-591b (opción A del Planificador): la cadena solo cambia de nombre visible; lo nuevo lo fijan
#   tests/test_t397_nombres_workflows.py y tests/test_t585_lista_workflows.py.
NOMBRE_NUEVO = "P00 Campaña · paso interno (no se lanza)"
NOMBRE_ANTERIOR = "_P00 Campaña — cadena de un territorio"


def deshacer_cadena(d: dict) -> dict:
    """Devuelve la cadena con el nombre de la 1.1.0 (modifica `d`); falla si el nombre no es el de T-591b."""
    assert d["name"] == NOMBRE_NUEVO, d["name"]
    d["name"] = NOMBRE_ANTERIOR
    return d
