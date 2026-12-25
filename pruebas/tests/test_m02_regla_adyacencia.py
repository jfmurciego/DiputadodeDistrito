"""PROYECTO: Diputado de Distrito
PRUEBA: M-A2-04 (auditoría 2026-12-18), batería independiente de la regla de adyacencia de M02 (`iter_edges`).
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — fichero nuevo. Solo pruebas: M02 no se toca.
MOTIVO: ningún test cubría la regla central de P22 con casos independientes (vértice, 0,99/1,00/1,01 m, solape, islas, hueco).
  La regla vigente es `contact` con `min_shared_border_m` = 1,0 y `max_precision_overlap_area_m2` = 1,0 (los 120 contratos
  `_2025`), no la que describe `documentacion/MODULOS/M02_ADYACENCIAS.md` («`touches`, sin longitud mínima»): aquí se fija el
  comportamiento ACTUAL (valores literales + un cálculo shapely escrito en este fichero) y se marcan con «FIJADO» los casos que
  documentan un límite conocido (no un acierto); no cambia ningún umbral ni la regla.
Valor esperado: literales deducidos a mano de la geometría (celdas de 1.000 m, bordes de w m, solapes de w·h m²).
"""
from __future__ import annotations

import importlib.util
import itertools
import unittest
from pathlib import Path

import geopandas as gpd
from shapely.geometry import Polygon, box

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("ddd_m02_regla_adyacencia", ROOT / "motor/modulos" / "02_construir_adyacencias.py")
M02 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M02)

X0, Y0 = 500000.0, 4600000.0  # metros, EPSG:25830


def aristas(poligonos, *, predicado="contact", min_borde=1.0, max_solape=1.0, crs="EPSG:25830", trabajo="EPSG:25830"):
    """Ejecuta `iter_edges` y devuelve (pares ordenados, longitud compartida por par)."""
    gdf = gpd.GeoDataFrame({"id": [i for i, _ in poligonos]}, geometry=[g for _, g in poligonos], crs=crs)
    longitudes: dict = {}
    pares = sorted(M02.iter_edges(gdf, "id", predicado, min_borde, max_solape, 0.0, 0.0, 0, 0, trabajo, longitudes))
    return pares, longitudes


def vecinas_independiente(poligonos, min_borde=1.0, max_solape=1.0):
    """La regla escrita aquí con shapely, sin pasar por M02: vecinas si comparten ≥ `min_borde` m de frontera y su solape
    no supera `max_solape` m². Si solo se tocan, la frontera es la longitud de la intersección de los polígonos; si se
    solapan, la de la intersección de sus contornos."""
    out = {}
    for (a, ga), (b, gb) in itertools.combinations(sorted(poligonos, key=lambda p: p[0]), 2):
        inter = ga.intersection(gb)
        if inter.is_empty:
            continue
        solape = inter.area
        borde = inter.length if solape == 0 else ga.boundary.intersection(gb.boundary).length
        if borde >= min_borde and solape <= max_solape:
            out[(a, b)] = round(borde, 3)
    return out


def rejilla(n=3, lado=1000.0):
    return [(f"r{i}c{j}", box(X0 + j * lado, Y0 + i * lado, X0 + (j + 1) * lado, Y0 + (i + 1) * lado))
            for i in range(n) for j in range(n)]


HORIZONTALES = [("r0c0", "r0c1"), ("r0c1", "r0c2"), ("r1c0", "r1c1"), ("r1c1", "r1c2"), ("r2c0", "r2c1"), ("r2c1", "r2c2")]
VERTICALES = [("r0c0", "r1c0"), ("r0c1", "r1c1"), ("r0c2", "r1c2"), ("r1c0", "r2c0"), ("r1c1", "r2c1"), ("r1c2", "r2c2")]
DIAGONALES = [("r0c0", "r1c1"), ("r0c1", "r1c0"), ("r0c1", "r1c2"), ("r0c2", "r1c1"),
              ("r1c0", "r2c1"), ("r1c1", "r2c0"), ("r1c1", "r2c2"), ("r1c2", "r2c1")]


