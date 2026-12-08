"""T-694 (P20 1.0.10, P30 1.0.8, P10 1.0.12, P00 cadena 1.7.0): deshace en memoria los nombres de artefacto por territorio.

P20: la guarda de `entrada` (y su `IN_CAMPANA`), el espacio de P24 (`ARTIFACT_NAMESPACE` y sus sufijos) y las búsquedas
por nombre (`?name=`, uno solo). P30: la guarda de «Verificar elegibilidad» (y su `CAMPANA`/`NAMESPACE`) y las búsquedas
por nombre o paginadas. P10: las dos búsquedas por nombre. P00 cadena: `artifact_namespace` de `acreditar` y `puerta_01`.
Solo se deshace un texto o una clave si es exactamente el de T-694 (ninguno existía antes), en cualquier job.
"""
from __future__ import annotations

import copy

GUARDA_P20 = (
    "# T-694: en campaña la P00 reparte sus territorios en el MISMO run; cada artefacto del motor lleva el espacio del\n"
    "# territorio («acreditar»: ranura 00; «generar»: 01). Sin él cada territorio baja el de otro (run 46961719612).\n"
    'if [[ -n "${IN_CAMPANA:-}" ]]; then\n'
    "  tid=''; [[ \"$params\" =~ ^motor/territorios/([a-z0-9_]+)/ ]] && tid=\"${BASH_REMATCH[1]}\"\n"
    "  ns_ok=false\n"
    '  if [[ -n "$tid" && "$IN_ARTIFACT_NAMESPACE" =~ ^campaign-([0-9]+)-[1-9][0-9]*--[0-9]{2}--([a-z0-9_]+)$ ]]; then\n'
    '    [[ "${BASH_REMATCH[1]}" == "$GITHUB_RUN_ID" && "${BASH_REMATCH[2]}" == "$tid" ]] && ns_ok=true\n'
    "  fi\n"
    '  [[ "$ns_ok" == true ]] || {\n'
    "    echo \"::error::P20_ARTIFACT_NAMESPACE_SIN_TERRITORIO: en campaña los artefactos llevan el territorio (ruta $RUTA, "
    "contrato $params, espacio '$IN_ARTIFACT_NAMESPACE', run $GITHUB_RUN_ID); sin él un territorio de la P00 bajaría los "
    'de otro." >&2\n'
    "    exit 23\n"
    "  }\n"
    "fi\n"
)
GUARDA_P30 = (
    "# T-694: en campaña la P00 reparte sus territorios en el MISMO run: los artefactos M07/M08 llevan el territorio.\n"
    'if [[ -n "${CAMPANA:-}" ]]; then\n'
    "  ns_ok=false\n"
    '  if [[ "$NAMESPACE" =~ ^campaign-([0-9]+)-[1-9][0-9]*--[0-9]{2}--([a-z0-9_]+)$ ]]; then\n'
    '    [[ "${BASH_REMATCH[1]}" == "$GITHUB_RUN_ID" && "${BASH_REMATCH[2]}" == "$territory_id" ]] && ns_ok=true\n'
    "  fi\n"
    '  [[ "$ns_ok" == true ]] || {\n'
    "    echo \"::error::P30_ARTIFACT_NAMESPACE_SIN_TERRITORIO: en campaña los artefactos llevan el territorio "
    "(territorio $territory_id, espacio '$NAMESPACE', run $GITHUB_RUN_ID).\"\n"
    "    exit 23\n"
    "  }\n"
    "fi\n"
)
_CONSULTA = (
    "  local lista\n"
    '  lista="$(gh api "repos/$GITHUB_REPOSITORY/actions/runs/$1/artifacts?name=$2&per_page=100")" \\\n'
    '    || { echo "::error::No se pudieron consultar los artefactos $2 del run $1."; exit 1; }\n'
    "  [[ \"$(jq --arg n \"$2\" '[.artifacts[]|select(.name==$n and (.expired|not))]|length' <<<\"$lista\")\" == 1 ]]\n"
    "}\n"
)
SUFIJO = "suffix=''; [[ -n \"${ARTIFACT_NAMESPACE:-}\" ]] && suffix=\"-$ARTIFACT_NAMESPACE\"\n"

