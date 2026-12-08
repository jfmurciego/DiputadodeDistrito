# PROYECTO: Diputado de Distrito
# CLASE: ayuda de test (deshace T-591b en p00-cadena.yml para comparar con versiones congeladas)
# VERSIÓN: 1.0.0 · FECHA: 2026-12-01 · ESTADO: candidato
# ANTERIOR: ninguna (fichero nuevo)
# MOTIVO: T-591b cambia el nombre visible de la cadena y cubre tres huecos de la 00 (D-252): fuente electoral no apta,
#   par incompatible y digest de la puerta 02 a P30. Lo nuevo lo fijan pruebas/tests/test_t591b_cadena_huecos.py,
#   pruebas/tests/test_t397_nombres_workflows.py y pruebas/tests/test_t585_lista_workflows.py.
NOMBRE_NUEVO = "P00 Campaña · paso interno (no se lanza)"
NOMBRE_ANTERIOR = "_P00 Campaña — cadena de un territorio"
PENDIENTE = " && needs.cerrar_p10.outputs.electoral_pendiente != 'true'"


def _sin(texto: str, trozo: str) -> str:
    assert trozo in texto, trozo
    return texto.replace(trozo, "")


def deshacer_cadena(d: dict) -> dict:
    """Devuelve la cadena como en la 1.2.0 (modifica `d`); falla si falta algo de T-591b."""
    assert d["name"] == NOMBRE_NUEVO, d["name"]
    d["name"] = NOMBRE_ANTERIOR
    j = d["jobs"]
    par = j["par"]
    par["if"] = _sin(par["if"], " && needs.p12.outputs.electoral_outcome != 'SKIPPED_ELECTORAL_SOURCE_INVALID'")
    del par["outputs"]["compatible"]
    par["steps"] = [s for s in par["steps"] if s.get("id") != "compat"]
    for s in par["steps"]:
        if s.get("if") == "${{ steps.compat.outputs.compatible == 'true' }}":
            del s["if"]
    c10 = j["cerrar_p10"]
    for k in ("electoral_pendiente", "electoral_estado"):
        del c10["outputs"][k]
    c10["steps"] = [s for s in c10["steps"] if s.get("id") != "electoral"]
    j["puerta_03"]["needs"].remove("cerrar_p10")
    j["puerta_03"]["if"] = _sin(j["puerta_03"]["if"], PENDIENTE)
    del j["p30"]["with"]["territorial_product_artifact_digest"]
    c30 = j["cerrar_p30"]
    c30["needs"].remove("cerrar_p10")
    pasos = {s.get("id"): s for s in c30["steps"]}
    pasos["cerrar"]["if"] = _sin(pasos["cerrar"]["if"], PENDIENTE)
    pasos["cerrar_territorial"]["if"] = _sin(pasos["cerrar_territorial"]["if"],
                                             " || needs.cerrar_p10.outputs.electoral_pendiente == 'true'")
    pasos["cerrar_territorial"]["env"]["HUELLAS"] = "${{ format('{{\"alcance\":\"{0}\"}}', needs.plan.outputs.alcance) }}"
    return d
