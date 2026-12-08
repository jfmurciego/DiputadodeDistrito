# PROYECTO: Diputado de Distrito
# CLASE: ayuda de test (deshace T-628 en p00-cadena.yml para comparar con versiones congeladas)
# VERSIÓN: 1.0.0 · FECHA: 2026-12-01 · ESTADO: candidato
# ANTERIOR: ninguna (fichero nuevo)
# MOTIVO: T-628 añade a la cadena el job `conservar` (copia durable del producto territorial en R2) y lo pone en serie
#   antes de `cerrar_p20`; lo demás queda idéntico. Lo nuevo lo fija pruebas/tests/test_t573_cierre_conserva.py.


def deshacer_cadena(d: dict) -> dict:
    """Devuelve p00-cadena.yml sin T-628 (modifica `d`)."""
    j = d["jobs"]
    del j["conservar"]
    j["cerrar_p20"]["needs"].remove("conservar")
    return d
