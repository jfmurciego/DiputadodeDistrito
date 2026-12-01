"""T-268: la P00 rechaza al principio los territorios del mapa de 350 (D-76).

T-591a-3b (D-245): las aserciones se leían en el paso «Rechazar territorios del mapa de 350» de «Planificar» de la 00
antigua (ejecucion-completa-proyecto.yml, en retirada). Hoy esa guarda vive en la comprobación previa de la P00 nueva
(p00-campana.yml, job «Comprobación previa»: `herramientas/campana_estado.py comprobar`), que pone en rojo
`CONGRESO_350` cada variante de 350 antes de la cadena; solo lo no rojo pasa a la matriz de `p00-cadena.yml`.
La guarda `herramientas/guarda_territorio_350.py` sigue siendo la de los nombres humanos.
"""
from __future__ import annotations

import unittest
from pathlib import Path

import yaml

from ddd_core import territorio_ids as tids
from herramientas import campana_estado as ce
from herramientas.guarda_territorio_350 import es_territorio_350

ROOT = Path(__file__).resolve().parents[1]
P00 = ROOT / ".github/workflows/p00-campana.yml"


def _causas(territorios: str) -> dict[str, list[str]]:
    s = ce.comprobar(territorios, "vigente", root=ROOT)
    return {f["territorio"]: f["causas"] for f in s["territorios"]}


class GuardaTerritorio350(unittest.TestCase):
    def test_paso_rechaza_congreso_350_con_mensaje_accionable(self):
        causas = _causas("nac01-350")
        self.assertEqual(causas, {"nac01-350": ["CONGRESO_350"]})
        self.assertIn("CONGRESO_350", ce.ROJO)

    def test_paso_rechaza_id_congreso350(self):
        s = ce.comprobar("congreso350_soria", "vigente", root=ROOT)
        self.assertEqual([f["causas"] for f in s["territorios"]], [["CONGRESO_350"]])
        self.assertEqual(s["lanzados"], [])

    def test_paso_admite_territorios_del_motor(self):
        causas = _causas("nac01, aut08, nac42, aut14")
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
