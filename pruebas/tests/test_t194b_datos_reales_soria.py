#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-194b · datos reales mínimos de Soria en la CI (Congreso, K=2): secciones, población y grafo oficiales (INE 2023) y un plan real.

VERSIÓN: 1.0.0
Solo stdlib + PyYAML. El conjunto (pruebas/tests/fixtures/t194b_soria_real/, ≈ 80 KB) lleva su fuente y sha256 en FUENTE.json. Valores
esperados de fuentes independientes: el contrato (población total y número de secciones del baseline oficial) y el plan
publicado por el run de Actions; nada se recalcula como lo hace el código.
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ddd_motor2.adaptadores import problema_y_plan  # noqa: E402
from ddd_motor2.reglas import Criterio, Reglas  # noqa: E402
from herramientas.certificador_exacto import juzgar  # noqa: E402

F = ROOT / "pruebas/tests" / "fixtures" / "t194b_soria_real"
CONTRATO = ROOT / "motor/territorios" / "congreso350_soria" / "config" / "congreso350_soria_2025.yaml"
COLUMNAS = ["CUSEC_KEY", "district_id", "section_pop", "CPRO", "CUMUN"]


def _cfg():
    return yaml.safe_load(CONTRATO.read_text(encoding="utf-8"))


def _filas(nombre):
    with open(F / nombre, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _juzgar(plan_por_seccion, tmp):
    """Compone el CSV que lee el adaptador (secciones reales + plan) y pasa el certificador independiente."""
    cfg = _cfg()
    sec = {r["seccion"]: r for r in _filas("secciones.csv")}
    destino = Path(tmp) / "comp.csv"
    with open(destino, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(COLUMNAS)
        for s, r in sec.items():
            w.writerow([s, plan_por_seccion[s], r["poblacion_2023"], r["provincia"], r["municipio"]])
    problema, plan, _ = problema_y_plan(destino, F / "grafo.json", cfg)
    return problema, juzgar(problema, Reglas.desde_contrato(cfg, Criterio()), plan, {})


class ConjuntoConFuente(unittest.TestCase):
    def test_sha256_y_tamano(self):
        ficha = json.loads((F / "FUENTE.json").read_text(encoding="utf-8"))
        for nombre, esperado in ficha["sha256_ficheros"].items():
            self.assertEqual(hashlib.sha256((F / nombre).read_bytes()).hexdigest(), esperado, nombre)
        for dato in ficha["fuentes_oficiales"].values():
            self.assertRegex(dato["sha256"], r"^[0-9a-f]{64}$")
            self.assertTrue(dato["origen_url"].startswith("https://www.ine.es/"))
        total = sum(p.stat().st_size for p in F.iterdir())
        self.assertLessEqual(total, 2 * 1024 * 1024, f"el conjunto ocupa {total} bytes")

    def test_coincide_con_el_baseline_oficial_del_contrato(self):
        base = _cfg()["validation"]["source_baseline"]
        sec = _filas("secciones.csv")
        self.assertEqual(len(sec), base["target_section_count"])
        self.assertEqual(sum(int(r["poblacion_2023"]) for r in sec), base["population_total"])
        self.assertEqual({r["provincia"] for r in sec}, {"42"})

    def test_grafo_cubre_todas_las_secciones_y_es_conexo(self):
        g = json.loads((F / "grafo.json").read_text(encoding="utf-8"))
        nodos = {n["id"] for n in g["nodes"]}
        self.assertEqual(nodos, {r["seccion"] for r in _filas("secciones.csv")})
        ady = {n: set() for n in nodos}
        for e in g["edges"]:
            ady[e["u"]].add(e["v"])
            ady[e["v"]].add(e["u"])
        visto, pila = set(), [next(iter(nodos))]
        while pila:
            n = pila.pop()
            if n not in visto:
                visto.add(n)
                pila.extend(ady[n] - visto)
        self.assertEqual(visto, nodos)


class PlanRealCertificado(unittest.TestCase):
    def setUp(self):
        self.plan = {r["seccion"]: r["distrito"] for r in _filas("plan_k2_run_42601453125.csv")}

    def test_el_plan_real_pasa_el_certificador(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            problema, v = _juzgar(self.plan, tmp)
        self.assertEqual(len(problema.unidades), 216)
        self.assertEqual(v["estado"], "PASS", v)
        self.assertEqual(v["violaciones"], [])
        self.assertEqual(len(set(self.plan.values())), 2)

    def test_seccion_aislada_en_otro_distrito_rompe_la_contiguidad(self):
        """Una sección real rodeada de su distrito, pasada al otro, deja un distrito discontinuo (R-CONTIG)."""
        import tempfile
        g = json.loads((F / "grafo.json").read_text(encoding="utf-8"))
        ady = {}
        for e in g["edges"]:
            ady.setdefault(e["u"], set()).add(e["v"])
            ady.setdefault(e["v"], set()).add(e["u"])
        interior = next(s for s in sorted(self.plan) if self.plan[s] == "0" and ady[s] and all(self.plan[n] == "0" for n in ady[s]))
        roto = dict(self.plan, **{interior: "1"})
        with tempfile.TemporaryDirectory() as tmp:
            _, v = _juzgar(roto, tmp)
        self.assertEqual(v["estado"], "FAIL")
        self.assertTrue(any(x.startswith("R-CONTIG") for x in v["violaciones"]), v["violaciones"])

    def test_un_plan_adverso_sobre_el_mismo_dato_falla(self):
        """Todo en un distrito: el certificador rechaza (K y techo de población)."""
        import tempfile
        todo = {s: "0" for s in self.plan}
        with tempfile.TemporaryDirectory() as tmp:
            _, v = _juzgar(todo, tmp)
        self.assertEqual(v["estado"], "FAIL")
        self.assertTrue(any(x.startswith("R-K") for x in v["violaciones"]), v["violaciones"])


if __name__ == "__main__":
    unittest.main()
