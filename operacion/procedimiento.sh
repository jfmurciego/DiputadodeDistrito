#!/usr/bin/env bash
# PROYECTO: Diputado de Distrito
# FICHERO: operacion/procedimiento.sh
# VERSIÓN: 2.9.6
# CAMBIOS: 2.9.6 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
# ANTERIOR: archivo/legacy/procedimiento.sh/procedimiento_v2.9.5_20261207.sh
# NOMBRE DE VERSIÓN: Semilla M05 canónica reparada para GerryChain
# FECHA: 2026-12-07
# ESTADO: candidato
# CAMBIOS: 2.9.5 (T-750, D-293): el script vive en `operacion/`; la raíz del repositorio es `$(dirname …)/..` y las rutas movidas son las nuevas.
# CAMBIOS 2.9.4: falla cerrado GerryChain 50 sin fallback; valida 50 candidatos y 50 hashes; registra algoritmo solicitado/efectivo, fallback, conteo y certificación pendiente M06.
# MOTIVO: GerryChain 50 solo puede declarar éxito si se ejecutó realmente y produjo su portfolio completo; M05 no certifica el producto territorial.
# CAMBIOS 2.9.3: si la Formación inicial M04 no es admisible para GerryChain (p. ej. distritos bajo
#   suelo que la ruta canónica repara en M05), se ejecuta el M05 canónico, su salida se copia como
#   semilla y se revalida; GerryChain arranca de ella (--initial). Sin semilla admisible falla cerrado.
#   La inviabilidad de cardinalidad (una unidad por distrito) falla sin intentar la semilla canónica.
# CAMBIOS 2.9.4 (T-220): ids de territorio nuevos de la tabla maestra (aut01…nac52, D-61); el id viejo se lee vía ddd_core.territorio_ids.
# ANTERIOR (2.9.5): archivo/legacy/procedimiento.sh/procedimiento_v2.9.4_20261207.sh
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; cd "$ROOT"
export PYTHONPATH="$ROOT/motor${PYTHONPATH:+:$PYTHONPATH}"  # T-754: los paquetes del motor (herramientas, ddd_core) viven en motor/
PARAMS="${DDD_PARAMS:-territorios/aut02/config/aut02_2025.yaml}"
[[ -f "$PARAMS" || ! -f "motor/$PARAMS" ]] || PARAMS="motor/$PARAMS"  # T-754: el catálogo guarda la ruta del contrato relativa a motor/
MODO="${DDD_MODO:-completo}"
RUN_ID="${DDD_RUN_ID:-${GITHUB_RUN_ID:-local-$(date -u +%Y%m%dT%H%M%SZ)}}"
FROM_STAGE="${DDD_FROM_STAGE:-TERRITORY_PREPARATION}"
TO_STAGE="${DDD_TO_STAGE:-PUBLIC_PRODUCT_PUBLICATION}"
RESUME_MANIFEST="${DDD_CHECKPOINT_MANIFEST:-}"
CHAIN_STATE="${DDD_CHAIN_STATE:-}"
export DDD_RUN_ID="$RUN_ID"
test -f "$PARAMS" || { echo "[FATAL] Falta $PARAMS" >&2; exit 20; }
stage_module(){
  case "$1" in
    TERRITORY_PREPARATION|M01) echo 1;;
    TERRITORY_ADJACENCY|M02) echo 2;;
    TERRITORY_GRAPH|M03) echo 3;;
    DISTRICT_FORMATION|M04) echo 4;;
    DISTRICT_BALANCING|M05) echo 5;;
    TERRITORIAL_CERTIFICATION|M06) echo 6;;
    ELECTORAL_ENRICHMENT|M07) echo 7;;
    PUBLIC_PRODUCT_PUBLICATION|M08) echo 8;;
    *) return 1;;
  esac
}
FROM="$(stage_module "$FROM_STAGE")" || { echo "[FATAL] DDD_FROM_STAGE desconocida: $FROM_STAGE" >&2; exit 20; }
TO="$(stage_module "$TO_STAGE")" || { echo "[FATAL] DDD_TO_STAGE desconocida: $TO_STAGE" >&2; exit 20; }
(( FROM <= TO )) || { echo "[FATAL] El inicio no puede ser posterior al final." >&2; exit 20; }
RUN_NAME="$(python - "$PARAMS" <<'PY'
import sys,yaml
from pathlib import Path
data=yaml.safe_load(Path(sys.argv[1]).read_text(encoding="utf-8")) or {}
print((data.get("meta") or {}).get("run_name") or Path(sys.argv[1]).stem)
PY
)"
[[ -n "$RUN_NAME" ]] || { echo "[FATAL] run_name vacío" >&2; exit 20; }
CONTRACT_DIRS_TEXT="$(python - "$PARAMS" "$RUN_ID" <<'PY'
import os,sys,yaml
from pathlib import Path
cfg=yaml.safe_load(Path(sys.argv[1]).read_text(encoding="utf-8")) or {}
io=cfg.get("io") or {}
cache=((io.get("cache") or {}).get("dir") or ".cache/ddd/preparacion/{run_name}")
runs=((io.get("runs") or {}).get("dir") or "ejecuciones/{run_id}")
values={"run_name":(cfg.get("meta") or {}).get("run_name", Path(sys.argv[1]).stem),"run_id":sys.argv[2],"year":(cfg.get("meta") or {}).get("year","")}
pr=(io.get("project_root") or {}).get("path"); base=Path(sys.argv[1]).parent/str(pr) if pr else Path(".")
print(os.path.normpath(base/str(cache).format(**values)))
print(os.path.normpath(base/str(runs).format(**values)))
PY
)"
CACHE_DIR_FROM_CONTRACT="${CONTRACT_DIRS_TEXT%%$'\n'*}"
RUN_DIR="${CONTRACT_DIRS_TEXT#*$'\n'}"
CACHE_DIR="${DDD_CHECKPOINT_CACHE_DIR:-$CACHE_DIR_FROM_CONTRACT}"
LOG_DIR="$RUN_DIR/logs"
mkdir -p "$RUN_DIR" "$LOG_DIR" "$CACHE_DIR"
declare -a SCRIPTS=("" "motor/modulos/01_preparar_base_territorial.py" "motor/modulos/02_construir_adyacencias.py" "motor/modulos/03_construir_grafo.py" "motor/modulos/04_generar_semillas.py" "motor/modulos/05_optimizar_distritos.py" "motor/modulos/06_consolidar_distritos.py" "motor/modulos/07_agregar_resultados_electorales.py" "motor/modulos/08_integrar_resultados.py")
for n in $(seq "$FROM" "$TO"); do test -f "${SCRIPTS[$n]}" || { echo "[FATAL] Falta ${SCRIPTS[$n]}" >&2; exit 20; }; done
BASE_OK="$CACHE_DIR/${RUN_NAME}_m03_grafo.json"
if (( FROM > 1 )); then
  if [[ -n "$CHAIN_STATE" ]]; then
    test -f "$CHAIN_STATE" || { echo "[FATAL] Encadenamiento modular requiere DDD_CHAIN_STATE existente." >&2; exit 21; }
    python - "$CHAIN_STATE" "$PARAMS" "$((FROM - 1))" <<'PY'
