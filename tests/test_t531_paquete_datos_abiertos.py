#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba del paquete de datos abiertos reutilizable (T-531, E-4)
VERSIÓN: 1.0.0 · FECHA: 2026-11-30 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: un paquete mínimo (Álava real, 3 distritos; GeoJSON sintético de tres cuadrados) se empaqueta y se valida; un byte
  cambiado, un JSON-LD roto o una columna de menos dan error; el guion de 10 líneas pinta los tres distritos.
  El sha256 de resultados.csv de nac01 es el literal de datos/datos_abiertos/INDEX.json (b9e37ca0…), no recalculado.
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "herramientas"))
import paquete_datos_abiertos as pq  # noqa: E402

SHA_RESULTADOS_NAC01 = "b9e37ca06f5a61e5859bbaac13c967f2c5042c6c5d664e2ff957a6b08d008f6d"


def cuadrado(i):
    x = float(i)
    return {"type": "Feature", "properties": {"distrito": i},
            "geometry": {"type": "Polygon", "coordinates": [[[x, 0], [x + 1, 0], [x + 1, 1], [x, 1], [x, 0]]]}}


class PaqueteMinimo(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        real = ROOT / "datos/datos_abiertos"
        gj = json.dumps({"type": "FeatureCollection", "features": [cuadrado(1), cuadrado(2), cuadrado(3)]}).encode()
        (self.tmp / "nac01").mkdir()
        (self.tmp / "nac01" / "distritos.geojson").write_bytes(gj)
        shutil.copyfile(real / "nac01" / "resultados.csv", self.tmp / "nac01" / "resultados.csv")
        idx = json.loads((real / "INDEX.json").read_text(encoding="utf-8"))
        idx["territorios"] = {"nac01": idx["territorios"]["nac01"]}
        idx["territorios"]["nac01"]["geojson"]["sha256"] = pq.sha(gj)
        (self.tmp / "INDEX.json").write_text(json.dumps(idx), encoding="utf-8")
        shutil.copyfile(real / "index.html", self.tmp / "index.html")
        self.desc = pq.empaquetar(self.tmp)

    def test_paquete_valido(self):
        self.assertEqual(pq.validar(self.tmp), [])
        self.assertEqual(len(self.desc["resources"]), 4)  # distritos y resultados de nac01 + 2 CSV de votos
        self.assertEqual(self.desc["licenses"][0]["name"], "CC-BY-4.0")
        res = next(r for r in self.desc["resources"] if r["name"] == "nac01-resultados")
        self.assertEqual(res["hash"], "sha256:" + SHA_RESULTADOS_NAC01)

    def test_jsonld_dataset(self):
        m = pq.RE_LD.search((self.tmp / "index.html").read_text(encoding="utf-8"))
        ld = json.loads(m.group(1))
        self.assertEqual(ld["@type"], "Dataset")
        self.assertEqual(ld["license"], "https://creativecommons.org/licenses/by/4.0/deed.es")
        self.assertIn(SHA_RESULTADOS_NAC01, [d["sha256"] for d in ld["distribution"]])
        self.assertTrue(all(d["contentUrl"] for d in ld["distribution"]))

    def test_un_byte_cambiado(self):
        f = self.tmp / "nac01" / "resultados.csv"
        f.write_bytes(f.read_bytes().replace(b"127496", b"127497", 1))
        self.assertTrue(any("sha256" in e for e in pq.validar(self.tmp)))

    def test_sin_jsonld(self):
        h = self.tmp / "index.html"
        h.write_text(pq.RE_LD.sub("", h.read_text(encoding="utf-8")), encoding="utf-8")
        self.assertIn("index.html sin bloque application/ld+json", pq.validar(self.tmp))

    def test_distritos_que_no_son_1_a_k(self):
        gj = json.dumps({"type": "FeatureCollection", "features": [cuadrado(0), cuadrado(1), cuadrado(2)]}).encode()
        (self.tmp / "nac01" / "distritos.geojson").write_bytes(gj)
        self.assertTrue(any("1..3" in e for e in pq.validar(self.tmp)))

    def test_guion_de_10_lineas_pinta_la_provincia(self):
        guion = self.tmp / "pintar_provincia.py"
        self.assertLessEqual(len(guion.read_text(encoding="utf-8").splitlines()), 10)
        out = subprocess.run([sys.executable, "-I", str(guion), "nac01"], cwd=self.tmp, capture_output=True, text=True, check=True).stdout
        self.assertTrue(out.startswith("<svg"))
        self.assertEqual(out.count("<path"), 3)


class DescriptorReal(unittest.TestCase):
    def test_recursos_de_las_52_provincias(self):
        idx = json.loads((ROOT / "datos/datos_abiertos" / "INDEX.json").read_text(encoding="utf-8"))
        d = pq.construir_descriptor(ROOT / "datos/datos_abiertos", idx)
        self.assertEqual(len(d["resources"]), 52 * 2)  # sin votos/: no están en el árbol
        self.assertEqual({s["license"].split(" (")[0] for s in d["sources"]}, {"CC BY 4.0"})


if __name__ == "__main__":
    unittest.main()
