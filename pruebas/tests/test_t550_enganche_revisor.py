"""T-550 (D-287; excepción a T-293): el revisor de PR de `p90-automatico.yml` 1.9.0 es obligatorio en las PR que tocan rutas protegidas.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.1 · FECHA: 2026-12-05 · ESTADO: candidato
CAMBIOS: 1.0.1 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t550_enganche_revisor_v1.0.0_20261207.py
ANTERIOR (1.0.0): ninguna (fichero nuevo)
Qué vigila (sobre el YAML real, sin red): (1) el paso de `revisor_comprobar` se ejecuta de verdad con un `gh` simulado y la herramienta real
`motor/herramientas/exigir_revision.py`, bajo `bash -eo pipefail`: obligatoria con o sin etiqueta, falla cerrado si la API falla, sin token o en un fork
con obligación no se omite en silencio; (2) `veredicto` corre y falla cerrado cuando la revisión es obligatoria; (3) controles negativos.
Los valores esperados son literales (rutas, salidas), no recalculados con el código.
"""
from __future__ import annotations

import copy
import json
import os
import re
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WF = ROOT / ".github" / "workflows" / "p90-automatico.yml"

GH_SIMULADO = """#!/usr/bin/env bash
# gh simulado: `gh api repos/<r>/pulls/<n>/files?per_page=100 --paginate` devuelve DOS páginas (o falla)
if [[ "${GH_FALLA:-}" == "1" ]]; then echo "HTTP 502" >&2; exit 1; fi
cat "$GH_FICHEROS"
"""


def cargar():
    return yaml.safe_load(WF.read_text(encoding="utf-8"))


def paso_comprobar(doc=None):
    doc = doc or cargar()
    return next(s for s in doc["jobs"]["revisor_comprobar"]["steps"] if s.get("id") == "c")


def ejecutar(ficheros_paginas, etiqueta="false", token="t", head_repo="o/r", falla=False, repo="o/r", doc=None, accion="synchronize", nueva=""):
    """Ejecuta el `run:` real del paso con `gh` simulado; devuelve las salidas escritas en GITHUB_OUTPUT."""
    paso = paso_comprobar(doc)
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / "bin").mkdir()
        gh = t / "bin" / "gh"
        gh.write_text(GH_SIMULADO, encoding="utf-8")
        gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
        (t / "paginas.txt").write_text("\n".join(json.dumps(p) for p in ficheros_paginas), encoding="utf-8")
        trabajo = t / "w"
        trabajo.mkdir()
        (trabajo / "motor").mkdir(exist_ok=True)
        (trabajo / "motor/herramientas").symlink_to(ROOT / "motor/herramientas")
        salida = t / "out.txt"
        salida.write_text("", encoding="utf-8")
        env = {"PATH": f"{t / 'bin'}:{os.environ['PATH']}", "GITHUB_OUTPUT": str(salida), "GITHUB_REPOSITORY": repo,
               "TOKEN": token, "GH_TOKEN": "x", "PR": "7", "ETIQUETA": etiqueta, "HEAD_REPO": head_repo, "ACCION": accion, "ETIQUETA_NUEVA": nueva,
               "GH_FICHEROS": str(t / "paginas.txt"), "GH_FALLA": "1" if falla else "0"}
        p = subprocess.run(["bash", "-eo", "pipefail", "-c", paso["run"]], cwd=trabajo, env=env, capture_output=True, text=True)
        out = dict(l.split("=", 1) for l in salida.read_text(encoding="utf-8").splitlines() if "=" in l)
        return p.returncode, out, p.stdout + p.stderr


def fichs(*rutas):
    return [{"filename": r} for r in rutas]


