"""T-612b (P90 1.7.1, D-249): deshace en memoria SOLO la ampliación de RUTAS_ROBOT (tres rutas YAML de la preparación territorial
de 2025) para comparar con las copias congeladas. Lo aplica `tests/_t583.deshacer` antes que nada. Si el patrón no está
exactamente una vez, falla."""
import copy

ANADIDO = ("|territorios/nac(0[1-9]|[1-4][0-9]|5[0-2])/config/(nac(0[1-9]|[1-4][0-9]|5[0-2])_2025|fuentes_oficiales)\\.yaml"
           "|territorios/nac(0[1-9]|[1-4][0-9]|5[0-2])/evidencia/fuentes_territoriales/2025/[0-9a-f]{64}/[0-9]+/fuentes_oficiales\\.yaml")


def deshacer(p90):
    p = copy.deepcopy(p90)
    paso = next(s for s in p["jobs"]["cambios"]["steps"] if s.get("id") == "f")
    assert paso["env"]["RUTAS_ROBOT"].count(ANADIDO) == 1, "falta la ampliación de RUTAS_ROBOT de T-612b"
    paso["env"]["RUTAS_ROBOT"] = paso["env"]["RUTAS_ROBOT"].replace(ANADIDO, "")
    return p
