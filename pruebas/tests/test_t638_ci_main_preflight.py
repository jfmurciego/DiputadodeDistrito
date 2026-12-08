"""T-638 — el preflight de «P00 Campaña» consulta la batería de main antes de lanzar.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.1 · FECHA: 2026-12-02 · ESTADO: candidato
CAMBIOS: 1.0.1 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t638_ci_main_preflight_v1.0.0_20261207.py
ANTERIOR (1.0.0): ninguna (fichero nuevo)
QUÉ PRUEBA (lógica real de `motor/herramientas/campana_estado.py` 1.4.0 y los pasos reales de `p00-campana.yml` 1.4.0):
  `pruebas` de «P90 Automático» sobre main en ROJO → la campaña se para (CI_MAIN_ROJO, rc 3); en VERDE → sigue; EN CURSO →
  espera y después decide (verde → sigue, rojo → se para, sigue en curso al agotar el tope → CI_MAIN_EN_CURSO, rc 3).
  Un push de robot (suite saltada) no tapa un rojo anterior; un run cancelado no es evidencia; sin lectura solo avisa (T-246).
  La API de GitHub se sustituye por un `gh` falso con los JSON de runs y jobs (la forma de la API real); el resto es el código real.
"""
from __future__ import annotations

import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))

import campana_estado as ce  # noqa: E402

P00 = ROOT / ".github/workflows/p00-campana.yml"
SHA = "c" * 40


def job(nombre, estado="completed", conclusion="success"):
    return {"name": nombre, "status": estado, "conclusion": conclusion}


def run(id_, minuto, status="completed", conclusion="success", event="push", rama="main"):
    return {"id": id_, "event": event, "head_branch": rama, "head_sha": f"{id_:040x}"[-40:], "status": status,
            "conclusion": conclusion, "created_at": f"2026-12-02T01:{minuto:02d}:00Z"}


def jobs_codigo(pruebas="success", suite="success"):
    """Run de un commit de código: la batería se ejecutó (suite y web saltado por no ser PR)."""
    return [job("cambios"), job("suite (1)", conclusion=suite), job("suite (2)", conclusion=suite),
            job("web", conclusion="skipped"), job("pruebas", conclusion=pruebas)]


def jobs_robot():
    """Push de robot: pasa el guardián; la suite se salta y `pruebas` sale en success."""
    return [job("cambios"), job("guardian"), job("suite (1)", conclusion="skipped"), job("suite (2)", conclusion="skipped"),
            job("web", conclusion="skipped"), job("pruebas", conclusion="success")]


def estado(runs, jobs):
    return ce.estado_pruebas_main(runs, lambda i: jobs[i])