class PasoComprobar(unittest.TestCase):
    def test_pr_de_documentacion_sin_etiqueta_no_llama_al_revisor(self):
        rc, out, _ = ejecutar([fichs("docs/a.md")])
        self.assertEqual((rc, out), (0, {"obligatoria": "false", "listo": "false"}))

    def test_workflow_sin_etiqueta_obliga_y_lanza_el_revisor(self):
        rc, out, _ = ejecutar([fichs("docs/a.md"), fichs(".github/workflows/p90-automatico.yml")])  # dos páginas de la API
        self.assertEqual((rc, out), (0, {"obligatoria": "true", "listo": "true"}))

    def test_etiqueta_sin_rutas_protegidas_sigue_lanzando_el_revisor(self):
        rc, out, _ = ejecutar([fichs("docs/a.md")], etiqueta="true")
        self.assertEqual((rc, out), (0, {"obligatoria": "false", "listo": "true"}))

    def test_labeled_con_otra_etiqueta_sigue_obligando_a_revisar_rutas_protegidas(self):
        """Bloqueante 1 del revisor: `no-automerge` sobre una PR con workflows no deja `veredicto` saltado sobre el mismo HEAD."""
        rc, out, _ = ejecutar([fichs(".github/workflows/x.yml")], etiqueta="false", accion="labeled", nueva="no-automerge")
        self.assertEqual((rc, out), (0, {"obligatoria": "true", "listo": "true"}))

    def test_labeled_con_otra_etiqueta_no_lanza_el_revisor_si_no_hay_obligacion(self):
        rc, out, _ = ejecutar([fichs("docs/a.md")], etiqueta="true", accion="labeled", nueva="no-automerge")
        self.assertEqual((rc, out), (0, {"obligatoria": "false", "listo": "false"}))

    def test_labeled_con_revisar_ia_lanza_el_revisor(self):
        rc, out, _ = ejecutar([fichs("docs/a.md")], etiqueta="true", accion="labeled", nueva="revisar-ia")
        self.assertEqual((rc, out), (0, {"obligatoria": "false", "listo": "true"}))

    def test_cada_ruta_protegida_obliga(self):
        for ruta in (".claude/hooks/rol_herramientas.py", ".claude/agents/revisor.md", "motor/herramientas/decidir_auto_merge.py",
                     "motor/herramientas/exigir_revision.py", "motor/configuracion/controles_obligatorios.yaml"):
            with self.subTest(ruta=ruta):
                self.assertEqual(ejecutar([fichs(ruta)])[1]["obligatoria"], "true")

    def test_falla_cerrado_si_la_api_de_ficheros_falla(self):
        rc, out, _ = ejecutar([[]], falla=True)
        self.assertEqual((rc, out), (0, {"obligatoria": "true", "listo": "true"}))

    def test_falla_cerrado_con_lista_vacia(self):
        rc, out, _ = ejecutar([[]])
        self.assertEqual(out, {"obligatoria": "true", "listo": "true"})

    def test_falla_cerrado_con_3000_ficheros(self):
        paginas = [fichs(*[f"docs/{i}_{j}.md" for j in range(100)]) for i in range(30)]
        rc, out, _ = ejecutar(paginas)
        self.assertEqual((rc, out), (0, {"obligatoria": "true", "listo": "true"}))

    def test_con_obligacion_y_sin_token_no_se_omite_en_silencio(self):
        rc, out, log = ejecutar([fichs(".github/workflows/x.yml")], token="")
        self.assertEqual((rc, out), (0, {"obligatoria": "true", "listo": "false"}))
        self.assertIn("::error::Revisión obligatoria", log)

    def test_sin_obligacion_y_sin_token_se_omite_como_antes(self):
        rc, out, log = ejecutar([fichs("docs/a.md")], etiqueta="true", token="")
        self.assertEqual((rc, out), (0, {"obligatoria": "false", "listo": "false"}))
        self.assertIn("::notice::Sin CLAUDE_CODE_OAUTH_TOKEN", log)

    def test_fork_con_obligacion_no_se_omite_en_silencio(self):
        rc, out, log = ejecutar([fichs(".github/workflows/x.yml")], head_repo="otro/r")
        self.assertEqual((rc, out), (0, {"obligatoria": "true", "listo": "false"}))
        self.assertIn("::error::Revisión obligatoria en una PR de un fork", log)


