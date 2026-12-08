"""T-614 (P00 antigua 1.12.2, Legislatura 1.0.14): deshacía el cambio de nombre visible de los dos workflows retirados.

T-591a-3c: la 00 antigua y la Legislatura se borraron (última versión en archivo/legacy/workflows/) y ya no se comparan con sus
copias congeladas; `deshacer` queda como identidad para los demás workflows que lo encadenan.
"""


def deshacer(nombre, d):
    return d