class ClasificaLaBateriaDeMain(unittest.TestCase):
    def test_rojo(self):
        e = estado([run(1, 5, conclusion="failure")], {1: jobs_codigo(pruebas="failure", suite="failure")})
        self.assertEqual(e["estado"], "rojo")
        self.assertEqual(e["run"], 1)
        rc, msg = ce.decidir_ci_main({**e, "agotado": False})
        self.assertEqual(rc, ce.RC_NO_LANZABLE)
        self.assertIn("CI_MAIN_ROJO", msg)

    def test_verde(self):
        e = estado([run(1, 5)], {1: jobs_codigo()})
        self.assertEqual(e["estado"], "verde")
        self.assertEqual(ce.decidir_ci_main(e)[0], 0)

    def test_en_curso(self):
        r = run(1, 5, status="in_progress", conclusion=None)
        e = estado([r], {1: [job("cambios"), job("suite (1)", "in_progress", None), job("pruebas", "queued", None)]})
        self.assertEqual(e["estado"], "en_curso")

    def test_en_curso_sin_jobs_aun(self):
        e = estado([run(1, 5, status="queued", conclusion=None)], {1: []})
        self.assertEqual(e["estado"], "en_curso")

    def test_pruebas_ya_en_rojo_aunque_el_run_siga(self):
        r = run(1, 5, status="in_progress", conclusion=None)
        e = estado([r], {1: jobs_codigo(pruebas="failure", suite="failure") + [job("metricas", "in_progress", None)]})
        self.assertEqual(e["estado"], "rojo")

    def test_un_push_de_robot_no_tapa_un_rojo_anterior(self):
        runs = [run(3, 9), run(2, 7), run(1, 5, conclusion="failure")]
        e = estado(runs, {3: jobs_robot(), 2: jobs_robot(), 1: jobs_codigo(pruebas="failure", suite="failure")})
        self.assertEqual((e["estado"], e["run"]), ("rojo", 1))

    def test_un_push_de_robot_no_tapa_un_verde_ni_se_espera(self):
        # el robot más nuevo sigue en curso, pero `cambios` ya dijo que no hay batería: no hay nada que esperar
        r_robot = run(3, 9, status="in_progress", conclusion=None)
        jr = [job("cambios"), job("guardian", "in_progress", None), job("suite (1)", conclusion="skipped"),
              job("web", conclusion="skipped"), job("pruebas", "queued", None)]
        e = estado([r_robot, run(1, 5)], {3: jr, 1: jobs_codigo()})
        self.assertEqual((e["estado"], e["run"]), ("verde", 1))

    def test_un_verde_mas_nuevo_gana_a_un_rojo_viejo(self):
        runs = [run(2, 9), run(1, 5, conclusion="failure")]
        e = estado(runs, {2: jobs_codigo(), 1: jobs_codigo(pruebas="failure", suite="failure")})
        self.assertEqual((e["estado"], e["run"]), ("verde", 2))

    def test_run_cancelado_con_bateria_no_es_evidencia(self):
        e = estado([run(2, 9, conclusion="cancelled"), run(1, 5)],
                   {2: jobs_codigo(pruebas="cancelled", suite="cancelled"), 1: jobs_codigo()})
        self.assertEqual(e["estado"], "sin_evidencia")
        self.assertEqual(ce.decidir_ci_main(e)[0], 0)  # solo bloquea la evidencia positiva

    def test_run_cancelado_de_robot_se_salta(self):
        e = estado([run(2, 9, conclusion="cancelled"), run(1, 5)], {2: [job("cambios"), job("suite (1)", conclusion="skipped")],
                                                                    1: jobs_codigo()})
        self.assertEqual((e["estado"], e["run"]), ("verde", 1))

    def test_solo_cuentan_push_y_nocturna_de_main(self):
        runs = [run(4, 9, event="workflow_run", conclusion="failure"), run(3, 8, event="pull_request", conclusion="failure"),
                run(2, 7, rama="otra", conclusion="failure"), run(1, 5, event="schedule")]
        jobs = {i: jobs_codigo(pruebas="failure", suite="failure") for i in (2, 3, 4)}
        jobs[1] = jobs_codigo()
        e = estado(runs, jobs)
        self.assertEqual((e["estado"], e["run"]), ("verde", 1))

    def test_sin_runs_o_solo_robots_no_hay_evidencia(self):
        self.assertEqual(estado([], {})["estado"], "sin_evidencia")
        self.assertEqual(estado([run(1, 5)], {1: jobs_robot()})["estado"], "sin_evidencia")

    def test_entrada_corrupta_falla_cerrado(self):
        with self.assertRaises(ce.EstadoError):
            ce.estado_pruebas_main(["no es un run"], lambda i: [])


class Espera(unittest.TestCase):
    """«En curso → espera y luego decide», con reloj y sueño simulados (sin dormir de verdad)."""

    def reloj(self):
        t = {"ahora": 0.0}
        return t, (lambda: t["ahora"]), (lambda s: t.__setitem__("ahora", t["ahora"] + s))

    def lector(self, secuencia):
        it = iter(secuencia)
        llamadas = []

        def leer():
            llamadas.append(1)
            e = next(it)
            return {"estado": e, "run": 7, "sha": SHA, "motivo": e}
        return leer, llamadas

    def test_en_curso_y_despues_verde_sigue(self):
        _, reloj, dormir = self.reloj()
        leer, n = self.lector(["en_curso", "en_curso", "verde"])
        e = ce.esperar_pruebas_main(leer, dormir, reloj, tope_s=900, intervalo_s=30)
        self.assertEqual((e["estado"], e["agotado"], len(n)), ("verde", False, 3))
        self.assertEqual(ce.decidir_ci_main(e)[0], 0)

    def test_en_curso_y_despues_rojo_para(self):
        _, reloj, dormir = self.reloj()
        leer, _ = self.lector(["en_curso", "rojo"])
        e = ce.esperar_pruebas_main(leer, dormir, reloj, tope_s=900, intervalo_s=30)
        rc, msg = ce.decidir_ci_main(e)
        self.assertEqual((e["estado"], rc), ("rojo", ce.RC_NO_LANZABLE))
        self.assertIn("CI_MAIN_ROJO", msg)

    def test_en_curso_al_agotar_el_tope_para(self):
        t, reloj, dormir = self.reloj()
        leer, n = self.lector(["en_curso"] * 100)
        e = ce.esperar_pruebas_main(leer, dormir, reloj, tope_s=300, intervalo_s=30)
        self.assertTrue(e["agotado"])
        self.assertLessEqual(t["ahora"], 300)  # nunca espera más que el tope
        self.assertGreater(len(n), 5)
        rc, msg = ce.decidir_ci_main(e)
        self.assertEqual(rc, ce.RC_NO_LANZABLE)
        self.assertIn("CI_MAIN_EN_CURSO", msg)

    def test_verde_a_la_primera_no_espera(self):
        t, reloj, dormir = self.reloj()
        leer, n = self.lector(["verde"])
        ce.esperar_pruebas_main(leer, dormir, reloj, tope_s=900, intervalo_s=30)
        self.assertEqual((t["ahora"], len(n)), (0.0, 1))


