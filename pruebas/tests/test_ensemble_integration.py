"""
PROYECTO: Diputado de Distrito
PRUEBA: integración ensemble / GerryChain
VERSIÓN: 1.2.4
FECHA: 2026-12-18
CAMBIO: mantiene GerryChain como capacidad reutilizable interna y comprueba que
no reaparece como control en la interfaz productiva de cuatro campos.
MOTIVO: separar producción territorial de la generación de alternativas sin
modificar el contrato ni la ejecución interna de GerryChain.
CAMBIOS 1.2.1 (T-220): ids de territorio nuevos de la tabla maestra (aut01…nac52, D-61); el id viejo se lee vía ddd_core.territorio_ids.
CAMBIOS 1.2.3 (M-A8-07): los dos tests con GerryChain real se saltan si GerryChain no está instalado, no es compatible con la pila
  del entorno (se importa de verdad, no solo `find_spec`) o la galería del ensemble no encuentra su vendor (`gallery._VENDOR`
  apunta a la carpeta del visor anterior a la mudanza T-762, hoy vacía; mudanza_mapa.json: «no se toca»). Antes daban error.
CAMBIOS 1.2.2 (T-730): marca «# foto» / copia congelada.
CAMBIOS 1.2.4 (M-A3-20): el `Contract` de `test_component_graph_detects_multipart_discontinuity…` declara suelo, techo y atomicidad
  (0,80/1,75/1,75, los valores que antes recibía por defecto): `Contract` ya no los hereda en silencio. Nada más cambia.
ANTERIOR: archivo/legacy/tests/test_ensemble_integration_v1.2.3_20261218.py
ANTERIOR (1.2.3): archivo/legacy/tests/test_ensemble_integration_v1.2.2_20261218.py
ANTERIOR (1.2.2): archivo/legacy/tests/test_ensemble_integration_v1.2.1_20261205.py
"""
from __future__ import annotations

import json
import importlib.util
import subprocess
import sys
import tempfile
import unittest
import csv
import hashlib
from ddd_core.m05_gerrychain_engine import AdaptedInputs, Contract, hard_constraint_violations
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MATRIX = ROOT / "motor/herramientas" / "exportar_matriz_ensemble.py"
RUN_KEY = ROOT / "motor/herramientas" / "calcular_clave_ensemble.py"
PREPARE_M04 = ROOT / "motor/herramientas" / "preparar_m04_ensemble.py"
EXPECTED_COMARCA_HASH = "ac750499cc180c1241465a42b089044cd3095850b078113bc900b1a33538899a"


def gerrychain_utilizable() -> tuple[bool, str]:
    """(utilizable, motivo). Instalado no basta: `gerrychain.graph` importa geopandas al cargar (falla con una pila incompatible)
    y el runner real copia el vendor de MapLibre en la galería (`gallery._VENDOR`)."""
    if importlib.util.find_spec("gerrychain") is None:
        return False, "GerryChain no instalado"
    try:
        import gerrychain.graph  # noqa: F401
    except Exception as exc:  # noqa: BLE001  (ImportError, AttributeError, ValueError…: pila incompatible)
        return False, f"GerryChain incompatible con las librerías instaladas ({type(exc).__name__})"
    from ddd_ensemble import gallery
    if not gallery._VENDOR.is_dir():
        return False, "la galería del ensemble no encuentra su vendor (gallery._VENDOR)"
    return True, ""


GC_UTILIZABLE, GC_MOTIVO = gerrychain_utilizable()


