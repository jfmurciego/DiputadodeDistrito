#!/bin/sh
# PROYECTO: Diputado de Distrito
# VERSIÓN: 1.0.1
# FECHA: 2026-12-03
# ESTADO: candidato
# ANTERIOR: legacy/docs/ESTUDIOS/T691_ESPEJO_CENSO2011/espejo_mac_v1.0.0_20261203.sh
# CAMBIOS 1.0.1 (T-683e: repaso BSD/GNU de todo el guion; la única diferencia era `grep -q 'a\|b'`, ahora `grep -E`; head -c, od, cmp y shasum se prueban en el job de macOS de la PR. T-711, aviso del Planificador): ante un 404 `gh api .../releases/tags/$TAG --jq` escribe el JSON del error en stdout y REL no quedaba vacío (el release no se creaba y la URL de subida llevaba ese JSON): se comprueba el código de salida de gh y solo vale un id numérico.
# CAMBIOS: 1.0.0: fichero nuevo (T-691): espejo en un release de las dos piezas del Censo 2011 que faltan en el índice de fuentes (`orchestracion/fuentes_r2.json`): indicadores por sección
#   censal (indicadores_seccion_censal_csv.zip) y cartografía (cartografia_censo2011_nacional.zip). Mismo patrón que T-683 (docs/ESTUDIOS/T683_ESPEJO_INE/espejo_mac.sh).
# MOTIVO: el INE corta la conexión a los runners y a la nube; P76 (herramientas/subir_fuentes_r2.py) toma las piezas de este release y las sube a R2 si su huella es la del índice (D-198).
# QUÉ HACE: baja cada pieza DOS veces y compara; si difieren, CONSERVA las dos y escribe un diagnóstico (no se normaliza nada). Compara sha256 y bytes con el índice (los valores de abajo son
#   los del índice; un test lo comprueba). Sube al release `fuente-ine-censo2011-2011` sin sobrescribir y deja MANIFIESTO.json (solo cuando están las dos piezas).
# USO (zsh del Mac; con la frase del propietario que autoriza crear el release y subir):
#   pbpaste > f.sh          (tras copiar el contenido de este fichero)
#   zsh f.sh --solo-bajar   (prueba: baja, compara y valida; no toca el release)
#   zsh f.sh                (baja, valida y sube)
#   zsh f.sh --pieza cartografia   (repite solo esa pieza; nombres: indicadores, cartografia; se puede repetir la opción)
# Solo necesita curl, shasum y gh (en ~/.local/bin, con sesión y permiso de escritura; con --solo-bajar no hace falta gh). Trabajo en ~/ddd-espejo-censo2011 (se puede borrar al terminar).
# Se puede repetir sin estropear nada: lo que ya está en el release se salta (si su huella no es la del índice, para); nunca sobrescribe.
# Pega en el chat el bloque entre «RESUMEN PARA PEGAR EN EL CHAT» y «FIN».

PATH="$HOME/.local/bin:$PATH"
export PATH
LC_ALL=C
export LC_ALL
REPO="jfmurciego/DiputadodeDistrito"
TAG="fuente-ine-censo2011-2011"
UA="DiputadoDeDistrito/2.1 (+espejo INE)"
TRABAJO="$HOME/ddd-espejo-censo2011"
# nombre|asset|url|sha256 del índice|bytes del índice
PIEZAS="indicadores|indicadores_seccion_censal_csv.zip|https://www.ine.es/censos2011_datos/indicadores_seccion_censal_csv.zip|305a19f11b87d4e13d2ea4267774b9b0e3a69a3b7b1ff8e483aad90867628fe7|4575186
cartografia|cartografia_censo2011_nacional.zip|https://www.ine.es/censos2011_datos/cartografia_censo2011_nacional.zip|d0151e0cc126695933bc30a922c803ab09af03fdfb622238b22f769c7a883acc|64103930"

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
  d_f="$TRABAJO/nuevo/diagnostico_$1_$2.txt"
  {
    echo "DIAGNOSTICO $1 pieza=$2"
    echo "  indice: sha256=$5 bytes=$6"
    echo "  descarga1: sha256=$3 bytes=$(tam "$7")  primeros16=$(head -c 16 "$7" | od -An -tx1 | tr -d ' \n')"
    if [ -n "$8" ]; then
      echo "  descarga2: sha256=$4 bytes=$(tam "$8")  primeros16=$(head -c 16 "$8" | od -An -tx1 | tr -d ' \n')"
      echo "  primer byte distinto: $(cmp "$7" "$8" 2>&1 | head -1)"
    fi
  } > "$d_f"
  cat "$d_f"
  echo "(diagnóstico guardado en $d_f; los ficheros quedan en $TRABAJO/nuevo: NO los borres y pega este bloque en el chat)"
}

