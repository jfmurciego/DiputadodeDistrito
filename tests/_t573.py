"""T-573 PR-2 (P00 `ejecucion-completa-proyecto` 1.12.0), posterior a la 2a: se deshace solo eso para comparar con las copias congeladas.

Se quita el job `conservar_producto_territorial` (copia durable del producto territorial en R2); ningún otro job cambió.
"""
import copy


def deshacer(nombre, doc):
    if nombre != "ejecucion-completa-proyecto":
        return doc
    d = copy.deepcopy(doc)
    d.get("jobs", {}).pop("conservar_producto_territorial", None)
    return d
