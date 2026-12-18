#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba de los votos por época de una comunidad autónoma (piloto Castilla y León 2019-11)
VERSIÓN: 1.0.0 · FECHA: 2026-12-17 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: sin red ni geometría; comprueba la puerta y que cada comunidad LISTA de 2019-11 tiene un MANIFEST del paso B que fija sus ficheros.
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
sys.path.insert(0, str(ROOT / "motor"))
import contrato_epoca_autonomica as cea  # noqa: E402
import electoral_epoca_autonomica as eea  # noqa: E402


class Puerta(unittest.TestCase):
    def test_pasa_con_m07_pass_y_k(self):
        p = eea.puerta("aut07", "2019-11", 81, {"status": "PASS", "ddd_unassigned_votes": 10, "source_votes": 100000}, 81)
        self.assertEqual(p["estado"], "PASS")

    def test_falla_por_perdidos_k_o_m07(self):
        base = {"status": "PASS", "ddd_unassigned_votes": 10, "source_votes": 100000}
        self.assertEqual(eea.puerta("a", "e", 81, {**base, "ddd_unassigned_votes": 101}, 81)["estado"], "FAIL")  # 0,101 %
        self.assertEqual(eea.puerta("a", "e", 81, base, 80)["estado"], "FAIL")
        self.assertEqual(eea.puerta("a", "e", 81, {**base, "status": "FAIL"}, 81)["estado"], "FAIL")
        self.assertEqual(eea.puerta("a", "e", 81, {"status": "PASS"}, 81)["estado"], "FAIL")  # sin cifras no pasa


class Manifiestos(unittest.TestCase):
    def test_cada_comunidad_lista_tiene_manifiesto_con_todas_sus_rutas(self):
        c = json.loads((cea.SALIDA_DIR / "contrato_2019_11.json").read_text(encoding="utf-8"))["comunidades"]
        listas = [k for k, v in c.items() if v["estado"] == "LISTA"]
        self.assertTrue(listas)
        for k in listas:
            v = c[k]
            m = eea.manifiesto_del_paso_b(v["eleccion_autonomica"].replace("-", ""), v["votos"]["sekzioa"])
            self.assertTrue(all(len(m["fuentes"]["observatorio"][r]) == 64 for r in v["votos"]["sekzioa"]), k)

    def test_sin_manifiesto_falla_cerrado(self):
        with self.assertRaises(eea.ErrorContrato):
            eea.manifiesto_del_paso_b("209901", ["sekzioa/07-209901/05.json"])


if __name__ == "__main__":
    unittest.main()