# ---- argumentos
SOLO=0
SEL=""
while [ $# -gt 0 ]; do
  case "$1" in
    --solo-bajar) SOLO=1 ;;
    --pieza) shift; [ $# -gt 0 ] || fallo "--pieza necesita un nombre (indicadores o cartografia)"; SEL="$SEL $1 " ;;
    *) fallo "argumento desconocido: $1 (valen --solo-bajar y --pieza NOMBRE)" ;;
  esac
  shift
done
for s in $(printf '%s' "$SEL"); do  # la sustitución de comandos se divide igual en sh y en zsh (una variable sin comillas, no)
  echo "$PIEZAS" | grep -q "^$s|" || fallo "pieza desconocida: $s (indicadores o cartografia)"
done
seleccionada() { [ -z "$SEL" ] || case "$SEL" in *" $1 "*) return 0 ;; *) return 1 ;; esac; }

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
      -f body="Espejo de dos piezas del Censo 2011 del INE (indicadores por seccion censal y cartografia); huellas en orchestracion/fuentes_r2.json (T-691)." --jq '.id')" || REL=""
    expr "$REL" : '^[0-9][0-9]*$' > /dev/null || fallo "no pude crear el release $TAG (gh no devolvió un id numérico); no se sube nada"
  fi
  gh api "repos/$REPO/releases/$REL" --jq '.assets[] | (.name + " " + (.id|tostring) + " " + (.size|tostring) + " " + (.digest // "-"))' > existentes.txt \
    || fallo "no pude leer los assets del release $TAG; no sigo con una lista vacía (repetir el guion)"
  if grep -q '^MANIFIESTO.json ' existentes.txt; then
    gh api -H "Accept: application/octet-stream" "repos/$REPO/releases/assets/$(grep '^MANIFIESTO.json ' existentes.txt | cut -d' ' -f2)" > publicado.json || fallo "no pude leer MANIFIESTO.json del release"
  fi
fi

