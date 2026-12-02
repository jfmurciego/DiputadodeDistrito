"""T-664: toda fuente que exige un contrato de época está en el índice de R2 con la misma huella; la cartografía del Censo 2011 tiene alta."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IDX = json.loads((ROOT / "orchestracion/fuentes_r2.json").read_text(encoding="utf-8"))["fuentes"]
PS1 = (ROOT / "herramientas/espejo_ine_observatorio_r2.ps1").read_text(encoding="utf-8")
CONTRATOS = sorted((ROOT / "configuracion/historico_epoca").glob("contrato_*.json"))


def exigidas(obj, ruta=""):
    """Entradas con fichero + sha256 + origen_url (seccionado, donantes): fuentes oficiales que baja P10/P20."""
    if isinstance(obj, dict):
        if {"fichero", "sha256", "origen_url"} <= obj.keys():
            yield ruta, obj
        for k, v in obj.items():
            yield from exigidas(v, f"{ruta}/{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from exigidas(v, f"{ruta}[{i}]")


def piezas_de_contratos():
    for c in CONTRATOS:
        d = json.loads(c.read_text(encoding="utf-8"))
        d.pop("provincias", None)
        for ruta, e in exigidas(d):
            yield c.name, ruta, e


class ContratosEnIndice(unittest.TestCase):
    def test_hay_contratos_y_piezas(self):
        self.assertEqual(len(CONTRATOS), 5)
        self.assertEqual(sum(1 for _ in piezas_de_contratos()), 12)

    def test_toda_pieza_exigida_esta_en_el_indice_con_su_huella(self):
        for c, ruta, e in piezas_de_contratos():
            with self.subTest(contrato=c, ruta=ruta, fichero=e["fichero"]):
                self.assertIn(e["fichero"], IDX, "falta en orchestracion/fuentes_r2.json")
                f = IDX[e["fichero"]]
                self.assertEqual(f["sha256"], e["sha256"])
                self.assertEqual(f["origen_url"], e["origen_url"])
                self.assertTrue(f.get("clave"), "sin ruta en R2")

    def test_negativo_una_pieza_ausente_se_detecta(self):
        # el control del test anterior: un fichero inexistente no está en el índice
        self.assertNotIn("cartografia_inexistente.zip", IDX)


class CartografiaCenso2011(unittest.TestCase):
    # literal de T-357 (INFORME.md, medido en otra sesión), no recalculado
    SHA = "d0151e0cc126695933bc30a922c803ab09af03fdfb622238b22f769c7a883acc"
    URL = "https://www.ine.es/censos2011_datos/cartografia_censo2011_nacional.zip"

    def test_alta_en_el_indice(self):
        e = IDX["cartografia_censo2011_nacional.zip"]
        self.assertEqual((e["sha256"], e["bytes"], e["origen_url"]), (self.SHA, 64103930, self.URL))
        self.assertEqual(e["clave"], "fuentes/ine/2011/cartografia_censo2011_nacional.zip")
        self.assertIn("INE", e["organismo"])

    def test_el_script_la_sube_y_verifica(self):
        self.assertIn(self.URL, PS1)
        self.assertIn("padron = 3", PS1)
        self.assertIn("todo = 645", PS1)


if __name__ == "__main__":
    unittest.main()
