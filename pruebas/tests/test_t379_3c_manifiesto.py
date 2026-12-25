"""T-379 3c-i (Planificador 20-11): puerta 04 en la cadena de P00 Campaña y huellas para el manifiesto por territorio.

Lee los ficheros reales; cada regla con su control negativo:
- `puerta_04` (fase electoral_product) tras P30, obligatoria en «Cerrar P30», con el M08 del espacio del territorio, y la
  puerta real (validar_puerta_ejecucion 1.0.2) acepta ese nombre; sin espacio, solo el canónico (como antes).
- Las HUELLAS de «Cerrar P10/P20/P30», evaluadas como lo hace GitHub (`format`, `toJSON`), dan JSON con lo que el cierre
  necesita (campana_registro.argumentos_manifiesto) y conservan las claves de la 1.0.0.
- Equivalencia: quitando lo que añade la 1.1.0, p00-cadena.yml es la 1.0.0 (fixture con sha256); p00-campana.yml solo cambia la
  llamada a `cerrar` (`--source-sha`).
"""
import copy
import json
import re
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WF = ROOT / ".github" / "workflows"
FIX = ROOT / "pruebas/tests" / "fixtures" / "t379_3c_workflows"  # copias de la 1.0.0 (archivo/legacy/ no entra en la imagen de CI)
SHA_FIX = {"p00-cadena_1.0.0.yml": "0730a5892797f2c122bc6858698cd6b53d16a92c3dee3f7ca791dcbc54a57d22",
           "p00-campana_1.0.0.yml": "1b8cf3133360017a9bc2b0b1039878163bd40a5409f5929cfe90f9e792b517a0"}


def fijo(nombre):
    import hashlib
    ruta = FIX / nombre
    assert hashlib.sha256(ruta.read_bytes()).hexdigest() == SHA_FIX[nombre], f"fixture alterada: {nombre}"
    return ruta
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motor/herramientas"))
from herramientas.validar_puerta_ejecucion import _artifact_name_is_consistent as nombre_ok  # noqa: E402
from tests import _t591a, _t591b, _t613, _t628, _t638, _t677, _t684, _t694, _t712, _t721  # noqa: E402
from tests import _t754  # noqa: E402  T-754: adaptaciones posteriores a la mudanza (la primera capa)

NS = "campaign-900-1--01--aut11"


def leer(ruta):
    return yaml.safe_load(Path(ruta).read_text(encoding="utf-8"))


def paso(job, id_):
    return next(p for p in job["steps"] if p.get("id") == id_)


def evaluar(expr, valores):
    """`${{ format('plantilla', a, b, …) }}` de GitHub: {N} por el argumento, {{ y }} literales. `valores` da, para cada
    argumento (texto de la expresión), su valor ya evaluado."""
    m = re.fullmatch(r"\$\{\{ format\('(.*?)', (.*)\) \}\}", expr.strip())
    plantilla, args = m.group(1), [a.strip() for a in m.group(2).split(", ")]
    # «steps.optim.outputs.json || '{}'» lleva una coma dentro de comillas: no la hay; cada argumento es simple.
    return plantilla.format(*[valores[a] for a in args])


PUERTA = {"decision": "VALIDADO", "artifact_digest": "abc", "phase_decision": "PASS", "run_id": "900", "artifact_name": "x"}