def write_fixture(root: Path) -> Path:
    graph = {
        "nodes": [{"id": str(i), "pop": 10} for i in range(4)],
        "edges": [{"u": "0", "v": "1"}, {"u": "1", "v": "2"}, {"u": "2", "v": "3"}],
    }
    features = []
    for index in range(4):
        x, y = index, 0
        features.append({
            "type": "Feature",
            "properties": {
                "CUSEC_KEY": str(index),
                "district_id": 0 if index < 2 else 1,
                "CUMUN": f"M{index}",
                "CPRO": "P",
                "POP": 10,
                "ddd_unit_id": f"U{index}",
                "COMARCA_COD": "A" if index < 2 else "B",
                "COMARCA_NOM": "Comarca A" if index < 2 else "Comarca B",
            },
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[x, y], [x + 1, y], [x + 1, y + 1], [x, y + 1], [x, y]]],
            },
        })
    (root / "graph.json").write_text(json.dumps(graph), encoding="utf-8")
    (root / "initial.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8"
    )
    config = {
        "schema": "ddd.ensemble-runner/1.0",
        "territory_id": "synthetic",
        "prepared_bundle_id": "prepared-synthetic-v1",
        "inputs": {"m03_graph": "graph.json", "m04_initial_geojson": "initial.geojson"},
        "fields": {
            "section": "CUSEC_KEY", "district": "district_id", "population": "POP",
            "municipality": "CUMUN", "province": "CPRO", "atomic_unit": "ddd_unit_id",
            "comarca": "COMARCA_COD", "comarca_code_candidates": ["COMARCA_COD"],
            "comarca_name_candidates": ["COMARCA_NOM"],
        },
        "comarca": {"enabled": True},
        "contract": {
            "k": 2, "target_tolerance_ratio": 0.01, "population_floor_ratio": 0.8,
            "population_cap_ratio": 1.75, "municipality_atomicity_limit_ratio": 1.75,
            "require_single_province": True, "require_contiguity": True,
        },
        "engine": {"id": "gerrychain_recom", "steps": 50, "churn_weight": 0.05},
        # Cuatro nodos solo admiten dos particiones equilibradas. Esta fixture
        # comprueba orquestación y reanudación, no mezcla estadística; el lote
        # territorial conserva la puerta de degeneración de producción.
        "statistical": {"degeneracy_gate": {
            "min_unique_state_ratio": 0.0001,
            "max_self_loop_rate": 0.9999,
            "require_full_length": True,
        }},
        "ensemble": {
            "candidate_count": 5,
            "shortlist_size": 5,
            "seed": 20260923,
            "require_unique_hashes": False,
        },
        "output": "output",
    }
    path = root / "config.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    return path


def invoke(config: Path, *extra: str) -> dict:
    completed = subprocess.run(
        [sys.executable, "-m", "ddd_ensemble.runner", "--config", str(config), *extra],
        check=True,
        text=True,
        capture_output=True,
        cwd=ROOT,
    )
    return json.loads(completed.stdout)


