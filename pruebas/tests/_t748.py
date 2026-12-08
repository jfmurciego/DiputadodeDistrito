"""T-748 (P80 1.4.0): se deshace la opción «comparar con el publicado» y el job `comparar_p30`, para comparar con las copias congeladas.

Quita el job y la tercera opción del botón `alcance`, y devuelve las descripciones del botón a las de 1.3.0. Idempotente (sin efecto en un
documento sin el job). Lo usa `_t598a.deshacer_auto` antes que `_t697`; `pruebas/tests/test_t748_comparar_particion_p30.py` lee el workflow real.
"""
import copy

OPCION = "comparar con el publicado"
DESC_ALCANCE = "motor vigente = competición del motor actual y su aceptación; motor anterior = batería de comprobación del motor antiguo"
DESC_TERRITORIOS = "Códigos de territorio separados por comas; vacío = los 71"


def deshacer(doc):
    if not isinstance(doc, dict) or doc.get("name") != "P80 Verificación del motor" or "comparar_p30" not in (doc.get("jobs") or {}):
        return doc
    nuevo = copy.deepcopy(doc)
    nuevo["jobs"].pop("comparar_p30")
    on = nuevo.get("on", nuevo.get(True))
    ent = on["workflow_dispatch"]["inputs"]
    ent["alcance"]["options"] = [o for o in ent["alcance"]["options"] if o != OPCION]
    ent["alcance"]["description"] = DESC_ALCANCE
    ent["territorios"]["description"] = DESC_TERRITORIOS
    return nuevo
