#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
TEST: validador de producción — una prueba por comprobación nueva o cambiada (universo, población, contrato, identidad M05→M06, mixtos)
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Comprobaciones del validador 1.4.0
FECHA: 2026-12-18
ESTADO: vigente
CAMBIOS: fichero nuevo (auditoría 18-12, M-A4CERT-02, -04 y la parte de -17 «un test por comprobación»).
MOTIVO: el validador era un bloque de ~140 líneas con solo el `main()` probado de refilón; cada comprobación que se toca tiene aquí su
  prueba sobre la interfaz pública (funciones del módulo y línea de órdenes) con valores literales, no recalculados como el código.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import _territorio_validacion as T
from herramientas import validar_ejecucion as V

CLAVES_REQUIRE = ["require_graph_contiguity", "require_single_province_per_district", "require_municipality_discipline",
                  "require_m06_population_conservation", "require_m06_assignment_identity_with_m05"]
CONTRATO_COMPLETO = {**{k: True for k in CLAVES_REQUIRE},
                     "source_baseline": {"population_total": 1364621, "target_section_count": 1463}}


class ClavesDelContrato(unittest.TestCase):
    """M-A4CERT-04: una clave del contrato ausente es FAIL `CLAVE_CONTRATO_AUSENTE`, nunca una comprobación omitida en silencio."""

    def test_contrato_completo_no_da_fallos(self):
        self.assertEqual(V.contract_key_failures(CONTRATO_COMPLETO), [])

    def test_cada_clave_require_ausente_es_un_fallo_con_su_nombre(self):
        for clave in CLAVES_REQUIRE:
            with self.subTest(clave):
                val = {k: v for k, v in CONTRATO_COMPLETO.items() if k != clave}
                self.assertEqual(V.contract_key_failures(val), [f"CLAVE_CONTRATO_AUSENTE: validation.{clave}"])

    def test_clave_nula_es_ausente_pero_false_es_un_valor_declarado(self):
        self.assertEqual(V.contract_key_failures({**CONTRATO_COMPLETO, "require_graph_contiguity": None}),
                         ["CLAVE_CONTRATO_AUSENTE: validation.require_graph_contiguity"])
        self.assertEqual(V.contract_key_failures({**CONTRATO_COMPLETO, "require_municipality_discipline": False}), [])

    def test_source_baseline_ausente_o_incompleto(self):
        sin_base = {k: v for k, v in CONTRATO_COMPLETO.items() if k != "source_baseline"}
        self.assertEqual(V.contract_key_failures(sin_base), [
            "CLAVE_CONTRATO_AUSENTE: validation.source_baseline.population_total",
            "CLAVE_CONTRATO_AUSENTE: validation.source_baseline.target_section_count"])
        parcial = {**CONTRATO_COMPLETO, "source_baseline": {"population_total": 1364621}}
        self.assertEqual(V.contract_key_failures(parcial), ["CLAVE_CONTRATO_AUSENTE: validation.source_baseline.target_section_count"])

    def test_source_baseline_con_valores_que_no_son_enteros_positivos(self):
        for malo in (0, -5, 1.5, "abc", True):
            with self.subTest(malo):
                val = {**CONTRATO_COMPLETO, "source_baseline": {"population_total": malo, "target_section_count": 1463}}
                self.assertEqual(len(V.contract_key_failures(val)), 1)
                self.assertIn("CLAVE_CONTRATO_INVALIDA: validation.source_baseline.population_total", V.contract_key_failures(val)[0])

    def test_linea_de_ordenes_falla_cerrado_con_cada_clave_ausente(self):
        for clave in CLAVES_REQUIRE + ["source_baseline"]:
            with self.subTest(clave), tempfile.TemporaryDirectory() as td:
                esc = T.Escenario(Path(td), T.filas_base(), sin=(clave,))
                rc, informe, salida = esc.validar()
                self.assertEqual(rc, 3, salida)
                self.assertIn("[FAIL] CLAVE_CONTRATO_AUSENTE: validation." + clave, salida)
                self.assertEqual(informe["estado"], "FAIL")
                self.assertTrue(all(f.startswith("CLAVE_CONTRATO_AUSENTE") for f in informe["failures"]), informe)
                self.assertNotIn("districts_found", informe)  # no hubo veredicto: nada se comprobó a medias


