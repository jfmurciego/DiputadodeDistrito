"""T-715 (P20 1.0.13): deshace en memoria la fusión de los cuatro trabajos de cabecera de P20, para las equivalencias.

La 1.0.13 junta `interfaz`, `resolver_interfaz`, `entrada` y `resolve` en un solo trabajo `resolve`. Aquí se vuelve a
partir en los cuatro de la 1.0.12: los pasos se reparten por su `id`, se quitan los `id` y `if` que añadió T-715, se
deshacen los cambios de referencia (`steps.*` ↔ `needs.*`), el `env` de job de `resolve` vuelve al job, y el resto de
jobs vuelve a leer `needs.entrada.outputs.*` y a depender de `entrada`. Lo único escrito a mano son los metadatos de job
de la 1.0.12 (nombre, `if`, `needs`, permisos, salidas) y las dos descargas de código que se quitaron; los comandos de
cada paso salen del fichero nuevo, de modo que la igualdad con la 1.0.12 prueba que no cambiaron.
Solo actúa si el fichero tiene el trabajo combinado (paso `motivo`); si no, devuelve el documento tal cual.
"""
from __future__ import annotations

import copy
import json
import re

G = "format('{0}', inputs.territory_id) != '' || format('{0}', inputs.territorio) != ''"
OK = "steps.interfaz.outcome == 'success'"
INTERFAZ = ("interfaz",)
RI = ("entorno_fuentes", "verificar_entorno_fuentes", "catalogo", "checkpoint", "publicar_m04_derivado",
      "evidencia_pre_m04", "puerta_generacion", "source_package", "publicar_reanudacion")
ENTRADA = ("entrada",)
RESOLVE = ("lanzador", "resolve", "range", "publicar_decision")
NUEVOS = ("checkout", "pyyaml", "motivo")
# Pasos que no tenían `id` en la 1.0.12 (se lo puso T-715 para «Motivo del fallo»).
SIN_ID = ("entorno_fuentes", "verificar_entorno_fuentes", "publicar_m04_derivado", "evidencia_pre_m04",
          "puerta_generacion", "publicar_reanudacion", "lanzador", "publicar_decision")
# Bloque (trabajo de la 1.0.12) de cada paso del trabajo combinado.
BLOQUES = {"checkout": "P20 Preparar contrato y tramo", "pyyaml": "P20 Territorio y modo", "interfaz": "P20 Territorio y modo",
           **{i: "P20 Preparar contrato y reanudación" for i in RI}, "entrada": "P20 Entrada del motor",
           **{i: "P20 Resolver contrato y tramo" for i in RESOLVE}}
ENTRADA_REFS = (
    (OK, "needs.resolver_interfaz.result == 'success'"),
    ("steps.catalogo.outputs.params", "needs.resolver_interfaz.outputs.params"),
    ("steps.checkpoint.outputs.from_stage", "needs.resolver_interfaz.outputs.from_stage"),
    ("steps.catalogo.outputs.to_stage", "needs.resolver_interfaz.outputs.to_stage"),
    ("steps.checkpoint.outputs.checkpoint_run_id", "needs.resolver_interfaz.outputs.checkpoint_run_id"),
    ("steps.source_package.outputs.run_id", "needs.resolver_interfaz.outputs.source_package_run_id"),
    ("steps.source_package.outputs.artifact_name", "needs.resolver_interfaz.outputs.source_package_artifact_name"),
    ("steps.source_package.outputs.artifact_sha256", "needs.resolver_interfaz.outputs.source_package_artifact_sha256"),
)
RESOLVE_ENV = ("PARAMS", "MODE", "AUTHORIZATION", "CHECKPOINT_RUN_ID", "SOURCE_PACKAGE_RUN_ID", "SOURCE_PACKAGE_ARTIFACT_NAME",
               "SOURCE_EVIDENCE_RUN_ID", "SOURCE_EVIDENCE_ARTIFACT_NAME", "SOURCE_EVIDENCE_ARTIFACT_SHA256", "DDD_RUN_ID",
               "SOURCE_REF")
RI_SALIDAS = {
    "territory_id": "${{ steps.resolve.outputs.territory_id }}",
    "params": "${{ steps.resolve.outputs.params }}",
    "from_stage": "${{ steps.checkpoint.outputs.from_stage }}",
    "to_stage": "${{ steps.resolve.outputs.to_stage }}",
    "product": "${{ steps.resolve.outputs.product }}",
    "checkpoint_policy": "${{ steps.resolve.outputs.checkpoint_policy }}",
    "prepared_source_run_id": "${{ steps.resolve.outputs.prepared_source_run_id }}",
    "prepared_source_artifact_name": "${{ steps.resolve.outputs.prepared_source_artifact_name }}",
    "checkpoint_run_id": "${{ steps.checkpoint.outputs.checkpoint_run_id }}",
    "source_package_run_id": "${{ steps.source_package.outputs.run_id }}",
    "source_package_artifact_name": "${{ steps.source_package.outputs.artifact_name }}",
    "source_package_artifact_sha256": "${{ steps.source_package.outputs.artifact_sha256 }}",
}


def _sub(obj, pares):
    t = json.dumps(obj, ensure_ascii=False)
    for a, b in pares:
        t = t.replace(json.dumps(a, ensure_ascii=False)[1:-1], json.dumps(b, ensure_ascii=False)[1:-1])
    return json.loads(t)


