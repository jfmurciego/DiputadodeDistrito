#!/usr/bin/env bash
# PROYECTO: Diputado de Distrito
# VERSIÓN: 1.3.8 · FECHA: 2026-12-09 · ESTADO: candidato
# CAMBIOS: 1.3.8 (T-781): si el contrato lista la cartografía del Censo 2011 (`cartografia_censo2011_nacional.zip`) entre los donantes del seccionado (hoy solo 2011-11), se baja
#   también a `seccionados/` (donde la lee `_donantes`, el donante más cercano de 2011-11: T-780 deja 13 secciones y 6.797 votos sin resolver sin él). Solo R2 (`solo_r2`, sha256 del contrato): sin objeto
#   o sin credenciales (rc 3) PARA con el aviso D-198; nunca el sitio vivo del INE ni TLS desactivado. El resto, idéntico.
# CAMBIOS: 1.3.7 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
# ANTERIOR: legacy/bajar_fuentes_t365_v1.3.7_20261209.sh
# CAMBIOS: 1.3.6: T-599 (ensayo 47807602073, diagnóstico de 1.3.5): las tablas 2016-06 y 2019-11 difieren del contrato por SECCIONADOS DONANTES que faltan, no por el padrón (la población de todas las provincias da +0). T-364b usó, además de los del año (2015, 2016, 2019, 2020), 2012, 2021 y 2022 como donantes de geometría (README de T-364, línea «Seccionados …»; sumas en T-357 y T-364): sin ellos, las secciones que la fuente tiene y el seccionado del año no (p. ej. 4622004005, 0301403041…) salen «sin sucesora única (sin_geometria)», la tabla conserva esas secciones y 1+14 provincias pasan a APARTADAS. Ahora se bajan los siete (huella de las sumas de T-357 y T-364, primero de R2; sin objeto, rc 3, falla cerrado como antes). El resto, idéntico.
# CAMBIOS: 1.3.5: T-599 (ensayo 47796315674: el control D-198 paró en 2016-06 sin decir por qué; 2019-11 también difería y 14 provincias pasaron a APARTADAS): el control compara las CINCO tablas (no se detiene en la primera) y, SIEMPRE (también si pasa), vuelca al resumen del job y a stderr el diagnóstico: versiones del entorno (Python, shapely+GEOS, geopandas, pyproj, pyogrio), tabla por tabla sha real/esperado, las filas APARTADA del informe de provincias con su `motivo`, y para cada una el nº de secciones y la población (nueva y la de T-364) y las 5 provincias-elección con mayor diferencia de población respecto a T-364. Solo lee del temporal; nada se deja fuera; el D-198 sigue igual (exit 1, no copia nada). Un fallo del diagnóstico nunca cambia el resultado.
# CAMBIOS: 1.3.4: T-599 (ensayo 47773874520: ModuleNotFoundError shapely con requirements.lock ya instalado): en el runner pip instala en el sitio del usuario («Defaulting to user installation») y `python3 -I` lo ignora; las dos llamadas a poblacion_seccion_historica.py (necesita geopandas/shapely) pasan de `-I` a `-E` (sigue ignorando PYTHON*, conserva el sitio del usuario). fuente_r2.py sigue con `-I` (sin dependencias). El resto, idéntico.
# CAMBIOS: 1.3.3: T-599 (ensayo 47727356252, D-198): 29005.csv solo sale de R2 (clave 29005_82ec11d6a428.csv del índice, sha256 del índice); sin objeto o sin credenciales (rc 3) PARA con aviso (exit 1) y NUNCA prueba el INE vivo (el runner no valida su certificado: falló en TLS). Sube la pieza P76 desde el release fuente-ine-padron-29005.
# CAMBIOS: 1.3.2: T-599 (ensayo 47720959235, D-198): los votos del Observatorio (nazioenbehatokia/<ruta>) se toman PRIMERO de R2 con la huella del índice (patrón 1mun00/T-448); el sitio vivo sirvió otro contenido en nac22 (e3af4dab… != 0e144f90…) y solo queda como alternativa si R2 no tiene el objeto o faltan credenciales (rc 3), siempre con sha256 fail-closed.
# CAMBIOS: 1.3.1: T-599 2e (D-198): 29005.csv (padrón municipal; el INE cambió la tabla: 82ec11d6…, 28.262.006 B) se toma de R2 como las demás, con el sha256 del ÍNDICE (orchestracion/fuentes_r2.json), no uno fijo aquí; hasta que P76 lo suba a R2 (rc 3) se prueba el INE y, sin su certificado, falla cerrado. Las sumas de T-364 fijan el 29005 antiguo: se pasa tras ellas una línea con la huella actual del índice (la herramienta 1.2.0 no cambia). Control de identidad ANTES de dejar nada en la carpeta destino: las tablas se generan en un directorio temporal y se comparan las CINCO con las de los contratos (= las de T-364, herramienta 1.2.0); si alguna cambia, se borra lo temporal y PARA (exit 1) con el aviso D-198 (decide el propietario), sin resultados parciales. Corre en la primera ejecución real del ensayo (el test con los insumos reales se salta en CI). 1.3.0: T-599 (ensayo de P00, run 47591188393): el runner no valida el certificado del INE (no manda el intermedio FNMT) y el `curl` directo a ine.es
#   fallaba con «unable to get local issuer certificate». Cada fuente que tiene entrada en orchestracion/fuentes_r2.json (el seccionado del año, los de los donantes,
#   30832.csv y indicadores_seccion_censal_csv.zip) se toma PRIMERO de R2 (herramientas/fuente_r2.py, que verifica el sha256 del índice); solo si R2 no la tiene o no hay
#   credenciales (rc 3) se prueba el INE, y cualquier otro código falla cerrado. Nunca se desactiva TLS. (1.3.1: 29005.csv ya va también primero a R2.)
# CAMBIOS: 1.2.0: T-448 (D-202): 1mun00.csv se baja primero de R2 (herramientas/fuente_r2.py, clave e índice de
#   orchestracion/fuentes_r2.json) en vez de la Release; sin objeto o sin credenciales (rc 3), del INE; huella igual.
#   1.1.0: T-448 (D-185/D-197): en 2011-11 baja también 1mun00.csv (total municipal del Censo 2011, para
#   `contrato --total-municipal`): primero de la release espejo declarada en
#   configuracion/historico_epoca/total_municipal_censo_2011.json (`espejo`), si existe; si no, del INE; sha256 y bytes
#   contra esa declaración (falla cerrado).
#   1.0.0: fichero nuevo (tabla de población de T-358 o de T-364).
# MOTIVO: T-365 (D-125). Baja las fuentes de una elección y provincia del histórico por época y comprueba su sha256 contra el
#   contrato versionado (configuracion/historico_epoca/contrato_<AAAA_MM>.json). Falla si una huella no coincide.
#   Desde la sesión cloud (16-11) bajan www.ine.es y nazioenbehatokia.eus (HTTP 200); R2 solo desde Actions (secretos).
# USO: bash archivo/docs/ESTUDIOS/T365_HISTORICO_POR_EPOCA/bajar_fuentes.sh 2019-11 22 DESTINO
#   Después: python herramientas/contrato_historico_epoca.py cadena --eleccion 2019-11 --territorio nac22 --fuentes DESTINO
set -euo pipefail
E="${1:?elección AAAA-MM}"; CPRO="${2:?provincia 2 cifras}"; D="${3:?carpeta destino}"
RAIZ="$(cd "$(dirname "$0")/../../../.." && pwd)"
C="$RAIZ/motor/configuracion/historico_epoca/contrato_${E/-/_}.json"
mkdir -p "$D"
leer() { python3 -c "import json,sys;c=json.load(open(sys.argv[1]));print(eval(sys.argv[2]))" "$C" "$1"; }
bajar() {  # url destino sha256 [nombre en fuentes_r2.json: primero R2] [solo_r2: sin R2 PARA, no se prueba el INE]
  if [[ -f "$2" ]] && [[ "$(sha256sum "$2" | cut -d' ' -f1)" == "$3" ]]; then echo "ya está: $2"; return; fi
  if [[ -n "${4:-}" ]]; then
    rc=0; python3 -I "$RAIZ/motor/herramientas/fuente_r2.py" bajar "$4" "$2" || rc=$?
    if [[ "$rc" == 0 ]]; then
      got=$(sha256sum "$2" | cut -d' ' -f1)
      [[ "$got" == "$3" ]] || { echo "ERROR sha256 $2 (R2): $got != $3" >&2; exit 1; }
      echo "OK $2 (R2 $4)"; return
    elif [[ "$rc" != 3 ]]; then
      echo "ERROR R2 $4 (rc $rc)" >&2; exit 1
    fi
    if [[ -n "${5:-}" ]]; then
      echo "ERROR D-198: R2 sin $4 (rc 3: sin objeto o sin credenciales) y esta fuente no se prueba en el INE vivo: sube la pieza con P76 (release espejo) y relanza" >&2; exit 1
    fi
    echo "R2 sin $4 (rc 3: sin objeto o sin credenciales): se prueba el INE" >&2
  fi
  code=$(curl -sS -L -o "$2" -w "%{http_code}" "$1" || true)
  [[ "$code" == "200" ]] || { echo "ERROR HTTP $code: $1" >&2; exit 1; }
  got=$(sha256sum "$2" | cut -d' ' -f1)
  [[ "$got" == "$3" ]] || { echo "ERROR sha256 $2: $got != $3" >&2; exit 1; }
  echo "OK $2"
}
bajar "$(leer "c['seccionado']['origen_url']")" "$D/$(leer "c['seccionado']['fichero']")" "$(leer "c['seccionado']['sha256']")" "$(leer "c['seccionado']['fichero']")"
RUTA="$(leer "c['provincias']['$CPRO']['votos']['ruta']")"
mkdir -p "$D/nazioenbehatokia/$(dirname "$RUTA")"
bajar "https://nazioenbehatokia.eus/$RUTA" "$D/nazioenbehatokia/$RUTA" "$(leer "c['provincias']['$CPRO']['votos']['sha256']")" "nazioenbehatokia/$RUTA"
# Población por sección: la tabla del contrato se reconstruye desde las fuentes del INE con la herramienta declarada en
# c['poblacion']['origen'] (hoy T-358; T-364 la sustituirá). Huellas de las fuentes en el propio contrato.
bajar https://www.ine.es/jaxiT3/files/t/es/csv_bdsc/30832.csv "$D/30832.csv" "$(leer "c['poblacion']['fuentes']['30832.csv']")" 30832.csv
bajar https://www.ine.es/censos2011_datos/indicadores_seccion_censal_csv.zip "$D/indicadores_seccion_censal_csv.zip" \
  "$(leer "c['poblacion']['fuentes']['indicadores_seccion_censal_csv.zip']")" indicadores_seccion_censal_csv.zip
