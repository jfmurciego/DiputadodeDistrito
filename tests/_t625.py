"""T-625 (P20 1.0.4): deshace en memoria la verificación de bytes del paquete de fuentes para las equivalencias.

Solo toca el paso `source_package` de `resolver_interfaz` en p20-distritos: si su `run` es exactamente el de la 1.0.4
(sha256 abajo), lo sustituye por el de la 1.0.3 (fixture con sha256) y quita la variable OVERRIDE_SOURCE_ARTIFACT_SHA256.
Si el paso no es el de la 1.0.4, no lo toca y la equivalencia falla (control: test_t625_p20_bytes_paquete).
"""
from __future__ import annotations

import copy
import hashlib
from pathlib import Path

FIXTURE = Path(__file__).resolve().parent / "fixtures/t625/source_package_run_1.0.3.sh"
RUN_1_0_3_SHA256 = "4add3b7da2e73d532d0c33e176189528a72e35c984fdb0f3d3920a4f5e6b9fca"
RUN_1_0_4_SHA256 = "3a172b840f10fa613d8e2643d4d7473806e25c3a8f529252ad822f85b2fdd4bc"
VARIABLE = "OVERRIDE_SOURCE_ARTIFACT_SHA256"


def _sha(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def deshacer(nombre, doc):
    if not str(nombre).startswith("p20-distritos"):
        return doc
    d = copy.deepcopy(doc)
    for paso in (d.get("jobs") or {}).get("resolver_interfaz", {}).get("steps") or []:
        if paso.get("id") == "source_package" and _sha(paso.get("run") or "") == RUN_1_0_4_SHA256:
            anterior = FIXTURE.read_text(encoding="utf-8")
            assert _sha(anterior) == RUN_1_0_3_SHA256, "fixture de la 1.0.3 alterada"
            paso["run"] = anterior
            paso.get("env", {}).pop(VARIABLE, None)
    return d
