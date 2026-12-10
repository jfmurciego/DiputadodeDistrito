"""T-599: «Ensayo en seco de la época» (p00-campana.yml 1.5.3). Tres condiciones del Planificador, demostradas sobre el workflow real:
(1) no publica; (2) no escribe en R2 productos de campaña; (3) no cuenta como intento (ni `lanzar`, ni cierre, ni estado de campaña).
Valores esperados literales; lee el yaml y ejecuta con bash las dos líneas del plan que deciden la fila única. Sin red.
"""
import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
P00 = ROOT / ".github/workflows/p00-campana.yml"
SECO = "Ensayo en seco de la época"
WF = yaml.safe_load(P00.read_text(encoding="utf-8"))
JOBS = WF["jobs"]


def texto(obj) -> str:
    return yaml.safe_dump(obj)


class Opcion(unittest.TestCase):
    def test_es_la_tercera_opcion_de_que_hacer_y_las_otras_dos_no_cambian(self):
        self.assertEqual(WF[True]["workflow_dispatch"]["inputs"]["modo"]["options"], ["Solo comprobar", "Comprobar y lanzar", SECO])
        self.assertEqual(WF[True]["workflow_dispatch"]["inputs"]["modo"]["default"], "Solo comprobar")

    def test_solo_desde_main_y_solo_con_ids_de_epoca(self):
        plan = next(s for s in JOBS["historico_plan"]["steps"] if s.get("id") == "plan")["run"]
        self.assertIn("""[[ "$MODO" != 'Solo comprobar' && "$GITHUB_REF_NAME" != main ]]""", plan)
        self.assertIn("""[[ "$MODO" != 'Ensayo en seco de la época' || "$EPOCA" == true ]]""", plan)

    def test_la_fila_unica_y_sin_resto(self):
        """Ejecuta con bash las líneas reales que parten `filas.json` en prueba/resto."""
        plan = next(s for s in JOBS["historico_plan"]["steps"] if s.get("id") == "plan")["run"]
        lineas = [l for l in plan.splitlines() if l.strip().startswith(("jq -c '[first", "jq -c '.[1:]'", "[[ \"$MODO\" != 'Ensayo en seco de la época' ]]"))]
        self.assertEqual(len(lineas), 3)
        with tempfile.TemporaryDirectory() as d:
            Path(d, "filas.json").write_text(json.dumps([{"provincia": "22"}, {"provincia": "50"}, {"provincia": "44"}]))
            for modo, resto in ((SECO, []), ("Comprobar y lanzar", [{"provincia": "50"}, {"provincia": "44"}])):
                subprocess.run(["bash", "-c", "set -euo pipefail\n" + "\n".join(lineas)], cwd=d, env={"MODO": modo, "PATH": "/usr/bin:/bin"}, check=True)
                self.assertEqual(json.loads(Path(d, "pruebas.json").read_text()), [{"provincia": "22"}], modo)
                self.assertEqual(json.loads(Path(d, "resto.json").read_text()), resto, modo)


class NoPublica(unittest.TestCase):
    def test_la_opcion_no_activa_lanzar_y_todo_lo_que_publica_depende_de_el(self):
        semaforo = next(s for s in JOBS["comprobar"]["steps"] if s.get("id") == "semaforo")
        self.assertIn("(inputs.modo == 'Comprobar y lanzar' && 'comprobar y lanzar' || 'solo comprobar')", semaforo["env"]["MODO"])
        self.assertIn("""[[ "$rc" == 0 && "$MODO" == 'comprobar y lanzar' &&""", semaforo["run"])
        for j in ("cadena", "recuperacion", "cierre_main", "cierre_rama"):
            self.assertIn("needs.comprobar.outputs.lanzar == 'true'", JOBS[j]["if"], j)
        self.assertIn("needs.cierre_main.result == 'success'", JOBS["publicar"]["if"])  # sin cierre_main (lanzar) no hay publicación
        self.assertEqual(JOBS["recuperar"]["needs"], "recuperacion")

    def test_los_ids_de_epoca_no_se_publican_nunca(self):
        plan = next(s for s in JOBS["historico_plan"]["steps"] if s.get("id") == "plan")["run"]
        self.assertIn("""[[ "$PUBLICAR" != 'sí' ]] || { echo "::error::Los distritos de su época son un ensayo: no se publican."; exit 22; }""", plan)


