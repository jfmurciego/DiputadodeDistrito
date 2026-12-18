"""T-65: métricas del proceso con datos simulados de la API."""
from __future__ import annotations

import json
import tempfile
import time
import unittest
import unittest.mock
from datetime import datetime, timezone
from pathlib import Path

import yaml

from herramientas import metricas_proceso as mp

ROOT = Path(__file__).resolve().parents[2]


def run(i, ini, fin, concl, titulo="00 Ejecución Completa del Proyecto", path=".github/workflows/p00-campana.yml",
        actor="jfmurciego", event="workflow_dispatch", name="00 Ejecución Completa del Proyecto"):
    return {"id": i, "created_at": ini, "run_started_at": ini, "updated_at": fin, "conclusion": concl, "display_title": titulo,
            "path": path, "event": event, "name": name, "actor": {"login": actor}}


def rn(t):
    return f"00 Ejecución Completa del Proyecto · {t} · Reutilizar"


class ApiFalsa:
    repo = "o/r"

    def __init__(self, runs, prs=(), jobs=None, logs=None):
        self.runs, self.prs, self.jobs, self.logs, self.llamadas = runs, list(prs), jobs or {}, logs or {}, []

    def get(self, ruta, params=None):
        self.llamadas.append(ruta)
        if ruta == "actions/runs":
            return {"workflow_runs": self.runs if params["page"] == 1 else []}
        if ruta == "pulls":
            return self.prs if params["page"] == 1 else []
        if ruta.startswith("actions/runs/") and ruta.endswith("/jobs"):
            return {"jobs": self.jobs.get(ruta.split("/")[2], [])}
        raise AssertionError(ruta)

    def texto(self, ruta):
        return self.logs[ruta]


class Calculos(unittest.TestCase):
    def test_a_la_primera_e_intentos_por_territorio_y_semana(self):
        runs = [run(1, "2026-11-02T10:00:00Z", "2026-11-02T10:30:00Z", "failure"),
                run(2, "2026-11-03T10:00:00Z", "2026-11-03T10:30:00Z", "success"),
                run(3, "2026-11-04T10:00:00Z", "2026-11-04T10:20:00Z", "success", actor="github-actions[bot]"),
                run(4, "2026-11-05T10:00:00Z", "2026-11-05T10:20:00Z", "cancelled")]
        terr = {"1": "murcia", "2": "murcia", "3": "huesca", "4": "huesca"}
        r = mp.calcular_00(runs, terr)
        por = {f["territorio"]: f for f in r["por_territorio"]}
        self.assertEqual(por["murcia"]["intentos_hasta_exito"], 2)
        self.assertFalse(por["murcia"]["a_la_primera"])
        self.assertTrue(por["huesca"]["a_la_primera"])
        self.assertEqual(r["pct_a_la_primera"], 50.0)
        self.assertEqual(r["runs_cancelados_u_omitidos"], 1)
        self.assertEqual(r["runs_por_actor"]["github-actions[bot]"], 1)  # cuentan los encadenados del bot
        self.assertEqual(r["por_semana"][0]["semana"], "2026-W45")
        self.assertEqual(r["por_semana"][0]["pct_a_la_primera"], 50.0)

    def test_territorio_sin_exito_y_sin_territorio(self):
        r = mp.calcular_00([run(1, "2026-11-02T10:00:00Z", "2026-11-02T10:30:00Z", "failure"),
                            run(2, "2026-11-02T11:00:00Z", "2026-11-02T11:30:00Z", "failure")], {"1": "malaga"})
        self.assertEqual(r["con_exito"], 0)
        self.assertIsNone(r["por_territorio"][0]["intentos_hasta_exito"])
        self.assertEqual(r["runs_sin_territorio"], 1)

    def test_minutos_por_workflow(self):
        f = mp.minutos_por_workflow([run(1, "2026-11-02T10:00:00Z", "2026-11-02T10:30:00Z", "success"),
                                     run(2, "2026-11-02T11:00:00Z", "2026-11-02T11:10:00Z", "failure"),
                                     run(3, "2026-11-02T11:00:00Z", "2026-11-02T11:10:00Z", None)])
        self.assertEqual(f, [{"workflow": "00 Ejecución Completa del Proyecto", "runs": 2, "minutos": 40.0}])

    def test_prs_fusionadas_por_dia_y_tiempo(self):
        desde = datetime(2026, 11, 1, tzinfo=timezone.utc)
        prs = [{"created_at": "2026-11-02T08:00:00Z", "merged_at": "2026-11-02T10:00:00Z"},
               {"created_at": "2026-11-02T08:00:00Z", "merged_at": "2026-11-02T14:00:00Z"},
               {"created_at": "2026-11-02T08:00:00Z", "merged_at": None},
               {"created_at": "2026-10-01T08:00:00Z", "merged_at": "2026-10-02T08:00:00Z"}]
        r = mp.calcular_prs(prs, desde)
        self.assertEqual((r["fusionadas"], r["fusionadas_por_dia"], r["horas_abierta_mediana"]), (2, {"2026-11-02": 2}, 4.0))

    def test_duracion_de_pruebas_solo_pr_y_ok(self):
        n = mp.NOMBRE_PRUEBAS
        r = mp.calcular_pruebas([run(1, "2026-11-02T10:00:00Z", "2026-11-02T10:05:00Z", "success", event="pull_request", name=n),
                                 run(2, "2026-11-02T10:00:00Z", "2026-11-02T10:09:00Z", "success", event="pull_request", name=n),
                                 run(3, "2026-11-02T10:00:00Z", "2026-11-02T10:40:00Z", "failure", event="pull_request", name=n),
                                 run(4, "2026-11-02T10:00:00Z", "2026-11-02T11:00:00Z", "success", event="push", name=n)])
        self.assertEqual((r["runs_ok"], r["minutos_mediana"]), (2, 7.0))

    def test_costes_desde_libro(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "pruebas/evals").mkdir(parents=True)
            (Path(d) / "pruebas/evals/LIBRO_DE_COSTES.md").write_text(
                "- 2026-11-07 · revisor · PR #425: 92.390 tokens.\n- 2026-11-07 · forense · sin cifra\n"
                "| Fecha | Agente | Modelo | Etiqueta | Casos | Aciertos | % | Tokens | A la primera |\n|---|---|---|---|---|---|---|---|---|\n"
                "| 2026-11-08 | revisor | sonnet | v2 | 24 | 20 | 83 | 1.500 | 10/12 |\n", encoding="utf-8")
            c = mp.leer_costes(Path(d))
        self.assertEqual(c["tokens_total"], 93890)
        self.assertEqual(len(c["filas_tabla"]), 1)

    def test_costes_reales_se_leen(self):
        self.assertGreaterEqual(mp.leer_costes(ROOT)["tokens_total"], 92390)


