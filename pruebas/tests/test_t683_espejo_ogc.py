# VERSIÓN: 1.1.8
# CAMBIOS: 1.1.8 M-A8-05 (auditoría 18-12-2026): marca «# foto: 2026-12-18 motivo» en las funciones que el guardián T-728 listaba en foto_vivo_pendientes.json (caducaba el 2027-01-15); sin cambio de lógica de las aserciones.
# CAMBIOS: 1.1.7 (T-762 5/5): `cobertura --escribir` escribe la tabla en archivo/docs/ESTUDIOS/T683_ESPEJO_INE/ (ruta literal; antes, en docs/ESTUDIOS/, que ya no existe).
# CAMBIOS: 1.1.6 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
# CAMBIOS: 1.1.5 (T-711b): `IndexarEdicion` parte de una copia del índice con las ediciones 2023 y 2024 PENDIENTES (huellas `null`), no del índice vivo: ahora que 2023 y 2024 están indexadas con sus huellas reales, el índice vivo ya no sirve de base para probar que `indexar` rellena una edición pendiente. 1.1.4 (T-722, revisión): sin tocar motor/herramientas/espejo_ine_ogc.py (su sha256 está fijado en el guion del Mac): la fecha de «foto» va a mano en el .md. Reproducción: reproducción sintética de dafcd190 (nac28 y nac29 pasan a 2025: la cifra fija antigua falla y los invariantes pasan) y control negativo. 1.1.3 (T-722): `Ediciones` ya no fija cuentas por edición ni compara la tabla .md con el catálogo vivo (cada cierre de lote las rompía): solo invariantes vivos (71 territorios, sin hueco, ediciones usadas declaradas, suma 71) y el recuento y la tabla sobre un catálogo sintético. 1.1.2 (re-revisión de #1288): la provincia bajada del INE para comparar con un asset ya subido sin manifiesto se valida (respuesta incompleta que el INE sigue dando = para). 1.1.1 (revisión de #1288): manifiesto aplanado sin `sed \n` (sed tipo BSD simulado), SOLO_BAJAR, asset ya subido sin MANIFIESTO publicado (comparar con el INE o parar). 1.1.0 (T-683c): ediciones de seccionado: tabla territorio → edición sin huecos (literales independientes: aut03 → 2023, aut09 → 2024), `añadir-edicion`, `indexar`/`traer` por edición, la adquisición lee el release de cada edición, el guion del Mac con EDICION y con la regla del timeStamp (solo cambia el valor de primer nivel), comparación con un MANIFIESTO escrito por Windows, `for x in $VAR` (zsh no divide). 1.0.2 (también: huella normalizada compartida (sin timeStamp) en indexar, el Mac no soporta la regla del timeStamp, diagnóstico de NO_DETERMINISTA y SOLO_PROVINCIA): completitud de cada provincia (paginada, numberMatched, numberReturned) en el guion del Mac y en `indexar`. 1.0.1: revisión de #1237 sobre el guion 1.0.1: fallo al listar el release, asset nuevo contra el manifiesto publicado, token fuera de los argumentos de curl. 1.0.0: fichero nuevo (T-683 (ii)): espejo de las respuestas OGC del INE y del padrón con huella; espejo disponible, sin pieza, huella distinta, padrón en gzip, guion del Mac con curl/gh simulados, traer/indexar.
# ANTERIOR: archivo/legacy/tests/test_t683_espejo_ogc_v1.1.7_20261218.py
# ANTERIOR (1.1.7): archivo/legacy/tests/test_t683_espejo_ogc_v1.1.6_20261208.py
# ANTERIOR (1.1.6): archivo/legacy/tests/test_t683_espejo_ogc_v1.1.4_20261203.py
"""T-683 (ii): la adquisición prueba primero el espejo (release) y después el OGC, y verifica siempre el sha256 del índice."""
import gzip
import hashlib
import io
import json
import re
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from herramientas import adquirir_fuentes_oficiales as aq
from herramientas import espejo_ine_ogc as esp

URL = "https://www.ine.es/geoserver/ogc/features/v1/x/items?CPRO=42"
CUERPO = b'{"type": "FeatureCollection", "features": [{"id": "4200101001"}]}'
SHA = hashlib.sha256(CUERPO).hexdigest()  # fuente independiente: sha256 del literal de arriba


def indice(sha=SHA):
    return {"repositorio": "o/r", "release_tag": "fuente-t", "piezas": {URL: {"asset": "secciones_2025_42.geojson", "sha256": sha, "bytes": len(CUERPO), "url": URL}}}


class OGC:
    """Sustituto del OGC del INE: cuenta llamadas."""

    def __init__(self, cuerpo=CUERPO):
        self.cuerpo, self.llamadas = cuerpo, 0

    def __call__(self, url):
        self.llamadas += 1
        return self.cuerpo


class FetchConEspejo(unittest.TestCase):
    def setUp(self):
        self._orig = aq.live_fetch

    def tearDown(self):
        aq.live_fetch = self._orig

    def _fetch(self, ine, asset, **kw):
        aq.live_fetch = ine
        return aq.fetch_con_espejo(URL, descargar=lambda u: asset(u), **kw)

    def test_espejo_disponible_no_llama_al_ogc(self):
        ine = OGC(b"otra cosa")
        vistos = []
        datos = self._fetch(ine, lambda u: vistos.append(u) or CUERPO, indice=indice())
        self.assertEqual(datos, CUERPO)
        self.assertEqual(ine.llamadas, 0)
        self.assertEqual(vistos, ["https://github.com/o/r/releases/download/fuente-t/secciones_2025_42.geojson"])

    def test_espejo_sin_la_pieza_va_al_ogc(self):
        ine = OGC()
        self.assertEqual(self._fetch(ine, lambda u: None, indice=indice()), CUERPO)
        self.assertEqual(ine.llamadas, 1)

    def test_espejo_inaccesible_va_al_ogc(self):
        def caido(u):
            raise OSError("sin red")
        ine = OGC()
        self.assertEqual(self._fetch(ine, caido, indice=indice()), CUERPO)
        self.assertEqual(ine.llamadas, 1)

    def test_huella_distinta_en_el_espejo_para(self):
        ine = OGC()
        with self.assertRaisesRegex(RuntimeError, "ESPEJO_HUELLA_DISTINTA"):
            self._fetch(ine, lambda u: CUERPO + b" ", indice=indice())
        self.assertEqual(ine.llamadas, 0)

    def test_huella_distinta_en_el_ogc_para(self):
        with self.assertRaisesRegex(RuntimeError, "OGC_HUELLA_DISTINTA"):
            self._fetch(OGC(CUERPO + b" "), lambda u: None, indice=indice())

    def test_pieza_pendiente_sin_huella_va_al_ogc_sin_mirar_el_espejo(self):
        ine = OGC()
        self.assertEqual(self._fetch(ine, lambda u: self.fail("no debe pedir el espejo"), indice=indice(sha=None)), CUERPO)

    def test_url_fuera_del_indice_va_al_ogc(self):
        ine = OGC()
        aq.live_fetch = ine
        self.assertEqual(aq.fetch_con_espejo("https://www.ine.es/otra", indice=indice(), descargar=lambda u: self.fail("no")), CUERPO)

    def test_padron_del_espejo_se_abre_del_gzip_y_verifica_el_contenido(self):
        crudo = b"Secciones;Periodo;Total\n0100101001;2025;5\n"
        zip_bytes = gzip.compress(crudo, mtime=0)
        ficha = {"asset": "padron_65034.csv.gz", "sha256": hashlib.sha256(zip_bytes).hexdigest(), "bytes": len(zip_bytes), "url": URL,
                 "compresion": "gzip", "contenido_sha256": hashlib.sha256(crudo).hexdigest()}
        ind = {"repositorio": "o/r", "release_tag": "fuente-t", "piezas": {URL: ficha}}
        ine = OGC(b"no se pide")
        self.assertEqual(self._fetch(ine, lambda u: zip_bytes, indice=ind), crudo)
        self.assertEqual(ine.llamadas, 0)
        # contenido del gzip que no es el del índice → para
        mala = dict(ficha, contenido_sha256="0" * 64)
        with self.assertRaisesRegex(RuntimeError, "ESPEJO_HUELLA_DISTINTA"):
            self._fetch(ine, lambda u: zip_bytes, indice={"repositorio": "o/r", "release_tag": "t", "piezas": {URL: mala}})
        # sin la pieza en el espejo: INE, verificado contra el contenido (no contra el gzip)
        self.assertEqual(self._fetch(OGC(crudo), lambda u: None, indice=ind), crudo)
        with self.assertRaisesRegex(RuntimeError, "OGC_HUELLA_DISTINTA"):
            self._fetch(OGC(crudo + b"x"), lambda u: None, indice=ind)

    def test_asset_real_por_http_y_404(self):
        class H(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path.endswith("secciones_2025_42.geojson"):
                    self.send_response(200); self.send_header("Content-Length", str(len(CUERPO))); self.end_headers(); self.wfile.write(CUERPO)
                else:
                    self.send_response(404); self.end_headers()

            def log_message(self, *a):
                pass

        srv = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        base = f"http://127.0.0.1:{srv.server_port}"
        self.assertEqual(aq._descargar_asset(f"{base}/secciones_2025_42.geojson"), CUERPO)
        self.assertIsNone(aq._descargar_asset(f"{base}/no_existe.geojson"))
        ine = OGC(b"no se pide")
        aq.live_fetch = ine
        self.assertEqual(aq.fetch_con_espejo(URL, indice=indice(), base_assets=base), CUERPO)
        self.assertEqual(ine.llamadas, 0)


class HuellaNormalizada(unittest.TestCase):
    """UNA función compartida (espejo_ine_ogc.huella_normalizada): sin la clave de primer nivel timeStamp, nada más."""

    @staticmethod
    def _resp(ts="2026-12-02T17:31:15.699Z", **extra):
        doc = {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"CPRO": "01", "CUSEC": "0100101001", "timeStamp": "interno"}}],
               "numberMatched": 1, "numberReturned": 1, "timeStamp": ts}
        doc.update(extra)
        return json.dumps(doc).encode()

    def test_dos_respuestas_que_solo_difieren_en_el_timestamp_de_primer_nivel_dan_la_misma_huella(self):
        a, b = self._resp("2026-12-02T17:31:15.699Z"), self._resp("2026-12-02T17:31:20.032Z")
        self.assertNotEqual(hashlib.sha256(a).hexdigest(), hashlib.sha256(b).hexdigest())
        self.assertEqual(esp.huella_normalizada(a), esp.huella_normalizada(b))

    def test_cualquier_otra_diferencia_cambia_la_huella(self):
        base = esp.huella_normalizada(self._resp())
        self.assertNotEqual(base, esp.huella_normalizada(self._resp(links=[{"rel": "next"}])))   # timeStamp y un campo más
        self.assertNotEqual(base, esp.huella_normalizada(self._resp().replace(b"0100101001", b"0100101009")))  # un dato de una feature
        self.assertNotEqual(base, esp.huella_normalizada(self._resp().replace(b'"interno"', b'"otro"')))  # timeStamp ANIDADO: no se ignora
        self.assertNotEqual(base, esp.huella_normalizada(self._resp().replace(b'"numberMatched": 1', b'"numberMatched": 1.0')))  # el número tal como viene
        d = json.loads(self._resp()); d["features"].append(d["features"][0])
        self.assertNotEqual(base, esp.huella_normalizada(json.dumps(d).encode()))
        sin = json.loads(self._resp()); sin.pop("timeStamp")
        self.assertEqual(base, esp.huella_normalizada(json.dumps(sin).encode()))  # sin timeStamp: la misma huella (solo se quita esa clave)

    def test_no_es_json_o_no_es_un_objeto_lanza_valueerror(self):
        for malo in (b"<?xml version='1.0'?><x/>", b"[1, 2]", b'{"cortado": ', b"\xff\xfe"):
            with self.assertRaises(ValueError):
                esp.huella_normalizada(malo)