SUSTITUCIONES = (
    # P20 entrada
    (GUARDA_P20, ""),
    # P20 P24 «Recuperar artefactos reales pre-M04»
    (SUFIJO + "rm -rf .ddd-pre-m04-m03", "rm -rf .ddd-pre-m04-m03"),
    ('--name "ddd-state-$GITHUB_RUN_ID-M03$suffix" --dir .ddd-pre-m04-m03',
     '--name "ddd-state-$GITHUB_RUN_ID-M03" --dir .ddd-pre-m04-m03'),
    ('--name "ddd-internal-units-$GITHUB_RUN_ID$suffix" --dir .ddd-pre-m04-partition',
     '--name "ddd-internal-units-$GITHUB_RUN_ID" --dir .ddd-pre-m04-partition'),
    # P20 P24 persist
    ("set -euo pipefail\n" + SUFIJO
     + "# T-694: un artefacto por nombre (`?name=`): con una matriz el run pasa de 100 artefactos y el listado se corta.\n"
     "digest(){\n"
     '  gh api "repos/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID/artifacts?name=$1&per_page=100" |\n'
     "    jq -r --arg n \"$1\" '[.artifacts[]|select(.name==$n and (.expired|not))] | if length==1 then .[0].digest else empty end'\n"
     "}\n",
     "set -euo pipefail\n"
     'arts="$(gh api "repos/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID/artifacts?per_page=100")"\n'
     "digest(){\n"
     "  jq -r --arg n \"$1\" '[.artifacts[]|select(.name==$n and (.expired|not))] | if length==1 then .[0].digest else empty end' <<<\"$arts\"\n"
     "}\n"),
    ('digest "ddd-state-$GITHUB_RUN_ID-M03$suffix"', 'digest "ddd-state-$GITHUB_RUN_ID-M03"'),
    ('digest "ddd-state-$GITHUB_RUN_ID-M03U$suffix"', 'digest "ddd-state-$GITHUB_RUN_ID-M03U"'),
    ('digest "ddd-internal-units-$GITHUB_RUN_ID$suffix"', 'digest "ddd-internal-units-$GITHUB_RUN_ID"'),
    ("Faltan artefactos pre-M04 identificables (uno por nombre, espacio '${ARTIFACT_NAMESPACE:-}').",
     "Faltan artefactos pre-M04 identificables."),
    # P20 resolver_interfaz: búsqueda de punto de control
    ("# T-694: un artefacto por nombre (`?name=`) y uno solo: un run de P00 con varios territorios pasa de 100 artefactos y,\n"
     "# antes de T-694, repetía `ddd-decision-<run>` y `ddd-state-<run>-M0x` (uno por territorio): ambiguo = se descarta.\n"
     "unico() {  # $1 run, $2 nombre → 0 si hay exactamente uno vivo; un fallo de la API para (va en `|| continue`, sin errexit)\n"
     + _CONSULTA +
     'for run_id in "${run_ids[@]}"; do\n'
     '  unico "$run_id" "ddd-decision-$run_id" || continue\n',
     'for run_id in "${run_ids[@]}"; do\n'
     '  artifacts="$(gh api "repos/$GITHUB_REPOSITORY/actions/runs/$run_id/artifacts?per_page=100")"\n'
     "  jq -e --arg n \"ddd-decision-$run_id\" '.artifacts[] | select(.name==$n and (.expired|not))' <<<\"$artifacts\" >/dev/null || continue\n"),
    ('    unico "$run_id" "$artifact_name" || continue\n',
     "    jq -e --arg n \"$artifact_name\" '.artifacts[] | select(.name==$n and (.expired|not))' <<<\"$artifacts\" >/dev/null || continue\n"),
    # P20 registrar
    ("from urllib.parse import quote\n"
     "def artifacts(run_id, name):\n"
     "    # T-694: por nombre (`?name=`): con una matriz de territorios el run pasa de 100 artefactos y el listado se corta.\n"
     "    raw=subprocess.check_output([\"gh\",\"api\",f\"repos/{os.environ['GH_REPO']}/actions/runs/{run_id}/artifacts?name={quote(name)}&per_page=100\"],text=True)\n",
     "def artifacts(run_id):\n"
     "    raw=subprocess.check_output([\"gh\",\"api\",f\"repos/{os.environ['GH_REPO']}/actions/runs/{run_id}/artifacts?per_page=100\"],text=True)\n"),
    ("for a in artifacts(run_id, name) if", "for a in artifacts(run_id) if"),
    ('artifacts?name=$artifact_name&per_page=100" --jq "[.artifacts[] | select(.name==\\"$artifact_name\\" and (.expired|not))] '
     '| if length==1 then .[0] else empty end")"  # T-694: por nombre y único',
     'artifacts?per_page=100" --jq ".artifacts[] | select(.name==\\"$artifact_name\\")")"'),
    # P30
    (GUARDA_P30, ""),
    ("# T-694: un artefacto por nombre (`?name=`) y uno solo: una P00 con varios territorios pasa de 100 artefactos.\n"
     "vivo_unico() {  # $1 run, $2 nombre; un fallo de la API para (va en un `if`, sin errexit)\n"
     + _CONSULTA +
     'for run_id in "${run_ids[@]}"; do\n',
     'for run_id in "${run_ids[@]}"; do\n'
     '  artifacts="$(gh api "repos/$GITHUB_REPOSITORY/actions/runs/$run_id/artifacts?per_page=100")"\n'),
    ('  if vivo_unico "$run_id" "$product_name" && vivo_unico "$run_id" "$audit_name"; then\n',
     "  if jq -e --arg n \"$product_name\" '.artifacts[]|select(.name==$n and (.expired|not))' <<<\"$artifacts\" >/dev/null \\\n"
     "    && jq -e --arg n \"$audit_name\" '.artifacts[]|select(.name==$n and (.expired|not))' <<<\"$artifacts\" >/dev/null; then\n"),
    ('/artifacts?name=$OVERRIDE_ARTIFACT_NAME&per_page=100")"  # T-694: por nombre', '/artifacts?per_page=100")"'),
    ("  # T-694: todas las páginas (un run de P00 con varios territorios pasa de 100 artefactos).\n"
     '  artifacts="$(gh api --paginate --slurp "repos/$GITHUB_REPOSITORY/actions/runs/$run_id/artifacts?per_page=100" '
     "| jq '{artifacts:[.[].artifacts[]]}')\"\n",
     '  artifacts="$(gh api "repos/$GITHUB_REPOSITORY/actions/runs/$run_id/artifacts?per_page=100")"\n'),
    # P10
    ('/artifacts?name=$REGISTERED_ARTIFACT_NAME&per_page=100")"  # T-694: por nombre', '/artifacts?per_page=100")"'),
    ('/artifacts?name=$REGISTERED_ARTIFACT_NAME&per_page=100")"; match=', '/artifacts?per_page=100")"; match='),
)
ENV_NUEVO = {
    "IN_CAMPANA": "${{ inputs.campana }}",  # P20 entrada
    "ARTIFACT_NAMESPACE": "${{ needs.entrada.outputs.artifact_namespace }}",  # P20 pre_m04_evidence (job)
    "CAMPANA": "${{ inputs.campana }}",  # P30 «Verificar elegibilidad»
    "NAMESPACE": "${{ inputs.artifact_namespace }}",  # P30 «Verificar elegibilidad»
}
NS_ACREDITAR = "${{ format('campaign-{0}-1--00--{1}', github.run_id, needs.plan.outputs.territory_id) }}"
NS_CADENA = "${{ needs.plan.outputs.ns }}"


