"""T-591a-3b (D-245): la 00 antigua y la Legislatura están en retirada.

Los tests ya no leen sus ficheros: sus aserciones apuntan al sitio nuevo (p00-campana, p00-cadena, P10, P20, P30)
o se retiraron (función sin uso en 30 días; lista en docs/registro). Las listas de workflows que recorren el
directorio ignoran estos dos ficheros, para que la PR que los borra (T-591a-3c) no tenga que tocar ningún test
salvo quitar este módulo.
"""
from __future__ import annotations

EN_RETIRADA = frozenset({"ejecucion-completa-proyecto.yml", "preparacion-legislatura-vigente.yml"})


def sin_retirada(nombres):
    """Los nombres de fichero (str o Path) que no están en retirada, en su orden."""
    return [n for n in nombres if getattr(n, "name", n) not in EN_RETIRADA]
