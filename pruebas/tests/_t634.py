"""T-634 (P20 1.0.7): deshace en memoria la comprobación de checkout tras el ensayo de campaña para las equivalencias.

`pruebas/tests/fixtures/t634/cambios_1.0.7.json` (sha256 abajo) lista los pasos de p20-distritos que cambiaron de la 1.0.6 a la
1.0.7 (el ensayo de `registrar` y sus dos pasos que comprueban el commit inmóvil) con su valor anterior y el sha256 del nuevo. Solo se
restaura un paso si su valor actual es exactamente el de la 1.0.7.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

from tests import _t754

FIXTURE = Path(__file__).resolve().parent / "fixtures/t634/cambios_1.0.7.json"
FIXTURE_SHA256 = "643e1ac32a47b48400ed43aef15f87f48d9c067bd9cf70fea82804277e12e767"


def _sha(valor) -> str:
    return hashlib.sha256(json.dumps(valor, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def cambios() -> list[dict]:
    datos = FIXTURE.read_bytes()
    assert hashlib.sha256(datos).hexdigest() == FIXTURE_SHA256, "fixture de T-634 alterada"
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