def _sustituir(texto: str) -> str:
    for nuevo, viejo in SUSTITUCIONES:
        texto = texto.replace(nuevo, viejo)
    return texto


def deshacer(nombre, doc):
    if not isinstance(doc, dict):
        return doc
    d = copy.deepcopy(doc)
    for jn, job in (d.get("jobs") or {}).items():
        job = job or {}
        if jn == "pre_m04_evidence" and (job.get("env") or {}).get("ARTIFACT_NAMESPACE") == ENV_NUEVO["ARTIFACT_NAMESPACE"]:
            del job["env"]["ARTIFACT_NAMESPACE"]
        for s in job.get("steps") or []:
            if not isinstance(s.get("run"), str):
                continue
            antes = s["run"]
            s["run"] = _sustituir(antes)
            env = s.get("env") or {}
            if GUARDA_P20 in antes and env.get("IN_CAMPANA") == ENV_NUEVO["IN_CAMPANA"]:
                del env["IN_CAMPANA"]
            if GUARDA_P30 in antes:
                for k in ("CAMPANA", "NAMESPACE"):
                    if env.get(k) == ENV_NUEVO[k]:
                        del env[k]
    return d


def deshacer_cadena(d: dict) -> dict:
    """Devuelve p00-cadena.yml sin T-694 (modifica `d`)."""
    jobs = d["jobs"]
    if jobs["acreditar"]["with"].get("artifact_namespace") == NS_ACREDITAR:
        del jobs["acreditar"]["with"]["artifact_namespace"]
    if jobs["puerta_01"]["with"].get("artifact_namespace") == NS_CADENA:
        del jobs["puerta_01"]["with"]["artifact_namespace"]
    return d
