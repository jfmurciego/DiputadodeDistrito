# -*- coding: utf-8 -*-
"""M-A4CERT-08: la matriz de publicabilidad P01–P09 se calcula por máquina desde la evidencia y nunca da PASS sin pruebas.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-20 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
CAMBIOS 1.0.0: fichero nuevo. Prueba `motor/herramientas/evaluar_publicabilidad.py`: (a) con la evidencia real de los tres territorios de la fase 1 reproduce lo
  que dice `datos/resultados/fase1/EVIDENCIA_PUBLICABILIDAD.json` (estadísticas y puerta de forma, comunidades de interés, nombres, ningún mapa publicable) y
  añade lo que ese análisis no decía (P01 falla en Extremadura y no se puede probar en Aragón; P02–P04 no evaluables con una validación de formato anterior);
  (b) cada criterio en sus fronteras (el 30 % exacto, el mínimo exacto, el margen de 1e-12 de M06, lo ausente o ilegible = NOT_EVALUABLE, nunca PASS; un contrato
  retocado después de la ejecución y unos nombres de otro mapa no aprueban nada); (c) `es_publicable` solo con los 13 PASS; (d) la matriz tiene el formato que lee
  `registro_publicaciones_visor` (sin firma: una matriz de la herramienta nunca da COMPLETA por sí sola).
MOTIVO 1.0.0: la política exige una matriz P01–P09 completa para decir «publicable» y nada la producía (H-A4CERT-02).

Valores esperados: literales hechos a mano (percentiles de 5 valores, umbrales de la política) y lo que dice la evidencia de la fase 1; nunca recalculados con el código
que se prueba. La política manda sobre la herramienta: si cambia un umbral de P05, `test_los_umbrales_de_forma_son_los_de_la_politica` falla hasta que se actualice.
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import random
import re
import tempfile
import unittest
from pathlib import Path

import numpy as np
import yaml

from herramientas import evaluar_publicabilidad as ep
from herramientas import registro_publicaciones_visor as reg

ROOT = Path(__file__).resolve().parents[2]
POLITICA = ROOT / "documentacion/POLITICA_PUBLICABILIDAD.md"
EVIDENCIA = ROOT / "datos/resultados/fase1/EVIDENCIA_PUBLICABILIDAD.json"
FASE1 = (("aut02", "gh-34599224954-1", "aragon"), ("aut07", "gh-34701897922-1", "castilla_y_leon"), ("aut11", "gh-34703213474-1", "extremadura"))
VIEJO_ARAGON = "aragon"  # id viejo de aut02: así vienen todavía los nombres de distrito de la fase 1
VIEJO_EXTREMADURA = "extremadura"  # id viejo de aut11
CRITERIOS = ["P01", "P02", "P03", "P04", "P05", "P06", "P07", "P08", "P09"]
GARANTIAS = ["G01", "G02", "G03", "G04"]
CLAUSULA = "garantiza neutralidad de entrada y\nqueda aceptada por dirección como respuesta metodológica a P06/C-11; no se calcularán métricas partidistas."
SHA_A, SHA_B = "a" * 64, "b" * 64


def filas_con(columna: str, *valores, extra=None) -> list[dict]:
    return [{"district_id": str(i), columna: str(v), **(extra or {})} for i, v in enumerate(valores)]


def filas_equilibrio(*pares) -> list[dict]:
    """Cada par es (desviación relativa, veredicto de la ejecución); veredicto None = el catálogo no trae la columna."""
    filas = []
    for i, (desviacion, veredicto) in enumerate(pares):
        fila = {"district_id": str(i), "relative_deviation": str(desviacion)}
        if veredicto is not None:
            fila["within_target_tolerance"] = str(veredicto)
        filas.append(fila)
    return filas


def validacion(**cambios) -> dict:
    """Informe de `validar_ejecucion.py` 1.4.0 con las tres comprobaciones ejecutadas y sin incumplimientos."""
    v = {"estado": "PASS", "failures": [], "graph_disconnected": [], "province_crossings": [], "municipality_violations": [],
         "comprobaciones": {"ejecutadas": ["población conservada entre secciones y resumen M06", "contigüidad (grafo M03)", "suelo y techo por distrito",
                                           "provincia única por distrito", "disciplina municipal (máx. 1 distrito(s) mixto(s) por municipio partido)"],
                            "no_ejecutadas": {}}}
    v.update(cambios)
    return v


def nombres(n=3, territorio=VIEJO_ARAGON, **cambios) -> list[dict]:
    filas = [{"territory": territorio, "district_id": str(i), "district_name": f"Huesca — Lugar {i}", "naming_rule": "DOMINANT_MUNICIPALITY"} for i in range(n)]
    for f in filas:
        f.update(cambios)
    return filas


CABECERA_NOMBRES = ["territory", "district_id", "district_name", "naming_rule"]


def informe_nombres(sha=SHA_A, **cambios) -> dict:
    i = {"partisan_fields_used": [], "inputs": {VIEJO_ARAGON: {"path": f"territorios/{VIEJO_ARAGON}/resultados/ejecuciones/gh-1/M06/composicion_distritos.csv", "sha256": sha}}}
    i.update(cambios)
    return i


class Percentil(unittest.TestCase):
    def test_coincide_con_numpy(self):
        for n in range(1, 41):
            v = sorted(random.Random(n).random() for _ in range(n))
            for q in (0.10, 0.25, 0.50, 0.75, 0.90):
                self.assertAlmostEqual(ep.percentil(v, q), float(np.quantile(v, q)), places=12, msg=f"n={n} q={q}")

    def test_extremos_y_un_solo_valor(self):
        self.assertEqual(ep.percentil([0.3], 0.9), 0.3)
        self.assertEqual(ep.percentil([0.1, 0.2, 0.9], 0.0), 0.1)
        self.assertEqual(ep.percentil([0.1, 0.2, 0.9], 1.0), 0.9)
        with self.assertRaises(ValueError):
            ep.percentil([], 0.5)


class Tolerancia(unittest.TestCase):
    def test_lee_la_del_contrato(self):
        ambas = {"validation": {"target_tolerance_ratio": 0.12}, "territory_contract": {"target_tolerance_ratio": 0.12}}
        self.assertEqual(ep.leer_tolerancia(ambas)[0], 0.12)
        self.assertEqual(ep.leer_tolerancia({"validation": {"target_tolerance_ratio": 0.12}})[0], 0.12)
        self.assertEqual(ep.leer_tolerancia({"territory_contract": {"target_tolerance_ratio": "0.10"}})[0], 0.10)

    def test_sin_tolerancia_fiable(self):
        casos = {
            "dos distintas": {"validation": {"target_tolerance_ratio": 0.12}, "territory_contract": {"target_tolerance_ratio": 0.10}},
            "ninguna": {"validation": {}, "territory_contract": {}},
            "sin contrato": None,
            "no es un número": {"validation": {"target_tolerance_ratio": "abc"}},
            "cero": {"validation": {"target_tolerance_ratio": 0}},
            "uno": {"validation": {"target_tolerance_ratio": 1}},
            "negativa": {"validation": {"target_tolerance_ratio": -0.1}},
            "no finita": {"validation": {"target_tolerance_ratio": float("nan")}},
        }
        for nombre, contrato in casos.items():
            valor, motivo = ep.leer_tolerancia(contrato)
            self.assertIsNone(valor, nombre)
            self.assertTrue(motivo, nombre)


class Equilibrio(unittest.TestCase):
    def test_pasa_con_el_veredicto_de_la_ejecucion_y_el_contrato_de_acuerdo(self):
        r = ep.evaluar_p01(filas_equilibrio((0.0, True), (-0.12, True), (0.12, True), (0.05, True)), 0.12)
        self.assertEqual(r["estado"], "PASS")
        self.assertEqual((r["max_desviacion_relativa"], r["veredicto_de_la_ejecucion"], r["ids_fuera"]), (0.12, True, []))

    def test_sin_veredicto_solo_vale_un_contrato_que_es_el_de_la_ejecucion(self):
        filas = filas_equilibrio((0.01, None), (-0.05, None))
        self.assertEqual(ep.evaluar_p01(filas, 0.12, "", True)["estado"], "PASS")
        for rigio in (None, False):
            r = ep.evaluar_p01(filas, 0.12, "", rigio)
            self.assertEqual(r["estado"], "NOT_EVALUABLE", f"contrato_de_la_ejecucion={rigio}")
            self.assertIn("retocada después", r["motivo"])

    def test_un_distrito_fuera_segun_la_ejecucion_es_fail_aunque_el_contrato_actual_lo_deje_pasar(self):
        """Un contrato ensanchado después no puede aprobar lo que la ejecución dio por fuera (política §7: no rebajar umbrales)."""
        r = ep.evaluar_p01(filas_equilibrio((0.01, True), (0.13, False)), 0.20)
        self.assertEqual(r["estado"], "FAIL")
        self.assertIn("la ejecución marca 1 de 2", r["motivo"])
        self.assertEqual((r["distritos_fuera_segun_la_ejecucion"], r["distritos_fuera_segun_el_contrato"], r["ids_fuera"]), (1, 0, ["1"]))

    def test_un_distrito_fuera_segun_el_contrato_es_fail_aunque_la_ejecucion_lo_diera_por_bueno(self):
        r = ep.evaluar_p01(filas_equilibrio((0.01, True), (-0.15, True)), 0.12)
        self.assertEqual(r["estado"], "FAIL")
        self.assertIn("superan la tolerancia ±0.12 del contrato", r["motivo"])
        self.assertEqual((r["distritos_fuera_segun_la_ejecucion"], r["distritos_fuera_segun_el_contrato"], r["ids_fuera"]), (0, 1, ["1"]))

    def test_la_prueba_de_un_distrito_fuera_basta_aunque_falte_la_tolerancia(self):
        self.assertEqual(ep.evaluar_p01(filas_equilibrio((0.30, False)), None, "sin contrato")["estado"], "FAIL")

    def test_el_margen_numerico_es_el_de_m06(self):
        """06_consolidar_distritos.py decide `abs(desviación) <= tolerancia + 1e-12`: medio margen pasa, diez veces el margen no."""
        self.assertEqual(ep.evaluar_p01(filas_equilibrio((0.12 + 5e-13, True)), 0.12)["estado"], "PASS")
        self.assertEqual(ep.evaluar_p01(filas_equilibrio((0.12 + 1e-11, True)), 0.12)["estado"], "FAIL")

    def test_sin_tolerancia_con_el_veredicto_bueno_no_es_pass(self):
        r = ep.evaluar_p01(filas_equilibrio((0.01, True)), None, "sin contrato del territorio")
        self.assertEqual(r["estado"], "NOT_EVALUABLE")
        self.assertIn("sin contrato del territorio", r["motivo"])

    def test_sin_evidencia_legible_no_hay_pass(self):
        casos = {
            "sin catálogo": ep.evaluar_p01(None, 0.12, "", True),
            "catálogo vacío": ep.evaluar_p01([], 0.12, "", True),
            "sin columna de desviación": ep.evaluar_p01(filas_con("otra", 0.01), 0.12, "", True),
            "desviación vacía": ep.evaluar_p01(filas_equilibrio((0.01, True), ("", True)), 0.12),
            "desviación no numérica": ep.evaluar_p01(filas_equilibrio((0.01, True), ("alto", True)), 0.12),
            "desviación nan": ep.evaluar_p01(filas_equilibrio((0.01, True), ("nan", True)), 0.12),
            "veredicto ilegible": ep.evaluar_p01(filas_equilibrio((0.01, True), (0.01, "quizá")), 0.12),
            "veredicto vacío": ep.evaluar_p01(filas_equilibrio((0.01, True), (0.01, "")), 0.12),
        }
        for nombre, r in casos.items():
            self.assertEqual(r["estado"], "NOT_EVALUABLE", nombre)
            self.assertTrue(r["motivo"], nombre)
        self.assertIn("distrito 1", casos["desviación vacía"]["motivo"])
        self.assertIn("distrito 1", casos["veredicto ilegible"]["motivo"])

    def test_acepta_el_booleano_como_lo_escribe_pandas(self):
        filas = [{"district_id": "0", "relative_deviation": "0.01", "within_target_tolerance": "True"},
                 {"district_id": "1", "relative_deviation": "0.02", "within_target_tolerance": " true "}]
        self.assertEqual(ep.evaluar_p01(filas, 0.12)["estado"], "PASS")

    def test_la_lista_de_ids_va_acotada_y_ordenada_como_numeros(self):
        r = ep.evaluar_p01(filas_equilibrio(*([(0.5, False)] * 30)), 0.12)
        self.assertEqual((r["distritos_fuera_segun_la_ejecucion"], len(r["ids_fuera"])), (30, 20))
        self.assertEqual(r["ids_fuera"][:3], ["0", "1", "2"])
        self.assertEqual(r["ids_fuera"][-1], "19")


class Forma(unittest.TestCase):
    def test_el_treinta_por_ciento_exacto_pasa_y_uno_mas_no(self):
        diez_con_3 = [0.10, 0.10, 0.10] + [0.5] * 7
        diez_con_4 = [0.10, 0.10, 0.10, 0.10] + [0.5] * 6
        self.assertEqual(ep.evaluar_p05(filas_con("polsby_popper", *diez_con_3))["estado"], "PASS")
        r = ep.evaluar_p05(filas_con("polsby_popper", *diez_con_4))
        self.assertEqual(r["estado"], "FAIL")
        self.assertIn("4 de 10", r["motivo"])
        # 3 de 13 = 23,1 % pasa; 4 de 13 = 30,8 % no (sin redondear el 30 % hacia arriba)
        self.assertEqual(ep.evaluar_p05(filas_con("polsby_popper", *([0.10] * 3 + [0.5] * 10)))["estado"], "PASS")
        self.assertEqual(ep.evaluar_p05(filas_con("polsby_popper", *([0.10] * 4 + [0.5] * 9)))["estado"], "FAIL")

    def test_el_minimo_exacto_pasa_y_por_debajo_no(self):
        self.assertEqual(ep.evaluar_p05(filas_con("polsby_popper", 0.05, *([0.5] * 9)))["estado"], "PASS")
        r = ep.evaluar_p05(filas_con("polsby_popper", 0.0499999, *([0.5] * 9)))
        self.assertEqual(r["estado"], "FAIL")
        self.assertIn("mínimo", r["motivo"])
        self.assertNotIn("por debajo de", r["motivo"])  # 1 de 10 está muy lejos del 30 %: falla solo por el mínimo

    def test_0_15_exacto_no_cuenta_como_inferior(self):
        r = ep.evaluar_p05(filas_con("polsby_popper", 0.15, 0.15, 0.15, 0.15, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5))
        self.assertEqual((r["estado"], r["polsby_popper"]["below_0_15"]), ("PASS", 0))

    def test_estadisticas_hechas_a_mano(self):
        r = ep.evaluar_p05(filas_con("polsby_popper", 0.1, 0.2, 0.3, 0.4, 0.5))
        e = r["polsby_popper"]
        for clave, esperado in {"min": 0.1, "p10": 0.14, "p25": 0.2, "median": 0.3, "p75": 0.4, "p90": 0.46, "max": 0.5, "share_below_0_15": 0.2}.items():
            self.assertAlmostEqual(e[clave], esperado, places=12, msg=clave)
        self.assertEqual((e["below_0_10"], e["below_0_15"], e["below_0_20"]), (0, 1, 1))
        self.assertEqual(r["estado"], "PASS")  # 1 de 5 = 20 % y mínimo 0,1

    def test_acepta_las_dos_columnas_del_catalogo(self):
        self.assertEqual(ep.evaluar_p05(filas_con("compactness_polsby_popper", 0.3, 0.4))["columna"], "compactness_polsby_popper")
        self.assertEqual(ep.evaluar_p05(filas_con("polsby_popper", 0.3, 0.4))["columna"], "polsby_popper")

    def test_sin_evidencia_no_hay_pass(self):
        for nombre, filas in {"sin catálogo": None, "vacío": [], "sin columna": filas_con("otra", 0.3), "valor vacío": filas_con("polsby_popper", 0.3, ""),
                              "nan": filas_con("polsby_popper", 0.3, "nan"), "infinito": filas_con("polsby_popper", 0.3, "inf")}.items():
            self.assertEqual(ep.evaluar_p05(filas)["estado"], "NOT_EVALUABLE", nombre)


class Validacion(unittest.TestCase):
    def test_sin_informe_o_de_formato_anterior_no_hay_pass(self):
        sin = ep.evaluar_validacion(None)
        anterior = ep.evaluar_validacion({"status": "EXPERIMENTAL_BLOCKED", "contiguous_districts": 65})
        for c in ("P02", "P03", "P04"):
            self.assertEqual(sin[c]["estado"], "NOT_EVALUABLE")
            self.assertIn("sin VALIDACION.json", sin[c]["motivo"])
            self.assertEqual(anterior[c]["estado"], "NOT_EVALUABLE")
            self.assertIn("formato anterior", anterior[c]["motivo"])

    def test_las_tres_comprobaciones_ejecutadas_y_limpias(self):
        r = ep.evaluar_validacion(validacion())
        self.assertEqual({c: r[c]["estado"] for c in ("P02", "P03", "P04")}, {"P02": "PASS", "P03": "PASS", "P04": "PASS"})
        self.assertNotIn("relajaciones_d268", r["P04"])
        # la etiqueta que consta es la que escribió la validación, no la raíz con que se busca
        self.assertEqual([r[c]["comprobacion"] for c in ("P02", "P03", "P04")],
                         ["contigüidad (grafo M03)", "provincia única por distrito", "disciplina municipal (máx. 1 distrito(s) mixto(s) por municipio partido)"])

    def test_cada_lista_con_incumplimientos_hace_fallar_solo_su_criterio(self):
        for criterio, clave in (("P02", "graph_disconnected"), ("P03", "province_crossings"), ("P04", "municipality_violations")):
            r = ep.evaluar_validacion(validacion(**{clave: [{"district_id": "3"}, {"district_id": "4"}]}))
            self.assertEqual(r[criterio]["estado"], "FAIL", criterio)
            self.assertEqual(r[criterio]["incumplimientos"], 2)
            for otro in {"P02", "P03", "P04"} - {criterio}:
                self.assertEqual(r[otro]["estado"], "PASS", f"{criterio} no debe contaminar a {otro}")

    def test_una_comprobacion_no_ejecutada_no_es_pass(self):
        v = validacion()
        v["comprobaciones"]["ejecutadas"] = [e for e in v["comprobaciones"]["ejecutadas"] if not e.startswith("provincia")]
        v["comprobaciones"]["no_ejecutadas"] = {"provincia única por distrito": "no exigida por el contrato (require_single_province_per_district=false)"}
        r = ep.evaluar_validacion(v)
        self.assertEqual(r["P03"]["estado"], "NOT_EVALUABLE")
        self.assertIn("require_single_province_per_district", r["P03"]["motivo"])
        self.assertEqual((r["P02"]["estado"], r["P04"]["estado"]), ("PASS", "PASS"))

    def test_una_lista_ausente_no_es_pass(self):
        v = validacion()
        del v["graph_disconnected"]
        self.assertEqual(ep.evaluar_validacion(v)["P02"]["estado"], "NOT_EVALUABLE")
        v = validacion(municipality_violations=None)
        self.assertEqual(ep.evaluar_validacion(v)["P04"]["estado"], "NOT_EVALUABLE")

    def test_las_relajaciones_de_la_escalera_constan_en_p04(self):
        r = ep.evaluar_validacion(validacion(escalera_d268={"municipios": ["35012"]}))
        self.assertEqual(r["P04"]["estado"], "PASS")
        self.assertTrue(r["P04"]["relajaciones_d268"])
        self.assertNotIn("relajaciones_d268", r["P02"])


class Neutralidad(unittest.TestCase):
    def test_pasa_solo_con_la_decision_de_direccion_aunque_el_texto_parta_la_frase(self):
        r = ep.evaluar_p06(f"…la ausencia de datos partidistas en M01-M06 {CLAUSULA}")
        self.assertEqual((r["estado"], r["base"]), ("PASS", "decision_de_direccion_politica_s6"))

    def test_sin_la_frase_o_sin_politica_no_hay_pass(self):
        self.assertEqual(ep.evaluar_p06("P06 Neutralidad partidista: métricas predefinidas y publicadas.")["estado"], "NOT_EVALUABLE")
        self.assertEqual(ep.evaluar_p06("queda aceptada por dirección como respuesta metodológica a P07")["estado"], "NOT_EVALUABLE")
        self.assertEqual(ep.evaluar_p06(None)["estado"], "NOT_EVALUABLE")

    def test_la_politica_vigente_recoge_la_decision(self):
        self.assertEqual(ep.evaluar_p06(POLITICA.read_text(encoding="utf-8"))["estado"], "PASS")


class Comunidades(unittest.TestCase):
    CONTRATO = {"decision": "FORMAL_SCOPE_DECLARED_NO_TERRITORY_EVALUABLE",
                "territories": {"aut02": {"status": "NOT_EVALUABLE", "declared_source": "inputs/COMARCAS.csv", "source_enabled": True}}}

    def test_nunca_pasa_en_esta_version_ni_con_fuente_activada(self):
        r = ep.evaluar_p07(self.CONTRATO, "aut02")
        self.assertEqual(r["estado"], "NOT_EVALUABLE")
        self.assertEqual((r["contrato_estado"], r["fuente_activada"], r["fuente_declarada"]), ("NOT_EVALUABLE", True, "inputs/COMARCAS.csv"))

    def test_resuelve_el_id_viejo_y_no_inventa_territorios(self):
        self.assertEqual(ep.evaluar_p07(self.CONTRATO, VIEJO_ARAGON)["contrato_estado"], "NOT_EVALUABLE")
        r = ep.evaluar_p07(self.CONTRATO, "aut07")
        self.assertEqual(r["estado"], "NOT_EVALUABLE")
        self.assertIn("no declara este territorio", r["motivo"])
        self.assertEqual(ep.evaluar_p07(None, "aut02")["estado"], "NOT_EVALUABLE")


class IdsDeTerritorio(unittest.TestCase):
    def test_el_id_viejo_y_el_nuevo_son_el_mismo_territorio(self):
        self.assertEqual(ep._id_nuevo(VIEJO_ARAGON), "aut02")
        self.assertEqual(ep._id_nuevo("aut02"), "aut02")
        self.assertEqual(ep._id_nuevo(VIEJO_EXTREMADURA), ep._id_nuevo("aut11"))

    def test_territorios_distintos_no_se_confunden(self):
        self.assertNotEqual(ep._id_nuevo("aut02"), ep._id_nuevo("aut07"))
        self.assertNotEqual(ep._id_nuevo(VIEJO_ARAGON), ep._id_nuevo("aut11"))

    def test_un_id_desconocido_solo_coincide_consigo_mismo(self):
        self.assertEqual(ep._id_nuevo("zzz-1"), "zzz-1")
        self.assertNotEqual(ep._id_nuevo("zzz-1"), ep._id_nuevo("zzz-2"))
        self.assertNotEqual(ep._id_nuevo("zzz-1"), ep._id_nuevo("aut02"))
        self.assertEqual(ep._id_nuevo(""), "")


class Nombres(unittest.TestCase):
    def evaluar(self, filas_nombres, informe="por defecto", cabecera=CABECERA_NOMBRES, n=3, territorio="aut02", sha_composicion=SHA_A):
        informe = informe_nombres() if informe == "por defecto" else informe
        return ep.evaluar_p08(filas_con("relative_deviation", *([0.0] * n)), filas_nombres, informe, cabecera, territorio, sha_composicion)

    def test_completos_unicos_con_regla_sin_partidos_y_del_mismo_mapa_pasa(self):
        r = self.evaluar(nombres(3))
        self.assertEqual((r["estado"], r["nombres"], r["regla_de_nombre"]), ("PASS", 3, ["DOMINANT_MUNICIPALITY"]))

    def test_el_orden_y_el_formato_numerico_del_id_no_importan(self):
        filas = list(reversed(nombres(3)))
        filas[0]["district_id"] = "2.0"
        self.assertEqual(self.evaluar(filas)["estado"], "PASS")

    def test_cada_defecto_hace_fallar(self):
        casos = {
            "falta un distrito": (nombres(2), "no cubren exactamente"),
            "sobra un distrito": (nombres(4), "no cubren exactamente"),
            "id repetido": ([*nombres(3)[:2], {**nombres(3)[1]}], "no cubren exactamente"),
            "nombre vacío": ([{**nombres(3)[0], "district_name": "  "}, *nombres(3)[1:]], "sin nombre"),
            "nombre repetido": ([{**nombres(3)[0], "district_name": "Huesca — Lugar 1"}, *nombres(3)[1:]], "repetidos"),
            "repetido solo por mayúsculas": ([{**nombres(3)[0], "district_name": "HUESCA — LUGAR 1"}, *nombres(3)[1:]], "repetidos"),
            "sin regla": ([{**nombres(3)[0], "naming_rule": ""}, *nombres(3)[1:]], "sin regla"),
        }
        for nombre, (filas, texto) in casos.items():
            r = self.evaluar(filas)
            self.assertEqual(r["estado"], "FAIL", nombre)
            self.assertIn(texto, r["motivo"], nombre)

    def test_campos_partidistas_en_la_cabecera_o_en_el_informe_fallan(self):
        r = self.evaluar(nombres(3), cabecera=[*CABECERA_NOMBRES, "votos_pp"])
        self.assertEqual(r["estado"], "FAIL")
        self.assertIn("votos_pp", r["motivo"])
        self.assertEqual(self.evaluar(nombres(3), cabecera=[*CABECERA_NOMBRES, "Siglas"])["estado"], "FAIL")
        r = self.evaluar(nombres(3), informe=informe_nombres(partisan_fields_used=["party_share"]))
        self.assertEqual(r["estado"], "FAIL")
        self.assertIn("party_share", r["motivo"])

    def test_unos_nombres_de_otro_mapa_no_valen(self):
        r = self.evaluar(nombres(3), sha_composicion=SHA_B)
        self.assertEqual(r["estado"], "NOT_EVALUABLE")
        self.assertIn("otra composición", r["motivo"])
        self.assertEqual((r["sha256_de_los_nombres"], r["sha256_de_la_ejecucion"]), (SHA_A, SHA_B))
        self.assertEqual(self.evaluar(nombres(3), sha_composicion=None)["estado"], "NOT_EVALUABLE")

    def test_el_informe_tiene_que_decir_de_que_composicion_salen(self):
        for nombre, informe in {"sin inputs": informe_nombres(inputs=None), "inputs de otro territorio": informe_nombres(inputs={VIEJO_EXTREMADURA: {"sha256": SHA_A}}),
                                "input sin sha256": informe_nombres(inputs={VIEJO_ARAGON: {"path": "x"}}), "inputs no es un diccionario": informe_nombres(inputs=[1])}.items():
            r = self.evaluar(nombres(3), informe=informe)
            self.assertEqual(r["estado"], "NOT_EVALUABLE", nombre)
            self.assertIn("no dice sobre qué composición", r["motivo"], nombre)

    def test_el_territorio_del_informe_se_resuelve_con_el_id_viejo_o_el_nuevo(self):
        informe = informe_nombres(inputs={"aut02": {"sha256": SHA_A}})
        self.assertEqual(self.evaluar(nombres(3), informe=informe)["estado"], "PASS")

    def test_sin_nombres_o_sin_informe_no_hay_pass(self):
        for nombre, r in {"sin filas": self.evaluar(None), "filas vacías": self.evaluar([]), "sin informe": self.evaluar(nombres(3), informe=None),
                          "informe sin la lista": self.evaluar(nombres(3), informe={"districts": 3}),
                          "sin catálogo": ep.evaluar_p08(None, nombres(3), informe_nombres(), CABECERA_NOMBRES, "aut02", SHA_A)}.items():
            self.assertEqual(r["estado"], "NOT_EVALUABLE", nombre)


class BaseJuridica(unittest.TestCase):
    def test_nunca_pasa_y_dice_por_que(self):
        r = ep.evaluar_p09()
        self.assertEqual(r["estado"], "NOT_EVALUABLE")
        self.assertIn("propietario", r["motivo"])


class Publicable(unittest.TestCase):
    TODO = ({c: "PASS" for c in CRITERIOS}, {g: "PASS" for g in GARANTIAS})

    def test_solo_con_los_trece_pass(self):
        self.assertTrue(ep.es_publicable(*self.TODO))

    def test_cualquier_cosa_distinta_de_pass_en_cualquier_sitio_bloquea(self):
        for clave in CRITERIOS + GARANTIAS:
            for malo in ("FAIL", "NOT_EVALUABLE", "NOT_EVALUATED", "pass", "PASS ", "", None):
                criterios, garantias = dict(self.TODO[0]), dict(self.TODO[1])
                (criterios if clave in criterios else garantias)[clave] = malo
                self.assertFalse(ep.es_publicable(criterios, garantias), f"{clave}={malo!r}")
            criterios, garantias = dict(self.TODO[0]), dict(self.TODO[1])
            (criterios if clave in criterios else garantias).pop(clave)
            self.assertFalse(ep.es_publicable(criterios, garantias), f"falta {clave}")

    def test_sin_nada_no_es_publicable(self):
        self.assertFalse(ep.es_publicable({}, {}))

    def test_los_criterios_de_la_herramienta_son_los_de_la_politica(self):
        texto = POLITICA.read_text(encoding="utf-8")
        self.assertEqual(sorted(re.findall(r"^\| (P\d\d) \|", texto, re.M)), CRITERIOS)
        self.assertEqual(sorted(re.findall(r"^- \*\*(G\d\d) —", texto, re.M)), GARANTIAS)
        self.assertEqual((list(ep.CRITERIOS), list(ep.GARANTIAS)), (CRITERIOS, GARANTIAS))


class ConLaEvidenciaDeLaFase1(unittest.TestCase):
    """La evidencia real de Aragón, Castilla y León y Extremadura: lo que dijo la fase 1 y lo que la herramienta añade."""

    @classmethod
    def setUpClass(cls):
        cls.evidencia = json.loads(EVIDENCIA.read_text(encoding="utf-8"))
        cls.matrices = {t: ep.evaluar_ejecucion(t, run) for t, run, _ in FASE1}

    def test_las_estadisticas_de_forma_reproducen_la_evidencia(self):
        for territorio, _, nombre in FASE1:
            esperado = self.evidencia["territories"][nombre]["polsby_popper"]
            obtenido = self.matrices[territorio]["detalle"]["P05"]["polsby_popper"]
            self.assertEqual(sorted(obtenido), sorted(esperado), territorio)
            for clave, valor in esperado.items():
                if isinstance(valor, float):
                    self.assertAlmostEqual(obtenido[clave], valor, places=11, msg=f"{territorio} {clave}")
                else:
                    self.assertEqual(obtenido[clave], valor, f"{territorio} {clave}")

    def test_la_puerta_de_forma_dice_lo_mismo(self):
        equivalencias = {"PASS_PROVISIONAL": "PASS", "FAIL": "FAIL"}
        for territorio, _, nombre in FASE1:
            self.assertEqual(self.matrices[territorio]["criterios"]["P05"], equivalencias[self.evidencia["territories"][nombre]["shape_gate"]], territorio)

    def test_comunidades_de_interes_y_nombres_dicen_lo_mismo(self):
        for territorio, _, nombre in FASE1:
            esperado = self.evidencia["territories"][nombre]
            self.assertEqual(esperado["communities_of_interest_gate"], "NOT_EVALUABLE")
            self.assertEqual(self.matrices[territorio]["criterios"]["P07"], "NOT_EVALUABLE", territorio)
            self.assertEqual(esperado["intelligibility_gate"], "PASS_TECHNICAL")
            self.assertEqual(self.matrices[territorio]["criterios"]["P08"], "PASS", territorio)

    def test_ningun_mapa_es_publicable(self):
        self.assertEqual(self.evidencia["decision"]["publicable_maps"], 0)
        for territorio, _, nombre in FASE1:
            self.assertEqual(self.evidencia["territories"][nombre]["publication_status"], "BLOCKED")
            self.assertFalse(self.matrices[territorio]["publicable"], territorio)

    def test_el_equilibrio_falla_en_extremadura_pasa_en_castilla_y_leon_y_no_se_puede_probar_en_aragon(self):
        """Extremadura «incumple su tolerancia poblacional» (política §6) y la evidencia la deja EXPERIMENTAL_BLOCKED. Castilla y León: la ejecución y el contrato
        coinciden en que todos están dentro. Aragón: su catálogo es de un formato sin veredicto y el contrato de hoy no es el de su ejecución (sha256 del manifiesto
        distinto), así que ni el contrato aprueba el mapa ni se da por probado."""
        self.assertEqual(self.evidencia["territories"][VIEJO_EXTREMADURA]["technical_status"], "EXPERIMENTAL_BLOCKED")
        estados = {t: self.matrices[t]["criterios"]["P01"] for t, _, _ in FASE1}
        self.assertEqual(estados, {"aut02": "NOT_EVALUABLE", "aut07": "PASS", "aut11": "FAIL"})
        extremadura = self.matrices["aut11"]["detalle"]["P01"]
        self.assertEqual((extremadura["distritos_fuera_segun_la_ejecucion"], extremadura["distritos_fuera_segun_el_contrato"]), (2, 2))
        self.assertTrue(self.matrices["aut07"]["detalle"]["P01"]["veredicto_de_la_ejecucion"])
        self.assertIs(self.matrices["aut02"]["detalle"]["P01"]["contrato_de_la_ejecucion"], False)

    def test_la_tolerancia_es_la_que_declara_el_contrato_del_territorio(self):
        for territorio in ("aut07", "aut11"):
            contrato = yaml.safe_load((ROOT / "motor/territorios" / territorio / "config" / f"{territorio}_2025.yaml").read_text(encoding="utf-8"))
            self.assertEqual(self.matrices[territorio]["detalle"]["P01"]["tolerancia_del_contrato"], contrato["validation"]["target_tolerance_ratio"], territorio)

    def test_p02_a_p04_no_se_dan_por_buenos_con_una_validacion_de_formato_anterior(self):
        for territorio, _, _ in FASE1:
            for c in ("P02", "P03", "P04"):
                self.assertEqual(self.matrices[territorio]["criterios"][c], "NOT_EVALUABLE", f"{territorio} {c}")

    def test_p06_y_p09(self):
        for territorio, _, _ in FASE1:
            self.assertEqual(self.matrices[territorio]["criterios"]["P06"], "PASS")
            self.assertEqual(self.matrices[territorio]["criterios"]["P09"], "NOT_EVALUABLE")

    def test_los_umbrales_de_forma_son_los_de_la_politica(self):
        fila = re.sub(r"\s+", " ", POLITICA.read_text(encoding="utf-8"))
        self.assertIn("Polsby–Popper presente para todos; mínimo ≥0,05 y no más del 30 % de distritos por debajo de 0,15", fila)
        puerta = self.evidencia["shape_gate"]
        self.assertEqual((ep.FORMA_MINIMO, ep.FORMA_REFERENCIA, ep.FORMA_PORCENTAJE_MAXIMO_BAJO_REFERENCIA), (0.05, 0.15, 30))
        self.assertEqual((puerta["minimum"], puerta["reference_threshold"], puerta["maximum_share_below_reference"]), (0.05, 0.15, 0.30))

    def test_las_entradas_llevan_el_sha256_de_los_ficheros_y_la_version_de_la_politica(self):
        m = self.matrices["aut02"]
        ejecucion = ROOT / "motor/territorios/aut02/resultados/ejecuciones/gh-34599224954-1"
        for nombre, fichero in (("catalogo", ejecucion / "M06/catalogo_distritos.csv"), ("composicion", ejecucion / "M06/composicion_distritos.csv"),
                                ("manifiesto", ejecucion / "MANIFIESTO_EJECUCION.json")):
            self.assertEqual(m["entradas"][nombre], {"ruta": fichero.relative_to(ROOT).as_posix(), "sha256": hashlib.sha256(fichero.read_bytes()).hexdigest()}, nombre)
        self.assertEqual(m["politica"]["sha256"], hashlib.sha256(POLITICA.read_bytes()).hexdigest())
        self.assertEqual(m["politica"]["version"], re.search(r"\*\*Versión:\*\* (\S+)", POLITICA.read_text(encoding="utf-8")).group(1))
        self.assertEqual(sorted(m["entradas"]), ["catalogo", "composicion", "comunidades", "contrato", "manifiesto", "nombres_csv", "nombres_informe", "politica", "validacion"])

    def test_el_resultado_es_determinista_y_sin_fecha_ni_hora(self):
        a = json.dumps(ep.evaluar_ejecucion("aut02", "gh-34599224954-1"), sort_keys=True, ensure_ascii=False)
        b = json.dumps(self.matrices["aut02"], sort_keys=True, ensure_ascii=False)
        self.assertEqual(a, b)
        self.assertIsNone(re.search(r"\d{4}-\d{2}-\d{2}|\d{2}:\d{2}:\d{2}", a))


class MatrizYRegistro(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = ep.evaluar_ejecucion("aut02", "gh-34599224954-1")

    def test_formato_que_lee_el_registro_y_sin_firma(self):
        self.assertEqual((self.m["schema"], self.m["territory_id"], self.m["run_id"]), ("ddd.policy-matrix/1.0", "aut02", "gh-34599224954-1"))
        self.assertEqual(sorted(self.m["criterios"]), CRITERIOS)
        self.assertEqual(self.m["garantias"], {g: "NOT_EVALUATED" for g in GARANTIAS})
        self.assertNotIn("firma", self.m)
        self.assertEqual(self.m["evaluador"], {"herramienta": "evaluar_publicabilidad", "version": ep.VERSION})
        for c in CRITERIOS:
            self.assertEqual(self.m["detalle"][c]["estado"], self.m["criterios"][c])
            self.assertTrue(self.m["detalle"][c]["motivo"])

    def test_el_registro_la_rechaza_sin_firma_y_sin_los_criterios_que_faltan(self):
        d = reg.derivar_estado_publicabilidad("CERTIFIED", matriz=self.m, territory_id="aut02", run_id="gh-34599224954-1")
        self.assertEqual(d["policy_evaluation"], "P01_P04_EVALUADOS")
        for texto in ("criterios sin PASS: P01, P02, P03, P04, P07, P09", "garantias sin PASS: G01, G02, G03, G04", "decisión sin firmar"):
            self.assertIn(texto, d["policy_evidence"])

    def test_con_todo_en_pass_y_firmada_a_mano_el_registro_la_acepta(self):
        """Demuestra que el formato es el que lee el registro; la herramienta nunca produce esta matriz por sí sola."""
        firmada = {**self.m, "criterios": {c: "PASS" for c in CRITERIOS}, "garantias": {g: "PASS" for g in GARANTIAS},
                   "firma": {"firmante": "Firmante de prueba", "fecha": "2026-12-20"}}
        d = reg.derivar_estado_publicabilidad("CERTIFIED", matriz=firmada, territory_id="aut02", run_id="gh-34599224954-1")
        self.assertEqual(d["policy_evaluation"], "COMPLETA")
        self.assertEqual(d["policy_matrix_sha256"], reg.matriz_politica_sha256(firmada))

    def test_publicable_nunca_es_true_con_algo_que_no_es_pass(self):
        detalle = {c: {"estado": "PASS", "motivo": "x"} for c in CRITERIOS}
        todo_pass = ep.construir_matriz(territorio="t", run="r", detalle=detalle, entradas={}, texto_politica=None, sha_politica=None)
        self.assertFalse(todo_pass["publicable"], "las garantías G01–G04 quedan sin evaluar: ni con los nueve criterios en PASS hay publicable")
        for malo in ("FAIL", "NOT_EVALUABLE"):
            detalle["P07"] = {"estado": malo, "motivo": "x"}
            self.assertFalse(ep.construir_matriz(territorio="t", run="r", detalle=detalle, entradas={}, texto_politica=None, sha_politica=None)["publicable"])


class SinEvidencia(unittest.TestCase):
    def test_un_territorio_sin_ficheros_da_not_evaluable_y_nunca_publicable(self):
        with tempfile.TemporaryDirectory() as d:
            m = ep.evaluar_ejecucion("aut99", "gh-1", raiz=Path(d))
        self.assertFalse(m["publicable"])
        self.assertEqual(m["entradas"], {})
        self.assertEqual(m["criterios"], {c: "NOT_EVALUABLE" for c in CRITERIOS})
        self.assertIsNone(m["politica"]["version"])

    def test_los_ficheros_ilegibles_son_evidencia_ausente_no_una_excepcion(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "catalogo.csv").write_bytes(b"\xff\xfe\x00 no es utf-8")
            (d / "contrato.yaml").write_text("a: [sin cerrar", encoding="utf-8")
            (d / "validacion.json").write_text("{no es json", encoding="utf-8")
            m = ep.evaluar_ejecucion("aut99", "gh-1", rutas={"catalogo": d / "catalogo.csv", "contrato": d / "contrato.yaml", "validacion": d / "validacion.json",
                                                              "politica": POLITICA}, raiz=d)
        self.assertEqual({c: m["criterios"][c] for c in ("P01", "P02", "P05")}, {"P01": "NOT_EVALUABLE", "P02": "NOT_EVALUABLE", "P05": "NOT_EVALUABLE"})
        self.assertEqual(sorted(m["entradas"]), ["politica"])

    def test_el_catalogo_cambiado_cambia_el_resultado_y_su_sha256(self):
        """Castilla y León con un distrito a +50 %: la ejecución lo había dado por bueno, pero el contrato de hoy no."""
        original = ROOT / "motor/territorios/aut07/resultados/ejecuciones/gh-34701897922-1/M06/catalogo_distritos.csv"
        texto = original.read_text(encoding="utf-8").splitlines()
        i = texto[0].split(",").index("relative_deviation")
        fila = texto[1].split(",")
        fila[i] = "0.5"
        with tempfile.TemporaryDirectory() as d:
            copia = Path(d) / "catalogo.csv"
            copia.write_text("\n".join([texto[0], ",".join(fila), *texto[2:]]) + "\n", encoding="utf-8")
            m = ep.evaluar_ejecucion("aut07", "gh-34701897922-1", rutas={"catalogo": copia})
        base = ep.evaluar_ejecucion("aut07", "gh-34701897922-1")
        self.assertEqual((base["criterios"]["P01"], m["criterios"]["P01"]), ("PASS", "FAIL"))
        self.assertEqual((m["detalle"]["P01"]["distritos_fuera_segun_la_ejecucion"], m["detalle"]["P01"]["distritos_fuera_segun_el_contrato"]), (0, 1))
        self.assertNotEqual(m["entradas"]["catalogo"]["sha256"], base["entradas"]["catalogo"]["sha256"])

    def test_dos_contratos_en_la_carpeta_no_se_adivinan(self):
        with tempfile.TemporaryDirectory() as d:
            config = Path(d) / "motor/territorios/aut99/config"
            config.mkdir(parents=True)
            for nombre in ("aut99_2025.yaml", "aut99_2026.yaml"):
                (config / nombre).write_text("validation: {target_tolerance_ratio: 0.12}\n", encoding="utf-8")
            ejecucion = Path(d) / "motor/territorios/aut99/resultados/ejecuciones/gh-1/M06"
            ejecucion.mkdir(parents=True)
            (ejecucion / "catalogo_distritos.csv").write_text("district_id,relative_deviation,within_target_tolerance\n0,0.01,True\n", encoding="utf-8")
            m = ep.evaluar_ejecucion("aut99", "gh-1", raiz=Path(d))
            self.assertEqual(m["criterios"]["P01"], "NOT_EVALUABLE")
            self.assertNotIn("contrato", m["entradas"])
            (config / "aut99_2026.yaml").unlink()
            self.assertEqual(ep.evaluar_ejecucion("aut99", "gh-1", raiz=Path(d))["criterios"]["P01"], "PASS")

    def test_el_contrato_que_es_el_de_la_ejecucion_se_reconoce_por_el_sha256_del_manifiesto(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            contrato = d / "contrato.yaml"
            contrato.write_text("validation: {target_tolerance_ratio: 0.12}\n", encoding="utf-8")
            catalogo = d / "catalogo.csv"
            catalogo.write_text("district_id,relative_deviation\n0,0.01\n1,-0.05\n", encoding="utf-8")  # formato sin veredicto de la ejecución
            sha = hashlib.sha256(contrato.read_bytes()).hexdigest()
            estados = {}
            for nombre, manifiesto in {"mismo": {"configuracion_sha256": sha}, "otro": {"configuracion_sha256": SHA_B}, "sin la clave": {"run_id": "x"}}.items():
                (d / "manifiesto.json").write_text(json.dumps(manifiesto), encoding="utf-8")
                m = ep.evaluar_ejecucion("aut99", "gh-1", rutas={"catalogo": catalogo, "contrato": contrato, "manifiesto": d / "manifiesto.json"}, raiz=d)
                estados[nombre] = (m["criterios"]["P01"], m["detalle"]["P01"]["contrato_de_la_ejecucion"])
            sin_manifiesto = ep.evaluar_ejecucion("aut99", "gh-1", rutas={"catalogo": catalogo, "contrato": contrato}, raiz=d)
        self.assertEqual(estados, {"mismo": ("PASS", True), "otro": ("NOT_EVALUABLE", False), "sin la clave": ("NOT_EVALUABLE", None)})
        self.assertEqual((sin_manifiesto["criterios"]["P01"], sin_manifiesto["detalle"]["P01"]["contrato_de_la_ejecucion"]), ("NOT_EVALUABLE", None))


class LineaDeOrdenes(unittest.TestCase):
    def ejecutar(self, *args):
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            codigo = ep.main(list(args))
        return codigo, salida.getvalue()

    def test_escribe_la_matriz_y_resume_una_linea_por_criterio(self):
        with tempfile.TemporaryDirectory() as d:
            destino = Path(d) / "sub/matriz.json"
            codigo, texto = self.ejecutar("aut07", "gh-34701897922-1", "--salida", str(destino))
            escrita = json.loads(destino.read_text(encoding="utf-8"))
            primera = destino.read_bytes()
            self.ejecutar("aut07", "gh-34701897922-1", "--salida", str(destino))
            self.assertEqual(destino.read_bytes(), primera)
        self.assertEqual(codigo, 0)
        self.assertEqual(escrita["territory_id"], "aut07")
        self.assertEqual([linea[:3] for linea in texto.splitlines()[:9]], CRITERIOS)
        self.assertIn("P05 FAIL", texto)
        self.assertIn("publicable: no", texto)

    def test_exigir_publicable_sale_con_3_si_no_lo_es(self):
        self.assertEqual(self.ejecutar("aut02", "gh-34599224954-1", "--exigir-publicable")[0], 3)
        self.assertEqual(self.ejecutar("aut02", "gh-34599224954-1")[0], 0)

    def test_las_rutas_a_mano_pisan_la_convencion(self):
        with tempfile.TemporaryDirectory() as d:
            catalogo = Path(d) / "c.csv"
            catalogo.write_text("district_id,relative_deviation,polsby_popper\n0,0.0,0.3\n1,0.0,0.4\n", encoding="utf-8")
            _, texto = self.ejecutar("aut99", "gh-1", "--catalogo", str(catalogo), "--politica", str(POLITICA))
        self.assertIn("P05 PASS", texto)
        self.assertIn("P06 PASS", texto)
        self.assertIn("P01 NOT_EVALUABLE", texto)


if __name__ == "__main__":
    unittest.main()
