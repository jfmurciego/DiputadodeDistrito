from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

from herramientas.identidad_fuentes_legislatura import (
    electoral_identity,
    geometric_reuse_compatible,
    territorial_identity,
)
from herramientas.promover_catalogo_tras_preparacion import promote as promote_territorial
from herramientas.registrar_par_fuentes_legislatura import (
    PAIR_SCHEMA,
    PreparedSourcePairBlock,
    build_pair,
)
from herramientas.resolver_fuentes_territorio import build_declaration
from herramientas import resolver_preparacion_legislatura as rpl_t349
from herramientas.resolver_preparacion_legislatura import _electoral_plan, resolve, validate_matrix

from herramientas.catalogo_territorios import load_pilot_territories  # noqa: E402
from ddd_core.territorio_ids import ruta_existente  # noqa: E402  (T-220)
ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/preparacion-legislatura-vigente.yml"
MATRIX = ROOT / "configuracion/preparacion_legislatura_vigente.yaml"
REGISTRY = ROOT / "configuracion/registro_electoral.yaml"
TEMPORAL = ROOT / "configuracion/evidencia_disponibilidad_fuentes_territoriales_2026-09-30.json"
CATALOG = ROOT / "configuracion/catalogo_preparacion.yaml"


_RAIZ_T349 = None


def _raiz_congelada_t349() -> Path:
    """T-349: estado registrado congelado (tests/fixtures/t349_flujo, git show del commit base) con el código enlazado."""
    global _RAIZ_T349
    if _RAIZ_T349 is None:
        import atexit, os, shutil, tempfile
        td = Path(tempfile.mkdtemp(prefix="t349_plv_"))
        atexit.register(shutil.rmtree, td, True)
        raiz = td / "r"
        shutil.copytree(ROOT / "tests/fixtures/t349_flujo/raiz", raiz)
        for d in ("modulos", "herramientas", "ddd_core"):
            os.symlink(ROOT / d, raiz / d)
        _RAIZ_T349 = raiz
    return _RAIZ_T349