class RejillaTresPorTres(unittest.TestCase):
    def test_doce_aristas_de_mil_metros(self):
        pares, longitud = aristas(rejilla())
        self.assertEqual(pares, sorted(HORIZONTALES + VERTICALES))
        self.assertEqual(len(pares), 12)
        self.assertEqual(set(longitud.values()), {1000.0})
        self.assertEqual(vecinas_independiente(rejilla()), {p: 1000.0 for p in pares})

    def test_el_umbral_de_un_metro_es_lo_que_deja_fuera_las_8_diagonales_de_vertice(self):
        pares, longitud = aristas(rejilla(), min_borde=0.0)
        self.assertEqual(len(pares), 20)
        self.assertEqual(pares, sorted(HORIZONTALES + VERTICALES + DIAGONALES))
        self.assertEqual({longitud[d] for d in DIAGONALES}, {0.0})
        self.assertEqual(vecinas_independiente(rejilla(), min_borde=0.0).keys(), set(pares))

    def test_touches_y_intersects_con_el_mismo_umbral_dan_las_mismas_12(self):
        for predicado in ("touches", "intersects"):
            pares, _ = aristas(rejilla(), predicado=predicado)
            self.assertEqual(len(pares), 12, predicado)

    def test_FIJADO_la_regla_documentada_en_M02_md_daria_20_aristas_y_la_del_codigo_12(self):
        # M02_ADYACENCIAS.md («Criterio vigente»): `touches` y «sin longitud mínima de frontera»: un contacto solo por
        # vértice SERÍA arista (20 en la rejilla). El código y los contratos usan `contact` + 1 m (12). No se cambia: se fija.
        documentada, _ = aristas(rejilla(), predicado="touches", min_borde=0.0)
        vigente, _ = aristas(rejilla())
        self.assertEqual((len(documentada), len(vigente)), (20, 12))

    def test_pares_ordenados_y_resultado_estable_con_el_orden_de_entrada_invertido(self):
        directo, _ = aristas(rejilla())
        invertido, _ = aristas(list(reversed(rejilla())))
        self.assertEqual(directo, invertido)
        self.assertTrue(all(a < b for a, b in directo))


class UmbralDeFrontera(unittest.TestCase):
    @staticmethod
    def _par(ancho):
        # Q a la derecha de P comparte con él un tramo vertical de `ancho` m (x = X0+1000, y de Y0+1000-ancho a Y0+1000).
        return [("P", box(X0, Y0, X0 + 1000, Y0 + 1000)),
                ("Q", box(X0 + 1000, Y0 + 1000 - ancho, X0 + 2000, Y0 + 2000 - ancho))]

    def test_099_m_no_es_arista(self):
        self.assertEqual(aristas(self._par(0.99))[0], [])

    def test_100_m_es_arista(self):
        pares, longitud = aristas(self._par(1.0))
        self.assertEqual(pares, [("P", "Q")])
        self.assertEqual(longitud[("P", "Q")], 1.0)

    def test_101_m_es_arista(self):
        pares, longitud = aristas(self._par(1.01))
        self.assertEqual(pares, [("P", "Q")])
        self.assertEqual(longitud[("P", "Q")], 1.01)

    def test_el_calculo_independiente_coincide_en_los_tres_umbrales(self):
        for ancho, hay in ((0.99, False), (1.0, True), (1.01, True)):
            esperado = vecinas_independiente(self._par(ancho))
            self.assertEqual(bool(esperado), hay, ancho)
            self.assertEqual(set(aristas(self._par(ancho))[0]), set(esperado), ancho)

    def test_vertice_solo_no_es_arista_con_un_metro_y_si_sin_umbral(self):
        v = [("P", box(X0, Y0, X0 + 1000, Y0 + 1000)), ("Q", box(X0 + 1000, Y0 + 1000, X0 + 2000, Y0 + 2000))]
        self.assertEqual(aristas(v)[0], [])
        pares, longitud = aristas(v, min_borde=0.0)
        self.assertEqual((pares, longitud[("P", "Q")]), ([("P", "Q")], 0.0))
        self.assertEqual(vecinas_independiente(v), {})


class Solapes(unittest.TestCase):
    P = ("P", box(X0, Y0, X0 + 1000, Y0 + 1000))

    @classmethod
    def _con_muesca(cls, ancho, alto):
        """Q comparte con P casi todo el borde x = X0+1000 y una muesca de ancho×alto m² se mete dentro de P."""
        q = Polygon([(X0 + 1000, Y0), (X0 + 2000, Y0), (X0 + 2000, Y0 + 1000), (X0 + 1000, Y0 + 1000),
                     (X0 + 1000, Y0 + 500 + alto), (X0 + 1000 - ancho, Y0 + 500 + alto),
                     (X0 + 1000 - ancho, Y0 + 500), (X0 + 1000, Y0 + 500)])
        return [cls.P, ("Q", q)]

    def test_solape_de_0_2_m2_con_frontera_de_998_m_sigue_siendo_arista(self):
        pol = self._con_muesca(0.1, 2.0)
        self.assertAlmostEqual(pol[0][1].intersection(pol[1][1]).area, 0.2, places=6)
        pares, longitud = aristas(pol)
        self.assertEqual(pares, [("P", "Q")])
        self.assertEqual(longitud[("P", "Q")], 998.0)
        self.assertEqual(vecinas_independiente(pol), {("P", "Q"): 998.0})

    def test_solape_de_2_m2_con_la_misma_frontera_no_es_arista(self):
        pol = self._con_muesca(1.0, 2.0)
        self.assertAlmostEqual(pol[0][1].intersection(pol[1][1]).area, 2.0, places=6)
        self.assertEqual(aristas(pol)[0], [])
        self.assertEqual(vecinas_independiente(pol), {})

    def test_FIJADO_tira_de_solape_de_2_m_pierde_la_arista_en_silencio(self):
        # P y Q se solapan 2 m × 1.000 m = 2.000 m² (> 1 m²) y comparten 4 m de contorno: sin arista y sin aviso (H-A2-04).
        # Lo que excluye la regla; un informe de «parejas que se intersecan y quedan sin arista» es la mejora pendiente.
        pol = [self.P, ("Q", box(X0 + 998, Y0, X0 + 2000, Y0 + 1000))]
        self.assertEqual(aristas(pol)[0], [])
        self.assertEqual(vecinas_independiente(pol), {})
        pares, longitud = aristas(pol, max_solape=1e9)
        self.assertEqual((pares, longitud[("P", "Q")]), ([("P", "Q")], 4.0))  # solo el solape la descarta

    def test_FIJADO_solape_diminuto_sin_contorno_colineal_tampoco_es_arista(self):
        # Contornos paralelos desplazados 0,1 mm: se intersecan en puntos, frontera 0 m < 1 m (H-A2-04).
        pol = [self.P, ("Q", box(X0 + 999.9999, Y0 + 500, X0 + 2000, Y0 + 1500))]
        self.assertEqual(aristas(pol)[0], [])


