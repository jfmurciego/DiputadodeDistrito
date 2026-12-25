#!/usr/bin/env bash
# Baja de Infoelectoral (Interior) los ZIP por mesa de las 10 generales de 1977 a 2008, comprueba que cada uno trae los ficheros 03, 09 y 10
# y que el adaptador los lee (adaptador_infoelectoral_generales.py), y los deja en releases `fuente-infoelectoral-02AAAAMM`, como la de 2023.
# Lo ejecuta el Mac del propietario (Interior rechaza runners y la nube). Desde la raíz del repositorio: bash datos/fuentes/infoelectoral_generales_historico/SUBIR_RELEASES.sh [REPO]
# Si curl recibe 403, Interior no admite la bajada por script: baja tú los ZIP en el navegador desde
# https://infoelectoral.interior.gob.es/estaticos/docxl/apliextr/02AAAAMM_MESA.zip, déjalos en una carpeta y pásala como segundo argumento:
#   bash datos/fuentes/infoelectoral_generales_historico/SUBIR_RELEASES.sh jfmurciego/diputadodedistrito ~/Downloads
# Un ZIP que ya esté en esa carpeta no se vuelve a bajar.
# Si una convocatoria no está publicada por mesa, no se rompe: se anota «FALTA» y se sigue con las demás.
# Las huellas viven en datos/fuentes/infoelectoral_generales_historico/SHA256SUMS (versionado, formato sha256sum): una ya anotada manda (si la descarga no coincide, no se
# sube); la primera bajada de un ZIP añade su línea al final y esa línea se versiona en una PR (no viaja por el chat). El adaptador exige siempre el sha256 (--sha256).
set -uo pipefail
REPO="${1:-jfmurciego/diputadodedistrito}"; LOCAL="${2:-}"
R="$(git rev-parse --show-toplevel)"; export PATH="$HOME/.local/bin:$PATH"
T="$(mktemp -d)"; OUT="$R/datos/fuentes/infoelectoral_generales_historico/SHA256SUMS"; touch "$OUT"; ok=0; falta=""; nuevas=""
BASE="https://infoelectoral.interior.gob.es/estaticos/docxl/apliextr"
for AM in 1977:06 1979:03 1982:10 1986:06 1989:10 1993:06 1996:03 2000:03 2004:03 2008:03; do
  A="${AM%%:*}"; M="${AM##*:}"; N="02${A}${M}_MESA.zip"; TAG="fuente-infoelectoral-02${A}${M}"
  echo "== $A-$M ($N)"
  if [ -n "$LOCAL" ] && [ -f "$LOCAL/$N" ]; then cp "$LOCAL/$N" "$T/$N"; echo "usando $LOCAL/$N"
  elif ! curl -fsSL -m 600 -o "$T/$N" "$BASE/$N"; then echo "FALTA: no se pudo bajar $N"; falta="$falta $A-$M"; continue; fi
  if ! python3 -I -c "import sys,zipfile; z=zipfile.ZipFile(sys.argv[1]); n=set(z.namelist()); m=sys.argv[2][2:4]+sys.argv[3]; assert z.testzip() is None and all(f'{t}02{m}.DAT' in n for t in ('03','09','10')), n" "$T/$N" "$A" "$M"; then echo "FALTA: $N no es un ZIP por mesa válido"; falta="$falta $A-$M"; continue; fi
  H="$(shasum -a 256 "$T/$N" | cut -d' ' -f1)"; V="$(awk -v n="$N" '$2==n {print $1}' "$OUT")"
  if [ -n "$V" ] && [ "$V" != "$H" ]; then echo "FALTA: $N no coincide con SHA256SUMS ($V frente a $H): no se sube"; falta="$falta $A-$M"; continue; fi
  if [ -z "$V" ]; then echo "$H  $N" >> "$OUT"; nuevas="$nuevas $A-$M"; fi
  echo "$H  $N"
  if ! python3 "$R/motor/herramientas/adaptador_infoelectoral_generales.py" --zip "$T/$N" --anio "$A" --mes "$M" --salida "$T/out_$A$M" --sha256 "$H" --sumas "$OUT" | tail -1; then echo "FALTA: el adaptador no lee $N (formato distinto): se sube igual para estudiarlo"; fi
  gh release view "$TAG" -R "$REPO" >/dev/null 2>&1 || gh release create "$TAG" -R "$REPO" --title "$TAG" --notes "Fuente oficial Infoelectoral (Interior), generales $A-$M por mesa. sha256 $H. Origen: $BASE/$N"
  gh release upload "$TAG" "$T/$N" -R "$REPO" --clobber && ok=$((ok+1))
done
echo "Subidas: $ok de 10. Sin publicar por mesa:${falta:- ninguna}. Huellas nuevas:${nuevas:- ninguna}: versiona $OUT en una PR (git add y commit); no hace falta pasarlas por el chat."
