"""T-86: legislatura vigente (71 territorios con fuente) y plan/lanzamiento del Gestor de Campañas.

VERSIÓN: 1.2.3 · FECHA: 2026-11-30
CAMBIOS 1.2.3: T-586, la vigente del Congreso es la elección del 29-11-2026; el plan del Gestor se prueba sobre la vigente
  de 2023 congelada (tests/fixtures/t568_2023), cuyos estados y runs son conocidos.
ANTERIOR: legacy/tests/test_legislatura_vigente_v1.2.2_20261130.py
CAMBIOS 1.2.1: T-215, títulos simulados de la 05 y la 06 con los nombres v5; un run en curso con el título viejo de la 00 cuenta.
CAMBIOS 1.2.0: T-105, relevo con «@auto» para los iniciados, ensemble tras publicar y formulario 2.0 (D-22).
CAMBIOS 1.1.0: T-102, los 49 gemelos Congreso 350 van aparte (ámbito congreso_350); siguen 71 de la legislatura.
CAMBIOS 1.2.2 (T-220): ids de territorio nuevos de la tabla maestra (aut01…nac52, D-61); el id viejo se lee vía ddd_core.territorio_ids.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "herramientas"))
import legislatura_vigente as lv  # noqa: E402

WF = ROOT / ".github/workflows/p00-campana.yml"  # T-591a-2: antes gestor-campanas.yml


class Configuracion(unittest.TestCase):
    def setUp(self):
        self.cfg = lv.load_config(ROOT)

    def test_coincide_con_las_fuentes(self):
        self.assertEqual((ROOT / lv.CONFIG).read_text(encoding="utf-8"), lv.dump_config(lv.build_config(ROOT)))
        for path, sha in self.cfg["fuentes"].items():
            self.assertEqual(lv._sha(ROOT / path), sha, path)

    def test_71_territorios_52_nacionales_19_autonomicas(self):
        rows = [r for r in self.cfg["territorios"] if r["ambito"] != lv.VARIANT]
        self.assertEqual(len(rows), 71)
        self.assertEqual(self.cfg["totales"][lv.VARIANT], 49)
        self.assertEqual(len({r["territory_id"] for r in rows}), 71)
        self.assertEqual(sum(r["ambito"] == "nacional" for r in rows), 52)
        self.assertEqual(sorted(r["codigo"] for r in rows if r["ambito"] == "autonómica"),
                         [f"{i:02d}" for i in range(1, 20)])

    def test_fechas_y_claves_de_los_ficheros_con_fuente(self):
        registry = yaml.safe_load((ROOT / lv.REGISTRY).read_text(encoding="utf-8"))["territories"]
        prep = {t["territory_id"]: t for t in
                yaml.safe_load((ROOT / lv.PREPARATION).read_text(encoding="utf-8"))["territories"]}
        for r in self.cfg["territorios"]:
            self.assertEqual(r["fecha"], str(registry[r["territory_id"]]["election_date"]), r["territory_id"])
            self.assertEqual(r["fecha"], str(prep[r["territory_id"]]["election_date"]), r["territory_id"])
            self.assertTrue(r["clave"].endswith(r["fecha"].replace("-", "")))
            self.assertNotEqual(r["fuente_resultados"], "sin fuente", r["territory_id"])
        nac = [r for r in self.cfg["territorios"] if r["ambito"] == "nacional"]
        self.assertEqual({r["fecha"] for r in nac}, {"2026-11-29"})  # T-586 (vía b)
        self.assertEqual(self.cfg["nacional"]["escanos_oficiales"]["boe"], "BOE-A-2023-18907")

    def test_selector_existe_en_el_00(self):
        wf = yaml.safe_load((ROOT / ".github/workflows/ejecucion-completa-proyecto.yml").read_text(encoding="utf-8"))
        options = set(wf.get(True, wf.get("on"))["workflow_dispatch"]["inputs"]["territory_id"]["options"])
        self.assertEqual([r["selector_00"] for r in self.cfg["territorios"] if r["selector_00"] not in options], [])


class Plan(unittest.TestCase):
    def setUp(self):
        # Vigente de 2023 congelada: los runs y publicaciones del repositorio son de esa elección.
        self.cfg = yaml.safe_load((ROOT / "tests/fixtures/t568_2023/legislatura_vigente.yaml").read_text(encoding="utf-8"))

    def plan(self, ambito="legislatura completa", tokens=(), forzar=False, running=None):
        return lv.build_plan(self.cfg, ambito, list(tokens), forzar, running or {}, ROOT, date(2026, 11, 7))

    def test_ambitos(self):
        self.assertEqual(self.plan()["count"], 71)
        self.assertEqual(self.plan("nacional")["count"], 52)
        self.assertEqual(self.plan("autonómicas")["count"], 19)
        self.assertEqual([r["territory_id"] for r in self.plan("comunidad", ["Aragón"])["territorios"]], ["aut02"])
        self.assertEqual([r["territory_id"] for r in self.plan("comunidad", ["2"])["territorios"]], ["aut02"])
        self.assertEqual([r["territory_id"] for r in self.plan("provincias", ["HU", "50", "Teruel"])["territorios"]],
                         ["nac22", "nac44", "nac50"])
        with self.assertRaises(lv.GestorError):
            self.plan("provincias")
        with self.assertRaises(lv.GestorError):
            self.plan("comunidad", ["Aragón", "Cantabria"])
        with self.assertRaises(lv.GestorError):
            self.plan("provincias", ["Aragón"])

    def test_acciones(self):
        rows = {r["territory_id"]: r for r in self.plan()["territorios"]}
        self.assertEqual(set(r["accion"] for r in rows.values()) - {"nada", "publicar", "reutilizar",
                                                                      "desde_el_principio"}, set())
        for r in rows.values():
            self.assertEqual(r["accion"] == "nada", r["estado"] == "PUBLICADO", r["territory_id"])
        self.assertEqual(rows["nac22"]["accion"], "nada")  # M08 publicado
        forced = self.plan("provincias", ["HU"], forzar=True)["territorios"][0]
        self.assertEqual(forced["accion"], "desde_el_principio")
        busy = self.plan("provincias", ["HU"], forzar=True, running={"Congreso Huesca": "9"})["territorios"][0]
        self.assertEqual((busy["accion"], busy["run_id"]), ("esperar", "9"))

    def test_estado_desde_manifiestos(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d = root / "territorios/x/evidencia/ejecuciones_completas"
            d.mkdir(parents=True)
            today = date(2026, 11, 7)
            self.assertEqual(lv.territory_state(root, "x", {}, today)["estado"], "SIN_PRODUCTO")
            (d / "1.json").write_text(json.dumps({"workflow_run_id": 1, "status": "FAILED",
                                                  "territorial_status": "CERTIFIED"}))
            self.assertEqual(lv.territory_state(root, "x", {}, today)["estado"], "TERRITORIAL_CERTIFICADO")
            (d / "2.json").write_text(json.dumps({"workflow_run_id": 2, "status": "SUCCESS",
                                                  "electoral_status": "COMPLETE", "generated_at": "2026-11-01T00:00:00Z"}))
            self.assertEqual(lv.territory_state(root, "x", {}, today), {"estado": "COMPLETO_SIN_PUBLICAR", "run_id": "2"})
            self.assertEqual(lv.territory_state(root, "x", {}, date(2026, 12, 1))["estado"], "COMPLETO_CADUCADO")
            viewer = {"products": [{"territory_id": "x", "kind": "canonical_m08", "run_id": "2"}]}
            self.assertEqual(lv.territory_state(root, "x", viewer, today)["estado"], "PUBLICADO")

    def test_markdown(self):
        md = lv.plan_markdown(self.plan("provincias", ["HU"]))
        self.assertIn("| 1 | ES-NAC-22-20230723 | Congreso Huesca | PUBLICADO |", md)


REGISTRO_VALIDO = {"status": "SUCCESS", "phases": [
    {"name": "02 · G", "validation_decision": "VALIDADO", "phase_decision": "PASS", "run_id": 1, "artifact": "a"},
    {"name": "04 · I", "validation_decision": "VALIDADO", "phase_decision": "PASS_WITH_EXCEPTIONS", "run_id": 1, "artifact": "b"}]}


class Lanzar(unittest.TestCase):
    """Simula GitHub: cada dispatch de 00 crea un run que termina en el siguiente sondeo."""

    def setUp(self):
        self.runs = {lv.WF_00: [], lv.WF_05: []}
        self.dispatched = []
        self.n = 100
        self.clock = 0.0
        self.registro = lambda tid, run: REGISTRO_VALIDO  # T-372: registro de la 00 en main (por defecto ya está y es válido)

    def fake_dispatch(self, wf, inputs):
        self.dispatched.append((wf, dict(inputs)))
        if wf == "gestor-campanas.yml":  # T-591a-2: retirado; ningún camino puede lanzarlo
            raise AssertionError("dispatch al Gestor retirado")
        self.n += 1
        title = (f"{lv.TITLE_00} · {inputs['territory_id']} · {inputs['execution_mode']}" if wf == lv.WF_00
                 else "P40 Publicación")
        self.runs[wf].append({"id": self.n, "display_title": title, "status": "queued", "conclusion": None,
                              "created_at": "2026-11-07T10:00:%02dZ" % (self.n % 60)})

    def fake_list(self, wf, since="", status=""):
        for r in self.runs[wf]:  # avanza un paso cada vez que se consulta
            if r["status"] == "queued":
                r["status"] = "in_progress"
            elif r["status"] == "in_progress":
                r["status"], r["conclusion"] = "completed", self.conclusion(r)
        return [dict(r) for r in self.runs[wf]]

    def conclusion(self, run):
        return "failure" if "Fallo" in run["display_title"] else "success"

    def campaign(self, rows, **kw):
        plan = {"territorios": rows}
        with mock.patch.object(lv, "dispatch", self.fake_dispatch), \
                mock.patch.object(lv, "list_runs", self.fake_list), \
                mock.patch.object(lv, "registro_00", lambda tid, run: self.registro(tid, run)), \
                mock.patch.object(lv, "_now", lambda: "2026-11-07T09:00:00Z"), \
                mock.patch.object(lv.time, "sleep", lambda s: setattr(self, "clock", self.clock + s)), \
                mock.patch.object(lv.time, "time", lambda: self.clock):
            return lv.run_campaign(plan, "Canónico", kw.get("max_parallel", 2), kw.get("test_first", True),
                                   kw.get("deadline", 10 ** 9), {"estrategia": "Canónico"}, log=lambda *_: None)

    @staticmethod
    def row(name, accion="reutilizar", run_id=""):
        return {"territory_id": name.lower(), "selector_00": name, "accion": accion, "run_id": run_id}

    def test_running_00_acepta_titulo_viejo_y_p00(self):  # T-215
        runs = [{"id": 7, "display_title": "P00 Campaña · cantabria · Reutilizar"},  # t220: no es id (título histórico)
                {"id": 8, "display_title": "00 Ejecución Completa del Proyecto · ceuta · Reutilizar"},  # t220: no es id (título histórico)
                {"id": 9, "display_title": "P00 Campaña"}]
        with mock.patch.object(lv, "list_runs", side_effect=lambda wf, status="": runs if status == "queued" else []):
            self.assertEqual(lv.running_00(), {"cantabria": "7", "ceuta": "8"})  # t220: no es id (selector de títulos históricos)

    def test_esperar_sigue_una_00_en_curso_con_titulo_viejo(self):  # T-215: cruce del corte
        self.runs[lv.WF_00].append({"id": 5, "display_title": "00 Ejecución Completa del Proyecto · A · Reutilizar",
                                    "status": "in_progress", "conclusion": None, "created_at": "2026-11-07T08:00:00Z"})
        report = self.campaign([{**self.row("A", "esperar", "5"), "publicar": False}], test_first=False, deadline=10 ** 5)
        self.assertTrue(report[0]["resultado"].startswith("OK"), report)
        self.assertEqual([d for d in self.dispatched if d[0] == lv.WF_00], [])

    def test_prueba_primero_y_salta_publicados(self):
        rows = [self.row("A"), self.row("B", "desde_el_principio"), self.row("C", "nada"), self.row("D", "publicar", "77")]
        report = self.campaign(rows)
        self.assertEqual([r["territory_id"] for r in report], ["a", "b", "d"])
        self.assertTrue(all(r["resultado"].startswith("OK") for r in report), report)
        first = self.dispatched[0]
        self.assertEqual((first[0], first[1]["territory_id"]), (lv.WF_00, "A"))
        self.assertTrue(first[1]["publish_result"] and first[1]["lanzado_por_eleccion"])
        self.assertEqual(first[1]["publication_mode"], "electoral")
        self.assertEqual(lv.WF_05, "p40-publicacion.yml")  # T-372: P40 toma del registro la última 00 válida del territorio
        p40 = [d[1] for d in self.dispatched if d[0] == lv.WF_05]
        self.assertTrue(p40 and all(i == {"que_publicar": "Territorios", "territorios": i["territorios"], "simular": False} for i in p40), p40)
        self.assertNotIn("c", [i["territorios"] for i in p40])
        self.assertNotIn("C", [d[1].get("territory_id") for d in self.dispatched])

    def test_p40_espera_al_registro_de_su_00_y_falla_cerrado(self):  # T-372: P40 elige la última 00 del registro de main
        rows = [self.row("D", "publicar", "77")]
        self.registro = lambda tid, run: None  # el registro de la 00 nunca llega a main
        report = self.campaign(rows, test_first=False)
        self.assertNotIn(lv.WF_05, [d[0] for d in self.dispatched])  # no se lanza P40: publicaría una 00 anterior
        self.assertTrue(report[0]["resultado"].startswith("FALLO P40 sin lanzar"), report)

    def test_p40_no_se_lanza_si_la_00_no_tiene_la_04_en_verde(self):
        rows = [self.row("D", "publicar", "77")]
        malo = {"status": "SUCCESS", "phases": [REGISTRO_VALIDO["phases"][0],
                                                {"name": "04 · I", "validation_decision": "BLOQUEADO", "run_id": 1, "artifact": None}]}
        self.registro = lambda tid, run: malo
        report = self.campaign(rows, test_first=False)
        self.assertNotIn(lv.WF_05, [d[0] for d in self.dispatched])
        self.assertIn("no está completa con la 04 en verde", report[0]["resultado"])

    def test_registro_ausente_de_un_territorio_no_bloquea_a_los_demas(self):
        rows = [self.row("D", "publicar", "77"), self.row("E", "publicar", "78")]
        self.registro = lambda tid, run: None if tid == "d" else REGISTRO_VALIDO  # el de D nunca llega; el de E sí
        report = {r["territory_id"]: r["resultado"] for r in self.campaign(rows, test_first=False)}
        self.assertTrue(report["e"].startswith("OK"), report)
        self.assertTrue(report["d"].startswith("FALLO P40 sin lanzar"), report)
        self.assertEqual([i["territorios"] for d, i in self.dispatched if d == lv.WF_05], ["e"])

    def test_error_de_gh_o_json_corrupto_termina_solo_ese_territorio(self):
        rows = [self.row("D", "publicar", "77"), self.row("E", "publicar", "78")]

        def registro(tid, run):
            if tid == "d":
                raise lv.GestorError("registro de la 00 77 con JSON inválido: x")
            return REGISTRO_VALIDO
        self.registro = registro
        report = {r["territory_id"]: r["resultado"] for r in self.campaign(rows, test_first=False)}
        self.assertTrue(report["e"].startswith("OK"), report)
        self.assertIn("JSON inválido", report["d"])

    def test_registro_00_reintenta_5xx_y_404_es_aun_no(self):
        resp = [mock.Mock(returncode=1, stdout="", stderr="HTTP 502"), mock.Mock(returncode=1, stdout="", stderr="HTTP 503"),
                mock.Mock(returncode=0, stdout='{"status": "SUCCESS"}', stderr="")]
        with mock.patch.dict(lv.os.environ, {"GITHUB_REPOSITORY": "o/r"}), mock.patch.object(lv.subprocess, "run", side_effect=resp) as run, \
                mock.patch.object(lv.time, "sleep"):
            self.assertEqual(lv.registro_00("d", "77"), {"status": "SUCCESS"})
            self.assertEqual(run.call_count, 3)
        with mock.patch.dict(lv.os.environ, {"GITHUB_REPOSITORY": "o/r"}), \
                mock.patch.object(lv.subprocess, "run", return_value=mock.Mock(returncode=1, stdout="", stderr="HTTP 404: Not Found")) as run:
            self.assertIsNone(lv.registro_00("d", "77"))
            self.assertEqual(run.call_count, 1)
        with mock.patch.dict(lv.os.environ, {"GITHUB_REPOSITORY": "o/r"}), mock.patch.object(lv.time, "sleep"), \
                mock.patch.object(lv.subprocess, "run", return_value=mock.Mock(returncode=1, stdout="", stderr="HTTP 500")) as run:
            with self.assertRaises(lv.GestorError):
                lv.registro_00("d", "77")
            self.assertEqual(run.call_count, 5)
        with mock.patch.dict(lv.os.environ, {"GITHUB_REPOSITORY": "o/r"}), \
                mock.patch.object(lv.subprocess, "run", return_value=mock.Mock(returncode=0, stdout="{no json", stderr="")):
            with self.assertRaisesRegex(lv.GestorError, "JSON inválido"):
                lv.registro_00("d", "77")

    def test_registro_valido_exige_success_y_las_dos_puertas(self):
        self.assertTrue(lv.registro_valido(REGISTRO_VALIDO))
        self.assertFalse(lv.registro_valido({**REGISTRO_VALIDO, "status": "FAILED"}))
        self.assertFalse(lv.registro_valido({"status": "SUCCESS", "phases": REGISTRO_VALIDO["phases"][1:]}))  # sin 02

    def test_prueba_fallida_detiene_la_campana(self):
        report = self.campaign([self.row("Fallo"), self.row("B")])
        self.assertTrue(report[0]["resultado"].startswith("FALLO"))
        self.assertEqual(report[1]["resultado"], "NO_INICIADO")
        self.assertEqual(len(self.dispatched), 1)

    def test_hija_fallida_del_bot_no_hunde_la_00_propia(self):
        """T-130 (run 42637133308): la 00 de prueba pasa; su hija «Reutilizar» del bot falla y no cuenta sin publicar."""
        def hija(*_):
            self.runs[lv.WF_00].append({"id": 999, "display_title": f"{lv.TITLE_00} · A · Reutilizar progreso existente Fallo",
                                        "status": "queued", "conclusion": None, "created_at": "2026-11-07T10:05:00Z"})
        rows = [{**self.row("A"), "publicar": False}]
        orig = self.fake_dispatch
        def d(wf, inputs):
            orig(wf, inputs)
            if wf == lv.WF_00:
                hija()
        self.fake_dispatch = d
        report = self.campaign(rows, test_first=False)
        self.assertTrue(report[0]["resultado"].startswith("OK 00 101"), report)

    def test_relevo_al_limite(self):
        # T-591a-2: sin Gestor no hay relevo `continuar`. Al límite no se lanza nada más (solo la 00 de la prueba, ya
        # iniciada) y los dos territorios sin terminar salen FALLO_SIN_RELEVO, con salida 1.
        report = self.campaign([self.row("A"), self.row("B")], deadline=0)
        self.assertFalse(hasattr(lv, "WF_GESTOR"))
        self.assertTrue(all(wf == lv.WF_00 for wf, _ in self.dispatched), self.dispatched)
        self.assertEqual(len(self.dispatched), 1)  # A (prueba) ya iniciada; B nunca
        self.assertEqual([r["resultado"].split(" ")[0] for r in report], ["FALLO_SIN_RELEVO", "FALLO_SIN_RELEVO"])
        self.assertEqual(len(report), 2)
        self.assertEqual(lv.exit_code(report), 1)


    def test_sin_ensemble_tras_publicar(self):  # T-377 (D-138): el Gestor ya no lanza la 06, aunque la fila traiga «ensemble»
        rows = [{**self.row("A", "desde_el_principio"), "publicar": False, "ensemble": "a"},
                {**self.row("B", "nada"), "publicar": True, "ensemble": "b"}]
        report = self.campaign(rows, test_first=False)
        self.assertEqual([r["territory_id"] for r in report], ["a"])  # «nada» ya no se lanza por el ensemble
        self.assertTrue(report[0]["resultado"].startswith("OK") and "06" not in report[0]["resultado"], report)
        self.assertEqual({d[0] for d in self.dispatched}, {lv.WF_00})
        a00 = [d[1] for d in self.dispatched if d[0] == lv.WF_00]
        self.assertEqual([(d["territory_id"], d["publish_result"]) for d in a00], [("A", False)])
        self.assertFalse(hasattr(lv, "WF_06"))

    def test_aprovechar_fuentes(self):
        self.campaign([self.row("A", "aprovechar_fuentes")])
        self.assertEqual(self.dispatched[0][1]["execution_mode"], "Generar desde fuente territorial acreditada")


class Workflow(unittest.TestCase):
    # T-591a-2: el Gestor (gestor-campanas.yml) se retira. Lo que sigue existiendo se comprueba contra la P00 nueva
    # (p00-campana.yml): el plan en seco por defecto («Solo comprobar», antes `solo_plan=true`) y la prueba en cada PR.
    # Se retiran, por función retirada sin uso en 30 días: el orden del formulario del Gestor (el de la P00 lo fija
    # test_t379_3_p00_yaml), `modo=gestor` y el job `preparar` del modo matriz, y el entorno `produccion` (sin efecto, D-127).
    def test_plan_en_seco_por_defecto_y_prueba_en_pr(self):
        data = yaml.safe_load(WF.read_text(encoding="utf-8"))
        disparos = data.get(True, data.get("on"))
        self.assertEqual(disparos["workflow_dispatch"]["inputs"]["modo"]["default"], "Solo comprobar")
        self.assertIn("pull_request", disparos)

    def test_generar_comprobar_coincide_con_sus_fuentes(self):
        # Antes lo ejecutaba el job «legislatura» del Gestor en cada campaña y en cada PR; ahora, la suite.
        r = subprocess.run([sys.executable, "herramientas/legislatura_vigente.py", "generar", "--comprobar"], cwd=ROOT,
                           capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("coincide con sus fuentes", r.stdout)

if __name__ == "__main__":
    unittest.main()