import json,sys
state=json.load(open(sys.argv[1],encoding="utf-8"))
expected_params=sys.argv[2]
required=int(sys.argv[3])
completed=int(state.get("completed_stage",0))
if state.get("params") != expected_params:
    raise SystemExit(f"CHAIN_STATE pertenece a otro contrato: {state.get('params')} != {expected_params}")
if completed < required:
    raise SystemExit(f"CHAIN_STATE incompleto: M{completed:02d}; se requiere al menos M{required:02d}")
PY
    python motor/herramientas/validar_fuentes_reanudacion.py \
      --params "$PARAMS" \
      --package .ddd-source-package \
      --root-dir .
    if (( FROM >= 4 )); then
      test -f "$BASE_OK" || { echo "[FATAL] M04+ requiere checkpoint M03 materializado en $BASE_OK." >&2; exit 21; }
    fi
  else
    test -n "$RESUME_MANIFEST" && test -f "$RESUME_MANIFEST" || { echo "[FATAL] Reenganche requiere DDD_CHECKPOINT_MANIFEST existente." >&2; exit 21; }
    python - "$RESUME_MANIFEST" <<'PY'
import json,sys
data=json.load(open(sys.argv[1],encoding="utf-8"))
if not data.get("products"): raise SystemExit("PRODUCTOS.json sin productos")
PY
    test -f "$BASE_OK" || { echo "[FATAL] Reenganche requiere checkpoint M03 materializado en $BASE_OK." >&2; exit 21; }
  fi
