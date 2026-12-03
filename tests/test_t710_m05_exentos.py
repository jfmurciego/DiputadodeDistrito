#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: tests de T-710 — M05 equilibra entre sí los distritos de una partición exenta de suelo
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Distritos exentos equilibrados entre sí
FECHA: 2026-12-03
ESTADO: candidato
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: T-710 (decisión del propietario: «los distritos exentos también se equilibran entre sí»). Caso real: Las Palmas,
  componente 35-G01 (Lanzarote y La Graciosa), 2 distritos exentos de suelo. Poblaciones municipales del padrón 2025
  (INE, tabla 65034, `inputs/partes`, sha256 91d3ff9a…57f3) agregadas por M01 de nac35_2026; adyacencias entre
  municipios del grafo M03 de nac35_2026. El reparto inicial es el de M04 (motor actual).
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import importlib.util
import itertools
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from ddd_core import m05_opt_engine_v741 as m05

ROOT = Path(__file__).resolve().parents[1]
LEGACY_745 = ROOT / "legacy" / "ddd_core" / "m05_opt_engine_v7.4.5_20261203.py"

# 35-G01: municipio -> población (padrón 2025).
LANZAROTE = {
    "Arrecife": 70265,
    "Haría": 5650,
    "San Bartolomé": 19744,
    "Teguise": 23946,
    "Tinajo": 6904,
    "Tías": 21671,
    "Yaiza": 18698,
}
ADYACENCIAS = [
    ("Arrecife", "San Bartolomé"), ("Arrecife", "Teguise"), ("Haría", "Teguise"), ("San Bartolomé", "Teguise"),
    ("San Bartolomé", "Tinajo"), ("San Bartolomé", "Tías"), ("Teguise", "Tinajo"), ("Tinajo", "Tías"),
    ("Tinajo", "Yaiza"), ("Tías", "Yaiza"),
]
# Reparto de M04 (nac35_2026): distrito 8 = Arrecife + San Bartolomé + Tías (0,953), distrito 9 = el resto (0,471).
M04 = {"Arrecife": 8, "San Bartolomé": 8, "Tías": 8, "Haría": 9, "Teguise": 9, "Tinajo": 9, "Yaiza": 9}
# Objetivo general de Las Palmas 2025 (1.171.547 hab. / K=10) y límites del contrato (0,85 / 1,15 / ±15 %).
TARGET = 1171547 / 10


def _limits(*_a, **_k):
    return TARGET, 0.85 * TARGET, 1.15 * TARGET, 0.15 * TARGET


def _run(engine, exempt):
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        graph = root / "graph.json"
        report = root / "report.json"
        graph.write_text(json.dumps({
            "nodes": [{"id": m, "pop": p} for m, p in LANZAROTE.items()],
            "edges": [{"u": a, "v": b} for a, b in ADYACENCIAS],
        }), encoding="utf-8")
        cfg = {
            "validation": {"province_districts": {"35-G01": 2}, "population_floor_exempt_partitions": exempt},
            "modulos": {"modulo_05_optimizar_distritos": {
                "in_graph_json": str(graph), "in_geojson": str(root / "in.geojson.zip"), "id_field": "sid",
                "pop_field": "POP", "district_field": "district_id", "province_field": "DDD_PARTITION",
                "out_geojson": str(root / "out.geojson.zip"), "out_report": str(report),
                "greedy_moves_limit": 1000, "anneal_iters": 2000, "seed": 12345,
            }},
        }
        frame = pd.DataFrame([
            {"sid": m, "district_id": d, "DDD_PARTITION": "35-G01", "ddd_unit_id": f"35-G01:{m}:M",
             "ddd_closed_urban": False}
            for m, d in M04.items()
        ])
        written = {}
        with (
            patch.object(engine, "load_params_yaml", return_value=cfg),
            patch.object(engine, "load_geo", return_value=frame.copy()),
            patch.object(engine, "write_geo", side_effect=lambda gdf, _p: written.setdefault("g", gdf.copy())),
            patch.object(engine, "hard_limits", side_effect=_limits),
            patch.object(sys, "argv", ["m05", "--params", str(root / "params.yaml")]),
        ):
            engine.main()
        assign = dict(zip(written["g"]["sid"], written["g"]["district_id"]))
        return assign, json.loads(report.read_text(encoding="utf-8"))


def _pops(assign):
    out = {}
    for m, d in assign.items():
        out[d] = out.get(d, 0) + LANZAROTE[m]
    return out


def _connected(nodes):
    nodes = set(nodes)
    if not nodes:
        return False
    seen, stack = set(), [next(iter(nodes))]
    while stack:
        n = stack.pop()
        if n in seen:
            continue
        seen.add(n)
        stack += [b for a, b in ADYACENCIAS if a == n and b in nodes] + [a for a, b in ADYACENCIAS if b == n and a in nodes]
    return seen == nodes


def _optimo_contiguo():
    """Mejor desvío local máximo de las biparticiones contiguas de municipios enteros (fuerza bruta)."""
    muns = sorted(LANZAROTE)
    media = sum(LANZAROTE.values()) / 2
    best = None
    for r in range(1, len(muns)):
        for a in itertools.combinations(muns, r):
            b = set(muns) - set(a)
            if _connected(a) and _connected(b):
                dev = max(abs(sum(LANZAROTE[m] for m in s) - media) / media for s in (a, b))
                best = dev if best is None else min(best, dev)
    return best


def _load_legacy():
    spec = importlib.util.spec_from_file_location("m05_engine_745", LEGACY_745)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class DistritosExentosEquilibrados(unittest.TestCase):
    def test_35g01_los_dos_distritos_quedan_lo_mas_cerca_posible(self):
        assign, rep = _run(m05, ["35-G01"])
        pops = _pops(assign)
        media = sum(LANZAROTE.values()) / 2
        dev = max(abs(p - media) / media for p in pops.values())
        # El óptimo contiguo con municipios enteros: Arrecife + San Bartolomé (0,768) frente al resto (0,656).
        self.assertAlmostEqual(dev, _optimo_contiguo(), places=9)
        self.assertEqual(sorted(round(p / TARGET, 3) for p in pops.values()), [0.656, 0.768])
        # Desvío declarado en el informe.
        bal = rep["floor_exempt_partition_balance"]["35-G01"]
        self.assertAlmostEqual(bal["target_local"], media)
        self.assertAlmostEqual(bal["max_rel_dev_local"], round(dev, 6))
        self.assertEqual(rep["population_baseline_status"], "PASS")

    def test_35g01_antes_quedaba_desequilibrado(self):
        """El motor 7.4.5 (legacy) deja 0,953 y 0,471: el recuento «fuera de tolerancia» frente al objetivo general
        prefería un distrito cerca de la media general."""
        assign, _ = _run(_load_legacy(), ["35-G01"])
        self.assertEqual(sorted(round(p / TARGET, 3) for p in _pops(assign).values()), [0.471, 0.953])

    def test_sin_particion_exenta_igual_que_745(self):
        """Sin particiones exentas de suelo el objetivo local es el general: mismo reparto e informe que 7.4.5."""
        nuevo, rep_n = _run(m05, [])
        viejo, rep_v = _run(_load_legacy(), [])
        self.assertEqual(nuevo, viejo)
        self.assertEqual(rep_n["objective_final"], rep_v["objective_final"])
        self.assertEqual(rep_n["floor_exempt_partition_balance"], {})


if __name__ == "__main__":
    unittest.main()
