"""T-706b (P90 1.7.5): deshace en memoria SOLO el sexto grupo de la batería `suite` para comparar con las copias congeladas de P90
(5 grupos): `test_t366`, `test_t379_2a`, `test_t556`. Es independiente del resto de `deshacer` de `pruebas/tests/_t*.py`. Si algo no está, falla.

VERSIÓN: 1.0.0 · FECHA: 2026-12-03
ANTERIOR: — (nuevo; test auxiliar, sin copia en archivo/legacy/)
"""
import copy


def deshacer(p90):
    p = copy.deepcopy(p90)
    s = p["jobs"]["suite"]
    assert s["strategy"]["matrix"]["grupo"] == [1, 2, 3, 4, 5, 6] and s["env"] == {"GRUPOS": 6}, "falta el sexto grupo"
    s["strategy"]["matrix"]["grupo"] = [1, 2, 3, 4, 5]
    s["env"] = {"GRUPOS": 5}
    n = 0
    for paso in s["steps"]:
        if "de 6)" in paso.get("name", ""):
            paso["name"] = paso["name"].replace("de 6)", "de 5)")
            n += 1
    assert n == 1, "falta el nombre del paso con «de 6»"
    return p
