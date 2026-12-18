#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba del estado honesto de la puerta de cuadre de M07 (M-A5-04, auditoría 18-12-2026)
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: una pérdida de votos que nadie declara se llama PASS_WITH_UNDECLARED_LOSS (no PASS_WITH_DECLARED_EXCEPTIONS) y su lista de
  secciones va en el informe; qué pasa y qué falla NO cambia (margen del 1,5 %, excepción gobernada del 2 %); y todo consumidor
  del estado acepta el estado nuevo exactamente donde acepta PASS_WITH_DECLARED_EXCEPTIONS. Valores esperados escritos a mano.
"""
import ast
import json
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))

from ddd_core.electoral_reconciliation import PASSING_STATUSES, reconcile_sections  # noqa: E402

DECLARADO = "PASS_WITH_DECLARED_EXCEPTIONS"
SIN_DECLARAR = "PASS_WITH_UNDECLARED_LOSS"
EXCEPCION = {"ratio": 0.02, "rationale": "r", "evidence": "e", "decided_at": "2026-12-18"}


def reconciliar(votos_d, *, policy=None, votos_c=None, distrito_c=1, extra=()):
    """Mapa A, B → distrito 0 y C → distrito `distrito_c`; votos A 400, B 300, C (el resto hasta 1000 − votos_d) y D (fuera del mapa)."""
    mapa = pd.DataFrame({"sec": ["A", "B", "C"], "dist": [0, 0, distrito_c]})
    c = (1000 - 700 - votos_d) if votos_c is None else votos_c
    filas = [("A", 400), ("B", 300), ("C", c), ("D", votos_d), *extra]
    resultados = pd.DataFrame({"sec": [f[0] for f in filas], "party": "X", "votes": [f[1] for f in filas]})
    return reconcile_sections(mapa, resultados, section_field="sec", district_field="dist", policy=policy or {})


class EstadoHonesto(unittest.TestCase):
    def test_0_4_por_ciento_sin_declarar_ya_no_es_declarado(self):
        _, r = reconciliar(4)
        self.assertEqual(r["status"], SIN_DECLARAR)
        self.assertEqual((r["errors"], r["ddd_unassigned_votes"], r["ddd_loss_ratio"]), ([], 4, 0.004))
        self.assertEqual(r["undeclared_loss_sections"], [{"section_id": "D", "votes": 4, "cause": "RESULT_ONLY"}])
        self.assertEqual(r["undeclared_loss_votes"], 4)
        self.assertEqual(len(r["warnings"]), 1)
        self.assertIn("pérdida sin declarar: 4 votos en 1 secciones", r["warnings"][0])

    def test_1_4_y_1_5_por_ciento_pasan_como_sin_declarar_y_1_6_sigue_fallando(self):
        for perdidos, esperado in ((14, SIN_DECLARAR), (15, SIN_DECLARAR), (16, "FAIL")):
            with self.subTest(perdidos=perdidos):
                _, r = reconciliar(perdidos)
                self.assertEqual(r["status"], esperado)
        _, r = reconciliar(16)
        self.assertIn("por encima del margen", r["errors"][0])
        self.assertEqual(r["undeclared_loss_sections"], [{"section_id": "D", "votes": 16, "cause": "RESULT_ONLY"}])

    def test_seccion_declarada_con_sus_votos_es_declarada(self):
        _, r = reconciliar(4, policy={"allowed_result_only_sections": [{"section_id": "D", "expected_votes": 4}]})
        self.assertEqual(r["status"], DECLARADO)
        self.assertEqual((r["undeclared_loss_sections"], r["undeclared_loss_votes"], r["warnings"]), ([], 0, []))

    def test_seccion_declarada_con_otros_votos_sigue_siendo_fallo(self):
        _, r = reconciliar(4, policy={"allowed_result_only_sections": [{"section_id": "D", "expected_votes": 3}]})
        self.assertEqual(r["status"], "FAIL")
        self.assertIn("votos inesperados en D: 4 != 3", r["errors"])

    def test_declaracion_parcial_lista_solo_la_seccion_sin_declarar(self):
        _, r = reconciliar(4, extra=[("E", 6)], votos_c=290,
                           policy={"allowed_result_only_sections": [{"section_id": "D"}]})
        self.assertEqual(r["ddd_unassigned_votes"], 10)
        self.assertEqual(r["status"], SIN_DECLARAR)
        self.assertEqual(r["undeclared_loss_sections"], [{"section_id": "E", "votes": 6, "cause": "RESULT_ONLY"}])
        self.assertEqual(r["undeclared_loss_votes"], 6)

    def test_excepcion_gobernada_completa_declara_la_perdida(self):
        # 1,8 %: solo pasa con la excepción del 2 %; sin ella fallaría. Con ella la pérdida está declarada.
        _, con = reconciliar(18, policy={"loss_exception": EXCEPCION})
        self.assertEqual((con["status"], con["undeclared_loss_sections"]), (DECLARADO, []))
        _, sin = reconciliar(18)
        self.assertEqual(sin["status"], "FAIL")
        _, incompleta = reconciliar(4, policy={"loss_exception": {"ratio": 0.02}})
        self.assertEqual(incompleta["status"], "FAIL")  # excepción incompleta: error como siempre, no declara nada

    def test_votos_de_una_seccion_del_mapa_sin_distrito_cuentan_como_sin_declarar(self):
        _, r = reconciliar(0, votos_c=5, distrito_c=-1, extra=[("D2", 295)])
        # C (5 votos) está en el mapa pero sin distrito (-1): perdidos 5 + D2 (295 fuera del mapa) = 300 → 30 %: falla, y se lista
        self.assertEqual(r["status"], "FAIL")
        self.assertEqual([s["cause"] for s in r["undeclared_loss_sections"]], ["UNASSIGNED_IN_MAP", "RESULT_ONLY"])
        _, ok = reconciliar(0, votos_c=10, distrito_c=-1, extra=[("D2", 0)], policy=None)
        # (700 + 10 + 0 + 0 votos: C sin distrito = 10 de 710 → 1,41 %: pasa, sin declarar)
        self.assertEqual(ok["status"], SIN_DECLARAR)
        self.assertEqual(ok["undeclared_loss_sections"], [{"section_id": "C", "votes": 10, "cause": "UNASSIGNED_IN_MAP"}])

    def test_sin_votos_perdidos_no_hay_pérdida_sin_declarar(self):
        # sección solo-mapa (sin votos): excepción de cartografía, no pérdida de votos
        mapa = pd.DataFrame({"sec": ["A", "B", "Z"], "dist": [0, 0, 1]})
        res = pd.DataFrame({"sec": ["A", "B"], "party": "X", "votes": [600, 400]})
        _, r = reconcile_sections(mapa, res, section_field="sec", district_field="dist", policy={})
        self.assertEqual(r["status"], DECLARADO)
        self.assertEqual((r["undeclared_loss_sections"], r["ddd_unassigned_votes"]), ([], 0))
        # nada excepcional: PASS
        _, p = reconcile_sections(mapa.iloc[:2], res, section_field="sec", district_field="dist", policy={})
        self.assertEqual((p["status"], p["undeclared_loss_sections"]), ("PASS", []))

    def test_el_estado_nuevo_esta_en_el_conjunto_que_aprueba(self):
        self.assertEqual(PASSING_STATUSES, {"PASS", DECLARADO, SIN_DECLARAR})
        self.assertNotIn("FAIL", PASSING_STATUSES)

    def test_la_lista_de_no_declaradas_va_en_el_json_que_escribe_m07(self):
        # M07 vuelca el informe tal cual (json.dumps(report)): la lista tiene que ser serializable y completa
        _, r = reconciliar(4)
        vuelto = json.loads(json.dumps(r, ensure_ascii=False))
        self.assertEqual(vuelto["undeclared_loss_sections"], [{"section_id": "D", "votes": 4, "cause": "RESULT_ONLY"}])
        self.assertEqual(vuelto["status"], SIN_DECLARAR)


class ConsumidoresDelEstado(unittest.TestCase):
    """Tabla consumidor → comportamiento: el estado nuevo se acepta exactamente donde se acepta el declarado."""

    def test_ningun_consumidor_del_estado_declarado_deja_fuera_al_nuevo(self):
        """Guardia estática: cada lista/conjunto/tupla de motor/ con el literal declarado trae también el estado nuevo, y
        ninguna comparación `==` con el literal lo deja fuera. Cubre M08, certificar_ejecucion, historico_*, contrato_*."""
        fallos, vistos = [], []
        for ruta in sorted((ROOT / "motor").rglob("*.py")):
            if "__pycache__" in ruta.parts:
                continue
            arbol = ast.parse(ruta.read_text(encoding="utf-8"))
            padres = {hijo: nodo for nodo in ast.walk(arbol) for hijo in ast.iter_child_nodes(nodo)}
            for nodo in ast.walk(arbol):
                if not (isinstance(nodo, ast.Constant) and nodo.value == DECLARADO):
                    continue
                padre = padres[nodo]
                rel = ruta.relative_to(ROOT).as_posix()
                if isinstance(padre, (ast.Set, ast.Tuple, ast.List)):
                    presentes = {e.value for e in padre.elts if isinstance(e, ast.Constant)}
                    vistos.append(rel)
                    # «PASS» a secas puede quedar fuera (certificar_ejecucion rotula como «con excepciones» solo los otros dos)
                    if not PASSING_STATUSES - {"PASS"} <= presentes:
                        fallos.append(f"{rel}:{nodo.lineno} no lista {sorted(PASSING_STATUSES - {'PASS'} - presentes)}")
                elif isinstance(padre, ast.Compare):
                    fallos.append(f"{rel}:{nodo.lineno} compara el estado declarado con == / in sin lista")
        self.assertEqual(fallos, [])
        self.assertEqual(sorted(set(vistos)), [
            "motor/herramientas/certificar_ejecucion.py", "motor/herramientas/contrato_historico_epoca.py",
            "motor/herramientas/historico_autonomico.py", "motor/herramientas/historico_campana.py",
            "motor/herramientas/historico_m07m08.py", "motor/modulos/08_integrar_resultados.py",
        ])

    def test_puerta_historico_campana(self):
        import historico_campana as hc
        for estado in (DECLARADO, SIN_DECLARAR):
            with self.subTest(estado=estado), tempfile.TemporaryDirectory() as t:
                raiz, salida = Path(t) / "raiz", Path(t) / "salida"
                (raiz / "motor/configuracion").mkdir(parents=True)
                (raiz / "motor/configuracion/resultados_oficiales_congreso_2011_11.csv").write_text(
                    "codigo,provincia,escanos_circunscripcion,partido,votos,escanos\n01,X,4,AAA,600000,2\n01,X,4,BBB,400000,2\n", encoding="utf-8")
                (salida / "201111/nac99").mkdir(parents=True)
                (salida / "201111/nac99/reconciliacion.json").write_text(json.dumps(
                    {"status": estado, "source_votes": 980000, "ddd_unassigned_votes": 900}), encoding="utf-8")
                esp = Path(t) / "espejo.json"
                esp.write_text(json.dumps({"s": ["AAA", "BBB"], "r": {"0100100001": [1500000, 1000000, 980000, [[0, 590000], [1, 390000]]]}}),
                               encoding="utf-8")
                p = hc.puerta_json("nac99", "201111", "2023", 0, None, salida, None, "01", raiz, esp)
                self.assertEqual((p["m07"], p["estado"]), (estado, "PASS"))
                # el tope de pérdida (0,1 %) es el mismo: 1000 votos de 980000 lo superan en los dos estados
                (salida / "201111/nac99/reconciliacion.json").write_text(json.dumps(
                    {"status": estado, "source_votes": 980000, "ddd_unassigned_votes": 1000}), encoding="utf-8")
                self.assertEqual(hc.puerta_json("nac99", "201111", "2023", 0, None, salida, None, "01", raiz, esp)["estado"], "FAIL")

    def test_puerta_contrato_historico_epoca(self):
        import contrato_historico_epoca as che
        c = {"clave_espejo": "201911", "eleccion": "2019-11", "fecha": "2019-11-10",
             "provincias": {"01": {"K": 4, "territorio": "nac01", "estado": "LISTA"}}}
        for estado in (DECLARADO, SIN_DECLARAR):
            for perdidos, esperado in ((900, "PASS"), (1000, "FAIL")):
                with self.subTest(estado=estado, perdidos=perdidos):
                    rec = {"status": estado, "source_votes": 980000, "ddd_unassigned_votes": perdidos}
                    self.assertEqual(che.puerta(c, "01", rec, {"ok": True}, 4)["estado"], esperado)
        self.assertEqual(che.puerta(c, "01", {"status": "FAIL", "source_votes": 980000, "ddd_unassigned_votes": 1}, {"ok": True}, 4)["estado"], "FAIL")

    def test_puerta_historico_autonomico(self):
        import historico_autonomico as ha
        self.assertTrue({DECLARADO, SIN_DECLARAR} <= set(ha.PASS))
        self.assertNotIn("FAIL", ha.PASS)

    def test_certificacion_trata_igual_los_dos_estados(self):
        import test_certificar_ejecucion as tc
        from herramientas.certificar_ejecucion import certify
        base = tc.TechnicalCertificationTests("test_population_met_geometry_pass_is_certifiable")
        resultados = {}
        for estado in (DECLARADO, SIN_DECLARAR):
            decision, status, audit, manifest, validation, rec = base.evidence(v2=True, geometric_decision="PASS")
            rec = dict(rec, status=estado)
            r = certify(decision, status, audit, manifest, validation, rec, source_commit="a" * 40, workflow_run_id="123")
            resultados[estado] = (r["decision"], r["errors"])
        self.assertEqual(resultados[DECLARADO], ("CERTIFIED_WITH_GOVERNED_EXCEPTIONS", []))
        self.assertEqual(resultados[SIN_DECLARAR], resultados[DECLARADO])
        decision, status, audit, manifest, validation, rec = base.evidence(v2=True, geometric_decision="PASS")
        r = certify(decision, status, audit, manifest, validation, dict(rec, status="FAIL"), source_commit="a" * 40, workflow_run_id="123")
        self.assertIn("ELECTORAL_RECONCILIATION_FAILED", r["errors"])


if __name__ == "__main__":
    unittest.main()
