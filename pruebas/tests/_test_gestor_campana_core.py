from __future__ import annotations

import contextlib
import json
import tempfile
import unittest
from unittest import mock
import zipfile
from pathlib import Path

from tests._previo_r3 import raiz_previo_r3

import yaml

from herramientas.registro_publicaciones_visor import make_candidate
from herramientas.resolver_ejecucion_completa import (
    build_plan, apply_explicit_territorial_source, generation_enablement,
)
from herramientas._resolver_ejecucion_completa_core import (
    _contract_generation_binding,
    _pre_m04_implementation_binding,
)
from herramientas.gestor_campana import (
    CONFIRMATION,
    aggregate,
    assert_productive_launch,
    build_matrix,
    sha256,
    validate_manifest,
    validate_portfolio_contract,
    validate_portfolio_bundle,
    validate_portfolio_artifact_identity,
    portfolio_artifact_name,
    campaign_strategy,
    validate_reuse_metadata,
    validate_campaign_summary_for_promotion,
    release_identity,
    publication_matrix,
    package_campaign_gallery,
)

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "motor/configuracion/campanas/campana_cinco_territorios_v1.json"
WORKFLOW = ROOT / ".github/workflows/p00-campana.yml"  # T-591a-2: el Gestor se retira; lo que sigue existiendo se comprueba en la P00 nueva