class NoEscribeEnR2(unittest.TestCase):
    def test_el_paso_de_subir_el_producto_no_corre_en_el_ensayo_en_seco(self):
        subir = [s for s in JOBS["historico_prueba"]["steps"] if "historico_epoca_r2.py subir" in s.get("run", "")]
        self.assertEqual(len(subir), 1)
        self.assertIn("inputs.modo != 'Ensayo en seco de la época'", subir[0]["if"])

    def test_ningun_paso_del_job_con_put_o_subida_corre_sin_esa_condicion(self):
        for s in JOBS["historico_prueba"]["steps"]:
            if re.search(r"\bsubir\b|\bput\b|s3 cp [^\n]*s3://", s.get("run", "")):
                self.assertTrue("inputs.modo != 'Ensayo en seco de la época'" in s.get("if", "") or "env.EPOCA != 'true'" in s.get("if", ""), s.get("name"))

    def test_las_tandas_del_resto_no_corren_y_no_hay_otro_job_que_escriba_en_el_ensayo_en_seco(self):
        # `historico` e `historico_2` solo corren si el plan emite `historico_resto*`, y en el ensayo en seco resto.json = []
        self.assertIn("resto != ''", JOBS["historico"]["if"])
        self.assertIn("resto2 != ''", JOBS["historico_2"]["if"])
        self.assertNotIn("subir", " ".join(s.get("run", "") for s in JOBS["historico_plan"]["steps"]))
        self.assertNotIn("subir", " ".join(s.get("run", "") for s in JOBS["comprobar"]["steps"]))

    def test_la_comprobacion_solo_lee_r2(self):
        hechos = next(s for s in JOBS["comprobar"]["steps"] if s.get("name", "").startswith("Hechos de campaña"))["run"]
        self.assertIn("s3api list-objects-v2", hechos)
        self.assertNotRegex(hechos, r"s3api put|s3 cp|s3 sync|\bput-object\b")


class NoCuentaComoIntento(unittest.TestCase):
    def test_sin_estado_de_campana_ni_issue(self):
        issue = next(s for s in JOBS["comprobar"]["steps"] if s.get("id") == "issue")
        self.assertIn("inputs.modo != 'Ensayo en seco de la época'", issue["if"])
        # `campana_estado.py` con efectos (resultado/cerrar/registrar) solo en jobs que exigen `lanzar`, o en `resultado` DESPUÉS de la salida del histórico
        for nombre, job in JOBS.items():
            for s in job.get("steps", []):
                for orden in re.findall(r"campana_estado\.py (resultado|cerrar|registrar)", s.get("run", "")):
                    if nombre == "resultado":
                        run = s["run"]
                        self.assertLess(run.index('if [[ "$HISTORICO" == true ]]'), run.index("campana_estado.py " + orden))
                        self.assertIn('Ensayo en seco de la época terminado: pasó entero', run)
                        self.assertLess(run.index("Ensayo en seco de la época terminado"), run.index("campana_estado.py " + orden))
                    else:
                        self.assertIn("lanzar", job.get("if", ""), f"{nombre}: {orden} sin depender de `lanzar`")

    def test_resultado_exige_la_prueba_en_verde_tambien_en_el_ensayo_en_seco(self):
        run = next(s for s in JOBS["resultado"]["steps"] if s.get("name") == "Resultado de la campaña")["run"]
        self.assertIn("""if [[ "$MODO_BOTON" == 'Solo comprobar' ]]; then echo "Histórico, solo comprobar: plan en seco hecho."; exit 0; fi""", run)
        self.assertLess(run.index('[[ "$H_PRUEBA" == success ]]'), run.index("Ensayo en seco de la época terminado"))


class Evidencia(unittest.TestCase):
    def test_el_resumen_trae_versiones_y_sha256_de_las_fuentes(self):
        pasos = JOBS["historico_prueba"]["steps"]
        runs = "\n".join(s.get("run", "") for s in pasos)
        self.assertIn("shapely,geopandas,pyproj,pyogrio,pandas,numpy,yaml", runs)
        self.assertIn("sha256sum", runs)
        huellas = next(s for s in pasos if "huellas de las fuentes" in s.get("name", ""))
        self.assertTrue(huellas["if"].startswith("${{ always()"))  # también si la cadena falla

    def test_cabecera_con_copia_anterior(self):
        t = P00.read_text(encoding="utf-8")
        self.assertIn("# VERSIÓN: 1.5.7", t)
        self.assertIn("# ANTERIOR: archivo/legacy/workflows/p00-campana_v1.5.6_20261210.yml", t)
        copia = ROOT / "archivo/legacy/workflows/p00-campana_v1.5.6_20261210.yml"
        if copia.exists():
            self.assertIn("# VERSIÓN: 1.5.6", copia.read_text(encoding="utf-8"))