fi
python - "$RUN_DIR/REENGANCHE.json" "$PARAMS" "$RUN_ID" "$FROM_STAGE" "$TO_STAGE" "$RESUME_MANIFEST" "$CACHE_DIR" <<'PY'
import datetime,json,sys
from pathlib import Path
out,params,run_id,first,last,manifest,cache=map(str,sys.argv[1:])
Path(out).write_text(json.dumps({"schema_version":"1.0","run_id":run_id,"params":params,"from_stage":first,"to_stage":last,"checkpoint_manifest":manifest or None,"checkpoint_cache_dir":cache,"created_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat()},ensure_ascii=False,indent=2),encoding="utf-8")
PY
python motor/herramientas/registrar_ejecucion.py --params "$PARAMS" --phase start --run-id "$RUN_ID"
resolver_perfil_m05(){
  case "${DDD_OPTIMIZATION_ALGORITHM:-}" in
    "Canónico"|canonical) printf '%s|%s\n' canonical 0 ;;
    "GerryChain"|gerrychain_recom) printf '%s|%s\n' gerrychain_recom 1 ;;
    "GerryChain 25"|gerrychain_25) printf '%s|%s\n' gerrychain_recom 25 ;;
    "GerryChain 50"|gerrychain_50) printf '%s|%s\n' gerrychain_recom 50 ;;
    "")
      python - "$PARAMS" <<'PY'
