"""T-713: la CI de PR deja viva una sola run por PR y no ocupa más de N runners de suite.

Fallo de hoy (03-12, 11:38): cada push a una PR lanzaba una run nueva y la anterior seguía viva (t704 y t711, 4 runs
cada una), porque los grupos por job solo cancelan jobs que ya llegaron a su grupo. Aquí se evalúa la fórmula real del
grupo de workflow con un modelo mínimo de la regla de GitHub (misma clave + cancel-in-progress cancela la run viva) y se
repite el escenario «dos pushes seguidos» con el YAML anterior (sin concurrencia: dos vivas) y con el actual (una).
No se puede ejecutar en local contra GitHub: el test verifica el YAML y el modelo; la PR lo dice.
"""
import re
import unittest
from pathlib import Path

import yaml

WF = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "p90-automatico.yml"
TOPE_RUNNERS_SUITE = 3  # N justificado en la cabecera 1.8.1: 6 grupos de ~8 min en 2 tandas (~16 min) y 3 de 6 runners libres para las P00


def cargar():
    return yaml.safe_load(WF.read_text(encoding="utf-8"))


def _fmt(plantilla, *a):
    return re.sub(r"\{(\d)\}", lambda m: str(a[int(m.group(1))]), plantilla)


def grupo(workflow, evento, accion, pr=None, run_id=1):
    """Evalúa `concurrency.group` del workflow (subconjunto de expresiones: ==, &&, ||, contains, fromJSON, format)."""
    c = workflow.get("concurrency")
    if not c:
        return None
    expr = c["group"].strip()
    assert expr.startswith("${{") and expr.endswith("}}"), expr
    expr = expr[3:-2].strip()
    expr = expr.replace("&&", " and ").replace("||", " or ")
    expr = expr.replace("github.event_name", "EVT").replace("github.event.action", "ACC")
    expr = expr.replace("github.event.pull_request.number", "PR").replace("github.run_id", "RUN")
    expr = expr.replace("fromJSON", "_json").replace("contains(", "_contains(").replace("format(", "_fmt(")
    import json
    ctx = {"EVT": evento, "ACC": accion, "PR": pr, "RUN": run_id, "_json": json.loads,
           "_contains": lambda a, b: b in a, "_fmt": _fmt}
    return eval(expr, {"__builtins__": {}}, ctx)  # noqa: S307 - expresión del propio YAML del repositorio


def vivas(workflow, eventos):
    """eventos: [(evento, accion, pr)] en orden de llegada. Devuelve los índices de las runs que siguen vivas."""
    vivas_, grupos = [], {}
    for i, (evt, acc, pr) in enumerate(eventos):
        g = grupo(workflow, evt, acc, pr, run_id=1000 + i)
        if g is not None and workflow["concurrency"].get("cancel-in-progress") is True and g in grupos:
            vivas_.remove(grupos[g])
        if g is not None:
            grupos[g] = i
        vivas_.append(i)
    return vivas_


class ConcurrenciaPorPR(unittest.TestCase):
    def test_existe_concurrencia_de_workflow_con_cancelacion(self):
        c = cargar()["concurrency"]
        self.assertIs(c["cancel-in-progress"], True)
        self.assertIn("ddd-pr-{0}-ci", c["group"])
        self.assertIn("github.event.pull_request.number", c["group"])

    def test_dos_pushes_seguidos_a_una_pr_dejan_una_run(self):
        dos_pushes = [("pull_request", "synchronize", 1301), ("pull_request", "synchronize", 1301)]
        d = cargar()
        sin = dict(d)
        sin.pop("concurrency")  # el workflow de antes del arreglo: reproduce el fallo de hoy
        self.assertEqual(vivas(sin, dos_pushes), [0, 1])
        self.assertEqual(vivas(d, dos_pushes), [1])  # solo la del último HEAD

    def test_cuatro_pushes_dejan_solo_la_ultima(self):
        self.assertEqual(vivas(cargar(), [("pull_request", "synchronize", 7)] * 3 + [("pull_request", "reopened", 7)]), [3])

    def test_no_cancela_push_a_main_ni_otras_pr_ni_revisor(self):
        d = cargar()
        evs = [
            ("push", None, None), ("push", None, None),                # dos push a main: cada una con su grupo (los jobs cancelan aparte)
            ("pull_request", "synchronize", 11), ("pull_request", "synchronize", 12),  # otra PR
            ("schedule", None, None), ("repository_dispatch", "fusionar", None),
            ("pull_request", "labeled", 11), ("pull_request", "ready_for_review", 11),  # revisor de la PR 11
        ]
        self.assertEqual(vivas(d, evs), list(range(len(evs))))

    def test_push_a_pr_no_cancela_la_run_del_revisor_ni_viceversa(self):
        d = cargar()
        self.assertEqual(vivas(d, [("pull_request", "labeled", 5), ("pull_request", "synchronize", 5)]), [0, 1])
        self.assertEqual(vivas(d, [("pull_request", "synchronize", 5), ("pull_request", "labeled", 5)]), [0, 1])


def evaluar(expr, evento):
    e = expr.strip()
    assert e.startswith("${{") and e.endswith("}}"), e
    e = e[3:-2].strip().replace("&&", " and ").replace("||", " or ").replace("github.event_name", "EVT")
    return eval(e, {"__builtins__": {}}, {"EVT": evento})  # noqa: S307 - expresión del propio YAML del repositorio


class TopeDeRunners(unittest.TestCase):
    def test_suite_limita_solo_en_pull_request(self):
        e = cargar()["jobs"]["suite"]["strategy"]
        n = len(e["matrix"]["grupo"])
        mp = e["max-parallel"]
        self.assertEqual(evaluar(mp, "pull_request"), TOPE_RUNNERS_SUITE)
        self.assertLess(TOPE_RUNNERS_SUITE, n)  # si no, no limita nada
        for evento in ("push", "schedule", "workflow_run", "repository_dispatch"):
            self.assertGreaterEqual(evaluar(mp, evento), n, evento)  # push a main y nocturna: todo el paralelo (CI_MAIN_EN_CURSO)

    def test_n_se_declara_una_sola_vez(self):
        self.assertEqual(len(re.findall(r"(?m)^\s+max-parallel:", WF.read_text(encoding="utf-8"))), 1)


if __name__ == "__main__":
    unittest.main()
