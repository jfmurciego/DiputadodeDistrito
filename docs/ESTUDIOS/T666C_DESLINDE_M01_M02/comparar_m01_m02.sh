#!/usr/bin/env bash
# T-666c (no es código del motor): M01/M02 de la rama frente a M01 7.2.0 / M02 7.4.0 sobre las mismas entradas ya montadas.
# uso: comparar_m01_m02.sh <árbol de la rama ya medido> <territorio>...  Imprime: territorio,m01_igual,m02_igual
# Compara el GeoJSON descomprimido de M01 y el JSONL de M02 byte a byte; deja en la caché la salida de 7.2.0/7.4.0
# (idéntica si la comparación da «si»).
F=$(cd "$(dirname "$0")/../../../tests/fixtures/t666c" && pwd); W=$1; shift; cd "$W"; export PYTHONHASHSEED=0
echo "territorio,m01_igual,m02_igual"
for t in "$@"; do
  case $t in nac*) y=2026;; *) y=2025;; esac
  p=territorios/$t/config/${t}_$y.yaml
  m1=$(python -c "import sys;sys.path.insert(0,'.');from ddd_core.config import load_params_yaml,module_cfg;c=load_params_yaml('$p');print(module_cfg(c,'modulo_01_preparar_base_territorial','step1_build_sections')['out_geojson'])")
  m2=$(python -c "import sys;sys.path.insert(0,'.');from ddd_core.config import load_params_yaml,module_cfg;c=load_params_yaml('$p');print(module_cfg(c,'modulo_02_construir_adyacencias','step2_export_edges')['out_edges_jsonl'])")
  h1=$(unzip -p "$m1" | sha256sum); h2=$(sha256sum < "$m2")
  cp $F/01_preparar_base_territorial_v7.2.0.py modulos/_m01_v720.py; cp $F/02_construir_adyacencias_v7.4.0.py modulos/_m02_v740.py
  python modulos/_m01_v720.py --params $p >/dev/null 2>&1 && python modulos/_m02_v740.py --params $p >/dev/null 2>&1 || { echo "$t,error,error"; continue; }
  v1=$(unzip -p "$m1" | sha256sum); v2=$(sha256sum < "$m2")
  echo "$t,$([ "$h1" = "$v1" ] && echo si || echo no),$([ "$h2" = "$v2" ] && echo si || echo no)"
done
rm -f modulos/_m01_v720.py modulos/_m02_v740.py
