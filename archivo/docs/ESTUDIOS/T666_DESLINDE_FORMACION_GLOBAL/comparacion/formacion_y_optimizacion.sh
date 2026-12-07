#!/usr/bin/env bash
# Estudio T-666: formación y optimización de un territorio y sha256[:16] de sus GeoJSON descomprimidos.
# uso: linea_base.sh <raiz_repo> <salida_dir> <territorio>
R=$1; O=$2; t=$3; cd "$R"; mkdir -p "$O"
p=territorios/$t/config/${t}_2026.yaml; c=territorios/$t/.cache/ddd/preparacion/${t}_2026
s=$(date +%s.%N)
PYTHONHASHSEED=0 python modulos/04_generar_semillas.py --params $p > "$O/$t.m04.log" 2>&1; r4=$?
m=$(date +%s.%N)
r5=NA
if [ $r4 = 0 ]; then PYTHONHASHSEED=0 python modulos/05_optimizar_distritos.py --params $p > "$O/$t.m05.log" 2>&1; r5=$?; fi
e=$(date +%s.%N)
h4=$( [ -f $c/${t}_2026_m04_semillas.geojson.zip ] && [ $r4 = 0 ] && unzip -p $c/${t}_2026_m04_semillas.geojson.zip | sha256sum | cut -c1-16)
h5=$( [ "$r5" = 0 ] && unzip -p $c/${t}_2026_m05_distritos_optimizados.geojson.zip | sha256sum | cut -c1-16)
hard=$(grep -o "hard=[0-9]*" "$O/$t.m05.log" 2>/dev/null | tail -1)
echo "$t r4=$r4 r5=$r5 h4=$h4 h5=$h5 $hard t4=$(echo "$m-$s"|bc) t5=$(echo "$e-$m"|bc)" >> "$O/resumen.txt"