: > piezas.txt
: > pendientes.txt
: > resumen.txt
completas=0
total=0
procesa() {
  nombre="$1"; asset="$2"; url="$3"; esp_sha="$4"; esp_bytes="$5"
  total=$((total + 1))
  f="nuevo/$asset"
  if grep -q "^$asset " existentes.txt; then
    linea="$(grep "^$asset " existentes.txt)"
    dig="$(echo "$linea" | cut -d' ' -f4)"
    dig="${dig#sha256:}"
    if [ "$dig" = "-" ] || [ -z "$dig" ]; then
      gh api -H "Accept: application/octet-stream" "repos/$REPO/releases/assets/$(echo "$linea" | cut -d' ' -f2)" > nuevo/_comprobar || fallo "no pude leer $asset del release"
      dig="$(sha nuevo/_comprobar)"
      rm -f nuevo/_comprobar
    fi
    [ "$dig" = "$esp_sha" ] && [ "$(echo "$linea" | cut -d' ' -f3)" = "$esp_bytes" ] \
      || fallo "ASSET_DISTINTO_DEL_INDICE $asset: el release tiene sha256=$dig, el índice $esp_sha; no se toca nada"
    echo "$nombre ya estaba en el release"
    echo "$nombre $asset $esp_sha $esp_bytes en_release" >> resumen.txt
    completas=$((completas + 1))
  elif seleccionada "$nombre"; then
    bajar_url "$url" "$f" 1800 || fallo "$nombre: no se pudo bajar del INE"
    bajar_url "$url" "$f.2" 1800 || fallo "$nombre: no se pudo bajar del INE (2.ª vez)"
    a="$(sha "$f")"
    b="$(sha "$f.2")"
    if [ "$a" != "$b" ]; then
      diagnostico NO_DETERMINISTA "$nombre" "$a" "$b" "$esp_sha" "$esp_bytes" "$f" "$f.2"
      fallo "NO_DETERMINISTA $nombre: dos peticiones seguidas dan bytes distintos; no se sube nada de esa pieza (no se ha normalizado nada)"
    fi
    if es_html "$f"; then
      diagnostico ESPEJO_ES_HTML "$nombre" "$a" "" "$esp_sha" "$esp_bytes" "$f" ""
      fallo "ESPEJO_ES_HTML $nombre: el INE devolvió una página, no datos"
    fi
    n="$(tam "$f")"
    if [ "$a" != "$esp_sha" ] || [ "$n" != "$esp_bytes" ]; then
      diagnostico HUELLA_DISTINTA_DEL_INDICE "$nombre" "$a" "$b" "$esp_sha" "$esp_bytes" "$f" ""
      fallo "HUELLA_DISTINTA_DEL_INDICE $nombre: medido sha256=$a bytes=$n; índice sha256=$esp_sha bytes=$esp_bytes; no se sube nada (el fichero queda en $TRABAJO/$f)"
    fi
    rm -f "$f.2"
    echo "$asset" >> pendientes.txt
    echo "$nombre $asset $a $n bajada_ok" >> resumen.txt
    echo "$nombre $a $n"
    completas=$((completas + 1))
  else
    echo "$nombre no seleccionada y no está en el release: se salta"
    echo "$nombre $asset - - falta" >> resumen.txt
    return 0
  fi
  printf '{"nombre": "%s", "asset": "%s", "url": "%s", "sha256": "%s", "bytes": %s}\n' "$nombre" "$asset" "$url" "$esp_sha" "$esp_bytes" >> piezas.txt
}
while IFS='|' read -r p_nombre p_asset p_url p_sha p_bytes; do
  procesa "$p_nombre" "$p_asset" "$p_url" "$p_sha" "$p_bytes" < /dev/null
done <<EOP
$PIEZAS
EOP

# ---- MANIFIESTO (solo con las dos piezas)
if [ "$completas" = "$total" ]; then
  {
    echo '{'
    echo '  "edicion": 2011,'
    echo '  "regla": "dos descargas con el mismo sha256, igual al del indice; sin normalizacion",'
    echo "  \"descargado_en\": \"$(date -u '+%Y-%m-%dT%H:%M:%SZ')\","
    echo '  "piezas": ['
    sed 's/^/    /; s/$/,/' piezas.txt | sed '$s/,$//'
    echo '  ]'
    echo '}'
  } > nuevo/MANIFIESTO.json
fi

# ---- subida (sin sobrescribir)
if [ "$SOLO" = "1" ]; then
  echo "Solo bajar: no se toca el release. Ficheros en $TRABAJO/nuevo"
else
  while read -r asset; do
    [ -n "$asset" ] || continue
    subir "nuevo/$asset" "$asset" "application/zip"
  done < pendientes.txt
  if [ "$completas" != "$total" ]; then
    echo "Faltan piezas: no se sube MANIFIESTO.json (repite el guion sin --pieza)"
  elif grep -q '^MANIFIESTO.json ' existentes.txt; then
    for s in $(echo "$PIEZAS" | cut -d'|' -f4); do
      grep -qF "$s" publicado.json || fallo "ASSET_DISTINTO_DEL_MANIFIESTO: el MANIFIESTO.json publicado no declara la huella $s del índice; no se toca nada"
    done
    echo "MANIFIESTO.json ya estaba en el release: no se sobrescribe (el de esta pasada queda en $TRABAJO/nuevo/MANIFIESTO.json)"
  else
    subir nuevo/MANIFIESTO.json MANIFIESTO.json application/json
  fi
fi

echo
echo "== RESUMEN PARA PEGAR EN EL CHAT: release $TAG (pieza asset sha256 bytes estado) =="
cat resumen.txt
echo "ficheros subidos en esta pasada: $(grep -c . pendientes.txt)"
echo "== FIN =="
