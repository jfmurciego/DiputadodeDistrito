#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: tests de `auditar_distorsion_crs` — medición del CRS de trabajo frente a la UTM local (M-A2-19)
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Aristas que cambian de CRS, frontera cerca del umbral y huecos entre componentes
FECHA: 2026-12-18
ESTADO: candidato
QUÉ HACE: con cuadrados sintéticos en EPSG:25828 (UTM 28N, la zona de Tenerife) cuyas fronteras compartidas miden, a mano, 1,010 m (vertical),
  0,99 m (horizontal) y 50 m, comprueba que EPSG:3035 (que encoge ~1,3 % al norte y estira ~1,5 % al este en esa zona) cambia exactamente dos
  aristas, que quedan listadas con su longitud en cada CRS, que las dos están a menos del 5 % del umbral de 1,0 m y que la distancia entre las
  componentes de la UTM (con un hueco de 5.000 m construido a mano) salen tal cual; añade el control (mismo CRS = nada cambia), la UTM local por zona, el
  rechazo de un CRS en grados, el contrato como fuente del CRS y del umbral, el JSON determinista y Soria (572 aristas en EPSG:3035 y en
  EPSG:25830, cifra de la auditoría) con el extracto versionado.
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: la auditoría del 18-12 (H-A2-18) midió con datos reales Tenerife (1.789 aristas con EPSG:3035 y 1.791 con UTM 28, +3,7 % de longitud
  máxima), Las Palmas (1.895 = 1.895) y Madrid (12.410 en ambos CRS, 3 aristas con borde entre 1,0 y 1,1 m). El seccionado nacional no está en
  la imagen de CI: esas cifras se reprodujeron en local (ver el registro) y aquí se prueba el mecanismo con geometría sintética.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

import geopandas as gpd
from shapely.geometry import Polygon, box

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "motor") not in sys.path:
    sys.path.insert(0, str(ROOT / "motor"))

from herramientas import auditar_distorsion_crs as adc  # noqa: E402

X0, Y0 = 340000.0, 3140000.0  # UTM 28N, ~28,4 N y 16,6 O (Tenerife)
SORIA = ROOT / "motor/ejemplos/soria_2025/datos/seccionado_soria_2025.zip"


def secciones():
    """A (100 x 100) con B al este (borde vertical de 1,010 m), C al norte (horizontal de 0,99 m), E al norte (horizontal de 50 m) y D lejos.

    Los vecinos comparten los mismos vértices (como el seccionado real): si un borde largo de A cubriera uno corto de B sin vértice común, al
    reproyectar los contornos dejarían de ser colineales y M02 vería longitud 0 en cualquier CRS que no sea el de origen.
    """
    filas = {
        "A": Polygon([(X0, Y0), (X0 + 100, Y0), (X0 + 100, Y0 + 1.010), (X0 + 100, Y0 + 100), (X0 + 50, Y0 + 100), (X0 + 0.99, Y0 + 100), (X0, Y0 + 100)]),
        "B": box(X0 + 100, Y0, X0 + 200, Y0 + 1.010),
        "C": box(X0, Y0 + 100, X0 + 0.99, Y0 + 200),
        "E": box(X0 + 50, Y0 + 100, X0 + 100, Y0 + 150),
        "D": box(X0 + 5200, Y0, X0 + 5300, Y0 + 100),
    }
    return gpd.GeoDataFrame({"CUSEC": list(filas), "CPRO": "38"}, geometry=list(filas.values()), crs="EPSG:25828")


