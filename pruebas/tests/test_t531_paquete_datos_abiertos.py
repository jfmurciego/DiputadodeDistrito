#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba del paquete de datos abiertos reutilizable (T-531, E-4)
VERSIÓN: 1.1.0 · FECHA: 2026-12-20 · ESTADO: candidato
CAMBIOS: 1.1.0 (M-A1-06): `sources` del descriptor ya no son solo dos fuentes oficiales con CC BY 4.0: `DescriptorReal` espera las fuentes acreditadas con su licencia y la población del INE «sin acreditar»; `PaqueteMinimo`
  espera además los votos de elecciones anteriores a la vigente como fuente secundaria (Observatorio); `FuentesDelPaquete` prueba que esa fuente aparece solo si `votos/` lleva elecciones anteriores. El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t531_paquete_datos_abiertos_v1.0.0_20261220.py
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR (1.0.0): ninguna (fichero nuevo)
FUNCIÓN: un paquete mínimo (Álava real, 3 distritos; GeoJSON sintético de tres cuadrados) se empaqueta y se valida; un byte
  cambiado, un JSON-LD roto o una columna de menos dan error; el guion de 10 líneas pinta los tres distritos.
  El sha256 de resultados.csv de nac01 es el literal de datos/abiertos/INDEX.json (b9e37ca0…), no recalculado.
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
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
        real = ROOT / "datos/abiertos"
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

    def test_fuentes_del_descriptor_incluyen_la_secundaria_de_los_votos(self):
        """M-A1-06: `sources` nombra todo de lo que parte el paquete; los votos de `votos/` anteriores a la vigente son del Observatorio, sin licencia acreditada."""
        fuentes = self.desc["sources"]
        self.assertEqual([(s["rol"], s["path"].split("/")[2]) for s in fuentes],
                         [("resultados", "infoelectoral.interior.gob.es"), ("secciones", "www.ine.es"), ("población", "www.ine.es"),
                          ("resultados", "nazioenbehatokia.eus")])
        for s in fuentes[:2]:
            self.assertTrue(s["license"].startswith("CC BY 4.0"), s)
            self.assertIn("acreditada_en", s)
        for s in fuentes[2:]:
            self.assertEqual(s["license"], pq.SIN_ACREDITAR, s)
            self.assertTrue(s["license"].startswith("sin acreditar"), s)  # la licencia que no consta se dice, no se calla
            self.assertNotIn("acreditada_en", s)
        self.assertTrue(fuentes[3]["nota"].startswith("votos de "), fuentes[3])
        self.assertIn("fuente secundaria no oficial", fuentes[3]["title"])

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
        idx = json.loads((ROOT / "datos/abiertos" / "INDEX.json").read_text(encoding="utf-8"))
        d = pq.construir_descriptor(ROOT / "datos/abiertos", idx)
        self.assertEqual(len(d["resources"]), 52 * 2)  # sin votos/: no están en el árbol
        # M-A1-06: sin votos/ no hay fuente secundaria; lo que una regla acredita (resultados, secciones) lleva CC BY 4.0 y la población del INE dice «sin acreditar»
        self.assertEqual([s["rol"] for s in d["sources"]], ["resultados", "secciones", "población"])
        self.assertEqual({s["license"].split(" (")[0] for s in d["sources"] if "acreditada_en" in s}, {"CC BY 4.0"})
        self.assertEqual({s["license"] for s in d["sources"] if "acreditada_en" not in s}, {pq.SIN_ACREDITAR})
        self.assertTrue(pq.SIN_ACREDITAR.startswith("sin acreditar"))


class FuentesDelPaquete(unittest.TestCase):
    """`_elecciones_anteriores` y `_licencias_fuentes`: la fuente secundaria de los votos aparece solo si `votos/` lleva elecciones anteriores a la vigente."""

    def _paquete(self, elecciones):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        if elecciones is not None:
            (tmp / "votos").mkdir()
            lineas = ["eleccion,territorio,distrito,partido,votos"] + [f"{e},nac01,1,X,10" for e in elecciones]
            (tmp / "votos" / pq.dav.F_VOTOS).write_text("\n".join(lineas) + "\n", encoding="utf-8")
        return tmp

    def test_solo_cuentan_las_anteriores_a_la_vigente(self):
        v = pq.dav.VIGENTE
        self.assertEqual(pq._elecciones_anteriores(self._paquete([v, "201911", "201111", "201911"])), ["201111", "201911"])
        self.assertEqual(pq._elecciones_anteriores(self._paquete([v])), [])
        self.assertEqual(pq._elecciones_anteriores(self._paquete(None)), [])

    def test_sin_votos_anteriores_no_hay_fuente_secundaria(self):
        self.assertEqual([s["rol"] for s in pq._licencias_fuentes([])], ["resultados", "secciones", "población"])
        con = pq._licencias_fuentes(["201111", "201904"])
        self.assertEqual([s["rol"] for s in con], ["resultados", "secciones", "población", "resultados"])
        self.assertEqual(con[-1]["nota"], "votos de 2011-11, 2019-04")

    def test_el_descriptor_toma_las_elecciones_del_csv_del_paquete(self):
        tmp = self._paquete(["201512", pq.dav.VIGENTE])
        idx = {"licencia": {"id": "CC-BY-4.0", "url": "https://creativecommons.org/licenses/by/4.0/", "nombre": "CC BY 4.0"},
               "schema": "ddd.datos-abiertos/1", "territorios": {}, "atribucion": "Diputado de Distrito"}
        self.assertEqual(pq.construir_descriptor(tmp, idx)["sources"][-1]["nota"], "votos de 2015-12")
        solo = self._paquete([pq.dav.VIGENTE])
        self.assertEqual([s["rol"] for s in pq.construir_descriptor(solo, idx)["sources"]], ["resultados", "secciones", "población"])


if __name__ == "__main__":
    unittest.main()