class D(dict):
    """Contexto de expresiones de Actions: atributo → valor; lo que falta es cadena vacía."""

    def __getattr__(self, k):
        v = self.get(k, "")
        return D(v) if isinstance(v, dict) else v


def evaluar(expr: str, **ctx):
    """Evalúa una expresión `${{ ... }}` del subconjunto que usan los `if:` de P00 (==, !=, &&, ||, !, cancelled(), success(), always()).
    Límites: sin `contains()`/`startsWith()` y las comparaciones de cadenas distinguen mayúsculas (Actions no): si un `if:` los usa, el eval falla (ruidoso, no verde)."""
    e = re.sub(r"^\$\{\{|\}\}$", "", expr.strip()).strip()
    e = e.replace("&&", " and ").replace("||", " or ")
    e = re.sub(r"!(?!=)", " not ", e)
    base = {"env": D(), "inputs": D(), "github": D(), "needs": D(), "steps": D(), "cancelled": lambda: False, "success": lambda: True, "always": lambda: True}
    base.update({k: D(v) for k, v in ctx.items()})
    return eval(e, {"__builtins__": {}}, base)  # noqa: S307 (expresión del propio repositorio, probada con entradas literales)


PASO_SUBIR = next(s for s in JOBS["historico_prueba"]["steps"] if "historico_epoca_r2.py subir" in s.get("run", ""))
PASO_ISSUE = next(s for s in JOBS["comprobar"]["steps"] if s.get("id") == "issue")


class EvaluacionReal(unittest.TestCase):
    """Los `if:` y la expresión de MODO se EVALÚAN con entradas reales (no solo se buscan como texto)."""

    def ctx(self, modo, evento="workflow_dispatch", epoca="true", eleccion="generales 2019-11"):
        return dict(env={"EPOCA": epoca}, github={"event_name": evento}, inputs={"modo": modo, "eleccion": eleccion},
                    steps={"semaforo": {"conclusion": "skipped"}})

    def test_el_paso_de_subir_corre_en_el_lanzamiento_y_no_en_el_ensayo_en_seco_ni_en_la_prueba_de_humo(self):
        f = lambda **k: evaluar(PASO_SUBIR["if"], **self.ctx(**k))
        self.assertIs(f(modo="Comprobar y lanzar"), True)
        self.assertIs(f(modo=SECO), False)
        self.assertIs(f(modo="Comprobar y lanzar", evento="pull_request"), False)
        self.assertIs(f(modo="Comprobar y lanzar", epoca=""), False)

    def test_control_negativo_sin_la_clausula_el_ensayo_en_seco_SI_subiria(self):
        mutada = PASO_SUBIR["if"].replace(" && inputs.modo != 'Ensayo en seco de la época'", "")
        self.assertNotEqual(mutada, PASO_SUBIR["if"])
        self.assertIs(evaluar(mutada, **self.ctx(modo=SECO)), True)  # el test detecta el defecto

    def test_el_issue_no_se_abre_en_el_ensayo_en_seco_pero_si_en_el_lanzamiento_historico(self):
        self.assertIs(evaluar(PASO_ISSUE["if"], **self.ctx(modo=SECO)), False)
        self.assertIs(evaluar(PASO_ISSUE["if"], **self.ctx(modo="Comprobar y lanzar")), True)
        mutada = PASO_ISSUE["if"].replace(" && inputs.modo != 'Ensayo en seco de la época'", "")
        self.assertIs(evaluar(mutada, **self.ctx(modo=SECO)), True)

    def test_lanzar_vale_false_en_el_ensayo_en_seco_y_todo_lo_que_cuenta_o_publica_se_salta(self):
        semaforo = next(s for s in JOBS["comprobar"]["steps"] if s.get("id") == "semaforo")
        modo = lambda m: evaluar(semaforo["env"]["MODO"], github={"event_name": "workflow_dispatch"}, inputs={"modo": m})
        self.assertEqual(modo(SECO), "solo comprobar")
        self.assertEqual(modo("Comprobar y lanzar"), "comprobar y lanzar")
        # con `lanzar` vacío/false (semáforo saltado o «solo comprobar»), ni la cadena ni los cierres ni la recuperación corren
        for lanzar in ("", "false"):
            needs = {"comprobar": {"outputs": {"lanzar": lanzar, "publicar": "false"}}, "cierre_main": {"result": "skipped", "outputs": {"commit": ""}},
                     "recuperacion": {"result": "skipped", "outputs": {"recover": ""}}}
            ctx = dict(github={"event_name": "workflow_dispatch", "ref": "refs/heads/main"}, inputs={"inicio": "Regenerar desde la fuente acreditada", "modo": SECO},
                       needs=needs)
            for j in ("cadena", "recuperacion", "cierre_main", "cierre_rama", "publicar", "recuperar"):
                self.assertIs(bool(evaluar(JOBS[j]["if"].replace("github.ref == 'refs/heads/main'", "github.ref == 'refs/heads/main'"), **ctx)), False, f"{j} con lanzar={lanzar!r}")
        # control negativo: con lanzar=true la cadena sí correría (la evaluación distingue)
        ctx = dict(github={"event_name": "workflow_dispatch", "ref": "refs/heads/main"}, inputs={"inicio": "Regenerar desde la fuente acreditada"},
                   needs={"comprobar": {"outputs": {"lanzar": "true"}}})
        self.assertIs(bool(evaluar(JOBS["cadena"]["if"], **ctx)), True)


