"""T-678 (diseño T-532): registro versión → DOI de P50 y plan B de la web. Sin red ni token.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
Esperados literales (informe tal como lo devuelve `zenodo_deposito.py depositar` en el sandbox).
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "herramientas"))
import doi_versiones as d  # noqa: E402

SHA_A, SHA_B = "a" * 64, "b" * 64
SUMAS = f"{SHA_A}  ddd-aut01-v1.1.0.tar.gz\n{SHA_B}  ddd-nac42-v1.1.0.tar.gz\n{'c' * 64}  ddd-aut01-v1.0.0.tar.gz\n"
INFORME = {"destino": "prueba", "deposito_id": 1001, "publicado": True, "version": "1.1.0", "tag": "mapas-v1.1.0",
           "doi": "10.5072/zenodo.1002", "doi_concepto": "10.5072/zenodo.1000"}


class Registro(unittest.TestCase):
    def setUp(self):
        self.ruta = Path(tempfile.mkdtemp()) / "doi_versiones.json"

    def test_prueba_de_aceptacion_tras_p50_en_sandbox(self):
        fila = d.fila_de(INFORME, SUMAS, "2026-12-02")
        self.assertTrue(d.anadir(self.ruta, fila))
        v = json.loads(self.ruta.read_text(encoding="utf-8"))["versiones"]
        self.assertEqual(v, [{"version": "1.1.0", "tag": "mapas-v1.1.0", "entorno": "prueba", "doi": "10.5072/zenodo.1002",
                              "concepto": "10.5072/zenodo.1000", "fecha": "2026-12-02",
                              "paquetes": [{"territorio": "aut01", "sha256": SHA_A}, {"territorio": "nac42", "sha256": SHA_B}]}])

    def test_solo_anade_y_es_idempotente(self):
        fila = d.fila_de(INFORME, SUMAS, "2026-12-02")
        d.anadir(self.ruta, fila)
        self.assertFalse(d.anadir(self.ruta, fila))
        otra = dict(fila, doi="10.5072/zenodo.9999")
        with self.assertRaisesRegex(d.ErrorDoi, "DOI_YA_REGISTRADO"):
            d.anadir(self.ruta, otra)
        self.assertEqual(len(json.loads(self.ruta.read_text(encoding="utf-8"))["versiones"]), 1)

    def test_no_se_inventa_el_doi(self):
        for malo in ({**INFORME, "publicado": False, "doi": None}, {**INFORME, "doi": "10.1234/otro"},
                     {**INFORME, "destino": "Zenodo", "doi": "10.5072/zenodo.5"}, {**INFORME, "version": "1.1"}):
            with self.assertRaises(d.ErrorDoi):
                d.fila_de(malo, SUMAS, "2026-12-02")
        with self.assertRaisesRegex(d.ErrorDoi, "DOI_SIN_PAQUETES"):
            d.fila_de(INFORME, "", "2026-12-02")

    def test_falla_si_una_version_publicada_no_tiene_fila(self):
        filas = [d.fila_de(INFORME, SUMAS, "2026-12-02")]
        self.assertEqual(d.faltantes(["1.1.0"], filas, "prueba"), [])
        self.assertEqual(d.faltantes(["1.1.0", "1.2.0"], filas, "prueba"), ["1.2.0"])
        self.assertEqual(d.faltantes(["1.1.0"], filas, "Zenodo"), ["1.1.0"])  # la de prueba no cuenta como real
        d.anadir(self.ruta, filas[0])
        self.assertEqual(d.main(["comprobar", "--version", "1.1.0", "--entorno", "prueba", "--ruta", str(self.ruta)]), 0)
        self.assertEqual(d.main(["comprobar", "--version", "1.2.0", "--entorno", "prueba", "--ruta", str(self.ruta)]), 1)


class FicheroDelRepositorio(unittest.TestCase):
    def test_formato_y_sin_duplicados(self):
        dat = json.loads((ROOT / "visor/v4/doi_versiones.json").read_text(encoding="utf-8"))
        self.assertEqual(dat["serie"]["doi"], "10.5281/zenodo.24448721")
        claves = [(f["version"], f["entorno"]) for f in dat["versiones"]]
        self.assertEqual(len(claves), len(set(claves)))
        for f in dat["versiones"]:
            self.assertRegex(f["doi"], d.DOI[f["entorno"]].pattern)

    def test_la_web_lleva_el_doi_de_la_serie_escrito_plan_b(self):
        h = (ROOT / "visor/v4/comprender.html").read_text(encoding="utf-8")
        self.assertIn('data-doi-version', h)
        self.assertIn("doi:10.5281/zenodo.24448721", h)  # sin JS ni JSON, la serie se ve
        self.assertIn('<script src="doi.js" defer></script>', h)
        self.assertIn('data-doi-version-valor hidden', h)  # la versión no aparece hasta que haya DOI


class Workflow(unittest.TestCase):
    def test_registrar_doi_solo_sandbox_y_con_la_app_de_registro(self):
        import yaml
        w = yaml.safe_load((ROOT / ".github/workflows/p50-publicacion-academica.yml").read_text(encoding="utf-8"))
        j = w["jobs"]["registrar_doi"]
        self.assertIn("inputs.destino == 'prueba'", j["if"])  # lo real exige la frase del propietario
        self.assertEqual(j["environment"], "registro")
        pasos = "\n".join(s.get("run", "") + str(s.get("env", "")) for s in j["steps"])
        self.assertIn("DDD_REGISTRO_APP_KEY", pasos)
        self.assertIn("Solo se registra el sandbox", pasos)

    def test_prueba_no_acepta_doi_real(self):
        with self.assertRaises(d.ErrorDoi):
            d.fila_de({**INFORME, "doi": "10.5281/zenodo.1002"}, SUMAS, "2026-12-02")
