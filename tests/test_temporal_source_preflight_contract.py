from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml
from shapely.geometry import box

from ddd_core.config import load_params_yaml
from herramientas._resolver_ejecucion_completa_core import _contract_generation_binding
from herramientas.catalogo_preparacion import rows_for
from herramientas.compatibilidad_poblacion_seccionado import reconcile_population_sectioning
from herramientas.materializar_evidencia_pre_m04 import _enable_contract_after_pre_m04, register_evidence_path
from herramientas.promover_catalogo_tras_preparacion import _set_catalog_state, _promote_contract, _promote_master
from herramientas.resolver_ejecucion_completa import generation_enablement


from herramientas.catalogo_territorios import load_pilot_territories  # noqa: E402
ROOT = Path(__file__).resolve().parents[1]
MATRIX = ROOT / "configuracion/preparacion_legislatura_vigente.yaml"


def source_baseline(population_year: int = 2023, section_year: int = 2023) -> dict:
    return {
        "schema": "ddd.source-baseline/1.0",
        "edition": "2025",
        "population_year": population_year,
        "section_year": section_year,
        "population_total": 100,
        "target_section_count": 2,
        "package_sha256": "b" * 64,
        "compatibility_report_sha256": "9" * 64,
        "compatibility_identity_sha256": "c" * 64,
    }


def contract(population_year: int = 2023, section_year: int = 2023) -> dict:
    baseline = source_baseline(population_year, section_year)
    return {
        "meta": {
            "territory_id": "demo",
            "year": 2025,
            "source_population_year": population_year,
            "source_section_year": section_year,
            "contract_level": "production_m01_m06",
            "production_authorization": "AUTHORIZED",
            "status": "source_prepared_pending_pre_m04",
        },
        "territory_contract": {
            "k_districts": 2,
            "population_floor_ratio": 0.8,
            "population_cap_ratio": 1.2,
            "target_tolerance_ratio": 0.1,
            "oversized_municipality_rule": "split",
            "municipality_atomicity_limit_ratio": 1.0,
            "status": "source_prepared_pending_pre_m04",
        },
        "modulos": {
            "modulo_01_preparar_base_territorial": {
                "out_geojson": "m01.geojson.zip",
            },
            "modulo_02_construir_adyacencias": {
                "predicate": "contact",
                "working_crs": "EPSG:3035",
                "min_shared_border_m": 1.0,
                "max_precision_overlap_area_m2": 1.0,
                "buffer_m": 0.0,
                "simplify_m": 0.0,
                "topology_bridges": [],
            },
            "modulo_03_construir_grafo": {
                "out_graph_json": "m03.json",
                "pop_field": "POP_{population_year}",
            },
            "modulo_04_generar_semillas": {
                "in_graph_json": "m03.json",
                "in_geojson": "m01.geojson.zip",
                "out_geojson": "m04.geojson.zip",
                "municipality_field": "CUMUN",
                "k_districts": 2,
                "pop_field": "POP_{population_year}",
            },
            "modulo_05_optimizar_distritos": {
                "in_graph_json": "m03.json",
                "in_geojson": "m04.geojson.zip",
                "out_geojson": "m05.geojson.zip",
                "municipality_field": "CUMUN",
                "pop_field": "POP_{population_year}",
            },
            "modulo_06_consolidar_distritos": {
                "in_geojson": "m05.geojson.zip",
                "municipality_field": "CUMUN",
                "expected_districts": 2,
                "pop_field": "POP_{population_year}",
            },
        },
        "validation": {
            "expected_districts": 2,
            "require_graph_contiguity": True,
            "require_municipality_discipline": True,
            "municipality_field": "CUMUN",
            "source_baseline": baseline,
        },
        "generation_state": {
            "source_prepared": True,
            "generation_enabled": False,
            "package_sha256": baseline["package_sha256"],
            "compatibility_identity_sha256": baseline["compatibility_identity_sha256"],
        },
    }


