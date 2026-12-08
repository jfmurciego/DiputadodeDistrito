"""T-632 (P20 1.0.6): deshace en memoria la alineación de P27 y el aviso de años de la puerta para las equivalencias.

`pruebas/tests/fixtures/t632/cambios_1.0.6.json` (sha256 abajo) lista los pasos de p20-distritos que cambiaron de la 1.0.5 a la
1.0.6 («Validar puerta efectiva antes de Formación inicial» y «Restaurar estado M06») con su valor anterior y el sha256 del
nuevo. Solo se restaura un paso si su valor actual es exactamente el de la 1.0.6.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

from tests import _t754

FIXTURE = Path(__file__).resolve().parent / "fixtures/t632/cambios_1.0.6.json"
FIXTURE_SHA256 = "aabfac40711a56b98a027ac358db677602f72fe6f0ba84fdbedc6fff377d437f"


def _sha(valor) -> str:
    return hashlib.sha256(json.dumps(valor, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def cambios() -> list[dict]:
    datos = FIXTURE.read_bytes()
    assert hashlib.sha256(datos).hexdigest() == FIXTURE_SHA256, "fixture de T-632 alterada"
    return json.loads(datos)


def deshacer(nombre, doc):
    if not str(nombre).startswith("p20-distritos"):
        return doc
    d = copy.deepcopy(doc)
    for c in cambios():
        *padre, clave = c["ruta"]
        nodo = d
        try:
            for k in padre:
                nodo = nodo[k]
            actual = nodo[clave]
        except (KeyError, IndexError, TypeError):
            continue
        if _sha(actual) == c["despues_sha256"]:
            nodo[clave] = copy.deepcopy(c["antes"])
        elif _sha(_t754.sin_motor_valor(actual)) == c["despues_sha256"]:  # T-754: el valor de antes de la mudanza, con motor/
            nodo[clave] = _t754.a_motor(c["antes"])
    return d
