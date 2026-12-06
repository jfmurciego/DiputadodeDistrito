#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba de los resultados oficiales del Congreso 2026-11-29 (T-753)
VERSIÓN: 1.0.0 · FECHA: 2026-12-06 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: la asignación de la convocatoria (RD 806/2026) tiene 52 circunscripciones y 350 escaños y coincide con las del extractor;
  el cuadre detecta una circunscripción con otros escaños. Cuando exista configuracion/resultados_oficiales_congreso_2026.csv
  (BOE de resultados, aún no publicado a 06-12), sus escaños por circunscripción suman 350 y son los de la asignación, y su JSON
  lleva el BOE y el sha256 del XML y del CSV. Sin ese CSV, esa parte se omite (nunca datos provisionales, D-183).
"""
import csv
import hashlib
import json
import sys
import unittest
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "herramientas"))
import resultados_oficiales_boe as b  # noqa: E402

CSV = ROOT / "configuracion/resultados_oficiales_congreso_2026.csv"


class Asignacion(unittest.TestCase):
    def test_52_circunscripciones_y_350_escanos(self):
        a = b.asignacion_2026()
        self.assertEqual(len(a), 52)
        self.assertEqual(sum(a.values()), 350)
        self.assertEqual(set(a), {c for c, _ in b.ORDEN})

    def test_cuadre_detecta_diferencia(self):
        a = b.asignacion_2026()
        filas = [[c, "x", e, "PP", 1, 0] for c, e in a.items()]
        self.assertEqual(b.cuadrar_asignacion(filas, a), [])
        filas[0][2] += 1
        self.assertEqual(len(b.cuadrar_asignacion(filas, a)), 1)
        self.assertTrue(b.cuadrar_asignacion(filas[1:], a))


@unittest.skipUnless(CSV.exists(), "BOE de resultados 2026 aún no cargado")
class Resultados(unittest.TestCase):
    def test_cuadra_con_la_asignacion(self):
        meta = json.loads(CSV.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(meta["sha256_csv"], hashlib.sha256(CSV.read_bytes()).hexdigest())
        self.assertRegex(meta["boe"], r"^BOE-A-2026-\d+$")
        self.assertEqual(len(meta["sha256_xml"]), 64)
        with open(CSV, encoding="utf-8", newline="") as f:
            filas = list(csv.DictReader(f))
        esc_prov, por_prov = {}, defaultdict(int)
        for r in filas:
            esc_prov[r["codigo"]] = int(r["escanos_circunscripcion"])
            por_prov[r["codigo"]] += int(r["escanos"])
        self.assertEqual(len(esc_prov), 52)
        self.assertEqual(sum(esc_prov.values()), 350)
        self.assertEqual(esc_prov, b.asignacion_2026())
        self.assertEqual(dict(por_prov), esc_prov)
        self.assertEqual({r["provincia"] for r in filas} & {"Girona", "Lleida", "Bizkaia", "Gipuzkoa", "Ourense"}, set())


if __name__ == "__main__":
    unittest.main()
