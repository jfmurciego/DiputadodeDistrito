"""T-556 (P90 1.5.5), posterior a la 2a: deshace en memoria SOLO el `environment: publicacion` de los tres jobs de R2 de la web.
Si alguno no lo tiene exactamente, falla (control negativo)."""
import copy

JOBS = ("publicar_web", "pruebas_web", "limpiar_pruebas")
ENTORNO = "publicacion"


def deshacer(d: dict) -> dict:
    d = copy.deepcopy(d)
    for j in JOBS:
        job = d["jobs"].get(j)
        if job is None:
            continue  # la copia congelada de la 2a (1.4.0) es anterior a estos jobs; los quitan otros deshacer
        assert job.pop("environment", None) == ENTORNO, f"T-556: «{j}» no declara environment: {ENTORNO}"
    return d
