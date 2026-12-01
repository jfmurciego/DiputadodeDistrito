"""T-604 (R3 de la lista de corte a Cloudflare): `visor/v4/mapa/datos.json` nunca queda con `actual` vacío en `main`, y P40 para si lo está.

Nombre `test_visor_v4_*`: lo recoge el job «web» de P90 sin tocar su lista (lee `visor/v4`).
El valor esperado es literal: la dirección del índice que escribe `publicar_datos_web.py` en `ddd-web-datos` (`web/actual/actual.json`;
P40 del 30-11, run 46423835988, job «Subir datos y sitio a R2») bajo el dominio de datos (registro T-533).
"""
import json
import re
import tempfile
import unittest
from pathlib import Path

import yaml

from herramientas import publicar_sitio_r2 as s
from herramientas.publicar_datos_web import DatosWebError

RAIZ = Path(__file__).resolve().parents[1]
DATOS_JSON = RAIZ / "visor/v4/mapa/datos.json"
ESPERADA = "https://datos.diputadodedistrito.es/web/actual/actual.json"
REGLA_EXPLORAR = r"^https://[a-z0-9.-]+/[^?#]*actual\.json$"  # la de `cargarActual` en mapa/explorar.js


class DatosJsonDelRepo(unittest.TestCase):
    def test_actual_no_esta_vacio_y_es_la_direccion_del_indice(self):
        d = json.loads(DATOS_JSON.read_text(encoding="utf-8"))
        self.assertEqual(d, {"actual": ESPERADA})
        self.assertRegex(d["actual"], REGLA_EXPLORAR)

    def test_la_comprobacion_del_sitio_acepta_el_del_repo(self):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "mapa/datos.json"
            f.parent.mkdir(parents=True)
            f.write_bytes(DATOS_JSON.read_bytes())
            self.assertEqual(s.comprobar_datos_json_sitio(Path(t)), ESPERADA)


class GuardaDeActualVacio(unittest.TestCase):
    def sitio(self, contenido):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        r = Path(d.name)
        (r / "mapa").mkdir()
        (r / "index.html").write_text("<html>", encoding="utf-8")
        if contenido is not None:
            (r / "mapa/datos.json").write_text(contenido, encoding="utf-8")
        return r

    def test_vacio_ausente_o_invalido_para(self):
        for nombre, c in {"vacío": '{"actual": ""}', "espacios": '{"actual": "  "}', "sin campo": "{}", "ausente": None,
                          "no JSON": "{", "no es texto": '{"actual": 3}', "http": '{"actual": "http://datos.example/actual.json"}',
                          "otro fichero": '{"actual": "https://datos.example/web/otro.json"}'}.items():
            with self.subTest(nombre):
                with self.assertRaisesRegex(DatosWebError, "DATOS_JSON_SITIO"):
                    s.comprobar_datos_json_sitio(self.sitio(c))

    def test_la_publicacion_a_r2_no_sube_nada_si_esta_vacio(self):
        class R2Mudo:
            def __getattr__(self, n):
                raise AssertionError(f"no debía tocar R2: {n}")
        with self.assertRaisesRegex(DatosWebError, "DATOS_JSON_SITIO"):
            s.publicar(self.sitio('{"actual": ""}'), R2Mudo(), "1")

    def test_cli_comprobar_sitio(self):
        self.assertEqual(s.main(["--sitio", str(self.sitio('{"actual": ""}')), "--comprobar-sitio"]), 1)
        self.assertEqual(s.main(["--sitio", str(self.sitio(json.dumps({"actual": ESPERADA}))), "--comprobar-sitio"]), 0)


class P40CompruebaAntesDeDesplegar(unittest.TestCase):
    def test_se_comprueba_al_validar_el_sitio_y_antes_de_subir_a_pages(self):
        pasos = yaml.safe_load((RAIZ / ".github/workflows/p40-publicacion.yml").read_text(encoding="utf-8"))["jobs"]["publicar"]["steps"]
        donde = [n for n, p in enumerate(pasos) if "publicar_sitio_r2.py --sitio /tmp/site-candidate --comprobar-sitio" in p.get("run", "")]
        self.assertEqual(len(donde), 1)
        self.assertEqual(pasos[donde[0]]["name"], "Validar sitio candidato completo")
        subida = next(n for n, p in enumerate(pasos) if str(p.get("uses", "")).startswith("actions/upload-pages-artifact"))
        self.assertLess(donde[0], subida)


if __name__ == "__main__":
    unittest.main()
