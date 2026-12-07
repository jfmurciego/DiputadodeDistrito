#!/bin/sh
# PROYECTO: Diputado de Distrito
# VERSIÓN: 1.0.1
# FECHA: 2026-12-06
# ESTADO: candidato
# ANTERIOR: legacy/espejo_padron29005_mac_t599_v1.0.0_20261206.sh
# CAMBIOS: 1.0.1: huella fijada = la nueva tabla del INE (82ec11d6…, 28.262.006 B; D-198); la de T-364 (8d568dbb…) queda como histórica en el índice. 1.0.0: fichero nuevo (T-599, PR2d). Espejo en un release de la tabla 29005 del INE (padrón municipal, `29005.csv`), que la tabla de población de las generales por época
#   (poblacion_seccion_historica.py --oficial) necesita y que los runners no pueden bajar del INE (no envía el certificado intermedio de la FNMT; nunca se desactiva la verificación TLS).
#   Mismo patrón que T-691 (docs/ESTUDIOS/T691_ESPEJO_CENSO2011/espejo_mac.sh), con una sola pieza. El espejo único de T-711 salta las tablas csv_bdsc, por eso este guion aparte.
# MOTIVO: P76 (herramientas/subir_fuentes_r2.py 1.2.0) toma `29005.csv` del release `fuente-ine-padron-29005` y lo sube a R2 si su huella es la del índice (orchestracion/fuentes_r2.json; D-198).
# QUÉ HACE: baja la tabla DOS veces y compara; si difieren, CONSERVA las dos y escribe un diagnóstico (no se normaliza nada). Compara sha256 y bytes con el índice (los valores de abajo son
#   los del índice; un test lo comprueba). Sube al release `fuente-ine-padron-29005` sin sobrescribir y deja MANIFIESTO.json.
#   La tabla 29005 es dinámica (el INE puede actualizarla): si hoy su huella no es la del índice (medida el 16-11), el guion PARA con el diagnóstico y no sube nada;
#   pega el bloque en el chat y el Planificador decide si se cambia la huella del índice (D-198, nunca a mano).
# USO (zsh del Mac; con la frase del propietario que autoriza crear el release y subir):
#   pbpaste > f.sh          (tras copiar el contenido de este fichero)
#   zsh f.sh --solo-bajar   (prueba: baja, compara y valida; no toca el release)
#   zsh f.sh                (baja, valida y sube)
# Solo necesita curl, shasum y gh (en ~/.local/bin, con sesión y permiso de escritura; con --solo-bajar no hace falta gh). Trabajo en ~/ddd-espejo-padron29005 (se puede borrar al terminar).
# Se puede repetir sin estropear nada: lo que ya está en el release se salta (si su huella no es la del índice, para); nunca sobrescribe.
# Pega en el chat el bloque entre «RESUMEN PARA PEGAR EN EL CHAT» y «FIN».

PATH="$HOME/.local/bin:$PATH"
export PATH
LC_ALL=C
export LC_ALL
REPO="jfmurciego/DiputadodeDistrito"
TAG="fuente-ine-padron-29005"
UA="DiputadoDeDistrito/2.1 (+espejo INE)"
TRABAJO="$HOME/ddd-espejo-padron29005"
NOMBRE="29005.csv"
ASSET="29005.csv"
URL="https://www.ine.es/jaxiT3/files/t/es/csv_bdsc/29005.csv"
ESP_SHA="82ec11d6a428cd6605e57f4e3580e5b2940edce6a2317d11fd1f78538382dd3a"
ESP_BYTES="28262006"