class IndiceReal(unittest.TestCase):
    def test_52_provincias_mas_el_padron(self):
        doc = json.loads(esp.INDICE.read_text(encoding="utf-8"))
        self.assertEqual([p["cpro"] for p in doc["piezas"]], [f"{n:02d}" for n in range(1, 53)] + ["padron"])
        self.assertEqual(doc["release_tag"], "fuente-ine-ogc-secciones-2025")
        soria = next(p for p in doc["piezas"] if p["cpro"] == "42")
        # URL literal medida con la adquisición (CPRO='42', colección Secciones_2025)
        self.assertEqual(soria["url"], "https://www.ine.es/geoserver/ogc/features/v1/collections/WMS_INE_SECCIONES_G01%3ASecciones_2025/items?f=application%2Fgeo%2Bjson&filter=CPRO%3D%2742%27&filter-lang=cql2-text&limit=10000")
        self.assertEqual(len({p["url"] for p in doc["piezas"]}), 53)
        padron = doc["piezas"][-1]
        self.assertEqual((padron["url"], padron["compresion"], padron["asset"]), ("https://www.ine.es/jaxiT3/files/t/csv_bdsc/65034.csv", "gzip", "padron_65034.csv.gz"))

    def test_el_indice_fusionado_declara_las_mismas_urls_que_genera_la_adquisicion(self):
        fusionado = json.loads(esp.INDICE.read_text(encoding="utf-8"))
        generado = esp.generar_indice(2025)
        self.assertEqual([(p["cpro"], p["asset"], p["url"]) for p in fusionado["piezas"]], [(p["cpro"], p["asset"], p["url"]) for p in generado["piezas"]])

    def test_cargar_indice_real_o_ausente(self):
        self.assertEqual(len(aq.cargar_indice_espejo()["piezas"]), 53 + 52 + 52)  # 2025 con el padrón, 2023 y 2024
        self.assertEqual(aq.cargar_indice_espejo(Path("/no/existe.json"))["piezas"], {})

    def test_la_herramienta_solo_usa_la_biblioteca_estandar(self):
        # se ejecuta en el Mac sin instalar nada: ningún import de nivel superior fuera de la biblioteca estándar
        import ast
        arbol = ast.parse(Path(esp.__file__).read_text(encoding="utf-8"))
        modulos = {n.names[0].name.split(".")[0] for n in arbol.body if isinstance(n, ast.Import)} | {n.module.split(".")[0] for n in arbol.body if isinstance(n, ast.ImportFrom) and n.module}
        self.assertLessEqual(modulos, set(sys.stdlib_module_names))


SCRIPT = Path(esp.__file__).resolve().parents[2] / "archivo" / "docs" / "ESTUDIOS" / "T683_ESPEJO_INE" / "espejo_mac.sh"

CURL = r"""#!/bin/sh
E="$STUB_ESTADO"
out=""; data=""; url=""
echo "$*" >> "$E/argumentos_curl"
while [ $# -gt 0 ]; do
  case "$1" in
    -o) out="$2"; shift 2 ;;
    --data-binary) data="${2#@}"; shift 2 ;;
    -H) [ "$2" = "@-" ] && cat > "$E/cabecera_stdin"; shift 2 ;;
    -X|-A|--max-time) shift 2 ;;
    -*) shift ;;
    *) url="$1"; shift ;;
  esac
done
if [ -n "$data" ]; then
  nombre="${url##*name=}"
  [ "$nombre" = "$STUB_FALLA_SUBIDA" ] && exit 22
  id=$(( $(wc -l < "$E/assets.txt") + 100 ))
  cp "$data" "$E/blob_$id"
  echo "$nombre $id $(wc -c < "$data" | tr -d ' ') sha256:$(shasum -a 256 "$data" | cut -d' ' -f1)" >> "$E/assets.txt"
  echo "$nombre" >> "$E/subidas.txt"
  exit 0
fi
cpro=$(echo "$url" | sed -n 's/.*CPRO%3D%27\([0-9]*\)%27.*/\1/p')
echo x >> "$E/llamadas_${cpro:-padron}"
n=$(wc -l < "$E/llamadas_${cpro:-padron}" | tr -d ' ')
[ -n "$cpro" ] && [ "$cpro" = "$STUB_FALLA_CPRO" ] && [ "$n" -le "${STUB_FALLOS:-99}" ] && exit 22
if [ -z "$cpro" ]; then printf 'Secciones;Periodo;Total\n0100101001;2025;5\n' > "$out"; exit 0; fi
[ "$cpro" = "$STUB_HTML" ] && { printf '<!DOCTYPE html><html>en obras</html>' > "$out"; exit 0; }
[ "$cpro" = "$STUB_XML" ] && { printf '<?xml version="1.0"?><ServiceExceptionReport><ServiceException>fallo</ServiceException></ServiceExceptionReport>' > "$out"; exit 0; }
[ "$cpro" = "$STUB_CORTADO" ] && { printf '{"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"CPRO": "%s", "CU' "$cpro" > "$out"; exit 0; }
[ "$cpro" = "$STUB_DISTINTA" ] && { printf '{"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"CPRO": "%s", "revision": "nueva"}}]}' "$cpro" > "$out"; exit 0; }
if [ "$cpro" = "$STUB_TIMESTAMP" ]; then printf '{"type": "FeatureCollection", "timeStamp": "2026-12-02T10:00:%02dZ", "numberMatched": 1, "numberReturned": 1, "features": [{"type": "Feature", "properties": {"CPRO": "%s", "CUSEC": "%s00101001"}}]}' "$n" "$cpro" "$cpro" > "$out"; exit 0; fi
if [ "$cpro" = "$STUB_TS_MAS" ]; then printf '{"type": "FeatureCollection", "timeStamp": "2026-12-02T10:00:%02dZ", "numberMatched": 1, "numberReturned": 1, "features": [{"type": "Feature", "properties": {"CPRO": "%s", "CUSEC": "%s00101001", "revision": %s}}]}' "$n" "$cpro" "$cpro" "$n" > "$out"; exit 0; fi
if [ "$cpro" = "$STUB_TS_ANIDADO" ]; then printf '{"type": "FeatureCollection", "numberMatched": 1, "numberReturned": 1, "features": [{"type": "Feature", "properties": {"CPRO": "%s", "CUSEC": "%s00101001", "timeStamp": "2026-12-02T10:00:%02dZ"}}]}' "$cpro" "$cpro" "$n" > "$out"; exit 0; fi
[ "$cpro" = "$STUB_PAGINADA" ] && { printf '{"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"CPRO": "%s"}}], "links": [{"rel": "next", "href": "x"}]}' "$cpro" > "$out"; exit 0; }
[ "$cpro" = "$STUB_TRUNCADO" ] && { printf '{"type": "FeatureCollection", "numberMatched": 4700, "numberReturned": 1, "features": [{"type": "Feature", "properties": {"CPRO": "%s"}}]}' "$cpro" > "$out"; exit 0; }
[ "$cpro" = "$STUB_VACIO" ] && { printf '{"type": "FeatureCollection", "features": []}' > "$out"; exit 0; }
[ "$cpro" = "$STUB_OTRA" ] && { printf '{"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"CPRO": "99"}}]}' > "$out"; exit 0; }
if [ "$cpro" = "$STUB_NODET" ] && [ "$n" -ge 2 ]; then printf '{"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"CPRO": "%s", "llamada": %s}}]}' "$cpro" "$n" > "$out"; exit 0; fi
if [ "$cpro" = "$STUB_SINCONTEO" ]; then printf '{"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"CPRO": "%s", "CUSEC": "%s00101001"}}]}' "$cpro" "$cpro" > "$out"; exit 0; fi
printf '{"type": "FeatureCollection", "numberMatched": 1, "numberReturned": 1, "features": [{"type": "Feature", "properties": {"CPRO": "%s", "CUSEC": "%s00101001"}}]}' "$cpro" "$cpro" > "$out"
"""

