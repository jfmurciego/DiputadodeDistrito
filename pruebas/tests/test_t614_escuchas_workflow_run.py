"""PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.1 · FECHA: 2026-12-01 · ESTADO: candidato · ANTERIOR: archivo/legacy/tests/test_t614_escuchas_workflow_run_v1.0.0_20261201.py
CAMBIOS 1.0.1: T-591a-3c: la 00 y la Legislatura se borran; sus aserciones se retiran con gemelo o motivo (ver documentacion/registro).
T-614: las escuchas `workflow_run` por nombre visible apuntan a workflows que existen, P90 escucha el `name:` real de
p00-campana.yml y los dos workflows retirados de la P00 ya no comparten nombre con ella."""
import pathlib
import unittest

import yaml

RAIZ = pathlib.Path(__file__).resolve().parents[2]
WF = RAIZ / ".github" / "workflows"


def _cargar():
    out = {}
    for f in sorted(WF.glob("*.yml")):
        d = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        out[f.name] = d
    return out


def _escuchas(d):
    on = d.get("on", d.get(True)) or {}
    if not isinstance(on, dict):
        return []
    return list((on.get("workflow_run") or {}).get("workflows") or [])


class EscuchasWorkflowRun(unittest.TestCase):
    def test_p90_escucha_el_nombre_real_de_p00_campana(self):
        wfs = _cargar()
        nombre = wfs["p00-campana.yml"]["name"]
        self.assertEqual(nombre, "P00 Campaña")
        self.assertIn(nombre, _escuchas(wfs["p90-automatico.yml"]))

    def test_ninguna_escucha_apunta_a_un_nombre_inexistente(self):
        wfs = _cargar()
        nombres = {d.get("name") for d in wfs.values()}
        for f, d in wfs.items():
            for n in _escuchas(d):
                self.assertIn(n, nombres, f"{f} escucha «{n}», que no es el name: de ningún workflow")

    def test_los_retirados_ya_no_existen_ni_se_escuchan(self):
        """T-591a-3c: la 00 antigua y la Legislatura se borraron; nadie escucha sus nombres de retirada ni los anteriores."""
        wfs = _cargar()
        self.assertNotIn("ejecucion-completa-proyecto.yml", wfs)
        self.assertNotIn("preparacion-legislatura-vigente.yml", wfs)
        escuchados = {n for d in wfs.values() for n in _escuchas(d)}
        for n in ("_P00 en retirada · 00 antigua", "_P00 en retirada · Legislatura", "00 Ejecución Completa del Proyecto"):
            self.assertNotIn(n, escuchados)
    # T-591a-3c: retirado `test_run_name_de_la_00_antigua_usa_el_nombre_nuevo` (función retirada con la 00: su run-name).


if __name__ == "__main__":
    unittest.main()
