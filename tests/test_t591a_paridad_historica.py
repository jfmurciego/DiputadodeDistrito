# PROYECTO: Diputado de Distrito
# CLASE: test de paridad histórica de «P00 Campaña» (p00-campana.yml) con el Gestor
# VERSIÓN: 1.0.0 · FECHA: 2026-12-01 · ESTADO: candidato
# ANTERIOR: ninguna (fichero nuevo)
# MOTIVO: T-591a-1 (D-241): antes de retirar el Gestor, cada ejecución histórica de los últimos 30 días
#   (API de ejecuciones de gestor-campanas.yml, 08-09/11) tiene su equivalente en la P00 nueva. Se ejecutan los bloques
#   de shell reales del workflow bajo `bash -eo pipefail` (plan en seco y «resultado»), con controles negativos.
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github" / "workflows" / "p00-campana.yml"

# Claves de las generales (literal, BOE/Interior): opción del botón → clave del paso A.
CLAVES = {"generales 2019-11": "201911", "generales 2019-04": "201904", "generales 2016": "201606",
          "generales 2015": "201512", "generales 2011": "201111"}

# Ejecuciones históricas del Gestor en los 30 días previos al 01-12 (jobs «Histórico … <clave> …»):
# (fecha del run, clave, territorios en la P00 nueva).
EJECUCIONES_30_DIAS = [
    ("2026-11-09T23:58", "generales 2019-04", "todos"),
    ("2026-11-09T23:57", "generales 2016", "todos"),
    ("2026-11-09T23:57", "generales 2015", "todos"),
    ("2026-11-09T20:27", "generales 2011", "todos"),
    ("2026-11-09T17:24", "generales 2019-11", "todos"),
    ("2026-11-09T17:15", "generales 2019-11", "nac22"),
]


def _wf():
    return yaml.safe_load(WF.read_text(encoding="utf-8"))


def _paso(job, paso_id=None, nombre=None):
    for p in _wf()["jobs"][job]["steps"]:
        if (paso_id and p.get("id") == paso_id) or (nombre and p.get("name") == nombre):
            return p["run"]
    raise AssertionError(f"paso no encontrado en {job}")


def _bash(script, env):
    tmp = Path(tempfile.mkdtemp())
    try:
        out, summ = tmp / "out", tmp / "summary"
        out.write_text(""), summ.write_text("")
        e = {**os.environ, "GITHUB_OUTPUT": str(out), "GITHUB_STEP_SUMMARY": str(summ), **env}
        r = subprocess.run(["bash", "-eo", "pipefail", "-c", script], cwd=tmp, env=e, capture_output=True, text=True,
                           timeout=600)
        salidas = dict(l.split("=", 1) for l in out.read_text().splitlines() if "=" in l)
        return r.returncode, salidas, r.stdout + r.stderr
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _plan(eleccion, territorios, modo="Comprobar y lanzar", rama="main", publicar="no"):
    # el bloque llama a motor/herramientas/… con ruta relativa: se ejecuta desde la raíz con un enlace
    script = f'cd "{ROOT}"\n' + _paso("historico_plan", paso_id="plan").replace(
        "plan.json", '"$TMPP/plan.json"').replace("plan.md", '"$TMPP/plan.md"').replace(
        "filas.json", '"$TMPP/filas.json"').replace("pruebas.json", '"$TMPP/pruebas.json"').replace(
        "resto.json", '"$TMPP/resto.json"')
    with tempfile.TemporaryDirectory() as d:
        return _bash(script, {"ELECCION": eleccion, "TERRITORIOS": territorios, "MODO": modo, "GITHUB_REF_NAME": rama,
                              "PUBLICAR": publicar, "TMPP": d})


@unittest.skipUnless(shutil.which("jq"), "jq no está instalado")
class ParidadHistorica(unittest.TestCase):
    def test_botón_ofrece_las_cinco_generales(self):
        opciones = _wf()[True]["workflow_dispatch"]["inputs"]["eleccion"]["options"]
        self.assertEqual(opciones, ["legislatura vigente", *CLAVES])

    def test_cada_ejecucion_de_30_dias_tiene_equivalente(self):
        for fecha, eleccion, territorios in EJECUCIONES_30_DIAS:
            with self.subTest(fecha=fecha, eleccion=eleccion, territorios=territorios):
                rc, out, log = _plan(eleccion, territorios)
                self.assertEqual(rc, 0, log)
                prueba = json.loads(out["historico_prueba"])["include"]
                self.assertEqual(len(prueba), 1)
                self.assertEqual(prueba[0]["clave"], CLAVES[eleccion])
                if territorios == "nac22":
                    self.assertEqual(prueba[0]["territorio"], "nac22")
                    self.assertNotIn("historico_resto", out)
                else:
                    resto = json.loads(out["historico_resto"])["include"]
                    self.assertGreater(len(resto), 0)
                    self.assertTrue(all(f["clave"] == CLAVES[eleccion] for f in resto))

    def test_congreso_equivale_a_todos(self):
        _, a, _ = _plan("generales 2019-11", "congreso")
        _, b, _ = _plan("generales 2019-11", "todos")
        self.assertEqual(a, b)

    def test_solo_comprobar_no_lanza(self):
        rc, out, log = _plan("generales 2016", "nac43", modo="Solo comprobar")
        self.assertEqual(rc, 0, log)
        self.assertEqual(out, {})

    def test_negativo_lanzar_fuera_de_main(self):
        rc, out, _ = _plan("generales 2016", "nac43", rama="otra")
        self.assertEqual(rc, 21)
        self.assertEqual(out, {})

    def test_negativo_publicar_no_admitido(self):
        rc, out, _ = _plan("generales 2016", "nac43", publicar="sí")
        self.assertNotEqual(rc, 0)
        self.assertEqual(out, {})

    def test_comunidad_son_sus_provincias(self):
        # como en el Gestor: una comunidad se resuelve a sus provincias (Extremadura: Badajoz 06 y Cáceres 10)
        rc, out, log = _plan("generales 2016", "aut11")
        self.assertEqual(rc, 0, log)
        filas = json.loads(out["historico_prueba"])["include"] + json.loads(out["historico_resto"])["include"]
        self.assertEqual(sorted(f["provincia"] for f in filas), ["06", "10"])

    def test_negativo_codigo_inexistente(self):
        rc, out, _ = _plan("generales 2016", "xyz99")
        self.assertNotEqual(rc, 0)
        self.assertEqual(out, {})


