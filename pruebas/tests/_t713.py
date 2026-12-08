"""T-713 (P90 1.8.1): deshace en memoria SOLO la concurrencia de workflow por PR y el `max-parallel` de la suite, para comparar con
las copias congeladas de P90 (`test_t366`, `test_t379_2a`, `test_t556`). Independiente del resto de `deshacer` de `pruebas/tests/_t*.py`.
Si algo no está, falla.

VERSIÓN: 1.0.0 · FECHA: 2026-12-04
ANTERIOR: — (nuevo; test auxiliar, sin copia en archivo/legacy/)
"""
import copy


def deshacer(p90):
    p = copy.deepcopy(p90)
    assert "ddd-pr-{0}-ci" in p["concurrency"]["group"], "falta la concurrencia de workflow"
    del p["concurrency"]
    est = p["jobs"]["suite"]["strategy"]
    assert "max-parallel" in est, "falta el tope de la suite"
    del est["max-parallel"]
    return p