class Generacion(unittest.TestCase):
    def test_generar_resuelve_territorio_por_nombre_y_por_log_y_cachea(self):
        ahora = datetime(2026, 11, 8, tzinfo=timezone.utc)
        pr = dict(event="pull_request")
        runs = [run(10, "2026-11-02T10:00:00Z", "2026-11-02T10:30:00Z", "failure", titulo=rn("congreso_huesca")),
                run(11, "2026-11-03T10:00:00Z", "2026-11-03T10:30:00Z", "success"),  # sin título: sale del log
                run(12, "2026-11-03T12:00:00Z", "2026-11-03T12:05:00Z", "failure", name="Pruebas de la Plataforma", titulo="PR", path="x.yml", **pr)]
        jobs = {"11": [{"id": 99, "name": "Planificar ejecución completa", "started_at": "2026-11-03T10:00:00Z", "completed_at": "2026-11-03T10:01:00Z"}],
                "10": [{"id": 98, "name": "x", "started_at": "2026-11-02T10:00:00Z", "completed_at": "2026-11-02T10:12:00Z"}],
                "12": [{"id": 97, "name": "pruebas", "conclusion": "failure", "steps": [{"name": "Ejecutar suite", "conclusion": "failure"}]}]}
        api = ApiFalsa(runs, [{"created_at": "2026-11-03T08:00:00Z", "merged_at": "2026-11-03T09:00:00Z", "updated_at": "2026-11-03T09:00:00Z"}],
                       jobs, {"actions/jobs/99/logs": "2026-11-03 TERRITORY: Congreso Huesca\n"})
        with tempfile.TemporaryDirectory() as d:
            e = Path(d) / "motor/territorios/congreso_huesca/evidencia/ejecuciones_completas"
            e.mkdir(parents=True)
            (e / "1.json").write_text(json.dumps({"territory_id": "congreso_huesca", "territory_name": "Congreso Huesca", "workflow_run_id": 1}))
            r = mp.generar(api, Path(d), 30, 5, 5, ahora=ahora)
        p = r["ejecuciones_00_serie_antigua"]  # M-A7-14: la serie anterior (por territorio) se conserva con otro nombre; `ejecuciones_00` es la definición única
        self.assertEqual([f["territorio"] for f in p["por_territorio"]], ["congreso_huesca"])
        self.assertEqual(p["por_territorio"][0]["intentos_hasta_exito"], 2)
        self.assertEqual(r["cache"]["territorio_por_run"], {"11": "congreso_huesca"})
        self.assertEqual(r["minutos_actions"]["por_territorio_00"][0]["territorio"], "congreso_huesca")
        self.assertEqual(r["fallos_ci_pr"]["por_causa"], {"Pruebas de la Plataforma / pruebas · Ejecutar suite": 1})
        self.assertEqual(r["pr"]["fusionadas"], 1)
        # segunda pasada con la caché: no se vuelven a pedir ni logs ni jobs
        api2 = ApiFalsa(runs, [], {}, {})
        r2 = mp.generar(api2, Path(d) if False else ROOT / "pruebas/tests", 30, 0, 0, ahora=ahora, previo=r)
        self.assertEqual(r2["cache"]["territorio_por_run"], {"11": "congreso_huesca"})
        self.assertFalse([x for x in api2.llamadas if x.endswith("/jobs")])

    def test_eventos_de_pr_no_cuentan_como_00(self):
        api = ApiFalsa([run(1, "2026-11-02T10:00:00Z", "2026-11-02T10:30:00Z", "success", titulo=rn("x"), event="pull_request")])
        r = mp.generar(api, ROOT / "pruebas/tests", 30, 0, 0, ahora=datetime(2026, 11, 8, tzinfo=timezone.utc))
        self.assertEqual(r["ejecuciones_00"]["territorios"], 0)


