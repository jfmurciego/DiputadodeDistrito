"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba de que toda fuente que exige un contrato de época está en el índice de R2 con la misma huella (T-664)
VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: los contratos de motor/configuracion/historico_epoca/ citan ficheros con sha256 y URL; si falta alguno en motor/orchestracion/fuentes_r2.json
  (o con otra huella o sin ruta en R2) el test falla. La cartografía del Censo 2011 tiene alta con huella de T-357.
"""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IDX = json.loads((ROOT / "motor/orchestracion/fuentes_r2.json").read_text(encoding="utf-8"))["fuentes"]
PS1 = (ROOT / "motor/herramientas/espejo_ine_observatorio_r2.ps1").read_text(encoding="utf-8")
CONTRATOS = sorted((ROOT / "motor/configuracion/historico_epoca").glob("contrato_*.json"))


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


def problemas(indice):
    """Lista de incumplimientos de las piezas de los contratos contra un índice dado (vacía = todo en regla)."""
    out = []
    for c, ruta, e in piezas_de_contratos():
        f = indice.get(e["fichero"])
        if f is None:
            out.append(f"{c} {ruta}: {e['fichero']} falta en el índice")
        elif f.get("sha256") != e["sha256"] or f.get("origen_url") != e["origen_url"]:
            out.append(f"{c} {ruta}: {e['fichero']} con otra huella o URL")
        elif not f.get("clave"):
            out.append(f"{c} {ruta}: {e['fichero']} sin ruta en R2")
    return out


class ContratosEnIndice(unittest.TestCase):
    def test_hay_contratos_y_piezas(self):
        self.assertEqual(len(CONTRATOS), 5)
        self.assertEqual(sum(1 for _ in piezas_de_contratos()), 12)

    def test_toda_pieza_exigida_esta_en_el_indice_con_su_huella(self):
        self.assertEqual(problemas(IDX), [])

    def test_negativo_quitar_una_pieza_del_indice_hace_fallar(self):
        sin = {k: v for k, v in IDX.items() if k != "cartografia_censo2011_nacional.zip"}
        self.assertEqual(len(problemas(sin)), 1)
        self.assertIn("cartografia_censo2011_nacional.zip falta", problemas(sin)[0])

    def test_negativo_huella_distinta_o_sin_clave_hace_fallar(self):
        otra = {k: dict(v) for k, v in IDX.items()}
        otra["seccionado_2012.zip"]["sha256"] = "0" * 64
        otra["seccionado_2015.zip"]["clave"] = None
        self.assertTrue(any("seccionado_2012.zip con otra huella" in x for x in problemas(otra)))
        self.assertTrue(any("seccionado_2015.zip sin ruta" in x for x in problemas(otra)))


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