class Puerta04(unittest.TestCase):
    def setUp(self):
        self.jobs = leer(WF / "p00-cadena.yml")["jobs"]

    def test_puerta_04_tras_p30_con_el_m08_del_territorio(self):
        j = self.jobs["puerta_04"]
        puerta = next(s for s in j["steps"] if s.get("uses") == "./.github/actions/puerta-validacion")  # T-655: acción compuesta
        self.assertEqual(j["needs"], ["plan", "p30"])
        self.assertIn("!cancelled()", j["if"])
        self.assertIn("needs.p30.result == 'success'", j["if"])
        w = puerta["with"]
        self.assertEqual(w["phase"], "electoral_product")
        self.assertEqual(w["artifact_name"], "${{ format('ddd-state-{0}-M08-{1}', github.run_id, needs.plan.outputs.ns) }}")
        self.assertEqual(w["artifact_namespace"], "${{ needs.plan.outputs.ns }}")
        self.assertEqual(w["source_ref"], "${{ github.sha }}")

    def test_obligatoria_al_cerrar_p30(self):
        j = self.jobs["cerrar_p30"]
        self.assertIn("puerta_04", j["needs"])
        env = paso(j, "cerrar")["env"]
        self.assertEqual(env["OBLIGATORIOS"].split(), ["puerta_03", "p30", "puerta_04"])
        self.assertIn('"puerta_04":"{2}"', env["RESULTADOS"])

    def test_la_puerta_real_acepta_el_m08_con_espacio(self):
        self.assertTrue(nombre_ok("electoral_product", "aut11", "2025", "900", f"ddd-state-900-M08-{NS}", NS))
        self.assertTrue(nombre_ok("electoral_product", "aut11", "2025", "900", "ddd-state-900-M08"))  # como antes
        # controles negativos: espacio a secas, de otro territorio, de otro run, hueco 00 y espacio sin declarar
        self.assertFalse(nombre_ok("electoral_product", "aut11", "2025", "900", "ddd-state-900-M08-aut11", "aut11"))
        self.assertFalse(nombre_ok("electoral_product", "nac22", "2025", "900", f"ddd-state-900-M08-{NS}", NS))
        self.assertFalse(nombre_ok("electoral_product", "aut11", "2025", "901", f"ddd-state-901-M08-{NS}", NS))
        ns00 = "campaign-900-1--00--aut11"
        self.assertFalse(nombre_ok("electoral_product", "aut11", "2025", "900", f"ddd-state-900-M08-{ns00}", ns00))
        self.assertFalse(nombre_ok("electoral_product", "aut11", "2025", "900", f"ddd-state-900-M08-{NS}"))
        # el M06 no cambia
        self.assertTrue(nombre_ok("territorial_product", "aut11", "2025", "900", f"ddd-state-900-M06-{NS}", NS))
        self.assertFalse(nombre_ok("territorial_product", "aut11", "2025", "900", f"ddd-state-900-M08-{NS}", NS))