class ApiTopada:
    """API simulada fiel al defecto T-155: filtra por `created=a..b`, pagina de 100 y no devuelve más de 1.000 (los más recientes)."""
    repo = "o/r"

    def __init__(self, runs, minutos_job=10):
        self.runs, self.minutos_job, self.fallos_pendientes = runs, minutos_job, 0

    def get(self, ruta, params=None):
        if ruta == "actions/runs":
            a, b = params["created"].split("..")
            sel = sorted((r for r in self.runs if a <= r["created_at"] <= b), key=lambda r: r["created_at"], reverse=True)[:1000]
            i = (params["page"] - 1) * 100
            return {"workflow_runs": sel[i:i + 100]}
        if ruta == "pulls":
            return []
        if ruta.startswith("actions/runs/") and ruta.endswith("/jobs"):
            if self.fallos_pendientes:
                self.fallos_pendientes -= 1
                raise ConnectionResetError("reset")
            return {"jobs": [{"id": 1, "name": "j", "started_at": "2026-11-05T10:00:00Z",
                              "completed_at": f"2026-11-05T10:{self.minutos_job:02d}:00Z"}]}
        raise AssertionError(ruta)

    def texto(self, ruta):
        return ""


class PaginacionCompleta(unittest.TestCase):
    def runs(self):
        out = []
        for i in range(1300):  # 1.300 en una sola hora: obliga a partir la ventana
            out.append(run(i + 1, f"2026-11-05T03:{(i // 60) % 60:02d}:{i % 60:02d}Z", "2026-11-05T05:00:00Z", "success",
                           titulo="x", path=".github/workflows/otro.yml", name="Otro"))
        for i in range(1300):  # 1.300 repartidos en cuatro días
            d = 1 + (i % 4)
            out.append(run(5000 + i, f"2026-11-0{d}T{(i * 7) % 24:02d}:{(i * 13) % 60:02d}:{(i * 29) % 60:02d}Z",
                           "2026-11-05T05:00:00Z", "failure", titulo="y", path=".github/workflows/otro2.yml", name="Otro2"))
        return out

    def test_mas_de_mil_runs_suman_el_total_exacto(self):
        runs = self.runs()
        api = ApiTopada(runs)
        # control: la consulta única del defecto se queda en 1.000
        self.assertEqual(len(api.get("actions/runs", {"created": "2026-11-01T00:00:00Z..2026-11-10T00:00:00Z", "page": 1})["workflow_runs"]), 100)
        r = mp.generar(api, ROOT / "pruebas/tests", 10, 0, 100000, ahora=datetime(2026, 11, 10, tzinfo=timezone.utc))
        m = r["minutos_actions"]
        self.assertEqual(m["runs"], 2600)
        self.assertEqual(m["runs_con_reloj_en_vez_de_jobs"], 0)
        self.assertEqual(m["total"], 26000.0)  # 2.600 runs × 1 job de 10 min (literal, no recalculado)
        self.assertEqual({f["workflow"]: f["runs"] for f in m["por_workflow"]}, {"Otro": 1300, "Otro2": 1300})

    def test_reintenta_tras_reseteo_de_conexion(self):
        api = ApiTopada([run(1, "2026-11-05T10:00:00Z", "2026-11-05T11:00:00Z", "success", path="a.yml", name="A")])
        api.fallos_pendientes = 2
        with unittest.mock.patch.object(mp.time, "sleep"):
            # el simulado lanza ConnectionResetError; el cliente real reintenta en Cliente.get
            cli = mp.Cliente("o/r", token="t")
            llamadas = []

            def falso(req, timeout=0):
                llamadas.append(1)
                if len(llamadas) < 3:
                    raise ConnectionResetError("reset")
                import io
                return io.BytesIO(b'{"ok": 1}')
            with unittest.mock.patch.object(mp.urllib.request, "urlopen", falso):
                self.assertEqual(cli.get("actions/runs"), {"ok": 1})
        self.assertEqual(len(llamadas), 3)