fallo() { echo "ERROR: $1" >&2; exit 1; }
sha() { shasum -a 256 "$1" | cut -d' ' -f1; }
tam() { wc -c < "$1" | tr -d ' '; }
es_html() { head -c 200 "$1" | tr 'A-Z' 'a-z' | grep -Eq 'doctype|<html'; }
bajar_url() {
  i=1
  while [ "$i" -le 6 ]; do
    curl -fsS --max-time "$3" -A "$UA" -o "$2" "$1" < /dev/null && return 0
    echo "  intento $i de 6 fallido; espero $((i * 10)) s" >&2
    sleep $((i * 10))
    i=$((i + 1))
  done
  return 1
}
subir() {
  # el token va por la entrada estándar (`-H @-`): ni en los argumentos de curl ni en `ps`; sin salto de línea final
  printf 'Authorization: Bearer %s' "$(gh auth token)" | curl -fsS -X POST -H @- -H "Accept: application/vnd.github+json" -H "Content-Type: $3" \
    --data-binary @"$1" "https://uploads.github.com/repos/$REPO/releases/$REL/assets?name=$2" > /dev/null || fallo "no pude subir $2 (repetir el guion lo completa)"
  echo "subido $2"
}
# diagnóstico corto, sin datos personales: huellas, bytes, primer byte distinto y primeros 16 bytes
diagnostico() {
  d_f="$TRABAJO/nuevo/diagnostico_$1.txt"
  {
    echo "DIAGNOSTICO $1 pieza=$NOMBRE"
    echo "  indice: sha256=$ESP_SHA bytes=$ESP_BYTES"
    echo "  descarga1: sha256=$2 bytes=$(tam "$4")  primeros16=$(head -c 16 "$4" | od -An -tx1 | tr -d ' \n')"
    if [ -n "$5" ]; then
      echo "  descarga2: sha256=$3 bytes=$(tam "$5")  primeros16=$(head -c 16 "$5" | od -An -tx1 | tr -d ' \n')"
      echo "  primer byte distinto: $(cmp "$4" "$5" 2>&1 | head -1)"
    fi
  } > "$d_f"
  cat "$d_f"
  echo "(diagnóstico guardado en $d_f; los ficheros quedan en $TRABAJO/nuevo: NO los borres y pega este bloque en el chat)"
}

# ---- argumentos
SOLO=0
while [ $# -gt 0 ]; do
  case "$1" in
    --solo-bajar) SOLO=1 ;;
    *) fallo "argumento desconocido: $1 (vale --solo-bajar)" ;;
  esac
  shift
done

# ---- comprobaciones
command -v curl > /dev/null 2>&1 || fallo "no encuentro curl"
command -v shasum > /dev/null 2>&1 || fallo "no encuentro shasum"
mkdir -p "$TRABAJO/nuevo" || fallo "no puedo crear $TRABAJO"
cd "$TRABAJO" || fallo "no puedo entrar en $TRABAJO"
: > existentes.txt
rm -f publicado.json
REL=""
if [ "$SOLO" = "0" ]; then
  command -v gh > /dev/null 2>&1 || fallo "no encuentro gh (esperado en ~/.local/bin)"
  gh auth status > /dev/null 2>&1 || fallo "gh no tiene sesión: ejecuta 'gh auth login'"
  PUSH="$(gh api "repos/$REPO" --jq '.permissions.push' 2> /dev/null)"
  [ "$PUSH" = "true" ] || fallo "gh no tiene permiso de escritura en $REPO (permissions.push=$PUSH)"
  REL="$(gh api "repos/$REPO/releases/tags/$TAG" --jq '.id' 2> /dev/null)" || REL=""   # ante un 404 gh escribe el JSON del error en stdout: solo vale un id numérico
  expr "$REL" : '^[0-9][0-9]*$' > /dev/null || REL=""
  if [ -z "$REL" ]; then
    echo "Creando el release $TAG"
    REL="$(gh api -X POST "repos/$REPO/releases" -f tag_name="$TAG" -f name="$TAG" -f target_commitish=main \
      -f body="Espejo de la tabla 29005 del INE (padron municipal); huella en orchestracion/fuentes_r2.json (T-599)." --jq '.id')" || REL=""
    expr "$REL" : '^[0-9][0-9]*$' > /dev/null || fallo "no pude crear el release $TAG (gh no devolvió un id numérico); no se sube nada"
  fi
  gh api "repos/$REPO/releases/$REL" --jq '.assets[] | (.name + " " + (.id|tostring) + " " + (.size|tostring) + " " + (.digest // "-"))' > existentes.txt \
    || fallo "no pude leer los assets del release $TAG; no sigo con una lista vacía (repetir el guion)"
  if grep -q '^MANIFIESTO.json ' existentes.txt; then
    gh api -H "Accept: application/octet-stream" "repos/$REPO/releases/assets/$(grep '^MANIFIESTO.json ' existentes.txt | cut -d' ' -f2)" > publicado.json || fallo "no pude leer MANIFIESTO.json del release"
  fi
fi