class Estructura(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = cargar()
        cls.j = cls.doc["jobs"]

    def test_la_comprobacion_ya_no_se_salta_por_la_etiqueta_en_su_if(self):
        cond = " ".join(self.j["revisor_comprobar"]["if"].split())
        self.assertNotIn("revisar-ia", cond)  # ni exige la etiqueta ni se salta con otra: decide el paso (bloqueante 1)
        self.assertNotIn("labeled", cond)
        self.assertIn("github.event.pull_request.draft == false", cond)

    def test_borrador_y_bot_siguen_exentos_decision_del_propietario(self):
        """Un borrador no se puede fusionar y `ready_for_review` re-evalúa; las PR de Bot (Dependabot, sin secretos) quedan a decidir por el propietario."""
        cond = " ".join(self.j["revisor_comprobar"]["if"].split())
        self.assertIn("github.event.pull_request.draft == false", cond)
        self.assertIn("github.event.pull_request.user.type != 'Bot'", cond)
        self.assertIn("ready_for_review", cargar()["on"]["pull_request"]["types"] if "on" in cargar() else cargar()[True]["pull_request"]["types"])

    def test_la_herramienta_sale_de_main_y_sin_credenciales_persistentes(self):
        co = self.j["revisor_comprobar"]["steps"][0]
        self.assertTrue(co["uses"].startswith("actions/checkout@"))
        self.assertEqual((co["with"]["ref"], co["with"]["persist-credentials"]), ("main", False))

    def test_permisos_minimos_de_la_comprobacion(self):
        self.assertEqual(self.j["revisor_comprobar"]["permissions"], {"contents": "read", "pull-requests": "read"})

    def test_veredicto_corre_si_la_revision_es_obligatoria_o_la_comprobacion_cae(self):
        v = self.j["veredicto"]
        self.assertEqual(v["needs"], ["revisor_comprobar", "revisor"])
        for trozo in ("!cancelled()", "needs.revisor_comprobar.result != 'skipped'", "needs.revisor_comprobar.result == 'failure'",
                      "needs.revisor_comprobar.outputs.obligatoria == 'true'", "needs.revisor.result == 'success'"):
            self.assertIn(trozo, v["if"])

    def test_veredicto_exige_el_head_cuando_la_revision_es_obligatoria(self):
        run = next(s for s in self.j["veredicto"]["steps"] if s.get("name") == "Publicar el veredicto en la PR")["run"]
        self.assertIn('[[ "$COMPROBAR" == "failure" || "$OBLIGATORIA" == "true" ]] && exigido=true', run)
        self.assertIn("Revisión obligatoria: el veredicto es de «$sha» y el HEAD es $HEAD_SHA", run)
        self.assertIn('[[ "$sha" =~ ^[0-9a-f]{40}$ && "$sha" == "$HEAD_SHA" ]]', run)  # SHA completo, no el glob de prefijo
        self.assertIn('"$v" != "PASS" && "$v" != "PASS_WITH_EXCEPTIONS"', run)
        self.assertIn('[[ -z "${VEREDICTO//[[:space:]]/}" ]]', run)  # vacío o en blanco = sin veredicto, con cualquier jq

    def test_el_job_revisor_y_el_nombre_del_check_no_cambian(self):
        self.assertEqual(self.j["revisor"]["if"], "needs.revisor_comprobar.outputs.listo == 'true'")
        self.assertIn("veredicto", self.j)  # el ruleset `proteger-main` exige este nombre

    def test_la_comprobacion_no_ejecuta_codigo_de_la_pr(self):
        texto = yaml.safe_dump(self.j["revisor_comprobar"])
        self.assertNotIn("pull/", texto)  # no trae refs/pull/<n>/head: solo lee la lista de ficheros por la API
        self.assertNotIn("head.sha", texto)

    def test_veredicto_de_run_bajo_bash_con_pipefail_pasa_bash_n(self):
        for job in ("revisor_comprobar", "veredicto"):
            for s in self.j[job]["steps"]:
                if "run" in s:
                    p = subprocess.run(["bash", "-n"], input=s["run"], capture_output=True, text=True)
                    self.assertEqual(p.returncode, 0, (job, p.stderr))


HEAD40 = "abcdef0123456789abcdef0123456789abcdef01"


def veredicto_simulado(obligatoria, comprobar, veredicto_json, head=HEAD40):
    """Ejecuta el `run:` real del paso de `veredicto` con `gh` y `GITHUB_STEP_SUMMARY` simulados."""
    run = next(s for s in cargar()["jobs"]["veredicto"]["steps"] if s.get("name") == "Publicar el veredicto en la PR")["run"]
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / "bin").mkdir()
        gh = t / "bin" / "gh"
        gh.write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
        gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
        env = {"PATH": f"{t / 'bin'}:{os.environ['PATH']}", "GITHUB_STEP_SUMMARY": str(t / "sum.md"), "GITHUB_REPOSITORY": "o/r",
               "GH_TOKEN": "x", "VEREDICTO": veredicto_json, "PR": "7", "HEAD_SHA": head, "COMPROBAR": comprobar, "OBLIGATORIA": obligatoria}
        p = subprocess.run(["bash", "-eo", "pipefail", "-c", run], cwd=t, env=env, capture_output=True, text=True)
        return p.returncode, p.stdout + p.stderr