class LeeLaApi(unittest.TestCase):
    """`leer_pruebas_main` pide el workflow correcto (P90 Automático, rama main) y los jobs de cada run."""

    def test_rutas_y_lectura(self):
        pedidas = []
        runs = {"workflow_runs": [run(1, 5)]}

        def gh(ruta):
            pedidas.append(ruta)
            return runs if "/workflows/" in ruta else {"jobs": jobs_codigo()}
        e = ce.leer_pruebas_main("o/r", gh)
        self.assertEqual(e["estado"], "verde")
        self.assertEqual(pedidas[0], "repos/o/r/actions/workflows/p90-automatico.yml/runs?branch=main&per_page=30")
        self.assertEqual(pedidas[1], "repos/o/r/actions/runs/1/jobs?per_page=100")

    def test_respuesta_sin_la_clave_esperada_es_lectura_fallida(self):
        with self.assertRaises(ce.LecturaCI):
            ce.leer_pruebas_main("o/r", lambda ruta: {"message": "Resource not accessible by integration"})


def escribir_gh_falso(directorio: Path) -> Path:
    """`gh` falso: sirve runs_<n>.json y jobs_<id>_<n>.json de FAKE_GH_DIR (lectura n-ésima; la última se repite)."""
    bin_ = directorio / "bin"
    bin_.mkdir()
    gh = bin_ / "gh"
    gh.write_text('''#!/usr/bin/env python3
import json, os, re, sys
d = os.environ["FAKE_GH_DIR"]
ruta = sys.argv[2]
if os.path.exists(os.path.join(d, "falla")):
    print("gh: HTTP 403: Resource not accessible by integration", file=sys.stderr); sys.exit(1)
if "head_sha=" in ruta:
    print(json.dumps({"workflow_runs": []})); sys.exit(0)
m = re.search(r"/actions/runs/(\\d+)/jobs", ruta)
if m:
    i = m.group(1)
    cont = os.path.join(d, f"nj_{i}")
    n = int(open(cont).read()) + 1 if os.path.exists(cont) else 1
    open(cont, "w").write(str(n))
    nombres = sorted(f for f in os.listdir(d) if f.startswith(f"jobs_{i}_"))
    print(open(os.path.join(d, nombres[min(n, len(nombres)) - 1])).read()); sys.exit(0)
if "/workflows/p90-automatico.yml/runs" in ruta and "branch=main" in ruta:
    cont = os.path.join(d, "n")
    n = int(open(cont).read()) + 1 if os.path.exists(cont) else 1
    open(cont, "w").write(str(n))
    nombres = sorted(f for f in os.listdir(d) if f.startswith("runs_"))
    print(open(os.path.join(d, nombres[min(n, len(nombres)) - 1])).read()); sys.exit(0)
print(f"ruta no prevista: {ruta}", file=sys.stderr); sys.exit(1)
''', encoding="utf-8")
    gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    return bin_


def sembrar(d: Path, lecturas: list[list[dict]], jobs: dict[int, list[dict] | list[list[dict]]], en_secuencia: bool = False):
    """`lecturas`: la lista de runs de cada consulta; `jobs[id]`: los jobs (o, con `en_secuencia`, los de cada consulta)."""
    for i, rs in enumerate(lecturas, 1):
        (d / f"runs_{i}.json").write_text(json.dumps({"workflow_runs": rs}), encoding="utf-8")
    for i, js in jobs.items():
        for k, j in enumerate(js if en_secuencia else [js], 1):
            (d / f"jobs_{i}_{k}.json").write_text(json.dumps({"jobs": j}), encoding="utf-8")


