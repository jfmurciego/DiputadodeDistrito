#!/bin/sh
# PROYECTO: Diputado de Distrito
# VERSIÓN: 1.1.3
# FECHA: 2026-12-03
# ESTADO: candidato
# CAMBIOS 1.1.3 (T-683e: falla en el Mac real del propietario con «head: illegal byte count -- 0» y da NO_DETERMINISTA con dos descargas que solo difieren en el timeStamp): la regla del timeStamp se hace con perl (contar la clave, profundidad de llaves y corchetes, sustituir su valor y comparar con cmp, sin tuberías que oculten el fallo de perl), sin `grep -b` ni `head -c` (BSD no se comporta como GNU: en un JSON de una sola línea el desplazamiento es 0); `es_html` con `grep -E`; probado con ficheros de ~12 MB en una línea y en el job de macOS de la PR (tests/test_t683e_guiones_so.py). T-711, aviso del Planificador: `gh api .../releases/tags/$TAG --jq` ante un 404 escribe el JSON del error en stdout, REL no quedaba vacío, el release no se creaba y la URL de subida llevaba ese JSON («unsupported protocol scheme»): ahora se comprueba el código de salida de gh y solo vale un id numérico (si no, se crea el release o se para con su motivo).
# CAMBIOS 1.1.2 (re-revisión de #1288): la provincia que se baja del INE para comparar con un asset ya subido sin MANIFIESTO se valida con la misma comprobación estricta (página HTML, FeatureCollection completo, sin rel=next, numberMatched/numberReturned, CPRO) ANTES de compararla: una respuesta incompleta que subió una pasada cortada y que el INE sigue dando ya no se acepta.
# CAMBIOS 1.1.1 (revisión de #1288): (1) el manifiesto publicado se aplana con `tr '}' '\n'` (el sed de macOS no entiende `\n` en el reemplazo y dejaba el manifiesto en una línea: la huella de cualquier pieza valía para todas); (2) SOLO_BAJAR=1: baja, valida y escribe el MANIFIESTO
#   en $TRABAJO/nuevo SIN gh, SIN release y SIN subir nada (equivale a -SoloBajar de Windows; con SOLO_PROVINCIA=NN, solo esa provincia); (3) un asset que ya está en el release y NO tiene MANIFIESTO.json publicado ya no se salta sin mirar: una provincia se baja otra vez del INE y debe ser igual a la del release
#   (o diferir solo en el valor del timeStamp), si no para con ASSET_SIN_MANIFIESTO_DISTINTO; el padrón (dinámico, 1,6 GB) no se puede comparar y para con ASSET_SIN_MANIFIESTO_PADRON.
# CAMBIOS 1.1.0 (T-683c): (1) EDICION=2023|2024|2025 (por defecto 2025): release `fuente-ine-ogc-secciones-<edicion>`, colección Secciones_<edicion>, assets `secciones_<edicion>_<cpro>.geojson` y `"edicion"` en el MANIFIESTO; el padrón 65034 solo va con 2025;
#   una edición fuera de EDICIONES_VALIDAS para antes de tocar nada (la tabla territorio → edición de docs/ESTUDIOS/T683_ESPEJO_INE/TABLA_TERRITORIO_EDICION.md la comprueba un test). (2) Regla del timeStamp, como en el guion de Windows: dos descargas que difieren SOLO en el valor del campo de primer
#   nivel timeStamp (una sola aparición por fichero, fuera de toda feature: llaves abiertas = 1 y corchetes = 0 antes de ella) se dan por iguales si, con ese valor sustituido por una constante, el resto es idéntico byte a byte (cmp); se sube la PRIMERA descarga tal cual y el MANIFIESTO anota
#   `comparacion_excluye`: `timeStamp`. Cualquier otra diferencia sigue siendo NO_DETERMINISTA. (3) Comparar un asset con el MANIFIESTO ya publicado funciona también si lo escribió el guion de Windows (ConvertTo-Json deja «"sha256":  "…"» con dos espacios y una propiedad por línea): se compara solo la huella.
# CAMBIOS 1.0.2 (la regla «dos descargas que solo difieren en el timeStamp de primer nivel» NO está soportada en este guion: exige comparar el JSON parseado y el Mac no trae intérprete; se decidió con el diagnóstico real de CPRO=01 en Windows y la condición del
#   planificador (comparación sobre JSON parseado y huella normalizada canónica de Python). Este guion sigue exigiendo sha256 idéntico en las dos descargas; si da NO_DETERMINISTA solo por el timeStamp, usar espejo_windows.ps1) (también: NO_DETERMINISTA conserva los dos ficheros y escribe un diagnóstico corto sin datos personales: nº de features de cada descarga, timeStamp/numberMatched/numberReturned si difieren y si el resto del contenido, como
#   conjunto ordenado de trozos, es idéntico; `SOLO_PROVINCIA=01` repite solo esa provincia sin subir nada) (prueba del propietario con nac08: 18.568 bytes, demasiado poco para Barcelona): cada provincia debe llegar COMPLETA: si la respuesta está paginada (enlace rel=next) o numberMatched/numberReturned no coinciden con las
#   features recibidas, para con ESPEJO_NO_VALIDO / ESPEJO_INCOMPLETO y no sube nada; si el servidor no da numberMatched, avisa con el nº de features y los bytes. Lo demás, idéntico a la 1.0.1.
# CAMBIOS 1.0.1 (revisión de #1237; no cambia lo que hace la 1.0.0, solo lo endurece): (1) si falla el listado de assets del release, para en vez de seguir con una lista vacía; (2) si el release ya tiene
#   MANIFIESTO.json y falta un asset, el asset nuevo se compara con la huella del manifiesto ANTES de subirlo (distinto = para, ASSET_DISTINTO_DEL_MANIFIESTO); (3) el token ya no va en los argumentos de curl
#   (visibles en `ps`): va por `-H @-` desde la entrada estándar; (4) el padrón se baja UNA sola vez (dinámico, 1,6 GB): no hay doble comprobación, solo la del contenido al leerlo (`contenido_sha256`);
#   (5) la validación de cada provincia en shell es heurística (llaves, corchetes, FeatureCollection, CPRO): la estricta, con json.loads, la repite `espejo_ine_ogc.py indexar` antes de fijar el índice.
# ANTERIOR: legacy/docs/ESTUDIOS/T683_ESPEJO_INE/espejo_mac_v1.1.2_20261203.sh
# CAMBIOS: fichero nuevo (T-683 (ii)): un solo paso en el Mac del propietario: baja del INE las 52 respuestas OGC de secciones censales (dos veces cada una) y el padrón 65034 vivo,
#   calcula sus sha256, escribe MANIFIESTO.json y lo sube todo al release `fuente-ine-ogc-secciones-2025` sin sobrescribir.
# MOTIVO: el INE corta la conexión a los runners y a la nube; el espejo con huella lo leerá la adquisición (herramientas/adquirir_fuentes_oficiales.py 1.5.0).
# ANTERIOR: ninguna (fichero nuevo)
# USO (zsh del Mac; con la frase del propietario que autoriza crear el release y subir):
#   pbpaste > f.sh        (tras copiar el contenido de este fichero)
#   EDICION=2023 zsh f.sh        (2023, 2024 o 2025; sin EDICION, 2025). Una pasada por edición.
#   SOLO_BAJAR=1 EDICION=2023 zsh f.sh        (prueba: baja y valida, escribe el MANIFIESTO y NO sube nada ni usa gh; SOLO_PROVINCIA=01 repite solo esa provincia)
# Solo necesita curl, shasum, gzip y gh (en ~/.local/bin, con sesión y permiso de escritura en el repositorio). No usa el repositorio local ni instala nada.
# Se puede repetir sin estropear nada: lo que ya está en el release se salta (y se compara con el MANIFIESTO.json publicado: si no es lo mismo, para); nunca sobrescribe.
# Trabajo en ~/ddd-espejo-ine (se puede borrar al terminar). Duración: unas 105 peticiones OGC y el padrón (~1,6 GB en una sola bajada).

