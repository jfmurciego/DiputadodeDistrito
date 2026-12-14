#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba de los escaños autonómicos por época
VERSIÓN: 1.2.0 · FECHA: 2026-12-14 · ESTADO: candidato
CAMBIOS: 1.2.0: las 35 elecciones del plan están en la tabla fijada (aut03, aut04 y aut05 tras el run 49258285272); Asturias se fija en la tabla.
CAMBIOS: 1.1.0: provincia con varias circunscripciones (aut03, aut04, aut05 fallaban en el run 49252737630) y tabla fijada `escanos_autonomicas.csv` (24 elecciones que cuadran).
ANTERIOR: archivo/legacy/tests/test_escanos_autonomicas_v1.1.0_20261214.py
ANTERIOR (1.1.0): archivo/legacy/tests/test_escanos_autonomicas_v1.0.0_20261214.py
FUNCIÓN: sin red; usa el fichero del Observatorio versionado (Castilla-La Mancha 2023, 33 escaños).
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import escanos_autonomicas as ea  # noqa: E402

FICHERO = ROOT / "datos/fuentes/observatorio_autonomicas/hauteskundea_08-202305.json"


class Escanos(unittest.TestCase):
    def test_clm_2023(self):
        k, prov = ea.escanos_de(FICHERO.read_bytes())
        self.assertEqual(k, 33)
        self.assertEqual(prov, {"45": 9, "02": 7, "13": 7, "16": 5, "19": 5})

    def test_total_distinto_de_provincias_falla(self):
        d = json.loads(FICHERO.read_text(encoding="utf-8"))
        d["eserlekuak"][0][1] += 1
        with self.assertRaises(ValueError):
            ea.escanos_de(json.dumps(d).encode("utf-8"))

    def test_plan_cubre_las_elecciones_aplicables(self):
        p = ea.plan()
        self.assertTrue(p)
        self.assertEqual(len({(f["comunidad"], f["eleccion"]) for f in p}), len(p))
        self.assertIn("hauteskundea/07-201905.json", {f["fichero"] for f in p})
        self.assertTrue(all(f["fichero"].startswith("hauteskundea/") for f in p))

    def test_varias_circunscripciones_en_una_provincia(self):
        d = {"eserlekuak": [[0, 30], [1, 15]],
             "barrutiak": [["Oriente", "33", [[0, 10], [1, 5]]], ["Centro", "33", [[0, 15], [1, 5]]], ["Occidente", "33", [[0, 5], [1, 5]]]]}
        k, prov = ea.escanos_de(json.dumps(d).encode("utf-8"))
        self.assertEqual((k, sum(prov.values())), (45, 45))
        self.assertEqual(prov["33/Centro"], 20)

    def test_varias_circunscripciones_sin_nombre_se_acumulan(self):
        d = {"eserlekuak": [[0, 59]], "barrutiak": [["", "07", [[0, 33]]], ["", "07", [[0, 12]]], ["", "07", [[0, 14]]]]}
        self.assertEqual(ea.escanos_de(json.dumps(d).encode("utf-8")), (59, {"07": 59}))

    def test_total_distinto_con_circunscripciones_falla(self):
        d = {"eserlekuak": [[0, 60]], "barrutiak": [["", "35", [[0, 8]]], ["", "35", [[0, 15]]]]}
        with self.assertRaises(ValueError):
            ea.escanos_de(json.dumps(d).encode("utf-8"))


class TablaFijada(unittest.TestCase):
    def filas(self):
        import csv
        with (ROOT / "motor/configuracion/historico_epoca/escanos_autonomicas.csv").open(encoding="utf-8") as fh:
            return list(csv.DictReader(fh))

    def test_cada_fila_es_una_eleccion_del_plan_con_su_huella_fijada(self):
        plan = {(f["comunidad"], f["eleccion"]): f for f in ea.plan()}
        for r in self.filas():
            p = plan[(r["comunidad"], r["eleccion"])]
            self.assertEqual(r["fichero"], p["fichero"])
            self.assertEqual(r["sha256"], p["huella_fijada"])
            self.assertEqual(r["huella_fijada"], "si")

    def test_la_tabla_cubre_todo_el_plan(self):
        self.assertEqual({(r["comunidad"], r["eleccion"]) for r in self.filas()}, {(f["comunidad"], f["eleccion"]) for f in ea.plan()})
        self.assertEqual(len(self.filas()), 35)

    def test_circunscripciones_conocidas(self):
        k = {(r["comunidad"], r["eleccion"]): int(r["k"]) for r in self.filas()}
        self.assertEqual((k[("aut03", "2019-05")], k[("aut04", "2019-05")]), (45, 59))
        self.assertEqual((k[("aut05", "2015-05")], k[("aut05", "2019-05")]), (60, 70))   # Canarias sube a 70 en 2019

    def test_valores_conocidos(self):
        k = {(r["comunidad"], r["eleccion"]): int(r["k"]) for r in self.filas()}
        self.assertEqual(k[("aut07", "2015-05")], 84)
        self.assertEqual(k[("aut07", "2019-05")], 81)     # Castilla y León baja de 84 a 81 en 2019
        self.assertEqual(k[("aut13", "2019-05")], 132)    # Madrid sube de 129 a 132
        self.assertEqual(k[("aut09", "2017-12")], 135)


if __name__ == "__main__":
    unittest.main()
