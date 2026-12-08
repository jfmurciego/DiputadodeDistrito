"""T-735 (P90 1.8.3): deshace en memoria SOLO la ampliación de RUTAS_ROBOT a aut01..aut19 (mismas tres rutas YAML de la preparación
territorial de 2025 que T-612b dio a nac01..nac52) para comparar con las copias congeladas. Lo aplica `pruebas/tests/_t583.deshacer`
antes que nada (es lo más reciente). Si el patrón no está exactamente una vez, falla."""
import copy

ANADIDO = ("|motor/territorios/aut(0[1-9]|1[0-9])/config/(aut\\6_2025|fuentes_oficiales)\\.yaml"
           "|motor/territorios/aut(0[1-9]|1[0-9])/evidencia/fuentes_territoriales/2025/[0-9a-f]{64}/[0-9]+/fuentes_oficiales\\.yaml")


def deshacer(p90):
    p = copy.deepcopy(p90)
    paso = next(s for s in p["jobs"]["cambios"]["steps"] if s.get("id") == "f")
    assert paso["env"]["RUTAS_ROBOT"].count(ANADIDO) == 1, "falta la ampliación de RUTAS_ROBOT de T-735"
    paso["env"]["RUTAS_ROBOT"] = paso["env"]["RUTAS_ROBOT"].replace(ANADIDO, "")
    return p
