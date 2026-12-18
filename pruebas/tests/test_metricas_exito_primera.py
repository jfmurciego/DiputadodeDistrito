"""PROYECTO: Diputado de Distrito
PRUEBA: una sola definición de «éxito a la primera» de P00 (`motor/herramientas/metricas_proceso.py` 1.3.0).
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: auditoría M-A7-14. La medida propia daba 18,3 % y las otras dos lecturas del mismo historial 32 % y 44 %: mezclaba ensayos y ramas
  `claude/medicion-*`, y la meta del 60 % no se podía auditar.
QUÉ COMPRUEBA, sin red ni reloj (historiales sintéticos y un historial real congelado):
  (a) clave = (territorios del lanzamiento, elección): una clave a la primera, una a la segunda y una que nunca sale;
  (b) no cuentan los ensayos («Solo comprobar», «Ensayo en seco de la época»), la prueba de humo, las ramas distintas de `main`
      (`claude/medicion-*`), los runs cancelados ni los de otro workflow;
  (c) el lote se normaliza (orden de los territorios) y un relanzamiento del mismo run no es «a la primera»;
  (d) con los 83 runs de P00 de la auditoría (04-12 a 17-12) salen las cifras que ella calculó aparte: 8 de 18 claves a la primera
      (44 %), 14 de 18 al final (78 %) y 14 de 36 runs (39 %);
  (e) `generar` publica la definición única en `ejecuciones_00` y conserva la serie anterior en `ejecuciones_00_serie_antigua`.
"""
from __future__ import annotations

import json
import unittest
from datetime import datetime, timezone
from pathlib import Path

from herramientas import metricas_proceso as mp

ROOT = Path(__file__).resolve().parents[2]
HISTORIAL = ROOT / "pruebas/tests/fixtures/metricas_p00_historial_2026-12-04_17.json"
CAMP = ".github/workflows/p00-campana.yml"
ELECCION = "legislatura vigente"


def titulo(territorios, modo="Comprobar y lanzar", eleccion=ELECCION):
    return f"P00 Campaña · campaña · {territorios} · {eleccion} · {modo}"


def run(i, dia, concl, territorios="nac01", modo="Comprobar y lanzar", rama="main", event="workflow_dispatch", intento=1, path=CAMP,
        display=None):
    return {"id": i, "created_at": f"2026-12-{dia:02d}T10:00:00Z", "conclusion": concl, "event": event, "path": path,
            "display_title": display if display is not None else titulo(territorios, modo), "head_branch": rama, "run_attempt": intento}


def historial_sintetico():
    return [
        run(1, 1, "success", "nac03", "Solo comprobar"),  # ensayo en verde antes de los fallos de nac03: no es un lanzamiento
        run(2, 1, "failure", "nac01", rama="claude/medicion-lote1"),  # rama de medición: no cuenta
        run(3, 1, "cancelled", "nac01"),  # cancelado: no es un intento
        run(4, 2, "success", "nac01"),  # nac01: a la primera
        run(5, 3, "failure", "nac02"),
        run(6, 4, "success", "nac02"),  # nac02: a la segunda
        run(7, 5, "failure", "nac03"),
        run(8, 6, "failure", "nac03"),  # nac03: nunca
        run(9, 6, "success", "nac01", "Ensayo en seco de la época"),
        run(10, 6, "success", event="pull_request", display="P00 Campaña · campaña · prueba de humo"),
        run(11, 6, "success", "nac01", path=".github/workflows/p10-fuentes.yml"),
    ]


