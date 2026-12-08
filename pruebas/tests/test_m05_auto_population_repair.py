from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / "motor/modulos" / "05_optimizar_distritos.py"

spec = importlib.util.spec_from_file_location("ddd_m05_wrapper_auto_repair", MODULE_PATH)
m05 = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(m05)


def frame(populations, provinces=("01", "01")):
    return pd.DataFrame(
        [
            {
                "CUSEC_KEY": "a",
                "district_id": 1,
                "CPRO": provinces[0],
                "ddd_unit_id": "u1",
                "ddd_closed_urban": False,
            },
            {
                "CUSEC_KEY": "b",
                "district_id": 2,
                "CPRO": provinces[1],
                "ddd_unit_id": "u2",
                "ddd_closed_urban": False,
            },
        ]
    )


class AutoPopulationRepairActivationTests(unittest.TestCase):
    def make_files(self, root: Path, populations):
        graph = root / "graph.json"
        graph.write_text(
            json.dumps(
                {
                    "nodes": [
                        {"id": "a", "pop": populations[0]},
                        {"id": "b", "pop": populations[1]},
                    ],
                    "edges": [{"u": "a", "v": "b"}],
                }
            ),
            encoding="utf-8",
        )
        report = root / "report.json"
        report.write_text(
            json.dumps({"objective_start": [0, 0, 0, 0, 0], "objective_final": [0, 0, 0, 0, 0]}),
            encoding="utf-8",
        )
        out = root / "out.geojson.zip"
        out.write_bytes(b"placeholder")
        return graph, report, out

    def s5(self, graph, extra=None):
        data = {
            "in_graph_json": str(graph),
            "id_field": "CUSEC_KEY",
            "district_field": "district_id",
            "province_field": "CPRO",
        }
        if extra is not None:
            data["population_repair"] = extra
        return data

    def test_absent_contract_block_auto_activates_on_structurally_valid_hard_violations(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            graph, report, out = self.make_files(root, [40, 160])
            repaired = {
                "result": "REPAIRED",
                "assignments": {"u1": 1, "u2": 2},
                "hard_limits_met": True,
                "final_hard_population_violations": 0,
            }
            with (
                patch.object(m05, "load_geo", return_value=frame([40, 160])),
                patch.object(m05, "write_geo"),
                patch.object(m05, "hard_limits", return_value=(100, 50, 150, 10)),
                patch.object(m05, "repair", return_value=repaired) as repair_mock,
            ):
                result = m05._apply_population_repair({}, self.s5(graph), out, report)

            self.assertTrue(result["enabled"])
            self.assertEqual(result["activation"], "AUTO_HARD_VIOLATIONS")
            self.assertEqual(result["hard_population_violations_before"], 2)
            self.assertEqual(result["result"], "REPAIRED")
            limits = repair_mock.call_args.kwargs["limits"]
            self.assertEqual(limits.max_depth, 3)
            self.assertEqual(limits.max_transfer_set, 2)
            self.assertEqual(limits.max_candidates, 20000)
            self.assertEqual(limits.max_seconds, 5.0)
            saved = json.loads(report.read_text(encoding="utf-8"))["population_repair"]
            self.assertEqual(saved["activation"], "AUTO_HARD_VIOLATIONS")

    def test_municipal_floor_exemption_is_read_from_municipality_field_not_unit_id(self):
        # T-24 (Cádiz): ids de unidad numéricos; el distrito exento no debe contar como violación dura.
        def geo():
            df = frame([160, 40])
            df["CUMUN"] = ["11001", "11031"]
            return df
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            graph, report, out = self.make_files(root, [160, 40])
            cfg = {"validation": {"population_floor_exempt_municipalities": ["11031"]}}
            with (
                patch.object(m05, "load_geo", return_value=geo()),
                patch.object(m05, "write_geo"),
                patch.object(m05, "hard_limits", return_value=(100, 50, 200, 10)),
            ):
                result = m05._apply_population_repair(cfg, self.s5(graph), out, report)
            self.assertEqual(result["hard_population_violations_before"], 0)
            self.assertEqual(result["district_floor_overrides"], {"2": 0.0})

    def test_non_exempt_district_below_floor_still_blocks(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            graph, report, out = self.make_files(root, [160, 40])
            df = frame([160, 40])
            df["CUMUN"] = ["11001", "11031"]
            cfg = {"validation": {"population_floor_exempt_municipalities": ["11999"]}}
            with (
                patch.object(m05, "load_geo", return_value=df),
                patch.object(m05, "write_geo"),
                patch.object(m05, "hard_limits", return_value=(100, 50, 200, 10)),
                patch.object(m05, "repair", return_value={"result": "NO_FEASIBLE_REPAIR_FOUND", "assignments": {"u1": 1, "u2": 2}}) as repair_mock,
            ):
                result = m05._apply_population_repair(cfg, self.s5(graph), out, report)
            self.assertEqual(result["hard_population_violations_before"], 1)
            repair_mock.assert_called_once()

    def test_las_palmas_island_format_exempts_mogan_and_blocks_other_municipality(self):
        # T-24: campo DDD_MUNICIPALITY_PARTITION («35012:35-C01»); 35012 exento, 35016 no.
        def run(municipality):
            df = frame([160, 40])
            df["DDD_MUNICIPALITY_PARTITION"] = ["35003:35-C01", f"{municipality}:35-C01"]
            with tempfile.TemporaryDirectory() as td:
                root = Path(td)
                graph, report, out = self.make_files(root, [160, 40])
                s5 = self.s5(graph)
                s5["municipality_field"] = "DDD_MUNICIPALITY_PARTITION"
                cfg = {"validation": {"population_floor_exempt_municipalities": ["35012"]}}
                with (
                    patch.object(m05, "load_geo", return_value=df),
                    patch.object(m05, "write_geo"),
                    patch.object(m05, "hard_limits", return_value=(100, 50, 200, 10)),
                    patch.object(m05, "repair", return_value={"result": "NO_FEASIBLE_REPAIR_FOUND", "assignments": {"u1": 1, "u2": 2}}),
                ):
                    return m05._apply_population_repair(cfg, s5, out, report)
        self.assertEqual(run("35012")["hard_population_violations_before"], 0)
        self.assertEqual(run("35016")["hard_population_violations_before"], 1)

    def test_explicit_false_wins_and_reports_disabled_without_search(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            graph, report, out = self.make_files(root, [40, 160])
            cfg = {
                "enabled": False,
                "max_depth": 9,
                "max_transfer_set": 9,
                "max_candidates": 9,
                "max_seconds": 9,
                "seed": 9,
            }
            with patch.object(m05, "repair") as repair_mock:
                result = m05._apply_population_repair({}, self.s5(graph, cfg), out, report)

            repair_mock.assert_not_called()
            self.assertFalse(result["enabled"])
            self.assertEqual(result["activation"], "EXPLICITLY_DISABLED")
            self.assertEqual(result["result"], "DISABLED")

    def test_absent_contract_block_with_no_hard_violations_is_disabled_not_no_feasible(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            graph, report, out = self.make_files(root, [100, 100])
            with (
                patch.object(m05, "load_geo", return_value=frame([100, 100])),
                patch.object(m05, "hard_limits", return_value=(100, 50, 150, 10)),
                patch.object(m05, "repair") as repair_mock,
            ):
                result = m05._apply_population_repair({}, self.s5(graph), out, report)

            repair_mock.assert_not_called()
            self.assertFalse(result["enabled"])
            self.assertEqual(result["activation"], "NOT_NEEDED")
            self.assertEqual(result["result"], "DISABLED")

    def test_governed_floor_exemption_does_not_auto_activate_repair(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            graph, report, out = self.make_files(root, [40, 100])
            cfg = {
                "validation": {
                    "population_floor_exempt_partitions": ["EX"],
                }
            }
            with (
                patch.object(
                    m05,
                    "load_geo",
                    return_value=frame([40, 100], provinces=("EX", "01")),
                ),
                patch.object(m05, "hard_limits", return_value=(100, 50, 150, 10)),
                patch.object(m05, "repair") as repair_mock,
            ):
                result = m05._apply_population_repair(
                    cfg, self.s5(graph), out, report
                )

            repair_mock.assert_not_called()
            self.assertFalse(result["enabled"])
            self.assertEqual(result["activation"], "NOT_NEEDED")
            self.assertEqual(result["hard_population_violations_before"], 0)
            self.assertEqual(
                result["population_floor_exempt_partitions"], ["EX"]
            )
            self.assertEqual(result["district_floor_overrides"], {"1": 0.0})
            saved = json.loads(
                report.read_text(encoding="utf-8")
            )["population_repair"]
            self.assertEqual(saved["district_floor_overrides"], {"1": 0.0})

    def test_floor_exemption_keeps_ceiling_hard_and_is_passed_to_repair(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            graph, report, out = self.make_files(root, [160, 100])
            cfg = {
                "validation": {
                    "population_floor_exempt_partitions": ["EX"],
                }
            }
            repaired = {
                "result": "IMPROVED_NOT_REPAIRED",
                "assignments": {"u1": 1, "u2": 2},
                "hard_limits_met": False,
                "final_hard_population_violations": 1,
            }
            with (
                patch.object(
                    m05,
                    "load_geo",
                    return_value=frame([160, 100], provinces=("EX", "01")),
                ),
                patch.object(m05, "write_geo"),
                patch.object(m05, "hard_limits", return_value=(100, 50, 150, 10)),
                patch.object(m05, "repair", return_value=repaired) as repair_mock,
                patch.object(m05, "_refresh_population_report"),
            ):
                result = m05._apply_population_repair(
                    cfg, self.s5(graph), out, report
                )

            self.assertTrue(result["enabled"])
            self.assertEqual(result["activation"], "AUTO_HARD_VIOLATIONS")
            self.assertEqual(result["hard_population_violations_before"], 1)
            floors = repair_mock.call_args.kwargs["district_floors"]
            self.assertEqual(floors[1], 0.0)
            self.assertEqual(floors[2], 50)
            self.assertEqual(
                result["population_floor_exempt_partitions"], ["EX"]
            )
            self.assertEqual(result["district_floor_overrides"], {"1": 0.0})

    def test_structurally_invalid_partition_does_not_auto_activate(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            graph, report, out = self.make_files(root, [40, 160])
            broken = frame([40, 160])
            broken["district_id"] = 1
            broken.loc[1, "CPRO"] = "02"
            with (
                patch.object(m05, "load_geo", return_value=broken),
                patch.object(m05, "hard_limits", return_value=(100, 50, 150, 10)),
                patch.object(m05, "repair") as repair_mock,
            ):
                with self.assertRaisesRegex(SystemExit, "baseline estructuralmente inválido"):
                    m05._apply_population_repair({}, self.s5(graph), out, report)
            repair_mock.assert_not_called()


if __name__ == "__main__":
    unittest.main()