import sys,yaml
from pathlib import Path
cfg=yaml.safe_load(Path(sys.argv[1]).read_text(encoding="utf-8")) or {}
m05=((cfg.get("modulos") or {}).get("modulo_05_optimizar_distritos") or {})
strategy=m05.get("optimization_strategy") or "canonical"
seed_count=((m05.get("gerrychain") or {}).get("seed_count") or 0) if strategy=="gerrychain_recom" else 0
print(f"{strategy}|{seed_count}")
PY
      ;;
    *)
      echo "[FATAL] Estrategia de optimización desconocida: ${DDD_OPTIMIZATION_ALGORITHM}" >&2
      exit 20
      ;;
  esac
}
registrar_optimizacion(){
  local requested="$1" effective="$2" fallback="$3" reason="${4:-}" gerry_rc="${5:-}" candidates="${6:-0}" status="${7:-M05_SUCCESS}" certification="${8:-PENDING_M06}"
  python - "$RUN_DIR/OPTIMIZATION_EXECUTION.json" "$requested" "$effective" "$fallback" "$reason" "$gerry_rc" "$candidates" "$status" "$certification" <<'PY'
import datetime,json,sys
from pathlib import Path
out,requested,effective,fallback,reason,gerry_rc,candidate_count,status,certification=sys.argv[1:]
payload={
    "schema":"ddd.optimization-execution/1.0",
    "requested_algorithm":requested,
    "effective_algorithm":effective or None,
    "fallback":fallback.lower()=="true",
    "fallback_reason":reason or None,
    "gerrychain_exit_code":int(gerry_rc) if gerry_rc else None,
    "candidate_count":int(candidate_count),
    "execution_status":status,
    "certification_status":certification,
    "created_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
}
Path(out).write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
PY
}
ejecutar(){
  local n="$1" script="$2"
  if [[ "$n" == "5" ]]; then
    local profile strategy candidate_count
    profile="$(resolver_perfil_m05)"
    strategy="${profile%%|*}"
    candidate_count="${profile#*|}"
    if [[ "${DDD_OPTIMIZATION_ALGORITHM:-}" == "GerryChain 50" ]]; then
      [[ "${DDD_GERRYCHAIN_ENTRYPOINT:-}" == "gerrychain_50" ]] || {
        echo "[FATAL] GerryChain 50 exige DDD_GERRYCHAIN_ENTRYPOINT=gerrychain_50." >&2
        registrar_optimizacion "GerryChain 50" "" false "gerrychain_50_entrypoint_missing" "43" "$candidate_count" FAILED NOT_CERTIFIED
        exit 43
      }
      [[ "${DDD_REQUIRE_UNIQUE_HASHES:-}" == "true" ]] || {
        echo "[FATAL] GerryChain 50 exige DDD_REQUIRE_UNIQUE_HASHES=true." >&2
        registrar_optimizacion "GerryChain 50" "" false "unique_assignment_hashes_required" "43" "$candidate_count" FAILED NOT_CERTIFIED
        exit 43
      }
      [[ "$candidate_count" == "50" ]] || {
        echo "[FATAL] GerryChain 50 exige exactamente 50 candidatos." >&2
        registrar_optimizacion "GerryChain 50" "" false "candidate_count_not_50" "43" "$candidate_count" FAILED NOT_CERTIFIED
        exit 43
      }
    fi
    echo "===== MÓDULO 5: Estrategia de optimización — $strategy; candidatos=$candidate_count ====="
    case "$strategy" in
      canonical)
        python "$script" --params "$PARAMS" 2>&1 | tee "$LOG_DIR/modulo_${n}.log"
        registrar_optimizacion "${DDD_OPTIMIZATION_ALGORITHM:-Canónico}" "Canónico" false "" "" 0 M05_SUCCESS PENDING_M06
        ;;
      gerrychain_recom)
        local gerry_rc=0 baseline_rc=0 portfolio_rc=0
        seed_args=()
        if [[ "$candidate_count" =~ ^[0-9]+$ ]] && (( candidate_count > 0 )); then
          seed_args=(--seed-count "$candidate_count")
        fi

        # La validez del contrato y de la Formación inicial se comprueba siempre,
        # incluso si el runtime aislado de GerryChain no está disponible.
        initial_args=()
        set +e
        python motor/ddd_core/m05_gerrychain_strategy.py \
          --params "$PARAMS" --run-id "$RUN_ID" --validate-baseline-only "${seed_args[@]}" \
          2>&1 | tee "$LOG_DIR/modulo_${n}_baseline_validation.log"
        baseline_rc=${PIPESTATUS[0]}
        set -e
        if (( baseline_rc != 0 )) && ! grep -q "ENSEMBLE_INFEASIBLE_AT_DECLARED_GRANULARITY" "$LOG_DIR/modulo_${n}_baseline_validation.log"; then
          echo "[INFO] Formación inicial M04 no admisible para GerryChain; se genera semilla M05 canónica reparada." | tee -a "$LOG_DIR/modulo_${n}.log"
          canonical_out="$(python -c 'import sys,yaml; from pathlib import Path; sys.path.insert(0,"."); from ddd_core.m05_gerrychain_strategy import resolve_paths; p=Path(sys.argv[1]).resolve(); print(resolve_paths(yaml.safe_load(p.read_text(encoding="utf-8")) or {}, p, sys.argv[2])["output"])' "$PARAMS" "$RUN_ID")"
          canonical_seed="${canonical_out%.geojson*}_semilla_canonica.geojson.zip"
          set +e
          python "$script" --params "$PARAMS" 2>&1 | tee "$LOG_DIR/modulo_${n}_semilla_canonica.log"
          canonical_rc=${PIPESTATUS[0]}
          set -e
          if (( canonical_rc == 0 )) && [[ -s "$canonical_out" ]]; then
            cp "$canonical_out" "$canonical_seed"
            set +e
            python motor/ddd_core/m05_gerrychain_strategy.py \
              --params "$PARAMS" --run-id "$RUN_ID" --validate-baseline-only "${seed_args[@]}" \
              --initial "$canonical_seed" 2>&1 | tee -a "$LOG_DIR/modulo_${n}_baseline_validation.log"
            baseline_rc=${PIPESTATUS[0]}
            set -e
            if (( baseline_rc == 0 )); then initial_args=(--initial "$canonical_seed"); fi
          else
            echo "[FATAL] El M05 canónico no produjo semilla admisible (rc=$canonical_rc)." | tee -a "$LOG_DIR/modulo_${n}.log"
          fi
        fi
        if (( baseline_rc != 0 )); then
          echo "[FATAL] Contrato o Formación inicial inválidos; no se permite fallback." | tee -a "$LOG_DIR/modulo_${n}.log"
          registrar_optimizacion "${DDD_OPTIMIZATION_ALGORITHM:-GerryChain}" "" false "m04_baseline_validation_failed" "$baseline_rc" "$candidate_count" FAILED NOT_CERTIFIED
          exit 42
        fi

        if [[ -x /opt/ddd-gerrychain/bin/python ]]; then
          set +e
          PYTHONHASHSEED=0 /opt/ddd-gerrychain/bin/python motor/ddd_core/m05_gerrychain_strategy.py \
            --params "$PARAMS" --run-id "$RUN_ID" "${seed_args[@]}" "${initial_args[@]}" 2>&1 | tee -a "$LOG_DIR/modulo_${n}.log"
          gerry_rc=${PIPESTATUS[0]}
          set -e
        else
          gerry_rc=20
          echo "[WARN] Entorno reproducible GerryChain no disponible tras validar baseline." | tee "$LOG_DIR/modulo_${n}.log"
        fi

        if (( gerry_rc == 42 )); then
          echo "[FATAL] GerryChain detectó entrada inválida tras el preflight; no se permite fallback." | tee -a "$LOG_DIR/modulo_${n}.log"
          registrar_optimizacion "${DDD_OPTIMIZATION_ALGORITHM:-GerryChain}" "" false "gerrychain_input_invalid_after_baseline" "$gerry_rc" "$candidate_count" FAILED NOT_CERTIFIED
          exit 42
        fi

        if (( gerry_rc != 0 )); then
          if [[ "${DDD_OPTIMIZATION_ALGORITHM:-}" == "GerryChain 50" ]]; then
            echo "[FATAL] GerryChain 50 no admite fallback; ejecución real fallida (rc=$gerry_rc)." | tee -a "$LOG_DIR/modulo_${n}.log"
            registrar_optimizacion "GerryChain 50" "" false "gerrychain50_runtime_failure" "$gerry_rc" "$candidate_count" FAILED NOT_CERTIFIED
            exit 44
          fi
          echo "[WARN] GerryChain falló después de validar la entrada (rc=$gerry_rc); se ejecuta Canónico como fallback." | tee -a "$LOG_DIR/modulo_${n}.log"
          python - "$RUN_DIR/OPTIMIZATION_FALLBACK.json" "$gerry_rc" "$candidate_count" <<'PY'