def preparation_evidence(population_year: int = 2023, section_year: int = 2023) -> dict:
    return {
        "run_id": 7,
        "artifact_name": "ddd-source-package-demo-2025-7",
        "artifact_sha256": "a" * 64,
        "package_sha256": "b" * 64,
        "compatibility_identity_sha256": "c" * 64,
        "population_year": population_year,
        "section_year": section_year,
        "source_commit": "d" * 40,
    }


class TemporalSourcePreflightContractTests(unittest.TestCase):
    def test_current_matrix_has_19_codauto_ordered_temporal_combinations(self):
        # T-594: la matriz viva lleva las 52 provincias del Congreso con 2025/2025 (D-236); la de 2023, congelada en
        # tests/fixtures/t568_2023, se comprueba con los mismos literales de antes.
        frozen = MATRIX.parents[1] / "tests/fixtures/t568_2023/preparacion_legislatura_vigente.yaml"
        for path, nac_pair, n_2025 in ((frozen, (2023, 2023), 4), (MATRIX, (2025, 2025), 56)):
            with self.subTest(matrix=str(path.relative_to(MATRIX.parents[1]))):
                self._check_matrix(path, nac_pair, n_2025)

    def _check_matrix(self, path, nac_pair, n_2025):
        matrix = yaml.safe_load(path.read_text(encoding="utf-8"))
        observed = [
            (
                row["territory_id"],
                int(row["territorial"]["population_selected_year"]),
                int(row["territorial"]["section_selected_year"]),
            )
            for row in matrix["territories"]
        ]
        expected = [
            ("aut01", 2025, 2025),
            ("aut02", 2025, 2025),
            ("aut03", 2023, 2023),
            ("aut04", 2023, 2023),
            ("aut05", 2023, 2023),
            ("aut06", 2023, 2023),
            ("aut07", 2025, 2025),
            ("aut08", 2023, 2023),
            ("aut09", 2024, 2024),
            ("aut10", 2023, 2023),
            ("aut11", 2025, 2025),
            ("aut12", 2024, 2024),
            ("aut13", 2023, 2023),
            ("aut14", 2023, 2023),
            ("aut15", 2023, 2023),
            ("aut16", 2024, 2024),
            ("aut17", 2023, 2023),
            ("aut18", 2023, 2023),
            ("aut19", 2023, 2023),
        ] + [(row["territory_id"], *(nac_pair if str(row["territory_id"]).startswith("nac") else (2023, 2023)))
             for row in load_pilot_territories(ROOT / "configuracion/catalogo_territorios_espana_2025.yaml")]
        self.assertEqual(observed, expected)
        self.assertEqual(sum(pair[1:] == (2025, 2025) for pair in observed), n_2025)

    def test_config_separates_edition_population_and_section_years(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            params = root / "params.yaml"
            params.write_text(
                yaml.safe_dump({
                    "meta": {
                        "year": 2025,
                        "source_population_year": 2023,
                        "source_section_year": 2024,
                    },
                    "io": {
                        "input": {
                            "seccionado": {"path": "inputs/seccionado_{section_year}.zip"},
                            "population_cip": {"paths": ["inputs/poblacion_{population_year}.zip"]},
                        }
                    },
                }),
                encoding="utf-8",
            )
            loaded = load_params_yaml(str(params))
            self.assertEqual(loaded["meta"]["year"], 2025)
            self.assertEqual(loaded["meta"]["source_population_year"], 2023)
            self.assertEqual(loaded["meta"]["source_section_year"], 2024)
            self.assertTrue(loaded["io"]["input"]["seccionado"]["path"].endswith("seccionado_2024.zip"))
            self.assertTrue(loaded["io"]["input"]["population_cip"]["paths"][0].endswith("poblacion_2023.zip"))

            no_edition = root / "no-edition.yaml"
            no_edition.write_text("meta: {}\nio: {}\n", encoding="utf-8")
            generic = load_params_yaml(str(no_edition))
            self.assertNotIn("year", generic["meta"])

    def test_population_and_geometry_invalidity_are_structured_blocks(self):
        geom = box(0, 0, 1, 1)
        missing = reconcile_population_sectioning(
            territory_id="demo",
            edition="2025",
            population_year=2023,
            section_year=2023,
            population_rows=[("0100101001", None)],
            target_geometry_rows=[("0100101001", geom)],
            origin_geometry_rows=None,
        )
        self.assertEqual(missing["decision"], "BLOCKED")
        self.assertIn("POPULATION_VALUE_MISSING", missing["causes"])

        negative = reconcile_population_sectioning(
            territory_id="demo",
            edition="2025",
            population_year=2023,
            section_year=2023,
            population_rows=[("0100101001", -1)],
            target_geometry_rows=[("0100101001", geom)],
            origin_geometry_rows=None,
        )
        self.assertEqual(negative["decision"], "BLOCKED")
        self.assertIn("NEGATIVE_POPULATION", negative["causes"])

        invalid_geometry = reconcile_population_sectioning(
            territory_id="demo",
            edition="2025",
            population_year=2023,
            section_year=2023,
            population_rows=[("0100101001", 10)],
            target_geometry_rows=[("0100101001", None)],
            origin_geometry_rows=None,
        )
        self.assertEqual(invalid_geometry["decision"], "BLOCKED")
        self.assertIn("INVALID_TARGET_GEOMETRY", invalid_geometry["causes"])

    def test_historical_flags_do_not_enable_a_source_without_pre_m04_evidence(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = contract()
            cfg["meta"]["status"] = "generation_ready"
            cfg["territory_contract"]["status"] = "generation_ready"
            path = root / "contract.yaml"
            path.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
            gate = generation_enablement(
                root_dir=root,
                contract_path="contract.yaml",
                territory_id="demo",
                certified_product_ready=False,
                first_generation_evidence=None,
                preparation_evidence=preparation_evidence(),
                require_source=True,
            )
            self.assertFalse(gate["allowed"])
            self.assertEqual(gate["capability"], "CAP_PRE_M04_EVIDENCE")

    def test_pre_m04_gate_is_bound_to_exact_package_compatibility_and_years(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = contract()
            path = root / "contract.yaml"
            path.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
            prep = preparation_evidence()
            implementation = {"synthetic": "binding"}
            evidence = {
                "schema": "ddd.catalog-evidence/1.0",
                "kind": "generation_preflight",
                "territory_id": "demo",
                "edition": "2025",
                "run_id": 7,
                "source_commit": "e" * 40,
                "artifact_name": "ddd-state-7-M03U",
                "artifact_sha256": "1" * 64,
                "decision": "READY_FOR_FIRST_GENERATION",
                "stage": "M03U",
                "source": {
                    "artifact_name": prep["artifact_name"],
                    "artifact_sha256": prep["artifact_sha256"],
                    "package_sha256": prep["package_sha256"],
                    "compatibility_identity_sha256": prep["compatibility_identity_sha256"],
                    "population_year": prep["population_year"],
                    "section_year": prep["section_year"],
                },
                "implementation": implementation,
                "adjacency": {
                    "predicate": "contact",
                    "working_crs": "EPSG:3035",
                    "min_shared_border_m": 1.0,
                    "max_precision_overlap_area_m2": 1.0,
                    "buffer_m": 0.0,
                    "simplify_m": 0.0,
                    "topology_bridges": [],
                },
                "graph": {
                    "artifact_name": "ddd-state-7-M03",
                    "artifact_sha256": "2" * 64,
                    "nodes": 2,
                    "population": 100,
                    "isolated": 0,
                    "global_components": 1,
                    "province_disconnected": 0,
                    "municipality_disconnected": 0,
                    "municipality_admitted_disconnected": 0,
                    "municipality_unresolved": 0,
                },
                "partitioning": {
                    "job_artifact_name": "ddd-internal-units-7",
                    "job_artifact_sha256": "3" * 64,
                    "status": "NOOP",
                    "strategy": None,
                    "contract_output_geojson": "m01.geojson.zip",
                    "resolved_output_geojson": "m01.geojson.zip",
                },
                "contract_binding": _contract_generation_binding(cfg),
            }
            with mock.patch(
                "herramientas._resolver_ejecucion_completa_core._pre_m04_implementation_binding",
                return_value=implementation,
            ):
                gate = generation_enablement(
                    root_dir=root,
                    contract_path="contract.yaml",
                    territory_id="demo",
                    first_generation_evidence=evidence,
                    preparation_evidence=prep,
                    require_source=True,
                )
                self.assertEqual(gate, {"allowed": True, "route": "validated_pre_m04_topology"})

                _enable_contract_after_pre_m04(
                    root_dir=root,
                    contract_path="contract.yaml",
                    evidence=evidence,
                )
                enabled_gate = generation_enablement(
                    root_dir=root,
                    contract_path="contract.yaml",
                    territory_id="demo",
                    first_generation_evidence=evidence,
                    preparation_evidence=prep,
                    require_source=True,
                )
                self.assertEqual(
                    enabled_gate,
                    {"allowed": True, "route": "validated_pre_m04_topology"},
                )
                wrong_revision = json.loads(json.dumps(evidence))
                wrong_revision["source_commit"] = "f" * 40
                blocked_revision = generation_enablement(
                    root_dir=root,
                    contract_path="contract.yaml",
                    territory_id="demo",
                    first_generation_evidence=wrong_revision,
                    preparation_evidence=prep,
                    require_source=True,
                )
                self.assertFalse(blocked_revision["allowed"])
                self.assertIn("run/revisión/digest", blocked_revision["reason"])

                altered = json.loads(json.dumps(evidence))
                altered["source"]["package_sha256"] = "4" * 64
                blocked = generation_enablement(
                    root_dir=root,
                    contract_path="contract.yaml",
                    territory_id="demo",
                    first_generation_evidence=altered,
                    preparation_evidence=prep,
                    require_source=True,
                )
                self.assertFalse(blocked["allowed"])
                self.assertEqual(blocked["capability"], "CAP_PRE_M04_EVIDENCE")

    def test_source_promotion_preserves_previous_product_and_disables_generation(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            catalog = root / "catalog.yaml"
            catalog.write_text(
                yaml.safe_dump({
                    "territories": [{
                        "territory_id": "demo",
                        "name": "Demo",
                        "editions": {"2025": {
                            "territorial_sources_prepared": True,
                            "territorial_contract_complete": True,
                            "territorial_product_available": True,
                            "territorial_certification": "PASS",
                            "production_authorization": "AUTHORIZED",
                            "evidence": {
                                "territorial_product": "product.json",
                                "generation_preflight": "old-preflight.json",
                            },
                        }},
                    }],
                }, sort_keys=False),
                encoding="utf-8",
            )
            _set_catalog_state(
                catalog,
                territory_id="demo",
                edition="2025",
                source_declaration="sources.yaml",
                contract_complete=True,
                run_id=9,
                artifact_name="ddd-source-package-demo-2025-9",
                artifact_sha256="a" * 64,
                package_sha256="b" * 64,
                compatibility_report_sha256="9" * 64,
                compatibility_identity_sha256="c" * 64,
                compatibility_report_member="compatibilidad_poblacion_seccionado.json",
                population_year=2023,
                section_year=2023,
            )
            state = yaml.safe_load(catalog.read_text(encoding="utf-8"))["territories"][0]["editions"]["2025"]
            self.assertTrue(state["territorial_product_available"])
            self.assertEqual(state["territorial_certification"], "PASS")
            self.assertFalse(state["generation_enabled"])
            self.assertEqual(state["evidence"]["territorial_product"], "product.json")
            self.assertNotIn("generation_preflight", state["evidence"])

    def test_generation_state_changes_only_after_matching_pre_m04(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = contract()
            path = root / "contract.yaml"
            path.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
            evidence = {
                "run_id": 7,
                "source_commit": "e" * 40,
                "artifact_sha256": "1" * 64,
                "source": {
                    "package_sha256": "4" * 64,
                    "compatibility_identity_sha256": "c" * 64,
                    "population_year": 2023,
                    "section_year": 2023,
                },
            }
            with self.assertRaisesRegex(ValueError, "SOURCE_MISMATCH"):
                _enable_contract_after_pre_m04(
                    root_dir=root,
                    contract_path="contract.yaml",
                    evidence=evidence,
                )
            unchanged = yaml.safe_load(path.read_text(encoding="utf-8"))
            self.assertFalse(unchanged["generation_state"]["generation_enabled"])

            evidence["source"]["package_sha256"] = "b" * 64
            _enable_contract_after_pre_m04(
                root_dir=root,
                contract_path="contract.yaml",
                evidence=evidence,
            )
            enabled = yaml.safe_load(path.read_text(encoding="utf-8"))
            self.assertTrue(enabled["generation_state"]["generation_enabled"])
            self.assertEqual(enabled["meta"]["status"], "generation_ready")




    def test_recalculation_and_historical_product_do_not_bypass_pre_m04(self):
        contract = {
            "meta": {
                "territory_id": "demo",
                "contract_level": "production_m01_m06",
                "production_authorization": "AUTHORIZED",
            },
            "territory_contract": {
                "k_districts": 1,
                "population_floor_ratio": 0.8,
                "population_cap_ratio": 1.75,
                "target_tolerance_ratio": 0.12,
                "oversized_municipality_rule": "split_only_above_hard_cap",
                "municipality_atomicity_limit_ratio": 1.75,
            },
            "modulos": {
                "modulo_01_preparar_base_territorial": {"out_geojson": "m01.zip"},
                "modulo_02_construir_adyacencias": {
                    "predicate": "contact", "working_crs": "EPSG:3035",
                    "min_shared_border_m": 1.0, "max_precision_overlap_area_m2": 1.0,
                    "buffer_m": 0.0, "simplify_m": 0.0, "topology_bridges": [],
                },
                "modulo_03_construir_grafo": {"out_graph_json": "m03.json"},
                "modulo_04_generar_semillas": {
                    "in_graph_json": "m03.json", "in_geojson": "m01.zip",
                    "out_geojson": "m04.zip", "municipality_field": "CUMUN",
                    "k_districts": 1,
                },
                "modulo_05_optimizar_distritos": {
                    "in_graph_json": "m03.json", "in_geojson": "m04.zip",
                    "out_geojson": "m05.zip", "municipality_field": "CUMUN",
                },
                "modulo_06_consolidar_distritos": {
                    "in_geojson": "m05.zip", "municipality_field": "CUMUN",
                    "expected_districts": 1,
                },
            },
            "validation": {
                "expected_districts": 1,
                "municipality_field": "CUMUN",
                "require_graph_contiguity": True,
                "require_municipality_discipline": True,
            },
        }
        prep = {
            "run_id": 1,
            "artifact_name": "ddd-source-package-demo-2025-1",
            "artifact_sha256": "a" * 64,
            "package_sha256": "b" * 64,
            "compatibility_identity_sha256": "c" * 64,
            "population_year": 2023,
            "section_year": 2023,
        }
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / "contract.yaml"
            path.write_text(yaml.safe_dump(contract, sort_keys=False), encoding="utf-8")
            for kwargs in (
                {"source_recalculation_planned": True},
                {"certified_product_ready": True},
            ):
                with self.subTest(kwargs=kwargs):
                    gate = generation_enablement(
                        root_dir=root,
                        contract_path="contract.yaml",
                        territory_id="demo",
                        preparation_evidence=prep,
                        require_source=True,
                        **kwargs,
                    )
                    self.assertFalse(gate["allowed"])
                    self.assertEqual(gate["capability"], "CAP_PRE_M04_EVIDENCE")

    def test_catalog_generation_requires_enabled_preflight_or_certified_product(self):
        with tempfile.TemporaryDirectory() as td:
            catalog = Path(td) / "catalog.yaml"
            base_state = {
                "territory_declared": True,
                "preparation_status": "READY",
                "contract_path": "contract.yaml",
                "territorial_source_declaration": "sources.yaml",
                "electoral_source_declaration": None,
                "territorial_sources_prepared": True,
                "territorial_contract_complete": True,
                "territorial_product_available": False,
                "electoral_source_prepared": False,
                "electoral_product_available": False,
                "territorial_certification": "NOT_CERTIFIED",
                "production_authorization": "AUTHORIZED",
                "last_valid_checkpoint": None,
                "generation_enabled": False,
            }
            catalog.write_text(
                yaml.safe_dump({
                    "schema": "ddd-preparation-catalog/1.1",
                    "default_edition": "2025",
                    "territories": [{
                        "territory_id": "demo",
                        "name": "Demo",
                        "editions": {"2025": base_state},
                    }],
                }, sort_keys=False),
                encoding="utf-8",
            )
            self.assertEqual(rows_for("generation", catalog), [])

            data = yaml.safe_load(catalog.read_text(encoding="utf-8"))
            data["territories"][0]["editions"]["2025"]["generation_enabled"] = True
            catalog.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
            self.assertEqual([row["territory_id"] for row in rows_for("generation", catalog)], ["demo"])

            data["territories"][0]["editions"]["2025"]["generation_enabled"] = False
            data["territories"][0]["editions"]["2025"]["territorial_product_available"] = True
            catalog.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
            self.assertEqual([row["territory_id"] for row in rows_for("generation", catalog)], ["demo"])


    def test_source_promotion_helpers_never_mark_generation_ready_before_pre_m04(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            contract_path = root / "contract.yaml"
            contract_path.write_text(
                "meta:\n"
                "  contract_level: bootstrap\n"
                "  production_authorization: PREFLIGHT\n"
                "  status: bootstrap\n"
                "territory_contract:\n"
                "  promotion_status: bootstrap\n"
                "  status: bootstrap\n"
                "validation: {}\n",
                encoding="utf-8",
            )
            _promote_contract(contract_path)
            promoted = yaml.safe_load(contract_path.read_text(encoding="utf-8"))
            self.assertEqual(promoted["meta"]["status"], "source_prepared_pending_pre_m04")
            self.assertEqual(
                promoted["territory_contract"]["status"],
                "source_prepared_pending_pre_m04",
            )

            master_path = root / "master.yaml"
            master_path.write_text(
                "- {territory_id: demo, status: bootstrap, contract_level: bootstrap}\n",
                encoding="utf-8",
            )
            _promote_master(master_path, "demo", True)
            master_text = master_path.read_text(encoding="utf-8")
            self.assertIn("status: source_prepared_pending_pre_m04", master_text)
            self.assertNotIn("status: generation_ready", master_text)


    def test_failed_enablement_does_not_flip_catalog_or_master(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "configuracion").mkdir()
            catalog = root / "configuracion/catalogo_preparacion.yaml"
            catalog.write_text(
                "schema: ddd-preparation-catalog/1.1\n"
                "territories:\n"
                "  - territory_id: demo\n"
                "    name: Demo\n"
                "    editions:\n"
                "      '2025':\n"
                "        generation_enabled: false\n"
                "        evidence: {}\n",
                encoding="utf-8",
            )
            master = root / "configuracion/catalogo_territorios_espana_2025.yaml"
            master.write_text(
                "territories:\n  - {territory_id: demo, name: Demo, status: source_prepared_pending_pre_m04}\n",
                encoding="utf-8",
            )
            contract_path = root / "contract.yaml"
            contract_path.write_text(
                yaml.safe_dump(contract(), sort_keys=False),
                encoding="utf-8",
            )
            evidence = {
                "run_id": 7,
                "source_commit": "e" * 40,
                "artifact_sha256": "1" * 64,
                "source": {
                    "package_sha256": "4" * 64,
                    "compatibility_identity_sha256": "c" * 64,
                    "population_year": 2023,
                    "section_year": 2023,
                },
            }
            with self.assertRaisesRegex(ValueError, "SOURCE_MISMATCH"):
                register_evidence_path(
                    root_dir=root,
                    territory_id="demo",
                    edition="2025",
                    evidence_path="preflight.json",
                    contract_path="contract.yaml",
                    evidence=evidence,
                )
            catalog_after = yaml.safe_load(catalog.read_text(encoding="utf-8"))
            state = catalog_after["territories"][0]["editions"]["2025"]
            self.assertFalse(state["generation_enabled"])
            self.assertNotIn("generation_preflight", state["evidence"])
            contract_after = yaml.safe_load(contract_path.read_text(encoding="utf-8"))
            self.assertFalse(contract_after["generation_state"]["generation_enabled"])
            self.assertIn(
                "status: source_prepared_pending_pre_m04",
                master.read_text(encoding="utf-8"),
            )


    def test_missing_master_blocks_before_contract_enablement(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "configuracion").mkdir()
            catalog = root / "configuracion/catalogo_preparacion.yaml"
            catalog.write_text(
                "schema: ddd-preparation-catalog/1.1\n"
                "territories:\n"
                "  - territory_id: demo\n"
                "    name: Demo\n"
                "    editions:\n"
                "      '2025':\n"
                "        generation_enabled: false\n"
                "        evidence: {}\n",
                encoding="utf-8",
            )
            contract_path = root / "contract.yaml"
            contract_path.write_text(
                yaml.safe_dump(contract(), sort_keys=False),
                encoding="utf-8",
            )
            evidence = {
                "run_id": 7,
                "source_commit": "e" * 40,
                "artifact_sha256": "1" * 64,
                "source": {
                    "package_sha256": "b" * 64,
                    "compatibility_identity_sha256": "c" * 64,
                    "population_year": 2023,
                    "section_year": 2023,
                },
            }
            with self.assertRaisesRegex(ValueError, "catálogo territorial maestro"):
                register_evidence_path(
                    root_dir=root,
                    territory_id="demo",
                    edition="2025",
                    evidence_path="preflight.json",
                    contract_path="contract.yaml",
                    evidence=evidence,
                )
            contract_after = yaml.safe_load(contract_path.read_text(encoding="utf-8"))
            self.assertFalse(contract_after["generation_state"]["generation_enabled"])
            state = yaml.safe_load(catalog.read_text(encoding="utf-8"))["territories"][0]["editions"]["2025"]
            self.assertFalse(state["generation_enabled"])

    def test_workflows_bind_preflight_to_promotion_sha_and_explicit_years(self):
        preparation = (ROOT / "tests/fixtures/p10_vistas/_p11-territoriales.yml").read_text(encoding="utf-8")
        reusable = (ROOT / ".github/workflows/p20-distritos.yml").read_text(encoding="utf-8")
        production = (ROOT / ".github/workflows/p20-distritos.yml").read_text(encoding="utf-8")
        resolver = (ROOT / "herramientas/resolver_ejecucion_completa.py").read_text(encoding="utf-8")

        self.assertIn("promotion_sha", preparation)
        self.assertIn("prepared_source_ref", preparation)
        self.assertNotIn("source_ref: ${{ needs.registrar.outputs.promotion_sha }}", preparation)
        self.assertIn("enabled_source_ref", reusable)
        self.assertIn('echo "enabled_source_ref=$enabled_source_ref" >> "$GITHUB_OUTPUT"', reusable)
        full = (ROOT / ".github/workflows/ejecucion-completa-proyecto.yml").read_text(encoding="utf-8")
        prepared_ref = "${{ needs.preparar_territorial.result == 'success' && needs.preparar_territorial.outputs.prepared_source_ref || needs.planificar.outputs.source_sha }}"
        enabled_ref = "${{ needs.acreditar_generacion.result == 'success' && needs.acreditar_generacion.outputs.enabled_source_ref || (needs.preparar_territorial.result == 'success' && needs.preparar_territorial.outputs.prepared_source_ref || needs.planificar.outputs.source_sha) }}"
        self.assertIn("source_ref: " + prepared_ref, full)
        self.assertIn("source_ref: " + enabled_ref, full)
        self.assertNotIn('legacy_year="$EDITION"', preparation)
        for body in (reusable, production):
            self.assertIn("--population-year", body)
            self.assertIn("--section-year", body)
        self.assertNotIn("declared_generation_ready", resolver)
        self.assertNotIn("linked_internal_partitioning", resolver)
        self.assertIn('"compatibility_identity_sha256": source.get("compatibility_identity_sha256")', production)
        self.assertIn('"population_year": source.get("population_year")', production)
        self.assertIn('"section_year": source.get("section_year")', production)


if __name__ == "__main__":
    unittest.main()
