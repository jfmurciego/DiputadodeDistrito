"""T-532 (D-307 a): `publicado/<sha256>` responde por cada paquete con DOI real, y solo P50 deposita en Zenodo. Sin red ni token.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-11 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
"""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import doi_versiones as d  # noqa: E402

SHA_A, SHA_B = "a" * 64, "b" * 64
REAL = {"version": "1.1.0", "tag": "mapas-v1.1.0", "entorno": "Zenodo", "doi": "10.5281/zenodo.5", "concepto": "10.5281/zenodo.1",
        "fecha": "2026-12-11", "paquetes": [{"territorio": "aut01", "sha256": SHA_A}, {"territorio": "nac42", "sha256": SHA_B}]}
PRUEBA = dict(REAL, entorno="prueba", doi="10.5072/zenodo.5", concepto="10.5072/zenodo.1", paquetes=[{"territorio": "aut01", "sha256": "c" * 64}])


class Indice(unittest.TestCase):
    def test_responde_por_cada_sha_real_y_no_por_los_de_prueba(self):
        idx = d.indice_publicado([REAL, PRUEBA])
        self.assertEqual(sorted(idx), [SHA_A, SHA_B])
        self.assertEqual(idx[SHA_A], {"sha256": SHA_A, "territorio": "aut01", "version": "1.1.0", "tag": "mapas-v1.1.0",
                                      "doi": "10.5281/zenodo.5", "doi_url": "https://doi.org/10.5281/zenodo.5",
                                      "concepto": "10.5281/zenodo.1", "fecha": "2026-12-11"})

    def test_inmutable_e_idempotente(self):
        out = Path(tempfile.mkdtemp())
        self.assertTrue(d.escribir_indice([REAL], out))
        self.assertFalse(d.escribir_indice([REAL], out))
        with self.assertRaisesRegex(d.ErrorDoi, "DOI_SHA_CAMBIADO"):
            d.escribir_indice([dict(REAL, doi="10.5281/zenodo.9")], out)

    def test_main_comprobar_detecta_falta_y_sobra(self):
        tmp = Path(tempfile.mkdtemp())
        reg, out = tmp / "doi.json", tmp / "pub"
        reg.write_text(json.dumps({"versiones": [REAL]}), encoding="utf-8")
        args = ["indice", "--ruta", str(reg), "--salida", str(out)]
        self.assertEqual(d.main(args + ["--comprobar"]), 1)
        self.assertEqual(d.main(args), 0)
        self.assertEqual(d.main(args + ["--comprobar"]), 0)
        (out / ("d" * 64 + ".json")).write_text("{}", encoding="utf-8")
        self.assertEqual(d.main(args + ["--comprobar"]), 1)

    def test_el_arbol_versionado_esta_al_dia(self):
        self.assertEqual(d.main(["indice", "--comprobar"]), 0)


class SoloP50(unittest.TestCase):
    def test_ningun_otro_workflow_toca_zenodo(self):
        for f in (ROOT / ".github/workflows").glob("*.y*ml"):
            if f.name == "p50-publicacion-academica.yml":
                continue
            self.assertIsNone(re.search(r"zenodo_deposito|ZENODO_(SANDBOX_)?TOKEN|doi_versiones", f.read_text(encoding="utf-8")), f.name)


if __name__ == "__main__":
    unittest.main()