def veredicto(v, sha):
    return json.dumps({"caso": "PR-7", "sha": sha, "veredicto": v, "defectos": [], "siguiente": "fusionar"})


class VeredictoFallaCerrado(unittest.TestCase):
    def test_obligatoria_sin_veredicto_falla(self):
        rc, log = veredicto_simulado("true", "success", "")
        self.assertNotEqual(rc, 0)
        self.assertIn("El revisor no devolvió JSON", log)

    def test_obligatoria_con_veredicto_de_otro_sha_falla(self):
        rc, log = veredicto_simulado("true", "success", veredicto("PASS", "1111111aaaaaaaa"))
        self.assertNotEqual(rc, 0)
        self.assertIn("Revisión obligatoria: el veredicto es de", log)

    def test_obligatoria_con_veredicto_del_head_pasa(self):
        rc, log = veredicto_simulado("true", "success", veredicto("PASS", HEAD40))
        self.assertEqual(rc, 0, log)

    def test_obligatoria_con_sha_vacio_o_prefijo_corto_falla(self):
        """Bloqueante 2: el glob `$sha*` casaba un sha vacío o un prefijo con cualquier HEAD."""
        for sha in ("", "a", HEAD40[:7], HEAD40[:39], HEAD40.upper()):
            with self.subTest(sha=sha):
                rc, log = veredicto_simulado("true", "success", veredicto("PASS", sha), head=HEAD40)
                self.assertNotEqual(rc, 0, log)
                self.assertIn("Revisión obligatoria: el veredicto es de", log)

    def test_obligatoria_con_blocked_falla_y_con_pass_with_exceptions_pasa(self):
        """Bloqueante 3: BLOCKED (diff ilegible, SHA ausente) no deja el check en verde con revisión obligatoria."""
        rc, log = veredicto_simulado("true", "success", veredicto("BLOCKED", HEAD40), head=HEAD40)
        self.assertNotEqual(rc, 0, log)
        self.assertIn("veredicto «BLOCKED»", log)
        rc, log = veredicto_simulado("true", "success", veredicto("PASS_WITH_EXCEPTIONS", HEAD40), head=HEAD40)
        self.assertEqual(rc, 0, log)

    def test_sin_obligacion_blocked_no_falla_como_antes(self):
        rc, log = veredicto_simulado("false", "success", veredicto("BLOCKED", HEAD40), head=HEAD40)
        self.assertEqual(rc, 0, log)

    def test_veredicto_en_blanco_o_no_json_falla_con_o_sin_obligacion(self):
        """La CI usa otro jq que el local: con entrada vacía `jq -e .` puede salir 0; el paso lo trata como «no devolvió JSON» siempre."""
        for entrada in ("", "   ", "\n", "no es json", "null", "false"):
            for obligatoria in ("true", "false"):
                with self.subTest(entrada=entrada, obligatoria=obligatoria):
                    rc, log = veredicto_simulado(obligatoria, "success", entrada)
                    self.assertNotEqual(rc, 0, log)
                    self.assertIn("El revisor no devolvió JSON", log)

    def test_comprobacion_caida_cuenta_como_obligatoria(self):
        rc, _ = veredicto_simulado("", "failure", veredicto("PASS", "1111111aaaaaaaa"))
        self.assertNotEqual(rc, 0)

    def test_sin_obligacion_el_sha_distinto_solo_avisa_como_antes(self):
        rc, log = veredicto_simulado("false", "success", veredicto("PASS", "1111111aaaaaaaa"))
        self.assertEqual(rc, 0, log)
        self.assertIn("::warning::El veredicto es de", log)

    def test_fail_sigue_fallando(self):
        rc, _ = veredicto_simulado("false", "success", veredicto("FAIL", HEAD40))
        self.assertNotEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