if [[ "$E" == "2011-11" ]]; then
  TM="$RAIZ/motor/configuracion/historico_epoca/total_municipal_censo_2011.json"
  tm() { python3 -c "import json,sys;d=json.load(open(sys.argv[1]));print(eval(sys.argv[2]))" "$TM" "$1"; }
  F1="$D/$(tm "d['fuente']['fichero']")"; SHA1="$(tm "d['fuente']['sha256']")"; B1="$(tm "d['fuente']['bytes']")"
  if ! [[ -f "$F1" && "$(sha256sum "$F1" | cut -d' ' -f1)" == "$SHA1" ]]; then
    rc=0; python3 -I "$RAIZ/motor/herramientas/fuente_r2.py" bajar "$(tm "d['fuente']['fichero']")" "$F1" || rc=$?
    if [[ "$rc" == 0 ]]; then
      echo "OK $F1 (R2 $(tm "d['espejo']['clave']"))"
    elif [[ "$rc" == 3 ]]; then
      bajar "$(tm "d['fuente']['url']")" "$F1" "$SHA1"
    else
      echo "ERROR R2 $F1 (rc $rc)" >&2; exit 1
    fi
  else
    echo "ya está: $F1"
  fi
  [[ "$(stat -c %s "$F1")" == "$B1" ]] || { echo "ERROR bytes $F1" >&2; exit 1; }