class CampaignManagerTests(unittest.TestCase):
    def manifest_copy(self) -> dict:
        return json.loads(MANIFEST.read_text(encoding="utf-8"))

    def write_manifest(self, data: dict, root: Path) -> Path:
        path = root / "manifest.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_manifest_is_strict_five_territory_contract(self):
        data = validate_manifest(MANIFEST)
        self.assertEqual(data["entrypoint"], "gerrychain_50")
        self.assertTrue(data["require_unique_hashes"])
        self.assertEqual(data["candidate_count"], 50)
        self.assertFalse(data["fail_fast"])
        self.assertEqual(data["max_parallel"], 5)
        self.assertFalse(data["retry_failed"])
        for row in data["territories"]:
            reuse = row["reuse"]
            self.assertEqual(reuse["checkpoint_stage"], "SOURCE_PACKAGE")
            self.assertEqual(len(reuse["source_sha"]), 40)
            self.assertEqual(len(reuse["artifact_sha256"]), 64)
            self.assertEqual(len(reuse["m01_artifact_sha256"]), 64)
            self.assertEqual(reuse["expected_certification"], "READY")

    def test_missing_or_wrong_entrypoint_is_rejected(self):
        for value in (None, "generic", "gerrychain"):
            with self.subTest(value=value), tempfile.TemporaryDirectory() as raw:
                data = self.manifest_copy()
                if value is None:
                    data.pop("entrypoint")
                else:
                    data["entrypoint"] = value
                with self.assertRaisesRegex(ValueError, "entrypoint"):
                    validate_manifest(self.write_manifest(data, Path(raw)))

    def test_unique_hashes_disabled_is_rejected(self):
        with tempfile.TemporaryDirectory() as raw:
            data = self.manifest_copy()
            data["require_unique_hashes"] = False
            with self.assertRaisesRegex(ValueError, "require_unique_hashes"):
                validate_manifest(self.write_manifest(data, Path(raw)))

    def test_campaign_strategy_selects_canonical_and_gerry_variants(self):
        expected = {
            "Canónico": ("Canónico", "", 0, False),
            "GerryChain": ("GerryChain", "", 1, False),
            "GerryChain 25": ("GerryChain 25", "", 25, False),
            "GerryChain 50": ("GerryChain 50", "gerrychain_50", 50, True),
        }
        for name, contract in expected.items():
            selected = campaign_strategy(name)
            self.assertEqual(
                (
                    selected["optimization_algorithm"],
                    selected["entrypoint"],
                    selected["candidate_count"],
                    selected["require_unique_hashes"],
                ),
                contract,
            )

    def test_matrix_propagates_strict_contract_and_fixed_reuse(self):
        source_sha = "a" * 40
        rows = build_matrix(
            MANIFEST,
            source_sha=source_sha,
            campaign_instance="campaign-123-1",
            confirmation=CONFIRMATION,
        )["include"]
        self.assertEqual(len(rows), 5)
        self.assertEqual(len({row["namespace"] for row in rows}), 5)
        self.assertEqual(len({row["artifact_namespace"] for row in rows}), 5)
        digest = sha256(MANIFEST)
        for row in rows:
            self.assertEqual(row["source_sha"], source_sha)
            self.assertEqual(row["manifest_sha256"], digest)
            self.assertEqual(row["entrypoint"], "gerrychain_50")
            self.assertTrue(row["require_unique_hashes"])
            self.assertEqual(row["candidate_count"], 50)
            self.assertGreater(row["reuse_run_id"], 0)
            self.assertEqual(len(row["reuse_artifact_sha256"]), 64)
            self.assertEqual(len(row["reuse_source_sha"]), 40)

    def test_matrix_overrides_execution_strategy_without_weakening_manifest_reuse(self):
        for strategy in ("Canónico", "GerryChain", "GerryChain 25", "GerryChain 50"):
            rows = build_matrix(
                MANIFEST,
                source_sha="c" * 40,
                campaign_instance="campaign-strategy",
                confirmation=CONFIRMATION,
                strategy=strategy,
            )["include"]
            selected = campaign_strategy(strategy)
            for row in rows:
                self.assertEqual(row["optimization_algorithm"], selected["optimization_algorithm"])
                self.assertEqual(row["entrypoint"], selected["entrypoint"])
                self.assertEqual(row["candidate_count"], selected["candidate_count"])
                self.assertEqual(row["require_unique_hashes"], selected["require_unique_hashes"])
                self.assertGreater(row["reuse_run_id"], 0)

    def test_wrong_confirmation_is_rejected(self):
        with self.assertRaises(ValueError):
            build_matrix(
                MANIFEST,
                source_sha="a" * 40,
                campaign_instance="campaign-x",
                confirmation="NO",
            )

    def test_productive_pull_request_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "workflow_dispatch"):
            assert_productive_launch("pull_request", "main", CONFIRMATION)

    def test_checkpoint_digest_or_provenance_mismatch_is_rejected(self):
        reuse = self.manifest_copy()["territories"][0]["reuse"]
        ok = dict(
            run_head_sha=reuse["source_sha"],
            artifact_name=reuse["artifact_name"],
            artifact_digest="sha256:" + reuse["artifact_sha256"],
            m01_artifact_name=reuse["m01_artifact_name"],
            m01_artifact_digest="sha256:" + reuse["m01_artifact_sha256"],
        )
        validate_reuse_metadata(reuse, **ok)
        bad = dict(ok)
        bad["run_head_sha"] = "f" * 40
        with self.assertRaisesRegex(ValueError, "procedencia"):
            validate_reuse_metadata(reuse, **bad)
        bad = dict(ok)
        bad["artifact_digest"] = "sha256:" + "0" * 64
        with self.assertRaisesRegex(ValueError, "Digest"):
            validate_reuse_metadata(reuse, **bad)

    def test_fifty_candidates_with_49_unique_hashes_is_invalid(self):
        candidates = [{"assignment_hash": f"{idx:064x}"} for idx in range(49)]
        candidates.append({"assignment_hash": candidates[0]["assignment_hash"]})
        result = validate_portfolio_contract(
            {"candidate_count": 50, "unique_candidate_count": 49, "candidates": candidates}
        )
        self.assertEqual(result["candidate_count_expected"], 50)
        self.assertEqual(result["candidate_count_valid"], 50)
        self.assertEqual(result["unique_candidate_hash_count"], 49)
        self.assertEqual(result["duplicate_candidate_hash_count"], 1)
        self.assertFalse(result["valid"])

    def test_valid_portfolio_requires_exactly_50_nonmissing_unique_hashes(self):
        candidates = [{"assignment_hash": f"{idx:064x}"} for idx in range(50)]
        result = validate_portfolio_contract(
            {"candidate_count": 50, "unique_candidate_count": 50, "candidates": candidates}
        )
        self.assertTrue(result["valid"])
        self.assertEqual(result["candidate_count_valid"], 50)
        self.assertEqual(result["unique_candidate_hash_count"], 50)
        self.assertEqual(result["missing_candidate_hash_count"], 0)
        self.assertEqual(result["duplicate_candidate_hash_count"], 0)

    def test_aggregate_rejects_any_non_strict_territorial_summary(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            rows = build_matrix(
                MANIFEST,
                source_sha="b" * 40,
                campaign_instance="campaign-x",
                confirmation=CONFIRMATION,
            )["include"]
            for row in rows:
                target = root / row["artifact_namespace"] / "summary"
                target.mkdir(parents=True)
                payload = {
                    **row,
                    "status": "PASS",
                    "candidate_count_expected": 50,
                    "candidate_count_valid": 50,
                    "unique_candidate_hash_count": 50,
                    "missing_candidate_hash_count": 0,
                    "duplicate_candidate_hash_count": 0,
                }
                if row["territory_id"] == "aut12":
                    payload["unique_candidate_hash_count"] = 49
                (target / "campaign_status.json").write_text(
                    json.dumps(payload), encoding="utf-8"
                )
            # M-A8-07: aggregate lee la tabla maestra con ruta relativa a la raíz (herramientas.catalogo_territorios.MASTER); el test no
            # depende del directorio desde el que se lance (antes fallaba con FileNotFoundError desde pruebas/).
            with contextlib.chdir(ROOT):
                summary = aggregate(
                    MANIFEST, root, campaign_instance="campaign-x", source_sha="b" * 40
                )
            self.assertEqual(summary["status"], "FAIL")
            self.assertEqual(summary["failed_territories"], ["aut12"])

    def test_pull_request_never_schedules_productive_campaign_or_pages(self):
        manager = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("github.event_name == 'workflow_dispatch'", manager)
        self.assertNotIn("inputs.operacion", manager)
        self.assertIn("github.event_name == 'pull_request'", manager)
        # T-591a-2: en la P00 nueva, la PR nunca publica (el job de P40 exige un evento que no sea pull_request) y la
        # prueba de la PR es sintética (antes «publish_result: false» y el «E2E sintético del Gestor nacional»).
        p00 = yaml.safe_load(manager)
        self.assertIn("github.event_name != 'pull_request'", p00["jobs"]["publicar"]["if"])
        self.assertIn("Hechos sintéticos (prueba de humo)", manager)
        # T-591a-3c: las aserciones sobre la 00 se retiran; su gemelo es el `if` de la cadena (no corre en la PR, arriba)
        # y P00NuevaTests.test_pull_request_smoke_stops_after_territorial_product_gate.
        self.assertIn("github.event_name != 'pull_request'", p00["jobs"]["cadena"]["if"])
        self.assertNotIn("repository_dispatch", manager)
        self.assertNotIn("gh workflow run", manager)
        self.assertNotIn("rerun", manager.lower())
        self.assertNotIn("sleep ", manager)

    def test_contract_is_propagated_to_runtime_runner(self):
        manager = WORKFLOW.read_text(encoding="utf-8")
        production = (ROOT / ".github/workflows/p20-distritos.yml").read_text(encoding="utf-8")  # T-377: un fichero
        reusable = production
        procedure = (ROOT / "operacion/procedimiento.sh").read_text(encoding="utf-8")
        # T-591a-2: el Gestor (modo matriz) pasaba la estrategia por fila; se retira esa aserción (función retirada, sin uso en 30 días: modo matriz del Gestor).
        for text in (production, reusable):  # T-591a-3c: sin la 00 (rutas GerryChain*, retiradas sin uso: D-82, D-245 4 (3))
            self.assertIn("gerrychain_entrypoint", text)
            self.assertIn("require_unique_hashes", text)
        self.assertIn("DDD_GERRYCHAIN_ENTRYPOINT", reusable)
        self.assertIn("DDD_REQUIRE_UNIQUE_HASHES", reusable)
        self.assertIn('DDD_GERRYCHAIN_ENTRYPOINT:-}" == "gerrychain_50"', procedure)
        self.assertIn('DDD_REQUIRE_UNIQUE_HASHES:-}" == "true"', procedure)

    def test_no_implicit_latest_checkpoint_in_campaign_contract(self):
        manager = WORKFLOW.read_text(encoding="utf-8")
        production = (ROOT / ".github/workflows/p20-distritos.yml").read_text(encoding="utf-8")
        self.assertNotIn("reuse_run_id: ${{ matrix.", manager)
        self.assertNotIn("reuse_artifact_name: ${{ matrix.", manager)
        self.assertNotIn("reuse_artifact_sha256: ${{ matrix.", manager)
        self.assertNotIn("reuse_source_sha: ${{ matrix.", manager)
        self.assertIn("prepared_source_pair", (ROOT / "motor/herramientas/gestor_campana_nacional.py").read_text(encoding="utf-8"))
        self.assertIn("territorial_source_receipt", (ROOT / "motor/herramientas/gestor_campana_nacional.py").read_text(encoding="utf-8"))
        # T-591a-3c: `apply_explicit_territorial_source(` en la 00 era la hija del Gestor (retirada sin uso, D-245 4 (2)).
        self.assertIn('if [[ -n "$OVERRIDE_SOURCE_RUN_ID" || -n "$OVERRIDE_SOURCE_ARTIFACT_NAME" ]]', production)
        self.assertLess(production.index("se prohíbe sustituirlo por el catálogo"),
                        production.index('validate_candidate "$PREPARED_SOURCE_RUN_ID"'))

    def test_fixed_manifest_source_a_wins_over_live_catalog_b_for_three_strategies(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            contract = root / "motor/territorios/aut03/config/contract.yaml"
            contract.parent.mkdir(parents=True)
            contract.write_text(yaml.safe_dump({
                "meta": {
                    "territory_id": "aut03",
                    "status": "generation_ready",
                    "contract_level": "production_m01_m06",
                    "production_authorization": "AUTHORIZED",
                },
                "territory_contract": {
                    "status": "generation_ready",
                    "k_districts": 45,
                    "population_floor_ratio": 0.8,
                    "population_cap_ratio": 1.75,
                    "target_tolerance_ratio": 0.12,
                },
                "modulos": {
                    "modulo_01_preparar_base_territorial": {"out_geojson": "source.geojson"},
                    "modulo_02_construir_adyacencias": {"out_edges_jsonl": "edges.jsonl"},
                    "modulo_03_construir_grafo": {"out_graph_json": "graph.json"},
                    "modulo_04_generar_semillas": {
                        "in_graph_json": "graph.json",
                        "in_geojson": "source.geojson",
                        "out_geojson": "seeds.geojson",
                        "municipality_field": "CUMUN",
                        "k_districts": 45,
                    },
                    "modulo_05_optimizar_distritos": {
                        "in_graph_json": "graph.json",
                        "in_geojson": "seeds.geojson",
                        "out_geojson": "optimized.geojson",
                        "municipality_field": "CUMUN",
                    },
                    "modulo_06_consolidar_distritos": {
                        "in_geojson": "optimized.geojson",
                        "municipality_field": "CUMUN",
                        "expected_districts": 45,
                    },
                },
                "validation": {
                    "municipality_field": "CUMUN",
                    "require_municipality_discipline": True,
                    "require_graph_contiguity": True,
                },
            }, allow_unicode=True), encoding="utf-8")
            catalog = root / "catalog.yaml"
            catalog.write_text(yaml.safe_dump({
                "schema": "ddd-preparation-catalog/1.1",
                "default_edition": "2025",
                "territories": [{
                    "territory_id": "aut03",
                    "name": "Principado de Asturias",
                    "editions": {"2025": {
                        "territory_declared": True,
                        "preparation_status": "READY",
                        "contract_path": "territorios/aut03/config/contract.yaml",
                        "territorial_source_declaration": "sources.yaml",
                        "electoral_source_declaration": None,
                        "territorial_contract_complete": True,
                        "territorial_sources_prepared": True,
                        "territorial_product_available": False,
                        "electoral_source_prepared": False,
                        "electoral_product_available": False,
                        "territorial_certification": "NOT_CERTIFIED",
                        "production_authorization": "AUTHORIZED",
                        "last_valid_checkpoint": None,
                        "preparation_evidence": {"run_id": 999999, "artifact_name": "source-B", "artifact_sha256": "b" * 64},
                    }},
                }],
            }, allow_unicode=True), encoding="utf-8")
            for strategy in ("Canónico", "GerryChain", "GerryChain 25"):
                with self.subTest(strategy=strategy):
                    row = build_matrix(MANIFEST, source_sha="c" * 40,
                                       campaign_instance="campaign-test", confirmation=CONFIRMATION,
                                       strategy=strategy)["include"][1]
                    self.assertNotEqual(row["reuse_run_id"], 999999)
                    plan = build_plan(territory="Principado de Asturias", edition="2025",
                                      execution_mode="reuse", catalog=catalog, root_dir=root,
                                      optimization_algorithm=strategy, force_selected_algorithm=True)
                    self.assertEqual(plan["existing"]["territorial_source"]["artifact_name"], "source-B")
                    self.assertTrue(plan["run_prepare_territorial"])
                    with self.assertRaisesRegex(ValueError, "CAP_SOURCE|CAP_PRE_M04_EVIDENCE"):
                        apply_explicit_territorial_source(
                            plan, root_dir=root, reuse_run_id=str(row["reuse_run_id"]),
                            reuse_artifact_name=row["reuse_artifact_name"],
                            reuse_artifact_sha256=row["reuse_artifact_sha256"],
                            reuse_source_sha=row["reuse_source_sha"],
                        )
            for mode in ("reuse", "from_start"):
                with self.subTest(manual_mode=mode):
                    manual = build_plan(territory="Principado de Asturias", edition="2025",
                                        execution_mode=mode, catalog=catalog, root_dir=root,
                                        force_selected_algorithm=True)
                    unchanged = json.loads(json.dumps(manual))
                    self.assertEqual(apply_explicit_territorial_source(manual), unchanged)
                    self.assertEqual(manual["existing"]["territorial_source"]["artifact_name"], "source-B")
                    self.assertTrue(manual["run_prepare_territorial"])

    def test_partial_fixed_source_blocks_and_manual_plan_keeps_catalog_behavior(self):
        plan = {"execution_mode": "reuse", "run_prepare_territorial": False,
                "run_generate": True, "existing": {"territorial_source": {"run_id": 999, "artifact_name": "source-B"}}}
        before = json.loads(json.dumps(plan))
        self.assertEqual(apply_explicit_territorial_source(plan), before)
        with self.assertRaisesRegex(ValueError, "Procedencia explícita incompleta"):
            apply_explicit_territorial_source(plan, reuse_run_id="123", reuse_artifact_name="source-A")
        self.assertEqual(plan, before)
        with self.assertRaisesRegex(ValueError, "Procedencia explícita incompleta"):
            apply_explicit_territorial_source(plan, campaign_instance="campaign-test")
        self.assertEqual(plan, before)

    def test_generation_gate_real_territories_and_both_entry_paths(self):
        catalog_path = ROOT / "motor/configuracion/catalogo_preparacion.yaml"
        catalog = yaml.safe_load(catalog_path.read_text(encoding="utf-8"))
        rows = {row["territory_id"]: row["editions"]["2025"] for row in catalog["territories"]}

        for name, territory_id, route in (
            ("Galicia", "aut12", "declared_generation_ready"),
            ("Principado de Asturias", "aut03", "linked_internal_partitioning"),
            ("Aragón", "aut02", "certified_product_lineage"),
            ("Castilla y León", "aut07", "certified_product_lineage"),
            ("Andalucía", "aut01", "declared_generation_ready"),
        ):
            with self.subTest(territory=name):
                plan = build_plan(
                    territory=name,
                    edition="2025",
                    execution_mode="reuse",
                    catalog=catalog_path,
                    root_dir=ROOT,
                    force_selected_algorithm=True,
                )
                self.assertEqual(plan["generation_gate"], {"allowed": True, "route": route})

        for name, territory_id in (
            ("La Rioja", "aut17"),
            ("Cantabria", "aut06"),
            ("Comunidad Foral de Navarra", "aut15"),
            ("País Vasco", "aut16"),
        ):
            with self.subTest(first_product=territory_id):
                row = rows[territory_id]
                self.assertFalse(row["territorial_product_available"])
                self.assertEqual(row["territorial_certification"], "NOT_CERTIFIED")
                self.assertEqual(row["production_authorization"], "AUTHORIZED")
                evidence_path = row["evidence"]["generation_preflight"]
                evidence = json.loads((ROOT / evidence_path).read_text(encoding="utf-8"))
                bare_gate = generation_enablement(
                    root_dir=ROOT,
                    contract_path=row["contract_path"],
                    territory_id=territory_id,
                    certified_product_ready=False,
                )
                self.assertFalse(bare_gate["allowed"])
                plan = build_plan(
                    territory=name,
                    edition="2025",
                    execution_mode="reuse",
                    catalog=catalog_path,
                    root_dir=ROOT,
                    force_selected_algorithm=True,
                )
                self.assertEqual(
                    plan["generation_gate"],
                    {"allowed": True, "route": "validated_pre_m04_topology"},
                )
                prep = row["preparation_evidence"]
                apply_explicit_territorial_source(
                    plan,
                    root_dir=ROOT,
                    reuse_run_id=str(prep["run_id"]),
                    reuse_artifact_name=prep["artifact_name"],
                    reuse_artifact_sha256=prep["artifact_sha256"],
                    reuse_source_sha=evidence["source_commit"],
                )
                self.assertTrue(plan["run_generate"])
                self.assertEqual(
                    plan["existing"]["territorial_source"]["run_id"],
                    prep["run_id"],
                )

        for name, territory_id in (
            ("Comunidad de Madrid", "aut13"),
            ("Comunidad Valenciana", "aut10"),
            ("Cataluña", "aut09"),
        ):
            with self.subTest(still_blocked=territory_id):
                row = rows[territory_id]
                self.assertEqual(row["production_authorization"], "AUTHORIZED")
                self.assertFalse(row["territorial_product_available"])
                self.assertFalse((row.get("evidence") or {}).get("generation_preflight"))
                with self.assertRaisesRegex(ValueError, "GENERATION_CONTRACT_BLOCK"):
                    build_plan(
                        territory=name,
                        edition="2025",
                        execution_mode="reuse",
                        catalog=catalog_path,
                        root_dir=ROOT,
                        force_selected_algorithm=True,
                    )
                plan = {
                    "territory_id": territory_id,
                    "contract_path": row["contract_path"],
                    "execution_mode": "reuse",
                    "run_generate": False,
                    "run_prepare_territorial": False,
                    "catalog_state": {
                        "territorial_product_available": False,
                        "preparation_evidence": row["preparation_evidence"],
                        "generation_preflight_evidence": {},
                    },
                    "existing": {
                        "territorial_source": {
                            "run_id": row["preparation_evidence"]["run_id"],
                            "artifact_name": row["preparation_evidence"]["artifact_name"],
                        }
                    },
                }
                with self.assertRaisesRegex(ValueError, "GENERATION_CONTRACT_BLOCK"):
                    apply_explicit_territorial_source(
                        plan,
                        root_dir=ROOT,
                        reuse_run_id=str(row["preparation_evidence"]["run_id"]),
                        reuse_artifact_name=row["preparation_evidence"]["artifact_name"],
                        reuse_artifact_sha256=row["preparation_evidence"]["artifact_sha256"],
                        reuse_source_sha="0" * 40,
                    )

    def test_first_generation_preflight_is_structural_and_cannot_fallback_to_declaration(self):
        base = raiz_previo_r3(canonico=True)  # T-322: aut12 previo a r3; T-349: ids canónicos (la evidencia con id viejo no habilita)
        catalog = yaml.safe_load((base / "configuracion/catalogo_preparacion.yaml").read_text(encoding="utf-8"))  # raíz congelada plana
        rows = {row["territory_id"]: row["editions"]["2025"] for row in catalog["territories"]}
        row = rows["aut12"]
        evidence = json.loads(
            (base / row["evidence"]["generation_preflight"]).read_text(encoding="utf-8")
        )
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            contract = yaml.safe_load((base / row["contract_path"]).read_text(encoding="utf-8"))
            contract["meta"]["status"] = "source_prepared_pending_pre_m04"
            contract["territory_contract"]["status"] = "source_prepared_pending_pre_m04"
            prep = dict(row["preparation_evidence"])
            prep.update({
                "compatibility_identity_sha256": "c" * 64,
                "population_year": 2025,
                "section_year": 2025,
            })
            source = evidence.setdefault("source", {})
            source.update({
                "artifact_name": prep["artifact_name"],
                "artifact_sha256": prep["artifact_sha256"],
                "package_sha256": prep["package_sha256"],
                "compatibility_identity_sha256": prep["compatibility_identity_sha256"],
                "population_year": prep["population_year"],
                "section_year": prep["section_year"],
            })
            contract.setdefault("validation", {})["source_baseline"] = {
                "schema": "ddd.source-baseline/1.0",
                "edition": "2025",
                "population_year": 2025,
                "section_year": 2025,
                "population_total": evidence["graph"]["population"],
                "target_section_count": evidence["graph"]["nodes"],
                "package_sha256": prep["package_sha256"],
                "compatibility_report_sha256": "9" * 64,
                "compatibility_identity_sha256": prep["compatibility_identity_sha256"],
            }
            contract["generation_state"] = {
                "source_prepared": True,
                "generation_enabled": False,
                "package_sha256": prep["package_sha256"],
                "compatibility_identity_sha256": prep["compatibility_identity_sha256"],
            }
            # T-220: la evidencia viva se selló con las rutas de caché del id viejo (los checkpoints M04 quedan
            # invalidados por el renombrado); la prueba estructural usa la entrada de M04 del contrato vivo.
            evidence.setdefault("partitioning", {})["contract_output_geojson"] = (
                contract["modulos"]["modulo_04_generar_semillas"]["in_geojson"])
            evidence["implementation"] = _pre_m04_implementation_binding(ROOT, contract)
            evidence["contract_binding"] = _contract_generation_binding(contract)
            (root / "contract.yaml").write_text(
                yaml.safe_dump(contract, sort_keys=False, allow_unicode=True),
                encoding="utf-8",
            )
            gate = generation_enablement(
                root_dir=ROOT,
                contract_path=str(root / "contract.yaml"),
                territory_id="aut12",
                certified_product_ready=False,
                first_generation_evidence=evidence,
                preparation_evidence=prep,
            )
            self.assertEqual(gate, {"allowed": True, "route": "validated_pre_m04_topology"})

            broken = json.loads(json.dumps(evidence))
            broken["graph"]["isolated"] = 1
            gate = generation_enablement(
                root_dir=ROOT,
                contract_path=str(root / "contract.yaml"),
                territory_id="aut12",
                certified_product_ready=False,
                first_generation_evidence=broken,
                preparation_evidence=prep,
            )
            self.assertFalse(gate["allowed"])
            self.assertIn("grafo territorial", gate["reason"])

            implementation_drift = json.loads(json.dumps(evidence))
            implementation_drift["implementation"]["m03_git_blob_sha1"] = "0" * 40
            gate = generation_enablement(
                root_dir=ROOT,
                contract_path=str(root / "contract.yaml"),
                territory_id="aut12",
                certified_product_ready=False,
                first_generation_evidence=implementation_drift,
                preparation_evidence=prep,
            )
            self.assertFalse(gate["allowed"])
            self.assertIn("implementación pre-M04", gate["reason"])

    def test_first_generation_explicit_source_must_be_the_validated_source(self):
        validated_source = {
            "artifact_name": "ddd-source-package-demo-2025-42",
            "artifact_sha256": "a" * 64,
        }
        plan = {
            "territory_id": "demo",
            "contract_path": "contract.yaml",
            "catalog_state": {
                "territorial_product_available": False,
                "preparation_evidence": {
                    "run_id": 42,
                    **validated_source,
                },
                "generation_preflight_evidence": {
                    "run_id": 42,
                    "source_commit": "b" * 40,
                    "source": validated_source,
                },
            },
            "existing": {"territorial_source": None},
            "campaign": {},
        }
        before = json.loads(json.dumps(plan))
        with mock.patch(
            "herramientas._resolver_ejecucion_completa_core.generation_enablement",
            return_value={"allowed": True, "route": "validated_pre_m04_topology"},
        ):
            with self.assertRaisesRegex(ValueError, "procedencia validada"):
                apply_explicit_territorial_source(
                    plan,
                    root_dir=ROOT,
                    reuse_run_id="42",
                    reuse_artifact_name=validated_source["artifact_name"],
                    reuse_artifact_sha256="f" * 64,
                    reuse_source_sha="b" * 40,
                )
        self.assertEqual(plan, before)

    def test_generation_enablement_requires_both_declarations_or_matching_partition_links(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            path = root / "contract.yaml"
            for territory_id, alteration, break_contract in (
                ("aut12", "meta status", lambda c: c["meta"].update(status="bootstrap")),
                ("aut03", "partition field", lambda c: c["modulos"]["modulo_04_generar_semillas"].update(municipality_field="CUMUN")),
                ("aut03", "partition input", lambda c: c["modulos"]["modulo_04_generar_semillas"].update(in_geojson="source-B")),
            ):
                with self.subTest(territory=territory_id, alteration=alteration):
                    original = ROOT / f"motor/territorios/{territory_id}/config/{territory_id}_2025.yaml"
                    contract = yaml.safe_load(original.read_text(encoding="utf-8"))
                    break_contract(contract)
                    path.write_text(yaml.safe_dump(contract), encoding="utf-8")
                    gate = generation_enablement(root_dir=root, contract_path="contract.yaml",
                                                 territory_id=territory_id)
                    self.assertFalse(gate["allowed"])

    def _strict_status(self, row: dict, *, status: str = "PASS") -> dict:
        return {
            **row,
            "status": status,
            "entrypoint": "gerrychain_50",
            "require_unique_hashes": True,
            "candidate_count_expected": 50,
            "candidate_count_valid": 50,
            "unique_candidate_hash_count": 50,
            "missing_candidate_hash_count": 0,
            "duplicate_candidate_hash_count": 0,
        }

    def test_promotion_requires_five_pass_and_one_failure_blocks_it(self):
        rows = build_matrix(
            MANIFEST,
            source_sha="d" * 40,
            campaign_instance="campaign-five",
            confirmation=CONFIRMATION,
        )["include"]
        summary = {
            "status": "PASS",
            "territories": [self._strict_status(row) for row in rows],
        }
        self.assertEqual(len(validate_campaign_summary_for_promotion(summary)), 5)
        summary["territories"][3]["status"] = "FAIL"
        with self.assertRaisesRegex(ValueError, "no promocionable"):
            validate_campaign_summary_for_promotion(summary)

    def test_five_releases_namespaces_and_galleries_are_distinct(self):
        rows = build_matrix(
            MANIFEST,
            source_sha="e" * 40,
            campaign_instance="campaign-five",
            confirmation=CONFIRMATION,
        )["include"]
        releases = []
        for index, row in enumerate(rows, start=1):
            release = release_identity(
                campaign_instance="campaign-five",
                slot=row["slot"],
                territory_id=row["territory_id"],
                asset_sha256=f"{index:064x}",
            )
            release["namespace"] = row["namespace"]
            release["gallery"] = f"{row['territory_id']}/{release['release_tag']}"
            releases.append(release)
        matrix = publication_matrix(releases)["include"]
        self.assertEqual(len(matrix), 5)
        self.assertEqual(len({row["release_tag"] for row in matrix}), 5)
        self.assertEqual(len({row["namespace"] for row in matrix}), 5)
        self.assertEqual(len({row["gallery"] for row in matrix}), 5)

    def test_publishing_one_ensemble_preserves_existing_territories(self):
        def entry(territory: str, ensemble: str, asset_id: int) -> dict:
            return {
                "id": f"ensemble-{territory}-{ensemble}",
                "asset_type": "ensemble_archive",
                "source_type": "release_asset",
                "immutable_location": f"github-release-asset://jfmurciego/DiputadodeDistrito/{asset_id}",
                "repository": "jfmurciego/DiputadodeDistrito",
                "asset_id": asset_id,
                "asset_name": f"{ensemble}.zip",
                "release_tag": ensemble,
                "sha256": f"{asset_id:064x}"[-64:],
                "kind": "ensemble",
                "territory_id": territory,
                "territory_label": territory,
                "ensemble_id": ensemble,
                "candidate_count_expected": 50,
                "candidate_count_valid": 50,
                "publication_status": "PUBLICABLE",
            }

        first = entry("aut02", "ensemble-aragon", 1001)
        second = entry("aut12", "ensemble-galicia", 1002)
        base = {
            "schema": "ddd.viewer-publication-registry/2.0",
            "products": [],
            "ensembles": [first],
        }
        candidate = make_candidate(base, [second])
        self.assertEqual(
            {row["territory_id"] for row in candidate["ensembles"]},
            {"aut02", "aut12"},
        )

    def test_synthetic_gallery_packages_in_existing_ensemble_format(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            bundle = root / "bundle"
            candidate_dir = bundle / "candidates"
            summary_dir = bundle / "summary"
            gallery_dir = bundle / "gallery"
            candidate_dir.mkdir(parents=True)
            summary_dir.mkdir(parents=True)
            gallery_dir.mkdir(parents=True)
            gallery_dir.joinpath("index.html").write_text(
                "<!doctype html><title>synthetic</title>", encoding="utf-8"
            )
            candidates = []
            for index in range(1, 51):
                seed = 1000 + index
                name = f"candidate_{index:03d}_seed_{seed}.geojson.zip"
                geo = {
                    "type": "FeatureCollection",
                    "features": [{
                        "type": "Feature",
                        "properties": {"district_id": "1"},
                        "geometry": {
                            "type": "Polygon",
                            "coordinates": [[[-3.0, 40.0], [-2.9, 40.0], [-2.9, 40.1], [-3.0, 40.0]]],
                        },
                    }],
                }
                candidate_path = candidate_dir / name
                with zipfile.ZipFile(candidate_path, "w", zipfile.ZIP_DEFLATED) as archive:
                    archive.writestr("candidate.geojson", json.dumps(geo))
                candidates.append({
                    "index": index,
                    "seed": seed,
                    "assignment_hash": f"{index:064x}",
                    "geojson": name,
                    "sha256": sha256(candidate_path),
                })
            (candidate_dir / "portfolio.json").write_text(
                json.dumps({
                    "candidate_count": 50,
                    "unique_candidate_count": 50,
                    "candidates": candidates,
                }),
                encoding="utf-8",
            )
            (summary_dir / "campaign_status.json").write_text(
                json.dumps({
                    "campaign_instance": "campaign-synthetic",
                    "slot": "01",
                    "territory_id": "aut02",
                    "territory_name": "Aragón",
                    "status": "PASS",
                    "entrypoint": "gerrychain_50",
                    "require_unique_hashes": True,
                    "candidate_count_expected": 50,
                    "candidate_count_valid": 50,
                    "unique_candidate_hash_count": 50,
                    "missing_candidate_hash_count": 0,
                    "duplicate_candidate_hash_count": 0,
                }),
                encoding="utf-8",
            )
            output = root / "ensemble.zip"
            descriptor = package_campaign_gallery(
                bundle,
                output,
                campaign_instance="campaign-synthetic",
                expected_districts=1,
            )
            self.assertTrue(output.is_file())
            self.assertEqual(descriptor["candidate_count_valid"], 50)
            with zipfile.ZipFile(output) as archive:
                names = set(archive.namelist())
                self.assertIn("site/data/summary.json", names)
                self.assertIn("site/index.html", names)
                self.assertEqual(
                    len([name for name in names if name.startswith("site/assets/") and name.endswith(".geojson")]),
                    50,
                )
                summary = json.loads(archive.read("site/data/summary.json"))
                self.assertEqual(summary["territory_id"], "aut02")
                self.assertEqual(summary["candidate_count_valid"], 50)
                self.assertEqual(len(summary["candidates"]), 50)

    def _make_portfolio_bundle(self, root: Path, *, count: int = 50, duplicate_hash: bool = False) -> Path:
        candidate_dir = root / "portfolio"
        candidate_dir.mkdir(parents=True, exist_ok=True)
        candidates = []
        for index in range(1, count + 1):
            seed = 20260000 + index
            name = f"candidate_{index:03d}_seed_{seed}.geojson.zip"
            geo = {
                "type": "FeatureCollection",
                "features": [{
                    "type": "Feature",
                    "properties": {"district_id": "1"},
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [[[-5.9, 43.1], [-5.8, 43.1], [-5.8, 43.2], [-5.9, 43.1]]],
                    },
                }],
            }
            path = candidate_dir / name
            with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("candidate.geojson", json.dumps(geo))
            assignment = f"{index:064x}"
            if duplicate_hash and index == count:
                assignment = f"{1:064x}"
            candidates.append({
                "index": index,
                "seed": seed,
                "assignment_hash": assignment,
                "geojson": name,
                "sha256": sha256(path),
            })
        (candidate_dir / "portfolio.json").write_text(
            json.dumps({
                "schema": "ddd.m05-gerrychain-portfolio/1.0",
                "candidate_count": count,
                "unique_candidate_count": len({row["assignment_hash"] for row in candidates}),
                "candidates": candidates,
            }),
            encoding="utf-8",
        )
        return candidate_dir

    def test_portfolio_artifact_identity_rejects_different_or_corrupt_source(self):
        metadata = {
            "id": 10765532132,
            "name": "ddd-state-35889595424-M05-campaign-35889595424-1--02--principado_de_asturias",
            "digest": "sha256:" + "a" * 64,
            "expired": False,
            "workflow_run": {
                "id": 35889595424,
                "head_sha": "b" * 40,
            },
        }
        validate_portfolio_artifact_identity(
            metadata,
            run_id=35889595424,
            artifact_id=10765532132,
            artifact_name=metadata["name"],
            artifact_sha256="a" * 64,
            source_sha="b" * 40,
        )
        wrong = dict(metadata)
        wrong["name"] = "ddd-state-35889595424-M06-wrong"
        with self.assertRaisesRegex(ValueError, "Identidad del portfolio histórico no coincide"):
            validate_portfolio_artifact_identity(
                wrong,
                run_id=35889595424,
                artifact_id=10765532132,
                artifact_name=metadata["name"],
                artifact_sha256="a" * 64,
                source_sha="b" * 40,
            )
        corrupt = dict(metadata)
        corrupt["digest"] = "sha256:" + "0" * 64
        with self.assertRaisesRegex(ValueError, "artifact_sha256"):
            validate_portfolio_artifact_identity(
                corrupt,
                run_id=35889595424,
                artifact_id=10765532132,
                artifact_name=metadata["name"],
                artifact_sha256="a" * 64,
                source_sha="b" * 40,
            )

    def test_historical_false_fail_is_avoided_by_reading_m05_portfolio_not_m06(self):
        namespace = "campaign-35889595424-1--02--principado_de_asturias"
        self.assertEqual(
            portfolio_artifact_name(35889595424, namespace),
            "ddd-state-35889595424-M05-campaign-35889595424-1--02--principado_de_asturias",
        )
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            m05 = self._make_portfolio_bundle(root / "m05")
            (root / "m06").mkdir()
            result = validate_portfolio_bundle(m05, expected_districts=1)
            self.assertTrue(result["valid"])
            self.assertEqual(result["verified_candidate_zip_count"], 50)
            self.assertFalse(any((root / "m06").rglob("portfolio.json")))

    def test_portfolio_bundle_blocks_incomplete_and_duplicate_hashes(self):
        with tempfile.TemporaryDirectory() as raw:
            incomplete = self._make_portfolio_bundle(Path(raw) / "incomplete", count=49)
            with self.assertRaisesRegex(ValueError, "portfolio GerryChain 50 inválido"):
                validate_portfolio_bundle(incomplete, expected_districts=1)
        with tempfile.TemporaryDirectory() as raw:
            duplicate = self._make_portfolio_bundle(Path(raw) / "duplicate", duplicate_hash=True)
            with self.assertRaisesRegex(ValueError, "portfolio GerryChain 50 inválido"):
                validate_portfolio_bundle(duplicate, expected_districts=1)

    def test_portfolio_bundle_blocks_zip_sha_mismatch(self):
        with tempfile.TemporaryDirectory() as raw:
            bundle = self._make_portfolio_bundle(Path(raw))
            portfolio_path = bundle / "portfolio.json"
            portfolio = json.loads(portfolio_path.read_text(encoding="utf-8"))
            portfolio["candidates"][0]["sha256"] = "0" * 64
            portfolio_path.write_text(json.dumps(portfolio), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "SHA-256 del ZIP no coincide"):
                validate_portfolio_bundle(bundle, expected_districts=1)

    def test_campaign_manager_keeps_reuse_without_manual_portfolio_inputs(self):
        # T-591a-2: contra el formulario de la P00 nueva. Se retiran, por función retirada, sin uso en 30 días: modo matriz del Gestor, el nombre
        # «P00 Campaña — Gestor», las entradas «campana», «estrategia» y «publication_mode» y `execution_mode` por fila.
        manager = WORKFLOW.read_text(encoding="utf-8")
        form = manager[manager.index("  workflow_dispatch:"):manager.index("  pull_request:")]
        self.assertIn("territorios:", form)
        self.assertIn("inicio:", form)  # la reutilización se pide en «Cómo empezar»
        self.assertIn("Reutilizar lo ya hecho", form)
        self.assertNotIn("portfolio_artifact_id:", form)
        self.assertNotIn("portfolio_artifact_sha256:", form)
        self.assertNotIn("confirmacion:", form)

    def test_campaign_aggregates_every_strategy_without_publication(self):
        # T-591a-2: contra la P00 nueva, sin los jobs de galerías ni de recuperación de portafolio. Se retiran, por
        # función retirada, sin uso en 30 días: modo matriz del Gestor, el job `resumen` (agregado por estrategia), `publish_result: false` y
        # `persist_state` por fila, y «no llama a P40»: la P00 publica con P40 solo si se pide (D-177; ver el test siguiente).
        manager = WORKFLOW.read_text(encoding="utf-8")
        self.assertNotIn("GerryChain 50", manager)
        for job in ("  promover_galerias:", "  publicar_galerias:",
                    "  recuperar_portfolio:", "  publicar_recuperacion:",
                    "  resultado_publicacion:"):
            self.assertNotIn(job, manager)

    def test_campaign_does_not_bypass_publisher_sha_contract(self):
        manager = WORKFLOW.read_text(encoding="utf-8")
        publisher = (ROOT / ".github/workflows/p40-publicacion.yml").read_text(encoding="utf-8")
        # T-591a-2: la P00 nueva llama a P40 solo con el commit del cierre en main (`ref` = su sha), nunca con otra ref.
        publicar = yaml.safe_load(manager)["jobs"]["publicar"]
        self.assertEqual(publicar["uses"], "./.github/workflows/p40-publicacion.yml")
        self.assertEqual(publicar["with"]["ref"], "${{ needs.cierre_main.outputs.sha }}")
        self.assertIn("needs.cierre_main.outputs.commit == 'true'", publicar["if"])
        self.assertNotIn("inputs.ensemble_sha256", publisher)  # T-377 (D-138): P40 ya no publica ensembles

    def test_workflows_parse(self):
        for path in (
            WORKFLOW,
            ROOT / ".github/workflows/p00-cadena.yml",  # T-591a-3c: antes la 00
            ROOT / ".github/workflows/p20-distritos.yml",
            ROOT / ".github/workflows/p30-resultados-electorales.yml",
            ROOT / ".github/actions/puerta-validacion/action.yml",  # T-655: acción compuesta
        ):
            parsed = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
            self.assertIsInstance(parsed, dict, path)


if __name__ == "__main__":
    unittest.main()