class UniversoYPoblacionContraElGrafo(unittest.TestCase):
    """M-A4CERT-02: universo de secciones, población por sección, total y nº de secciones."""

    def test_universo_exacto_no_da_fallos(self):
        self.assertEqual(V.universe_failures(["a", "b", "c"], ["c", "b", "a"]), [])

    def test_una_seccion_menos_en_el_plan(self):
        self.assertEqual(V.universe_failures(["a", "b"], ["a", "b", "c"]), ["secciones del grafo sin asignar en el plan=1 (c)"])

    def test_una_seccion_de_mas_en_el_plan(self):
        self.assertEqual(V.universe_failures(["a", "b", "c", "x"], ["a", "b", "c"]), ["secciones del plan ausentes del grafo=1 (x)"])

    def test_universo_distinto_nombra_hasta_cinco_ejemplos(self):
        faltan = [f"s{i}" for i in range(8)]
        self.assertEqual(V.universe_failures([], faltan), ["secciones del grafo sin asignar en el plan=8 (s0, s1, s2, s3, s4 …)"])

    def test_poblacion_de_cada_seccion_igual_que_la_del_nodo(self):
        self.assertEqual(V.section_population_failures({"a": 10.0, "b": 20.0}, {"a": 10.0, "b": 20.0}), [])

    def test_poblacion_de_una_seccion_distinta_del_grafo(self):
        self.assertEqual(V.section_population_failures({"a": 10.0, "b": 23.0}, {"a": 10.0, "b": 20.0}),
                         ["población de secciones no conservada frente al grafo=1 (b)"])

    def test_nodo_sin_poblacion_es_un_fallo_y_la_seccion_ajena_al_grafo_se_deja_al_universo(self):
        self.assertEqual(V.section_population_failures({"a": 10.0, "x": 5.0}, {"a": None}), ["nodos del grafo sin población=1 (a)"])

    def test_graph_populations_lee_los_nodos_y_marca_los_que_no_traen_pop(self):
        self.assertEqual(V.graph_populations({"nodes": [{"id": 7, "pop": 12}, {"id": "8"}]}), {"7": 12.0, "8": None})

    def test_total_y_nº_de_secciones_igual_que_el_contrato(self):
        self.assertEqual(V.baseline_failures(1364621.0, 1463, {"population_total": 1364621, "target_section_count": 1463}), [])

    def test_total_distinto_del_contrato(self):
        self.assertEqual(V.baseline_failures(1364538.0, 1463, {"population_total": 1364621, "target_section_count": 1463}),
                         ["población total no conservada frente al contrato: plan=1364538, source_baseline.population_total=1364621"])

    def test_nº_de_secciones_distinto_del_contrato(self):
        self.assertEqual(V.baseline_failures(1364621.0, 1462, {"population_total": 1364621, "target_section_count": 1463}),
                         ["secciones del plan=1462, source_baseline.target_section_count=1463"])

    def test_total_ilegible_no_cuadra_con_nada(self):
        self.assertEqual(len(V.baseline_failures(float("nan"), 1463, {"population_total": 1364621, "target_section_count": 1463})), 1)


class IdentidadDeLaAsignacionM05M06(unittest.TestCase):
    def test_misma_asignacion_no_da_fallos(self):
        self.assertEqual(V.assignment_identity_failures({"a": 0, "b": 1}, {"a": 0, "b": 1}), [])

    def test_una_seccion_cambia_de_distrito(self):
        self.assertEqual(V.assignment_identity_failures({"a": 0, "b": 2}, {"a": 0, "b": 1}),
                         ["asignación M06 distinta de la de M05: 1 secciones cambian de distrito (b)"])

    def test_secciones_que_solo_estan_en_uno_de_los_dos(self):
        self.assertEqual(V.assignment_identity_failures({"a": 0}, {"a": 0, "b": 1}), ["secciones de M05 ausentes en M06=1 (b)"])
        self.assertEqual(V.assignment_identity_failures({"a": 0, "c": 1}, {"a": 0}), ["secciones de M06 ausentes en M05=1 (c)"])

    def test_read_assignment_lee_solo_atributos_de_una_salida_m05(self):
        with tempfile.TemporaryDirectory() as td:
            esc = T.Escenario(Path(td), T.filas_base())
            asignacion = V.read_assignment(Path(td) / "m05_asignado.geojson", "CUSEC_KEY", "district_id")
            self.assertEqual(len(asignacion), 36)
            self.assertEqual(asignacion[T.seccion(esc.filas, 0, 0)["CUSEC_KEY"]], 0)
            self.assertEqual(asignacion[T.seccion(esc.filas, 5, 5)["CUSEC_KEY"]], 5)
            with self.assertRaises(ValueError):
                V.read_assignment(Path(td) / "m05_asignado.geojson", "NO_EXISTE", "district_id")

    def test_read_assignment_lee_la_salida_m05_comprimida(self):
        """La salida real de M05 es `*.geojson.zip` (los 224 contratos vivos): se lee igual que el GeoJSON suelto."""
        with tempfile.TemporaryDirectory() as td:
            esc = T.Escenario(Path(td), T.filas_base())
            suelto = V.read_assignment(Path(td) / "m05_asignado.geojson", "CUSEC_KEY", "district_id")
            zipeado = Path(td) / "m05_asignado.geojson.zip"
            T.m06().ensure_geojson_zip(T._gdf(esc.filas), str(zipeado))  # esta función borra el GeoJSON suelto
            self.assertEqual(V.read_assignment(zipeado, "CUSEC_KEY", "district_id"), suelto)

    def test_clave_a_false_no_comprueba_y_lo_dice(self):
        f = T.filas_base()
        T.seccion(f, 2, 1)["district_id"] = 1  # M06 cambia una sección respecto a M05 (plan por lo demás válido)
        with tempfile.TemporaryDirectory() as td:
            esc = T.Escenario(Path(td), f, filas_m05=T.filas_base(), validation={"require_m06_assignment_identity_with_m05": False})
            rc, informe, salida = esc.validar()
            self.assertEqual(rc, 0, salida)
            self.assertEqual(list(informe["comprobaciones"]["no_ejecutadas"]), ["identidad de la asignación M05→M06"])
            self.assertNotIn("identidad de la asignación M05→M06", informe["comprobaciones"]["ejecutadas"])

    def test_sin_salida_m05_en_disco_no_comprueba_y_lo_dice(self):
        with tempfile.TemporaryDirectory() as td:
            esc = T.Escenario(Path(td), T.filas_base(), escribir_m05=False)
            rc, informe, salida = esc.validar()
            self.assertEqual(rc, 0, salida)
            self.assertEqual(informe["comprobaciones"]["no_ejecutadas"],
                             {"identidad de la asignación M05→M06": "sin salida M05 en disco"})
            self.assertIn("no ejecutadas: identidad de la asignación M05→M06 (sin salida M05 en disco)", salida)