class DistorsionSintetica(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.medida = adc.medir(secciones(), campo_seccion="CUSEC")["38"]

    def test_el_crs_de_referencia_es_la_utm_local_y_el_de_trabajo_el_pedido(self):
        self.assertEqual((self.medida["crs_trabajo"], self.medida["crs_referencia"]), ("EPSG:3035", "EPSG:25828"))

    def test_cambian_exactamente_dos_aristas_con_su_longitud_en_cada_crs(self):
        a = self.medida["aristas"]
        self.assertEqual((a["referencia"], a["trabajo"], a["comunes"], a["solo_referencia"], a["solo_trabajo"]), (2, 2, 1, 1, 1))
        por_par = {(c["u"], c["v"]): c for c in self.medida["cambian"]}
        self.assertEqual(sorted(por_par), [("A", "B"), ("A", "C")])
        ab, ac = por_par[("A", "B")], por_par[("A", "C")]
        self.assertEqual((ab["solo_en"], ab["frontera_referencia_m"]), ("referencia", 1.010))   # vertical: 3035 la encoge por debajo de 1,0 m
        self.assertTrue(0.99 < ab["frontera_trabajo_m"] < 1.0, ab)
        self.assertEqual((ac["solo_en"], ac["frontera_referencia_m"]), ("trabajo", 0.99))        # 0,99 m en UTM: contacto, pero no arista...
        self.assertTrue(1.0 < ac["frontera_trabajo_m"] < 1.01, ac)                               # ...y 3035 la estira por encima de 1,0 m

    def test_las_dos_estan_a_menos_del_5_por_ciento_del_umbral(self):
        pares = sorted((c["u"], c["v"]) for c in self.medida["cerca_umbral"])
        self.assertEqual(pares, [("A", "B"), ("A", "C")])  # A-E (50 m) no está cerca; C-E y demás ni se tocan
        fila_ac = next(c for c in self.medida["cerca_umbral"] if (c["u"], c["v"]) == ("A", "C"))
        self.assertEqual(fila_ac["frontera_referencia_m"], 0.99)  # 0,99 m: el contacto existe aunque no sea arista

    def test_razon_de_longitud_de_la_arista_comun(self):
        r = self.medida["razon_longitud"]  # solo A-E (50 m horizontales): el este se estira ~1,5 % en esta zona
        self.assertTrue(0.014 < r["media"] < 0.016, r)
        self.assertEqual((r["media"], r["maxima"], r["minima"]), (r["maxima"], r["maxima"], r["maxima"]))

    def test_huecos_entre_componentes_son_los_construidos_a_mano(self):
        c = self.medida["componentes"]  # en UTM: {A, B, E}, {C} (su frontera de 0,99 m no es arista) y {D}
        self.assertEqual((c["n"], c["tamanos"]), (3, [3, 1, 1]))
        self.assertEqual(c["distancias_entre_componentes"], [
            {"a": "A", "b": "C", "secciones_a": 3, "secciones_b": 1, "distancia_m": 0.0},        # se tocan: separadas solo por el umbral
            {"a": "A", "b": "D", "secciones_a": 3, "secciones_b": 1, "distancia_m": 5000.0},     # borde este de B (x0+200) a D (x0+5200)
            {"a": "C", "b": "D", "secciones_a": 1, "secciones_b": 1, "distancia_m": 5199.01},    # borde este de C (x0+0,99) a D
        ])

    def test_control_mismo_crs_no_cambia_nada(self):
        m = adc.medir(secciones(), campo_seccion="CUSEC", crs_trabajo="EPSG:25828")["38"]
        self.assertEqual((m["aristas"]["solo_trabajo"], m["aristas"]["solo_referencia"], m["cambian"]), (0, 0, []))
        self.assertEqual(m["razon_longitud"], {"media": 0.0, "maxima": 0.0, "minima": 0.0})

    def test_margen_y_umbral_se_pueden_cambiar(self):
        estrecho = adc.medir(secciones(), campo_seccion="CUSEC", margen=0.004)["38"]
        self.assertEqual(sorted((c["u"], c["v"]) for c in estrecho["cerca_umbral"]), [("A", "B")])  # 0,997 m (3035) a 0,3 %; A-C: 1,005 m a 0,5 %: fuera
        self.assertEqual(estrecho["cerca_umbral"][0]["frontera_referencia_m"], 1.01)
        umbral_2 = adc.medir(secciones(), campo_seccion="CUSEC", umbral=2.0)["38"]
        self.assertEqual((umbral_2["aristas"]["referencia"], umbral_2["aristas"]["trabajo"], umbral_2["cambian"]), (1, 1, []))  # solo A-E (50 m)

    def test_json_determinista(self):
        a = adc.a_texto(adc.medir(secciones(), campo_seccion="CUSEC"))
        b = adc.a_texto(adc.medir(secciones().iloc[::-1].reset_index(drop=True), campo_seccion="CUSEC"))
        self.assertEqual(a, b)  # el orden de las filas de entrada no cambia el informe
        self.assertEqual(a, json.dumps(json.loads(a), ensure_ascii=False, indent=2, sort_keys=True) + "\n")

    def test_crs_en_grados_se_rechaza(self):
        with self.assertRaisesRegex(SystemExit, "CRS_NO_METRICO"):
            adc.medir(secciones(), campo_seccion="CUSEC", crs_trabajo="EPSG:4326")


class UtmLocal(unittest.TestCase):
    def test_zona_por_longitud_y_hemisferio(self):
        casos = [((-3.7, 40.4), "EPSG:25830"), ((-16.6, 28.4), "EPSG:25828"), ((2.2, 41.4), "EPSG:25831"), ((-8.0, 42.0), "EPSG:25829"),
                 ((10.0, 52.0), "EPSG:25832"), ((-70.0, -33.0), "EPSG:32719"), ((-100.0, 20.0), "EPSG:32614")]
        for (lon, lat), esperado in casos:
            self.assertEqual(adc.crs_utm_local(lon, lat), esperado, (lon, lat))


class Contrato(unittest.TestCase):
    def test_el_contrato_aporta_crs_umbral_y_predicado_y_no_se_modifica(self):
        with tempfile.TemporaryDirectory() as td:
            ruta = Path(td) / "c.yaml"
            texto = ("modulos:\n  modulo_02_construir_adyacencias:\n    predicate: contact\n    working_crs: EPSG:3035\n"
                     "    min_shared_border_m: 1.5\n    max_precision_overlap_area_m2: 2\n")
            ruta.write_text(texto, encoding="utf-8")
            p = adc.parametros_del_contrato(ruta)
            self.assertEqual((p["crs_trabajo"], p["umbral"], p["predicado"], p["max_solape"]), ("EPSG:3035", 1.5, "contact", 2.0))
            self.assertEqual(ruta.read_text(encoding="utf-8"), texto)


class SoriaVersionada(unittest.TestCase):
    # foto: 2026-12-18 572 aristas de Soria (218 secciones del extracto versionado) en EPSG:3035 y EPSG:25830: cifra de la auditoría H-A2-04
    def test_soria_tiene_las_mismas_572_aristas_en_los_dos_crs(self):
        with tempfile.TemporaryDirectory() as td:
            salida = Path(td) / "soria.json"
            self.assertEqual(adc.main(["--seccionado", str(SORIA), "--provincias", "42", "--salida", str(salida)]), 0)
            informe = json.loads(salida.read_text(encoding="utf-8"))
        soria = informe["provincias"]["42"]
        self.assertEqual((soria["crs_trabajo"], soria["crs_referencia"], soria["secciones"]), ("EPSG:3035", "EPSG:25830", 218))
        self.assertEqual(soria["aristas"], {"trabajo": 572, "referencia": 572, "comunes": 572, "solo_trabajo": 0, "solo_referencia": 0})
        self.assertEqual(soria["cambian"], [])
        self.assertLess(abs(soria["razon_longitud"]["maxima"]), 0.0096)  # la auditoría: la frontera difiere hasta 0,96 % entre 3035 y 25830
        self.assertEqual(soria["componentes"]["tamanos"], [218])


if __name__ == "__main__":
    unittest.main()
