#!/usr/bin/env bash
# T-666c (no es código del motor): compara byte a byte el GeoJSON de M01 (descomprimido) y el JSONL de M02 de dos árboles
# con las mismas entradas montadas (entradas2026.py): uno con M01 7.2.0 / M02 7.4.0 (main) y otro con la rama.
# uso: comparar_m01_m02.sh <árbol viejo> <árbol nuevo> <territorio>...   Imprime: territorio,m01_igual,m02_igual
V=$1; N=$2; shift 2
ruta() { (cd "$1" && python -c "import sys;sys.path.insert(0,'.');from ddd_core.config import load_params_yaml,module_cfg;c=load_params_yaml('$2');print(module_cfg(c,'modulo_01_preparar_base_territorial','step1_build_sections')['out_geojson']);print(module_cfg(c,'modulo_02_construir_adyacencias','step2_export_edges')['out_edges_jsonl'])"); }
echo "territorio,m01_igual,m02_igual"
for t in "$@"; do
  case $t in nac*) y=2026;; *) y=2025;; esac
  p=territorios/$t/config/${t}_$y.yaml
  mapfile -t rv < <(ruta "$V" "$p"); mapfile -t rn < <(ruta "$N" "$p")
  if ! (cd "$V" && test -f "${rv[0]}") || ! (cd "$N" && test -f "${rn[0]}"); then echo "$t,sin_entradas,sin_entradas"; continue; fi
  a=$(cd "$V" && unzip -p "${rv[0]}" | sha256sum); b=$(cd "$N" && unzip -p "${rn[0]}" | sha256sum)
  c=$(cd "$V" && sha256sum < "${rv[1]}"); d=$(cd "$N" && sha256sum < "${rn[1]}")
  echo "$t,$([ "$a" = "$b" ] && echo si || echo no),$([ "$c" = "$d" ] && echo si || echo no)"
done
