"""T-268: la 00 rechaza al principio de «Planificar» los territorios del mapa de 350 (D-76).

T-591a-3b (D-245): mientras la 00 exista sus aserciones se quedan; GuardaTerritorio350P00 añade las equivalentes en la
P00 nueva (comprobación previa de p00-campana.yml: `campana_estado.comprobar`, causa `CONGRESO_350`).
"""
from __future__ import annotations

import os
import subprocess
import unittest
from pathlib import Path

import yaml

from ddd_core import territorio_ids as tids
from herramientas import campana_estado as ce
from herramientas.guarda_territorio_350 import es_territorio_350

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/ejecucion-completa-proyecto.yml"
PASO = "Rechazar territorios del mapa de 350"
P00 = ROOT / ".github/workflows/p00-campana.yml"  # T-591a-3b


def _pasos():
    wf = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    return wf["jobs"]["planificar"]["steps"]


# T-591a-3c: retirado `GuardaTerritorio350` (gemelo: GuardaTerritorio350P00, mismos cinco tests).



def _causas(territorios: str) -> dict[str, list[str]]:
    s = ce.comprobar(territorios, "vigente", root=ROOT)
    return {f["territorio"]: f["causas"] for f in s["territorios"]}


class GuardaTerritorio350P00(unittest.TestCase):
    def test_paso_rechaza_congreso_350_con_mensaje_accionable(self):
        causas = _causas("nac01-350")
        self.assertEqual(causas, {"nac01-350": ["CONGRESO_350"]})
        self.assertIn("CONGRESO_350", ce.ROJO)

    def test_paso_rechaza_id_congreso350(self):
        s = ce.comprobar("congreso350_soria", "vigente", root=ROOT)
        self.assertEqual([f["causas"] for f in s["territorios"]], [["CONGRESO_350"]])
        self.assertEqual(s["lanzados"], [])

    def test_paso_admite_territorios_del_motor(self):
        causas = _causas("nac01, aut08, nac42, aut14")  # Álava, Castilla-La Mancha, nac42, Región de Murcia
        for t, c in causas.items():
            with self.subTest(t=t):
                self.assertNotIn("CONGRESO_350", c)

    def test_todas_las_opciones_350_del_selector_se_rechazan_y_las_demas_no(self):
        provincias = [c for c in tids.tabla() if c.startswith("nac")]
        self.assertEqual(len(provincias), 52)
        for c in provincias:
            with self.subTest(c=c):
                self.assertTrue(tids.es_variante_350(f"{c}-350"))
                self.assertFalse(tids.es_variante_350(c))
                nombre = tids.territorio(c).nombre_es
                self.assertTrue(es_territorio_350(f"Congreso 350 {nombre}"))
                self.assertFalse(es_territorio_350(f"Congreso {nombre}"))

    def test_guarda_es_el_primer_paso_tras_el_checkout_y_sin_condicion(self):
        wf = yaml.safe_load(P00.read_text(encoding="utf-8"))
        nombres = [p.get("name") for p in wf["jobs"]["comprobar"]["steps"]]
        self.assertLess(nombres.index("Una campaña a la vez (D-147)"), nombres.index("Semáforo por territorio"))
        cadena = wf["jobs"]["cadena"]
        self.assertEqual(cadena["needs"], "comprobar")
        self.assertIn("needs.comprobar.outputs.matriz", cadena["strategy"]["matrix"]["territorio"])


if __name__ == "__main__":
    unittest.main()
