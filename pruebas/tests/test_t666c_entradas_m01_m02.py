#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: tests de T-666c — ENTRADA_CODIGO_CAMBIADO en M01 y ENTRADA_HUECO (P31) en M02
VERSIÓN: 1.1.2
CAMBIOS: 1.1.2 (auditoría P33; M-A2-08) — `test_m02_solo_anade_huecos_vacios_con_p31_sin_activar` compara 7.4.0 con la copia congelada de 7.5.0
  (pruebas/tests/fixtures/p33) y no con el M02 vivo, que pasa a 7.5.1 (JSONL escrito de forma atómica). Mismo diff y mismo sha256; el
  resto del fichero, idéntico. Revisada la compatibilidad T666C_* del resolver: 7.5.1 da las mismas aristas y los mismos bytes del JSONL.
  1.1.1 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t666c_entradas_m01_m02_v1.1.1_20261218.py
ANTERIOR (1.1.1): archivo/legacy/tests/test_t666c_entradas_m01_m02_v1.1.0_20261207.py
NOMBRE DE VERSIÓN: Entradas de Deslinde conectadas a M01 y M02
FECHA: 2026-12-18
ESTADO: candidato
CAMBIOS: 1.1.0 (T-714) — la equivalencia de M01 compara 7.2.0 con la copia congelada de 7.3.0
  (pruebas/tests/fixtures/t714); de 7.3.0 a 7.3.1 la fija pruebas/tests/test_t714_muestra_poblacion.py.
  1.0.0 — fichero nuevo.
MOTIVO: T-666c (D-266 punto 1, D-275). Los valores esperados salen de la tabla oficial del INE (fila literal del CSV
  con sha256) o de geometrías sintéticas con distancias fijadas a mano, nunca recalculados como el código.
