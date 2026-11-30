"""T-553 (Seguridad 4; auto-merge 1.3.5, P90 1.5.5), posterior a la 2a: se deshace solo eso para comparar con las copias congeladas.

Se quitan los bloques `permissions:` por job que añadió T-553 (heredaban el de arriba).
"""
import copy

JOBS = {
    "auto-merge": ("fusionar",),
    "p90-automatico": ("cambios", "guardian", "suite", "contratos", "docs", "productos", "pruebas", "estado_vivo"),
}


def deshacer(nombre, d):
    d = copy.deepcopy(d)
    for j in JOBS.get(nombre, ()):
        d["jobs"][j].pop("permissions", None)
    return d