PATH="$HOME/.local/bin:$PATH"
export PATH
LC_ALL=C
export LC_ALL
REPO="jfmurciego/DiputadodeDistrito"
EDICIONES_VALIDAS="2023 2024 2025"
EDICION="${EDICION:-2025}"
SIN_RELEASE="${SOLO_BAJAR:-}${SOLO_PROVINCIA:-}"   # prueba: ni gh ni release ni subida
case " $EDICIONES_VALIDAS " in *" $EDICION "*) ;; *) echo "ERROR: EDICION=$EDICION no vale (admitidas: $EDICIONES_VALIDAS)" >&2; exit 1 ;; esac
TAG="fuente-ine-ogc-secciones-$EDICION"
OGC="https://www.ine.es/geoserver/ogc/features/v1/collections/WMS_INE_SECCIONES_G01%3ASecciones_${EDICION}/items"
URL_PADRON="https://www.ine.es/jaxiT3/files/t/csv_bdsc/65034.csv"
ASSET_PADRON="padron_65034.csv.gz"
UA="DiputadoDeDistrito/2.1 (+espejo INE)"
TRABAJO="$HOME/ddd-espejo-ine"

fallo() { echo "ERROR: $1" >&2; exit 1; }
url_de() { printf '%s?f=application%%2Fgeo%%2Bjson&filter=CPRO%%3D%%27%s%%27&filter-lang=cql2-text&limit=10000' "$OGC" "$1"; }
sha() { shasum -a 256 "$1" | cut -d' ' -f1; }
tam() { wc -c < "$1" | tr -d ' '; }
es_html() { head -c 200 "$1" | tr 'A-Z' 'a-z' | grep -Eq 'doctype|<html'; }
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
# Regla del timeStamp (solo shell: grep/head/tr/sed/cmp). Devuelve 0 si las dos descargas difieren SOLO en el valor del timeStamp de primer nivel; no escribe nada en el repositorio ni toca los ficheros.
solo_cambia_timestamp() {
  # perl (viene en macOS y en Linux): sin `grep -b` ni `head -c` (en un JSON de una sola línea el desplazamiento es 0 y el head de BSD no admite -c 0; T-683e)
  for t_f in "$1" "$2"; do
    t_ok="$(perl -0777 -ne 'my $n = () = /"timeStamp"/g; if ($n == 1 && /"timeStamp"\s*:\s*"[^"]*"/) { my $pre = substr($_, 0, $-[0]); my $a = ($pre =~ tr/{//); my $b = ($pre =~ tr/}//); my $c = ($pre =~ tr/[//); my $d = ($pre =~ tr/]//); print(($a - $b == 1 && $c == $d) ? "si" : "no") } else { print "no" }' "$t_f")" || return 1
    [ "$t_ok" = "si" ] || return 1
  done
  # sin tuberías: si perl falla el resultado es 1 (con `perl | shasum` dos fallos darían el mismo hash de la entrada vacía y se darían por iguales)
  perl -0777 -pe 's/("timeStamp"\s*:\s*")[^"]*(")/${1}TIMESTAMP_NORMALIZADO${2}/' "$1" > "$TRABAJO/nuevo/_n1" || { rm -f "$TRABAJO/nuevo/_n1" "$TRABAJO/nuevo/_n2"; return 1; }
  perl -0777 -pe 's/("timeStamp"\s*:\s*")[^"]*(")/${1}TIMESTAMP_NORMALIZADO${2}/' "$2" > "$TRABAJO/nuevo/_n2" || { rm -f "$TRABAJO/nuevo/_n1" "$TRABAJO/nuevo/_n2"; return 1; }
  if cmp -s "$TRABAJO/nuevo/_n1" "$TRABAJO/nuevo/_n2"; then t_r=0; else t_r=1; fi
  rm -f "$TRABAJO/nuevo/_n1" "$TRABAJO/nuevo/_n2"
  return "$t_r"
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
if [ -z "$SIN_RELEASE" ]; then command -v gh > /dev/null 2>&1 || fallo "no encuentro gh (esperado en ~/.local/bin)"; fi
command -v curl > /dev/null 2>&1 || fallo "no encuentro curl"
command -v shasum > /dev/null 2>&1 || fallo "no encuentro shasum"
command -v gzip > /dev/null 2>&1 || fallo "no encuentro gzip"
if [ -z "$SIN_RELEASE" ]; then
  gh auth status > /dev/null 2>&1 || fallo "gh no tiene sesión: ejecuta 'gh auth login'"
  PUSH="$(gh api "repos/$REPO" --jq '.permissions.push' 2> /dev/null)"
  [ "$PUSH" = "true" ] || fallo "gh no tiene permiso de escritura en $REPO (permissions.push=$PUSH)"
fi
mkdir -p "$TRABAJO/nuevo" || fallo "no puedo crear $TRABAJO"
cd "$TRABAJO" || fallo "no puedo entrar en $TRABAJO"

# ---- release y lo que ya hay (con SOLO_BAJAR o SOLO_PROVINCIA no se toca el release: solo se baja y valida)
if [ -n "$SIN_RELEASE" ]; then
  : > existentes.txt
else
  REL="$(gh api "repos/$REPO/releases/tags/$TAG" --jq '.id' 2> /dev/null)" || REL=""   # ante un 404 gh escribe el JSON del error en stdout: solo vale un id numérico
  expr "$REL" : '^[0-9][0-9]*$' > /dev/null || REL=""
  if [ -z "$REL" ]; then
    echo "Creando el release $TAG"
    REL="$(gh api -X POST "repos/$REPO/releases" -f tag_name="$TAG" -f name="$TAG" -f target_commitish=main \
      -f body="Espejo de fuentes del INE (secciones censales $EDICION por provincia; el padron 65034 solo en 2025); huellas en orchestracion/espejo_ine_ogc_secciones.json (T-683)." --jq '.id')" || REL=""
    expr "$REL" : '^[0-9][0-9]*$' > /dev/null || fallo "no pude crear el release $TAG (gh no devolvió un id numérico); no se sube nada"
  fi
  gh api "repos/$REPO/releases/$REL" --jq '.assets[] | (.name + " " + (.id|tostring) + " " + (.size|tostring) + " " + (.digest // "-"))' > existentes.txt \
    || fallo "no pude leer los assets del release $TAG; no sigo con una lista vacía (repetir el guion)"
fi
: > piezas.txt
: > pendientes.txt

# Si el release ya tiene MANIFIESTO.json (pasada anterior completa), cada asset publicado debe seguir teniendo la huella que ese manifiesto declara: si no, para.
rm -f publicado.json publicado.lineas
if grep -q '^MANIFIESTO.json ' existentes.txt; then
  gh api -H "Accept: application/octet-stream" "repos/$REPO/releases/assets/$(grep '^MANIFIESTO.json ' existentes.txt | cut -d' ' -f2)" > publicado.json || fallo "no pude leer MANIFIESTO.json del release"
fi
contra_manifiesto() {
  [ -s publicado.json ] || return 0
  # el manifiesto de Windows (ConvertTo-Json) lleva una propiedad por línea y dos espacios tras los dos puntos: se aplana a una pieza por línea y se compara solo la huella
  [ -s publicado.lineas ] || tr -d '\r\n' < publicado.json | tr '}' '\n' > publicado.lineas
  grep -E "\"asset\" *: *\"$1\"" publicado.lineas | grep -Eq "\"sha256\" *: *\"$2\"" || fallo "ASSET_DISTINTO_DEL_MANIFIESTO $1: la huella $2 no es la que declara el MANIFIESTO.json publicado; no se toca nada"
}

# Un asset ya subido sin MANIFIESTO.json publicado (pasada cortada antes del manifiesto): se baja otra vez del INE y debe ser igual al del release (o diferir solo en el timeStamp).
comprobar_sin_manifiesto() {
  [ -s publicado.json ] && return 0
  bajar_url "$2" nuevo/_vivo 600 || fallo "CPRO=$3: no se pudo bajar del INE para comparar con el release"
  es_html nuevo/_vivo && fallo "ESPEJO_ES_HTML CPRO=$3: el INE devolvió una página, no datos"
  valida_provincia nuevo/_vivo "$3" || fallo "ESPEJO_NO_VALIDO CPRO=$3: lo que da el INE no es un FeatureCollection completo de esa provincia, así que no sirve para dar por bueno el asset ya subido ($1); no se toca nada"
  gh api -H "Accept: application/octet-stream" "repos/$REPO/releases/assets/$(grep "^$1 " existentes.txt | cut -d' ' -f2)" > nuevo/_release || fallo "no pude leer $1 del release"
  if [ "$(sha nuevo/_vivo)" = "$(sha nuevo/_release)" ] || solo_cambia_timestamp nuevo/_vivo nuevo/_release; then rm -f nuevo/_vivo nuevo/_release; else
    fallo "ASSET_SIN_MANIFIESTO_DISTINTO $1: el release no tiene MANIFIESTO.json y el asset publicado no coincide con lo que da ahora el INE (ni siquiera salvo el timeStamp); no se toca nada. Ficheros en $TRABAJO/nuevo (_vivo y _release)"
  fi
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
  asset="secciones_${EDICION}_$cpro.geojson"
  url="$(url_de "$cpro")"
  if grep -q "^$asset " existentes.txt; then
    r="$(del_release "$asset")" || exit 1
    comprobar_sin_manifiesto "$asset" "$url" "$cpro"
    echo "$cpro ya estaba en el release"
  else
    bajar_url "$url" "nuevo/$asset" 600 || fallo "CPRO=$cpro: no se pudo bajar del INE"
    bajar_url "$url" "nuevo/$asset.2" 600 || fallo "CPRO=$cpro: no se pudo bajar del INE (2.ª vez)"
    a="$(sha "nuevo/$asset")"
    b="$(sha "nuevo/$asset.2")"
    excluye=""
    if [ "$a" = "$b" ]; then :; elif solo_cambia_timestamp "nuevo/$asset" "nuevo/$asset.2"; then
      excluye="timeStamp"
      echo "  $cpro: las dos descargas difieren SOLO en el valor de timeStamp (comprobado byte a byte); se usa la primera tal cual"
    else
      diagnostico_no_determinista "nuevo/$asset" "nuevo/$asset.2" "$cpro" "$a" "$b"
      fallo "NO_DETERMINISTA CPRO=$cpro: dos peticiones seguidas dan bytes distintos ($a / $b); no se sube nada de esa pieza. Ficheros conservados: $TRABAJO/nuevo/$asset y $TRABAJO/nuevo/$asset.2."
    fi
    es_html "nuevo/$asset" && fallo "ESPEJO_ES_HTML CPRO=$cpro: el INE devolvió una página, no datos"
    valida_provincia "nuevo/$asset" "$cpro" || fallo "ESPEJO_NO_VALIDO CPRO=$cpro: la respuesta del INE no es un FeatureCollection completo de esa provincia; no se sube nada"
    contra_manifiesto "$asset" "$a"
    rm -f "nuevo/$asset.2"
    r="$a $(tam "nuevo/$asset")"
    echo "$asset" >> pendientes.txt
    echo "$cpro $a"
  fi
  if [ -n "${excluye:-}" ]; then
    printf '{"cpro": "%s", "asset": "%s", "url": "%s", "sha256": "%s", "bytes": %s, "comparacion_excluye": "%s"}\n' "$cpro" "$asset" "$url" "${r% *}" "${r#* }" "$excluye" >> piezas.txt
  else
    printf '{"cpro": "%s", "asset": "%s", "url": "%s", "sha256": "%s", "bytes": %s}\n' "$cpro" "$asset" "$url" "${r% *}" "${r#* }" >> piezas.txt
  fi
  excluye=""
  n=$((n + 1))
done

if [ -n "${SOLO_PROVINCIA:-}" ]; then
  echo
  echo "SOLO_PROVINCIA=$SOLO_PROVINCIA: no se baja el padrón ni se sube nada; el fichero queda en $TRABAJO/nuevo/"
  sed 's/^{"cpro": "\([^"]*\)", "asset": "\([^"]*\)", "url": "[^"]*", .*"sha256": "\([0-9a-f]*\)", "bytes": \([0-9]*\).*$/\1 \2 \3 \4/' piezas.txt
  exit 0
fi

# ---- 2/3 padrón vivo (una sola bajada: dinámico y de 1,6 GB; se guarda comprimido con gzip -n, sin nombre ni fecha)
if [ "$EDICION" = "2025" ]; then
  if grep -q "^$ASSET_PADRON " existentes.txt; then
    r="$(del_release "$ASSET_PADRON")" || exit 1
    [ -s publicado.json ] || fallo "ASSET_SIN_MANIFIESTO_PADRON: el padrón ya está en el release pero no hay MANIFIESTO.json publicado y el padrón (dinámico, 1,6 GB) no se puede comparar; no se toca nada. Si la pasada anterior se cortó al subir el manifiesto, decide el propietario: borrar ese asset del release y repetir"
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
fi

# ---- MANIFIESTO
{
  echo '{'
  echo "  \"edicion\": $EDICION,"
  echo "  \"descargado_en\": \"$(date -u '+%Y-%m-%dT%H:%M:%SZ')\","
  echo '  "piezas": ['
  sed 's/^/    /; s/$/,/' piezas.txt | sed '$s/,$//'
  echo '  ]'
  echo '}'
} > nuevo/MANIFIESTO.json

# ---- 3/3 subida (sin sobrescribir)
if [ -n "${SOLO_BAJAR:-}" ]; then
  echo "SOLO_BAJAR: no se sube nada ni se toca el release. Ficheros y MANIFIESTO.json en $TRABAJO/nuevo"
  sed 's/^{"cpro": "\([^"]*\)", "asset": "\([^"]*\)", "url": "[^"]*", .*"sha256": "\([0-9a-f]*\)", "bytes": \([0-9]*\).*$/\1 \2 \3 \4/' piezas.txt
  [ "$EDICION" = "2025" ] && echo "padron contenido_sha256=$crudo_sha contenido_bytes=$crudo_bytes"
  exit 0
fi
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
[ "$EDICION" = "2025" ] && echo "padron contenido_sha256=$crudo_sha contenido_bytes=$crudo_bytes"
echo "ficheros subidos en esta pasada: $(grep -c . pendientes.txt)"
echo "== FIN =="
