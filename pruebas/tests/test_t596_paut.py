"""T-596 (D-239), PR 1 de 2: «PAUT Automáticos» junta P90, la fusión automática y el revisor de PR en `p90-automatico.yml`.

Criterios del plan: los checks obligatorios conservan el nombre (`veredicto` del ruleset; `pruebas`, `guardian`, `suite`); el
cierre de campañas sigue escuchando a «P00 Campaña» por nombre; la fusión decide igual que `auto-merge.yml` 1.3.5 (mismo
guion desde la consulta de PR) pero la pide un `repository_dispatch` (un workflow no puede escucharse con `workflow_run`).
Los dos `run:` nuevos se ejecutan aquí bajo `bash -eo pipefail` con `gh`, `curl` y `openssl` simulados.
"""
import json
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WF = ROOT / ".github" / "workflows"
LEG = ROOT / "archivo/legacy" / "workflows"  # T-596 PR 2: últimas versiones de los dos retirados
REPO = "jfmurciego/DiputadodeDistrito"
SHA = "b" * 40
SUITE = 555
RUN = "4242"


def cargar(nombre):
    return yaml.safe_load((WF / nombre).read_text(encoding="utf-8"))


def on(d):
    return d["on"] if "on" in d else d[True]


FAKE_GH = r'''#!/usr/bin/env python3
import json, os, sys
d = os.environ["FAKE_DIR"]
args = sys.argv[1:]
with open(os.path.join(d, "llamadas.jsonl"), "a") as f:
    f.write(json.dumps(args) + "\n")
if "--input" in args:
    with open(args[args.index("--input") + 1]) as src, open(os.path.join(d, "entrada.json"), "w") as dst:
        dst.write(src.read())
ruta = next(a for a in args[1:] if a.startswith("repos/"))
for clave, fichero in (("/actions/runs/", "run.json"), ("/pulls?", None), ("/check-runs", "checks.json"),
                       ("/commits/", "prs.json"), ("/merge", None), ("/dispatches", None), ("/files", "files.json"),
                       ("/pulls/", "pr.json")):
    if clave in ruta:
        if fichero:
            print(open(os.path.join(d, fichero)).read())
        break
'''


