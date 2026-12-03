#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: tests de T-666c — ENTRADA_CODIGO_CAMBIADO en M01 y ENTRADA_HUECO (P31) en M02
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Entradas de Deslinde conectadas a M01 y M02
FECHA: 2026-12-03
ESTADO: candidato
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: T-666c (D-266 punto 1, D-275). Los valores esperados salen de la tabla oficial del INE (fila literal del CSV
  con sha256) o de geometrías sintéticas con distancias fijadas a mano, nunca recalculados como el código.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _modulo(nombre: str, ruta: str):
    spec = importlib.util.spec_from_file_location(nombre, ROOT / ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M01 = _modulo("m01_t666c", "modulos/01_preparar_base_territorial.py")
M02 = _modulo("m02_t666c", "modulos/02_construir_adyacencias.py")
TABLA_2023 = {
    "json": "configuracion/equivalencia_seccionado_ine_2026_a_2023.json",
    "columna_origen": "seccion_2023",
    "columna_destino": "seccion_2026",
}


class ReconciliarCodigosM01(unittest.TestCase):
    def test_aut09_tremp_se_renombra_con_la_fila_1a1_del_ine(self):
        # aut09 declara 2523403001 (Tremp, Lérida; paquete fuente 2024). El seccionado 2025/2026 la llama 2523401002:
        # fila «2523401002,2523403001,1:1» de configuracion/equivalencia_seccionado_ine_2026_a_2023.csv (T-703).
        poblacion = {"2523403001", "2523401001"}
        geometria = {"2523401002", "2523401001"}
        self.assertEqual(M01.reconciliar_codigos_m01(poblacion, geometria, TABLA_2023), {"2523403001": "2523401002"})

    def test_aut09_tremp_con_su_edicion_no_renombra_nada(self):
        # Con el seccionado de su propia edición (2024) la sección existe: nada que reconciliar.
        ids = {"2523403001", "2523401001"}
        self.assertEqual(M01.reconciliar_codigos_m01(ids, ids, TABLA_2023), {})

    def test_sin_tabla_para_con_el_codigo(self):
        with self.assertRaisesRegex(SystemExit, "ENTRADA_CODIGO_CAMBIADO"):
            M01.reconciliar_codigos_m01({"2523403001"}, {"2523401002"}, None)

    def test_sin_fila_1a1_para_con_el_codigo(self):
        # 0104301001 (2026) está «partida» en dos secciones 2023: no es 1:1 y no se renombra.
        with self.assertRaisesRegex(SystemExit, "ENTRADA_CODIGO_CAMBIADO"):
            M01.reconciliar_codigos_m01({"0104301002"}, {"0104301001"}, TABLA_2023)

    def test_tabla_declarada_incompleta_para(self):
        with self.assertRaisesRegex(SystemExit, "sin columna_destino"):
            M01.reconciliar_codigos_m01({"1"}, {"1"}, {"json": TABLA_2023["json"], "columna_origen": "seccion_2023"})


class HuecosP31M02(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import geopandas as gpd
        from shapely.geometry import box

        # Tres secciones de una provincia en EPSG:25830: A y B se tocan; C está a 400 m de B (hueco).
        # D, de otra provincia, está a 300 m de A: nunca se une con otra provincia.
        cls.gdf = gpd.GeoDataFrame(
            {"ID": ["0900101001", "0900101002", "0900201001", "3400101001"]},
            geometry=[box(0, 0, 1000, 1000), box(1000, 0, 2000, 1000), box(2400, 0, 3400, 1000),
                      box(-1300, 0, -300, 1000)],
            crs="EPSG:25830",
        )
        cls.provincia = {"0900101001": "09", "0900101002": "09", "0900201001": "09", "3400101001": "34"}
        cls.geometricas = [("0900101001", "0900101002")]

    def test_sin_activar_no_anade_nada(self):
        self.assertEqual(M02.huecos_normalizados(self.gdf, "ID", self.provincia, self.geometricas, [],
                                                 "EPSG:25830", None), [])

    def test_hueco_bajo_la_tolerancia_se_une_por_provincia(self):
        out = M02.huecos_normalizados(self.gdf, "ID", self.provincia, self.geometricas, [], "EPSG:25830", 1000)
        self.assertEqual([(e["u"], e["v"], e["edge_type"], e["gap_m"]) for e in out],
                         [("0900101002", "0900201001", "cartographic_gap", 400.0)])

    def test_hueco_sobre_la_tolerancia_no_se_une(self):
        self.assertEqual(M02.huecos_normalizados(self.gdf, "ID", self.provincia, self.geometricas, [],
                                                 "EPSG:25830", 399), [])

    def test_hueco_ya_declarado_no_se_duplica(self):
        declarado = [{"u": "0900201001", "v": "0900101002", "edge_type": "cartographic_gap"}]
        self.assertEqual(M02.huecos_normalizados(self.gdf, "ID", self.provincia, self.geometricas, declarado,
                                                 "EPSG:25830", 1000), [])

    def test_tolerancia_unica_sigue_sin_activar(self):
        # D-275: P31 solo se activa con los 71 territorios medidos con su edición real; en T-666c faltan las
        # entradas 2023/2024 de 15 comunidades (T-683c).
        from deslinde import entradas as E
        self.assertIsNone(E.TOLERANCIA_HUECO_M)


class IdentidadPreM04(unittest.TestCase):
    def test_binding_incluye_las_entradas_de_deslinde(self):
        from herramientas._resolver_ejecucion_completa_core import _pre_m04_implementation_binding

        b = _pre_m04_implementation_binding(ROOT)
        self.assertRegex(b["deslinde_entradas_git_blob_sha1"], r"^[0-9a-f]{40}$")


if __name__ == "__main__":
    unittest.main()
