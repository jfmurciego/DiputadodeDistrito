#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba de los escaños autonómicos por época
VERSIÓN: 1.0.0 · FECHA: 2026-12-12 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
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


if __name__ == "__main__":
    unittest.main()