class Huellas(unittest.TestCase):
    """Las huellas, evaluadas como en GitHub, llevan lo que el manifiesto necesita."""

    def setUp(self):
        self.jobs = leer(WF / "p00-cadena.yml")["jobs"]

    def huellas(self, job, valores):
        return json.loads(evaluar(paso(self.jobs[job], "cerrar")["env"]["HUELLAS"], valores))

    def test_p10_plan_y_puerta_01(self):
        h = self.huellas("cerrar_p10", {
            "needs.p11.outputs.artifact_digest": "d1", "needs.p12.outputs.artifact_digest": "d2",
            "needs.plan.outputs.territory_id": "aut11", "needs.plan.outputs.territory_name": "Extremadura",
            "needs.plan.outputs.edition": "2025", "needs.plan.outputs.modo": "catalog_source",
            "toJSON(needs.puerta_01.outputs)": json.dumps(PUERTA, indent=2),
            # T-613: claves nuevas de la 1.2.0 (alcance, replanificación y par), fuera de `plan`
            "needs.plan.outputs.alcance": "completo", "needs.plan.outputs.replan": "false", "needs.par.outputs.pair_sha256": "d3"})
        self.assertEqual((h["paquete_territorial"], h["paquete_electoral"]), ("d1", "d2"))  # claves de la 1.0.0
        self.assertEqual(h["plan"], {"territory_id": "aut11", "territory_name": "Extremadura", "edition": "2025",
                                     "modo": "catalog_source"})
        self.assertEqual(h["puerta_01"], PUERTA)
        # el plan publica `modo` (execution_mode del manifiesto)
        self.assertEqual(self.jobs["plan"]["outputs"]["modo"], "${{ steps.plan.outputs.modo }}")
        self.assertIn('echo "modo=$modo"', paso(self.jobs["plan"], "plan")["run"])

    def test_p20_puerta_02_y_optimizacion(self):
        optim = '{"requested_algorithm":"Canónico","effective_algorithm":"Canónico","fallback":false,"fallback_reason":null}'
        h = self.huellas("cerrar_p20", {"needs.puerta_02.outputs.artifact_digest": "d6",
                                        "toJSON(needs.puerta_02.outputs)": json.dumps(PUERTA),
                                        "steps.optim.outputs.json || '{}'": optim})
        self.assertEqual(h["m06"], "d6")
        self.assertEqual(h["puerta_02"], PUERTA)
        self.assertEqual(h["optimizacion"]["effective_algorithm"], "Canónico")
        # sin puerta 02 (paso apartado): JSON válido igualmente
        h = self.huellas("cerrar_p20", {"needs.puerta_02.outputs.artifact_digest": "",
                                        "toJSON(needs.puerta_02.outputs)": "{}", "steps.optim.outputs.json || '{}'": "{}"})
        self.assertEqual(h["optimizacion"], {})

    def test_p20_lee_la_optimizacion_del_m06(self):
        j = self.jobs["cerrar_p20"]
        nombres = [p.get("id") or p.get("name") for p in j["steps"]]
        self.assertLess(nombres.index("optim"), nombres.index("cerrar"))
        bajar = next(p for p in j["steps"] if "producto_r2.py bajar" in str(p.get("run", "")))  # T-598b: de R2
        self.assertEqual(bajar["env"]["PRODUCTO"], "${{ needs.puerta_02.outputs.artifact_name }}")
        self.assertEqual(bajar["env"]["RUN_PRODUCTO"], "${{ github.run_id }}")
        self.assertIn("OPTIMIZATION_EXECUTION.json", paso(j, "optim")["run"])

    def test_p30_puertas_03_y_04(self):
        h = self.huellas("cerrar_p30", {"toJSON(needs.puerta_03.outputs)": json.dumps(PUERTA),
                                        "toJSON(needs.puerta_04.outputs)": json.dumps(PUERTA)})
        self.assertEqual(set(h), {"puerta_03", "puerta_04"})

    def test_bloque_optim_bajo_pipefail(self):
        import subprocess
        import tempfile
        run = paso(self.jobs["cerrar_p20"], "optim")["run"]
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            r = subprocess.run(["bash", "-eo", "pipefail", "-c", run], cwd=td, env={"GITHUB_OUTPUT": str(out), "PATH": "/usr/bin:/bin"},
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 51, r.stderr)  # sin evidencia: falla
            d = Path(td) / ".ddd-optimization-state" / "x"
            d.mkdir(parents=True)
            (d / "OPTIMIZATION_EXECUTION.json").write_text(
                '{"requested_algorithm":"Canónico","effective_algorithm":"Canónico","fallback":false,"otro":1}', encoding="utf-8")
            r = subprocess.run(["bash", "-eo", "pipefail", "-c", run], cwd=td, env={"GITHUB_OUTPUT": str(out), "PATH": "/usr/bin:/bin"},
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            linea = out.read_text(encoding="utf-8").strip()
            self.assertTrue(linea.startswith("json="))
            self.assertEqual(json.loads(linea[5:]), {"requested_algorithm": "Canónico", "effective_algorithm": "Canónico",
                                                     "fallback": False, "fallback_reason": None})


class CierreRama(unittest.TestCase):
    """Revisor de #956: `cierre_rama` solo corre fuera de main y solo escribe en `p00-cierre/<run_id>` (número del run)."""

    def test_solo_p00_cierre_del_run(self):
        j = leer(WF / "p00-campana.yml")["jobs"]["cierre_rama"]
        self.assertIn("github.ref != 'refs/heads/main'", j["if"])
        runs = "\n".join(p.get("run", "") for p in j["steps"])
        self.assertIn('rama="p00-cierre/$GITHUB_RUN_ID"', runs)
        self.assertIn('--ref "$GITHUB_REF" --run-id "$GITHUB_RUN_ID"', runs)
        # ningún push ni ref de git fuera de esa rama (la herramienta empuja a la rama del plan, p00-cierre/<run>)
        self.assertNotIn("git push", runs)
        refs = re.findall(r"ref=refs/heads/([^\" ]+)", runs)
        self.assertEqual(refs, ["$rama"])
        self.assertEqual(paso(j, "cerrar")["env"].get("RAMA"), None)
        pr = next(p for p in j["steps"] if "RAMA" in (p.get("env") or {}))
        self.assertEqual(pr["env"]["RAMA"], "${{ steps.cerrar.outputs.rama }}")


class HumoSinClaves(unittest.TestCase):
    """T-677 (T-552): en `pull_request` el paso «Semáforo por territorio» recibe vacías las claves y el bucket de R2."""

    def test_semaforo_sin_claves_en_pull_request(self):
        d = yaml.safe_load((WF / "p00-campana.yml").read_text(encoding="utf-8"))
        paso = next(p for p in d["jobs"]["comprobar"]["steps"] if p.get("name") == "Semáforo por territorio")
        for clave in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "R2_ACCOUNT_ID", "R2_BUCKET"):
            v = paso["env"][clave]
            self.assertTrue(v.startswith("${{ github.event_name != 'pull_request' && ") and v.endswith(" || '' }}"), clave)
        # Ningún otro paso de la prueba de humo lee secretos: el de hechos reales solo corre fuera de `pull_request`.
        for p in d["jobs"]["comprobar"]["steps"]:
            if p.get("name") != "Semáforo por territorio" and "secrets." in yaml.safe_dump(p.get("env", {})):
                self.assertIn("github.event_name != 'pull_request'", p.get("if", ""), p.get("name"))


