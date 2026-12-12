#!/usr/bin/env bash
# PROYECTO: Diputado de Distrito
# FICHERO: motor/herramientas/p80_comparativa.sh
# VERSIÓN: 1.2.0
# CAMBIOS: 1.2.0 — con COMPARATIVA_INSTALAR=1 instala también R y el paquete redist (si falla, avisa y redist sale NO_DISPONIBLE). 1.1.0 — el estado M06 se baja de arc-p/m06 (estado_m06_r2.py) y, si no está, de ci-productos como antes.
# ANTERIOR: archivo/legacy/herramientas/p80_comparativa_v1.1.0_20261212.sh
# FECHA: 2026-12-12
# ESTADO: candidato
# QUÉ HACE: paso del job `comparar_p30` de P80 («comparativa GerryChain y redist»), solo lectura. `PARES` = pares territorio:run separados
#   por comas. Por cada par: nombre e identidad del estado M06 (comparar_particion_p30.py --producto), bajada de R2 con esa identidad
#   (estado_m06_r2.py: arc-p/m06; si no, producto_r2.py bajar --identidad), exportación del caso (exportar_caso_comparativa.py) y comparativa del plan canónico con una cadena
#   ReCom de GerryChain y, si hay Rscript con redist, con SMC (comparativa_smc_gerrychain.py). Tabla al log (stdout) y a
#   $GITHUB_STEP_SUMMARY; JSON en $RUNNER_TEMP/comparativa-<t>-<run>. Un par que falla no para los demás, pero el paso sale con 2.
#   `COMPARATIVA_INSTALAR=1` instala GerryChain (lock de producción), PyYAML y, si falta, R con el paquete redist; `COMPARATIVA_PASOS`, `COMPARATIVA_SIMULACIONES` y `COMPARATIVA_SEMILLA` fijan la cadena (2000, 100, 1). `P80_BAJAR` solo lo usan los tests.
set -euo pipefail
PY="${PYTHON:-python3}"
TMPD="${RUNNER_TEMP:-${TMPDIR:-/tmp}}"
RESUMEN="${GITHUB_STEP_SUMMARY:-/dev/null}"
[[ -n "${PARES:-}" ]] || { echo "::error::P80_COMPARATIVA_SIN_PARES: «territorios» debe llevar pares territorio:run (aut02:47557396352,…)"; exit 2; }
if [[ "${COMPARATIVA_INSTALAR:-}" == "1" ]]; then
  "$PY" -m pip install --disable-pip-version-check -r operacion/requirements-gerrychain-m05.lock PyYAML==6.0.2
  if ! command -v Rscript >/dev/null 2>&1; then
    { sudo apt-get update -qq && sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq r-base-core r-base-dev libudunits2-dev libgdal-dev libgeos-dev libproj-dev libssl-dev libcurl4-openssl-dev; } \
      || echo "::warning::P80_COMPARATIVA_SIN_R: no se pudo instalar R; redist saldrá NO_DISPONIBLE"
  fi
  if command -v Rscript >/dev/null 2>&1 && ! Rscript -e 'quit(status = !requireNamespace("redist", quietly = TRUE))' >/dev/null 2>&1; then
    sudo Rscript -e 'options(repos = c(CRAN = "https://cloud.r-project.org"), Ncpus = 4); install.packages("redist")' \
      || echo "::warning::P80_COMPARATIVA_SIN_REDIST: no se pudo instalar el paquete redist; saldrá NO_DISPONIBLE"
  fi
fi
read -ra pares <<<"${PARES//,/ }"
rc=0
{ echo "### P80 · comparativa del plan canónico con GerryChain y redist (T-777)"; echo; } >> "$RESUMEN"
for par in "${pares[@]}"; do
  t="${par%%:*}"; run="${par#*:}"
  if [[ ! "$t" =~ ^(aut|nac)[0-9]{2}$ || ! "$run" =~ ^[0-9]+$ || "$par" != *:* ]]; then
    echo "::error::P80_COMPARATIVA_PAR_INVALIDO: «$par» (se espera territorio:run, p. ej. nac42:47557396352)"; rc=2; continue
  fi
  prod=""
  prod="$("$PY" motor/herramientas/comparar_particion_p30.py --territorio "$t" --producto "$run")" || { rc=2; continue; }
  read -r nombre ident <<<"$prod"
  dir="$TMPD/comparativa-$t-$run"
  rm -rf "${dir:?}"
  mkdir -p "$dir"
  if [[ -n "${P80_BAJAR:-}" ]]; then
    "$P80_BAJAR" "$run" "$nombre" "$ident" "$dir/estado" || { echo "::error::P80_COMPARATIVA_SIN_ESTADO: $nombre"; rc=2; continue; }
  else
    # T-777: el estado M06 de las campañas está en arc-p/m06 (almacen_m06_r2.py conservar); el de ci-productos/territorial solo existe para aut03.
    "$PY" motor/herramientas/estado_m06_r2.py --nombre "$nombre" --sha256 "$ident" --destino "$dir/estado" \
      || GITHUB_OUTPUT=/dev/null "$PY" motor/herramientas/producto_r2.py bajar --run "$run" --nombre "$nombre" --identidad "$ident" --destino "$dir/estado" \
      || { echo "::error::P80_COMPARATIVA_SIN_ESTADO: $nombre (run $run) no está en arc-p/m06 ni en ci-productos con su identidad"; rc=2; continue; }
  fi
  "$PY" motor/herramientas/exportar_caso_comparativa.py --territorio "$t" --estado "$dir/estado" --salida "$dir/caso.json" || { rc=2; continue; }
  "$PY" motor/herramientas/comparativa_smc_gerrychain.py "$dir/caso.json" --salida "$dir/salida" \
    --pasos "${COMPARATIVA_PASOS:-2000}" --simulaciones "${COMPARATIVA_SIMULACIONES:-100}" --semilla "${COMPARATIVA_SEMILLA:-1}" || rc=2
  [[ -f "$dir/salida/COMPARATIVA.md" ]] && { cat "$dir/salida/COMPARATIVA.md"; { echo "#### $t · run $run"; cat "$dir/salida/COMPARATIVA.md"; } >> "$RESUMEN"; }
  rm -rf "${dir:?}/estado"
done
exit "$rc"
