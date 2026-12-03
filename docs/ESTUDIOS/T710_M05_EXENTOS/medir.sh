#!/usr/bin/env bash
# uso: medir.sh t1 t2 ...  -> CSV territorio,m05_base,m05_rama,igual
set -u
R=/home/user/DiputadodeDistrito; B=/tmp/claude-0/base
export PYTHONHASHSEED=0
for t in "$@"; do
  cd $R
  python /tmp/claude-0/s/entradas2026.py $t > /tmp/claude-0/ent_$t.log 2>&1 || { echo "$t,FALLO_ENTRADAS,,"; continue; }
  C=territorios/$t/.cache/ddd/preparacion/${t}_2026
  P=territorios/$t/config/${t}_2026.yaml
  python modulos/04_generar_semillas.py --params $P > /tmp/claude-0/m04_$t.log 2>&1 || { echo "$t,FALLO_M04,,"; continue; }
  rm -rf "${B:?}/$C"; mkdir -p $B/$C; cp $C/*_m0[1234]_* $B/$C/
  python modulos/05_optimizar_distritos.py --params $P > /tmp/claude-0/m05r_$t.log 2>&1 || { echo "$t,,FALLO_M05_RAMA,"; continue; }
  hr=$(unzip -p $C/${t}_2026_m05_distritos_optimizados.geojson.zip | sha256sum | cut -c1-16)
  (cd $B && python modulos/05_optimizar_distritos.py --params $P > /tmp/claude-0/m05b_$t.log 2>&1) || { echo "$t,FALLO_M05_BASE,$hr,"; continue; }
  hb=$(unzip -p $B/$C/${t}_2026_m05_distritos_optimizados.geojson.zip | sha256sum | cut -c1-16)
  echo "$t,$hb,$hr,$([ $hb = $hr ] && echo si || echo NO)"
done
