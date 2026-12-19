#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sha256sum -c MANIFEST_PARTES.sha256
cat seccionado_2025.zip.part00 seccionado_2025.zip.part01 seccionado_2025.zip.part02 > ../seccionado_2025.zip
cat 65034.csv.zip.part00 65034.csv.zip.part01 65034.csv.zip.part02 65034.csv.zip.part03 > ../65034.csv.zip
# M-A1-09: la huella de cada ZIP completo es la de ../MANIFEST.sha256 (único origen); aquí no se copia (rutas relativas a motor/).
cd ../..
lineas="$(grep -E '^[0-9a-f]{64}  inputs/(seccionado_2025|65034)\.(csv\.)?zip$' inputs/MANIFEST.sha256 || true)"
if [ "$(printf '%s\n' "$lineas" | grep -c .)" -ne 2 ]; then
  echo 'inputs/MANIFEST.sha256 debe declarar inputs/seccionado_2025.zip e inputs/65034.csv.zip' >&2
  exit 1
fi
printf '%s\n' "$lineas" | sha256sum -c -
echo 'Fuentes reconstruidas y verificadas.'
