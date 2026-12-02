#!/usr/bin/env bash
# Estudio T-666, montaje C (estilo T-521a): M01-M05 con el contrato _2026, el seccionado nacional sin normalizar y el CSV 65034 normalizado.
# uso: correr.sh <arbol> <salida> <territorio> : M01-M05 con el contrato _2026 y el montaje de T-521a
W=$1; O=$2; t=$3; cd "$W"; mkdir -p "$O"
p=territorios/$t/config/${t}_2026.yaml; c=territorios/$t/.cache/ddd/preparacion/${t}_2026
r=0
for m in 01_preparar_base_territorial 02_construir_adyacencias 03_construir_grafo; do
  PYTHONHASHSEED=0 python modulos/$m.py --params $p >> "$O/$t.pre.log" 2>&1 || { r=$m; break; }
done
if [ "$r" != 0 ]; then echo "$t falla=$r" >> "$O/resumen.txt"; exit 0; fi
s=$(date +%s.%N); PYTHONHASHSEED=0 python modulos/04_generar_semillas.py --params $p > "$O/$t.m04.log" 2>&1; r4=$?; m=$(date +%s.%N)
r5=NA; [ $r4 = 0 ] && { PYTHONHASHSEED=0 python modulos/05_optimizar_distritos.py --params $p > "$O/$t.m05.log" 2>&1; r5=$?; }
h4=$([ $r4 = 0 ] && unzip -p $c/${t}_2026_m04_semillas.geojson.zip | sha256sum | cut -c1-16)
h5=$([ "$r5" = 0 ] && unzip -p $c/${t}_2026_m05_distritos_optimizados.geojson.zip | sha256sum | cut -c1-16)
echo "$t r4=$r4 r5=$r5 h4=$h4 h5=$h5 t4=$(echo "$m-$s"|bc)" >> "$O/resumen.txt"