class Equivalencia(unittest.TestCase):
    """Sin lo que añade la 3c-i, los dos workflows son los de la 1.0.0 (fixture con sha256)."""

    def test_cadena(self):
        from tests import _t598b  # T-598b (cadena 1.8.0), la más reciente: se deshace la primera
        nuevo, viejo = _t591b.deshacer_cadena(_t628.deshacer_cadena(_t684.deshacer_cadena(_t694.deshacer_cadena(_t721.deshacer_cadena(_t598b.deshacer("p00-cadena", _t754.deshacer(__import__("tests._t655", fromlist=["x"]).deshacer(leer(WF / "p00-cadena.yml"))))))))), leer(fijo("p00-cadena_1.0.0.yml"))  # T-628; T-694; T-721; T-598b
        d = _t613.deshacer_cadena(copy.deepcopy(nuevo))  # T-613: funciones de la 00
        j = d["jobs"]
        del j["puerta_04"]
        del j["plan"]["outputs"]["modo"]
        p = paso(j["plan"], "plan")
        p["run"] = re.sub(r'(?m)^ *echo "modo=\$modo"\n', "", p["run"])
        j["cerrar_p20"]["steps"] = [s for s in j["cerrar_p20"]["steps"]
                                    if s.get("id") != "optim" and not str(s.get("uses", "")).startswith("actions/download-artifact")]
        j["cerrar_p30"]["needs"].remove("puerta_04")
        for nombre in ("cerrar_p10", "cerrar_p20", "cerrar_p30"):
            paso(j[nombre], "cerrar")["env"]["HUELLAS"] = paso(viejo["jobs"][nombre], "cerrar")["env"]["HUELLAS"]
        env = paso(j["cerrar_p30"], "cerrar")["env"]
        env["OBLIGATORIOS"], env["RESULTADOS"] = (paso(viejo["jobs"]["cerrar_p30"], "cerrar")["env"][k]
                                                  for k in ("OBLIGATORIOS", "RESULTADOS"))
        self.assertEqual(d, viejo)
        # control negativo: un cambio más no pasa
        d["jobs"]["p30"]["with"]["persist_state"] = False
        self.assertNotEqual(d, viejo)

    def test_campana(self):
        """Sin `--source-sha`, las salidas `sha`/`sanos` del cierre y la llamada a P40 por territorios (3c-ii), es la 1.0.0."""
        nuevo, viejo = leer(WF / "p00-campana.yml"), leer(fijo("p00-campana_1.0.0.yml"))
        texto = (WF / "p00-campana.yml").read_text(encoding="utf-8").split("\nname: ", 1)[1]
        self.assertEqual(texto.count('--source-sha "$GITHUB_SHA"'), 2)
        from tests import _t746b  # T-746b (P00 1.5.2): el estado se registra antes de salir por la publicación fallida
        from tests import _t599b  # T-599 (P00 1.5.3): «Ensayo en seco de la época» (la más nueva: se deshace primero)
        d = _t591a.deshacer(_t613.deshacer_campana(_t638.deshacer_campana(_t712.deshacer_campana(_t677.deshacer_campana(copy.deepcopy(_t721.deshacer_campana(_t746b.deshacer_campana(_t599b.deshacer_campana(nuevo)))))))))  # T-677; T-638; T-591a-1: paridad histórica; T-613; T-721
        j = d["jobs"]
        # T-717: la sonda de R2 de «Hechos de campaña» va por `aws_r2.py` (timeouts); se deshace aquí a la llamada `aws` de la 1.0.0
        hechos = next(x for x in j["comprobar"]["steps"] if str(x.get("name", "")).startswith("Hechos de campaña"))
        sonda = 'python3 motor/herramientas/aws_r2.py s3api list-objects-v2 --bucket "$R2_BUCKET" --max-items 1 >/dev/null 2>&1'
        self.assertIn(sonda, hechos["run"])
        hechos["run"] = re.sub(r"(?m)^ *# T-717:.*\n", "", hechos["run"]).replace(
            sonda, 'aws s3api list-objects-v2 --bucket "$R2_BUCKET" --max-items 1 \\\n'
                   '      --endpoint-url "https://$R2_ACCOUNT_ID.r2.cloudflarestorage.com" >/dev/null 2>&1')
        for nombre in ("cierre_main", "cierre_rama"):
            p = paso(j[nombre], "cerrar")
            p["run"] = p["run"].replace(' --source-sha "$GITHUB_SHA"', "")
        p = paso(j["cierre_main"], "cerrar")
        p["run"] = re.sub(r"(?m)^ *echo \"sanos=.*\n", "", p["run"])
        for k in ("sha", "sanos"):
            del j["cierre_main"]["outputs"][k]
        j["publicar"]["if"] = j["publicar"]["if"].replace(" && needs.cierre_main.outputs.sanos != ''", "")
        for k in ("que_publicar", "territorios", "ref"):
            del j["publicar"]["with"][k]
        # T-590 (1.1.0, D-235): formulario con nombres llanos y valores traducidos dentro del workflow; se deshace aquí sin
        # tocar nada más (las descripciones y valores nuevos los fija pruebas/tests/test_t379_3_p00_yaml.py).
        ent_nuevas, ent_viejas = d[True]["workflow_dispatch"]["inputs"], viejo[True]["workflow_dispatch"]["inputs"]
        self.assertEqual(list(ent_nuevas), list(ent_viejas))
        for k in ent_viejas:
            self.assertEqual({c: v for c, v in ent_nuevas[k].items() if c not in ("description", "default", "options")},
                             {c: v for c, v in ent_viejas[k].items() if c not in ("description", "default", "options")}, k)
        d[True]["workflow_dispatch"]["inputs"] = copy.deepcopy(ent_viejas)
        env = next(x for x in j["comprobar"]["steps"] if x.get("id") == "semaforo")["env"]
        env["ELECCION"] = "${{ github.event_name == 'pull_request' && '2026-11' || inputs.eleccion }}"
        env["MODO"] = "${{ github.event_name == 'pull_request' && 'solo comprobar' || inputs.modo }}"
        j["cadena"]["with"]["inicio"] = "${{ inputs.inicio }}"
        self.assertEqual(d, viejo)
        d["jobs"]["publicar"]["with"]["pagina_publicar"] = "Otra"  # control negativo
        self.assertNotEqual(d, viejo)


if __name__ == "__main__":
    unittest.main()