: > resumen.txt
PENDIENTE=0
F="nuevo/$ASSET"
if grep -q "^$ASSET " existentes.txt; then
  linea="$(grep "^$ASSET " existentes.txt)"
  dig="$(echo "$linea" | cut -d' ' -f4)"
  dig="${dig#sha256:}"
  if [ "$dig" = "-" ] || [ -z "$dig" ]; then
    gh api -H "Accept: application/octet-stream" "repos/$REPO/releases/assets/$(echo "$linea" | cut -d' ' -f2)" > nuevo/_comprobar || fallo "no pude leer $ASSET del release"
    dig="$(sha nuevo/_comprobar)"
    rm -f nuevo/_comprobar
  fi
  [ "$dig" = "$ESP_SHA" ] && [ "$(echo "$linea" | cut -d' ' -f3)" = "$ESP_BYTES" ] \
    || fallo "ASSET_DISTINTO_DEL_INDICE $ASSET: el release tiene sha256=$dig, el índice $ESP_SHA; no se toca nada"
  echo "$NOMBRE ya estaba en el release"
  echo "$NOMBRE $ASSET $ESP_SHA $ESP_BYTES en_release" >> resumen.txt
else
  bajar_url "$URL" "$F" 1800 || fallo "$NOMBRE: no se pudo bajar del INE"
  bajar_url "$URL" "$F.2" 1800 || fallo "$NOMBRE: no se pudo bajar del INE (2.ª vez)"
  a="$(sha "$F")"
  b="$(sha "$F.2")"
  if [ "$a" != "$b" ]; then
    diagnostico NO_DETERMINISTA "$a" "$b" "$F" "$F.2"
    fallo "NO_DETERMINISTA $NOMBRE: dos peticiones seguidas dan bytes distintos; no se sube nada (no se ha normalizado nada)"
  fi
  if es_html "$F"; then
    diagnostico ESPEJO_ES_HTML "$a" "" "$F" ""
    fallo "ESPEJO_ES_HTML $NOMBRE: el INE devolvió una página, no datos"
  fi
  n="$(tam "$F")"
  if [ "$a" != "$ESP_SHA" ] || [ "$n" != "$ESP_BYTES" ]; then
    diagnostico HUELLA_DISTINTA_DEL_INDICE "$a" "$b" "$F" ""
    fallo "HUELLA_DISTINTA_DEL_INDICE $NOMBRE: medido sha256=$a bytes=$n; índice sha256=$ESP_SHA bytes=$ESP_BYTES; no se sube nada (el fichero queda en $TRABAJO/$F; la tabla 29005 es dinámica: pega el bloque en el chat)"
  fi
  rm -f "$F.2"
  PENDIENTE=1
  echo "$NOMBRE $ASSET $a $n bajada_ok" >> resumen.txt
  echo "$NOMBRE $a $n"
fi

# ---- MANIFIESTO
{
  echo '{'
  echo '  "edicion": 29005,'
  echo '  "regla": "dos descargas con el mismo sha256, igual al del indice; sin normalizacion",'
  echo "  \"descargado_en\": \"$(date -u '+%Y-%m-%dT%H:%M:%SZ')\","
  echo '  "piezas": ['
  printf '    {"nombre": "%s", "asset": "%s", "url": "%s", "sha256": "%s", "bytes": %s}\n' "$NOMBRE" "$ASSET" "$URL" "$ESP_SHA" "$ESP_BYTES"
  echo '  ]'
  echo '}'
} > nuevo/MANIFIESTO.json

# ---- subida (sin sobrescribir)
if [ "$SOLO" = "1" ]; then
  echo "Solo bajar: no se toca el release. Ficheros en $TRABAJO/nuevo"
else
  [ "$PENDIENTE" = "1" ] && subir "nuevo/$ASSET" "$ASSET" "text/csv"
  if grep -q '^MANIFIESTO.json ' existentes.txt; then
    grep -qF "$ESP_SHA" publicado.json || fallo "ASSET_DISTINTO_DEL_MANIFIESTO: el MANIFIESTO.json publicado no declara la huella $ESP_SHA del índice; no se toca nada"
    echo "MANIFIESTO.json ya estaba en el release: no se sobrescribe (el de esta pasada queda en $TRABAJO/nuevo/MANIFIESTO.json)"
  else
    subir nuevo/MANIFIESTO.json MANIFIESTO.json application/json
  fi
fi

echo
echo "== RESUMEN PARA PEGAR EN EL CHAT: release $TAG (pieza asset sha256 bytes estado) =="
cat resumen.txt
echo "ficheros subidos en esta pasada: $PENDIENTE"
echo "== FIN =="