class TopeSemanal(unittest.TestCase):
    def test_umbrales_70_y_100_sin_corte(self):
        # W44 (2026-11-02): 10.499 min → sin aviso; W45: 10.500 → 70; W46: 15.000 → 100
        runs = [run(1, "2026-11-02T10:00:00Z", "x", "success"), run(2, "2026-11-09T10:00:00Z", "x", "success"),
                run(3, "2026-11-16T10:00:00Z", "x", "success")]
        g = mp.gasto_semanal(runs, {"1": 10499.0, "2": 10500.0, "3": 15000.0})
        self.assertEqual([f["aviso"] for f in g["por_semana"]], [None, 70, 100])
        self.assertEqual(g["por_semana"][1]["pct_tope"], 70.0)
        self.assertEqual(g["aviso_semana_actual"], 100)
        self.assertFalse(g["corte_automatico"])

    def test_generar_incluye_gasto_semanal(self):
        r = ApiTopada([run(1, "2026-11-05T10:00:00Z", "2026-11-05T11:00:00Z", "success", path="a.yml", name="A")])
        d = mp.generar(r, ROOT / "pruebas/tests", 10, 0, 10, ahora=datetime(2026, 11, 10, tzinfo=timezone.utc))
        self.assertEqual(d["minutos_actions"]["gasto_semanal"]["por_semana"][0]["minutos"], 10.0)


class Entrega(unittest.TestCase):
    def test_workflow_semanal_con_cola_y_registro(self):
        w = yaml.safe_load((ROOT / ".github/workflows/p90-automatico.yml").read_text(encoding="utf-8"))
        on = w.get("on", w.get(True))
        self.assertIn("schedule", on)
        self.assertNotIn("workflow_dispatch", on)  # P90 no tiene botón manual
        self.assertIn("17 5 * * 1", [c["cron"] for c in on["schedule"]])
        job = w["jobs"]["metricas"]
        self.assertEqual(job["concurrency"]["queue"], "max")
        self.assertFalse(job["concurrency"]["cancel-in-progress"])
        texto = (ROOT / ".github/workflows/p90-automatico.yml").read_text(encoding="utf-8")
        self.assertIn("DDD_REGISTRO_APP_ID", texto)
        self.assertIn("motor/herramientas/metricas_proceso.py", texto)

    def test_pagina_enlazada_desde_el_indice(self):
        self.assertIn('href="metricas.html"', (ROOT / "web/dashboard/index.html").read_text(encoding="utf-8"))
        self.assertIn("metricas_proceso.json", (ROOT / "web/dashboard/metricas.html").read_text(encoding="utf-8"))


class NombreV5(unittest.TestCase):
    def test_run_name_de_la_00_viejo_y_p00(self):  # T-215: corte 5.0.0, paso 4
        self.assertEqual(mp.RUN_NAME.match("P00 Campaña · cantabria · Reutilizar").group(1), "cantabria")
        self.assertEqual(mp.RUN_NAME.match("00 Ejecución Completa del Proyecto · ceuta · Reutilizar").group(1), "ceuta")
        self.assertIsNone(mp.RUN_NAME.match("P00 Campaña — Gestor"))


