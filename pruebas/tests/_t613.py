# PROYECTO: Diputado de Distrito
# CLASE: ayuda de test (deshace T-613 en p00-cadena.yml y p00-campana.yml para comparar con versiones congeladas)
# VERSIÓN: 1.0.0 · FECHA: 2026-12-01 · ESTADO: candidato
# ANTERIOR: ninguna (fichero nuevo)
# MOTIVO: T-613 añade a la cadena el alcance, el paso «Funciones de la 00», el job `par` y el cierre de P30 sin parte
#   electoral, y a la campaña «Qué producir» y la recuperación; lo demás queda idéntico. Lo nuevo lo fija
#   pruebas/tests/test_t613_funciones_p00.py.
import re

REC = "Recuperar resultados ya calculados"
CERRAR_P10_1_1_0 = {
    "RESULTADOS": "${{ format('{{\"plan\":\"{0}\",\"p11\":\"{1}\",\"puerta_01\":\"{2}\",\"p12\":\"{3}\"}}', needs.plan.result, needs.p11.result, needs.puerta_01.result, needs.p12.result) }}",
    "OBLIGATORIOS": "plan p11 puerta_01 p12",
}


def _sin(cond: str, trozo: str) -> str:
    assert trozo in cond, trozo
    return cond.replace(trozo, "")


def deshacer_cadena(d: dict) -> dict:
    """Devuelve p00-cadena.yml como en la 1.1.0 (modifica `d`)."""
    del d[True]["workflow_call"]["inputs"]["alcance"]
    j = d["jobs"]
    out = j["plan"]["outputs"]
    out["acreditar"], out["modo_p20"] = "${{ steps.plan.outputs.acreditar }}", "${{ steps.plan.outputs.modo_p20 }}"
    for k in ("alcance", "electoral", "replan"):
        del out[k]
    j["plan"]["steps"] = [s for s in j["plan"]["steps"] if s.get("id") != "funciones"]
    j["p12"]["if"] = _sin(j["p12"]["if"], " && needs.plan.outputs.electoral == 'true'")
    del j["par"]
    j["cerrar_p10"]["needs"].remove("par")
    env = next(s for s in j["cerrar_p10"]["steps"] if s.get("id") == "cerrar")["env"]
    env.update(CERRAR_P10_1_1_0)
    j["puerta_03"]["if"] = _sin(j["puerta_03"]["if"], " && needs.plan.outputs.electoral == 'true'")
    c30 = j["cerrar_p30"]
    c30["needs"].remove("plan")
    c30["outputs"]["sano"] = "${{ steps.cerrar.outputs.sano }}"
    c30["steps"] = [s for s in c30["steps"] if s.get("id") != "cerrar_territorial"]
    del next(s for s in c30["steps"] if s.get("id") == "cerrar")["if"]
    return d


def deshacer_campana(d: dict) -> dict:
    """Devuelve p00-campana.yml como en la 1.2.1 (modifica `d`)."""
    ent = d[True]["workflow_dispatch"]["inputs"]
    del ent["alcance"]
    ent["inicio"]["options"].remove(REC)
    j = d["jobs"]
    j["cadena"]["if"] = _sin(j["cadena"]["if"], f" && inputs.inicio != '{REC}'")
    del j["cadena"]["with"]["alcance"]
    for k in ("recuperacion", "recuperar"):
        del j[k]
    for k in ("cierre_main", "cierre_rama"):
        j[k]["if"] = _sin(j[k]["if"], f" && inputs.inicio != '{REC}'")
    r = j["resultado"]
    r["needs"] = [n for n in r["needs"] if n not in ("recuperacion", "recuperar")]
    paso = next(p for p in r["steps"] if p.get("name") == "Resultado de la campaña")
    for k in ("RECUPERAR", "REC_DETECTAR", "REC_HAY", "REC_ESTADO", "REC_P72"):
        del paso["env"][k]
    paso["run"] = re.sub(r'(?ms)^if \[\[ "\$RECUPERAR" == true \]\];.*?^fi\n', "", paso["run"], count=1)
    return d