class IntegratedRunnerTests(unittest.TestCase):
    def test_component_graph_detects_multipart_discontinuity_hidden_by_section_graph(self):
        nodes = {
            "a": {"population": 10, "province": "P", "municipality": "A", "atomic_unit": "a", "closed_urban": False},
            "b": {"population": 10, "province": "P", "municipality": "B", "atomic_unit": "b", "closed_urban": False},
        }
        data = AdaptedInputs(
            nodes=nodes,
            edges=[("a", "b")],
            initial_assignment={"a": 0, "b": 0},
            geojson={"type": "FeatureCollection", "features": []},
            section_field="CUSEC_KEY",
            district_field="district_id",
            section_components={"a": ("a#0", "a#1"), "b": ("b#0",)},
            component_edges=[("a#0", "b#0")],
        )
        contract = Contract(
            k=1,
            target_tolerance_ratio=1.0,
            population_floor_ratio=0.80,
            population_cap_ratio=1.75,
            municipality_atomicity_limit_ratio=1.75,
            require_single_province=False,
            require_municipality_discipline=False,
            preserve_closed_urban=False,
        )
        violations = hard_constraint_violations(data, data.initial_assignment, contract)
        self.assertNotIn("contiguity:0", violations)
        self.assertIn("geometric_contiguity:0", violations)

        data.component_edges.append(("a#0", "a#1"))
        data.component_adjacency = {}
        self.assertNotIn(
            "geometric_contiguity:0",
            hard_constraint_violations(data, data.initial_assignment, contract),
        )

        data.component_edges = [("a#0", "b#0"), ("a#1", "b#0")]
        data.component_adjacency = {}
        self.assertNotIn(
            "geometric_contiguity:0",
            hard_constraint_violations(data, data.initial_assignment, contract),
        )

    # foto: 2026-12-05 COMARCAS.csv es una fuente oficial con sha256 fijo en inputs/MANIFEST.sha256, no cambia con un cierre
    def test_aragon_config_and_comarca_source_are_pinned(self):
        source = ROOT / "motor/inputs/COMARCAS.csv"
        if source.is_file():
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), EXPECTED_COMARCA_HASH)
            with source.open(encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 731)
            self.assertEqual(len({row["Municipio código"] for row in rows}), 731)
            self.assertEqual(len({row["Comarca código"] for row in rows}), 33)
        else:
            manifest = (ROOT / "motor/inputs/MANIFEST.sha256").read_text(encoding="utf-8")
            self.assertIn(f"{EXPECTED_COMARCA_HASH}  inputs/COMARCAS.csv", manifest)

        # T-377 (D-141 d): motor/configuracion/ensemble/aut02.json se retiró a archivo/legacy/ con P28; queda la fuente comarcal.
        self.assertTrue(
            (ROOT / "motor/territorios/aut02/config/continuidad_geometrica_2025.json").is_file()
        )

    @unittest.skipUnless(GC_UTILIZABLE, GC_MOTIVO)
    def test_real_recom_candidate_manifests(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            config = write_fixture(root)
            result = invoke(config, "--mode", "all")
            self.assertEqual(result["run"], {"executed": 5, "skipped": 0, "failed": 0})
            self.assertTrue(result["summary"]["complete"])
            self.assertEqual(result["summary"]["candidate_count_valid"], 5)
            manifests = sorted((root / "output/results").glob("*/candidate-manifest.json"))
            self.assertEqual(len(manifests), 5)
            for path in manifests:
                manifest = json.loads(path.read_text(encoding="utf-8"))
                report = json.loads((path.parent / "report.json").read_text(encoding="utf-8"))
                self.assertEqual(manifest["territory_id"], "synthetic")
                self.assertEqual(manifest["assignment_hash"], report["assignment_hash"])
                self.assertEqual(manifest["k"], 2)
                self.assertEqual(manifest["section_count"], 4)
                self.assertEqual(manifest["population_total"], 40.0)
                self.assertTrue(manifest["hard_constraints_pass"])

    @unittest.skipUnless(GC_UTILIZABLE, GC_MOTIVO)
    def test_end_to_end_and_resume(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            config = write_fixture(root)
            first = invoke(config, "--mode", "all")
            self.assertEqual(first["run"], {"executed": 5, "skipped": 0, "failed": 0})
            self.assertTrue(first["summary"]["complete"])
            self.assertEqual(first["summary"]["candidate_count_valid"], 5)
            self.assertTrue((root / "output/site/index.html").is_file())
            self.assertTrue((root / "output/analysis/retry-matrix.json").is_file())

            prepared = subprocess.run(
                [sys.executable, str(PREPARE_M04), "--config", str(config)],
                check=True, text=True, capture_output=True, cwd=ROOT,
            )
            self.assertEqual(json.loads(prepared.stdout)["status"], "REUSED")
            matrix = subprocess.run(
                [sys.executable, str(MATRIX), str(root / "output/plan.json")],
                check=True, text=True, capture_output=True, cwd=ROOT,
            ).stdout.strip()
            self.assertTrue(matrix.startswith("value="))
            self.assertEqual(len(json.loads(matrix.removeprefix("value="))["include"]), 5)
            run_key = subprocess.run(
                [sys.executable, str(RUN_KEY), str(root / "output/plan.json")],
                check=True, text=True, capture_output=True, cwd=ROOT,
            ).stdout.strip()
            self.assertRegex(run_key, r"^value=synthetic-[0-9a-f]{12}$")

            second = invoke(config, "--mode", "all")
            self.assertEqual(second["run"], {"executed": 0, "skipped": 5, "failed": 0})

            candidate = root / "output/results/balanced-01/report.json"
            report = json.loads(candidate.read_text(encoding="utf-8"))
            report["hard_constraints"]["all_pass"] = False
            candidate.write_text(json.dumps(report), encoding="utf-8")
            resumed = invoke(config, "--mode", "run", "--profile", "balanced")
            self.assertEqual(resumed["run"], {"executed": 1, "skipped": 0, "failed": 0})

    def test_alternativas_retiradas_sin_sustituto(self):  # T-377 (D-138): P28 a archivo/legacy/; ddd_ensemble se queda
        self.assertFalse((ROOT / ".github/workflows/generar-alternativas-territoriales.yml").exists())
        interface = (ROOT / ".github/workflows/p20-distritos.yml").read_text(encoding="utf-8")
        self.assertNotIn("generar_alternativas_gerrychain", interface)
        self.assertNotIn("Generar alternativas GerryChain", interface)

if __name__ == "__main__":
    unittest.main()
