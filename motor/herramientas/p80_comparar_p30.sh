#!/usr/bin/env bash
# PROYECTO: Diputado de Distrito
# FICHERO: motor/herramientas/p80_comparar_p30.sh
# VERSIÓN: 1.0.0
# ANTERIOR: ninguna (fichero nuevo, T-748)
# FECHA: 2026-12-05
# ESTADO: candidato
# QUÉ HACE: paso del job `comparar_p30` de P80 («comparar con el publicado»), solo lectura. `PARES` = pares territorio:run separados por comas.
#   Por cada par: nombre e identidad del estado M06 de la evidencia versionada (comparar_particion_p30.py --producto), bajada de R2 con esa
#   identidad (producto_r2.py bajar --identidad: si no casa, no se usa) y comparación de las particiones del P30 con el publicado
#   (comparar_particion_p30.py; tabla al resumen del job, línea COMPARACION_P30 al log, JSONL en $RUNNER_TEMP). Un par que falla no para
#   los demás, pero el paso sale con 2. `P80_BAJAR` (orden de bajada) y `P80_PUBLICADO` (CSV del publicado) solo los usan los tests.
set -euo pipefail
PY="${PYTHON:-python3}"
TMPD="${RUNNER_TEMP:-${TMPDIR:-/tmp}}"
RESUMEN="${GITHUB_STEP_SUMMARY:-/dev/null}"
[[ -n "${PARES:-}" ]] || { echo "::error::P80_COMPARAR_SIN_PARES: «territorios» debe llevar pares territorio:run (aut02:47557396352,…)"; exit 2; }
read -ra pares <<<"${PARES//,/ }"
[[ "${#pares[@]}" -gt 0 ]] || { echo "::error::P80_COMPARAR_SIN_PARES"; exit 2; }
rc=0
{ echo "### P80 · partición del P30 frente al publicado (T-748)"; echo; } >> "$RESUMEN"
for par in "${pares[@]}"; do
  t="${par%%:*}"; run="${par#*:}"
  if [[ ! "$t" =~ ^(aut|nac)[0-9]{2}$ || ! "$run" =~ ^[0-9]+$ || "$par" != *:* ]]; then
    echo "::error::P80_COMPARAR_PAR_INVALIDO: «$par» (se espera territorio:run, p. ej. aut02:47557396352)"; rc=2; continue
  fi
  prod=""
  prod="$("$PY" motor/herramientas/comparar_particion_p30.py --territorio "$t" --producto "$run")" || { rc=2; continue; }
  read -r nombre ident <<<"$prod"
  dir="$TMPD/p80-comparar-$t-$run"
  rm -rf "${dir:?}"
  if [[ -n "${P80_BAJAR:-}" ]]; then
    "$P80_BAJAR" "$run" "$nombre" "$ident" "$dir" || { echo "::error::P80_COMPARAR_SIN_ESTADO: $nombre"; rc=2; continue; }
  else
    GITHUB_OUTPUT=/dev/null "$PY" motor/herramientas/producto_r2.py bajar --run "$run" --nombre "$nombre" --identidad "$ident" --destino "$dir" \
      || { echo "::error::P80_COMPARAR_SIN_ESTADO: $nombre (run $run) no se pudo bajar de R2 con su identidad"; rc=2; continue; }
  fi
  pub=()
  [[ -z "${P80_PUBLICADO:-}" ]] || pub=(--publicado "$P80_PUBLICADO")
  "$PY" motor/herramientas/comparar_particion_p30.py --territorio "$t" --estado "$dir" "${pub[@]}" --json "$TMPD/comparacion_p30.jsonl" --resumen "$RESUMEN" || rc=2
  rm -rf "${dir:?}"
done
exit "$rc"