class DefinicionUnica(unittest.TestCase):
    def test_tres_claves_a_la_primera_a_la_segunda_y_nunca(self):
        r = mp.calcular_exito_primera(historial_sintetico())
        por = {f["territorios"]: f for f in r["por_clave"]}
        self.assertEqual(set(por), {"nac01", "nac02", "nac03"})
        self.assertEqual([por[t]["intentos_hasta_exito"] for t in ("nac01", "nac02", "nac03")], [1, 2, None])
        self.assertEqual([por[t]["a_la_primera"] for t in ("nac01", "nac02", "nac03")], [True, False, False])
        self.assertEqual((r["claves"], r["a_la_primera"], r["con_exito"]), (3, 1, 2))
        self.assertEqual((r["pct_a_la_primera"], r["pct_eventual"]), (33.3, 66.7))
        self.assertEqual((r["runs"], r["runs_ok"], r["pct_por_run"]), (5, 2, 40.0))
        self.assertEqual(r["intentos_medianos_hasta_exito"], 1.5)

    def test_no_cuentan_ensayos_humo_ramas_de_medicion_cancelados_ni_otro_workflow(self):
        r = mp.calcular_exito_primera(historial_sintetico())
        self.assertEqual(r["excluidos"], {"cancelados_u_omitidos": 1, "ensayos": 2, "rama_de_medicion": 1})
        self.assertEqual(r["runs"], 5)  # ni el humo ni el run de P10 entran en ninguna cuenta

    def test_otra_rama_y_titulo_de_otro_formato_se_cuentan_aparte(self):
        r = mp.calcular_exito_primera([run(1, 1, "success", rama="t379-p00-campana"), run(2, 1, "success", display="P00 Campaña · otra cosa"),
                                       run(3, 2, "success", "nac05")])
        self.assertEqual(r["excluidos"], {"otra_rama": 1, "sin_clave": 1})
        self.assertEqual((r["claves"], r["a_la_primera"]), (1, 1))

    def test_la_clave_incluye_la_eleccion(self):
        runs = [run(1, 1, "failure", "nac01"), run(2, 2, "success", "nac01", ),
                run(3, 3, "success", display=titulo("nac01", eleccion="generales 2019-11"))]
        r = mp.calcular_exito_primera(runs)
        por = {(f["territorios"], f["eleccion"]): f["a_la_primera"] for f in r["por_clave"]}
        self.assertEqual(por, {("nac01", ELECCION): False, ("nac01", "generales 2019-11"): True})

    def test_el_lote_se_normaliza_y_el_orden_de_lanzamiento_es_el_del_tiempo(self):
        runs = [run(2, 2, "success", "nac02,nac01"), run(1, 1, "failure", "nac01, nac02")]  # ids y fechas en orden inverso a la lista
        r = mp.calcular_exito_primera(runs)
        self.assertEqual([f["territorios"] for f in r["por_clave"]], ["nac01, nac02"])
        self.assertEqual(r["por_clave"][0]["intentos_hasta_exito"], 2)

    def test_un_relanzamiento_del_mismo_run_no_es_a_la_primera(self):
        r = mp.calcular_exito_primera([run(1, 1, "success", "nac01", intento=2)])
        self.assertEqual((r["a_la_primera"], r["con_exito"], r["por_clave"][0]["intentos_hasta_exito"]), (0, 1, 2))

    def test_sin_runs_no_inventa_porcentajes(self):
        r = mp.calcular_exito_primera([])
        self.assertEqual((r["claves"], r["pct_a_la_primera"], r["pct_eventual"], r["pct_por_run"]), (0, None, None, None))

    def test_historial_real_de_la_auditoria(self):
        # foto: 2026-12-18 historial congelado de la auditoría A7 (fixture, no el estado vivo); los esperados son las cifras que ella
        # sacó aparte: «Comprobar y lanzar» solo desde main, por clave: 8/18 a la primera (44 %), 14/18 al final (78 %), por run 14/36 (39 %).
        runs = json.loads(HISTORIAL.read_text(encoding="utf-8"))["runs"]
        self.assertEqual(len(runs), 86)  # 83 workflow_dispatch + 3 de la prueba de humo
        r = mp.calcular_exito_primera(runs)
        self.assertEqual((r["claves"], r["a_la_primera"], r["con_exito"]), (18, 8, 14))
        self.assertEqual((r["pct_a_la_primera"], r["pct_eventual"]), (44.4, 77.8))
        self.assertEqual((r["runs"], r["runs_ok"], r["pct_por_run"]), (36, 14, 38.9))
        self.assertEqual(r["excluidos"], {"ensayos": 32, "rama_de_medicion": 15})  # 32 ensayos y 15 lanzamientos de ramas de medición
        self.assertEqual(sum(w["claves"] for w in r["por_semana"]), 18)


class ApiMinima:
    repo = "o/r"

    def __init__(self, runs):
        self.runs = runs

    def get(self, ruta, params=None):
        if ruta == "actions/runs":
            return {"workflow_runs": self.runs if params["page"] == 1 else []}
        if ruta == "pulls":
            return []
        if ruta.startswith("actions/runs/") and ruta.endswith("/jobs"):
            return {"jobs": []}
        raise AssertionError(ruta)

    def texto(self, ruta):
        return ""


class Publicacion(unittest.TestCase):
    def test_generar_publica_la_definicion_unica_y_conserva_la_serie_antigua(self):
        runs = [dict(r, updated_at=r["created_at"], run_started_at=r["created_at"], name="P00 Campaña", actor={"login": "jfmurciego"})
                for r in historial_sintetico()]
        r = mp.generar(ApiMinima(runs), ROOT / "pruebas/tests", 30, 0, 0, ahora=datetime(2026, 12, 8, tzinfo=timezone.utc))
        nueva, antigua = r["ejecuciones_00"], r["ejecuciones_00_serie_antigua"]
        self.assertEqual((nueva["claves"], nueva["a_la_primera"], nueva["pct_a_la_primera"]), (3, 1, 33.3))
        self.assertIn("main", nueva["definicion"])
        # la serie antigua conserva su forma (por territorio) y se declara como anterior
        self.assertIn("por_territorio", antigua)
        self.assertIn("serie anterior", antigua["nota"])
        # los campos que lee web/dashboard/metricas.html siguen en la definición única
        for campo in ("pct_a_la_primera", "objetivo_pct_a_la_primera", "territorios", "intentos_medianos_hasta_exito", "por_semana"):
            self.assertIn(campo, nueva)
        for campo in ("semana", "territorios", "primera", "pct_a_la_primera", "runs", "pct_runs_ok"):
            self.assertIn(campo, nueva["por_semana"][0])

    def test_la_pagina_del_dashboard_lee_solo_campos_que_la_definicion_publica(self):
        pagina = (ROOT / "web/dashboard/metricas.html").read_text(encoding="utf-8")
        nueva = mp.calcular_exito_primera(historial_sintetico())
        for campo in ("pct_a_la_primera", "objetivo_pct_a_la_primera", "territorios", "intentos_medianos_hasta_exito", "por_semana"):
            self.assertIn(f"p.{campo}", pagina)
            self.assertIn(campo, nueva)


if __name__ == "__main__":
    unittest.main()
