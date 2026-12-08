"""T-625 (P20 1.0.4): deshace en memoria la verificación de bytes del paquete de fuentes para las equivalencias.

`pruebas/tests/fixtures/t625/cambios_1.0.4.json` (sha256 abajo) lista cada elemento de p20-distritos que cambió de la 1.0.3 a la 1.0.4
(salidas y paso del resolver, salidas y paso de `entrada`, paso «Recuperar datos territoriales preparados» del motor) con su
valor anterior y el sha256 del nuevo. Solo se restaura un elemento si su valor actual es exactamente el de la 1.0.4; si otro
cambio lo toca, no se restaura y la equivalencia falla.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

from tests import _t754

FIXTURE = Path(__file__).resolve().parent / "fixtures/t625/cambios_1.0.4.json"
FIXTURE_SHA256 = "395fee3aafe6bd59bb08e29fbf296195bee1479ff6be99fb5b9021d2c160a260"


def _sha(valor) -> str:
    return hashlib.sha256(json.dumps(valor, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def cambios() -> list[dict]:
    datos = FIXTURE.read_bytes()
    assert hashlib.sha256(datos).hexdigest() == FIXTURE_SHA256, "fixture de T-625 alterada"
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