GH = r"""#!/bin/sh
E="$STUB_ESTADO"
case "$*" in
  "auth status") exit 0 ;;
  "auth token") echo token-de-prueba ;;
  "api repos/jfmurciego/DiputadodeDistrito --jq .permissions.push") echo "${STUB_PUSH:-true}" ;;
  *"releases/tags/"*) [ -f "$E/release" ] && cat "$E/release" || exit 1 ;;
  *"-X POST repos/"*"/releases "*) echo 7 > "$E/release"; echo 7 ;;
  *"releases/assets/"*) id="${*##*/}"; cat "$E/blob_$id" ;;
  *"releases/7 --jq"*) [ -n "$STUB_FALLA_LISTA" ] && exit 1; cat "$E/assets.txt" ;;
  *) echo "gh simulado: llamada inesperada: $*" >&2; exit 9 ;;
esac
"""


def provincia(cpro: str) -> bytes:
    return ('{"type": "FeatureCollection", "numberMatched": 1, "numberReturned": 1, "features": [{"type": "Feature", "properties": {"CPRO": "%s", "CUSEC": "%s00101001"}}]}' % (cpro, cpro)).encode()


class GuionDelMac(unittest.TestCase):
    """Ejecuta el guion real con `curl`, `gh` y `sleep` simulados en ~/.local/bin de un HOME temporal (como en el Mac)."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self.home, ignore_errors=True))
        self.estado = self.home / "estado"
        self.estado.mkdir()
        (self.estado / "assets.txt").write_text("", encoding="utf-8")
        (self.estado / "subidas.txt").write_text("", encoding="utf-8")
        binarios = self.home / ".local" / "bin"
        binarios.mkdir(parents=True)
        for nombre, texto in (("curl", CURL), ("gh", GH), ("sleep", "#!/bin/sh\nexit 0\n")):
            (binarios / nombre).write_text(texto, encoding="utf-8")
            (binarios / nombre).chmod(0o755)

    def _ejecutar(self, **env):
        import os
        import subprocess
        entorno = {**os.environ, "HOME": str(self.home), "STUB_ESTADO": str(self.estado), "STUB_FALLA_SUBIDA": "", "STUB_FALLA_CPRO": "", "STUB_NODET": "", "STUB_HTML": "", "STUB_XML": "", "STUB_CORTADO": "", "STUB_VACIO": "", "STUB_OTRA": "", "STUB_DISTINTA": "", "STUB_FALLA_LISTA": "", "STUB_PAGINADA": "", "STUB_TRUNCADO": "", "STUB_SINCONTEO": "", "STUB_TIMESTAMP": "", "STUB_TS_MAS": "", "STUB_TS_ANIDADO": "", **env}
        return subprocess.run(["sh", str(SCRIPT)], env=entorno, capture_output=True, text=True, timeout=120)

    def _subidas(self):
        return [x for x in (self.estado / "subidas.txt").read_text(encoding="utf-8").split("\n") if x]

    def test_primera_pasada_sube_52_provincias_el_padron_y_el_manifiesto(self):
        r = self._ejecutar()
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        subidas = self._subidas()
        self.assertEqual(len(subidas), 54)
        self.assertEqual(subidas[-1], "MANIFIESTO.json")
        self.assertIn("padron_65034.csv.gz", subidas)
        man = json.loads((self.home / "ddd-espejo-ine" / "nuevo" / "MANIFIESTO.json").read_text(encoding="utf-8"))
        self.assertEqual([p["cpro"] for p in man["piezas"]], [f"{n:02d}" for n in range(1, 53)] + ["padron"])
        soria = next(p for p in man["piezas"] if p["cpro"] == "42")
        self.assertEqual((soria["sha256"], soria["bytes"]), (hashlib.sha256(provincia("42")).hexdigest(), len(provincia("42"))))
        indice = json.loads(esp.INDICE.read_text(encoding="utf-8"))
        self.assertEqual([p["url"] for p in man["piezas"]], [p["url"] for p in indice["piezas"]])  # mismas URL que el índice
        padron = man["piezas"][-1]
        crudo = b"Secciones;Periodo;Total\n0100101001;2025;5\n"
        self.assertEqual((padron["contenido_sha256"], padron["contenido_bytes"], padron["compresion"]), (hashlib.sha256(crudo).hexdigest(), len(crudo), "gzip"))
        self.assertIn(f"42 secciones_2025_42.geojson {soria['sha256']} {soria['bytes']}", r.stdout)
        self.assertIn("RESUMEN PARA PEGAR EN EL CHAT", r.stdout)
        self.assertEqual(len([x for x in (self.estado / "llamadas_42").read_text(encoding="utf-8").split("\n") if x]), 2)  # dos descargas por provincia

    def test_repetirlo_no_sube_ni_baja_nada_y_da_el_mismo_resumen(self):
        primera = self._ejecutar()
        self.assertEqual(primera.returncode, 0, primera.stderr)
        subidas = self._subidas()
        segunda = self._ejecutar()
        self.assertEqual(segunda.returncode, 0, segunda.stderr + segunda.stdout)
        self.assertEqual(self._subidas(), subidas)
        self.assertIn("ya estaba en el release", segunda.stdout)
        self.assertEqual(len([x for x in (self.estado / "llamadas_42").read_text(encoding="utf-8").split("\n") if x]), 2)  # no se volvió a bajar del INE
        resumen = lambda t: [l for l in t.split("\n") if l.startswith("42 secciones_2025_42") or l.startswith("padron ")]  # noqa: E731
        self.assertEqual(resumen(primera.stdout), resumen(segunda.stdout))

    def test_dos_bajadas_distintas_paran_con_no_determinista_y_no_suben_el_manifiesto(self):
        r = self._ejecutar(STUB_NODET="07")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("NO_DETERMINISTA CPRO=07", r.stderr)
        self.assertEqual(self._subidas(), [])

    def test_no_determinista_conserva_los_ficheros_y_diagnostica(self):
        r = self._ejecutar(STUB_NODET="07")
        self.assertNotEqual(r.returncode, 0)
        nuevo = self.home / "ddd-espejo-ine" / "nuevo"
        self.assertTrue((nuevo / "secciones_2025_07.geojson").is_file() and (nuevo / "secciones_2025_07.geojson.2").is_file())
        self.assertIn("DIAGNOSTICO NO_DETERMINISTA CPRO=07", r.stderr)
        self.assertIn("(c) features: descarga1=1 descarga2=1", r.stderr)
        self.assertIn("(b) el resto del contenido NO es identico", r.stderr)
        self.assertIn('"llamada": 2', r.stderr)  # primeros trozos distintos, recortados
        self.assertTrue((nuevo / "diagnostico_NO_DETERMINISTA_07.txt").is_file())
        self.assertEqual(self._subidas(), [])

    def test_el_guion_del_mac_acepta_que_solo_cambie_el_valor_del_timestamp_y_lo_anota(self):
        r = self._ejecutar(STUB_TIMESTAMP="07")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertIn("07: las dos descargas difieren SOLO en el valor de timeStamp", r.stdout)
        nuevo = self.home / "ddd-espejo-ine" / "nuevo"
        man = json.loads((nuevo / "MANIFIESTO.json").read_text(encoding="utf-8"))
        pieza = next(p for p in man["piezas"] if p["cpro"] == "07")
        self.assertEqual(pieza["comparacion_excluye"], "timeStamp")
        self.assertNotIn("comparacion_excluye", next(p for p in man["piezas"] if p["cpro"] == "08"))
        # se sube la PRIMERA descarga tal cual (timeStamp de la llamada 1) con su sha256 real
        primera = ('{"type": "FeatureCollection", "timeStamp": "2026-12-02T10:00:01Z", "numberMatched": 1, "numberReturned": 1, "features": [{"type": "Feature", "properties": {"CPRO": "07", "CUSEC": "0700101001"}}]}').encode()
        self.assertEqual(pieza["sha256"], hashlib.sha256(primera).hexdigest())
        self.assertEqual((nuevo / "secciones_2025_07.geojson").read_bytes(), primera)

    def test_el_timestamp_con_otro_cambio_o_anidado_sigue_siendo_no_determinista(self):
        for stub in ("STUB_TS_MAS", "STUB_TS_ANIDADO"):
            with self.subTest(stub):
                r = self._ejecutar(**{stub: "07"})
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("NO_DETERMINISTA CPRO=07", r.stderr)
                self.assertEqual(self._subidas(), [])
                nuevo = self.home / "ddd-espejo-ine" / "nuevo"
                self.assertTrue((nuevo / "secciones_2025_07.geojson").is_file() and (nuevo / "secciones_2025_07.geojson.2").is_file())
                for f in nuevo.glob("*"):
                    f.unlink()

    def test_una_edicion_nueva_usa_su_release_su_coleccion_y_no_baja_el_padron(self):
        r = self._ejecutar(EDICION="2023")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        subidas = self._subidas()
        self.assertEqual(len(subidas), 53)  # 52 provincias y el manifiesto, sin padrón
        self.assertEqual(subidas[-1], "MANIFIESTO.json")
        self.assertNotIn("padron_65034.csv.gz", subidas)
        self.assertEqual(subidas[0], "secciones_2023_01.geojson")
        man = json.loads((self.home / "ddd-espejo-ine" / "nuevo" / "MANIFIESTO.json").read_text(encoding="utf-8"))
        self.assertEqual(man["edicion"], 2023)
        indice = json.loads(esp.INDICE.read_text(encoding="utf-8"))
        extra = next(e for e in indice["ediciones_adicionales"] if e["edicion"] == 2023)
        self.assertEqual([(p["cpro"], p["asset"], p["url"]) for p in man["piezas"]], [(p["cpro"], p["asset"], p["url"]) for p in extra["piezas"]])
        self.assertIn("release fuente-ine-ogc-secciones-2023", r.stdout)
        self.assertNotIn("padron contenido_sha256", r.stdout)
        self.assertFalse((self.estado / "llamadas_padron").exists())

    def test_una_edicion_no_admitida_para_antes_de_tocar_nada(self):
        r = self._ejecutar(EDICION="2022")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("EDICION=2022 no vale", r.stderr)
        self.assertEqual(self._subidas(), [])
        self.assertFalse((self.estado / "llamadas_01").exists())

    def _comparar_con(self, texto_manifiesto, asset, huella, sed_bsd=True):
        import os
        import subprocess
        fuente = SCRIPT.read_text(encoding="utf-8")
        funcion = re.search(r"(?s)contra_manifiesto\(\) \{.*?\n\}\n", fuente).group(0)
        carpeta = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(carpeta, ignore_errors=True))
        (carpeta / "publicado.json").write_text(texto_manifiesto, encoding="utf-8")
        entorno = dict(os.environ)
        if sed_bsd:
            # sed de macOS (BSD): `\n` en el reemplazo de `s///` escribe una «n» literal, no un salto de línea; este sustituto lo imita (y delega el resto en el sed real)
            bin_ = carpeta / "bin"
            bin_.mkdir()
            (bin_ / "sed").write_text('#!/bin/sh\nfor a in "$@"; do case "$a" in *"}\\n"*|*"\\n"*) echo "sed BSD: \\n no es un salto de linea" >&2; exit 99 ;; esac; done\nexec /usr/bin/sed "$@"\n', encoding="utf-8")
            (bin_ / "sed").chmod(0o755)
            entorno["PATH"] = f"{bin_}:{entorno['PATH']}"
        return subprocess.run(["sh", "-c", 'fallo() { echo "ERROR: $1" >&2; exit 1; }\n' + funcion + f'\ncontra_manifiesto {asset} {huella}'], cwd=carpeta, capture_output=True, text=True, env=entorno)

    def test_el_manifiesto_del_mac_en_una_linea_se_compara_pieza_a_pieza_sin_sed_gnu(self):
        # el manifiesto que escribe este mismo guion: una pieza por línea; con un sed tipo BSD el aplanado no puede depender de `\n` en sed
        uno = '{\n  "edicion": 2023,\n  "piezas": [\n    {"cpro": "01", "asset": "secciones_2023_01.geojson", "url": "u", "sha256": "' + "ab" * 32 + '", "bytes": 1},\n    {"cpro": "02", "asset": "secciones_2023_02.geojson", "url": "u", "sha256": "' + "cd" * 32 + '", "bytes": 2}\n  ]\n}\n'
        self.assertEqual(self._comparar_con(uno, "secciones_2023_02.geojson", "cd" * 32).returncode, 0)
        r = self._comparar_con(uno, "secciones_2023_02.geojson", "ab" * 32)  # la huella de OTRA pieza no vale
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("ASSET_DISTINTO_DEL_MANIFIESTO", r.stderr)
        # el mismo manifiesto compactado en UNA sola línea (lo que dejaba el sed BSD): sigue comparando pieza a pieza
        compacto = "".join(l.strip() for l in uno.split("\n"))
        self.assertEqual(self._comparar_con(compacto, "secciones_2023_01.geojson", "ab" * 32).returncode, 0)
        self.assertNotEqual(self._comparar_con(compacto, "secciones_2023_01.geojson", "cd" * 32).returncode, 0)
        self.assertNotIn("s/}/}\\n/", SCRIPT.read_text(encoding="utf-8"))

    def test_el_stub_de_sed_bsd_detecta_el_aplanado_antiguo(self):
        import subprocess
        carpeta = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(carpeta, ignore_errors=True))
        (carpeta / "sed").write_text('#!/bin/sh\nfor a in "$@"; do case "$a" in *"\\n"*) exit 99 ;; esac; done\nexec /usr/bin/sed "$@"\n', encoding="utf-8")
        (carpeta / "sed").chmod(0o755)
        self.assertEqual(subprocess.run([str(carpeta / "sed"), "s/}/}\\n/g"], input="{}", capture_output=True, text=True).returncode, 99)

    def test_compara_con_un_manifiesto_escrito_por_windows(self):
        import subprocess
        fuente = SCRIPT.read_text(encoding="utf-8")
        funcion = re.search(r"(?s)contra_manifiesto\(\) \{.*?\n\}\n", fuente).group(0)
        carpeta = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(carpeta, ignore_errors=True))
        # ConvertTo-Json de PowerShell 5.1: una propiedad por línea y DOS espacios tras los dos puntos
        (carpeta / "publicado.json").write_text('{\r\n  "edicion":  2023,\r\n  "piezas":  [\r\n    {\r\n      "cpro":  "01",\r\n      "asset":  "secciones_2023_01.geojson",\r\n      "sha256":  "' + "ab" * 32 + '",\r\n      "bytes":  12\r\n    },\r\n    {\r\n      "cpro":  "02",\r\n      "asset":  "secciones_2023_02.geojson",\r\n      "sha256":  "' + "cd" * 32 + '",\r\n      "bytes":  13\r\n    }\r\n  ]\r\n}\r\n', encoding="utf-8")

        def comparar(asset, huella):
            return subprocess.run(["sh", "-c", 'fallo() { echo "ERROR: $1" >&2; exit 1; }\n' + funcion + f'\ncontra_manifiesto {asset} {huella}'], cwd=carpeta, capture_output=True, text=True)
        self.assertEqual(comparar("secciones_2023_02.geojson", "cd" * 32).returncode, 0)
        r = comparar("secciones_2023_02.geojson", "ab" * 32)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("ASSET_DISTINTO_DEL_MANIFIESTO", r.stderr)
        self.assertNotEqual(comparar("secciones_2023_03.geojson", "cd" * 32).returncode, 0)  # un asset que el manifiesto no declara tampoco pasa

    def test_solo_bajar_no_usa_gh_ni_sube_ni_crea_el_release(self):
        (self.home / ".local" / "bin" / "gh").unlink()  # ni siquiera hace falta gh
        r = self._ejecutar(SOLO_BAJAR="1", EDICION="2023")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self._subidas(), [])
        self.assertFalse((self.estado / "release").exists())
        self.assertNotIn("uploads.github.com", (self.estado / "argumentos_curl").read_text(encoding="utf-8"))
        nuevo = self.home / "ddd-espejo-ine" / "nuevo"
        man = json.loads((nuevo / "MANIFIESTO.json").read_text(encoding="utf-8"))
        self.assertEqual((man["edicion"], len(man["piezas"])), (2023, 52))
        self.assertIn("SOLO_BAJAR: no se sube nada", r.stdout)

    def test_solo_bajar_en_2025_baja_tambien_el_padron_y_no_sube(self):
        (self.home / ".local" / "bin" / "gh").unlink()
        r = self._ejecutar(SOLO_BAJAR="1")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self._subidas(), [])
        man = json.loads((self.home / "ddd-espejo-ine" / "nuevo" / "MANIFIESTO.json").read_text(encoding="utf-8"))
        self.assertEqual(man["piezas"][-1]["cpro"], "padron")

    def test_asset_ya_subido_sin_manifiesto_se_compara_con_el_ine(self):
        self.assertNotEqual(self._ejecutar(STUB_FALLA_SUBIDA="MANIFIESTO.json", EDICION="2023").returncode, 0)
        self.assertNotIn("MANIFIESTO.json", self._subidas())
        llamadas = len((self.estado / "llamadas_05").read_text(encoding="utf-8").split())
        # el INE da lo mismo: se acepta, se baja otra vez UNA vez para comparar y se completa el manifiesto
        r = self._ejecutar(EDICION="2023")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(len((self.estado / "llamadas_05").read_text(encoding="utf-8").split()), llamadas + 1)
        self.assertEqual(self._subidas()[-1], "MANIFIESTO.json")

    def test_asset_ya_subido_sin_manifiesto_que_ya_no_coincide_para(self):
        self.assertNotEqual(self._ejecutar(STUB_FALLA_SUBIDA="MANIFIESTO.json", EDICION="2023").returncode, 0)
        subidas = self._subidas()
        r = self._ejecutar(EDICION="2023", STUB_DISTINTA="05")  # el INE ahora da otra cosa para la provincia 05
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("ASSET_SIN_MANIFIESTO_DISTINTO secciones_2023_05.geojson", r.stderr)
        self.assertEqual(self._subidas(), subidas)

    def test_asset_ya_subido_sin_manifiesto_con_solo_otro_timestamp_pasa(self):
        self.assertNotEqual(self._ejecutar(STUB_FALLA_SUBIDA="MANIFIESTO.json", EDICION="2023", STUB_TIMESTAMP="07").returncode, 0)
        r = self._ejecutar(EDICION="2023", STUB_TIMESTAMP="07")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self._subidas()[-1], "MANIFIESTO.json")

    def test_asset_ya_subido_incompleto_sin_manifiesto_no_se_acepta_aunque_el_ine_siga_dandolo(self):
        self.assertNotEqual(self._ejecutar(STUB_FALLA_SUBIDA="MANIFIESTO.json", EDICION="2023").returncode, 0)
        # una pasada cortada dejó en el release una respuesta paginada (incompleta) de la 05, y el INE sigue dando exactamente eso
        incompleta = b'{"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"CPRO": "05"}}], "links": [{"rel": "next", "href": "x"}]}'
        linea = next(l for l in (self.estado / "assets.txt").read_text(encoding="utf-8").split("\n") if l.startswith("secciones_2023_05.geojson "))
        (self.estado / f"blob_{linea.split()[1]}").write_bytes(incompleta)
        subidas = self._subidas()
        r = self._ejecutar(EDICION="2023", STUB_PAGINADA="05")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("ESPEJO_NO_VALIDO CPRO=05", r.stderr)
        self.assertIn("ESPEJO_INCOMPLETO", r.stderr)
        self.assertEqual(self._subidas(), subidas)
        # y una página HTML tampoco
        r = self._ejecutar(EDICION="2023", STUB_HTML="05")
        self.assertIn("ESPEJO_ES_HTML CPRO=05", r.stderr)

    def test_padron_ya_subido_sin_manifiesto_para_con_su_motivo(self):
        self.assertNotEqual(self._ejecutar(STUB_FALLA_SUBIDA="MANIFIESTO.json").returncode, 0)
        self.assertIn("padron_65034.csv.gz", self._subidas())
        r = self._ejecutar()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("ASSET_SIN_MANIFIESTO_PADRON", r.stderr)
        self.assertNotIn("MANIFIESTO.json", self._subidas())

    def test_solo_provincia_baja_y_valida_una_sola_sin_tocar_el_release(self):
        r = self._ejecutar(SOLO_PROVINCIA="01")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(self._subidas(), [])
        self.assertFalse((self.estado / "release").exists())  # no se creó el release
        self.assertTrue((self.estado / "llamadas_01").exists())
        self.assertFalse((self.estado / "llamadas_02").exists())
        self.assertFalse((self.estado / "llamadas_padron").exists())
        self.assertIn("SOLO_PROVINCIA=01", r.stdout)
        self.assertIn("01 secciones_2025_01.geojson", r.stdout)

    def test_una_pagina_html_para(self):
        r = self._ejecutar(STUB_HTML="03")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("ESPEJO_ES_HTML CPRO=03", r.stderr)
        self.assertEqual(self._subidas(), [])

    def test_una_respuesta_que_no_es_un_featurecollection_completo_de_la_provincia_para(self):
        for variable, motivo in (("STUB_XML", "no empieza por"), ("STUB_CORTADO", "no empieza por { y acaba en }"), ("STUB_VACIO", "sin ninguna Feature"), ("STUB_OTRA", "CPRO distintas")):
            with self.subTest(variable):
                self.setUp()
                r = self._ejecutar(**{variable: "04"})
                self.assertNotEqual(r.returncode, 0, variable)
                self.assertIn("ESPEJO_NO_VALIDO CPRO=04", r.stderr)
                self.assertIn(motivo, r.stderr)
                self.assertEqual(self._subidas(), [])

    def test_una_respuesta_paginada_o_incompleta_para_con_espejo_incompleto(self):
        for variable, motivo in (("STUB_PAGINADA", "paginada (enlace rel=next)"), ("STUB_TRUNCADO", "numberMatched=4700 y llegaron 1 features")):
            with self.subTest(variable):
                self.setUp()
                r = self._ejecutar(**{variable: "08"})
                self.assertNotEqual(r.returncode, 0, variable)
                self.assertIn("ESPEJO_NO_VALIDO CPRO=08", r.stderr)
                self.assertIn("ESPEJO_INCOMPLETO", r.stderr)
                self.assertIn(motivo, r.stderr)
                self.assertEqual(self._subidas(), [])

    def test_sin_numbermatched_avisa_con_features_y_bytes_pero_sigue(self):
        r = self._ejecutar(STUB_SINCONTEO="08")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertRegex(r.stderr, r"AVISO CPRO=08: el servidor no da numberMatched.*\(1 recibidas, [0-9]+ bytes\)")

    def test_un_asset_publicado_que_no_coincide_con_el_manifiesto_publicado_para(self):
        self.assertEqual(self._ejecutar().returncode, 0)
        lineas = (self.estado / "assets.txt").read_text(encoding="utf-8").split("\n")
        manipulado = [re.sub(r"sha256:[0-9a-f]+$", "sha256:" + "0" * 64, l) if l.startswith("secciones_2025_10.geojson ") else l for l in lineas]
        (self.estado / "assets.txt").write_text("\n".join(manipulado), encoding="utf-8")
        subidas = self._subidas()
        r = self._ejecutar()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("ASSET_DISTINTO_DEL_MANIFIESTO secciones_2025_10.geojson", r.stderr)
        self.assertEqual(self._subidas(), subidas)

    def test_si_falla_el_listado_de_assets_del_release_para(self):
        r = self._ejecutar(STUB_FALLA_LISTA="1")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no pude leer los assets del release", r.stderr)
        self.assertFalse(list(self.estado.glob("llamadas_*")))
        self.assertEqual(self._subidas(), [])

    def test_un_asset_que_falta_se_compara_con_el_manifiesto_publicado_antes_de_subirlo(self):
        self.assertEqual(self._ejecutar().returncode, 0)
        assets = (self.estado / "assets.txt").read_text(encoding="utf-8").split("\n")
        sin_20 = [l for l in assets if not l.startswith("secciones_2025_20.geojson ")]
        # el INE devuelve ahora otra cosa para la provincia 20: no se sube
        (self.estado / "assets.txt").write_text("\n".join(sin_20), encoding="utf-8")
        subidas = self._subidas()
        r = self._ejecutar(STUB_DISTINTA="20")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("ASSET_DISTINTO_DEL_MANIFIESTO secciones_2025_20.geojson", r.stderr)
        self.assertEqual(self._subidas(), subidas)
        # con los mismos bytes que declara el manifiesto sí se completa el release
        r2 = self._ejecutar()
        self.assertEqual(r2.returncode, 0, r2.stderr + r2.stdout)
        self.assertEqual(self._subidas(), subidas + ["secciones_2025_20.geojson"])

    def test_el_token_no_va_en_los_argumentos_de_curl(self):
        self.assertEqual(self._ejecutar().returncode, 0)
        argumentos = (self.estado / "argumentos_curl").read_text(encoding="utf-8")
        self.assertNotIn("token-de-prueba", argumentos)
        self.assertIn("-H @-", argumentos)
        self.assertIn("Authorization: Bearer token-de-prueba", (self.estado / "cabecera_stdin").read_text(encoding="utf-8"))

    def test_reintenta_ante_cortes_y_si_agota_para(self):
        r = self._ejecutar(STUB_FALLA_CPRO="05", STUB_FALLOS="2")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("intento 1 de 6 fallido", r.stderr)

    def test_si_el_ine_no_contesta_nunca_para_con_la_provincia(self):
        r = self._ejecutar(STUB_FALLA_CPRO="06", STUB_FALLOS="99")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("CPRO=06: no se pudo bajar del INE", r.stderr)
        self.assertEqual(self._subidas(), [])

    def test_sin_permiso_de_escritura_para_antes_de_bajar(self):
        r = self._ejecutar(STUB_PUSH="false")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("permiso de escritura", r.stderr)
        self.assertFalse(list(self.estado.glob("llamadas_*")))

    def test_una_subida_cortada_se_completa_al_repetir_sin_duplicar(self):
        r = self._ejecutar(STUB_FALLA_SUBIDA="secciones_2025_20.geojson")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no pude subir secciones_2025_20.geojson", r.stderr)
        parcial = self._subidas()
        self.assertNotIn("MANIFIESTO.json", parcial)
        r2 = self._ejecutar()
        self.assertEqual(r2.returncode, 0, r2.stderr + r2.stdout)
        todas = self._subidas()
        self.assertEqual(len(todas), len(set(todas)))  # nada duplicado
        self.assertEqual(len(todas), 54)

    def test_url_de_coincide_con_el_indice(self):
        import subprocess
        fuente = SCRIPT.read_text(encoding="utf-8")
        definiciones = "\n".join(l for l in fuente.split("\n") if l.startswith(("OGC=", "url_de()")))
        indice = json.loads(esp.INDICE.read_text(encoding="utf-8"))
        for e in esp.ediciones(indice):
            for pieza in e["piezas"][:52]:
                salida = subprocess.run(["sh", "-c", f'EDICION={e["edicion"]}\n' + definiciones + f'\nurl_de {pieza["cpro"]}'], capture_output=True, text=True).stdout
                self.assertEqual(salida, pieza["url"])

    def test_formato_para_zsh(self):
        import subprocess
        texto = SCRIPT.read_text(encoding="utf-8")
        self.assertEqual(subprocess.run(["sh", "-n", str(SCRIPT)]).returncode, 0)
        self.assertIsNone(re.search(r"(?m)^\s*path=", texto))  # en zsh `path` es PATH
        self.assertNotIn("!", texto.split("\n", 1)[1])  # `!` da «event not found» en zsh (también `$!` de sed y `<!doctype`)
        self.assertNotIn("python", texto)  # solo curl, shasum, gzip y gh
        self.assertNotIn("[[", texto)
        self.assertIn(".local/bin", texto)
        # en zsh `for x in $VAR` NO divide la cadena (en sh sí): una lista se recorre con `while read` o con palabras literales
        patron = r"(?m)^[ \t]*for[ \t]+\w+[ \t]+in[ \t]+(?:[^;\n]*[ \t])?\$"  # una palabra de la lista que empieza por $ sin comillas
        self.assertIsNotNone(re.search(patron, "for x in $LISTA; do"))  # el detector detecta lo que debe
        self.assertIsNotNone(re.search(patron, "for x in a ${LISTA}; do"))
        self.assertIsNone(re.search(patron, 'for x in "$1" "$2"; do'))
        self.assertIsNone(re.search(patron, texto), "for … in con una variable sin comillas: zsh no la divide")
        self.assertIn('case " $EDICIONES_VALIDAS " in', texto)  # la lista de ediciones se comprueba con case, no con for


class TraerEIndexar(unittest.TestCase):
    """Con la salida real del guion (hecha con curl y gh simulados) se comprueba lo que hace después la nube."""

    @classmethod
    def setUpClass(cls):
        t = GuionDelMac("test_primera_pasada_sube_52_provincias_el_padron_y_el_manifiesto")
        t.setUp()
        r = t._ejecutar()
        assert r.returncode == 0, r.stderr
        cls.t, cls.salida = t, t.home / "ddd-espejo-ine" / "nuevo"

    @classmethod
    def tearDownClass(cls):
        import shutil
        shutil.rmtree(cls.t.home, ignore_errors=True)

    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self.td, ignore_errors=True))
        self.ind = self.td / "indice.json"
        self.ind.write_text(json.dumps(esp.generar_indice(2025)), encoding="utf-8")

    def test_indexar_rellena_las_53_huellas(self):
        self.assertEqual(esp.indexar(self.salida, self.ind), 53)
        doc = json.loads(self.ind.read_text(encoding="utf-8"))
        self.assertTrue(all(p["sha256"] and p["bytes"] for p in doc["piezas"]))
        self.assertEqual(doc["piezas"][41]["sha256"], hashlib.sha256(provincia("42")).hexdigest())
        crudo = b"Secciones;Periodo;Total\n0100101001;2025;5\n"
        self.assertEqual(doc["piezas"][-1]["contenido_sha256"], hashlib.sha256(crudo).hexdigest())

    def test_la_adquisicion_lee_lo_indexado(self):
        esp.indexar(self.salida, self.ind)
        doc = json.loads(self.ind.read_text(encoding="utf-8"))
        indice = {"repositorio": doc["repositorio"], "release_tag": doc["release_tag"], "piezas": {p["url"]: p for p in doc["piezas"]}}
        orig = aq.live_fetch
        aq.live_fetch = lambda *a, **k: self.fail("no debe ir al INE")
        self.addCleanup(lambda: setattr(aq, "live_fetch", orig))
        # el padrón sale del gzip del release con los bytes que dio el INE
        padron = indice["piezas"]["https://www.ine.es/jaxiT3/files/t/csv_bdsc/65034.csv"]
        with redirect_stdout(io.StringIO()):
            datos = aq.fetch_con_espejo(padron["url"], indice=indice, descargar=lambda u: (self.salida / u.rsplit("/", 1)[1]).read_bytes())
            prov = aq.fetch_con_espejo(indice["piezas"][next(iter(indice["piezas"]))]["url"], indice=indice, descargar=lambda u: (self.salida / u.rsplit("/", 1)[1]).read_bytes())
        self.assertEqual(datos, b"Secciones;Periodo;Total\n0100101001;2025;5\n")
        self.assertEqual(prov, provincia("01"))

    def test_traer_baja_todos_los_assets(self):
        origen = sorted(self.salida.iterdir())

        def gh(args, entrada=None):
            return json.dumps({"id": 7, "assets": [{"id": i, "name": f.name} for i, f in enumerate(origen)]})

        def gh_fichero(args, destino):
            destino.write_bytes(origen[int(args[0].rsplit("/", 1)[1])].read_bytes())

        self.assertEqual(esp.traer(self.td / "t", indice=self.ind, gh=gh, gh_fichero=gh_fichero), 54)
        self.assertEqual(esp.indexar(self.td / "t", indice=self.ind), 53)

    def test_indexar_no_acepta_un_fichero_corrupto_ni_un_gzip_que_no_es_el_declarado(self):
        import shutil
        copia = self.td / "c"
        shutil.copytree(self.salida, copia)
        (copia / "secciones_2025_03.geojson").write_bytes(b"corrupto")
        with self.assertRaisesRegex(SystemExit, "MANIFIESTO_NO_CUADRA secciones_2025_03"):
            esp.indexar(copia, self.ind)
        copia2 = self.td / "d"
        shutil.copytree(self.salida, copia2)
        man = json.loads((copia2 / "MANIFIESTO.json").read_text(encoding="utf-8"))
        gz = gzip.compress(b"otro contenido", mtime=0)
        (copia2 / "padron_65034.csv.gz").write_bytes(gz)
        man["piezas"][-1].update(sha256=hashlib.sha256(gz).hexdigest(), bytes=len(gz))
        (copia2 / "MANIFIESTO.json").write_text(json.dumps(man), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "contenido descomprimido"):
            esp.indexar(copia2, self.ind)

    def test_indexar_repite_la_validacion_estricta_de_cada_provincia(self):
        import shutil
        for nombre, contenido in (("xml", b"<?xml version='1.0'?><ServiceExceptionReport/>"), ("cortado", provincia("03")[:-9]), ("otra", provincia("77"))):
            with self.subTest(nombre):
                copia = self.td / nombre
                shutil.copytree(self.salida, copia)
                man = json.loads((copia / "MANIFIESTO.json").read_text(encoding="utf-8"))
                (copia / "secciones_2025_03.geojson").write_bytes(contenido)
                man["piezas"][2].update(sha256=hashlib.sha256(contenido).hexdigest(), bytes=len(contenido))
                (copia / "MANIFIESTO.json").write_text(json.dumps(man), encoding="utf-8")
                with self.assertRaisesRegex(SystemExit, "ESPEJO_NO_VALIDO secciones_2025_03"):
                    esp.indexar(copia, self.ind)

    def test_indexar_exige_la_provincia_completa(self):
        import shutil
        variantes = {
            "paginada": ('{"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"CPRO": "03"}}], "links": [{"rel": "next", "href": "x"}]}', "rel=next"),
            "matched": ('{"type": "FeatureCollection", "numberMatched": 4700, "features": [{"type": "Feature", "properties": {"CPRO": "03"}}]}', "numberMatched=4700"),
            "returned": ('{"type": "FeatureCollection", "numberReturned": 10, "features": [{"type": "Feature", "properties": {"CPRO": "03"}}]}', "numberReturned=10"),
        }
        for nombre, (texto, motivo) in variantes.items():
            with self.subTest(nombre):
                copia = self.td / ("i" + nombre)
                shutil.copytree(self.salida, copia)
                datos = texto.encode()
                man = json.loads((copia / "MANIFIESTO.json").read_text(encoding="utf-8"))
                (copia / "secciones_2025_03.geojson").write_bytes(datos)
                man["piezas"][2].update(sha256=hashlib.sha256(datos).hexdigest(), bytes=len(datos))
                (copia / "MANIFIESTO.json").write_text(json.dumps(man), encoding="utf-8")
                with self.assertRaisesRegex(SystemExit, "ESPEJO_INCOMPLETO secciones_2025_03.*" + motivo):
                    esp.indexar(copia, self.ind)

    def test_indexar_escribe_la_huella_normalizada_de_cada_provincia_a_partir_de_los_assets(self):
        esp.indexar(self.salida, self.ind)
        doc = json.loads(self.ind.read_text(encoding="utf-8"))
        # JSON canónico literal e independiente (claves ordenadas, sin espacios) de la respuesta simulada de Soria
        canonico = '{"features":[{"properties":{"CPRO":"42","CUSEC":"4200101001"},"type":"Feature"}],"numberMatched":1,"numberReturned":1,"type":"FeatureCollection"}'
        self.assertEqual(doc["piezas"][41]["sha256_normalizado"], hashlib.sha256(canonico.encode()).hexdigest())
        self.assertTrue(all(p["sha256_normalizado"] for p in doc["piezas"][:52]))
        self.assertNotIn("sha256_normalizado", doc["piezas"][52])  # el padrón no lleva huella normalizada

    def test_indexar_no_cambia_una_huella_normalizada_ya_fijada(self):
        esp.indexar(self.salida, self.ind)
        doc = json.loads(self.ind.read_text(encoding="utf-8"))
        doc["piezas"][0]["sha256_normalizado"] = "0" * 64
        self.ind.write_text(json.dumps(doc), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "INDICE_HUELLA_FIJADA_DISTINTA.*sha256_normalizado"):
            esp.indexar(self.salida, self.ind)

    def test_indexar_copia_comparacion_excluye_si_el_manifiesto_la_anota(self):
        import shutil
        copia = self.td / "ts"
        shutil.copytree(self.salida, copia)
        man = json.loads((copia / "MANIFIESTO.json").read_text(encoding="utf-8"))
        man["piezas"][6]["comparacion_excluye"] = "timeStamp"
        (copia / "MANIFIESTO.json").write_text(json.dumps(man), encoding="utf-8")
        esp.indexar(copia, self.ind)
        doc = json.loads(self.ind.read_text(encoding="utf-8"))
        self.assertEqual(doc["piezas"][6].get("comparacion_excluye"), "timeStamp")
        self.assertNotIn("comparacion_excluye", doc["piezas"][7])

    def test_indexar_no_cambia_una_huella_ya_fijada(self):
        esp.indexar(self.salida, self.ind)
        doc = json.loads(self.ind.read_text(encoding="utf-8"))
        doc["piezas"][0]["sha256"] = "0" * 64
        self.ind.write_text(json.dumps(doc), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "INDICE_HUELLA_FIJADA_DISTINTA"):
            esp.indexar(self.salida, self.ind)


class Ediciones(unittest.TestCase):
    """T-683c: todas las ediciones de seccionado que usa algún territorio están en el espejo, sin huecos."""
    TABLA = Path(esp.__file__).resolve().parents[2] / "archivo" / "docs" / "ESTUDIOS" / "T683_ESPEJO_INE" / "TABLA_TERRITORIO_EDICION.md"

    @classmethod
    def setUpClass(cls):
        cls.filas = esp.cobertura()
        cls.por_territorio = {f["territorio"]: f for f in cls.filas}

    def test_ningun_territorio_tiene_hueco(self):
        self.assertEqual([f for f in self.filas if not f["declarada"]], [])
        self.assertEqual(len(self.filas), 71)  # 19 comunidades y ciudades autónomas más las 52 provincias del Congreso

    def test_ediciones_por_territorio_con_valores_independientes(self):
        # valores del encargo (aut03-aut06 usan 2023) y de la ficha de procedencia; no se recalculan con la función bajo prueba
        for tid in ("aut03", "aut04", "aut05", "aut06"):
            self.assertEqual(self.por_territorio[tid]["edicion"], 2023, tid)
        self.assertEqual(self.por_territorio["aut09"]["edicion"], 2024)
        self.assertEqual(self.por_territorio["aut01"]["edicion"], 2025)
        self.assertEqual(self.por_territorio["aut03"]["provincias"], ["33"])  # Asturias
        self.assertEqual(self.por_territorio["aut09"]["provincias"], ["08", "17", "25", "43"])  # Cataluña

    def _catalogo_con_edicion(self, anio):
        td = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(td, ignore_errors=True))
        cat = json.loads((Path(esp.__file__).resolve().parents[1] / "orchestracion" / "catalogo_procedencia.json").read_text(encoding="utf-8"))
        for ficha in cat["territorios"].values():
            ficha["fuente_territorial"]["section_year"] = anio
        (td / "c.json").write_text(json.dumps(cat), encoding="utf-8")
        return td / "c.json"

    # foto: 2026-12-18 71 = 52 circunscripciones del Congreso (nacNN) + 19 autonómicas (autNN), invariante del dominio; el catálogo sintético fija 2024 por construcción
    def test_resumen_por_edicion(self):
        # invariantes del estado vivo (T-722): ninguna cifra por edición, que cambia con cada cierre de lote
        cuentas = {}
        for f in self.filas:
            cuentas[f["edicion"]] = cuentas.get(f["edicion"], 0) + 1
        self.assertEqual(sum(cuentas.values()), 71)
        declaradas = {e["edicion"] for e in esp.ediciones(json.loads(esp.INDICE.read_text(encoding="utf-8")))}
        self.assertLessEqual(set(cuentas), declaradas)
        # y el recuento sobre un catálogo sintético: todo en 2024 (valor literal del caso)
        sint = esp.cobertura(catalogo=self._catalogo_con_edicion(2024))
        self.assertEqual(len(sint), 71)
        self.assertEqual({f["edicion"] for f in sint}, {2024})
        self.assertTrue(all(f["declarada"] for f in sint))

    def _catalogo_por_territorio(self, anios):
        """Catálogo de prueba: `anios` = {id canónico: edición}; no lee el estado vivo para decidir ediciones."""
        from ddd_core import territorio_ids as ti
        td = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(td, ignore_errors=True))
        cat = json.loads((Path(esp.__file__).resolve().parents[1] / "orchestracion" / "catalogo_procedencia.json").read_text(encoding="utf-8"))
        for tid, ficha in cat["territorios"].items():
            ficha["fuente_territorial"]["section_year"] = anios[ti.resolver_id(tid)]
        (td / "c.json").write_text(json.dumps(cat), encoding="utf-8")
        return td / "c.json"

    @staticmethod
    def _antes_de_dafcd190():
        # reparto literal anterior al cierre del lote 3b: 14 en 2023, 3 en 2024, 54 en 2025
        a = {f"nac{n:02d}": 2025 for n in range(1, 53)}
        a.update({f"aut{n:02d}": 2025 for n in range(1, 20)})
        a.update({t: 2023 for t in ("aut03", "aut04", "aut05", "aut06", "aut08", "aut10", "aut13", "aut14", "aut15", "aut17", "aut18", "aut19", "nac28", "nac29")})
        a.update({t: 2024 for t in ("aut09", "aut12", "aut16")})
        return a

    @staticmethod
    def _cuentas(filas):
        c = {}
        for f in filas:
            c[f["edicion"]] = c.get(f["edicion"], 0) + 1
        return c

    # foto: 2026-12-18 reproduce el reparto {2023: 14, 2024: 3, 2025: 54} del commit dafcd190 con catálogos sintéticos; no lee el estado vivo
    def test_reproduce_dafcd190_con_nac28_y_nac29_en_2025_sin_leer_el_estado_vivo(self):
        antes = self._antes_de_dafcd190()
        c_antes = self._cuentas(esp.cobertura(catalogo=self._catalogo_por_territorio(antes)))
        self.assertEqual(c_antes, {2023: 14, 2024: 3, 2025: 54})  # el test viejo pasaba con este reparto
        despues = dict(antes, nac28=2025, nac29=2025)
        filas = esp.cobertura(catalogo=self._catalogo_por_territorio(despues))
        c = self._cuentas(filas)
        self.assertEqual(c, {2023: 12, 2024: 3, 2025: 56})
        # el test viejo (cifra fija) falla con el cierre...
        with self.assertRaises(AssertionError):
            self.assertEqual(c, {2023: 14, 2024: 3, 2025: 54})
        # ...y los invariantes nuevos pasan
        self.assertEqual((len(filas), sum(c.values())), (71, 71))
        self.assertTrue(all(f["declarada"] for f in filas))

    def test_control_negativo_un_territorio_que_cambia_de_edicion_se_nota_en_la_cuenta(self):
        antes = self._antes_de_dafcd190()
        esperado = self._cuentas(esp.cobertura(catalogo=self._catalogo_por_territorio(antes)))
        cambiado = self._cuentas(esp.cobertura(catalogo=self._catalogo_por_territorio(dict(antes, nac01=2023))))
        with self.assertRaises(AssertionError):
            self.assertEqual(cambiado, esperado)
        self.assertEqual(sum(cambiado.values()), 71)  # el invariante de suma sigue valiendo

    def test_la_tabla_es_una_foto_y_su_generador_es_determinista(self):
        # la tabla .md publicada es una foto con fecha: ningún test la compara con el estado vivo
        texto = self.TABLA.read_text(encoding="utf-8")
        self.assertIn("Foto del estado a", texto)
        sint = esp.cobertura(catalogo=self._catalogo_con_edicion(2023))
        md = esp.tabla_markdown(sint)
        self.assertIn("Resumen (territorios canónicos por edición): 2023: 71; total 71.", md)
        self.assertEqual(md, esp.tabla_markdown(sint))
        self.assertEqual(md.count("\n| aut0"), 9)  # aut01-aut09 en la tabla sintética

    def test_cobertura_escribir_usa_la_ruta_movida(self):
        # T-762 5/5: la carpeta T683 está en archivo/docs/ESTUDIOS (PR3); la ruta esperada es literal, no se toma de esp.TABLA
        from unittest import mock
        esperada = Path(esp.__file__).resolve().parents[2] / "archivo/docs/ESTUDIOS/T683_ESPEJO_INE/TABLA_TERRITORIO_EDICION.md"
        self.assertTrue(esperada.parent.is_dir())
        with mock.patch("pathlib.Path.write_text", autospec=True) as escrito, redirect_stdout(io.StringIO()):
            esp.main(["cobertura", "--escribir"])
        self.assertEqual([c.args[0] for c in escrito.call_args_list], [esperada])

    def test_un_hueco_se_detecta(self):
        # sin la edición 2024 en el índice, Cataluña (2024) queda con hueco en sus cuatro provincias
        doc = json.loads(esp.INDICE.read_text(encoding="utf-8"))
        doc["ediciones_adicionales"] = [e for e in doc["ediciones_adicionales"] if e["edicion"] != 2024]
        td = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(td, ignore_errors=True))
        (td / "i.json").write_text(json.dumps(doc), encoding="utf-8")
        f = {x["territorio"]: x for x in esp.cobertura(indice=td / "i.json")}["aut09"]
        self.assertFalse(f["declarada"])
        self.assertEqual(f["huecos"], ["08", "17", "25", "43"])
        # y una provincia sin pieza dentro de una edición declarada
        doc = json.loads(esp.INDICE.read_text(encoding="utf-8"))
        e = next(e for e in doc["ediciones_adicionales"] if e["edicion"] == 2024)
        e["piezas"] = [p for p in e["piezas"] if p["cpro"] != "17"]
        (td / "j.json").write_text(json.dumps(doc), encoding="utf-8")
        self.assertEqual({x["territorio"]: x for x in esp.cobertura(indice=td / "j.json")}["aut09"]["huecos"], ["17"])

    def test_edicion_contradictoria_entre_el_id_viejo_y_el_nuevo_para(self):
        td = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(td, ignore_errors=True))
        cat = json.loads((Path(esp.__file__).resolve().parents[1] / "orchestracion" / "catalogo_procedencia.json").read_text(encoding="utf-8"))
        from ddd_core import territorio_ids as ti
        viejo = ti.id_legacy("aut08")  # el id viejo y el nuevo de un mismo territorio deben dar la misma edición
        cat["territorios"][viejo]["fuente_territorial"]["section_year"] = 2099
        (td / "c.json").write_text(json.dumps(cat), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "EDICION_CONTRADICTORIA aut08"):
            esp.cobertura(catalogo=td / "c.json")

    def test_los_guiones_admiten_exactamente_las_ediciones_que_usa_algun_territorio(self):
        usadas = sorted(esp.ediciones_de_guion(self.filas))
        self.assertEqual(usadas, [2023, 2024, 2025])
        mac = SCRIPT.read_text(encoding="utf-8")
        ps1 = (SCRIPT.parent / "espejo_windows.ps1").read_text(encoding="utf-8")
        self.assertEqual(sorted(int(x) for x in re.search(r'(?m)^EDICIONES_VALIDAS="([^"]*)"', mac).group(1).split()), usadas)
        self.assertEqual(sorted(int(x) for x in re.search(r"ValidateSet\(([^)]*)\)", ps1).group(1).split(",")), usadas)
        # los guiones bajan las 52 provincias de cada edición: cubren las que pide cada territorio
        self.assertTrue(all(set(p) <= set(esp.PROVINCIAS) for p in esp.ediciones_de_guion(self.filas).values()))

    def test_el_indice_declara_un_release_por_edicion_con_52_urls_de_su_coleccion(self):
        doc = json.loads(esp.INDICE.read_text(encoding="utf-8"))
        self.assertEqual([(e["edicion"], e["release_tag"]) for e in esp.ediciones(doc)],
                         [(2025, "fuente-ine-ogc-secciones-2025"), (2023, "fuente-ine-ogc-secciones-2023"), (2024, "fuente-ine-ogc-secciones-2024")])
        for e in esp.ediciones(doc)[1:]:
            self.assertEqual([p["cpro"] for p in e["piezas"]], esp.PROVINCIAS)
            self.assertTrue(all(f"Secciones_{e['edicion']}/items" in p["url"] and p["asset"] == f"secciones_{e['edicion']}_{p['cpro']}.geojson" for p in e["piezas"]))
        todas = [p["url"] for e in esp.ediciones(doc) for p in e["piezas"]]
        self.assertEqual(len(todas), len(set(todas)))
        # URL literal medida con la adquisición para CPRO='33', colección Secciones_2023
        asturias = next(p for p in esp.ediciones(doc)[1]["piezas"] if p["cpro"] == "33")
        self.assertEqual(asturias["url"], "https://www.ine.es/geoserver/ogc/features/v1/collections/WMS_INE_SECCIONES_G01%3ASecciones_2023/items?f=application%2Fgeo%2Bjson&filter=CPRO%3D%2733%27&filter-lang=cql2-text&limit=10000")

    def test_anadir_edicion_no_pisa_una_ya_declarada(self):
        td = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(td, ignore_errors=True))
        ind = td / "i.json"
        ind.write_text(esp.INDICE.read_text(encoding="utf-8"), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "INDICE_YA_DECLARA 2023"):
            esp.anadir_edicion(2023, ind)
        esp.anadir_edicion(2022, ind)
        self.assertEqual([e["edicion"] for e in esp.ediciones(json.loads(ind.read_text(encoding="utf-8")))], [2025, 2022, 2023, 2024])

    def test_la_adquisicion_lee_la_edicion_del_release_de_cada_pieza(self):
        idx = aq.cargar_indice_espejo()
        asturias = next(p for p in idx["piezas"].values() if p["asset"] == "secciones_2023_33.geojson")
        self.assertEqual(asturias["release_tag"], "fuente-ine-ogc-secciones-2023")
        cuerpo = b'{"type": "FeatureCollection", "features": [{"id": "x"}]}'
        indice = {"repositorio": "o/r", "release_tag": "fuente-2025", "piezas": {"u": {"asset": "a.geojson", "release_tag": "fuente-2023", "sha256": hashlib.sha256(cuerpo).hexdigest(), "url": "u"}}}
        vistos = []
        aq.fetch_con_espejo("u", indice=indice, descargar=lambda u: vistos.append(u) or cuerpo)
        self.assertEqual(vistos, ["https://github.com/o/r/releases/download/fuente-2023/a.geojson"])


class IndexarEdicion(unittest.TestCase):
    """`indexar` y `traer` con el MANIFIESTO que pegaría el propietario de una edición nueva (salida real del guion con curl y gh simulados)."""

    @classmethod
    def setUpClass(cls):
        cls.t = GuionDelMac("test_una_edicion_nueva_usa_su_release_su_coleccion_y_no_baja_el_padron")
        cls.t.setUp()
        r = cls.t._ejecutar(EDICION="2023")
        assert r.returncode == 0, r.stderr
        cls.salida = cls.t.home / "ddd-espejo-ine" / "nuevo"

    @classmethod
    def tearDownClass(cls):
        import shutil
        shutil.rmtree(cls.t.home, ignore_errors=True)

    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self.td, ignore_errors=True))
        self.ind = self.td / "indice.json"
        base = json.loads(esp.INDICE.read_text(encoding="utf-8"))
        for e in base["ediciones_adicionales"]:  # 2023 y 2024 pendientes de indexar, como antes de que el propietario las subiera
            e.pop("descargado_en", None)
            for pz in e["piezas"]:
                pz.update({"sha256": None, "sha256_normalizado": None, "bytes": None})
                pz.pop("comparacion_excluye", None)
        self.ind.write_text(json.dumps(base, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        self.antes = json.loads(self.ind.read_text(encoding="utf-8"))

    def test_indexar_rellena_solo_la_edicion_del_manifiesto(self):
        self.assertEqual(esp.indexar(self.salida, self.ind), 52)
        doc = json.loads(self.ind.read_text(encoding="utf-8"))
        e2023 = next(e for e in doc["ediciones_adicionales"] if e["edicion"] == 2023)
        self.assertTrue(all(p["sha256"] and p["sha256_normalizado"] and p["bytes"] for p in e2023["piezas"]))
        self.assertEqual(e2023["piezas"][32]["sha256"], hashlib.sha256(provincia("33")).hexdigest())
        self.assertEqual(e2023["piezas"][32]["sha256_normalizado"], esp.huella_normalizada(provincia("33")))
        self.assertTrue(e2023["descargado_en"])
        self.assertEqual(doc["piezas"], self.antes["piezas"])  # la 2025 no se toca
        self.assertEqual(next(e for e in doc["ediciones_adicionales"] if e["edicion"] == 2024), next(e for e in self.antes["ediciones_adicionales"] if e["edicion"] == 2024))
        self.assertEqual(doc["descargado_en"], self.antes["descargado_en"])

    def test_indexar_no_mezcla_ediciones(self):
        with self.assertRaisesRegex(SystemExit, "MANIFIESTO_OTRA_EDICION"):
            esp.indexar(self.salida, self.ind, edicion=2024)
        with self.assertRaisesRegex(SystemExit, "INDICE_SIN_EDICION 2022"):
            esp._edicion_de(self.antes, 2022)

    def test_con_la_cobertura_subida_las_filas_de_2023_pasan_a_subidas(self):
        esp.indexar(self.salida, self.ind)
        filas = {f["territorio"]: f for f in esp.cobertura(indice=self.ind)}
        self.assertTrue(filas["aut03"]["subida"])  # 2023, provincia 33
        self.assertFalse(filas["aut09"]["subida"])  # 2024 aún pendiente

    def test_traer_elige_el_release_de_la_edicion(self):
        llamadas = []
        gh = lambda args: llamadas.append(args) or json.dumps({"assets": []})  # noqa: E731
        esp.traer(self.td / "o", "o/r", self.ind, gh=gh, gh_fichero=lambda *a: None, edicion=2024)
        self.assertEqual(llamadas, [["repos/o/r/releases/tags/fuente-ine-ogc-secciones-2024"]])
        llamadas.clear()
        esp.traer(self.td / "o", "o/r", self.ind, gh=gh, gh_fichero=lambda *a: None)
        self.assertEqual(llamadas, [["repos/o/r/releases/tags/fuente-ine-ogc-secciones-2025"]])


if __name__ == "__main__":
    unittest.main()
