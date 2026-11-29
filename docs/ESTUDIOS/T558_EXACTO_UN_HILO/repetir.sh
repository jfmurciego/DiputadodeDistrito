#!/usr/bin/env bash
# PROYECTO: Diputado de Distrito
# COMPONENTE: estudio T-558 (exacto de Deslinde con un solo hilo) — guion de la repetición
# VERSIÓN: 1.2.0
# NOMBRE DE VERSIÓN: Repetición con un hilo
# FECHA: 2026-11-28
# ESTADO: estudio (no cambia el motor en main ni lanza nada)
# CAMBIOS: 1.2.0 — T558_TOPE: corta cada competición a los N s (por defecto 600; rc=124). 1.1.0 — T558_PARCHE=ninguno (referencia con 4 hilos). 1.0.0 — fichero nuevo (adapta el de T-519).
# MOTIVO: D-219 (T-558): medir si HILOS = 1 en exacto.py hace que el exacto se repita, y qué cuesta.
# ANTERIOR: 1.1.0
# USO (desde la raíz del repositorio):  bash docs/ESTUDIOS/T558_EXACTO_UN_HILO/repetir.sh [territorios…]
#   Sin argumentos: nac20 nac12 nac15 nac43 nac41 (las 20 ejecuciones de T-519).
#   T558_PARCHE: parche del motor que se prueba (por defecto hilos1.patch); se aplica a las dos copias del
#     repositorio al empezar y se deshace al acabar (exacto.py queda como estaba).
#     Con T558_PARCHE=ninguno mide el motor tal cual (4 hilos), para comparar.
#   T558_CONDS: condiciones (por defecto "a1 a2 c b"; para la ampliación, "a1 c").
#   T558_TOPE: segundos máximos por competición (por defecto 600, 10 min); 0 = sin tope.
#   T558_DIR: carpeta de trabajo (por defecto /tmp/t558). Reutiliza el entorno y las entradas de T-519 ($T519_DIR).
# Condiciones como en T-519: a1 y a2 a la vez (cada una en su copia), c con tres copias de carga.py, b con taskset -c 0.
set -uo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
RAIZ="$(cd "$AQUI/../../.." && pwd)"
E519="$RAIZ/docs/ESTUDIOS/T519_REPETICION_EXACTO"
V="${T519_DIR:-/tmp/t519}"
W="${T558_DIR:-/tmp/t558}"
PARCHE="${T558_PARCHE:-$AQUI/hilos1.patch}"
CONDS="${T558_CONDS:-a1 a2 c b}"
PY="$V/venv/bin/python"
TOPE="${T558_TOPE:-600}"
TS=("$@"); [ ${#TS[@]} -gt 0 ] || TS=(nac20 nac12 nac15 nac43 nac41)
mkdir -p "$W/logs" "$W/runs"
cd "$RAIZ"
[ -x "$PY" ] || { echo "falta el entorno de T-519 ($PY): ejecuta antes T519_REPETICION_EXACTO/repetir.sh"; exit 1; }
for t in "${TS[@]}"; do  # entradas (las de T-519 si ya están)
  ls "$V/bateria/entradas/$t/"*_m03_grafo.json >/dev/null 2>&1 || DDD_ESPEJO_DIR="$V/espejo" PYTHONHASHSEED=0 \
    "$PY" herramientas/bateria_motor.py entradas "$t" --desde-fuente --seccionado shapefile --out "$V/bateria" \
    > "$W/logs/entradas_$t.log" 2>&1 || echo "entradas $t: rc=$?"
done
[ -d "$W/wt2" ] || git worktree add --detach "$W/wt2" HEAD >/dev/null 2>&1
deshacer() { for a in "$RAIZ" "$W/wt2"; do git -C "$a" checkout -q -- paquetes/deslinde/src/deslinde/exacto.py; done; }
trap deshacer EXIT
deshacer
[ "$PARCHE" = ninguno ] || for a in "$RAIZ" "$W/wt2"; do git -C "$a" apply "$PARCHE" || { echo "no aplica $PARCHE en $a"; exit 1; }; done

una() {  # una <árbol> <territorio> <condición> [prefijo de orden…]
  local arbol="$1" t="$2" cond="$3"; shift 3
  local d="$W/runs/${t}_$cond" ini fin rc
  rm -rf "$d"; mkdir -p "$d"; ln -s "$V/bateria/entradas" "$d/entradas"
  ini=$(date +%s)
  (cd "$arbol" && timeout "$TOPE" env PYTHONHASHSEED=0 "$@" "$PY" -m ddd_motor2.competir --out "$d" "$t") > "$W/logs/${t}_$cond.log" 2>&1
  rc=$?; fin=$(date +%s)
  echo "{\"reloj_s\": $((fin - ini)), \"rc\": $rc, \"nucleos\": \"$(nproc)\"}" > "$d/reloj.json"
  echo "$(date +%H:%M:%S) $t $cond rc=$rc $((fin - ini)) s"
}
tiene() { case " $CONDS " in *" $1 "*) return 0;; esac; return 1; }

for t in "${TS[@]}"; do
  if tiene a2; then una "$RAIZ" "$t" a1 & una "$W/wt2" "$t" a2 & wait; elif tiene a1; then una "$RAIZ" "$t" a1; fi
  if tiene c; then
    cargas=(); for i in 1 2 3; do "$PY" "$E519/carga.py" & cargas+=($!); done
    una "$RAIZ" "$t" c
    kill "${cargas[@]}" 2>/dev/null; wait 2>/dev/null
  fi
  tiene b && una "$RAIZ" "$t" b taskset -c 0
  "$PY" "$E519/tabla.py" "$W/runs" "$W"
done
