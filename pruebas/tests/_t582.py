"""T-582 (P40 1.9.0, diseño T-535): se deshace solo eso para comparar con las copias congeladas.

Quita la opción «Volver a la anterior», el paso y las salidas de `resolver`, `pages: read`, las condiciones `modo != 'volver'`, los pasos
«(T-535)», `RETENCION_VERSIONES_WEB_DIAS`, la salida `desplegado` y lo añadido a `subir_r2`.
"""
import copy

VOLVER = "needs.resolver.outputs.modo != 'volver'"
IF_ANTES = {
    "Sincronizar registro durable actual": "${{ github.ref_name == 'main' }}",
    "Preparar visor analítico Congreso opt-in": "${{ inputs.include_congreso_analytical_preview }}",
    "Promover la doble vuelta a mapas/ (T-443)": "${{ github.ref == 'refs/heads/main' && steps.deployment.outcome == 'success' && inputs.simular != true }}",
}
R2_IF = "${{ !cancelled() && github.ref == 'refs/heads/main' && needs.publicar.outputs.registro_persistido == 'success' }}"
RUNS_R2 = {  # nuevo → antes
    'python3 motor/herramientas/publicar_sitio_r2.py --sitio /tmp/site-candidate --p40-run "$P40_RUN_SITIO"': "python3 motor/herramientas/publicar_sitio_r2.py --sitio /tmp/site-candidate",
    'python3 motor/herramientas/publicar_datos_web.py --sitio /tmp/site-candidate --p40-run "$P40_RUN_SITIO"': "python3 motor/herramientas/publicar_datos_web.py --sitio /tmp/site-candidate",
}


def _pasos(steps):
    out = []
    for p in steps:
        if "(T-535)" in str(p.get("name", "")):
            continue
        p = dict(p)
        if VOLVER in str(p.get("if", "")):
            if p.get("name") in IF_ANTES:
                p["if"] = IF_ANTES[p["name"]]
            else:
                p.pop("if")
        if isinstance(p.get("with"), dict) and "retention-days" in p["with"] and str(p.get("uses", "")).startswith("actions/upload-pages-artifact"):
            p["with"] = {k: v for k, v in p["with"].items() if k != "retention-days"}
        if isinstance(p.get("env"), dict) and "P40_RUN_SITIO" in p["env"]:
            p["env"] = {k: v for k, v in p["env"].items() if k != "P40_RUN_SITIO"}
            for nuevo, antes in RUNS_R2.items():
                p["run"] = p["run"].replace(nuevo, antes)
        out.append(p)
    return out


def deshacer_p40(d):
    d = copy.deepcopy(d)
    on = d.get("on") or d.get(True)
    try:
        opts = on["workflow_dispatch"]["inputs"]["que_publicar"]["options"]
        if "Volver a la anterior" in opts:
            opts.remove("Volver a la anterior")
    except (KeyError, TypeError):
        pass
    jobs = d["jobs"]
    for j in jobs.values():  # T-605 (P40 1.10.0): el paso de «Busca tu distrito» es lo último: se deshace primero
        if "steps" in j:
            j["steps"] = [x for x in j["steps"] if x.get("name") != "Datos de «Busca tu distrito» (T-605)"]
    r = jobs["resolver"]
    r.get("permissions", {}).pop("pages", None)
    for k in ("modo", "run_anterior", "version_anterior"):
        r.get("outputs", {}).pop(k, None)
    for j in jobs.values():
        j["steps"] = _pasos(j.get("steps") or [])
    pub = jobs["publicar"]
    pub.get("outputs", {}).pop("desplegado", None)
    pub.get("env", {}).pop("RETENCION_VERSIONES_WEB_DIAS", None)
    if "subir_r2" in jobs:
        s = jobs["subir_r2"]
        if s.get("needs") == ["resolver", "preparar", "publicar"]:
            s["needs"] = ["preparar", "publicar"]
            s["if"] = R2_IF
    return d