ANTERIOR (1.1.0): archivo/legacy/tests/test_t666c_entradas_m01_m02_v1.0.0.py
"""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _modulo(nombre: str, ruta: str):
    spec = importlib.util.spec_from_file_location(nombre, ROOT / ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M01 = _modulo("m01_t666c", "motor/modulos/01_preparar_base_territorial.py")
M02 = _modulo("m02_t666c", "motor/modulos/02_construir_adyacencias.py")
TABLA_2023 = {
    "json": "configuracion/equivalencia_seccionado_ine_2026_a_2023.json",  # dato del contrato: relativo a motor/
    "columna_origen": "seccion_2023",
    "columna_destino": "seccion_2026",
}


class ReconciliarCodigosM01(unittest.TestCase):
    def test_aut09_tremp_se_renombra_con_la_fila_1a1_del_ine(self):
        # aut09 declara 2523403001 (Tremp, Lérida; paquete fuente 2024). El seccionado 2025/2026 la llama 2523401002:
        # fila «2523401002,2523403001,1:1» de motor/configuracion/equivalencia_seccionado_ine_2026_a_2023.csv (T-703).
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


def _cambios(viejo: Path, nuevo: Path) -> list[str]:
    """Líneas de código (sin la cabecera del módulo) que añade (+) o quita (-) `nuevo` frente a `viejo`."""
    import ast
    import difflib

    def codigo(p: Path) -> list[str]:
        s = p.read_text(encoding="utf-8")
        return s.splitlines()[ast.parse(s).body[0].end_lineno:]

    return [x for x in difflib.unified_diff(codigo(viejo), codigo(nuevo), lineterm="", n=0)
            if not x.startswith(("+++", "---", "@@")) and x[1:].strip()]


class EquivalenciaM01M02(unittest.TestCase):
    """Condición (1) de la opción A del Planificador: M01 7.3.0 y M02 7.5.0 dan el mismo GeoJSON y el mismo JSONL que
    7.2.0 y 7.4.0 sobre TODA evidencia pre-M04 hecha con ellos (vale para cualquier entrada, no para una muestra):
    - M01 7.3.0 solo quita la parada POPULATION_WITHOUT_GEOMETRY y pone en su lugar `reconciliar_codigos_m01`, que con
      el mismo conjunto de claves (lo único que 7.2.0 dejaba pasar) devuelve {} y no renombra nada; el informe cambia
      `version` y solo añade `codigos_reconciliados` si hay renombrados.
    - M02 7.5.0 solo añade `huecos_normalizados`, que con TOLERANCIA_HUECO_M = None devuelve [] (las aristas escritas
      son las mismas); la línea de log cambia.
    El diff de código queda fijado por su sha256: cualquier otro cambio de M01 o M02 hace fallar este test y obliga a
    revisar la compatibilidad T666C_* del resolver, que caduca en la PR que active P31."""

    FIX = ROOT / "pruebas/tests/fixtures/t666c"

    def test_las_copias_son_los_blobs_declarados_compatibles(self):
        from herramientas._resolver_ejecucion_completa_core import (
            T666C_M01_V720_BLOB_SHA1, T666C_M02_V740_BLOB_SHA1, _git_blob_sha1)
        self.assertEqual(_git_blob_sha1(self.FIX / "01_preparar_base_territorial_v7.2.0.py"), T666C_M01_V720_BLOB_SHA1)
        self.assertEqual(_git_blob_sha1(self.FIX / "02_construir_adyacencias_v7.4.0.py"), T666C_M02_V740_BLOB_SHA1)

    def test_m01_solo_cambia_la_rama_que_paraba(self):
        import hashlib
        # T-714: M01 7.3.1 solo cambia la muestra del separador (pruebas/tests/test_t714_muestra_poblacion.py).
        cambios = _cambios(self.FIX / "01_preparar_base_territorial_v7.2.0.py",
                           ROOT / "pruebas/tests/fixtures/t714/01_preparar_base_territorial_v7.3.0.py")
        self.assertEqual([x for x in cambios if x.startswith("-")], [
            "-    population_without_geometry = sorted(population_keys - geometry_keys)",
            "-    if population_without_geometry:",
            "-        raise SystemExit(",
            '-            "[Módulo 1] POPULATION_WITHOUT_GEOMETRY: "',
            "-            + str(population_without_geometry[:10])",
            "-        )",
            '-                    "version": "7.2.0",',
        ])
        self.assertEqual(hashlib.sha256("\n".join(cambios).encode()).hexdigest(),
                         "f1199a060d58c819430025d22d1134a837d276f29dd9e7c7fa5d489eeddd2562")
        # Sin huérfanas (toda entrada que 7.2.0 aceptaba), con o sin tabla declarada, no se renombra nada.
        self.assertEqual(M01.reconciliar_codigos_m01({"1", "2"}, {"1", "2", "3"}, None), {})
        self.assertEqual(M01.reconciliar_codigos_m01({"2523401001"}, {"2523401001"}, TABLA_2023), {})

    def test_m02_solo_anade_huecos_vacios_con_p31_sin_activar(self):
        import hashlib
        from deslinde import entradas as E
        cambios = _cambios(self.FIX / "02_construir_adyacencias_v7.4.0.py", ROOT / "pruebas/tests/fixtures/p33/02_construir_adyacencias_v7.5.0.py")
        self.assertEqual([x for x in cambios if x.startswith("-")], [
            "-    n, ng, nb = write_edges_jsonl(geometric, bridges, out_edges, longitudes)",
            '-        f"[Módulo 2] OK v7.4.0 edges={n} geometric={ng} bridges={nb} "',
        ])
        self.assertEqual(hashlib.sha256("\n".join(cambios).encode()).hexdigest(),
                         "d093e1bebbeb435e9687d34d7e9be16f7df06c6f96f5c659689bbdb9f8175342")
        self.assertIsNone(E.TOLERANCIA_HUECO_M)
        self.assertEqual(M02.huecos_normalizados(None, "ID", {}, [], [], "EPSG:25830", E.TOLERANCIA_HUECO_M), [])

    def test_resolver_acepta_la_evidencia_anterior_solo_con_esos_blobs(self):
        from herramientas._resolver_ejecucion_completa_core import (
            T666C_M01_V720_BLOB_SHA1, T666C_M02_V740_BLOB_SHA1, _pre_m04_implementation_binding,
            _pre_m04_implementation_matches)
        esperado = _pre_m04_implementation_binding(ROOT)
        vieja = {k: v for k, v in esperado.items() if k != "deslinde_entradas_git_blob_sha1"}
        vieja.update(m01_git_blob_sha1=T666C_M01_V720_BLOB_SHA1, m02_git_blob_sha1=T666C_M02_V740_BLOB_SHA1)
        self.assertTrue(_pre_m04_implementation_matches(vieja, esperado, hard_partition=False))
        otra_m02 = {**vieja, "m02_git_blob_sha1": "0" * 40}
        self.assertFalse(_pre_m04_implementation_matches(otra_m02, esperado, hard_partition=False))
        # Al activar P31 cambia el blob de entradas.py: la evidencia anterior deja de valer.
        activado = {**esperado, "deslinde_entradas_git_blob_sha1": "1" * 40}
        self.assertFalse(_pre_m04_implementation_matches(vieja, activado, hard_partition=False))


class IdentidadPreM04(unittest.TestCase):
    def test_binding_incluye_las_entradas_de_deslinde(self):
        from herramientas._resolver_ejecucion_completa_core import _pre_m04_implementation_binding

        b = _pre_m04_implementation_binding(ROOT)
        self.assertRegex(b["deslinde_entradas_git_blob_sha1"], r"^[0-9a-f]{40}$")


if __name__ == "__main__":
    unittest.main()
