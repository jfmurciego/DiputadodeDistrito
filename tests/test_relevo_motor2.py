"""T-234 (D-82, D-84): relevo formal. motor2 («Deslinde 1.0») por defecto en la 00, P30 y el Gestor; m05 solo expreso y con aviso.

Solo stdlib + PyYAML: ejecuta con bash la comprobación del interruptor del paso «Resolver fases necesarias» de la 00."""
from __future__ import annotations

import subprocess
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github" / "workflows"


def _wf(nombre):
    return yaml.safe_load((WF / nombre).read_text(encoding="utf-8"))


# T-591a-3c: retirado `InterruptorDeLa00` (por diseño, D-82 y D-252: la P00 fija motor2; el interruptor m05 de la 00 se retira).


class DefectosYCallers(unittest.TestCase):
    # T-591a-3c: retirado `DefectosYCallers.test_la_cadena_electoral_hereda_motor2` (gemelo: tests.test_t613b_cobertura_p00.EntradasDeLaCadena.test_p20_con_deslinde_y_el_canonico).

    def test_la_02_pasa_motor2_al_reutilizable_y_a_la_seleccion(self):
        texto = (WF / "p20-distritos.yml").read_text(encoding="utf-8")
        self.assertNotIn("inputs.motor || 'm05'", texto)
        self.assertIn("DDD_MOTOR: ${{ inputs.motor || 'motor2' }}", texto)

    # test_el_modo_matriz_del_gestor_pasa_el_motor_de_forma_expresa: retirado en T-591a-2 (función retirada, sin uso en 30 días: modo matriz).

    def test_el_gestor_2_lanza_la_00_con_motor2(self):
        from herramientas import legislatura_vigente as lv  # noqa: PLC0415
        enviados = []
        orig = lv.dispatch
        lv.dispatch = lambda wf, inputs: enviados.append((wf, inputs))
        try:
            t = lv.Territorio({"territory_id": "huesca", "selector_00": "Huesca", "accion": "reutilizar"},
                              "Canónico", lambda *_: None)
            t.start()
        finally:
            lv.dispatch = orig
        self.assertEqual(enviados[0][0], "ejecucion-completa-proyecto.yml")
        self.assertEqual(enviados[0][1]["motor"], "motor2")
        self.assertEqual([lv.motor_00(a) for a in ("Canónico", "GerryChain", "GerryChain 50")], ["motor2", "m05", "m05"])


if __name__ == "__main__":
    unittest.main()
