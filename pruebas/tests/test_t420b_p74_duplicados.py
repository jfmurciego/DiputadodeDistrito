# -*- coding: utf-8 -*-
"""T-420b: P74 Listar pasa `--duplicados --json` y sube el JSON; el resto de P70 no cambia (control contra la copia 1.1.1)."""
import copy
import hashlib
import unittest
from pathlib import Path

import yaml
from tests import _t598a  # T-598a

ROOT = Path(__file__).resolve().parents[2]
WF = ROOT / ".github/workflows/p70-archivo.yml"
ANT = ROOT / "pruebas/tests/fixtures/t420b_workflows/p70-archivo_1.1.1.yml"  # copia congelada (en CI no hay archivo/legacy/)
HUELLA = "5344fc2feb71e26e605df323af8f08e5e6794d80481fa277024518f053e8abc1"


def carga(p):
    d = _t598a.deshacer_auto(yaml.safe_load(p.read_text(encoding="utf-8")))
    if p == WF:  # T-379 PR 2a: el workflow vigente, sin el entorno `registro` (su equivalencia: test_t379_2a_entorno_registro)
        from tests._t379_2a import deshacer as sin_2a
        d = sin_2a("p70-archivo", d)
        from tests import _t443  # T-443 (p70 1.1.7): el resumen de P75 imprime la clave de `clave_informe`
        d = _t443.deshacer(d)
        from tests import _t670, _t747a, _t79ref  # T-670 (p70 1.3.0): sin la acción P76; T-747a (1.6.0): sin la P77
        d = _t670.deshacer(_t747a.deshacer(_t79ref.deshacer_con_p78(d)))
    return d


class P74Duplicados(unittest.TestCase):
    def setUp(self):
        self.w = carga(WF)
        self.j = self.w["jobs"]["listar"]

    def test_llamada_y_artefacto(self):
        run = "\n".join(s.get("run", "") for s in self.j["steps"])
        self.assertIn("python3 motor/herramientas/listar_r2.py --duplicados --json salida_p74/duplicados_r2.json", run)
        subida = [s for s in self.j["steps"] if str(s.get("uses", "")).startswith("actions/upload-artifact@")]
        subida = [x for x in subida if x["with"]["name"].startswith("p74-duplicados-")]
        self.assertEqual(1, len(subida))
        self.assertEqual("p74-duplicados-${{ github.run_id }}", subida[0]["with"]["name"])
        self.assertEqual("salida_p74/duplicados_r2.json", subida[0]["with"]["path"])
        self.assertEqual({"contents": "read"}, self.j["permissions"])
        self.assertNotIn("concurrency", self.j)
        for prohibido in ("rm ", "delete", "put-object", "s3 cp", "git push", "--ejecutar"):
            self.assertNotIn(prohibido, run)

    def test_resto_del_workflow_no_cambia(self):
        self.assertEqual(HUELLA, hashlib.sha256(ANT.read_bytes()).hexdigest())
        a = carga(ANT)
        on_a, on_w = (a["on"] if "on" in a else a[True]), copy.deepcopy(self.w["on"] if "on" in self.w else self.w[True])
        # T-427 (P70 1.1.3): solo cambian las descripciones de `territorios` y `eleccion` (P75 de los aut); las fija pruebas/tests/test_t427_p75_aut.py
        for k in ("territorios", "eleccion"):
            on_w["workflow_dispatch"]["inputs"][k]["description"] = on_a["workflow_dispatch"]["inputs"][k]["description"]
        self.assertEqual(on_a, on_w)
        self.assertEqual(a.get("permissions"), self.w.get("permissions"))
        self.assertEqual(set(a["jobs"]), set(self.w["jobs"]))
        for n in a["jobs"]:
            if n != "listar":
                self.assertEqual(a["jobs"][n], self.w["jobs"][n], n)
        self.assertEqual({k: v for k, v in a["jobs"]["listar"].items() if k != "steps"},
                         {k: v for k, v in self.j.items() if k != "steps"})
        self.assertEqual(a["jobs"]["listar"]["steps"][0], self.j["steps"][0])

    def test_control_negativo(self):
        j = carga(WF)
        j["jobs"]["archivar_r2"]["timeout-minutes"] = 1
        self.assertNotEqual(carga(WF)["jobs"]["archivar_r2"], j["jobs"]["archivar_r2"])


if __name__ == "__main__":
    unittest.main()