class CurrentLegislaturePreparationTests(unittest.TestCase):
    def test_direct_cli_entrypoint_matches_activation_workflow(self):
        completed = subprocess.run(
            [
                sys.executable,
                "herramientas/resolver_preparacion_legislatura.py",
                "--root-dir",
                ".",
                "--territory",
                "19 Melilla",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
        )
        self.assertEqual(
            completed.returncode,
            0,
            completed.stdout + "\n" + completed.stderr,
        )
        payload = json.loads(completed.stdout)
        self.assertTrue(payload["ok"])
        self.assertEqual(len(payload["plans"]), 1)
        self.assertEqual(payload["plans"][0]["territory_id"], "aut19")

    def test_matrix_has_exactly_19_current_elections(self):
        rows = validate_matrix(ROOT)
        registry = yaml.safe_load(REGISTRY.read_text(encoding="utf-8"))["territories"]
        self.assertEqual(len([r for r in rows if not r.get("pilot_code")]), 19)
        self.assertEqual({r["territory_id"] for r in rows}, set(registry))
        for row in rows:
            registered = registry[row["territory_id"]]
            self.assertEqual(row["election_id"], registered["election_id"])
            self.assertEqual(str(row["election_date"]), str(registered["election_date"]))

    def test_2023_and_2024_require_contemporary_population_and_sectioning(self):
        for row in validate_matrix(ROOT):
            election_year = int(str(row["election_date"])[:4])
            if election_year not in {2023, 2024}:
                continue
            territorial = row["territorial"]
            with self.subTest(territory=row["territory_id"]):
                self.assertEqual(territorial["population_required_year"], election_year)
                self.assertEqual(territorial["population_selected_year"], election_year)
                self.assertEqual(territorial["section_required_year"], election_year)
                self.assertEqual(territorial["section_selected_year"], election_year)
                self.assertEqual(territorial["population_lag_years"], 0)
                self.assertEqual(territorial["section_lag_years"], 0)

    def test_2026_uses_owner_approved_2025_territorial_pair(self):
        rows = [
            r for r in validate_matrix(ROOT)
            if str(r["election_date"]).startswith("2026-")
        ]
        # T-586: las 52 provincias del Congreso (elección de 2026) usan su propia decisión registrada.
        self.assertEqual(
            {r["territory_id"] for r in rows},
            {"aut01", "aut02", "aut07"} | {f"nac{i:02d}" for i in range(1, 53)},
        )
        for row in (r for r in rows if r["territory_id"].startswith("aut")):
            territorial = row["territorial"]
            with self.subTest(territory=row["territory_id"]):
                self.assertEqual(territorial["population_required_year"], 2026)
                self.assertEqual(territorial["population_selected_year"], 2025)
                self.assertEqual(territorial["population_lag_years"], 1)
                self.assertEqual(territorial["population_reference_date"], "2025-01-01")
                self.assertEqual(territorial["section_required_year"], 2026)
                self.assertEqual(territorial["section_selected_year"], 2025)
                self.assertEqual(territorial["section_lag_years"], 1)
                self.assertEqual(territorial["section_reference_label"], "Secciones_2025")
                self.assertEqual(territorial["territorial_reference_decision"], "F10-20261012-PAIR-2025")
                # Decisión del propietario (29-10-2026): los tres reconcilian el crosswalk en M07.
                self.assertEqual(territorial["electoral_2026_crosswalk_status"], "ACCEPTED_M07_RECONCILIATION")
                self.assertEqual(territorial["crosswalk_decided_at"], "2026-10-29")
                self.assertEqual(
                    territorial["temporal_evidence"],
                    "configuracion/evidencia_disponibilidad_fuentes_territoriales_2026-09-30.json",
                )

    def test_2026_temporal_decision_fails_closed_without_approval(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "configuracion").mkdir()
            shutil.copy2(MATRIX, root / "configuracion/preparacion_legislatura_vigente.yaml")
            shutil.copy2(REGISTRY, root / "configuracion/registro_electoral.yaml")
            shutil.copy2(TEMPORAL, root / "configuracion/evidencia_disponibilidad_fuentes_territoriales_2026-09-30.json")
            with self.assertRaisesRegex(ValueError, "TERRITORIAL_REFERENCE_DECISION_MISSING"):
                validate_matrix(root)

    def test_owner_accepted_crosswalk_is_reconciled_in_m07_not_blocking(self):
        for territory in ("Aragón", "Castilla y León", "Andalucía"):
            with self.subTest(territory=territory):
                plan = resolve(ROOT, territory)["plans"][0]
                self.assertEqual(plan["section_year_selected"], 2025)
                self.assertEqual(plan["section_year_required"], 2026)
                self.assertEqual(plan["electoral_2026_crosswalk_status"], "ACCEPTED_M07_RECONCILIATION")
                self.assertFalse(plan["generation_authorized_by_reference_decision"])
                self.assertNotEqual(plan["electoral_admissibility"], "BLOCKED")
                self.assertFalse(any(s["domain"] == "electoral_section_crosswalk" for s in plan["source_next_steps"]))

    def test_temporal_evidence_preserves_query_response_date_and_digest(self):
        evidence = json.loads(TEMPORAL.read_text(encoding="utf-8"))
        self.assertEqual(evidence["provider"], "Instituto Nacional de Estadística")
        self.assertTrue(evidence["checked_at"])
        population = evidence["checks"]["population_by_section"]
        sections = evidence["checks"]["census_sections"]
        for item in (population, sections):
            self.assertTrue(item["query"].startswith("https://"))
            self.assertTrue(item["preserved_response"])
            self.assertEqual(
                item["response_sha256"],
                hashlib.sha256(item["preserved_response"].encode("utf-8")).hexdigest(),
            )
        self.assertNotIn(2026, population["available_years"])
        self.assertEqual(population["latest_available_year"], 2025)
        self.assertIn(2026, sections["available_years"])
        self.assertEqual(sections["latest_available_year"], 2026)

    def test_temporal_substitution_without_preserved_evidence_blocks(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "configuracion").mkdir()
            shutil.copy2(MATRIX, root / "configuracion/preparacion_legislatura_vigente.yaml")
            shutil.copy2(REGISTRY, root / "configuracion/registro_electoral.yaml")
            with self.assertRaisesRegex(ValueError, "TEMPORAL_EVIDENCE_MISSING"):
                validate_matrix(root)

    def test_temporal_response_digest_mismatch_blocks(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "configuracion").mkdir()
            shutil.copy2(MATRIX, root / "configuracion/preparacion_legislatura_vigente.yaml")
            shutil.copy2(REGISTRY, root / "configuracion/registro_electoral.yaml")
            evidence = json.loads(TEMPORAL.read_text(encoding="utf-8"))
            evidence["checks"]["population_by_section"]["preserved_response"] += " alterado"
            target = root / "configuracion/evidencia_disponibilidad_fuentes_territoriales_2026-09-30.json"
            target.write_text(json.dumps(evidence), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "TEMPORAL_EVIDENCE_DIGEST_MISMATCH"):
                validate_matrix(root)

    def test_activation_exposes_resolved_source_plan_before_acquisition(self):
        plan = resolve(ROOT, "Principado de Asturias")["plans"][0]
        source_plan = plan["resolved_source_plan"]
        self.assertEqual(source_plan["schema"], "ddd.resolved-source-plan/1.0")
        self.assertEqual(source_plan["status"], "RESOLVED")
        self.assertEqual(source_plan["territory"]["territory_id"], "aut03")
        self.assertEqual(source_plan["territory"]["project_edition"], "2025")
        self.assertEqual(source_plan["temporal"], {
            "population_year": 2023,
            "section_year": 2023,
        })
        self.assertEqual(
            source_plan["sources"]["population"]["artifact"]["planned_path"],
            "inputs/65034.csv.zip",
        )
        self.assertEqual(
            source_plan["sources"]["population"]["fields"]["population"],
            "Total",
        )
        self.assertEqual(
            source_plan["sources"]["sectioning"]["fields"]["section_id"],
            "CUSEC",
        )
        # La edición administrativa 2025 no puede contaminar el binding runtime.
        self.assertEqual(source_plan["runtime"]["population_field"], "POP_2023")
        self.assertEqual(source_plan["runtime"]["section_id_field"], "CUSEC_KEY")

    def test_extremadura_2025_is_exact_but_electoral_stays_provisional(self):
        plan = resolve(ROOT, "Extremadura")["plans"][0]
        self.assertEqual(plan["population_year_selected"], 2025)
        self.assertEqual(plan["section_year_selected"], 2025)
        self.assertEqual(plan["territorial_action"], "REUSE")
        self.assertEqual(plan["territorial_reason"], "TERRITORIAL_DURABLE_CANDIDATE")
        self.assertEqual(plan["territorial_admissibility"], "ADMISSIBLE")
        # Excepción del propietario (29-10-2026): provisionales por sección, delta 0,46 % declarado.
        # Regla: adquirir mientras no haya fuente durable; reutilizarla una vez registrada.
        self.assertIn(plan["electoral_action"], {"ACQUIRE", "REUSE"})
        self.assertNotEqual(plan["electoral_admissibility"], "BLOCKED")
        self.assertEqual(plan["definitive_gap"]["source_candidate_votes"], 522418)
        self.assertEqual(plan["definitive_gap"]["definitive_candidate_votes"], 524837)
        self.assertEqual(plan["definitive_gap"]["gap_candidate_votes"], 2419)

    def test_andalucia_uses_reconciled_siel_with_2025_territorial_reference(self):
        state = {
            "territorial_source_declaration": "territorios/aut01/config/fuentes_oficiales.yaml",
            "territorial_sources_prepared": False,
            "electoral_source_prepared": False,
            "evidence": {},
        }
        with mock.patch(
            "herramientas.resolver_preparacion_legislatura._catalog_state",
            return_value=({"territory_id": "aut01"}, state),
        ):
            plan = resolve(ROOT, "Andalucía")["plans"][0]
        self.assertEqual(plan["population_year_selected"], 2025)
        self.assertEqual(plan["section_year_selected"], 2025)
        self.assertEqual(plan["section_year_required"], 2026)
        self.assertEqual(plan["territorial_action"], "ACQUIRE")
        self.assertEqual(plan["electoral_action"], "ACQUIRE")
        self.assertEqual(plan["electoral_reason"], "OFFICIAL_SPECIAL_ACQUISITION_AVAILABLE")
        self.assertEqual(plan["definitive_gap"]["source_candidate_votes"], 4157539)
        self.assertEqual(plan["definitive_gap"]["definitive_candidate_votes"], 4157539)
        self.assertEqual(plan["definitive_gap"]["gap_candidate_votes"], 0)

    def test_aragon_source_receipt_is_repaired_without_reacquiring_historical_product(self):
        froz = _raiz_congelada_t349()  # T-349: estado congelado, no el vivo
        froz_cat = froz / "configuracion/catalogo_preparacion.yaml"
        plan = resolve(froz, "Aragón")["plans"][0]
        candidate = plan["territorial_candidate"]
        # Regla: el candidato es el receipt durable que el catálogo declara vigente
        # (F10 independiente si sigue sin promover; si no, la preparación).
        live = next(
            r for r in yaml.safe_load(froz_cat.read_text(encoding="utf-8"))["territories"]
            if r["territory_id"] == "aut02"
        )["editions"]["2025"]
        declared = live.get("independent_source_evidence") or live["preparation_evidence"]
        for key in ("run_id", "artifact_name", "artifact_sha256"):
            self.assertEqual(candidate[key], declared[key])
        self.assertEqual(candidate["reason"], "TERRITORIAL_DURABLE_CANDIDATE")
        self.assertEqual(plan["territorial_action"], "REUSE_TEMPORAL_SUBSTITUTION")
        self.assertEqual(plan["territorial_admissibility"], "ADMISSIBLE_TEMPORAL_SUBSTITUTION")
        # T-349: el recibo electoral de Aragón del commit base (fixture congelada) lleva el id legacy: no es reutilizable.
        fix = ROOT / "tests/fixtures/t349_base/raiz"
        cat = yaml.safe_load((fix / "configuracion/catalogo_preparacion.yaml").read_text(encoding="utf-8"))
        rel = next(r for r in cat["territories"] if r["territory_id"] == "aut02")["editions"]["2025"]["evidence"]["electoral_source"]
        eleccion = json.loads((fix / rel).read_text(encoding="utf-8"))["election_id"]
        c = rpl_t349._electoral_candidate(froz, "aut02", {"electoral_source_prepared": True, "evidence": {"electoral_source": str(fix / rel)}}, eleccion)
        self.assertEqual(c["reason"], "ELECTORAL_ID_NO_CANONICO")
        self.assertEqual(rpl_t349._electoral_admissibility("ACQUIRE", c), "NOT_ACCREDITED")
        state = next(
            r for r in yaml.safe_load(froz_cat.read_text(encoding="utf-8"))["territories"]
            if r["territory_id"] == "aut02"
        )["editions"]["2025"]
        self.assertTrue(state["territorial_product_available"])
        # Regla: la preparación y el M06 vigentes proceden del mismo run de producción, sea
        # cual sea la última ejecución completa registrada (el checkpoint avanza a M08 con la 04).
        checkpoint = state["last_valid_checkpoint"]
        self.assertIn(checkpoint["stage"], {"M06", "M08"})
        product = json.loads(ruta_existente(froz, state["evidence"]["territorial_product"]).read_text(encoding="utf-8"))
        # El M06 puede salir de un run posterior que reutiliza la fuente (p. ej. GerryChain 50):
        # su manifiesto productor debe declarar como paquete fuente la preparación vigente.
        producer = json.loads(ruta_existente(froz, product["producer_manifest_path"]).read_text(encoding="utf-8"))  # T-220
        source = producer["inputs"]["source_package_artifact"]
        # T-312: invariante de linaje, no run fijo. Una preparación posterior que reutiliza el mismo
        # paquete P10 (otro run, mismo package_sha256 y compatibilidad) conserva el M06 vigente.
        prep = state["preparation_evidence"]
        if prep["run_id"] == source["run_id"]:
            self.assertEqual(prep["artifact_sha256"], source["artifact_sha256"])
        else:
            receipts = sorted((froz / "territorios" / "aut02" / "evidencia" / "fuentes_territoriales" / "2025")
                              .glob(f"*/{source['run_id']}/receipt.json"))
            self.assertEqual(len(receipts), 1, f"sin receipt durable del paquete fuente del M06 ({source['run_id']})")
            producer_receipt = json.loads(receipts[0].read_text(encoding="utf-8"))
            self.assertEqual(producer_receipt["artifact_sha256"], source["artifact_sha256"])
            for key in ("package_sha256", "compatibility_identity_sha256"):
                self.assertEqual(prep[key], producer_receipt[key], f"linaje roto en {key}")
        self.assertNotIn("stage", prep)

    def test_castilla_y_leon_source_receipt_is_repaired_without_erasing_historical_product(self):
        # Fixture histórica deliberada: la reparación del receipt territorial debe
        # seguir evaluándose aunque el catálogo vivo incorpore después un receipt
        # electoral reusable. El resolvedor y sus validadores siguen siendo reales.
        state = {
            "territorial_source_declaration": "territorios/aut07/config/fuentes_oficiales.yaml",
            "territorial_sources_prepared": True,
            "territorial_product_available": True,
            "electoral_source_prepared": False,
            "electoral_product_available": True,
            "last_valid_checkpoint": {"run_id": 35889595424, "stage": "M06"},
            "preparation_evidence": {
                "run_id": 35610439734,
                "artifact_name": "ddd-source-package-castilla_y_leon-2025-35610439734",
                "artifact_sha256": "c93bd597eda3f3a7cae82ab07d8633a10a8d9079a39eb474c3bf5018b23efc6d",
                "package_sha256": "37eecb1a37e7bde56246a04866b09056e73088c91064043604d9ba22bf015752",
                "source_commit": "0c516d79e2eaa36966deb016bcf57aafff9c4409",
                "population_year": 2025,
                "section_year": 2025,
                "territorial_identity_sha256": "380dc48849ae078bf6c51144eb98e295be3306d9e66098f82a6b4e61cffa825c",
                "receipt_path": "territorios/aut07/evidencia/fuentes_territoriales/2025/380dc48849ae078bf6c51144eb98e295be3306d9e66098f82a6b4e61cffa825c/35610439734/receipt.json",
            },
            "evidence": {
                "territorial_product": "territorios/aut07/evidencia/catalogo/territorial_product_2025.json",
                "territorial_product_source_lineage": "territorios/aut07/evidencia/linaje_producto_territorial/35889595424.json",
            },
        }
        with mock.patch(
            "herramientas.resolver_preparacion_legislatura._catalog_state",
            return_value=({"territory_id": "aut07"}, state),
        ):
            plan = resolve(ROOT, "Castilla y León")["plans"][0]

        candidate = plan["territorial_candidate"]
        # T-349: el paquete histórico lleva el id legacy en el nombre del artefacto: sin alias no es reutilizable.
        self.assertEqual(candidate["reason"], "TERRITORIAL_ID_NO_CANONICO")
        self.assertEqual(candidate["registered_artifact_name"], "ddd-source-package-castilla_y_leon-2025-35610439734")
        # La reparación del receipt se sigue evaluando con el id canónico: mismo run, mismos SHA y misma ruta de receipt.
        import tempfile
        canonico = dict(state, preparation_evidence=dict(state["preparation_evidence"], artifact_name="ddd-source-package-aut07-2025-35610439734"))
        with tempfile.TemporaryDirectory() as td, mock.patch(
            "herramientas.resolver_preparacion_legislatura._catalog_state",
            return_value=({"territory_id": "aut07"}, canonico),
        ):
            candidate = resolve(ROOT, "Castilla y León")["plans"][0]["territorial_candidate"]
        self.assertEqual(candidate["run_id"], 35610439734)
        self.assertEqual(candidate["artifact_name"], "ddd-source-package-aut07-2025-35610439734")
        self.assertEqual(candidate["package_sha256"], "37eecb1a37e7bde56246a04866b09056e73088c91064043604d9ba22bf015752")
        self.assertEqual(
            candidate["receipt_path"],
            "territorios/aut07/evidencia/fuentes_territoriales/2025/380dc48849ae078bf6c51144eb98e295be3306d9e66098f82a6b4e61cffa825c/35610439734/receipt.json",
        )
        self.assertEqual(candidate["reason"], "TERRITORIAL_COMPATIBILITY_REPORT_MISSING")
        self.assertEqual(plan["territorial_action"], "ACQUIRE")
        self.assertEqual(plan["electoral_action"], "ACQUIRE")
        self.assertEqual(plan["electoral_candidate"]["reason"], "ELECTORAL_PACKAGE_MISSING")
        self.assertTrue(state["territorial_product_available"])
        self.assertEqual(state["last_valid_checkpoint"], {"run_id": 35889595424, "stage": "M06"})
        self.assertEqual(
            state["evidence"]["territorial_product_source_lineage"],
            "territorios/aut07/evidencia/linaje_producto_territorial/35889595424.json",
        )
        self.assertNotIn("stage", state["preparation_evidence"])

    def test_historical_product_source_lineage_preserves_direct_producer_observation(self):
        cases = {
            "aut02": (36321736287, 35728613828, "f13310ea23ab914d35ca2f08e05eb2d96820a702ca9d50e772a1e16ec99a7be2"),
            "aut07": (35889595424, 35610439734, "37eecb1a37e7bde56246a04866b09056e73088c91064043604d9ba22bf015752"),
        }
        for territory, (product_run, source_run, package_sha) in cases.items():
            path = ROOT / f"territorios/{territory}/evidencia/linaje_producto_territorial/{product_run}.json"
            lineage = json.loads(path.read_text(encoding="utf-8"))
            observation = lineage["producer_observation"]
            with self.subTest(territory=territory):
                self.assertEqual(lineage["schema"], "ddd.territorial-product-source-lineage/1.0")
                self.assertEqual(observation["observed_source_package_run_id"], source_run)
                self.assertEqual(observation["observed_source_execution_package_sha256"], package_sha)
                self.assertEqual(
                    observation["response_sha256"],
                    hashlib.sha256(observation["preserved_response"].encode("utf-8")).hexdigest(),
                )

    def test_andalucia_special_official_acquisition_overrides_legacy_provisional_block(self):
        state = {
            "electoral_source_prepared": False,
            "evidence": {},
        }
        row = {
            "territory_id": "aut01",
            "name": "Andalucía",
            "election_id": "andalucia_parlamento_2026",
            "election_date": "2026-05-17",
            "electoral": {
                "source": "legacy provisional",
                "action": "BLOCKED_PROVISIONAL",
            },
        }
        candidate, action = _electoral_plan(ROOT, "aut01", state, row)
        self.assertEqual(action, "ACQUIRE")
        self.assertEqual(candidate["reason"], "OFFICIAL_SPECIAL_ACQUISITION_AVAILABLE")
        self.assertEqual(candidate["acquisition_kind"], "official_api_snapshot")
        self.assertEqual(candidate["provider"], "siel")
        self.assertEqual(candidate["source_status"], "VERIFIED_OFFICIAL_FINAL")

    def test_blocked_provisional_action_still_blocks_without_owner_exception(self):
        candidate, action = _electoral_plan(ROOT, "aut11", {}, {
            "territory_id": "aut11", "election_id": "extremadura_asamblea_2025-12-21", "election_date": "2025-12-21",
            "electoral": {"action": "BLOCKED_PROVISIONAL"},
        })
        self.assertEqual(action, "BLOCKED_PROVISIONAL")
        self.assertEqual(candidate["reason"], "PROVISIONAL_NOT_PRODUCTION_ELIGIBLE")

    def test_andalucia_matrix_describes_current_siel_source(self):
        state = {
            "territorial_source_declaration": "territorios/aut01/config/fuentes_oficiales.yaml",
            "territorial_sources_prepared": False,
            "electoral_source_prepared": False,
            "evidence": {},
        }
        with mock.patch(
            "herramientas.resolver_preparacion_legislatura._catalog_state",
            return_value=({"territory_id": "aut01"}, state),
        ):
            plan = resolve(ROOT, "Andalucía")["plans"][0]
        self.assertEqual(plan["electoral_action"], "ACQUIRE")
        self.assertEqual(plan["electoral_reason"], "OFFICIAL_SPECIAL_ACQUISITION_AVAILABLE")
        self.assertIn("SIEL", str(plan["electoral_source"]))
        self.assertEqual(plan["definitive_gap"]["gap_candidate_votes"], 0)
        self.assertEqual(plan["definitive_gap"]["definitive_candidate_votes"], 4157539)
        self.assertEqual(plan["definitive_gap"]["source_candidate_votes"], 4157539)

    def test_partial_acquisition_reuses_electoral_but_replaces_wrong_year_territorial(self):
        state = {
            "territorial_source_declaration": "territorios/aut12/config/fuentes_oficiales.yaml",
        }
        territorial_candidate = {
            "reusable": False,
            "reason": "TERRITORIAL_POPULATION_YEAR_MISMATCH",
            "observed_population_year": 2025,
            "observed_section_year": 2025,
        }
        electoral_candidate = {
            "reusable": True,
            "reason": "ELECTORAL_DURABLE_CANDIDATE",
        }
        with (
            mock.patch(
                "herramientas.resolver_preparacion_legislatura._catalog_state",
                return_value=({"territory_id": "aut12"}, state),
            ),
            mock.patch(
                "herramientas.resolver_preparacion_legislatura._territorial_candidate",
                return_value=territorial_candidate,
            ),
            mock.patch(
                "herramientas.resolver_preparacion_legislatura._electoral_plan",
                return_value=(electoral_candidate, "REUSE"),
            ),
        ):
            plan = resolve(ROOT, "Galicia")["plans"][0]

        self.assertEqual(plan["territorial_action"], "ACQUIRE")
        self.assertEqual(
            plan["territorial_reason"],
            "TERRITORIAL_POPULATION_YEAR_MISMATCH",
        )
        self.assertEqual(plan["electoral_action"], "REUSE")


    def test_missing_sources_fixture_acquires_both_without_reading_live_catalog_state(self):
        state = {
            "territorial_sources_prepared": False,
            "electoral_source_prepared": False,
            "evidence": {},
        }
        with mock.patch(
            "herramientas.resolver_preparacion_legislatura._catalog_state",
            return_value=({"territory_id": "aut05"}, state),
        ):
            plan = resolve(ROOT, "Canarias")["plans"][0]
        self.assertEqual(plan["territorial_action"], "ACQUIRE")
        self.assertEqual(plan["territorial_reason"], "TERRITORIAL_PACKAGE_MISSING")
        self.assertEqual(plan["electoral_action"], "ACQUIRE")
        self.assertEqual(plan["electoral_reason"], "ELECTORAL_PACKAGE_MISSING")

    def test_canarias_reacquires_territorial_but_reuses_current_electoral_receipt(self):
        state = {
            "territorial_source_declaration": "territorios/aut05/config/fuentes_oficiales.yaml",
        }
        territorial_candidate = {
            "reusable": False,
            "reason": "TERRITORIAL_POPULATION_YEAR_MISMATCH",
            "observed_population_year": 2025,
            "observed_section_year": 2025,
        }
        electoral_candidate = {
            "reusable": True,
            "reason": "ELECTORAL_DURABLE_CANDIDATE",
        }
        with (
            mock.patch(
                "herramientas.resolver_preparacion_legislatura._catalog_state",
                return_value=({"territory_id": "aut05"}, state),
            ),
            mock.patch(
                "herramientas.resolver_preparacion_legislatura._territorial_candidate",
                return_value=territorial_candidate,
            ),
            mock.patch(
                "herramientas.resolver_preparacion_legislatura._electoral_plan",
                return_value=(electoral_candidate, "REUSE"),
            ),
        ):
            plan = resolve(ROOT, "Canarias")["plans"][0]
        self.assertEqual(plan["territorial_action"], "ACQUIRE")
        self.assertEqual(
            plan["territorial_reason"],
            "TERRITORIAL_POPULATION_YEAR_MISMATCH",
        )
        self.assertEqual(plan["electoral_action"], "REUSE")
        self.assertEqual(plan["electoral_reason"], "ELECTORAL_DURABLE_CANDIDATE")

    def test_population_and_section_years_are_separate_from_project_edition(self):
        declaration = build_declaration(
            "Aragón",
            2025,
            population_year=2025,
            section_year=2026,
        )
        territory = declaration["territory"]
        self.assertEqual(territory["edition"], 2025)
        self.assertEqual(territory["population_year"], 2025)
        self.assertEqual(territory["section_year"], 2026)
        self.assertNotIn("source_year", territory)
        self.assertEqual(
            declaration["source_bindings"]["secciones_censales"]["materialized_path"],
            "inputs/seccionado_2026.zip",
        )
        with self.assertRaisesRegex(ValueError, "population_year y section_year"):
            build_declaration("Comunidad de Madrid", 2025)

    def test_current_legislature_workflow_uses_codauto_labels_and_resolves_them(self):
        workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
        self.assertEqual(workflow["name"], "_P00 en retirada · Legislatura")
        triggers = workflow.get("on") or workflow.get(True)
        options = triggers["workflow_dispatch"]["inputs"]["territory"]["options"]
        self.assertEqual(options[0], "Todos")
        self.assertEqual(options[1], "01 Andalucía")
        self.assertEqual(options[7], "07 Castilla y León")
        # Tras las 19 etiquetas CODAUTO van los territorios piloto.
        self.assertEqual(options[19], "19 Melilla")
        self.assertEqual(options[20:], [row["name"] for row in load_pilot_territories(ROOT / "configuracion/catalogo_territorios_espana_2025.yaml")])
        plain = resolve(ROOT, "Aragón")
        coded = resolve(ROOT, "02 Aragón")
        self.assertEqual(coded, plain)

    def test_workflow_keeps_01_and_03_independent_and_never_runs_all_19(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("uses: ./.github/workflows/p10-fuentes.yml", workflow)
        self.assertIn("uses: ./.github/workflows/p10-fuentes.yml", workflow)
        self.assertIn("prepare_one exige un territorio concreto", workflow)
        self.assertNotIn("ejecucion-completa-proyecto.yml", workflow)
        self.assertNotIn("p20-distritos.yml", workflow)
        self.assertNotIn("incorpor", workflow.lower())
        self.assertNotIn("publicar visor", workflow.lower())

    def test_workflow_requires_durable_pair_after_effective_preparations(self):
        data = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
        pair_job = data["jobs"]["registrar_par"]
        self.assertEqual(pair_job["needs"], ["planificar", "territorial", "electoral"])
        self.assertIn("needs.territorial.result != 'failure'", str(pair_job["if"]))
        self.assertIn("needs.electoral.result != 'failure'", str(pair_job["if"]))
        result_job = data["jobs"]["resultado"]
        self.assertIn("registrar_par", result_job["needs"])
        terminal = "\n".join(step.get("run", "") for step in result_job["steps"])
        self.assertIn("PAIR_RESULT", terminal)
        self.assertIn("Las preparaciones terminaron sin un par durable válido", terminal)

    def test_partial_preparation_cannot_materialize_pair(self):
        remote = {
            "schema": "ddd.prepared-source-pair-artifact-verification/1.0",
        }
        # T-349: estado congelado del commit base (sin mocks). (a) Preparación territorial parcial: el par no se materializa.
        import shutil, tempfile
        with tempfile.TemporaryDirectory() as td:
            raiz = Path(td) / "r"
            shutil.copytree(_raiz_congelada_t349(), raiz, symlinks=True)
            cat_path = raiz / "configuracion/catalogo_preparacion.yaml"
            cat = yaml.safe_load(cat_path.read_text(encoding="utf-8"))
            st = next(r for r in cat["territories"] if r["territory_id"] == "aut05")["editions"]["2025"]
            st["territorial_sources_prepared"] = False
            st.pop("preparation_evidence", None)
            cat_path.write_text(yaml.safe_dump(cat, allow_unicode=True, sort_keys=False), encoding="utf-8")
            with self.assertRaises(PreparedSourcePairBlock) as ctx:
                build_pair(root_dir=raiz, territory="Canarias", remote_verification=remote)
        message = str(ctx.exception)
        self.assertIn("PAIR_BLOCK", message)
        self.assertIn("territorial", message.lower())
        # (b) Estado real: territorial reutilizable, pero el registro electoral lleva el id viejo → ACQUIRE → sin par.
        with self.assertRaises(PreparedSourcePairBlock) as ctx:
            build_pair(root_dir=_raiz_congelada_t349(), territory="Canarias", remote_verification=remote)
        self.assertEqual(str(ctx.exception), "PAIR_BLOCK: fuente electoral efectiva no acreditada: ACQUIRE")

    def test_territorial_identity_change_blocks_geometric_reuse(self):
        historical = territorial_identity(
            territory_id="demo",
            edition="2025",
            population_year=2025,
            section_year=2025,
            package_sha256="a" * 64,
        )
        current = territorial_identity(
            territory_id="demo",
            edition="2025",
            population_year=2025,
            section_year=2026,
            package_sha256="b" * 64,
        )
        self.assertFalse(
            geometric_reuse_compatible(
                product_territorial_identity_sha256=historical["territorial_identity_sha256"],
                current_territorial_identity_sha256=current["territorial_identity_sha256"],
            )
        )

    def test_electoral_only_change_preserves_geometric_compatibility(self):
        territorial = territorial_identity(
            territory_id="demo",
            edition="2025",
            population_year=2025,
            section_year=2025,
            package_sha256="a" * 64,
        )
        old_electoral = electoral_identity(
            territory_id="demo",
            edition="2025",
            election_id="demo_2023",
            election_date="2023-05-28",
            artifact_sha256="b" * 64,
        )
        new_electoral = electoral_identity(
            territory_id="demo",
            edition="2025",
            election_id="demo_2027",
            election_date="2027-05-28",
            artifact_sha256="c" * 64,
        )
        self.assertNotEqual(
            old_electoral["electoral_identity_sha256"],
            new_electoral["electoral_identity_sha256"],
        )
        self.assertTrue(
            geometric_reuse_compatible(
                product_territorial_identity_sha256=territorial["territorial_identity_sha256"],
                current_territorial_identity_sha256=territorial["territorial_identity_sha256"],
            )
        )

    def test_failed_source_promotion_preserves_previous_product_receipt(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "configuracion").mkdir()
            (root / "territorios/demo/config").mkdir(parents=True)
            product = root / "territorios/demo/evidencia/catalogo/territorial_product_2025.json"
            product.parent.mkdir(parents=True)
            product.write_text('{"schema":"ddd.catalog-evidence/1.0","kind":"territorial_product"}\n', encoding="utf-8")
            declaration = root / "territorios/demo/config/fuentes_oficiales.yaml"
            declaration.write_text(
                "territory:\n  id: demo\n  business_name: Demo\n  edition: 2025\n  source_year: 2025\n",
                encoding="utf-8",
            )
            catalog = {
                "schema": "ddd-preparation-catalog/1.1",
                "territories": [{
                    "territory_id": "demo",
                    "name": "Demo",
                    "editions": {"2025": {
                        "territorial_source_declaration": "territorios/demo/config/fuentes_oficiales.yaml",
                        "territorial_sources_prepared": True,
                        "territorial_product_available": True,
                        "evidence": {"territorial_product": "territorios/demo/evidencia/catalogo/territorial_product_2025.json"},
                    }},
                }],
            }
            catalog_path = root / "configuracion/catalogo_preparacion.yaml"
            catalog_path.write_text(yaml.safe_dump(catalog, sort_keys=False), encoding="utf-8")
            before_product = product.read_bytes()
            before_catalog = catalog_path.read_bytes()
            invalid_package = root / "invalid-package"
            invalid_package.mkdir()
            with self.assertRaises(ValueError):
                promote_territorial(
                    root_dir=root,
                    territory_id="demo",
                    edition="2025",
                    package=invalid_package,
                    source_declaration=declaration,
                    run_id=999,
                    artifact_name="ddd-source-package-demo-2025-999",
                    artifact_sha256="d" * 64,
                    source_commit="e" * 40,
                )
            self.assertEqual(product.read_bytes(), before_product)
            self.assertEqual(catalog_path.read_bytes(), before_catalog)

    def test_synthetic_pair_contains_effective_receipts_and_separate_geometry_key(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "configuracion").mkdir()
            temporal = root / "configuracion/temporal.json"
            temporal.write_text('{"ok":true}\n', encoding="utf-8")
            temporal_sha = hashlib.sha256(temporal.read_bytes()).hexdigest()
            (root / "configuracion/catalogo_preparacion.yaml").write_text(
                yaml.safe_dump({
                    "territories": [{
                        "territory_id": "demo",
                        "editions": {"2025": {
                            "territorial_product_available": False,
                            "evidence": {},
                        }},
                    }]
                }),
                encoding="utf-8",
            )
            compatibility_identity = "f" * 64
            territorial = territorial_identity(
                territory_id="demo",
                edition="2025",
                population_year=2025,
                section_year=2026,
                package_sha256="a" * 64,
                compatibility_identity_sha256=compatibility_identity,
            )
            synthetic_plan = {
                "plans": [{
                    "territory_id": "demo",
                    "name": "Demo",
                    "project_edition": "2025",
                    "election_id": "demo_2026",
                    "election_date": "2026-01-01",
                    "population_year_required": 2026,
                    "population_year_selected": 2025,
                    "population_reference_date": "2025-01-01",
                    "section_year_required": 2026,
                    "section_year_selected": 2026,
                    "section_reference_label": "Secciones_2026",
                    "temporal_evidence": {
                        "path": "configuracion/temporal.json",
                        "sha256": temporal_sha,
                        "provider": "INE",
                        "checked_at": "2026-09-30T10:51:00+02:00",
                    },
                    "territorial_action": "REUSE_TEMPORAL_SUBSTITUTION",
                    "electoral_action": "REUSE",
                    "territorial_candidate": {
                        "run_id": 10,
                        "artifact_name": "ddd-source-package-demo-2025-10",
                        "artifact_sha256": "b" * 64,
                        "package_sha256": "a" * 64,
                        "source_commit": "c" * 40,
                        "declaration": "territorios/demo/config/fuentes.yaml",
                        "receipt_path": "territorios/demo/evidencia/fuentes/receipt.json",
                        "territorial_identity_sha256": territorial["territorial_identity_sha256"],
                        "compatibility_report_member": "compatibilidad_poblacion_seccionado.json",
                        "compatibility_report_sha256": "e" * 64,
                        "compatibility_identity_sha256": compatibility_identity,
                    },
                    "electoral_candidate": {
                        "run_id": 20,
                        "artifact_name": "ddd-electoral-package-demo-2025-20",
                        "artifact_sha256": "d" * 64,
                        "source_commit": "e" * 40,
                        "receipt": "territorios/demo/evidencia/electoral/receipt.json",
                        "provenance_reference": "configuracion/registro_electoral.yaml",
                    },
                }]
            }
            remote = {
                "schema": "ddd.prepared-source-pair-artifact-verification/1.0",
                "territorial": {
                    "run_id": 10, "artifact_id": 101,
                    "artifact_name": "ddd-source-package-demo-2025-10",
                    "artifact_sha256": "b" * 64, "expired": False,
                },
                "electoral": {
                    "run_id": 20, "artifact_id": 202,
                    "artifact_name": "ddd-electoral-package-demo-2025-20",
                    "artifact_sha256": "d" * 64, "expired": False,
                },
            }
            with mock.patch(
                "herramientas.registrar_par_fuentes_legislatura.resolve",
                return_value=synthetic_plan,
            ):
                pair = build_pair(
                    root_dir=root,
                    territory="Demo",
                    remote_verification=remote,
                )
            self.assertEqual(pair["schema"], PAIR_SCHEMA)
            self.assertEqual(
                pair["geometric_compatibility_key"],
                territorial["territorial_identity_sha256"],
            )
            self.assertEqual(pair["references"]["population"]["year"], 2025)
            self.assertEqual(pair["references"]["sectioning"]["year"], 2026)
            self.assertEqual(pair["temporal_evidence"]["sha256"], temporal_sha)

    def test_plan_exposes_package_state_and_precise_reason_for_all_19(self):
        plans = resolve(ROOT, "Todos")["plans"]
        self.assertEqual(len(plans), 19 + len(__import__("herramientas.catalogo_territorios",fromlist=["x"]).load_pilot_territories(ROOT / "configuracion/catalogo_territorios_espana_2025.yaml")))
        for plan in plans:
            with self.subTest(territory=plan["territory_id"]):
                self.assertIn(
                    plan["territorial_package_state"],
                    {"READY_REUSABLE", "ACQUIRE_REQUIRED"},
                )
                self.assertTrue(plan["territorial_reason"])
                self.assertIn(
                    plan["electoral_package_state"],
                    {"READY_REUSABLE", "ACQUIRE_REQUIRED", "BLOCKED_PROVISIONAL"},
                )
                self.assertTrue(plan["electoral_reason"])

    def test_remote_reuse_requires_complete_paginated_inventory(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("gh api --paginate --slurp", workflow)
        self.assertIn("total=\"$(jq -r '.total_count'", workflow)
        self.assertIn("received=\"$(jq -r '.artifacts|length'", workflow)
        self.assertIn("BLOCKED_DURABLE_INVENTORY", workflow)

    def test_matrix_does_not_invent_unknown_definitive_vote_gaps(self):
        matrix = yaml.safe_load(MATRIX.read_text(encoding="utf-8"))
        for row in matrix["territories"]:
            electoral = row["electoral"]
            status = electoral.get("definitive_gap_status")
            if status in {"NOT_DECLARED", "NOT_EVALUATED"}:
                with self.subTest(territory=row["territory_id"]):
                    self.assertNotIn("gap_candidate_votes", electoral)
                    self.assertNotIn("definitive_candidate_votes", electoral)
                    self.assertNotIn("source_candidate_votes", electoral)



class PreparedPairIntegrationRegressionTests(unittest.TestCase):
    def test_melilla_reusable_candidate_builds_pair_with_compatibility_metadata(self):
        froz = _raiz_congelada_t349()  # T-349: estado congelado, no el vivo
        # T-349: el recibo electoral de Melilla del commit base (fixture congelada) lleva el id legacy → se prepara de nuevo;
        # el caso REUSE usa una copia con el id canónico (aut19) y su artefacto canónico.
        import tempfile
        from herramientas import resolver_preparacion_legislatura as rpl
        _orig = rpl._catalog_state
        _tmp = tempfile.TemporaryDirectory()
        self.addCleanup(_tmp.cleanup)
        fix = ROOT / "tests/fixtures/t349_base/raiz"
        fix_cat = yaml.safe_load((fix / "configuracion/catalogo_preparacion.yaml").read_text(encoding="utf-8"))
        fix_rel = next(r for r in fix_cat["territories"] if r["territory_id"] == "aut19")["editions"]["2025"]["evidence"]["electoral_source"]
        congelado = json.loads((fix / fix_rel).read_text(encoding="utf-8"))
        self.assertEqual(congelado["territory_id"], __import__("ddd_core.territorio_ids", fromlist=["x"]).id_legacy("aut19"))
        c_viejo = rpl._electoral_candidate(froz, "aut19", {"electoral_source_prepared": True, "evidence": {"electoral_source": str(fix / fix_rel)}},
                                           congelado["election_id"])
        self.assertEqual(c_viejo["reason"], "ELECTORAL_ID_NO_CANONICO")

        def _state_canonico(root, territory_id, edition):
            row, st = _orig(root, territory_id, edition)
            receipt = dict(congelado, territory_id="aut19", artifact_name=f"ddd-electoral-package-aut19-2025-{congelado['run_id']}")
            out = Path(_tmp.name) / "receipt.json"
            out.write_text(json.dumps(receipt), encoding="utf-8")
            return row, {**st, "evidence": {**st["evidence"], "electoral_source": str(out)}}

        patcher = mock.patch.object(rpl, "_catalog_state", _state_canonico)
        patcher.start()
        self.addCleanup(patcher.stop)
        plan = resolve(froz, "Melilla")["plans"][0]
        self.assertEqual(plan["territorial_action"], "REUSE")
        self.assertEqual(plan["electoral_action"], "REUSE")

        territorial = plan["territorial_candidate"]
        electoral = plan["electoral_candidate"]
        catalog = yaml.safe_load((froz / "configuracion/catalogo_preparacion.yaml").read_text(encoding="utf-8"))
        state = next(
            row for row in catalog["territories"]
            if row["territory_id"] == "aut19"
        )["editions"]["2025"]
        prep = state["preparation_evidence"]

        self.assertEqual(
            territorial["compatibility_report_sha256"],
            prep["compatibility_report_sha256"],
        )
        self.assertEqual(
            territorial["compatibility_identity_sha256"],
            prep["compatibility_identity_sha256"],
        )
        self.assertEqual(
            territorial["compatibility_report_member"],
            prep["compatibility_report_member"],
        )

        remote = {
            "schema": "ddd.prepared-source-pair-artifact-verification/1.0",
            "territorial": {
                "run_id": territorial["run_id"],
                "artifact_id": 1,
                "artifact_name": territorial["artifact_name"],
                "artifact_sha256": territorial["artifact_sha256"],
                "expired": False,
            },
            "electoral": {
                "run_id": electoral["run_id"],
                "artifact_id": 2,
                "artifact_name": electoral["artifact_name"],
                "artifact_sha256": electoral["artifact_sha256"],
                "expired": False,
            },
        }

        pair = build_pair(
            root_dir=froz,
            territory="Melilla",
            remote_verification=remote,
        )
        self.assertEqual(
            pair["territorial_source"]["compatibility_report_sha256"],
            prep["compatibility_report_sha256"],
        )
        self.assertEqual(
            pair["territorial_source"]["compatibility_report_member"],
            prep["compatibility_report_member"],
        )


if __name__ == "__main__":
    unittest.main()
