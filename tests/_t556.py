"""T-556 (P90 1.5.6, D-232 opción A), posterior a la 2a: deshace en memoria SOLO el `environment: publicacion` de `publicar_web` y
`limpiar_pruebas`. `pruebas_web` corre en las PR y va sin entorno (el protegido rechaza las ramas de PR), solo con claves de pruebas.
Si alguno no lo tiene exactamente, falla (control negativo)."""
import copy

JOBS = ("publicar_web", "limpiar_pruebas")
SIN_ENTORNO = "pruebas_web"
SECRETOS_PRUEBAS = {"R2_PRUEBAS_ACCESS_KEY_ID", "R2_PRUEBAS_SECRET_ACCESS_KEY", "R2_ACCOUNT_ID"}
ENTORNO = "publicacion"


def deshacer(d: dict) -> dict:
    d = copy.deepcopy(d)
    for j in JOBS:
        job = d["jobs"].get(j)
        if job is None:
            continue  # la copia congelada de la 2a (1.4.0) es anterior a estos jobs; los quitan otros deshacer
        assert job.pop("environment", None) == ENTORNO, f"T-556: «{j}» no declara environment: {ENTORNO}"
    return d