class ResultadoHistorico(unittest.TestCase):
    def _resultado(self, **env):
        base = {"COMPROBAR": "success", "LANZAR": "", "HISTORICO": "true", "MODO_BOTON": "Comprobar y lanzar",
                "H_PLAN": "success", "H_PRUEBA": "success", "H_RESTO": "success", "H_RESTO2": "skipped"}
        rc, _, log = _bash(_paso("resultado", nombre="Resultado de la campaña"), {**base, **env})
        return rc, log

    def test_verde(self):
        self.assertEqual(self._resultado()[0], 0)

    def test_solo_comprobar_verde(self):
        self.assertEqual(self._resultado(MODO_BOTON="Solo comprobar", H_PRUEBA="skipped", H_RESTO="skipped")[0], 0)

    def test_negativos(self):
        for k, v in (("H_PLAN", "failure"), ("H_PRUEBA", "failure"), ("H_PRUEBA", "skipped"), ("H_RESTO", "failure"),
                     ("H_RESTO2", "cancelled"), ("COMPROBAR", "failure")):
            with self.subTest(k=k, v=v):
                self.assertEqual(self._resultado(**{k: v})[0], 1)

    def test_vigente_no_entra_en_la_rama_historica(self):
        rc, log = self._resultado(HISTORICO="false", LANZAR="false")
        self.assertEqual(rc, 0, log)
        self.assertIn("Solo comprobar", log)


class CredencialesPasoA(unittest.TestCase):
    """El paso A (historico_campana.py) lee su token de GH_TOKEN o GITHUB_TOKEN: cada job histórico debe darlo."""

    def _tokens_que_lee(self):
        import re
        src = (ROOT / "motor/herramientas" / "historico_campana.py").read_text(encoding="utf-8")
        nombres = set(re.findall(r"os\.environ\.get\(\"([A-Z_]+)\"", src))
        tokens = {n for n in nombres if n.endswith("TOKEN")}
        self.assertEqual(tokens, {"GH_TOKEN", "GITHUB_TOKEN"})  # si cambia, revisar los jobs
        return tokens

    def _faltan(self, wf):
        tokens = self._tokens_que_lee()
        return [j for j in ("historico_prueba", "historico", "historico_2")
                if not tokens & set(wf["jobs"][j].get("env") or {})]

    def test_cada_job_historico_da_el_token(self):
        wf = _wf()
        self.assertEqual(self._faltan(wf), [])
        for j in ("historico_prueba", "historico", "historico_2"):
            self.assertEqual(wf["jobs"][j]["env"]["GH_TOKEN"], "${{ github.token }}", j)
            self.assertIn("historico_campana.py ejecutar", wf["jobs"][j]["steps"][-2]["run"], j)

    def test_negativo_sin_token(self):
        wf = _wf()
        del wf["jobs"]["historico"]["env"]["GH_TOKEN"]
        self.assertEqual(self._faltan(wf), ["historico"])


class Estructura(unittest.TestCase):
    def test_vigente_conserva_semaforo_y_cadena(self):
        jobs = _wf()["jobs"]
        sem = next(p for p in jobs["comprobar"]["steps"] if p.get("id") == "semaforo")
        self.assertIn("inputs.eleccion == 'legislatura vigente'", sem["if"])
        self.assertIn("needs.comprobar.outputs.lanzar == 'true'", jobs["cadena"]["if"])
        for j in ("historico_plan", "historico_prueba", "historico", "historico_2"):
            self.assertEqual(jobs[j]["permissions"], {"contents": "read"}, j)
        self.assertIn("inputs.eleccion != 'legislatura vigente'", jobs["historico_plan"]["if"])


if __name__ == "__main__":
    unittest.main()
