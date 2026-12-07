#!/usr/bin/env bash
# T-710: huella M05 de la base y de la rama con las mismas entradas (M04 una vez).
# Uso, desde la raíz del repositorio de la rama:
#   archivo/docs/ESTUDIOS/T710_M05_EXENTOS/medir.sh CONTRATO SECCIONADO BASE SALIDA TERRITORIO...
#   CONTRATO 2026|2025, SECCIONADO shapefile|ogc (ver entradas.py), BASE = git worktree de la base
#   (git worktree add BASE 2af7afab), SALIDA = carpeta de trabajo de la batería.
# Escribe por territorio: territorio,m05_base,m05_rama,igual (sha256 del GeoJSON M05 descomprimido, 16 caracteres).
set -u
CONTRATO=$1; SECC=$2; B=$(cd "$3" && pwd); SALIDA=$4; shift 4
R=$(git rev-parse --show-toplevel)
export PYTHONHASHSEED=0
for t in "$@"; do
  cd "$R"
  python archivo/docs/ESTUDIOS/T710_M05_EXENTOS/entradas.py --contrato "$CONTRATO" --seccionado "$SECC" --salida "$SALIDA" "$t" \
    > "$SALIDA/ent_$t.log" 2>&1 || { echo "$t,FALLO_ENTRADAS,,"; continue; }
  C=territorios/$t/.cache/ddd/preparacion/${t}_$CONTRATO
  P=territorios/$t/config/${t}_$CONTRATO.yaml
  python modulos/04_generar_semillas.py --params "$P" > "$SALIDA/m04_$t.log" 2>&1 || { echo "$t,FALLO_M04,,"; continue; }
  rm -rf "${B:?}/$C"; mkdir -p "$B/$C"; cp "$C"/*_m0[1234]_* "$B/$C/"
  python modulos/05_optimizar_distritos.py --params "$P" > "$SALIDA/m05r_$t.log" 2>&1 || { echo "$t,,FALLO_M05_RAMA,"; continue; }
  hr=$(unzip -p "$C/${t}_${CONTRATO}_m05_distritos_optimizados.geojson.zip" | sha256sum | cut -c1-16)
  (cd "$B" && python modulos/05_optimizar_distritos.py --params "$P" > "$SALIDA/m05b_$t.log" 2>&1) || { echo "$t,FALLO_M05_BASE,$hr,"; continue; }
  hb=$(unzip -p "$B/$C/${t}_${CONTRATO}_m05_distritos_optimizados.geojson.zip" | sha256sum | cut -c1-16)
  echo "$t,$hb,$hr,$([ "$hb" = "$hr" ] && echo si || echo NO)"
done
