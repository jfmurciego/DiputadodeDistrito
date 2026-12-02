# VERSIÓN: 1.0.0
# CAMBIOS: 1.0.0: fichero nuevo (T-683 (ii)): espejo de las respuestas OGC del INE y del padrón con huella; espejo disponible, sin pieza, huella distinta, padrón en zip, orden de bajar/subir/traer/indexar.
# ANTERIOR: ninguna (fichero nuevo)
"""T-683 (ii): la adquisición prueba primero el espejo (release) y después el OGC, y verifica siempre el sha256 del índice."""
import hashlib
import io
import json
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


def _zip(miembro: bytes) -> bytes:
    import io
    import zipfile
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("65034.csv", miembro)
    return b.getvalue()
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

    def test_padron_del_espejo_se_abre_del_zip_y_verifica_el_contenido(self):
        crudo = b"Secciones;Periodo;Total\n0100101001;2025;5\n"
        zip_bytes = _zip(crudo)
        ficha = {"asset": "padron_65034.csv.zip", "sha256": hashlib.sha256(zip_bytes).hexdigest(), "bytes": len(zip_bytes), "url": URL,
                 "miembro_zip": "65034.csv", "contenido_sha256": hashlib.sha256(crudo).hexdigest()}
        ind = {"repositorio": "o/r", "release_tag": "fuente-t", "piezas": {URL: ficha}}
        ine = OGC(b"no se pide")
        self.assertEqual(self._fetch(ine, lambda u: zip_bytes, indice=ind), crudo)
        self.assertEqual(ine.llamadas, 0)
        # contenido del zip que no es el del índice → para
        mala = dict(ficha, contenido_sha256="0" * 64)
        with self.assertRaisesRegex(RuntimeError, "ESPEJO_HUELLA_DISTINTA"):
            self._fetch(ine, lambda u: zip_bytes, indice={"repositorio": "o/r", "release_tag": "t", "piezas": {URL: mala}})
        # sin la pieza en el espejo: INE, verificado contra el contenido (no contra el zip)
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
        self.assertEqual((padron["url"], padron["miembro_zip"]), ("https://www.ine.es/jaxiT3/files/t/csv_bdsc/65034.csv", "65034.csv"))

    def test_el_indice_fusionado_declara_las_mismas_urls_que_genera_la_adquisicion(self):
        fusionado = json.loads(esp.INDICE.read_text(encoding="utf-8"))
        generado = esp.generar_indice(2025)
        self.assertEqual([(p["cpro"], p["asset"], p["url"]) for p in fusionado["piezas"]], [(p["cpro"], p["asset"], p["url"]) for p in generado["piezas"]])

    def test_cargar_indice_real_o_ausente(self):
        self.assertEqual(len(aq.cargar_indice_espejo()["piezas"]), 53)
        self.assertEqual(aq.cargar_indice_espejo(Path("/no/existe.json"))["piezas"], {})

    def test_la_herramienta_solo_usa_la_biblioteca_estandar(self):
        # se ejecuta en el Mac sin instalar nada: ningún import de nivel superior fuera de la biblioteca estándar
        import ast
        arbol = ast.parse(Path(esp.__file__).read_text(encoding="utf-8"))
        modulos = {n.names[0].name.split(".")[0] for n in arbol.body if isinstance(n, ast.Import)} | {n.module.split(".")[0] for n in arbol.body if isinstance(n, ast.ImportFrom) and n.module}
        self.assertLessEqual(modulos, set(sys.stdlib_module_names))


PADRON_CRUDO = b"Secciones;Periodo;Total\n0100101001;2025;5\n"


def _fetch_padron(url, destino):
    destino.write_bytes(PADRON_CRUDO)
    return hashlib.sha256(PADRON_CRUDO).hexdigest(), len(PADRON_CRUDO)