class Entorno(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.dir = Path(self._td.name)
        self.api = self.dir / "api"
        self.api.mkdir()
        self.bin = escribir_gh_falso(self.dir)
        self.trabajo = self.dir / "trabajo"
        self.trabajo.mkdir()
        (self.trabajo / "motor").mkdir()
        (self.trabajo / "motor/herramientas").symlink_to(ROOT / "motor/herramientas")
        self.env = {**os.environ, "PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}", "FAKE_GH_DIR": str(self.api),
                    "GITHUB_REPOSITORY": "o/r", "GITHUB_SHA": SHA, "GH_TOKEN": "x"}


class CliReal(Entorno):
    """`campana_estado.py ci-main` como proceso, con el `gh` falso: código de salida y mensajes reales."""

    def cli(self, *extra):
        return subprocess.run([sys.executable, str(ROOT / "motor/herramientas/campana_estado.py"), "ci-main", "--repo", "o/r",
                               "--intervalo", "1", *extra], capture_output=True, text=True, env=self.env, cwd=self.trabajo)

    def test_rojo_para_con_rc_3(self):
        sembrar(self.api, [[run(1, 5, conclusion="failure")]], {1: jobs_codigo(pruebas="failure", suite="failure")})
        r = self.cli("--tope", "5", "--salida", str(self.dir / "s.json"))
        self.assertEqual(r.returncode, ce.RC_NO_LANZABLE, r.stderr)
        self.assertIn("CI_MAIN_ROJO", r.stderr)
        self.assertEqual(json.loads((self.dir / "s.json").read_text())["estado"], "rojo")

    def test_verde_sigue(self):
        sembrar(self.api, [[run(1, 5)]], {1: jobs_codigo()})
        r = self.cli("--tope", "5")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("en verde", r.stdout)

    def test_en_curso_espera_y_despues_verde_sigue(self):
        en_curso = [job("cambios"), job("suite (1)", "in_progress", None), job("pruebas", "queued", None)]
        sembrar(self.api, [[run(1, 5, status="in_progress", conclusion=None)]], {1: [en_curso, en_curso, jobs_codigo()]},
                en_secuencia=True)
        r = self.cli("--tope", "20")  # las dos primeras lecturas están en curso; a la tercera `pruebas` ya está en success
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("en verde", r.stdout)
        self.assertEqual((self.api / "nj_1").read_text(), "3")

    def test_en_curso_y_despues_rojo_para(self):
        en_curso = [job("cambios"), job("suite (1)", "in_progress", None), job("pruebas", "queued", None)]
        rojo = jobs_codigo(pruebas="failure", suite="failure")
        sembrar(self.api, [[run(1, 5, status="in_progress", conclusion=None)]], {1: [en_curso, rojo]}, en_secuencia=True)
        r = self.cli("--tope", "20")
        self.assertEqual(r.returncode, ce.RC_NO_LANZABLE, r.stderr)
        self.assertIn("CI_MAIN_ROJO", r.stderr)

    def test_en_curso_que_no_termina_para_con_rc_3(self):
        sembrar(self.api, [[run(1, 5, status="in_progress", conclusion=None)]],
                {1: [job("cambios"), job("suite (1)", "in_progress", None), job("pruebas", "queued", None)]})
        r = self.cli("--tope", "2")
        self.assertEqual(r.returncode, ce.RC_NO_LANZABLE, r.stderr)
        self.assertIn("CI_MAIN_EN_CURSO", r.stderr)

    def test_sin_lectura_solo_avisa(self):
        (self.api / "falla").write_text("1")
        r = self.cli("--tope", "5")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("::warning::CI_MAIN_SIN_LECTURA", r.stdout)


def paso(job_id: str, nombre: str) -> dict:
    d = yaml.safe_load(P00.read_text(encoding="utf-8"))
    for p in d["jobs"][job_id]["steps"]:
        if p.get("name") == nombre:
            return p
    raise AssertionError(f"no existe el paso {nombre!r}")


class PasosRealesDelWorkflow(Entorno):
    """Los bloques `run:` reales de p00-campana.yml, bajo `bash -eo pipefail` como en Actions."""

    def ejecutar(self, texto, **extra_env):
        return subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", texto], capture_output=True, text=True,
                              env={**self.env, **extra_env}, cwd=self.trabajo)

    def test_rojo_para_el_paso_y_deja_el_json(self):
        sembrar(self.api, [[run(1, 5, conclusion="failure")]], {1: jobs_codigo(pruebas="failure", suite="failure")})
        r = self.ejecutar(paso("comprobar", "CI de main (T-638)")["run"])
        self.assertEqual(r.returncode, ce.RC_NO_LANZABLE, r.stderr)
        self.assertIn("CI_MAIN_ROJO", r.stderr)
        self.assertEqual(json.loads((self.trabajo / ".ddd-p00/ci_main.json").read_text())["estado"], "rojo")

    def test_verde_sigue(self):
        sembrar(self.api, [[run(1, 5)]], {1: jobs_codigo()})
        r = self.ejecutar(paso("comprobar", "CI de main (T-638)")["run"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads((self.trabajo / ".ddd-p00/ci_main.json").read_text())["estado"], "verde")

    def test_en_curso_agotado_para_el_paso(self):
        sembrar(self.api, [[run(1, 5, status="in_progress", conclusion=None)]],
                {1: [job("cambios"), job("suite (1)", "in_progress", None), job("pruebas", "queued", None)]})
        texto = paso("comprobar", "CI de main (T-638)")["run"]
        self.assertIn("--tope 900 --intervalo 30", texto)
        r = self.ejecutar(texto.replace("--tope 900 --intervalo 30", "--tope 2 --intervalo 1"))  # solo acorta la espera
        self.assertEqual(r.returncode, ce.RC_NO_LANZABLE, r.stderr)
        self.assertIn("CI_MAIN_EN_CURSO", r.stderr)

    def test_hechos_toma_el_veredicto_de_main(self):
        (self.trabajo / ".ddd-p00").mkdir()
        (self.trabajo / ".ddd-p00/ci_main.json").write_text(json.dumps({"estado": "rojo"}), encoding="utf-8")
        sembrar(self.api, [[]], {})
        env = {"R2_BUCKET": "", "R2_ACCOUNT_ID": ""}
        # el sha de la versión tiene un P90 en success, pero main está en rojo: manda main
        r = self.ejecutar(paso("comprobar", "Hechos de campaña (CI de esta versión, R2, gasto semanal)")["run"], **env)
        self.assertEqual(r.returncode, 0, r.stderr)
        hechos = json.loads((self.trabajo / ".ddd-p00/hechos.json").read_text())
        self.assertIs(hechos["campana"]["ci_verde"], False)
        self.assertFalse(ce.comprobar("nac22", "vigente", hechos)["lanzable"])

    def test_hechos_sin_ci_main_sigue_como_antes(self):
        sembrar(self.api, [[]], {})
        r = self.ejecutar(paso("comprobar", "Hechos de campaña (CI de esta versión, R2, gasto semanal)")["run"],
                          R2_BUCKET="", R2_ACCOUNT_ID="")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIsNone(json.loads((self.trabajo / ".ddd-p00/hechos.json").read_text())["campana"]["ci_verde"])


class EstructuraDelWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.wf = yaml.safe_load(P00.read_text(encoding="utf-8"))
        cls.job = cls.wf["jobs"]["comprobar"]

    def test_el_paso_esta_antes_de_los_hechos_y_del_semaforo(self):
        nombres = [p.get("name") or p.get("id") for p in self.job["steps"]]
        i = nombres.index("CI de main (T-638)")
        self.assertLess(i, nombres.index("Hechos de campaña (CI de esta versión, R2, gasto semanal)"))
        self.assertLess(i, [k for k, p in enumerate(self.job["steps"]) if p.get("id") == "semaforo"][0])

    def test_lee_actions_y_solo_en_la_campana_real_desde_main(self):
        self.assertEqual(self.job["permissions"].get("actions"), "read")
        cond = paso("comprobar", "CI de main (T-638)")["if"]
        self.assertIn("github.event_name != 'pull_request'", cond)  # la prueba de humo no consulta nada
        self.assertIn("refs/heads/main", cond)

    def test_vale_para_solo_comprobar_y_comprobar_y_lanzar(self):
        # el modo no entra en la condición: el paso corre igual con los dos (la campaña no se lanza si falla)
        self.assertNotIn("modo", paso("comprobar", "CI de main (T-638)")["if"])

    def test_el_tope_del_job_cubre_la_espera(self):
        self.assertGreaterEqual(self.job["timeout-minutes"], 25)  # 15 min de espera + semáforo y R2

    def test_la_prueba_de_humo_sigue_igual(self):
        sintetico = paso("comprobar", "Hechos sintéticos (prueba de humo)")
        self.assertEqual(sintetico["if"], "${{ github.event_name == 'pull_request' }}")
        self.assertIn('"ci_verde": true', sintetico["run"])
        semaforo = next(p for p in self.job["steps"] if p.get("id") == "semaforo")
        self.assertIn("""jq -e '.lanzable and .lanzados == ["nac22"]'""", semaforo["run"])


if __name__ == "__main__":
    unittest.main()
