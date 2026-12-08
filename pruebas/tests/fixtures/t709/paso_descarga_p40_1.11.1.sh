set -euo pipefail
source .ddd-publication/lote.sh
rm -rf /tmp/production .ddd-publication/descargas && mkdir -p /tmp/production .ddd-publication/descargas
# T-239: solo los artefactos que leen la acreditación y describe-production; hasta 6 runs a la vez.
cat > .ddd-publication/descargar_run.sh <<'SH'
#!/usr/bin/env bash
set -euo pipefail
source .ddd-publication/lote.sh
item="$1"; run="$(run_de "$item")"; ns="$(ns_de "$item")"; k="$(clave "$item")"
root="$(raiz_run "$item")"; inicio="$(date +%s)"; modo=selectiva
mkdir -p "$root"
completa() { [[ -n "$(find "$root" -name "$1" -print -quit)" ]]; }
lista_completa() {
  completa production_status.json && completa decision.json && completa manifest.json && completa '*_contiguedad_geometrica.json' \
    && [[ -n "$(find "$root" \( -name '*_m06_distritos.geojson.zip' -o -name '*_m08_distritos_resultados.geojson.zip' \) -print -quit)" ]]
}
# T-301: los runs publicados solo conservan ddd-state-<run>-M07 (acumulado, con el M06 y su composición): sin producto en la
# selección M06 se baja el run completo (ddd-* pesa lo mismo que ese M07, ~100 MB). Lotes de ≤12 runs por disco.
estado_usado=M06
pats=()
for p in "ddd-audit-$run*" "ddd-audit-electoral-$run*" "ddd-decision-$run*" "ddd-full-run-manifest-$run*" "ddd-state-$run-M06*" "ddd-state-$run-M08*"; do
  pats+=(--pattern "$p")
done
if [[ -n "$ns" ]]; then
  # T-379 3c-ii: solo los artefactos de este territorio en el run compartido de la campaña.
  pats=()
  for p in "ddd-audit-$run-$ns" "ddd-audit-electoral-$run-$ns" "ddd-decision-$run-$ns" "ddd-state-$run-M06-$ns" "ddd-state-$run-M08-$ns"; do
    pats+=(--pattern "$p")
  done
  t="$(terr_de "$item")"; man="territorios/$t/evidencia/ejecuciones_completas/$run.json"
  [[ -f "$man" ]] || { echo "sin manifiesto de la campaña $man" > ".ddd-publication/descargas/$k.fallo"; exit 1; }
  if ! gh run download "$run" "${pats[@]}" --dir "$root"; then
    echo "el run $run no se pudo descargar para $ns" > ".ddd-publication/descargas/$k.fallo"; exit 1
  fi
  mkdir -p "$root/ddd-full-run-manifest-$run-$ns" && cp "$man" "$root/ddd-full-run-manifest-$run-$ns/manifest.json"
  lista_completa || { echo "el run $run no trae estado, decisión, auditoría y producto de $ns" > ".ddd-publication/descargas/$k.fallo"; exit 1; }
  echo "DESCARGA run=$run espacio=$ns modo=campana segundos=$(( $(date +%s) - inicio )) mb=$(du -sm "$root" | cut -f1)"
  touch ".ddd-publication/descargas/$k.ok"
  exit 0
fi
# T-305: orden Actions (selectiva → completa, como siempre) → R2 solo si ninguna da producto → error claro.
if ! gh run download "$run" "${pats[@]}" --dir "$root" || ! lista_completa; then
  echo "::warning::$run: la descarga selectiva falló o no trae estado, decisión, manifiesto, auditoría y producto; descarga completa ddd-*"
  modo=completa; estado_usado=completo
  rm -rf "$root"; mkdir -p "$root"
  gh run download "$run" --pattern 'ddd-*' --dir "$root" || { echo "el run $run no se pudo descargar" > ".ddd-publication/descargas/$run.fallo"; exit 1; }
  if ! lista_completa; then
    # La poda T-278 pudo borrar el ddd-state M08/M06 de Actions: se restaura de R2 (sha256 verificado).
    r2_rc=0
    python herramientas/restaurar_estado_r2.py "$run" "$root" || r2_rc=$?
    # Sin producto en ninguno: el ::error de restaurar_estado_r2 ya nombra run, estado y claves; el lote lo rechaza
    # «Validar descriptores» (comportamiento de siempre ante un run sin producto).
    if (( r2_rc != 0 )) || ! lista_completa; then
      echo "::warning::$run: sin estado M06/M08 publicable en Actions ni en R2 (rc=$r2_rc)"
    else
      modo=completa+r2; estado_usado=R2
    fi
  fi
fi
if [[ -z "$(find "$root" -type f -print -quit)" ]]; then
  echo "la ejecución $run no contiene artefactos DDD" > ".ddd-publication/descargas/$run.fallo"; exit 1
fi
echo "DESCARGA run=$run modo=$modo estado=$estado_usado segundos=$(( $(date +%s) - inicio )) mb=$(du -sm "$root" | cut -f1)"
touch ".ddd-publication/descargas/$run.ok"
SH
chmod +x .ddd-publication/descargar_run.sh
printf '%s\n' "${LOTE[@]}" | xargs -P "${DDD_DESCARGAS_PARALELAS:-6}" -n 1 .ddd-publication/descargar_run.sh || true
fallos=()
for run in "${LOTE[@]}"; do
  if [[ ! -f ".ddd-publication/descargas/$(clave "$run").ok" ]]; then
    if [[ -f ".ddd-publication/descargas/$(clave "$run").fallo" ]]; then fallos+=("$(cat ".ddd-publication/descargas/$(clave "$run").fallo")"); else fallos+=("el run $run no terminó la descarga"); fi
  fi
done
if (( ${#fallos[@]} > 0 )); then
  printf '::error::LOTE_RECHAZADO: %s; no se registra ninguno.\n' "${fallos[@]}"; exit 43
fi
