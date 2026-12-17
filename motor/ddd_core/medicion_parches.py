"""Interruptores de MEDICIÓN de parches (rama de medición; en main el fichero de configuración no existe y nada se apaga).

`apagado("P33")` es verdadero si el id figura en `configuracion/medicion_apagar.json` (`{"apagar": ["P33", ...]}`) o en la
variable `DDD_MEDICION_OFF` (ids separados por comas). Sin fichero ni variable, siempre falso: comportamiento idéntico.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

_FICHERO = Path(__file__).resolve().parents[1] / "configuracion" / "medicion_apagar.json"
_CACHE: frozenset[str] | None = None


def _ids() -> frozenset[str]:
    global _CACHE
    if _CACHE is None:
        ids = {x.strip() for x in os.environ.get("DDD_MEDICION_OFF", "").split(",") if x.strip()}
        if _FICHERO.is_file():
            ids |= {str(x) for x in (json.loads(_FICHERO.read_text(encoding="utf-8")).get("apagar") or [])}
        _CACHE = frozenset(ids)
    return _CACHE


def apagado(parche: str) -> bool:
    return parche in _ids()
