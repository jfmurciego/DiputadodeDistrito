# PROYECTO: Diputado de Distrito
# CLASE: ayuda de test (deshace T-591a-1 en p00-campana.yml para comparar con versiones congeladas)
# VERSIÓN: 1.0.0 · FECHA: 2026-12-01 · ESTADO: candidato
# ANTERIOR: ninguna (fichero nuevo)
# MOTIVO: T-591a-1: la paridad histórica añade cuatro jobs, la condición del semáforo, la del issue y la rama histórica de
#   «resultado»; lo demás de la 1.1.0 queda idéntico. Lo nuevo lo fija pruebas/tests/test_t591a_paridad_historica.py.
import re

HISTORICOS = ("historico_plan", "historico_prueba", "historico", "historico_2")


def deshacer(d: dict) -> dict:
    """Devuelve el workflow como en la 1.1.0 (modifica `d`)."""
    j = d["jobs"]
    for k in HISTORICOS:
        del j[k]
    ent = d[True]["workflow_dispatch"]["inputs"]["eleccion"]
    ent["options"] = ["legislatura vigente"]
    pasos = j["comprobar"]["steps"]
    sem = next(p for p in pasos if p.get("id") == "semaforo")
    del sem["if"]
    iss = next(p for p in pasos if p.get("id") == "issue")
    iss["if"] = "${{ !cancelled() && github.event_name != 'pull_request' && steps.semaforo.conclusion != 'skipped' }}"
    del iss["env"]
    iss["run"] = re.sub(r"(?m)^ *elif \[\[ \"\$ELECCION_BOTON\".*\n.*\n", "", iss["run"], count=1)
    r = j["resultado"]
    r["needs"] = [n for n in r["needs"] if n not in HISTORICOS]
    paso = next(p for p in r["steps"] if p.get("name") == "Resultado de la campaña")
    for k in ("HISTORICO", "MODO_BOTON", "H_PLAN", "H_PRUEBA", "H_RESTO", "H_RESTO2"):
        del paso["env"][k]
    paso["run"] = re.sub(r"(?ms)^if \[\[ \"\$HISTORICO\" == true \]\];.*?^fi\n", "", paso["run"], count=1)
    return d
