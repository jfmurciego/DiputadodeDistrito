#!/bin/sh
# PROYECTO: Diputado de Distrito
# VERSIÓN: 1.0.2
# FECHA: 2026-12-02
# ESTADO: candidato
# CAMBIOS 1.0.2 (regla de determinismo, decidida con el diagnóstico real de CPRO=01 en Windows: 296/296 features iguales, solo cambia el timeStamp de primer nivel): dos descargas que difieren SOLO en el VALOR del campo de primer nivel timeStamp
#   (una única aparición por fichero, fuera de toda feature) se dan por iguales si el resto, byte a byte, tiene el mismo sha256; se sube y se indexa la PRIMERA descarga tal cual, con su sha256 real, y el MANIFIESTO anota comparacion_excluye = timeStamp;
#   cualquier otra diferencia sigue siendo NO_DETERMINISTA, sin normalización general) (también: NO_DETERMINISTA conserva los dos ficheros y escribe un diagnóstico corto sin datos personales: nº de features de cada descarga, timeStamp/numberMatched/numberReturned si difieren y si el resto del contenido, como
#   conjunto ordenado de trozos, es idéntico; `SOLO_PROVINCIA=01` repite solo esa provincia sin subir nada) (prueba del propietario con nac08: 18.568 bytes, demasiado poco para Barcelona): cada provincia debe llegar COMPLETA: si la respuesta está paginada (enlace rel=next) o numberMatched/numberReturned no coinciden con las
#   features recibidas, para con ESPEJO_NO_VALIDO / ESPEJO_INCOMPLETO y no sube nada; si el servidor no da numberMatched, avisa con el nº de features y los bytes. Lo demás, idéntico a la 1.0.1.
# CAMBIOS 1.0.1 (revisión de #1237; no cambia lo que hace la 1.0.0, solo lo endurece): (1) si falla el listado de assets del release, para en vez de seguir con una lista vacía; (2) si el release ya tiene
#   MANIFIESTO.json y falta un asset, el asset nuevo se compara con la huella del manifiesto ANTES de subirlo (distinto = para, ASSET_DISTINTO_DEL_MANIFIESTO); (3) el token ya no va en los argumentos de curl
#   (visibles en `ps`): va por `-H @-` desde la entrada estándar; (4) el padrón se baja UNA sola vez (dinámico, 1,6 GB): no hay doble comprobación, solo la del contenido al leerlo (`contenido_sha256`);
#   (5) la validación de cada provincia en shell es heurística (llaves, corchetes, FeatureCollection, CPRO): la estricta, con json.loads, la repite `espejo_ine_ogc.py indexar` antes de fijar el índice.
# ANTERIOR: legacy/docs/ESTUDIOS/T683_ESPEJO_INE/espejo_mac_v1.0.1_20261202.sh
# CAMBIOS: fichero nuevo (T-683 (ii)): un solo paso en el Mac del propietario: baja del INE las 52 respuestas OGC de secciones censales (dos veces cada una) y el padrón 65034 vivo,
#   calcula sus sha256, escribe MANIFIESTO.json y lo sube todo al release `fuente-ine-ogc-secciones-2025` sin sobrescribir.
# MOTIVO: el INE corta la conexión a los runners y a la nube; el espejo con huella lo leerá la adquisición (herramientas/adquirir_fuentes_oficiales.py 1.5.0).
# ANTERIOR: ninguna (fichero nuevo)
# USO (zsh del Mac; con la frase del propietario que autoriza crear el release y subir):
#   pbpaste > f.sh        (tras copiar el contenido de este fichero)
#   zsh f.sh
# Solo necesita curl, shasum, gzip y gh (en ~/.local/bin, con sesión y permiso de escritura en el repositorio). No usa el repositorio local ni instala nada.
# Se puede repetir sin estropear nada: lo que ya está en el release se salta (y se compara con el MANIFIESTO.json publicado: si no es lo mismo, para); nunca sobrescribe.
# Trabajo en ~/ddd-espejo-ine (se puede borrar al terminar). Duración: unas 105 peticiones OGC y el padrón (~1,6 GB en una sola bajada).