class Herramienta(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self.td, ignore_errors=True))
        self.ind = self.td / "indice.json"
        self.ind.write_text(json.dumps(esp.generar_indice(2025)), encoding="utf-8")

    def _bajar(self, nombre="s", fetch=lambda url: CUERPO):
        with redirect_stdout(io.StringIO()):
            return esp.bajar(self.td / nombre, self.ind, fetch=fetch, fetch_padron=_fetch_padron)

    def test_bajar_exige_bytes_iguales_en_dos_peticiones(self):
        n = {"i": 0}

        def cambiante(url):
            n["i"] += 1
            return CUERPO + str(n["i"]).encode()

        with self.assertRaisesRegex(SystemExit, "NO_DETERMINISTA CPRO=01"):
            self._bajar(fetch=cambiante)

    def test_bajar_rechaza_una_respuesta_html(self):
        with self.assertRaisesRegex(SystemExit, "ESPEJO_ES_HTML CPRO=01"):
            self._bajar(fetch=lambda url: b"<!DOCTYPE html><html>en obras</html>")

    def test_bajar_deja_52_provincias_y_el_padron_en_zip_con_su_contenido(self):
        man = self._bajar()
        self.assertEqual(len(man["piezas"]), 53)
        prov = [p for p in man["piezas"] if p["cpro"] != "padron"]
        self.assertTrue(all(p["sha256"] == SHA and p["bytes"] == len(CUERPO) for p in prov))
        padron = man["piezas"][-1]
        self.assertEqual(padron["contenido_sha256"], hashlib.sha256(PADRON_CRUDO).hexdigest())
        import zipfile
        with zipfile.ZipFile(self.td / "s" / "padron_65034.csv.zip") as z:
            self.assertEqual(z.namelist(), ["65034.csv"])
            self.assertEqual(z.read("65034.csv"), PADRON_CRUDO)
        self.assertEqual(padron["sha256"], hashlib.sha256((self.td / "s" / "padron_65034.csv.zip").read_bytes()).hexdigest())

    def test_subir_sin_sobrescribir_y_con_manifiesto(self):
        self._bajar()
        llamadas = []

        def gh(args, entrada=None):
            llamadas.append(args)
            if "releases/tags/fuente-ine-ogc-secciones-2025" in args[0]:
                return json.dumps({"id": 7, "assets": [{"name": "secciones_2025_01.geojson", "size": len(CUERPO)}]})
            return "{}"

        with redirect_stdout(io.StringIO()):
            n = esp.subir(self.td / "s", indice=self.ind, gh=gh)
        self.assertEqual(n, 53)  # 52 + padrón + MANIFIESTO - el 01 que ya estaba
        subidas = [a[2] for a in llamadas if a[0] == "-X" and "uploads.github.com" in a[2]]
        self.assertEqual(len(subidas), 53)
        self.assertTrue(any(u.endswith("name=MANIFIESTO.json") for u in subidas))
        self.assertTrue(all("/releases/7/assets?name=" in u for u in subidas))

        def gh_distinto(args, entrada=None):
            return json.dumps({"id": 7, "assets": [{"name": "secciones_2025_01.geojson", "size": 1}]})

        with self.assertRaisesRegex(SystemExit, "ASSET_DISTINTO"):
            esp.subir(self.td / "s", indice=self.ind, gh=gh_distinto)

    def test_subir_para_si_un_fichero_no_es_el_del_manifiesto(self):
        self._bajar()
        (self.td / "s" / "secciones_2025_02.geojson").write_bytes(CUERPO + b" ")
        with self.assertRaisesRegex(SystemExit, "MANIFIESTO_NO_CUADRA secciones_2025_02"):
            esp.subir(self.td / "s", indice=self.ind, gh=lambda a, entrada=None: "{}")

    def test_subir_para_si_el_indice_fusionado_tiene_otra_huella(self):
        self._bajar()
        doc = json.loads(self.ind.read_text(encoding="utf-8"))
        doc["piezas"][0]["sha256"] = "0" * 64
        self.ind.write_text(json.dumps(doc), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "INDICE_HUELLA_FIJADA_DISTINTA"):
            esp.subir(self.td / "s", indice=self.ind, gh=lambda a, entrada=None: "{}")

    def test_traer_baja_todos_los_assets_e_indexar_rellena_el_indice(self):
        self._bajar()
        origen = self.td / "s"

        def gh(args, entrada=None):
            return json.dumps({"id": 7, "assets": [{"id": i, "name": f.name} for i, f in enumerate(sorted(origen.iterdir()))]})

        def gh_fichero(args, destino):
            nombre = sorted(origen.iterdir())[int(args[0].rsplit("/", 1)[1])].name
            destino.write_bytes((origen / nombre).read_bytes())

        self.assertEqual(esp.traer(self.td / "t", indice=self.ind, gh=gh, gh_fichero=gh_fichero), 54)
        self.assertEqual(esp.indexar(self.td / "t", indice=self.ind), 53)
        doc = json.loads(self.ind.read_text(encoding="utf-8"))
        self.assertTrue(all(p["sha256"] for p in doc["piezas"]))
        self.assertEqual(doc["piezas"][-1]["contenido_sha256"], hashlib.sha256(PADRON_CRUDO).hexdigest())
        # una descarga corrupta no se indexa
        (self.td / "t" / "secciones_2025_03.geojson").write_bytes(b"corrupto")
        with self.assertRaisesRegex(SystemExit, "MANIFIESTO_NO_CUADRA"):
            esp.indexar(self.td / "t", indice=self.ind)

    def test_indexar_no_cambia_una_huella_ya_fijada(self):
        self._bajar("a")
        esp.indexar(self.td / "a", indice=self.ind)
        self._bajar("b", fetch=lambda url: CUERPO + b" ")
        with self.assertRaisesRegex(SystemExit, "INDICE_HUELLA_FIJADA_DISTINTA"):
            esp.indexar(self.td / "b", indice=self.ind)

    def test_el_script_del_mac_es_sh_valido_y_sin_variable_path(self):
        import re
        import subprocess
        ruta = Path(esp.__file__).with_name("espejo_ine_mac.sh")
        texto = ruta.read_text(encoding="utf-8")
        self.assertEqual(subprocess.run(["sh", "-n", str(ruta)]).returncode, 0)
        self.assertIsNone(re.search(r"(?m)^\s*path=", texto))  # en zsh `path` es PATH
        self.assertNotIn("!", texto.split("\n", 1)[1])  # `!` da «event not found» en zsh interactivo
        for requisito in ("gh", "python3", "curl", ".local/bin"):
            self.assertIn(requisito, texto)


if __name__ == "__main__":
    unittest.main()