if __name__ == "__main__":
    unittest.main()


def paso(nombre, ini, fin):
    return {"name": nombre, "started_at": ini, "completed_at": fin}


class MotorPorTerritorio(unittest.TestCase):
    """T-538: porcentaje de motor por territorio, con valores literales."""

    JOBS_P20 = [{"id": 5, "name": "P24 Formación inicial de distritos", "started_at": "2026-11-29T10:00:00Z",
                 "completed_at": "2026-11-29T10:50:00Z",
                 "steps": [paso("Preparar entorno reproducible con caché compartida", "2026-11-29T10:00:00Z", "2026-11-29T10:30:00Z"),
                           paso("Ejecutar módulo", "2026-11-29T10:30:00Z", "2026-11-29T10:31:00Z"),
                           paso("Publicar final del log de la etapa", "2026-11-29T10:31:00Z", "2026-11-29T10:50:00Z")]}]

    def test_desglose_de_pasos(self):
        self.assertEqual(mp.desglose_de_jobs(self.JOBS_P20), [50.0, 1.0, 30.0])

    def test_pct_motor_por_territorio_identificado_por_nombre_no_por_orden(self):
        runs = [run(21, "2026-11-29T10:00:00Z", "2026-11-29T10:50:00Z", "success", titulo="x", path=".github/workflows/p20-distritos.yml"),
                run(20, "2026-11-29T09:00:00Z", "2026-11-29T09:50:00Z", "success", titulo="y", path=".github/workflows/p20-distritos.yml")]
        terr = {"21": "congreso_huesca", "20": "congreso_teruel"}  # el orden de los ids no es el de los territorios
        r = mp.calcular_motor(runs, terr, {"21": [50.0, 1.0, 30.0], "20": [40.0, 4.0, 10.0]})
        por = {f["territorio"]: f for f in r["por_territorio"]}
        self.assertEqual((por["congreso_huesca"]["pct_motor"], por["congreso_huesca"]["pct_entorno"]), (2.0, 60.0))
        self.assertEqual(por["congreso_teruel"]["pct_motor"], 10.0)
        self.assertEqual(r["pct_motor_mediano"], 6.0)

    def test_run_sin_territorio_o_sin_desglose_se_cuenta_no_se_inventa(self):
        runs = [run(1, "2026-11-29T10:00:00Z", "2026-11-29T10:50:00Z", "success"),
                run(2, "2026-11-29T10:00:00Z", "2026-11-29T10:50:00Z", "success")]
        r = mp.calcular_motor(runs, {"2": "a"}, {})
        self.assertEqual((r["runs_sin_territorio"], r["runs_sin_desglose"], r["por_territorio"]), (1, 1, []))

    def api(self, runs):
        return ApiFalsa(runs, [], {"21": self.JOBS_P20})

    def test_generar_incluye_motor_y_cachea_el_desglose(self):
        runs = [run(21, "2026-11-29T10:00:00Z", "2026-11-29T10:50:00Z", "success", titulo="P00 Campaña · congreso_huesca · Reutilizar",
                    path=".github/workflows/p20-distritos.yml", event="workflow_dispatch")]
        ahora = datetime(2026, 11, 30, tzinfo=timezone.utc)
        r = mp.generar(self.api(runs), ROOT / "pruebas/tests", 5, 0, 10, ahora=ahora)
        self.assertEqual(r["motor_por_territorio"]["por_territorio"][0]["pct_motor"], 2.0)
        self.assertTrue(r["completo"])
        self.assertEqual(r["cache"]["desglose_por_run"], {"21": [50.0, 1.0, 30.0]})

    def test_presupuesto_agotado_guarda_lo_hecho_y_marca_incompleto(self):
        runs = [run(21, "2026-11-29T10:00:00Z", "2026-11-29T10:50:00Z", "success", titulo="P00 Campaña · congreso_huesca · Reutilizar",
                    path=".github/workflows/p20-distritos.yml", event="workflow_dispatch")]
        api = self.api(runs)
        r = mp.generar(api, ROOT / "pruebas/tests", 5, 0, 10, ahora=datetime(2026, 11, 30, tzinfo=timezone.utc), limite=time.monotonic() - 1)
        self.assertFalse(r["completo"])
        self.assertEqual(r["runs_tuberia_sin_desglose"], 1)
        self.assertFalse([x for x in api.llamadas if x.endswith("/jobs")])
        # la siguiente pasada, con la caché y presupuesto, termina
        r2 = mp.generar(self.api(runs), ROOT / "pruebas/tests", 5, 0, 10, ahora=datetime(2026, 11, 30, tzinfo=timezone.utc), previo=r)
        self.assertTrue(r2["completo"])

    def test_runs_omitidos_no_consultan_jobs(self):
        runs = [run(i, "2026-11-29T10:00:00Z", "2026-11-29T10:00:01Z", "skipped", titulo="x", path=".github/workflows/auto-merge.yml")
                for i in range(1, 6)]
        api = ApiFalsa(runs)
        r = mp.generar(api, ROOT / "pruebas/tests", 5, 0, 100, ahora=datetime(2026, 11, 30, tzinfo=timezone.utc))
        self.assertFalse([x for x in api.llamadas if x.endswith("/jobs")])
        self.assertEqual(r["minutos_actions"]["total"], 0.0)


