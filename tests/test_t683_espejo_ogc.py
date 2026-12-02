# VERSIÓN: 1.0.0
# CAMBIOS: 1.0.0: fichero nuevo (T-683 (ii)): espejo de las respuestas OGC del INE con huella; espejo disponible, sin pieza, huella distinta, orden de bajar/indexar/subir.
# ANTERIOR: ninguna (fichero nuevo)
"""T-683 (ii): la adquisición prueba primero el espejo (release) y después el OGC, y verifica siempre el sha256 del índice."""
import hashlib
import json
import tempfile
import threading
import unittest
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
    def test_52_provincias_con_la_url_del_ogc(self):
        doc = json.loads(esp.INDICE.read_text(encoding="utf-8"))
        self.assertEqual([p["cpro"] for p in doc["piezas"]], [f"{n:02d}" for n in range(1, 53)])
        self.assertEqual(doc["release_tag"], "fuente-ine-ogc-secciones-2025")
        soria = next(p for p in doc["piezas"] if p["cpro"] == "42")
        # URL literal medida con la adquisición (CPRO='42', colección Secciones_2025)
        self.assertEqual(soria["url"], "https://www.ine.es/geoserver/ogc/features/v1/collections/WMS_INE_SECCIONES_G01%3ASecciones_2025/items?f=application%2Fgeo%2Bjson&filter=CPRO%3D%2742%27&filter-lang=cql2-text&limit=10000")
        self.assertEqual(len({p["url"] for p in doc["piezas"]}), 52)

    def test_cargar_indice_real_o_ausente(self):
        self.assertEqual(len(aq.cargar_indice_espejo()["piezas"]), 52)
        self.assertEqual(aq.cargar_indice_espejo(Path("/no/existe.json"))["piezas"], {})


class Herramienta(unittest.TestCase):
    def _indice_tmp(self, td):
        ruta = Path(td) / "indice.json"
        ruta.write_text(json.dumps(esp.indice_vacio(2025)), encoding="utf-8")
        return ruta

    def test_bajar_exige_bytes_iguales_en_dos_peticiones(self):
        with tempfile.TemporaryDirectory() as td:
            n = {"i": 0}

            def cambiante(url):
                n["i"] += 1
                return CUERPO + str(n["i"]).encode()

            with self.assertRaisesRegex(SystemExit, "NO_DETERMINISTA CPRO=01"):
                esp.bajar(2025, Path(td) / "s", fetch=cambiante)

    def test_bajar_indexar_subir_sin_sobrescribir(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            ind = self._indice_tmp(td)
            man = esp.bajar(2025, td / "s", fetch=lambda url: CUERPO)
            self.assertEqual(len(man["piezas"]), 52)
            self.assertTrue(all(p["sha256"] == SHA for p in man["piezas"]))
            with self.assertRaisesRegex(SystemExit, "INDICE_SIN_HUELLAS"):
                esp.subir(td / "s", indice=ind, gh=lambda a, entrada=None: "{}")
            self.assertEqual(esp.indexar(td / "s", indice=ind), 52)
            doc = json.loads(ind.read_text(encoding="utf-8"))
            self.assertTrue(all(p["sha256"] == SHA and p["bytes"] == len(CUERPO) for p in doc["piezas"]))
            llamadas = []

            def gh(args, entrada=None):
                llamadas.append(args)
                if "releases/tags/fuente-ine-ogc-secciones-2025" in args[0]:
                    return json.dumps({"id": 7, "assets": [{"name": "secciones_2025_01.geojson", "size": len(CUERPO)}]})
                return "{}"

            self.assertEqual(esp.subir(td / "s", indice=ind, gh=gh), 51)  # el 01 ya estaba con el mismo tamaño
            subidas = [a[2] for a in llamadas if a[0] == "-X" and "uploads.github.com" in a[2]]
            self.assertEqual(len(subidas), 51)
            self.assertTrue(all("/releases/7/assets?name=secciones_2025_" in u for u in subidas))

            def gh_distinto(args, entrada=None):
                return json.dumps({"id": 7, "assets": [{"name": "secciones_2025_01.geojson", "size": 1}]})

            with self.assertRaisesRegex(SystemExit, "ASSET_DISTINTO"):
                esp.subir(td / "s", indice=ind, gh=gh_distinto)

    def test_indexar_no_cambia_una_huella_ya_fijada(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            ind = self._indice_tmp(td)
            esp.bajar(2025, td / "a", fetch=lambda url: CUERPO)
            esp.indexar(td / "a", indice=ind)
            esp.bajar(2025, td / "b", fetch=lambda url: CUERPO + b" ")
            with self.assertRaisesRegex(SystemExit, "INDICE_HUELLA_FIJADA_DISTINTA"):
                esp.indexar(td / "b", indice=ind)


if __name__ == "__main__":
    unittest.main()