def _if_ri(s):
    v = s.pop("if")
    if v == "${{ " + OK + " }}":
        return
    if v == "${{ always() && " + OK + " }}":
        s["if"] = "always()"
        return
    m = re.fullmatch(r"\$\{\{ " + re.escape(OK) + r" && \((.*)\) \}\}", v)
    assert m, f"T-715: if inesperado en {s.get('id')}: {v}"
    s["if"] = "${{ " + m.group(1) + " }}"


def _orden(pasos, ids):
    por_id = {s.get("id"): s for s in pasos}
    return [copy.deepcopy(por_id[i]) for i in ids]


def _sin_id(s):
    if s.get("id") in SIN_ID:
        del s["id"]
    return s


def deshacer(nombre, doc):
    if not str(nombre).startswith("p20-distritos"):
        return doc
    jobs = (doc or {}).get("jobs") or {}
    job = jobs.get("resolve") or {}
    if not any(s.get("id") == "motivo" for s in job.get("steps") or []):
        return doc
    d = copy.deepcopy(doc)
    job = d["jobs"].pop("resolve")
    pasos = job["steps"]
    ids = [s.get("id") for s in pasos]
    assert ids == list(NUEVOS[:2] + INTERFAZ + RI + ENTRADA + RESOLVE + NUEVOS[2:]), f"T-715: pasos inesperados {ids}"
    uses_checkout = pasos[0]["uses"]

    # interfaz
    (p_interfaz,) = _orden(pasos, INTERFAZ)
    assert p_interfaz.pop("if") == "${{ " + G + " }}"
    sin_territorio = "${{ format('{0}', inputs.territory_id) == '' }}"
    interfaz = {
        "name": "P20 Territorio y modo",
        "if": "${{ " + G + " }}",
        "runs-on": "ubuntu-24.04",
        "permissions": {"contents": "read"},
        "outputs": {k: "${{ steps.interfaz.outputs.%s }}" % k for k in ("territory_id", "data_edition", "execution_mode")},
        "steps": [
            {"uses": uses_checkout, "if": sin_territorio, "with": {"persist-credentials": False}},
            {"if": sin_territorio, "run": pasos[1]["run"]},
            p_interfaz,
        ],
    }

    # resolver_interfaz
    ri = []
    for s in _orden(pasos, RI):
        _if_ri(s)
        s = _sub(s, (("steps.catalogo.outputs.", "steps.resolve.outputs."), ("steps.interfaz.outputs.", "needs.interfaz.outputs.")))
        if s.get("id") == "catalogo":
            s["id"] = "resolve"
        ri.append(_sin_id(s))
    resolver_interfaz = {
        "name": "P20 Preparar contrato y reanudación",
        "needs": "interfaz",
        "if": "${{ needs.interfaz.result == 'success' }}",
        "permissions": {"contents": "read", "actions": "read"},
        "runs-on": "ubuntu-24.04",
        "outputs": dict(RI_SALIDAS),
        "steps": [{"uses": uses_checkout, "with": {"ref": "${{ inputs.source_ref || github.sha }}"}}] + ri,
    }

    # entrada
    (p_entrada,) = _orden(pasos, ENTRADA)
    assert "if" not in p_entrada
    p_entrada = _sub(p_entrada, ENTRADA_REFS)
    salidas = job["outputs"]
    entrada = {
        "name": "P20 Entrada del motor",
        "needs": "resolver_interfaz",
        "if": "${{ !cancelled() && (needs.resolver_interfaz.result == 'success' || (needs.resolver_interfaz.result == 'skipped' && "
              "format('{0}', inputs.territory_id) == '' && format('{0}', inputs.params) != '')) }}",
        "runs-on": "ubuntu-24.04",
        "permissions": {},
        "outputs": {k[len("entrada_"):]: v for k, v in salidas.items() if k.startswith("entrada_")},
        "steps": [p_entrada],
    }

    # resolve
    res, env_job = [], None
    for s in _orden(pasos, RESOLVE):
        s = _sub(s, (("steps.entrada.outputs.", "needs.entrada.outputs."),))
        if s.get("id") == "publicar_decision":
            assert s.pop("if") == "${{ always() && steps.entrada.outcome == 'success' }}"
            s["if"] = "always()"
        else:
            env = s["env"]
            propio = {k: env.pop(k) for k in RESOLVE_ENV}
            assert env_job in (None, propio), "T-715: env de job distinto entre pasos de `resolve`"
            env_job = propio
            if not env:
                del s["env"]
        res.append(_sin_id(s))
    resolve = {
        "name": "P20 Resolver contrato y tramo",
        "needs": "entrada",
        "if": "${{ !cancelled() && needs.entrada.result == 'success' }}",
        "runs-on": "ubuntu-24.04",
        "outputs": {k: v for k, v in salidas.items() if not k.startswith("entrada_")},
        "env": env_job,
        "steps": [{"uses": uses_checkout, "with": {"ref": "${{ needs.entrada.outputs.source_ref || github.sha }}"}}] + res,
    }

    resto = _sub(d["jobs"], (("needs.resolve.outputs.entrada_", "needs.entrada.outputs."),))
    for j in resto.values():
        n = j.get("needs")
        if n == "resolve":
            j["needs"] = ["entrada", "resolve"]
        elif isinstance(n, list) and n[:1] == ["resolve"]:
            j["needs"] = ["entrada"] + n
    d["jobs"] = {"interfaz": interfaz, "resolver_interfaz": resolver_interfaz, "entrada": entrada, "resolve": resolve, **resto}
    return d


def paso(doc, id_):
    """Un paso del trabajo combinado `resolve` por su `id` (p. ej. `entrada`, antes el único paso del job `entrada`)."""
    return next(s for s in doc["jobs"]["resolve"]["steps"] if s.get("id") == id_)
