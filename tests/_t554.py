"""T-554 (P40 1.15.0, P50 1.6.0, P70 1.5.0): deshace en memoria SOLO la puerta humana `irreversible`.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-05 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
Quita el job puerta de cada workflow y devuelve los `needs` y el `if` del job que lo necesita a lo que eran antes, para que las equivalencias
con versiones congeladas sigan comparando el resto. Se aplica el primero (la más nueva). Cada función deja intacto un documento anterior a T-554 (sin la puerta), para que los cargadores comunes sirvan también a las copias de legacy.
"""
from __future__ import annotations


def deshacer_p40(d: dict) -> dict:
    """p40-publicacion.yml como en la 1.14.0 (modifica `d`)."""
    j = d["jobs"]
    if "confirmar" not in j:
        return d
    assert j.pop("confirmar")["environment"] == "irreversible", "falta la puerta de P40"
    assert j["preparar"]["needs"] == ["resolver", "confirmar"]
    j["preparar"]["needs"] = "resolver"
    j["preparar"]["if"] = "${{ needs.resolver.outputs.publicar == 'true' }}"
    return d


def deshacer_p50(d: dict) -> dict:
    """p50-publicacion-academica.yml como en la 1.5.0 (modifica `d`)."""
    j = d["jobs"]
    if "confirmar" not in j:
        return d
    assert j.pop("confirmar")["environment"] == "irreversible", "falta la puerta de P50"
    assert j["publicar"]["needs"] == ["resolver", "confirmar"] and j["zenodo"]["needs"] == ["resolver", "publicar", "confirmar"]
    j["publicar"]["needs"] = "resolver"
    j["publicar"]["if"] = "${{ needs.resolver.outputs.modo == 'nueva' }}"
    j["zenodo"]["needs"] = ["resolver", "publicar"]
    j["zenodo"]["if"] = ("${{ !cancelled() && needs.resolver.result == 'success' && (needs.publicar.result == 'success' || "
                         "(needs.publicar.result == 'skipped' && needs.resolver.outputs.modo == 'retomar')) }}")
    return d


def deshacer_p70(d: dict) -> dict:
    """p70-archivo.yml como en la 1.4.0 (modifica `d`)."""
    j = d["jobs"]
    if "confirmar_poda" not in j:
        return d
    assert j.pop("confirmar_poda")["environment"] == "irreversible", "falta la puerta de P70"
    assert j["podar"].pop("needs") == "confirmar_poda"
    j["podar"]["if"] = "${{ inputs.accion == 'P73 Podar' }}"
    return d


def deshacer_auto(doc):
    """Reconoce el workflow por su `name:` y deshace la puerta (el primero de la cadena de `tests/_t598a.deshacer_auto`)."""
    if isinstance(doc, dict):
        if doc.get("name") == "P40 Publicación":
            return deshacer_p40(doc)
        if doc.get("name") == "P70 Archivo":
            return deshacer_p70(doc)
        if str(doc.get("name", "")).startswith("P50 "):
            return deshacer_p50(doc)
    return doc