import datetime,json,sys
from pathlib import Path
out,rc,candidates=sys.argv[1:]
payload={
    "schema":"ddd.optimization-fallback/1.2",
    "requested_strategy":"gerrychain_recom",
    "requested_candidates":int(candidates),
    "gerrychain_exit_code":int(rc),
    "fallback_strategy":"canonical",
    "reason":"gerrychain_runtime_failure_after_valid_baseline",
    "baseline_validated":True,
    "created_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
}
Path(out).write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
PY
          python "$script" --params "$PARAMS" 2>&1 | tee "$LOG_DIR/modulo_${n}_fallback_canonical.log"
          registrar_optimizacion "${DDD_OPTIMIZATION_ALGORITHM:-GerryChain}" "Canónico" true "gerrychain_runtime_failure_after_valid_baseline" "$gerry_rc" "$candidate_count" M05_SUCCESS PENDING_M06
        else
          if [[ "${DDD_OPTIMIZATION_ALGORITHM:-}" == "GerryChain 50" ]]; then
            set +e
            python -m herramientas.validar_portfolio_gerrychain50 --params "$PARAMS" --run-id "$RUN_ID" 2>&1 | tee "$LOG_DIR/modulo_${n}_portfolio_validation.log"
            portfolio_rc=${PIPESTATUS[0]}
            set -e
            if (( portfolio_rc != 0 )); then
              registrar_optimizacion "GerryChain 50" "" false "gerrychain50_portfolio_invalid" "$portfolio_rc" "$candidate_count" FAILED NOT_CERTIFIED
              echo "[FATAL] GerryChain 50 no produjo 50 candidatos íntegros y con hashes únicos." >&2
              exit 45
            fi
          fi
          registrar_optimizacion "${DDD_OPTIMIZATION_ALGORITHM:-GerryChain}" "${DDD_OPTIMIZATION_ALGORITHM:-GerryChain}" false "" "" "$candidate_count" M05_SUCCESS PENDING_M06
        fi
        ;;
      *)
        echo "[FATAL] Estrategia de optimización desconocida: $strategy" >&2
        exit 20
        ;;
    esac
    return
  fi
  echo "===== MÓDULO $n: $script ====="
  python "$script" --params "$PARAMS" 2>&1 | tee "$LOG_DIR/modulo_${n}.log"
}
write_chain_state(){
  [[ -n "$CHAIN_STATE" ]] || return 0
  mkdir -p "$(dirname "$CHAIN_STATE")"
  python - "$CHAIN_STATE" "$PARAMS" "$RUN_ID" "$TO" "$CACHE_DIR" <<'PY'
import datetime,json,sys
from pathlib import Path
out,params,run_id,completed,cache=sys.argv[1:]
payload={"schema":"ddd.module-chain-state/1.0","params":params,"run_id":run_id,"completed_stage":int(completed),"completed_stage_label":f"M{int(completed):02d}","cache_dir":cache,"updated_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat()}
Path(out).write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
PY
}
if (( FROM <= 3 )); then
  if [[ "$MODO" == "iterativo" && -f "$BASE_OK" ]]; then
    echo "[PREPARACIÓN] Reutilización local M01-M03: checkpoint materializado."
  else
    for n in $(seq "$FROM" "$(( TO < 3 ? TO : 3 ))"); do ejecutar "$n" "${SCRIPTS[$n]}"; done
  fi
fi
if (( TO >= 4 )); then
  if (( FROM <= 4 )); then
    echo "===== PREPARACIÓN INTERNA: unidades declarativas previas a formación de distritos ====="
    python motor/herramientas/preparar_unidades_internas.py --params "$PARAMS" --run-id "$RUN_ID" --job-report "$RUN_DIR/preparacion_unidades_internas.json" 2>&1 | tee "$LOG_DIR/preparacion_unidades_internas.log"
  fi
  for n in $(seq "$(( FROM > 4 ? FROM : 4 ))" "$TO"); do
    ejecutar "$n" "${SCRIPTS[$n]}"
  done
fi
if (( TO < 8 )); then
  echo "[PARCIAL] Tramo $FROM_STAGE → $TO_STAGE terminado; validación pública diferida hasta M08."
  python motor/herramientas/registrar_ejecucion.py --params "$PARAMS" --phase finish --run-id "$RUN_ID"
  write_chain_state
  exit 0
fi
set +e
python motor/herramientas/validar_ejecucion.py --params "$PARAMS" --run-id "$RUN_ID"; VALIDATION_RC=$?
set -e
python motor/herramientas/registrar_ejecucion.py --params "$PARAMS" --phase finish --run-id "$RUN_ID"
if (( VALIDATION_RC == 0 )); then write_chain_state; fi
exit "$VALIDATION_RC"