class Estructura(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = cargar("p90-automatico.yml")
        cls.jobs = cls.d["jobs"]

    def test_nombre_y_disparadores(self):
        self.assertEqual(self.d["name"], "PAUT Automáticos")
        o = on(self.d)
        self.assertNotIn("workflow_dispatch", o)
        self.assertEqual(o["workflow_run"], {"workflows": ["P00 Campaña"], "types": ["completed"]})  # cierre de campañas
        self.assertEqual(o["pull_request"]["types"], ["opened", "synchronize", "reopened", "ready_for_review", "labeled"])
        self.assertEqual(on(yaml.safe_load((LEG / "revisor-pr_v1.1.4_20261201.yml").read_text(encoding="utf-8")))["pull_request"]["types"], o["pull_request"]["types"])
        self.assertEqual(o["repository_dispatch"], {"types": ["medir-web", "fusionar"]})

    def test_checks_obligatorios_conservan_el_nombre(self):
        for j in ("pruebas", "guardian", "suite", "veredicto"):
            self.assertIn(j, self.jobs)
            self.assertNotIn("name", self.jobs[j], j)

    def test_revisor_es_copia_de_revisor_pr(self):
        viejo = yaml.safe_load((LEG / "revisor-pr_v1.1.4_20261201.yml").read_text(encoding="utf-8"))["jobs"]
        # T-677: el revisor trabaja sobre main y trae el HEAD de la PR; el resto, igual.
        pasos = self.jobs["revisor"]["steps"]
        self.assertEqual(pasos[0]["with"], {"ref": "main", "fetch-depth": 0})
        self.assertIn("refs/pull/$PR/head", pasos[1]["run"])
        self.assertEqual(pasos[2]["with"]["claude_args"], viejo["revisar"]["steps"][1]["with"]["claude_args"])
        self.assertIn("no de la PR", pasos[2]["with"]["prompt"])
        self.assertEqual(self.jobs["revisor"]["permissions"], viejo["revisar"]["permissions"])
        # T-550 (P90 1.9.0): el veredicto añade el fallo cerrado de la revisión obligatoria (variables y un SHA distinto = error); el resto,
        # la misma publicación del veredicto que `revisor-pr.yml`: mismo paso, mismas variables y mismo cuerpo desde `marca=`.
        nuevo_v, viejo_v = self.jobs["veredicto"]["steps"][0], viejo["veredicto"]["steps"][0]
        self.assertEqual(nuevo_v["name"], viejo_v["name"])
        self.assertLessEqual(set(viejo_v["env"]), set(nuevo_v["env"]))
        cola = lambda run: run[run.index('marca="<!-- ddd-revisor -->"'):].replace("needs.revisar.", "needs.revisor.")
        self.assertEqual(cola(nuevo_v["run"]), cola(viejo_v["run"]))
        self.assertEqual(len(self.jobs["veredicto"]["steps"]), len(viejo["veredicto"]["steps"]))
        self.assertEqual(self.jobs["veredicto"]["permissions"], {"pull-requests": "write"})
        self.assertEqual(self.jobs["veredicto"]["needs"], ["revisor_comprobar", "revisor"])
        # La comprobación conserva las salidas y los avisos del paso viejo (token ausente, borrador o fork, `listo=true`), tras el checkout de `main`.
        nuevo_c = next(x for x in self.jobs["revisor_comprobar"]["steps"] if x.get("id") == "c")
        self.assertEqual(nuevo_c["env"]["TOKEN"], viejo["comprobar"]["steps"][0]["env"]["TOKEN"])
        for trozo in ("Sin CLAUDE_CODE_OAUTH_TOKEN: revisor omitido.", 'echo "listo=true" >> "$GITHUB_OUTPUT"'):
            self.assertIn(trozo, nuevo_c["run"])
        self.assertTrue(self.jobs["revisor_comprobar"]["if"].startswith("github.event_name == 'pull_request' &&"))
        for trozo in ("github.event.pull_request.draft == false", "github.event.pull_request.user.type != 'Bot'"):
            self.assertIn(trozo, self.jobs["revisor_comprobar"]["if"])
            self.assertIn(trozo, viejo["comprobar"]["if"])

    def test_labeled_y_ready_for_review_no_lanzan_la_ci(self):
        """Los jobs de P90 sin `needs` que miran `pull_request` exigen opened/synchronize/reopened: con `labeled` o
        `ready_for_review` solo corre el revisor, como antes (P90 no los recibía)."""
        revisor = {"revisor_comprobar", "revisor", "veredicto", "aviso_fusion", "fusionar"}
        for n, j in self.jobs.items():
            if n in revisor or "needs" in j:
                continue
            cond = str(j.get("if", ""))
            if "github.event_name == 'pull_request'" in cond:
                self.assertIn("opened", cond, n)
                self.assertIn("reopened", cond, n)

    def test_aviso_fusion(self):
        j = self.jobs["aviso_fusion"]
        self.assertEqual(j["needs"], ["pruebas", "pruebas_web"])
        for parte in ("needs.pruebas.result == 'success'", "github.event_name == 'pull_request'",
                      "head.repo.full_name == github.repository", "needs.pruebas_web.result == 'skipped'"):
            self.assertIn(parte, j["if"])
        self.assertEqual(j["permissions"], {"contents": "write"})
        self.assertNotIn("environment", j)
        texto = json.dumps(j)
        self.assertNotIn("secrets.", texto)
        self.assertNotIn("checkout", texto)

    def test_fusionar_codigo_de_main_y_mismo_guion_que_auto_merge(self):
        j = self.jobs["fusionar"]
        self.assertEqual(j["if"], "${{ github.event_name == 'repository_dispatch' && github.event.action == 'fusionar' }}")
        self.assertEqual(j["environment"], "registro")
        self.assertEqual(j["steps"][0]["with"]["ref"], "main")
        env = j["steps"][1]["env"]
        self.assertEqual(env["RUN_ID"], "${{ github.event.client_payload.run_id }}")
        self.assertNotIn("SHA", env)
        self.assertNotIn("SUITE", env)
        nuevo = j["steps"][1]["run"]
        viejo = yaml.safe_load((LEG / "auto-merge_v1.3.5_20261201.yml").read_text(encoding="utf-8"))["jobs"]["fusionar"]["steps"][1]["run"]
        cola = viejo[viejo.index('gh api "repos/$GITHUB_REPOSITORY/commits/$SHA/pulls"'):]
        # T-677: misma cola salvo la lista de ficheros que se pasa a la decisión.
        sin_ficheros = "\n".join(l for l in nuevo.splitlines() if "/files?" not in l and "T-677" not in l)
        sin_ficheros = sin_ficheros.replace(' --ficheros ".ddd-am/files-$pr.json"', "")
        self.assertTrue(sin_ficheros.endswith(cola.rstrip("\n")))
        self.assertIn('--ficheros ".ddd-am/files-$pr.json"', nuevo)
        for prohibido in ("--auto", "--admin", "mergeable_state", "gh pr merge"):
            self.assertNotIn(prohibido, nuevo)


class Metricas(unittest.TestCase):
    def test_metricas_cuentan_los_runs_de_paut(self):
        import sys
        sys.path.insert(0, str(ROOT / "motor/herramientas"))
        import metricas_proceso
        self.assertIn("PAUT Automáticos", metricas_proceso.NOMBRES_PRUEBAS)
        self.assertIn("P90 Automático", metricas_proceso.NOMBRES_PRUEBAS)  # runs anteriores


class Guiones(unittest.TestCase):
    """Los dos `run:` nuevos, ejecutados con `bash -eo pipefail`."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name)
        self.bin = self.t / "bin"
        self.bin.mkdir()
        self.fake = self.t / "fake"
        self.fake.mkdir()
        for nombre, cuerpo in (("gh", FAKE_GH),
                               ("curl", '#!/usr/bin/env bash\ncase "$*" in *access_tokens*) echo \'{"token":"tk"}\';; *) echo \'{"id":7}\';; esac\n'),
                               ("openssl", "#!/usr/bin/env bash\ncat >/dev/null; printf x\n")):
            p = self.bin / nombre
            p.write_text(cuerpo)
            p.chmod(p.stat().st_mode | stat.S_IEXEC)
        (self.t / "motor").mkdir()
        (self.t / "motor/herramientas").symlink_to(ROOT / "motor/herramientas")
        self.jobs = cargar("p90-automatico.yml")["jobs"]

    def tearDown(self):
        self.tmp.cleanup()

    def ejecutar(self, job, **env):
        script = self.jobs[job]["steps"][-1]["run"]
        e = dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}", FAKE_DIR=str(self.fake),
                 GITHUB_REPOSITORY=REPO, GITHUB_API_URL="https://api.github.com", RUNNER_TEMP=str(self.t), **env)
        r = subprocess.run(["bash", "-eo", "pipefail", "-c", script], cwd=self.t, env=e, text=True, capture_output=True)
        llamadas = [json.loads(l) for l in (self.fake / "llamadas.jsonl").read_text().splitlines()] \
            if (self.fake / "llamadas.jsonl").exists() else []
        return r, llamadas

    def datos(self, path=".github/workflows/p90-automatico.yml", event="pull_request", suite=SUITE,
              ficheros=("docs/a.md",)):
        (self.fake / "run.json").write_text(json.dumps({"path": path, "event": event, "head_sha": SHA, "check_suite_id": SUITE}))
        (self.fake / "prs.json").write_text(json.dumps([{"number": 7, "state": "open", "head": {"sha": SHA}}]))
        (self.fake / "checks.json").write_text(json.dumps({"check_runs": [
            {"id": 1, "name": "pruebas", "head_sha": SHA, "status": "completed", "conclusion": "success",
             "started_at": "2026-12-01T10:00:00Z", "check_suite": {"id": suite}}]}))
        (self.fake / "pr.json").write_text(json.dumps({
            "number": 7, "title": "T-1: algo", "state": "open", "merged": False, "draft": False, "base": {"ref": "main"},
            "head": {"sha": SHA, "repo": {"full_name": REPO}}, "labels": [], "changed_files": len(ficheros)}))
        (self.fake / "files.json").write_text(json.dumps([{"filename": f} for f in ficheros]))

    def fusiones(self, llamadas):
        return [a for a in llamadas if any(x.endswith("/merge") for x in a)]

    def test_aviso_envia_fusionar_con_el_run(self):
        r, llamadas = self.ejecutar("aviso_fusion", GH_TOKEN="x", RUN_ID=RUN)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(llamadas[0][:4], ["api", "-X", "POST", f"repos/{REPO}/dispatches"])
        self.assertEqual(json.loads((self.fake / "entrada.json").read_text()),
                         {"event_type": "fusionar", "client_payload": {"run_id": RUN}})

    def test_fusiona_con_sha_y_titulo(self):
        self.datos()
        r, llamadas = self.ejecutar("fusionar", GH_TOKEN="x", RUN_ID=RUN, APP_ID="1", APP_KEY="k")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(llamadas[0], ["api", f"repos/{REPO}/actions/runs/{RUN}"])
        f = self.fusiones(llamadas)
        self.assertEqual(len(f), 1, llamadas)
        self.assertIn(f"sha={SHA}", f[0])
        self.assertIn("commit_title=T-1: algo (#7)", f[0])
        self.assertIn("commit_message=", f[0])

    def test_no_fusiona_run_ajeno_otro_evento_otra_suite_o_aviso_malo(self):
        for kw in ({"path": ".github/workflows/p40-publicacion.yml"}, {"event": "push"}, {"suite": 999}):
            self.datos(**kw)
            r, llamadas = self.ejecutar("fusionar", GH_TOKEN="x", RUN_ID=RUN, APP_ID="1", APP_KEY="k")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(self.fusiones(llamadas), [], kw)
            (self.fake / "llamadas.jsonl").unlink()
        r, llamadas = self.ejecutar("fusionar", GH_TOKEN="x", RUN_ID="1; rm -rf x", APP_ID="1", APP_KEY="k")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(llamadas, [])

    def test_no_fusiona_si_toca_rutas_protegidas(self):
        """T-677: una PR que toca workflows o la herramienta de fusión la fusiona el propietario."""
        for f in (".github/workflows/p90-automatico.yml", "motor/herramientas/decidir_auto_merge.py"):
            self.datos(ficheros=("docs/a.md", f))
            r, llamadas = self.ejecutar("fusionar", GH_TOKEN="x", RUN_ID=RUN, APP_ID="1", APP_KEY="k")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(self.fusiones(llamadas), [], f)
            self.assertIn("rutas protegidas", r.stdout)
            (self.fake / "llamadas.jsonl").unlink()

    def test_sin_app_no_fusiona(self):
        self.datos()
        r, llamadas = self.ejecutar("fusionar", GH_TOKEN="x", RUN_ID=RUN, APP_ID="", APP_KEY="")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.fusiones(llamadas), [])


if __name__ == "__main__":
    unittest.main()
