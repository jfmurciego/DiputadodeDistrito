#!/usr/bin/env bash
# T-747h: baja las 5 fuentes oficiales, comprueba su sha256 y las deja en releases fuente-<organismo>-<id>.
# Lo ejecuta el Operador o el Mac del propietario (la nube no puede crear releases). Uso: bash SUBIR_RELEASES.sh [REPO]
set -euo pipefail
REPO="${1:-jfmurciego/diputadodedistrito}"; T="$(mktemp -d)"; cd "$T"
get() { curl -sSL -m 180 -o "$1" "$2"; echo "$3  $1" | sha256sum -c -; }
get euskadi_P24_c.zip "https://hauteskundeak.euskadi.eus/contenidos/informacion/w_em_descargas/es_def/adjuntos/csv/P24_c.zip" cd42f70f7a177e620f9897a32c6e6b591c4f60e35931494be9fe2873c66190a9
get navarra_escrutinio_parlamento_mesas_2023.csv "https://datosabiertos.navarra.es/dataset/be88dde7-330c-4b86-aa5c-480514608cbd/resource/56b7ce53-4881-475a-8c79-82da43cb01ed/download/escrutinio_parlamento_mesas_2023.csv" e2ac72bdb83f0fb9b026bf5bf44f9060f1be27921d3e5e6a641f524e33dd6fa2
get resultados-elecciones-autonomicas-1-2023.csv "https://dadesobertes.gva.es/dataset/dfbe99da-62d8-4be9-86bd-4ac965abfe03/resource/60f818a5-9ae2-483a-ad31-f61b8d016513/download/resultados-elecciones-autonomicas-1-2023.csv" 3a457408c7d9f01048e066ead0c76177d413cc4ae01281e68982c2f6707a486d
get cantabria_DatEscrut_Def_Auto_2023.xls "https://www.cantabria.es/documents/16323/31095795/DatEscrut_Def_Auto_2023_Cantabria.xls/1d402f4a-a879-9e12-13c5-f297fe0b0fc8" bf9a7c1453babecde900688fdf7ffceeb66231da4fb00b8ace94b5c85670b6fb
curl -sSL -m 180 -H "Accept: application/json" -o ibestat.json "https://ibestat.es/edatos/apis/statistical-resources/v1.0/datasets/IBESTAT/000199A_000081/1.0?fields=%2Bdata"
R="$(git -C "$OLDPWD" rev-parse --show-toplevel)"
python3 -c "import sys; sys.path.insert(0,'$R/motor/herramientas'); import adaptador_oficial_autonomicas as A; print(A.escribir_canonico_baleares('ibestat.json','ibestat_baleares_autonomicas_2023_canonico.csv'))" | grep -qx 0de643eb2d403fec1e69253f699aa3d07d6a9eca2a2e9bed969aef142df73aaf
pip install -q xlrd >/dev/null 2>&1 || true
python3 -c "import sys; sys.path.insert(0,'$R/motor/herramientas'); import adaptador_oficial_autonomicas as A, pathlib; A.volcar_cantabria(pathlib.Path('cantabria_DatEscrut_Def_Auto_2023.xls'), pathlib.Path('.'))"
echo "1332ca7e3d997656ac5c86e63c06f00eb42a2523151f7e7538ecfac26ba331d0  cantabria_mesas.csv
71563b270995eea965ee2ad8e66a973839f4cf97453572216d508c82aa46bf46  cantabria_municipios.csv" | sha256sum -c -
sub() { local tag="$1"; shift; gh release view "$tag" -R "$REPO" >/dev/null 2>&1 || gh release create "$tag" -R "$REPO" --title "$tag" --notes "Fuente oficial por mesa/sección (T-747h). Origen y sha256 en motor/orchestracion/fuentes_r2.json."; gh release upload "$tag" "$@" -R "$REPO" --clobber; }
sub fuente-hauteskundeak-euskadi-202404 euskadi_P24_c.zip
sub fuente-navarra-datos-abiertos-202305 navarra_escrutinio_parlamento_mesas_2023.csv
sub fuente-gva-datos-abiertos-202305 resultados-elecciones-autonomicas-1-2023.csv
sub fuente-cantabria-es-202305 cantabria_DatEscrut_Def_Auto_2023.xls cantabria_mesas.csv cantabria_municipios.csv
sub fuente-ibestat-202305 ibestat_baleares_autonomicas_2023_canonico.csv
