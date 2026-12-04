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
  componente 35-G01 (Lanzarote y La Graciosa), 2 distritos exentos de suelo. Poblaciones municipales del fixture
  versionado tests/fixtures/t710_padron_lanzarote_2025.csv, extraído del padrón 2025 (INE, tabla 65034, `inputs/partes`,
  sha256 91d3ff9a…57f3); `PadronVersionado` lo coteja con el padrón cuando sus piezas están (en la imagen de CI no:
  .dockerignore excluye inputs/*). Adyacencias entre municipios del grafo M03 de nac35_2026. El reparto inicial es el
  de M04 (motor actual).
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import hashlib
import importlib.util
import io
import itertools
import json
import zipfile
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from ddd_core import m05_opt_engine_v741 as m05

ROOT = Path(__file__).resolve().parents[1]
# Motor anterior (7.4.6, T-687), copia en legacy/. La imagen de CI excluye legacy/ddd_core (.dockerignore): sin la
# copia, los tests que comparan con él se saltan (skip declarado) y corren en local.
ANTERIOR = ROOT / "legacy" / "ddd_core" / "m05_opt_engine_v7.4.6_20261204.py"

PARTES = ROOT / "inputs" / "partes"
SHA_65034 = "91d3ff9a90bac1c06e26df97179daa325b65fa77c9209879d6a40333b17057f3"  # reconstruir_fuentes.sh
# 35-G01: municipio -> código INE.
CODIGOS = {"Arrecife": "35004", "Haría": "35010", "San Bartolomé": "35018", "Teguise": "35024", "Tías": "35028",
           "Tinajo": "35029", "Yaiza": "35034"}


FIXTURE = ROOT / "tests" / "fixtures" / "t710_padron_lanzarote_2025.csv"


def _fixture_lanzarote():
    """Población 2025 de cada municipio de 35-G01, del fixture versionado (código → población)."""
    filas = [l.split(",") for l in FIXTURE.read_text(encoding="utf-8").splitlines() if l and not l.startswith("#")]
    return {cod: int(pob) for cod, _mun, pob in filas[1:]}


def _padron_partes():
    """Las mismas cifras leídas del padrón versionado en inputs/partes; None si sus piezas no están."""
    partes = sorted(PARTES.glob("65034.csv.zip.part*"))
    if not partes:
        return None
    datos = b"".join(p.read_bytes() for p in partes)
    assert hashlib.sha256(datos).hexdigest() == SHA_65034, "padrón 65034 distinto del versionado"
    por_codigo = {}
    with zipfile.ZipFile(io.BytesIO(datos)) as zf, zf.open("65034.csv") as raw:
        for linea in io.TextIOWrapper(raw, encoding="utf-8-sig"):
            c = linea.rstrip("\n").split("\t")
            if (c[1].startswith("35 ") and c[2][:5] in CODIGOS.values() and c[3] == "" and c[4] == "Total"
                    and c[5] == "Todas las edades" and c[6] == "2025"):
                por_codigo[c[2][:5]] = int(c[7].replace(".", ""))
    return por_codigo


_POR_CODIGO = _fixture_lanzarote()
LANZAROTE = {m: _POR_CODIGO[cod] for m, cod in CODIGOS.items()}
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


def _run(engine, exempt, limits=None):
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
            patch.object(engine, "hard_limits", side_effect=limits or _limits),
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


def _load_legacy(caso):
    if not ANTERIOR.is_file():
        caso.skipTest("sin legacy/ddd_core en esta imagen (.dockerignore): la comparación con el motor anterior corre en local")
    spec = importlib.util.spec_from_file_location("m05_engine_anterior", ANTERIOR)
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

    def test_exentos_fuera_de_tolerancia_no_cuentan_en_el_primer_nivel(self):
        """Regla del Planificador: primero, menos distritos NO exentos fuera de tolerancia; después, el equilibrio de
        todos. Con una tolerancia del 1 % los dos exentos quedan fuera de ella y el primer nivel sigue en 0; el
        equilibrio lleva al mismo óptimo contiguo."""
        assign, rep = _run(m05, ["35-G01"], limits=lambda *a, **k: (TARGET, 0.85 * TARGET, 1.15 * TARGET, 0.01 * TARGET))
        self.assertEqual(rep["objective_final"][2], 0)
        self.assertEqual(sorted(round(p / TARGET, 3) for p in _pops(assign).values()), [0.656, 0.768])

    def test_35g01_antes_quedaba_desequilibrado(self):
        """El motor anterior (7.4.6, legacy) deja 0,953 y 0,471: el recuento «fuera de tolerancia» frente al objetivo general
        prefería un distrito cerca de la media general."""
        assign, _ = _run(_load_legacy(self), ["35-G01"])
        self.assertEqual(sorted(round(p / TARGET, 3) for p in _pops(assign).values()), [0.471, 0.953])

    def test_sin_particion_exenta_igual_que_anterior(self):
        """Sin particiones exentas de suelo el objetivo local es el general: mismo reparto e informe que el motor anterior (7.4.6)."""
        nuevo, rep_n = _run(m05, [])
        viejo, rep_v = _run(_load_legacy(self), [])
        self.assertEqual(nuevo, viejo)
        self.assertEqual(rep_n["objective_final"], rep_v["objective_final"])
        self.assertEqual(rep_n["floor_exempt_partition_balance"], {})

    def test_particion_exenta_k1_igual_que_anterior(self):
        """Con K=1 no hay nada que equilibrar entre sí: un distrito exento solo en su partición conserva el objetivo
        general y el ámbito del recocido; el resultado es el del motor anterior, 7.4.6 (Menorca en nac07; aut04 y aut05)."""
        nuevo = _run_k1(m05)
        viejo = _run_k1(_load_legacy(self))
        self.assertEqual(nuevo[0], viejo[0])
        self.assertEqual(nuevo[1]["objective_final"], viejo[1]["objective_final"])
        self.assertEqual(nuevo[1]["active_provinces"], viejo[1]["active_provinces"])
        self.assertIn("35-G09", nuevo[1]["active_provinces"])
        self.assertEqual(nuevo[1]["floor_exempt_partition_balance"], {})


class PadronVersionado(unittest.TestCase):
    def test_fixture_igual_al_padron_versionado(self):
        padron = _padron_partes()
        if padron is None:
            self.skipTest("sin inputs/partes (la imagen de CI excluye inputs/*): el cotejo corre en local")
        self.assertEqual(padron, _POR_CODIGO)


def _run_k1(engine):
    """Lanzarote sin Haría (35-G01, 2 distritos, no exenta) + Haría como partición exenta con un solo distrito (35-G09).
    Objetivo 80.000: Haría (5.650) queda fuera de tolerancia frente al general y dentro frente a su propia población."""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        graph = root / "graph.json"
        report = root / "report.json"
        graph.write_text(json.dumps({
            "nodes": [{"id": m, "pop": p} for m, p in LANZAROTE.items()],
            "edges": [{"u": a, "v": b} for a, b in ADYACENCIAS if "Haría" not in (a, b)],
        }), encoding="utf-8")
        cfg = {
            "validation": {"province_districts": {"35-G01": 2, "35-G09": 1}, "population_floor_exempt_partitions": ["35-G09"]},
            "modulos": {"modulo_05_optimizar_distritos": {
                "in_graph_json": str(graph), "in_geojson": str(root / "in.geojson.zip"), "id_field": "sid",
                "pop_field": "POP", "district_field": "district_id", "province_field": "DDD_PARTITION",
                "out_geojson": str(root / "out.geojson.zip"), "out_report": str(report),
                "greedy_moves_limit": 1000, "anneal_iters": 2000, "seed": 12345,
            }},
        }
        dist = {"Arrecife": 8, "San Bartolomé": 8, "Tías": 8, "Teguise": 9, "Tinajo": 9, "Yaiza": 9, "Haría": 10}
        frame = pd.DataFrame([
            {"sid": m, "district_id": d, "DDD_PARTITION": "35-G09" if m == "Haría" else "35-G01", "ddd_unit_id": f"x:{m}:M",
             "ddd_closed_urban": False}
            for m, d in dist.items()
        ])
        written = {}
        with (
            patch.object(engine, "load_params_yaml", return_value=cfg),
            patch.object(engine, "load_geo", return_value=frame.copy()),
            patch.object(engine, "write_geo", side_effect=lambda gdf, _p: written.setdefault("g", gdf.copy())),
            patch.object(engine, "hard_limits", side_effect=lambda *a, **k: (80000, 0.85 * 80000, 1.15 * 80000, 0.15 * 80000)),
            patch.object(sys, "argv", ["m05", "--params", str(root / "params.yaml")]),
        ):
            engine.main()
        return dict(zip(written["g"]["sid"], written["g"]["district_id"])), json.loads(report.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
