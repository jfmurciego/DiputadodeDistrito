"""T-573 (P00 `ejecucion-completa-proyecto` 1.12.0-1.12.1, P30 1.0.7), posterior a la 2a: se deshace solo eso para comparar con las copias congeladas.

PR-2: se quita el job `conservar_producto_territorial`. PR-3: se quita la entrada `territorial_product_artifact_digest` (P30 y su
llamada desde la P00), el entorno R2 y la rama de la copia durable del paso «Localizar producto territorial certificado», y el `if`
de las dos descargas de Actions. Idempotente: `tests._t379_3b.deshacer` lo aplica primero y `test_t379_2a` también por su cuenta.
"""
import copy

ENTRADA = "territorial_product_artifact_digest"
SI_NO_DURABLE = "${{ steps.territorial.outputs.durable != 'true' }}"
ENV_NUEVO = ("OVERRIDE_PRODUCT_DIGEST", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_DEFAULT_REGION", "R2_ACCOUNT_ID", "R2_BUCKET")
# (texto nuevo, texto anterior) del bloque `run:` del paso `territorial`, sacados de la diferencia con P30 1.0.6.
RUN_TERRITORIAL = [('set -euo pipefail\nOVERRIDE_PRODUCT_DIGEST="${OVERRIDE_PRODUCT_DIGEST#sha256:}"\n', 'set -euo pipefail\n'), ('  if [[ "$run_id" == "$OVERRIDE_RUN_ID" && -n "$OVERRIDE_AUDIT_ARTIFACT_NAME" ]]; then audit_name="$OVERRIDE_AUDIT_ARTIFACT_NAME"; fi\n  durable=false\n', '  if [[ "$run_id" == "$OVERRIDE_RUN_ID" && -n "$OVERRIDE_AUDIT_ARTIFACT_NAME" ]]; then audit_name="$OVERRIDE_AUDIT_ARTIFACT_NAME"; fi\n  jq -e --arg n "$product_name" \'.artifacts[]|select(.name==$n and (.expired|not))\' <<<"$artifacts" >/dev/null || continue\n  jq -e --arg n "$audit_name" \'.artifacts[]|select(.name==$n and (.expired|not))\' <<<"$artifacts" >/dev/null || continue\n'), ('  tmp="$(mktemp -d)"\n  if jq -e --arg n "$product_name" \'.artifacts[]|select(.name==$n and (.expired|not))\' <<<"$artifacts" >/dev/null \\\n    && jq -e --arg n "$audit_name" \'.artifacts[]|select(.name==$n and (.expired|not))\' <<<"$artifacts" >/dev/null; then\n    if ! gh run download "$run_id" --repo "$GITHUB_REPOSITORY" --name "$product_name" --dir "$tmp/state" >/dev/null 2>&1; then\n      rm -rf "$tmp"; continue\n    fi\n  elif [[ "$run_id" == "$OVERRIDE_RUN_ID" && "$OVERRIDE_PRODUCT_DIGEST" =~ ^[0-9a-f]{64}$ && -n "${R2_BUCKET:-}" && -n "${R2_ACCOUNT_ID:-}" ]]; then\n    # T-573: artefacto de Actions caducado o borrado; copia durable verificada por sha256 (45 = bytes que no casan: se para).\n    rc=0\n    python -m herramientas.localizar_artefacto_durable --repo "$GITHUB_REPOSITORY" --run-id "$run_id" --name "$product_name" \\\n      --sha256 "$OVERRIDE_PRODUCT_DIGEST" --out-dir "$tmp/state" --extract > "$tmp/state.json" || rc=$?\n    if (( rc == 0 )); then\n      python -m herramientas.localizar_artefacto_durable --repo "$GITHUB_REPOSITORY" --run-id "$run_id" --name "$audit_name" \\\n        --estado-sha256 "$OVERRIDE_PRODUCT_DIGEST" --estado-nombre "$product_name" --out-dir "$tmp/audit" --extract > "$tmp/audit.json" || rc=$?\n    fi\n    if (( rc == 45 )); then\n      echo "::error::La copia durable de $product_name no coincide con su sha256 acreditado; no se usa."\n      exit 45\n    fi\n    (( rc == 0 )) || { rm -rf "$tmp"; continue; }\n    durable=true\n    echo "Producto territorial y auditoría desde la copia durable: $(jq -r .source "$tmp/state.json") / $(jq -r .source "$tmp/audit.json")"\n  else\n', '  tmp="$(mktemp -d)"\n  if ! gh run download "$run_id" --repo "$GITHUB_REPOSITORY" --name "$product_name" --dir "$tmp/state" >/dev/null 2>&1; then\n'), ('    fi\n    if [[ "$durable" == true ]] || gh run download "$run_id" --repo "$GITHUB_REPOSITORY" --name "$audit_name" --dir "$tmp/audit" >/dev/null 2>&1; then\n', '    fi\n    if gh run download "$run_id" --repo "$GITHUB_REPOSITORY" --name "$audit_name" --dir "$tmp/audit" >/dev/null 2>&1; then\n'), ('          echo "audit_artifact_name=$audit_name"\n          echo "durable=$durable"\n', '          echo "audit_artifact_name=$audit_name"\n'), ('        } >> "$GITHUB_OUTPUT"\n        if [[ "$durable" == true ]]; then  # ya verificados: los pasos siguientes los leen de aquí, sin Actions\n          rm -rf .ddd-territorial-product .ddd-territorial-certification\n          mv "$tmp/state" .ddd-territorial-product\n          mv "$tmp/audit" .ddd-territorial-certification\n        fi\n', '        } >> "$GITHUB_OUTPUT"\n')]


def deshacer(nombre, doc):
    if nombre == "ejecucion-completa-proyecto":
        d = copy.deepcopy(doc)
        d.get("jobs", {}).pop("conservar_producto_territorial", None)
        ((d.get("jobs", {}).get("incorporar") or {}).get("with") or {}).pop(ENTRADA, None)
        return d
    if nombre != "p30-resultados-electorales":
        return doc
    d = copy.deepcopy(doc)
    disparos = d.get("on", d.get(True)) or {}
    ((disparos.get("workflow_call") or {}).get("inputs") or {}).pop(ENTRADA, None)
    for paso in (d.get("jobs", {}).get("incorporar") or {}).get("steps") or []:
        if paso.get("id") == "territorial":
            for k in ENV_NUEVO:
                (paso.get("env") or {}).pop(k, None)
            for nuevo, anterior in RUN_TERRITORIAL:
                paso["run"] = paso["run"].replace(nuevo, anterior)
        if paso.get("if") == SI_NO_DURABLE:
            paso.pop("if")
    return d