class MensajeDeExitoHonesto(unittest.TestCase):
    """M-A4CERT-04: el `[OK]` solo cuenta las comprobaciones que se ejecutaron (antes imprimía «disciplina municipal PASS» siempre)."""

    def test_con_todo_exigido_lista_las_doce_comprobaciones(self):
        with tempfile.TemporaryDirectory() as td:
            rc, informe, salida = T.Escenario(Path(td), T.filas_base()).validar()
            self.assertEqual(rc, 0, salida)
            self.assertEqual(len(informe["comprobaciones"]["ejecutadas"]), 12)
            self.assertIn("no ejecutadas: ninguna", salida)
            for texto in ("universo de secciones = nodos del grafo", "población por sección = grafo", "población total = contrato",
                          "nº de secciones = contrato", "identidad de la asignación M05→M06", "contigüidad", "suelo y techo",
                          "provincia única por distrito", "disciplina municipal"):
                self.assertIn(texto, salida)

    def test_sin_exigir_provincia_ni_disciplina_el_ok_no_las_da_por_hechas(self):
        val = {"require_single_province_per_district": False, "require_municipality_discipline": False}
        with tempfile.TemporaryDirectory() as td:
            rc, informe, salida = T.Escenario(Path(td), T.filas_base(), validation=val).validar()
            self.assertEqual(rc, 0, salida)
            ejecutadas, no_ejecutadas = salida.split("no ejecutadas:")
            self.assertNotIn("provincia", ejecutadas)
            self.assertNotIn("disciplina municipal", ejecutadas)
            self.assertIn("provincia única por distrito (no exigida por el contrato", no_ejecutadas)
            self.assertIn("disciplina municipal (no exigida por el contrato", no_ejecutadas)
            self.assertEqual(sorted(informe["comprobaciones"]["no_ejecutadas"]), ["disciplina municipal", "provincia única por distrito"])

    def test_el_contrato_sin_exigir_la_provincia_sigue_sin_señalar_un_distrito_interprovincial(self):
        """Comportamiento conservado (no cambia ningún criterio): lo que el contrato declara `false` no se comprueba, pero se dice."""
        f = T.filas_base()
        T.seccion(f, 2, 0)["district_id"] = 3
        with tempfile.TemporaryDirectory() as td:
            esc = T.Escenario(Path(td), f, validation={"require_single_province_per_district": False, "province_districts": {}})
            rc, informe, salida = esc.validar()
            self.assertEqual(rc, 0, salida)
            self.assertIn("provincia única por distrito", informe["comprobaciones"]["no_ejecutadas"])


class MaximoDeMixtosDelContrato(unittest.TestCase):
    """M-A4CERT-04: `max_mixed_districts_per_split_municipality` se lee del contrato (1 si no lo declara, como M05)."""

    def test_valor_del_contrato_y_defecto(self):
        self.assertEqual(V.max_mixed_base({}), 1)
        self.assertEqual(V.max_mixed_base({"max_mixed_districts_per_split_municipality": 2}), 2)
        self.assertEqual(V.max_mixed_base({"max_mixed_districts_per_split_municipality": None}), 1)
        self.assertEqual(V.max_mixed_base({"max_mixed_districts_per_split_municipality": 0}), 1)

    def test_municipio_en_dos_distritos_mixtos_solo_vale_con_dos(self):
        grande = {pos: "01950" for pos in ((0, 1), (1, 1), (2, 1), (0, 2), (1, 2), (2, 2), (0, 3))}  # 1.170 hab., 2 distritos mixtos
        for mixtos, estado in ((1, "FAIL"), (2, "PASS")):
            with self.subTest(mixtos), tempfile.TemporaryDirectory() as td:
                esc = T.Escenario(Path(td), T.filas_base(grande), validation={"max_mixed_districts_per_split_municipality": mixtos})
                rc, informe, salida = esc.validar()
                self.assertEqual(informe["estado"], estado, salida)
                self.assertEqual(informe["max_mixed_districts_per_split_municipality"], mixtos)
                if estado == "FAIL":
                    self.assertEqual(informe["municipality_violations"][0]["reasons"], ["mixtos=2>1"])


if __name__ == "__main__":
    unittest.main()