class IslasYHuecos(unittest.TestCase):
    @staticmethod
    def _islas(hueco):
        return [("A1", box(X0, Y0, X0 + 1000, Y0 + 1000)), ("A2", box(X0 + 1000, Y0, X0 + 2000, Y0 + 1000)),
                ("B1", box(X0 + 2000 + hueco, Y0, X0 + 3000 + hueco, Y0 + 1000)),
                ("B2", box(X0 + 3000 + hueco, Y0, X0 + 4000 + hueco, Y0 + 1000))]

    def test_dos_islas_separadas_1000_m_no_se_unen(self):
        self.assertEqual(aristas(self._islas(1000.0))[0], [("A1", "A2"), ("B1", "B2")])

    def test_hueco_de_0_5_m_entre_secciones_no_es_arista(self):
        # FIJADO: el hueco cartográfico no se une en `iter_edges`; lo cubren los puentes o P31 (tolerancia sin activar).
        self.assertEqual(aristas(self._islas(0.5))[0], [("A1", "A2"), ("B1", "B2")])

    def test_sin_hueco_las_cuatro_forman_una_cadena(self):
        self.assertEqual(aristas(self._islas(0.0))[0], [("A1", "A2"), ("A2", "B1"), ("B1", "B2")])


class CrsYValidaciones(unittest.TestCase):
    def test_mismo_conjunto_de_aristas_en_3035_y_25830_con_frontera_casi_igual(self):
        pares_25830, long_25830 = aristas(rejilla())
        pares_3035, long_3035 = aristas(rejilla(), trabajo="EPSG:3035")
        self.assertEqual(pares_3035, pares_25830)
        for par, valor in long_3035.items():
            self.assertAlmostEqual(valor / long_25830[par], 1.0, delta=0.015, msg=str(par))

    def test_FIJADO_working_crs_en_grados_no_da_aristas_ni_error(self):
        # M-A2-04 (a), pendiente en M02: con EPSG:4326 la frontera de 1.000 m mide ~0,009 «unidades» < 1,0 y todo queda
        # sin arista sin avisar. Cuando M02 rechace un CRS no proyectado, este test debe pasar a `assertRaises`.
        pares, _ = aristas(rejilla(), trabajo="EPSG:4326")
        self.assertEqual(pares, [])

    def test_geometria_en_4326_se_reproyecta_a_metros_y_da_las_12(self):
        origen = gpd.GeoSeries([g for _, g in rejilla()], crs="EPSG:25830").to_crs("EPSG:4326")
        pol = [(n, g) for (n, _), g in zip(rejilla(), origen)]
        pares, _ = aristas(pol, crs="EPSG:4326", trabajo="EPSG:25830")
        self.assertEqual(len(pares), 12)

    def test_errores_de_entrada_siguen_siendo_claros(self):
        with self.assertRaisesRegex(SystemExit, "predicate no soportado"):
            aristas(rejilla(), predicado="bogus")
        sin_crs = gpd.GeoDataFrame({"id": ["a"]}, geometry=[box(0, 0, 1, 1)])
        with self.assertRaisesRegex(SystemExit, "sin CRS"):
            list(M02.iter_edges(sin_crs, "id", "contact", 1.0, 1.0, 0.0, 0.0, 0, 0, "EPSG:25830"))
        with self.assertRaisesRegex(SystemExit, "no existe"):
            list(M02.iter_edges(sin_crs.set_crs("EPSG:25830"), "falta", "contact", 1.0, 1.0, 0.0, 0.0, 0, 0, "EPSG:25830"))


if __name__ == "__main__":
    unittest.main()
