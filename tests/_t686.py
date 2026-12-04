"""T-686 (P20 1.0.13): deshace en memoria la comparación con el paquete SOURCE_PACKAGE_* de la puerta de generación.

En «Validar puerta efectiva antes de Formación inicial» (resolver_interfaz) quita el bloque de T-686 de la rama sin
artefacto explícito y devuelve el `run` a su forma de 1.0.12. Solo si el texto es exactamente el de T-686.
"""
from __future__ import annotations

import copy

PUERTA = "Validar puerta efectiva antes de Formación inicial"
BLOQUE = (
    "    # T-686: sin artefacto explícito la fuente es la del catálogo; se compara con el paquete del run, no consigo misma.\n"
    "    from herramientas.puerta_paquete_p20 import motivo_paquete\n"
    '    motivo = motivo_paquete(preparation_evidence, run_id=env.get("SOURCE_PACKAGE_RUN_ID", ""),\n'
    '                            artifact_name=env.get("SOURCE_PACKAGE_ARTIFACT_NAME", ""),\n'
    '                            artifact_sha256=env.get("SOURCE_PACKAGE_ARTIFACT_SHA256", ""))\n'
    "    if motivo:\n"
    '        raise SystemExit("GENERATION_CONTRACT_BLOCK: P20_PUERTA_PAQUETE: " + motivo)\n'
)


def deshacer(nombre, doc):
    if not str(nombre).startswith("p20-distritos"):
        return doc
    d = copy.deepcopy(doc)
    job = (d.get("jobs") or {}).get("resolver_interfaz") or {}
    for s in job.get("steps") or []:
        if s.get("name") != PUERTA or "motivo_paquete" not in str(s.get("run", "")):
            continue
        # el YAML pierde el sangrado del heredoc (10 espacios) al cargarlo
        if BLOQUE not in s["run"]:
            raise AssertionError("T-686: texto no encontrado en la puerta")
        s["run"] = s["run"].replace(BLOQUE, "", 1)
    return d
