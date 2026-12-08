"""T-629 (P20 1.0.5): deshace en memoria la alineación del contrato con el paquete de fuentes para las equivalencias.

`pruebas/tests/fixtures/t629/cambios_1.0.5.json` (sha256 abajo) lista los pasos de p20-distritos que cambiaron de la 1.0.4 a la
1.0.5 («Instalar fuentes en sus rutas contractuales» de m01-m06 y «Restaurar entrada contractual» de P24 unidades
internas) con su valor anterior y el sha256 del nuevo. Solo se restaura un paso si su valor actual es exactamente el de la 1.0.5.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

from tests import _t754

FIXTURE = Path(__file__).resolve().parent / "fixtures/t629/cambios_1.0.5.json"
FIXTURE_SHA256 = "8366fb5c1cd7c2c13182723074098545e0bfb25e33b70db9de71bc8f026370dd"


def _sha(valor) -> str:
    return hashlib.sha256(json.dumps(valor, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def cambios() -> list[dict]:
    datos = FIXTURE.read_bytes()
    assert hashlib.sha256(datos).hexdigest() == FIXTURE_SHA256, "fixture de T-629 alterada"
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
