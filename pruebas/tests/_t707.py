"""T-707 (P90 1.7.5): quita en memoria el paso «Probar legacy completo» del job `guardian`, para comparar con las copias
congeladas (`test_t366`, `test_t379_2a`, `test_t556`). Lo aplica `pruebas/tests/_t583.deshacer` antes que nada (es lo más reciente).
Si el paso no está exactamente una vez, falla."""
import copy

NOMBRE = "Probar legacy completo (T-707; la imagen de pruebas no lo trae)"


def deshacer(p90):
    p = copy.deepcopy(p90)
    pasos = p["jobs"]["guardian"]["steps"]
    assert sum(1 for s in pasos if s.get("name") == NOMBRE) == 1, "falta el paso de T-707"
    p["jobs"]["guardian"]["steps"] = [s for s in pasos if s.get("name") != NOMBRE]
    return p