RESULTADO = next(s for s in JOBS["resultado"]["steps"] if s.get("name") == "Resultado de la campaña")["run"]


class ResultadoNoDaFalsoVerde(unittest.TestCase):
    """Se ejecuta con bash el bloque real de `resultado`: un verde con el ensayo en seco solo significa que el ensayo corrió."""

    def correr(self, **env):
        base = {"COMPROBAR": "success", "LANZAR": "false", "HISTORICO": "false", "MODO_BOTON": SECO, "H_PLAN": "skipped", "H_PRUEBA": "skipped",
                "H_RESTO": "skipped", "H_RESTO2": "skipped", "PATH": "/usr/bin:/bin"}
        base.update(env)
        return subprocess.run(["bash", "-c", RESULTADO], cwd=ROOT, env=base, capture_output=True, text=True)

    def test_sin_eleccion_historica_falla(self):
        r = self.correr(HISTORICO="false")  # elección «legislatura vigente» con un id como nac22: nada habría corrido
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("El ensayo en seco de la época no corrió", r.stdout + r.stderr)
        self.assertNotIn("pasó entero", r.stdout)

    def test_con_historico_solo_es_verde_si_historico_prueba_termino_en_verde(self):
        ok = self.correr(HISTORICO="true", H_PLAN="success", H_PRUEBA="success")
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("Ensayo en seco de la época terminado: pasó entero", ok.stdout)
        for plan, prueba in (("success", "skipped"), ("success", "failure"), ("failure", "skipped"), ("skipped", "success")):
            r = self.correr(HISTORICO="true", H_PLAN=plan, H_PRUEBA=prueba)
            self.assertEqual(r.returncode, 1, f"plan={plan} prueba={prueba}: {r.stdout}{r.stderr}")
            self.assertNotIn("pasó entero", r.stdout)

    def test_la_frase_de_exito_solo_sale_en_ese_camino(self):
        self.assertEqual(RESULTADO.count("pasó entero"), 1)
        self.assertEqual(self.correr(HISTORICO="true", MODO_BOTON="Solo comprobar", H_PLAN="success").returncode, 0)
        r = self.correr(HISTORICO="true", MODO_BOTON="Solo comprobar", H_PLAN="success")
        self.assertNotIn("pasó entero", r.stdout)

    def test_el_comprobar_previo_en_rojo_tambien_falla(self):
        self.assertEqual(self.correr(COMPROBAR="failure", HISTORICO="true", H_PLAN="success", H_PRUEBA="success").returncode, 1)


if __name__ == "__main__":
    unittest.main()
