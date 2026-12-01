set -euo pipefail
# La declaración efectiva es la que acredita el catálogo; config/ es solo el valor por omisión.
SOURCE_DECLARATION="$(python herramientas/catalogo_preparacion.py lookup --territory "$TERRITORY_ID" --edition "$EDITION" | jq -r '.territorial_source_declaration // empty')"
SOURCE_DECLARATION="${SOURCE_DECLARATION:-territorios/$TERRITORY_ID/config/fuentes_oficiales.yaml}"
export SOURCE_DECLARATION
if [[ -n "$CHECKPOINT_RUN_ID" ]]; then
  echo "run_id=" >> "$GITHUB_OUTPUT"
  echo "artifact_name=" >> "$GITHUB_OUTPUT"
  exit 0
fi

validate_candidate() {
  local run_id="$1" artifact_name="$2" tmp
  [[ -n "$run_id" && -n "$artifact_name" ]] || return 1
  tmp="$(mktemp -d)"
  if ! gh run download "$run_id" --repo "$GITHUB_REPOSITORY" --name "$artifact_name" --dir "$tmp" >/dev/null 2>&1; then
    rm -rf "$tmp"
    return 1
  fi
  read -r source_edition population_year section_year < <(python - "$SOURCE_DECLARATION" <<'PY'
import sys,yaml
from pathlib import Path
d=yaml.safe_load(Path(sys.argv[1]).read_text(encoding="utf-8")) or {}
t=d.get("territory") or {}
edition=t.get("edition")
population=t.get("population_year", t.get("source_year"))
section=t.get("section_year", t.get("source_year"))
if edition in (None,"") or population in (None,"") or section in (None,""):
    raise SystemExit("La declaración debe fijar edition, population_year y section_year")
print(edition, population, section)
PY
  )
  [[ "$source_edition" == "$EDITION" ]] || return 1
  if python -m herramientas.seleccionar_paquete_fuentes \
    --package "$tmp" --territory-id "$TERRITORY_ID" --edition "$source_edition" \
    --population-year "$population_year" --section-year "$section_year" >/dev/null; then
    echo "run_id=$run_id" >> "$GITHUB_OUTPUT"
    echo "artifact_name=$artifact_name" >> "$GITHUB_OUTPUT"
    rm -rf "$tmp"
    return 0
  fi
  rm -rf "$tmp"
  return 1
}

if [[ -n "$OVERRIDE_SOURCE_RUN_ID" || -n "$OVERRIDE_SOURCE_ARTIFACT_NAME" ]]; then
  if validate_candidate "$OVERRIDE_SOURCE_RUN_ID" "$OVERRIDE_SOURCE_ARTIFACT_NAME"; then
    exit 0
  fi
  echo "::error::El paquete territorial explícito no es válido; se prohíbe sustituirlo por el catálogo."
  exit 46
fi
if validate_candidate "$PREPARED_SOURCE_RUN_ID" "$PREPARED_SOURCE_ARTIFACT_NAME"; then
  exit 0
fi

prefix="ddd-source-package-$TERRITORY_ID-$EDITION-"
mapfile -t candidates < <(
  gh api --paginate "repos/$GITHUB_REPOSITORY/actions/artifacts?per_page=100" |
    jq -r --arg p "$prefix" '.artifacts[]? | select((.name|startswith($p)) and (.expired|not)) | "\(.workflow_run.id)|\(.name)"'
)
for candidate in "${candidates[@]}"; do
  run_id="${candidate%%|*}"
  artifact_name="${candidate#*|}"
  [[ "$run_id" == "$PREPARED_SOURCE_RUN_ID" && "$artifact_name" == "$PREPARED_SOURCE_ARTIFACT_NAME" ]] && continue
  if validate_candidate "$run_id" "$artifact_name"; then
    exit 0
  fi
done

echo "::error::La generación requiere datos territoriales preparados, íntegros y de la misma edición."
exit 46