fi
TABLA="$D/$(leer "c['poblacion']['fichero']")"
if [[ "$(leer "c['poblacion']['origen']")" == T-364* ]]; then
  # T-364 (D-128, #840): padrón municipal 29005 y los seccionados de 2015, 2016, 2019 y 2020 (huellas de T-357/T-364)
  SHA29005="$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['fuentes']['29005.csv']['sha256'])" "$RAIZ/motor/orchestracion/fuentes_r2.json")"
  bajar https://www.ine.es/jaxiT3/files/t/es/csv_bdsc/29005.csv "$D/29005.csv" "$SHA29005" 29005.csv solo_r2
  mkdir -p "$D/seccionados"
  for y in 2012 2015 2016 2019 2020 2021 2022; do  # 1.3.6: los del año (2015, 2016, 2019, 2020) y los donantes de geometría de T-364b (2012, 2021, 2022)
    sha=$(awk -v f="seccionado_$y.zip" '$3 ~ f"$" {print $1; exit}' "$RAIZ/archivo/docs/ESTUDIOS/T357_PADRON_SECCION_2011_2020/SHA256SUMS.txt" "$RAIZ/archivo/docs/ESTUDIOS/T364_POBLACION_SECCION_INTERPOLADA/SHA256SUMS.txt")
    [[ -n "$sha" ]] || { echo "ERROR sin huella del seccionado $y en las sumas de T-357/T-364" >&2; exit 1; }
    bajar "https://www.ine.es/prodyser/cartografia/seccionado_$y.zip" "$D/seccionados/seccionado_$y.zip" "$sha" "seccionado_$y.zip"
  done
  # 1.3.8 (T-781): donante Censo 2011 (solo si el contrato lo lista; `_donantes` lo busca en seccionados/; el control D-198 solo lee `seccionado_*.zip`)
  CENSO="cartografia_censo2011_nacional.zip"
  SHA_CENSO="$(leer "next((d['sha256'] for d in c['seccionado'].get('donantes', []) if d['fichero'] == '$CENSO'), '')")"
  if [[ -n "$SHA_CENSO" ]]; then
    bajar "$(leer "next(d['origen_url'] for d in c['seccionado']['donantes'] if d['fichero'] == '$CENSO')")" "$D/seccionados/$CENSO" "$SHA_CENSO" "$CENSO" solo_r2
  fi
  # Control de identidad (D-198) ANTES de dejar nada en $D: se genera en un directorio temporal y se comparan las CINCO tablas con las de los contratos (= T-364);
  # si alguna difiere (el INE habría revisado datos antiguos) se borra lo temporal y se PARA sin resultados parciales.
  CTRL="$(mktemp -d "${TMPDIR:-/tmp}/ddd_control_t364.XXXXXX")"
  trap 'rm -rf "${CTRL:?}"' EXIT
  # La herramienta verifica 29005.csv contra las sumas (la última manda): las de T-364 fijan la tabla ANTIGUA; se añade una línea con la huella ACTUAL del índice,
  # sin tocar el histórico de T-364. Sin esto la herramienta para con «sha256 distinto» antes de generar y el control nunca llega a comparar las cinco tablas.
  python3 -c "import json,sys;f=json.load(open(sys.argv[1]))['fuentes']['29005.csv'];print(f['sha256']+'  '+str(f['bytes'])+'  '+f['origen_url'])" "$RAIZ/motor/orchestracion/fuentes_r2.json" > "$CTRL/sumas_29005.txt"
  mkdir "$CTRL/tablas"
  python3 -E "$RAIZ/motor/herramientas/poblacion_seccion_historica.py" --atlas "$D/30832.csv" --censo "$D/indicadores_seccion_censal_csv.zip" \
    --oficial "$D/29005.csv" --seccionados "$D/seccionados" --sumas "$RAIZ/archivo/docs/ESTUDIOS/T357_PADRON_SECCION_2011_2020/SHA256SUMS.txt" \
    "$RAIZ/archivo/docs/ESTUDIOS/T364_POBLACION_SECCION_INTERPOLADA/SHA256SUMS.txt" "$CTRL/sumas_29005.txt" --salida "$CTRL/tablas"
  : > "$CTRL/shas.tsv"; DISTINTAS=0
  for cj in "$RAIZ"/motor/configuracion/historico_epoca/contrato_20*.json; do
    [[ "$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['poblacion']['origen'])" "$cj")" == T-364* ]] || continue
    fich="$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['poblacion']['fichero'])" "$cj")"
    esp="$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['poblacion']['sha256'])" "$cj")"
    real="$(sha256sum "$CTRL/tablas/$fich" 2>/dev/null | cut -d' ' -f1 || true)"
    printf '%s\t%s\t%s\n' "$fich" "${real:-ausente}" "$esp" >> "$CTRL/shas.tsv"
    [[ "$real" == "$esp" ]] || { DISTINTAS=$((DISTINTAS + 1)); echo "ERROR control D-198: $fich da ${real:-ausente}, el contrato (T-364) $esp. PARAR e informar al Coordinador (decide el propietario); no se deja ningún resultado" >&2; }
  done
  # 1.3.5: diagnóstico (solo lectura del temporal; si falla no cambia el resultado). Entorno + las cinco tablas + APARTADAS con su motivo + mayores diferencias con T-364.
  {
    echo "## Control D-198 de las tablas de población (diagnóstico)"
    echo "### Entorno"
    # Un script en el temporal (no `-c`): con `-c` el directorio actual, la carpeta de datos, entraría en sys.path
    cat > "$CTRL/versiones.py" <<'PY'
import sys, shapely, geopandas, pyproj, pyogrio
print('Python', sys.version.split()[0], '| shapely', shapely.__version__, 'GEOS', shapely.geos_version_string, '| geopandas', geopandas.__version__,
      '| pyproj', pyproj.__version__, 'PROJ', pyproj.proj_version_str, '| pyogrio', pyogrio.__version__, 'GDAL', pyogrio.__gdal_version_string__)
PY
    python3 -E "$CTRL/versiones.py" 2>/dev/null || echo "versiones de shapely/geopandas/pyproj/pyogrio no disponibles"
    python3 -I - "$CTRL/shas.tsv" "$CTRL/tablas/informe_provincias.csv" "$RAIZ/archivo/docs/ESTUDIOS/T364_POBLACION_SECCION_INTERPOLADA/informe_provincias.csv" <<'PY' || echo "diagnóstico no disponible"
import csv, sys
shas, nuevo, viejo = sys.argv[1:4]
print("### Tablas (sha256 real / esperado por el contrato)")
for l in open(shas, encoding="utf-8"):
    f, r, e = l.rstrip("\n").split("\t")
    print(f"- {f}: {'IGUAL' if r == e else 'DISTINTA'} {r[:8]} / {e[:8]}")
def leer(p):
    return {(r["elección"], r["provincia"]): r for r in csv.DictReader(open(p, encoding="utf-8"))}
try:
    N, V = leer(nuevo), leer(viejo)
    if not N or not all("estado" in r for r in N.values()):
        raise ValueError("vacío o sin columnas")
except Exception as ex:  # informe ilegible (p. ej. simulado): se dice y se sigue
    print("informe de provincias no legible:", type(ex).__name__); sys.exit(0)
ent = lambda x: int(x or 0)
print("### Provincias APARTADAS en esta ejecución (secciones y población: nueva | T-364)")
for k in sorted(N):
    r = N[k]
    if r.get("estado") != "APARTADA":
        continue
    v = V.get(k, {})
    print(f"- {k[0]} prov {k[1]}: {r['secciones']} secc, {r['población']} hab | T-364: {v.get('secciones', '?')} secc, {v.get('población', '?')} hab, estado {v.get('estado', '?')} | motivo: {(r.get('motivo') or '')[:400]}")
dif = []
for k, r in N.items():
    v = V.get(k)
    if v and r.get("estado") == "ok" and v.get("estado") == "ok":
        dif.append((abs(ent(r["población"]) - ent(v["población"])), k, ent(r["población"]), ent(v["población"]), ent(r["secciones"]), ent(v["secciones"])))
print("### 5 provincias-elección con mayor diferencia de población frente a T-364 (ok en ambas)")
for d, k, pn, pv, sn, sv in sorted(dif, reverse=True)[:5]:
    print(f"- {k[0]} prov {k[1]}: {pn} vs {pv} hab ({pn - pv:+d}), {sn} vs {sv} secc")
if not any(d for d, *_ in dif):
    print("- ninguna diferencia de población en las provincias ok")
PY
  } 2>&1 | tee -a "${GITHUB_STEP_SUMMARY:-/dev/null}" >&2 || true
  [[ "$DISTINTAS" == 0 ]] || exit 1
  cp -p "$CTRL"/tablas/* "$D"/
  rm -rf "${CTRL:?}"; trap - EXIT
elif [[ "$(leer "c['poblacion']['origen']")" == T-358* ]]; then
  python3 -E "$RAIZ/motor/herramientas/poblacion_seccion_historica.py" --atlas "$D/30832.csv" --censo "$D/indicadores_seccion_censal_csv.zip" \
    --sumas "$RAIZ/archivo/docs/ESTUDIOS/T357_PADRON_SECCION_2011_2020/SHA256SUMS.txt" --tabla "$TABLA" --informe "$D/informe_provincias.csv"
fi
got=$(sha256sum "$TABLA" | cut -d' ' -f1)
[[ "$got" == "$(leer "c['poblacion']['sha256']")" ]] || { echo "ERROR sha256 tabla de población: $got (esperado el del contrato = T-364). D-198: PARAR e informar al Coordinador; si cambia, el INE habrá revisado datos antiguos y lo decide el propietario" >&2; exit 1; }
echo "Fuentes de $E/$CPRO listas en $D"