PATH="$HOME/.local/bin:$PATH"
export PATH
LC_ALL=C
export LC_ALL
REPO="jfmurciego/DiputadodeDistrito"
TAG="fuente-ine-ogc-secciones-2025"
OGC="https://www.ine.es/geoserver/ogc/features/v1/collections/WMS_INE_SECCIONES_G01%3ASecciones_2025/items"
URL_PADRON="https://www.ine.es/jaxiT3/files/t/csv_bdsc/65034.csv"
ASSET_PADRON="padron_65034.csv.gz"
UA="DiputadoDeDistrito/2.1 (+espejo INE)"
TRABAJO="$HOME/ddd-espejo-ine"

fallo() { echo "ERROR: $1" >&2; exit 1; }
url_de() { printf '%s?f=application%%2Fgeo%%2Bjson&filter=CPRO%%3D%%27%s%%27&filter-lang=cql2-text&limit=10000' "$OGC" "$1"; }
sha() { shasum -a 256 "$1" | cut -d' ' -f1; }
tam() { wc -c < "$1" | tr -d ' '; }
es_html() { head -c 200 "$1" | tr 'A-Z' 'a-z' | grep -q 'doctype\|<html'; }
# Respuesta OGC válida: un solo objeto JSON completo, FeatureCollection con al menos una Feature y todas las CPRO iguales a la pedida (sin intérpretes ni jq).
# Un informe de excepción XML con HTTP 200, un JSON cortado o una provincia equivocada paran. La comprobación estricta (json.loads) la repite `indexar` antes de fijar el índice.
valida_provincia() {
  v_f="$1"; v_cp="$2"
  v_ini="$(head -c 400 "$v_f" | tr -d ' \t\r\n' | cut -c1)"
  v_fin="$(tail -c 400 "$v_f" | tr -d ' \t\r\n' | rev | cut -c1)"
  [ "$v_ini" = "{" ] && [ "$v_fin" = "}" ] || { echo "no empieza por { y acaba en } (XML, texto o cortado)" >&2; return 1; }
  v_a="$(tr -cd '{' < "$v_f" | wc -c | tr -d ' ')"; v_b="$(tr -cd '}' < "$v_f" | wc -c | tr -d ' ')"
  [ "$v_a" = "$v_b" ] || { echo "llaves sin cerrar ($v_a abiertas, $v_b cerradas): JSON cortado" >&2; return 1; }
  v_a="$(tr -cd '[' < "$v_f" | wc -c | tr -d ' ')"; v_b="$(tr -cd ']' < "$v_f" | wc -c | tr -d ' ')"
  [ "$v_a" = "$v_b" ] || { echo "corchetes sin cerrar ($v_a abiertos, $v_b cerrados): JSON cortado" >&2; return 1; }
  grep -Eq '"type" *: *"FeatureCollection"' "$v_f" || { echo "no es un FeatureCollection" >&2; return 1; }
  v_n="$(grep -Eo '"type" *: *"Feature"' "$v_f" | wc -l | tr -d ' ')"
  [ "$v_n" -gt 0 ] || { echo "FeatureCollection sin ninguna Feature" >&2; return 1; }
  # completitud: la adquisición pide limit=10000 y lee UNA página; una respuesta paginada o cortada por el servidor dejaría secciones fuera sin avisar
  grep -Eq '"rel" *: *"next"' "$v_f" && { echo "ESPEJO_INCOMPLETO: la respuesta está paginada (enlace rel=next) y solo trae $v_n features" >&2; return 1; }
  v_m="$(grep -Eo '"numberMatched" *: *[0-9]+' "$v_f" | grep -Eo '[0-9]+$' | head -1)"
  v_r="$(grep -Eo '"numberReturned" *: *[0-9]+' "$v_f" | grep -Eo '[0-9]+$' | head -1)"
  [ -z "$v_m" ] || [ "$v_m" = "$v_n" ] || { echo "ESPEJO_INCOMPLETO: numberMatched=$v_m y llegaron $v_n features" >&2; return 1; }
  [ -z "$v_r" ] || [ "$v_r" = "$v_n" ] || { echo "ESPEJO_INCOMPLETO: numberReturned=$v_r y llegaron $v_n features" >&2; return 1; }
  [ -n "$v_m" ] || echo "  AVISO CPRO=$v_cp: el servidor no da numberMatched; no se puede comprobar que estén todas las features ($v_n recibidas, $(tam "$v_f") bytes)" >&2
  v_cps="$(grep -Eo '"CPRO" *: *"?[0-9]+' "$v_f" | grep -Eo '[0-9]+$' | sed 's/^0*//' | sort -u | tr '\n' ' ')"
  v_esp="$(echo "$v_cp" | sed 's/^0*//') "
  [ "$v_cps" = "$v_esp" ] || { echo "las features traen CPRO distintas de $v_cp (halladas: ${v_cps:-ninguna})" >&2; return 1; }
}
# NO_DETERMINISTA: se conservan los dos ficheros y se explica en qué difieren (sin jq ni intérpretes: grep/tr/sort/diff; aproximado: los «campos de primer nivel» son los tres que el INE suele cambiar y el resto
# se compara como conjunto ordenado de trozos separados por comas). Sin geometrías completas ni datos personales: solo recuentos y los primeros trozos distintos, recortados.
diagnostico_no_determinista() {
  d_1="$1"; d_2="$2"; d_cp="$3"; d_sal="$TRABAJO/nuevo/diagnostico_NO_DETERMINISTA_$d_cp.txt"
  d_f1="$(grep -Eo '"type" *: *"Feature"' "$d_1" | wc -l | tr -d ' ')"; d_f2="$(grep -Eo '"type" *: *"Feature"' "$d_2" | wc -l | tr -d ' ')"
  {
    echo "DIAGNOSTICO NO_DETERMINISTA CPRO=$d_cp"
    echo "  sha256: $4 / $5"
    echo "  bytes: $(tam "$d_1") / $(tam "$d_2")"
    echo "  (c) features: descarga1=$d_f1 descarga2=$d_f2"
    d_dif=""
    for d_campo in timeStamp numberMatched numberReturned; do
      d_v1="$(grep -Eo "\"$d_campo\" *: *(\"[^\"]*\"|[0-9]+)" "$d_1" | head -1)"; d_v2="$(grep -Eo "\"$d_campo\" *: *(\"[^\"]*\"|[0-9]+)" "$d_2" | head -1)"
      if [ "$d_v1" = "$d_v2" ]; then :; else d_dif="$d_dif $d_campo"; echo "      $d_campo : ${d_v1:-(no existe)} / ${d_v2:-(no existe)}"; fi
    done
    echo "  (a) campos de primer nivel que difieren (timeStamp, numberMatched, numberReturned; sin features):${d_dif:- ninguno}"
    tr ',' '\n' < "$d_1" | grep -Ev '"(timeStamp|numberMatched|numberReturned)"' | sort > "$TRABAJO/nuevo/_t1.txt"
    tr ',' '\n' < "$d_2" | grep -Ev '"(timeStamp|numberMatched|numberReturned)"' | sort > "$TRABAJO/nuevo/_t2.txt"
    if cmp -s "$TRABAJO/nuevo/_t1.txt" "$TRABAJO/nuevo/_t2.txt"; then
      echo "  (b) el resto del contenido (sin esos campos), como conjunto ordenado de trozos, es IDENTICO: solo cambian esos campos o el orden de las features"
    else
      echo "  (b) el resto del contenido NO es identico: $(diff "$TRABAJO/nuevo/_t1.txt" "$TRABAJO/nuevo/_t2.txt" | grep -c '^[<>]') trozos distintos; los primeros:"
      diff "$TRABAJO/nuevo/_t1.txt" "$TRABAJO/nuevo/_t2.txt" | grep '^[<>]' | head -6 | cut -c1-110 | sed 's/^/      /'
    fi
    rm -f "$TRABAJO/nuevo/_t1.txt" "$TRABAJO/nuevo/_t2.txt"
  } > "$d_sal"
  echo >&2; cat "$d_sal" >&2; echo "  (también en $d_sal; los dos ficheros quedan en $TRABAJO/nuevo)" >&2; echo >&2
}
# Regla de determinismo (estricta): dos descargas son iguales si difieren SOLO en el valor del campo de primer nivel timeStamp. Una única aparición de "timeStamp" por fichero y a profundidad de llaves 1 y de corchetes 0
# (fuera de toda feature); los bytes anteriores y posteriores a ese valor deben dar el mismo sha256 en las dos descargas, con el valor en el mismo desplazamiento. Cualquier otra diferencia: devuelve 1 (NO_DETERMINISTA).
igual_salvo_timestamp() {
  i_1="$1"; i_2="$2"
  [ "$(grep -o '"timeStamp"' "$i_1" | wc -l | tr -d ' ')" = "1" ] || return 1
  [ "$(grep -o '"timeStamp"' "$i_2" | wc -l | tr -d ' ')" = "1" ] || return 1
  i_m1="$(grep -ob '"timeStamp" *: *"[^"]*"' "$i_1")"; i_m2="$(grep -ob '"timeStamp" *: *"[^"]*"' "$i_2")"
  [ -n "$i_m1" ] && [ -n "$i_m2" ] || return 1
  i_o1="${i_m1%%:*}"; i_o2="${i_m2%%:*}"
  i_s1="${i_m1#*:}"; i_s2="${i_m2#*:}"
  i_s1="${i_s1%?}"; i_s2="${i_s2%?}"
  i_w1="${i_s1##*\"}"; i_w2="${i_s2##*\"}"
  i_vs1=$((i_o1 + ${#i_s1} - ${#i_w1})); i_vs2=$((i_o2 + ${#i_s2} - ${#i_w2}))
  i_e1=$((i_o1 + ${#i_s1})); i_e2=$((i_o2 + ${#i_s2}))
  [ "$i_vs1" = "$i_vs2" ] || return 1
  for i_par in "$i_1:$i_vs1" "$i_2:$i_vs2"; do
    i_pre="${i_par%:*}"; i_n="${i_par##*:}"
    i_ab="$(head -c "$i_n" "$i_pre" | tr -cd '{' | wc -c | tr -d ' ')"; i_ce="$(head -c "$i_n" "$i_pre" | tr -cd '}' | wc -c | tr -d ' ')"
    [ $((i_ab - i_ce)) -eq 1 ] || return 1
    i_ab="$(head -c "$i_n" "$i_pre" | tr -cd '[' | wc -c | tr -d ' ')"; i_ce="$(head -c "$i_n" "$i_pre" | tr -cd ']' | wc -c | tr -d ' ')"
    [ $((i_ab - i_ce)) -eq 0 ] || return 1
  done
  i_h1="$( { head -c "$i_vs1" "$i_1"; tail -c +$((i_e1 + 1)) "$i_1"; } | shasum -a 256 | cut -d' ' -f1)"
  i_h2="$( { head -c "$i_vs2" "$i_2"; tail -c +$((i_e2 + 1)) "$i_2"; } | shasum -a 256 | cut -d' ' -f1)"
  [ "$i_h1" = "$i_h2" ]
}
bajar_url() {
  i=1
  while [ "$i" -le 6 ]; do
    curl -fsS --max-time "$3" -A "$UA" -o "$2" "$1" && return 0
    echo "  intento $i de 6 fallido; espero $((i * 10)) s" >&2
    sleep $((i * 10))
    i=$((i + 1))
  done
  return 1
}
subir() {
  # el token va por la entrada estándar (`-H @-`): ni en los argumentos de curl ni en `ps`
  printf 'Authorization: Bearer %s\n' "$(gh auth token)" | curl -fsS -X POST -H @- -H "Accept: application/vnd.github+json" -H "Content-Type: $3" \
    --data-binary @"$1" "https://uploads.github.com/repos/$REPO/releases/$REL/assets?name=$2" > /dev/null || fallo "no pude subir $2 (repetir el guion lo completa)"
  echo "subido $2"
}

# ---- comprobaciones
if [ -z "${SOLO_PROVINCIA:-}" ]; then command -v gh > /dev/null 2>&1 || fallo "no encuentro gh (esperado en ~/.local/bin)"; fi
command -v curl > /dev/null 2>&1 || fallo "no encuentro curl"
command -v shasum > /dev/null 2>&1 || fallo "no encuentro shasum"
command -v gzip > /dev/null 2>&1 || fallo "no encuentro gzip"
if [ -z "${SOLO_PROVINCIA:-}" ]; then
  gh auth status > /dev/null 2>&1 || fallo "gh no tiene sesión: ejecuta 'gh auth login'"
  PUSH="$(gh api "repos/$REPO" --jq '.permissions.push' 2> /dev/null)"
  [ "$PUSH" = "true" ] || fallo "gh no tiene permiso de escritura en $REPO (permissions.push=$PUSH)"
fi
mkdir -p "$TRABAJO/nuevo" || fallo "no puedo crear $TRABAJO"
cd "$TRABAJO" || fallo "no puedo entrar en $TRABAJO"

# ---- release y lo que ya hay (con SOLO_PROVINCIA no se toca el release: solo se baja y valida esa provincia)
if [ -n "${SOLO_PROVINCIA:-}" ]; then
  : > existentes.txt
else
  REL="$(gh api "repos/$REPO/releases/tags/$TAG" --jq '.id' 2> /dev/null)"
  if [ -z "$REL" ]; then
    echo "Creando el release $TAG"
    REL="$(gh api -X POST "repos/$REPO/releases" -f tag_name="$TAG" -f name="$TAG" -f target_commitish=main \
      -f body="Espejo de fuentes del INE (secciones censales 2025 por provincia y padron 65034); huellas en orchestracion/espejo_ine_ogc_secciones.json (T-683)." --jq '.id')"
    [ -n "$REL" ] || fallo "no pude crear el release"
  fi
  gh api "repos/$REPO/releases/$REL" --jq '.assets[] | (.name + " " + (.id|tostring) + " " + (.size|tostring) + " " + (.digest // "-"))' > existentes.txt \
    || fallo "no pude leer los assets del release $TAG; no sigo con una lista vacía (repetir el guion)"
fi
: > piezas.txt
: > pendientes.txt

# Si el release ya tiene MANIFIESTO.json (pasada anterior completa), cada asset publicado debe seguir teniendo la huella que ese manifiesto declara: si no, para.
rm -f publicado.json
if grep -q '^MANIFIESTO.json ' existentes.txt; then
  gh api -H "Accept: application/octet-stream" "repos/$REPO/releases/assets/$(grep '^MANIFIESTO.json ' existentes.txt | cut -d' ' -f2)" > publicado.json || fallo "no pude leer MANIFIESTO.json del release"
fi
contra_manifiesto() {
  [ -s publicado.json ] || return 0
  grep -F "\"asset\": \"$1\"" publicado.json | grep -qF "\"sha256\": \"$2\"" || fallo "ASSET_DISTINTO_DEL_MANIFIESTO $1: la huella $2 no es la que declara el MANIFIESTO.json publicado; no se toca nada"
}

# huella y tamaño de un asset que ya está en el release: línea «sha256 bytes» (si la API no da digest, se baja y se mide)
del_release() {
  linea="$(grep "^$1 " existentes.txt)"
  id="$(echo "$linea" | cut -d' ' -f2)"
  bytes="$(echo "$linea" | cut -d' ' -f3)"
  dig="$(echo "$linea" | cut -d' ' -f4)"
  dig="${dig#sha256:}"
  if [ "$dig" = "-" ] || [ -z "$dig" ]; then
    gh api -H "Accept: application/octet-stream" "repos/$REPO/releases/assets/$id" > "nuevo/_comprobar" || fallo "no pude leer $1 del release"
    dig="$(sha nuevo/_comprobar)"
    rm -f nuevo/_comprobar
  fi
  contra_manifiesto "$1" "$dig"
  echo "$dig $bytes"
}

# ---- 1/3 provincias: dos descargas iguales
n=1
while [ "$n" -le 52 ]; do
  if [ -n "${SOLO_PROVINCIA:-}" ]; then
    if [ "$(printf '%02d' "$n")" = "$SOLO_PROVINCIA" ]; then :; else n=$((n + 1)); continue; fi
  fi
  cpro="$(printf '%02d' "$n")"
  ts_excl=""
  asset="secciones_2025_$cpro.geojson"
  url="$(url_de "$cpro")"
  if grep -q "^$asset " existentes.txt; then
    r="$(del_release "$asset")" || exit 1
    echo "$cpro ya estaba en el release"
  else
    bajar_url "$url" "nuevo/$asset" 600 || fallo "CPRO=$cpro: no se pudo bajar del INE"
    bajar_url "$url" "nuevo/$asset.2" 600 || fallo "CPRO=$cpro: no se pudo bajar del INE (2.ª vez)"
    a="$(sha "nuevo/$asset")"
    b="$(sha "nuevo/$asset.2")"
    if [ "$a" = "$b" ]; then :; elif igual_salvo_timestamp "nuevo/$asset" "nuevo/$asset.2"; then
      ts_excl="timeStamp"
      echo "  $cpro: las dos descargas difieren SOLO en el valor de timeStamp (comprobado byte a byte); se usa la primera tal cual"
    else
      diagnostico_no_determinista "nuevo/$asset" "nuevo/$asset.2" "$cpro" "$a" "$b"
      fallo "NO_DETERMINISTA CPRO=$cpro: dos peticiones seguidas dan bytes distintos ($a / $b); no se sube nada de esa pieza. Ficheros conservados: $TRABAJO/nuevo/$asset y $TRABAJO/nuevo/$asset.2"
    fi
    es_html "nuevo/$asset" && fallo "ESPEJO_ES_HTML CPRO=$cpro: el INE devolvió una página, no datos"
    valida_provincia "nuevo/$asset" "$cpro" || fallo "ESPEJO_NO_VALIDO CPRO=$cpro: la respuesta del INE no es un FeatureCollection completo de esa provincia; no se sube nada"
    contra_manifiesto "$asset" "$a"
    rm -f "nuevo/$asset.2"
    r="$a $(tam "nuevo/$asset")"
    echo "$asset" >> pendientes.txt
    echo "$cpro $a"
  fi
  ts_extra=""
  [ -z "$ts_excl" ] || ts_extra=', "comparacion_excluye": "timeStamp"'
  printf '{"cpro": "%s", "asset": "%s", "url": "%s", "sha256": "%s", "bytes": %s%s}\n' "$cpro" "$asset" "$url" "${r% *}" "${r#* }" "$ts_extra" >> piezas.txt
  n=$((n + 1))
done

if [ -n "${SOLO_PROVINCIA:-}" ]; then
  echo
  echo "SOLO_PROVINCIA=$SOLO_PROVINCIA: no se baja el padrón ni se sube nada; el fichero queda en $TRABAJO/nuevo/"
  sed 's/^{"cpro": "\([^"]*\)", "asset": "\([^"]*\)", "url": "[^"]*", .*"sha256": "\([0-9a-f]*\)", "bytes": \([0-9]*\).*$/\1 \2 \3 \4/' piezas.txt
  exit 0
fi

# ---- 2/3 padrón vivo (una sola bajada: dinámico y de 1,6 GB; se guarda comprimido con gzip -n, sin nombre ni fecha)
if grep -q "^$ASSET_PADRON " existentes.txt; then
  r="$(del_release "$ASSET_PADRON")" || exit 1
  id="$(grep "^$ASSET_PADRON " existentes.txt | cut -d' ' -f2)"
  gh api -H "Accept: application/octet-stream" "repos/$REPO/releases/assets/$id" | gzip -dc > nuevo/_crudo || fallo "no pude leer el padrón del release"
  echo "padrón ya estaba en el release"
else
  echo "Bajando el padrón 65034 (1,6 GB; tarda)"
  bajar_url "$URL_PADRON" nuevo/_crudo 7200 || fallo "no se pudo bajar el padrón del INE"
  es_html nuevo/_crudo && fallo "ESPEJO_ES_HTML padron: el INE devolvió una página, no datos"
  gzip -n -9 -c nuevo/_crudo > "nuevo/$ASSET_PADRON" || fallo "no pude comprimir el padrón"
  contra_manifiesto "$ASSET_PADRON" "$(sha "nuevo/$ASSET_PADRON")"
  r="$(sha "nuevo/$ASSET_PADRON") $(tam "nuevo/$ASSET_PADRON")"
  echo "$ASSET_PADRON" >> pendientes.txt
fi
crudo_sha="$(sha nuevo/_crudo)"
crudo_bytes="$(tam nuevo/_crudo)"
rm -f nuevo/_crudo
printf '{"cpro": "padron", "asset": "%s", "url": "%s", "compresion": "gzip", "sha256": "%s", "bytes": %s, "contenido_sha256": "%s", "contenido_bytes": %s}\n' \
  "$ASSET_PADRON" "$URL_PADRON" "${r% *}" "${r#* }" "$crudo_sha" "$crudo_bytes" >> piezas.txt

# ---- MANIFIESTO
{
  echo '{'
  echo '  "edicion": 2025,'
  echo '  "regla_determinismo": "sha256 igual en dos descargas, o difieren SOLO en el valor del campo de primer nivel timeStamp (resto identico byte a byte); se sube la primera descarga tal cual",'
  echo "  \"descargado_en\": \"$(date -u '+%Y-%m-%dT%H:%M:%SZ')\","
  echo '  "piezas": ['
  sed 's/^/    /; s/$/,/' piezas.txt | sed '$s/,$//'
  echo '  ]'
  echo '}'
} > nuevo/MANIFIESTO.json

# ---- 3/3 subida (sin sobrescribir)
while read -r asset; do
  [ -n "$asset" ] || continue
  tipo="application/geo+json"
  case "$asset" in *.gz) tipo="application/gzip" ;; esac
  subir "nuevo/$asset" "$asset" "$tipo"
done < pendientes.txt
if grep -q '^MANIFIESTO.json ' existentes.txt; then
  echo "MANIFIESTO.json ya estaba en el release: no se sobrescribe (el de esta pasada queda en $TRABAJO/nuevo/MANIFIESTO.json)"
else
  subir nuevo/MANIFIESTO.json MANIFIESTO.json application/json
fi

# ---- resumen para pegar en el chat
echo
echo "== RESUMEN PARA PEGAR EN EL CHAT: release $TAG (cpro asset sha256 bytes) =="
sed 's/^{"cpro": "\([^"]*\)", "asset": "\([^"]*\)", "url": "[^"]*", .*"sha256": "\([0-9a-f]*\)", "bytes": \([0-9]*\).*$/\1 \2 \3 \4/' piezas.txt
echo "padron contenido_sha256=$crudo_sha contenido_bytes=$crudo_bytes"
echo "ficheros subidos en esta pasada: $(grep -c . pendientes.txt)"
echo "== FIN =="