class P00CampanaT633(unittest.TestCase):
    """T-633 (D-243): «00 a la primera» se mide con p00-campana.yml, no con la 00 borrada."""

    def test_historico_simulado_solo_cuenta_p00_campana(self):
        camp = ".github/workflows/p00-campana.yml"
        vieja = ".github/workflows/ejecucion-completa-proyecto.yml"
        runs = [run(1, "2026-12-01T10:00:00Z", "2026-12-01T10:30:00Z", "failure", path=camp),
                run(2, "2026-12-01T11:00:00Z", "2026-12-01T11:30:00Z", "success", path=camp),
                run(3, "2026-12-01T10:00:00Z", "2026-12-01T10:20:00Z", "success", path=camp),
                run(4, "2026-11-01T10:00:00Z", "2026-11-01T10:20:00Z", "success", path=vieja),
                run(5, "2026-12-01T12:00:00Z", "2026-12-01T12:20:00Z", "success", path=camp, event="push")]
        elegidos = mp.runs_de_00(runs)
        self.assertEqual([r["id"] for r in elegidos], [1, 2, 3])
        r = mp.calcular_00(elegidos, {"1": "murcia", "2": "murcia", "3": "huesca", "4": "soria"})
        por = {f["territorio"]: f for f in r["por_territorio"]}
        self.assertEqual(set(por), {"murcia", "huesca"})
        self.assertFalse(por["murcia"]["a_la_primera"])
        self.assertTrue(por["huesca"]["a_la_primera"])


class P00CampanaTitulosReales(unittest.TestCase):
    """Revisor de #1191: display_title reales de p00-campana.yml pasan por RUN_NAME, resolver_territorios y runs_de_00."""
    CAMP = ".github/workflows/p00-campana.yml"
    T = "P00 Campaña · campaña · {} · legislatura vigente · {}"

    def runs(self):
        t = self.T
        return [run(1, "2026-12-01T10:00:00Z", "2026-12-01T10:30:00Z", "success", path=self.CAMP,
                    titulo=t.format("nac43", "Comprobar y lanzar")),
                run(2, "2026-12-01T09:00:00Z", "2026-12-01T09:10:00Z", "success", path=self.CAMP,
                    titulo=t.format("nac43", "Solo comprobar")),
                run(3, "2026-12-01T08:00:00Z", "2026-12-01T08:10:00Z", "success", path=self.CAMP,
                    titulo="P00 Campaña · campaña · prueba de humo"),
                run(4, "2026-12-01T11:00:00Z", "2026-12-01T11:30:00Z", "failure", path=self.CAMP,
                    titulo=t.format("soria, huesca", "Comprobar y lanzar"))]

    def test_filtro_territorio_y_reparto(self):
        elegidos = mp.runs_de_00(self.runs())
        self.assertEqual([r["id"] for r in elegidos], [1, 4])
        terr = mp.resolver_territorios(None, elegidos, ({}, {}), {}, 0)
        self.assertEqual(terr, {"1": "nac43", "4": "huesca, soria"})
        por = {f["territorio"]: f for f in mp.calcular_00(elegidos, terr)["por_territorio"]}
        self.assertEqual(set(por), {"nac43", "huesca", "soria"})
        self.assertTrue(por["nac43"]["a_la_primera"])
        self.assertFalse(por["soria"]["con_exito"])
