"""Version: 1.0.9; name: full execution planning tests; date: 2026-12-01.
Scope: 00 planning, durable evidence gates, and incompatible product replanning.
Status: candidate. Change/reason: T-613: P00NuevaTests incluye «Qué producir», la opción «Recuperar resultados ya calculados» y el job `par` de la cadena (listas exactas ampliadas, nada se quita).
  1.0.8: T-591a-3b (D-245): las aserciones sobre la 00 antigua y la Legislatura (en retirada) apuntan a su sitio nuevo (p00-campana, p00-cadena, campana_registro, campana_estado).
  1.0.7: T-573 PR-2, the job list includes conservar_producto_territorial right after puerta_02.
  1.0.6: T-322 the Castilla-La Mancha durable-reuse case reads the frozen pre-r3 root (tests/fixtures/previo_r3), not live state.
Previous: legacy/tests/test_ejecucion_completa_v1.0.8.py.
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path
import unittest
from unittest import mock
import yaml

from tests._previo_r3 import raiz_previo_r3
from herramientas.resolver_ejecucion_completa import _run_from_artifact, build_plan
from herramientas.escribir_manifest_ejecucion_completa import optimization_lineage

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github" / "workflows"
ORCH = WF / "ejecucion-completa-proyecto.yml"
P00 = WF / "p00-campana.yml"  # T-591a-3b
CADENA = WF / "p00-cadena.yml"  # T-591a-3b


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def triggers(path: Path) -> dict:
    data = load(path)
    return data.get("on") or data.get(True) or {}


def _paso(job: dict, nombre: str) -> dict:
    return next(p for p in job["steps"] if p.get("name") == nombre)


class FullProjectOrchestratorTests(unittest.TestCase):

    def test_newly_produced_artifacts_do_not_reuse_previous_digest(self):
        orchestration = ORCH.read_text(encoding="utf-8")
        self.assertIn(
            "needs.preparar_territorial.result != 'success' && needs.planificar.outputs.existing_territorial_source_digest || ''",
            orchestration,
        )
        self.assertIn(
            "needs.generar.result != 'success' && needs.planificar.outputs.existing_territorial_product_digest || ''",
            orchestration,
        )
        self.assertIn(
            "needs.preparar_electoral.result != 'success' && needs.planificar.outputs.existing_electoral_source_digest || ''",
            orchestration,
        )
        self.assertIn(
            "needs.incorporar.result != 'success' && needs.planificar.outputs.existing_electoral_product_digest || ''",
            orchestration,
        )
        self.assertNotIn("result == 'success' && '' || needs.planificar.outputs.existing_", orchestration)

    def test_run_id_se_extrae_del_nombre_real_del_artefacto(self):
        self.assertEqual(_run_from_artifact("ddd-state-123456-M06", 999999), 123456)
        self.assertEqual(_run_from_artifact("ddd-state-654321-M08", None), 654321)
        self.assertEqual(_run_from_artifact("ddd-source-package-galicia-2025-777777", 1), 777777)

    def test_orchestrator_exposes_only_functional_controls(self):
        data = load(ORCH)
        self.assertEqual(data["name"], "_P00 en retirada · 00 antigua")  # T-614
        inputs = triggers(ORCH)["workflow_dispatch"]["inputs"]
        self.assertEqual(list(inputs), ["territory_id", "data_edition", "execution_mode", "optimization_algorithm", "motor", "publication_mode", "publish_result", "lanzado_por_eleccion", "cadena_electoral", "cadena_origen_run_id"])
        self.assertEqual(
            inputs["execution_mode"]["options"],
            [
                "Reutilizar progreso existente",
                "Generar desde fuente territorial acreditada",
                "Ejecutar desde el principio",
            ],
        )
        self.assertEqual(inputs["optimization_algorithm"]["options"], ["Canónico", "GerryChain", "GerryChain 25", "GerryChain 50"])
        self.assertEqual(inputs["publication_mode"]["options"], ["electoral", "territorial_only"])
        self.assertFalse(inputs["publish_result"]["default"])
        dumped = yaml.safe_dump(inputs, allow_unicode=True)
        for forbidden in ("checkpoint_run_id:", "from_stage:", "to_stage:", "product:"):
            self.assertNotIn(forbidden, dumped)

    def test_orchestrator_runs_safe_premerge_smoke_directly(self):
        t = triggers(ORCH)
        self.assertIn("workflow_call", t)
        self.assertIn("pull_request", t)
        call_inputs = t["workflow_call"]["inputs"]
        self.assertIn("source_ref", call_inputs)
        self.assertIn("persist_state", call_inputs)
        text = ORCH.read_text(encoding="utf-8")
        self.assertIn("github.event_name == 'pull_request' && 'Castilla-La Mancha'", text)
        self.assertIn("github.event_name == 'pull_request' && '2025'", text)
        self.assertIn("github.event_name == 'pull_request' && 'Ejecutar desde el principio'", text)
        self.assertIn("github.event_name == 'pull_request' && 'Canónico'", text)
        self.assertIn("github.event_name == 'pull_request' && 'electoral'", text)
        self.assertIn("inputs.publication_mode || 'electoral'", text)
        self.assertIn('if [[ "$GITHUB_EVENT_NAME" == "pull_request" ]]', text)
        self.assertIn("persist=false", text)
        self.assertIn("publish=false", text)
        self.assertIn('[[ "$persist" == "true" && "$GITHUB_REF_NAME" != "main" ]]', text)
        self.assertIn("La persistencia durable sólo está permitida desde main", text)
        self.assertIn(
            '"$pre_m04_planned" == "true" && "$persist" != "true" && "$GITHUB_EVENT_NAME" != "pull_request"',
            text,
        )
        jobs = load(ORCH)["jobs"]
        self.assertIn(
            "github.event_name != 'pull_request'",
            str(jobs["preparar_territorial"]["if"]),
        )
        self.assertIn(
            "github.event_name != 'pull_request'",
            str(jobs["puerta_01"]["if"]),
        )
        self.assertIn(
            "needs.puerta_01.result == 'success'",
            str(jobs["acreditar_generacion"]["if"]),
        )
        self.assertIn(
            "needs.puerta_01.result == 'success'",
            str(jobs["generar"]["if"]),
        )

    def test_premerge_smoke_cannot_persist_catalog_state(self):
        for name in (
            "../../tests/fixtures/p10_vistas/_p11-territoriales.yml",
            "../../tests/fixtures/p10_vistas/_p12-electorales.yml",
            "p20-distritos.yml",
            "p30-resultados-electorales.yml",
        ):
            text = (WF / name).read_text(encoding="utf-8")
            self.assertIn("persist_state", text, name)
        self.assertIn("needs.resolver.outputs.persist_state", load(WF / "../../tests/fixtures/p10_vistas/_p11-territoriales.yml")["jobs"]["registrar"]["if"])
        self.assertIn("needs.resolver.outputs.persist_state", load(WF / "../../tests/fixtures/p10_vistas/_p12-electorales.yml")["jobs"]["registrar"]["if"])
        self.assertIn("(needs.entrada.outputs.persist_state == 'true')", load(WF / "p20-distritos.yml")["jobs"]["registrar"]["if"])  # T-377
        # T-376: el registro va dentro del job de P30; solo corre con `persistir` (de `persist_state`, que la 00 pasa) y tras el éxito
        for step in load(WF / "p30-resultados-electorales.yml")["jobs"]["incorporar"]["steps"]:
            if step.get("working-directory") == "persistidor":
                self.assertIn("needs.resolver.outputs.persistir == 'true'", step["if"])
        self.assertIn("toJSON(inputs.persist_state)", (WF / "p30-resultados-electorales.yml").read_text(encoding="utf-8"))

    def test_orchestrator_false_persistence_is_respected_by_generation(self):
        orchestration=load(ORCH)
        generation=load(WF / "p20-distritos.yml")
        generar=orchestration["jobs"]["generar"]["with"]
        self.assertEqual(
            generar["persist_state"],
            "${{ needs.planificar.outputs.persist_state == 'true' }}",
        )
        generation_triggers=triggers(WF / "p20-distritos.yml")
        self.assertEqual(
            generation_triggers["workflow_call"]["inputs"]["invocation_context"]["default"],
            "reusable",
        )
        # T-377: la regla del antiguo job `ruta` la aplica el job `entrada` (reusable + persist_state=false ⇒ no persiste).
        self.assertIn('if [[ "$IN_INVOCATION_CONTEXT" != reusable || "$IN_PERSIST_STATE" == true ]]; then persist_state=true; else persist_state=false; fi',
                      generation["jobs"]["entrada"]["steps"][0]["run"])

    def test_manual_generation_does_not_require_gerrychain_contract(self):
        data = load(ORCH)
        outputs = data["jobs"]["planificar"]["outputs"]
        self.assertIn("gerrychain_entrypoint", outputs)
        self.assertIn("require_unique_hashes", outputs)
        generation = data["jobs"]["generar"]["with"]
        self.assertIn("needs.planificar.outputs.gerrychain_entrypoint", generation["gerrychain_entrypoint"])
        self.assertIn("needs.planificar.outputs.require_unique_hashes", generation["require_unique_hashes"])
        dispatch_inputs = triggers(ORCH)["workflow_dispatch"]["inputs"]
        self.assertNotIn("gerrychain_entrypoint", dispatch_inputs)
        self.assertNotIn("require_unique_hashes", dispatch_inputs)

    def test_orchestrator_calls_business_phases_in_order(self):
        data = load(ORCH)
        jobs = data["jobs"]
        self.assertEqual(
            list(jobs),
            [
                "planificar",
                "verificar_fuentes_preparadas",
                "detectar_recuperacion_electoral",
                "preparar_territorial",
                "puerta_01",
                "acreditar_generacion",
                "generar",
                "puerta_02",
                "conservar_producto_territorial",
                "preparar_electoral",
                "clasificar_electoral",
                "puerta_03",
                "incorporar",
                "recuperar_electoral",
                "puerta_04",
                "actualizar_estado",
                "publicar",
                "campaign_status",
                "manifestar",
                "encadenar_par_y_04",
            ],
        )
        self.assertEqual(jobs["preparar_territorial"]["uses"], "./.github/workflows/p10-fuentes.yml")
        self.assertEqual(jobs["acreditar_generacion"]["uses"], "./.github/workflows/p20-distritos.yml")
        self.assertEqual(jobs["generar"]["uses"], "./.github/workflows/p20-distritos.yml")
        self.assertEqual(jobs["preparar_electoral"]["uses"], "./.github/workflows/p10-fuentes.yml")
        self.assertEqual(jobs["incorporar"]["uses"], "./.github/workflows/p30-resultados-electorales.yml")
        self.assertEqual(jobs["recuperar_electoral"]["uses"], "./.github/workflows/p70-archivo.yml")
        self.assertEqual(jobs["publicar"]["uses"], "./.github/workflows/p40-publicacion.yml")

    def test_business_phases_are_reusable(self):
        for name in (
            "../../tests/fixtures/p10_vistas/_p11-territoriales.yml",
            "p20-distritos.yml",
            "../../tests/fixtures/p10_vistas/_p12-electorales.yml",
            "p30-resultados-electorales.yml",
            "p40-publicacion.yml",
        ):
            self.assertIn("workflow_call", triggers(WF / name), name)

    def test_from_start_disables_checkpoint_and_prepared_package_reuse(self):
        generation = (WF / "p20-distritos.yml").read_text(encoding="utf-8")
        preparation = (WF / "../../tests/fixtures/p10_vistas/_p11-territoriales.yml").read_text(encoding="utf-8")
        self.assertIn('if [[ "$mode" == from_start ]]', generation)
        self.assertIn('echo "from_stage=M01"', generation)
        self.assertIn("reutilizar_si_ya_preparada", preparation)
        data = load(ORCH)
        expected = "${{ needs.planificar.outputs.execution_mode_internal != 'from_start' }}"
        self.assertEqual(data["jobs"]["preparar_territorial"]["with"]["reutilizar_si_ya_preparada"], expected)
        self.assertEqual(data["jobs"]["preparar_electoral"]["with"]["reutilizar_si_ya_preparada"], expected)
        self.assertEqual(
            data["jobs"]["generar"]["with"]["execution_mode"],
            "${{ needs.planificar.outputs.generation_execution_mode }}",
        )

    def test_current_run_artifacts_can_feed_next_phase(self):
        orchestration = ORCH.read_text(encoding="utf-8")
        self.assertIn("source_package_run_id:", orchestration)
        self.assertIn("territorial_run_id:", orchestration)
        self.assertIn("electoral_package_run_id:", orchestration)
        self.assertIn("github.run_id", orchestration)
        self.assertIn("needs.puerta_01.outputs.run_id", orchestration)
        self.assertIn("needs.puerta_02.outputs.run_id", orchestration)
        self.assertIn("needs.puerta_03.outputs.run_id", orchestration)
        self.assertIn("needs.puerta_04.outputs.run_id", orchestration)
        generation = (WF / "p20-distritos.yml").read_text(encoding="utf-8")
        electoral = (WF / "p30-resultados-electorales.yml").read_text(encoding="utf-8")
        self.assertIn("OVERRIDE_SOURCE_RUN_ID", generation)
        self.assertIn("OVERRIDE_RUN_ID", electoral)

    def test_validation_gates_block_following_phases(self):
        data = load(ORCH)
        jobs = data["jobs"]
        self.assertIn("needs.puerta_01.result == 'success'", jobs["generar"]["if"])
        self.assertIn("needs.acreditar_generacion.result == 'success'", jobs["generar"]["if"])
        self.assertIn("run_prepare_electoral == 'true'", jobs["preparar_electoral"]["if"])
        self.assertIn("publication_mode_effective == 'electoral'", jobs["preparar_electoral"]["if"])
        self.assertIn("needs.puerta_02.result == 'success'", jobs["puerta_03"]["if"])
        self.assertIn("needs.puerta_03.result == 'success'", jobs["incorporar"]["if"])
        self.assertIn("needs.puerta_04.result == 'success'", jobs["actualizar_estado"]["if"])
        self.assertIn("needs.actualizar_estado.result == 'success'", jobs["publicar"]["if"])
        for name in ("puerta_01", "puerta_02", "puerta_03", "puerta_04"):
            self.assertEqual(jobs[name]["uses"], "./.github/workflows/_reutilizable-puerta-validacion.yml")

    def test_pull_request_smoke_stops_after_territorial_product_gate(self):
        data = load(ORCH)
        jobs = data["jobs"]
        puerta_03_if = jobs["puerta_03"]["if"]
        self.assertIn("github.event_name != 'pull_request'", puerta_03_if)
        self.assertIn("needs.puerta_03.result == 'success'", jobs["incorporar"]["if"])
        self.assertIn("needs.puerta_03.result == 'success'", jobs["puerta_04"]["if"])
        gate = (WF / "_reutilizable-puerta-validacion.yml").read_text(encoding="utf-8")
        self.assertIn('audit_name="ddd-audit-electoral-$resolved_run_id"', gate)
        self.assertNotIn('audit_name="ddd-audit-$resolved_run_id"\n              audit_name="ddd-audit-electoral-', gate)

    def test_validation_gate_contract_exposes_digest_and_spanish_decision(self):
        gate = (WF / "_reutilizable-puerta-validacion.yml").read_text(encoding="utf-8")
        validator = (ROOT / "herramientas/validar_puerta_ejecucion.py").read_text(encoding="utf-8")
        self.assertIn("artifact_digest", gate)
        self.assertIn("expected_digest", gate)
        self.assertIn("VALIDADO", validator)
        self.assertIn("BLOQUEADO", validator)
        self.assertNotIn("preflight", gate.lower())

    def test_operational_state_updates_readme_and_dashboard_before_publication(self):
        data = load(ORCH)
        jobs = data["jobs"]
        self.assertIn("actualizar_estado", jobs)
        self.assertIn("python -m herramientas.persistir_estado_operativo_compartido", ORCH.read_text(encoding="utf-8"))
        # T-360: sin grupo único; el persistidor re-deriva desde el HEAD remoto con reintento.
        self.assertNotIn("concurrency", jobs["actualizar_estado"])
        self.assertIn("actualizar_estado", jobs["publicar"]["needs"])
        generator = (ROOT / "herramientas/generar_estado_operativo.py").read_text(encoding="utf-8")
        self.assertIn("orchestracion/estado_operativo.json", generator)
        self.assertIn("publicado/dashboard/status.json", generator)
        self.assertIn("README.md", generator)

    def test_manifest_is_uploaded_and_durable_on_main(self):
        text = ORCH.read_text(encoding="utf-8")
        self.assertIn("ddd-full-run-manifest-${{ github.run_id }}", text)
        self.assertIn("retention-days: 90", text)
        self.assertIn("ejecuciones_completas/$GITHUB_RUN_ID.json", text)
        self.assertIn("github.ref_name == 'main'", text)

    def test_manifest_records_requested_and_effective_algorithm_after_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            evidence = Path(td) / "OPTIMIZATION_EXECUTION.json"
            evidence.write_text(
                json.dumps({
                    "schema": "ddd.optimization-execution/1.0",
                    "requested_algorithm": "GerryChain 50",
                    "effective_algorithm": "Canónico",
                    "fallback": True,
                    "fallback_reason": "gerrychain_runtime_failure_after_valid_baseline",
                }),
                encoding="utf-8",
            )
            lineage = optimization_lineage(
                "GerryChain 50",
                generate_executed=True,
                generate_result="success",
                evidence_path=str(evidence),
            )
            self.assertEqual(lineage["optimization_algorithm_requested"], "GerryChain 50")
            self.assertEqual(lineage["optimization_algorithm_effective"], "Canónico")
            self.assertTrue(lineage["optimization_fallback"])
            self.assertEqual(
                lineage["optimization_fallback_reason"],
                "gerrychain_runtime_failure_after_valid_baseline",
            )

    def test_manifest_rejects_missing_effective_evidence_when_generation_ran(self):
        with self.assertRaises(ValueError):
            optimization_lineage(
                "GerryChain 25",
                generate_executed=True,
                generate_result="success",
                evidence_path=None,
            )

    def test_failed_generation_preserves_manifest_without_effective_evidence(self):
        lineage = optimization_lineage(
            "GerryChain 50",
            generate_executed=True,
            generate_result="failure",
            evidence_path=None,
        )
        self.assertIsNone(lineage["optimization_algorithm_effective"])
        self.assertFalse(lineage["optimization_fallback"])
        self.assertEqual(
            lineage["optimization_evidence_status"],
            "NOT_AVAILABLE_DUE_TO_GENERATION_FAILURE",
        )

    def test_reused_product_does_not_invent_effective_algorithm(self):
        lineage = optimization_lineage(
            "Canónico",
            generate_executed=False,
            generate_result="skipped",
            evidence_path=None,
        )
        self.assertIsNone(lineage["optimization_algorithm_effective"])
        self.assertEqual(lineage["optimization_evidence_status"], "REUSED_EXISTING_PRODUCT")

    def test_workflow_downloads_effective_optimization_evidence_for_manifest(self):
        orchestration = ORCH.read_text(encoding="utf-8")
        self.assertIn("Recuperar evidencia de optimización efectiva", orchestration)
        self.assertIn("OPTIMIZATION_EXECUTION.json", orchestration)
        self.assertIn("--optimization-evidence", orchestration)
        self.assertIn('if [[ "$RUN_GEN" == "true" && "$GEN_RESULT" == "success" ]]', orchestration)
        self.assertIn("La generación completó correctamente pero no dejó evidencia de estrategia efectiva.", orchestration)

    def test_generation_success_recovers_optimization_evidence_even_if_gate_02_fails(self):
        orchestration = ORCH.read_text(encoding="utf-8")
        self.assertIn(
            "needs.planificar.outputs.run_generate == 'true' && needs.generar.result == 'success'",
            orchestration,
        )
        self.assertNotIn(
            "needs.planificar.outputs.run_generate == 'true' && needs.puerta_02.result == 'success'",
            orchestration,
        )
        self.assertIn("name: ${{ needs.puerta_02.outputs.artifact_name }}", orchestration)
        self.assertIn("run-id: ${{ github.run_id }}", orchestration)

    def test_manifest_cli_integrates_effective_optimization_evidence(self):
        import subprocess
        import sys
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            state = root / "ddd-state" / "run"
            state.mkdir(parents=True)
            evidence = state / "OPTIMIZATION_EXECUTION.json"
            evidence.write_text(
                json.dumps({
                    "schema": "ddd.optimization-execution/1.0",
                    "requested_algorithm": "GerryChain 50",
                    "effective_algorithm": "Canónico",
                    "fallback": True,
                    "fallback_reason": "gerrychain_runtime_failure_after_valid_baseline",
                }),
                encoding="utf-8",
            )
            output = root / "manifest.json"
            cmd = [
                sys.executable,
                str(ROOT / "herramientas" / "escribir_manifest_ejecucion_completa.py"),
                "--territory-id", "demo",
                "--territory-name", "Demo",
                "--edition", "2025",
                "--execution-mode", "from_start",
                "--optimization-algorithm", "GerryChain 50",
                "--optimization-evidence", str(evidence),
                "--workflow-run-id", "123",
                "--source-sha", "a" * 40,
                "--publication-mode-requested", "territorial_only",
                "--publication-mode-effective", "territorial_only",
                "--publish-requested", "false",
                "--prepare-territorial-result", "success",
                "--generate-result", "success",
                "--prepare-electoral-result", "skipped",
                "--incorporate-result", "skipped",
                "--publish-result", "skipped",
                "--prepare-territorial-executed", "true",
                "--generate-executed", "true",
                "--prepare-electoral-executed", "false",
                "--incorporate-executed", "false",
                "--territorial-source-validation", "VALIDADO",
                "--territorial-product-validation", "VALIDADO",
                "--output", str(output),
            ]
            completed = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            manifest = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(manifest["optimization_algorithm_requested"], "GerryChain 50")
            self.assertEqual(manifest["optimization_algorithm_effective"], "Canónico")
            self.assertTrue(manifest["optimization_fallback"])
            self.assertEqual(manifest["optimization_evidence_status"], "VALID")
            self.assertEqual(manifest["publication_mode_requested"], "territorial_only")
            self.assertEqual(manifest["publication_mode_effective"], "territorial_only")
            self.assertFalse(manifest["publication_mode_scope_mismatch"])

    def test_manifest_marks_failed_electoral_preparation_as_explicit_block(self):
        import subprocess
        import sys
        with tempfile.TemporaryDirectory() as td:
            output = Path(td) / "manifest.json"
            cmd = [
                sys.executable,
                str(ROOT / "herramientas" / "escribir_manifest_ejecucion_completa.py"),
                "--territory-id", "aut11",
                "--territory-name", "Extremadura",
                "--edition", "2025",
                "--execution-mode", "reuse",
                "--optimization-algorithm", "Canónico",
                "--workflow-run-id", "456",
                "--source-sha", "b" * 40,
                "--publication-mode-requested", "electoral",
                "--publication-mode-effective", "electoral",
                "--publish-requested", "false",
                "--prepare-territorial-result", "skipped",
                "--generate-result", "skipped",
                "--prepare-electoral-result", "failure",
                "--incorporate-result", "skipped",
                "--publish-result", "skipped",
                "--prepare-territorial-executed", "false",
                "--generate-executed", "false",
                "--prepare-electoral-executed", "true",
                "--incorporate-executed", "false",
                "--territorial-source-validation", "VALIDADO",
                "--territorial-product-validation", "VALIDADO",
                "--electoral-source-validation", "BLOQUEADO",
                "--electoral-product-validation", "BLOQUEADO",
                "--output", str(output),
            ]
            completed = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            manifest = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(manifest["publication_mode_requested"], "electoral")
            self.assertEqual(manifest["publication_mode_effective"], "electoral")
            self.assertFalse(manifest["publication_mode_scope_mismatch"])
            self.assertEqual(manifest["status"], "FAILED")
            self.assertIn("03 · Preparación de Resultados Electorales", manifest["failed_phases"])
            self.assertIn("03 · Preparación de Resultados Electorales", manifest["blocked_phases"])

    def test_manifest_treats_skipped_scheduled_phase_as_failure(self):
        writer=(ROOT/"herramientas/escribir_manifest_ejecucion_completa.py").read_text(encoding="utf-8")
        self.assertIn('p["executed"] and p["result"] != "success"',writer)

    def test_reuse_plan_reruns_generation_for_noncanonical_selected_algorithm(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            contract = root / "territorios/demo/config/demo_2025.yaml"
            contract.parent.mkdir(parents=True)
            contract.write_text(yaml.safe_dump({
                "meta": {
                    "territory_id": "demo",
                    "status": "generation_ready",
                    "contract_level": "production_m01_m06",
                },
                "territory_contract": {
                    "status": "generation_ready",
                    "k_districts": 3,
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
                        "k_districts": 3,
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
                        "expected_districts": 3,
                    },
                },
                "validation": {
                    "municipality_field": "CUMUN",
                    "require_municipality_discipline": True,
                    "require_graph_contiguity": True,
                },
            }, sort_keys=False), encoding="utf-8")
            evidence = root / "evidence"
            evidence.mkdir()
            digest = "a" * 64
            (evidence / "territorial.json").write_text(json.dumps({"run_id": 101, "artifact_name": "m06", "artifact_sha256": digest, "decision": "PASS"}), encoding="utf-8")
            (evidence / "source.json").write_text(json.dumps({"run_id": 102, "artifact_name": "electoral-source", "artifact_sha256": digest}), encoding="utf-8")
            (evidence / "electoral.json").write_text(json.dumps({"run_id": 103, "artifact_name": "m08", "artifact_sha256": digest}), encoding="utf-8")
            catalog = root / "catalog.yaml"
            catalog.write_text(
                yaml.safe_dump(
                    {
                        "schema": "ddd-preparation-catalog/1.1",
                        "default_edition": "2025",
                        "territories": [
                            {
                                "territory_id": "demo",
                                "name": "Demo",
                                "editions": {
                                    "2025": {
                                        "territory_declared": True,
                                        "preparation_status": "READY",
                                        "contract_path": "territorios/demo/config/demo_2025.yaml",
                                        "territorial_source_declaration": "territorios/demo/config/fuentes_oficiales.yaml",
                                        "electoral_source_declaration": "territorios/demo/config/elecciones/vigente.yaml",
                                        "territorial_contract_complete": True,
                                        "production_authorization": "AUTHORIZED",
                                        "last_valid_checkpoint": {"run_id": 101, "stage": "M06"},
                                        "territorial_sources_prepared": True,
                                        "territorial_product_available": True,
                                        "electoral_source_prepared": True,
                                        "electoral_product_available": True,
                                        "territorial_certification": "PASS_WITH_GOVERNED_EXCEPTIONS",
                                        "preparation_evidence": {"run_id": 100, "artifact_name": "source-package", "artifact_sha256": digest},
                                        "evidence": {
                                            "territorial_product": "evidence/territorial.json",
                                            "electoral_source": "evidence/source.json",
                                            "electoral_product": "evidence/electoral.json",
                                        },
                                    }
                                },
                            }
                        ],
                    },
                    allow_unicode=True,
                    sort_keys=False,
                ),
                encoding="utf-8",
            )
            plan = build_plan(
                territory="Demo",
                edition="2025",
                execution_mode="reuse",
                catalog=catalog,
                root_dir=root,
                optimization_algorithm="GerryChain 50",
                force_selected_algorithm=True,
            )
            self.assertTrue(plan["run_prepare_territorial"])
            self.assertTrue(plan["pre_m04_accreditation_planned"])
            self.assertEqual(
                {"allowed": True, "route": "planned_pre_m04_accreditation"},
                plan["generation_gate"],
            )
            self.assertTrue(plan["run_generate"])
            self.assertFalse(plan["run_prepare_electoral"])
            self.assertTrue(plan["run_incorporate"])
            self.assertEqual(plan["optimization_algorithm"], "GerryChain 50")
            self.assertEqual(plan["existing"]["electoral_product"]["run_id"], 103)

    def test_reuse_degrades_electoral_when_registered_election_changed(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            catalog = root / "catalog.yaml"
            catalog.write_text(yaml.safe_dump({
                "schema": "ddd-preparation-catalog/1.1",
                "default_edition": "2025",
                "territories": [{
                    "territory_id": "demo",
                    "name": "Demo",
                    "editions": {"2025": {
                        "territory_declared": True,
                        "preparation_status": "READY",
                        "contract_path": "territorios/demo/config/demo_2025.yaml",
                        "territorial_source_declaration": "territorios/demo/config/fuentes_oficiales.yaml",
                        "electoral_source_declaration": None,
                        "territorial_sources_prepared": False,
                        "territorial_contract_complete": True,
                        "territorial_product_available": False,
                        "electoral_source_prepared": True,
                        "electoral_product_available": False,
                        "territorial_certification": "NOT_CERTIFIED",
                        "production_authorization": "AUTHORIZED",
                        "last_valid_checkpoint": None,
                        "preparation_evidence": {},
                        "evidence": {"electoral_source": "evidence/source.json"},
                    }},
                }],
            }, allow_unicode=True, sort_keys=False), encoding="utf-8")
            evidence = root / "evidence"
            evidence.mkdir()
            (evidence / "source.json").write_text(json.dumps({
                "schema": "ddd.catalog-evidence/1.0",
                "kind": "electoral_source",
                "territory_id": "demo",
                "edition": "2025",
                "run_id": 102,
                "artifact_name": "ddd-electoral-package-demo-2025-102",
                "artifact_sha256": "d" * 64,
                "source_commit": "1" * 40,
                "election_id": "demo_2024",
            }), encoding="utf-8")
            registry = root / "configuracion/registro_electoral.yaml"
            registry.parent.mkdir(parents=True)
            registry.write_text(yaml.safe_dump({
                "schema": "ddd-election-registry/1.0",
                "edition": "2025",
                "territories": {
                    "demo": {
                        "name": "Demo",
                        "election_id": "demo_2026",
                        "election_date": "2026-01-01",
                    }
                },
            }, sort_keys=False), encoding="utf-8")

            with mock.patch(
                "herramientas.resolver_ejecucion_completa.generation_enablement",
                return_value={"allowed": True},
            ):
                plan = build_plan(
                    territory="Demo",
                    edition="2025",
                    execution_mode="reuse",
                    catalog=catalog,
                    root_dir=root,
                )
            # T-568 (D-225): la fuente de otra elección ya no es SOURCE_GAP: no se reutiliza y se prepara de nuevo.
            self.assertIsNone(plan["electoral_source_gap"])
            self.assertTrue(plan["run_prepare_electoral"])
            self.assertTrue(plan["run_incorporate"])  # con la fuente nueva, M07/M08 se reincorporan

    def test_reuse_reschedules_phase_when_catalog_flag_lacks_durable_provenance(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            catalog = root / "catalog.yaml"
            catalog.write_text(yaml.safe_dump({
                "schema": "ddd-preparation-catalog/1.1",
                "default_edition": "2025",
                "territories": [{
                    "territory_id": "demo",
                    "name": "Demo",
                    "editions": {"2025": {
                        "territory_declared": True,
                        "preparation_status": "READY",
                        "contract_path": "territorios/demo/config/demo_2025.yaml",
                        "territorial_source_declaration": "territorios/demo/config/fuentes_oficiales.yaml",
                        "electoral_source_declaration": "territorios/demo/config/elecciones/vigente.yaml",
                        "territorial_sources_prepared": False,
                        "territorial_contract_complete": True,
                        "territorial_product_available": False,
                        "electoral_source_prepared": True,
                        "electoral_product_available": False,
                        "territorial_certification": "NOT_CERTIFIED",
                        "production_authorization": "AUTHORIZED",
                        "last_valid_checkpoint": None,
                        "preparation_evidence": {},
                        "evidence": {},
                    }},
                }],
            }, allow_unicode=True, sort_keys=False), encoding="utf-8")

            with self.assertRaisesRegex(
                ValueError,
                "CONTINUE_DURABLE_BLOCK.*DURABLE_ASSET_MISSING.*electoral_source",
            ):
                build_plan(
                    territory="Demo",
                    edition="2025",
                    execution_mode="reuse",
                    catalog=catalog,
                    root_dir=root,
                )

    def test_gerrychain_50_cannot_bypass_incomplete_contract_after_m02_change(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            contract = root / "territorios/demo/config/demo_2025.yaml"
            contract.parent.mkdir(parents=True)
            contract.write_text(yaml.safe_dump({
                "meta": {"territory_id": "demo", "status": "generation_ready"},
                "territory_contract": {"status": "generation_ready"},
            }), encoding="utf-8")
            catalog = root / "catalog.yaml"
            catalog.write_text(
                yaml.safe_dump({
                    "schema": "ddd-preparation-catalog/1.1",
                    "default_edition": "2025",
                    "territories": [{
                        "territory_id": "demo",
                        "name": "Demo",
                        "editions": {"2025": {
                            "territory_declared": True,
                            "preparation_status": "READY",
                            "contract_path": "territorios/demo/config/demo_2025.yaml",
                            "territorial_source_declaration": "territorios/demo/config/fuentes_oficiales.yaml",
                            "electoral_source_declaration": "territorios/demo/config/elecciones/vigente.yaml",
                            "territorial_contract_complete": True,
                            "territorial_sources_prepared": True,
                            "territorial_product_available": True,
                            "electoral_source_prepared": True,
                            "electoral_product_available": True,
                            "territorial_certification": "PASS",
                            "production_authorization": "AUTHORIZED",
                            "last_valid_checkpoint": {"run_id": 10, "stage": "M06"},
                            "preparation_evidence": {"run_id": 9, "artifact_name": "source", "artifact_sha256": "c" * 64},
                        }},
                    }],
                }, allow_unicode=True, sort_keys=False),
                encoding="utf-8",
            )
            # M02 v7.3.3 changes the implementation binding, so a prior
            # pre-M04 approval cannot be assumed. This incomplete fixture
            # must fail closed instead of returning a plan for generation.
            with self.assertRaisesRegex(ValueError, "GENERATION_CONTRACT_BLOCK: Demo: CAP_CONTRACT"):
                build_plan(
                    territory="Demo",
                    edition="2025",
                    execution_mode="reuse",
                    catalog=catalog,
                    root_dir=root,
                    optimization_algorithm="GerryChain 50",
                )
            # The failure above is the contract guard; algorithm selection is
            # asserted by the valid-contract case.

    def test_catalog_source_mode_requires_current_compatibility_identity(self):
        catalog = load(ROOT / "configuracion/catalogo_preparacion.yaml")
        target = next(
            row for row in catalog["territories"]
            if row["territory_id"] == "aut06"
        )
        target["editions"]["2025"]["preparation_evidence"].pop(
            "compatibility_identity_sha256",
            None,
        )
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "catalogo_preparacion.yaml"
            path.write_text(
                yaml.safe_dump(catalog, allow_unicode=True, sort_keys=False),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "CATALOG_SOURCE_BLOCK"):
                build_plan(
                    territory="Cantabria",
                    edition="2025",
                    execution_mode="catalog_source",
                    catalog=path,
                    root_dir=ROOT,
                )

    def test_catalog_source_mode_blocks_invalid_catalog_accreditation_before_generation(self):
        original = load(ROOT / "configuracion/catalogo_preparacion.yaml")
        target = next(row for row in original["territories"] if row["territory_id"] == "aut06")
        base_state = target["editions"]["2025"]
        mutations = {
            "missing_evidence": lambda state: state.pop("preparation_evidence", None),
            "run_artifact_mismatch": lambda state: state["preparation_evidence"].update(run_id=999),
            "invalid_digest": lambda state: state["preparation_evidence"].update(artifact_sha256="bad"),
            "missing_package_sha": lambda state: state["preparation_evidence"].pop("package_sha256", None),
            "wrong_provenance": lambda state: state.update(
                territorial_source_declaration="territorios/aut01/config/fuentes_oficiales.yaml"
            ),
        }
        for name, mutate in mutations.items():
            with self.subTest(case=name), tempfile.TemporaryDirectory() as td:
                data = json.loads(json.dumps(original))
                row = next(r for r in data["territories"] if r["territory_id"] == "aut06")
                state = row["editions"]["2025"]
                mutate(state)
                catalog = Path(td) / "catalog.yaml"
                catalog.write_text(
                    yaml.safe_dump(data, allow_unicode=True, sort_keys=False),
                    encoding="utf-8",
                )
                with self.assertRaisesRegex(ValueError, "CATALOG_SOURCE_BLOCK"):
                    build_plan(
                        territory="Cantabria",
                        edition="2025",
                        execution_mode="catalog_source",
                        catalog=catalog,
                        root_dir=ROOT,
                    )
        self.assertTrue(base_state["preparation_evidence"]["package_sha256"])

    def test_catalog_source_mode_uses_existing_source_gate_and_never_old_m06(self):
        data = load(ORCH)
        jobs = data["jobs"]
        dispatch = triggers(ORCH)["workflow_dispatch"]["inputs"]
        self.assertNotIn("reuse_run_id", dispatch)
        self.assertNotIn("reuse_artifact_name", dispatch)
        self.assertNotIn("reuse_artifact_sha256", dispatch)
        self.assertNotIn("reuse_source_sha", dispatch)
        self.assertEqual(
            jobs["puerta_01"]["with"]["run_id"],
            "${{ needs.preparar_territorial.result == 'success' && github.run_id || needs.planificar.outputs.existing_territorial_source_run_id }}",
        )
        self.assertEqual(
            jobs["puerta_01"]["with"]["expected_digest"],
            "${{ needs.preparar_territorial.result != 'success' && needs.planificar.outputs.existing_territorial_source_digest || '' }}",
        )
        self.assertEqual(
            jobs["puerta_02"]["with"]["run_id"],
            "${{ needs.generar.result == 'success' && github.run_id || needs.planificar.outputs.existing_territorial_product_run_id }}",
        )
        self.assertEqual(
            jobs["incorporar"]["with"]["territorial_run_id"],
            "${{ needs.puerta_02.outputs.run_id }}",
        )
        self.assertEqual(
            jobs["preparar_electoral"]["with"]["reutilizar_si_ya_preparada"],
            "${{ needs.planificar.outputs.execution_mode_internal != 'from_start' }}",
        )
        gate = (ROOT / "herramientas/validar_puerta_ejecucion.py").read_text(encoding="utf-8")
        self.assertIn('phase == "territorial_source"', gate)
        self.assertIn("validate_prepared_package(", gate)
        generation = (WF / "p20-distritos.yml").read_text(encoding="utf-8")
        self.assertNotIn("SOURCE_RECALCULATION_PLANNED", generation)
        self.assertNotIn("source_recalculation_planned=", generation)
        self.assertIn("require_generation_gate", generation)
        self.assertIn("generation_preflight_artifact_name", generation)

    def test_melilla_from_start_electoral_ignores_prior_sources_and_runs_full_chain(self):
        catalog_path = ROOT / "configuracion/catalogo_preparacion.yaml"
        catalog = yaml.safe_load(catalog_path.read_text(encoding="utf-8")) or {}
        melilla = next(
            row for row in catalog["territories"]
            if row["territory_id"] == "aut19"
        )
        state = melilla["editions"]["2025"]
        state["territorial_sources_prepared"] = True
        state["electoral_source_prepared"] = True
        state["generation_enabled"] = False
        evidence = state.setdefault("evidence", {})
        evidence.pop("prepared_source_pair", None)
        evidence.pop("generation_preflight", None)

        with tempfile.TemporaryDirectory() as td:
            synthetic_catalog = Path(td) / "catalog.yaml"
            synthetic_catalog.write_text(
                yaml.safe_dump(catalog, allow_unicode=True, sort_keys=False),
                encoding="utf-8",
            )
            plan = build_plan(
                territory="aut19",
                edition="2025",
                execution_mode="from_start",
                catalog=synthetic_catalog,
                root_dir=ROOT,
                optimization_algorithm="Canónico",
                force_selected_algorithm=False,
            )

        self.assertTrue(plan["run_prepare_territorial"])
        self.assertTrue(plan["pre_m04_accreditation_planned"])
        self.assertTrue(plan["run_generate"])
        self.assertTrue(plan["run_prepare_electoral"])
        self.assertTrue(plan["run_incorporate"])
        self.assertEqual(plan["population_year"], 2023)
        self.assertEqual(plan["section_year"], 2023)
        self.assertNotEqual((plan["population_year"], plan["section_year"]), (2025, 2025))

        data = load(ORCH)
        jobs = data["jobs"]
        self.assertIn("run_prepare_territorial == 'true'", jobs["preparar_territorial"]["if"])
        self.assertIn("run_prepare_electoral == 'true'", jobs["preparar_electoral"]["if"])
        self.assertIn("run_prepare_territorial == 'false'", jobs["verificar_fuentes_preparadas"]["if"])
        self.assertEqual(
            jobs["preparar_territorial"]["with"]["population_year"],
            "${{ needs.planificar.outputs.population_year }}",
        )
        self.assertEqual(
            jobs["preparar_territorial"]["with"]["section_year"],
            "${{ needs.planificar.outputs.section_year }}",
        )
        self.assertEqual(
            data["jobs"]["planificar"]["outputs"]["population_year"],
            "${{ steps.plan.outputs.population_year }}",
        )
        self.assertEqual(
            data["jobs"]["planificar"]["outputs"]["section_year"],
            "${{ steps.plan.outputs.section_year }}",
        )

        text = ORCH.read_text(encoding="utf-8")
        self.assertIn('if [[ "$mode" != "from_start"', text)
        self.assertIn('if p.get("execution_mode")!="from_start" and territorial_path.is_file():', text)
        self.assertIn('effective_mode=="electoral"', text)
        self.assertIn("FROM_START_CONTRACT_BLOCK", text)
        self.assertIn("TEMPORAL_CONTRACT_BLOCK: 00 no puede lanzar 01 sin contrato temporal", text)

    def test_from_start_without_generation_contract_blocks_before_business_phases(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            catalog = root / "catalog.yaml"
            catalog.write_text(
                yaml.safe_dump(
                    {
                        "schema": "ddd-preparation-catalog/1.1",
                        "default_edition": "2025",
                        "territories": [
                            {
                                "territory_id": "demo",
                                "name": "Demo",
                                "editions": {
                                    "2025": {
                                        "territory_declared": True,
                                        "preparation_status": "PENDING_INCORPORATION",
                                        "contract_path": None,
                                        "territorial_source_declaration": None,
                                        "electoral_source_declaration": None,
                                        "territorial_contract_complete": False,
                                        "production_authorization": "NONE",
                                        "last_valid_checkpoint": None,
                                        "territorial_sources_prepared": False,
                                        "territorial_product_available": False,
                                        "electoral_source_prepared": False,
                                        "electoral_product_available": False,
                                        "territorial_certification": "NOT_CERTIFIED",
                                    }
                                },
                            }
                        ],
                    },
                    allow_unicode=True,
                    sort_keys=False,
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "contrato territorial efectivo ausente"):
                build_plan(
                    territory="Demo",
                    edition="2025",
                    execution_mode="from_start",
                    catalog=catalog,
                    root_dir=root,
                )



def m08_enlaza_m06_vigente(root, territory_id, territorial, electoral):
    """T-247: el M08 del catálogo pertenece al M06 vigente si el manifiesto de SU run tiene la fase 02 apuntando al run
    y al sha256 del M06 vigente (puede ser otro run: la 00 hija «Reutilizar» hace la 04 sobre el M06 de la 00 madre)."""
    path = root / f"territorios/{territory_id}/evidencia/ejecuciones_completas/{electoral['run_id']}.json"
    if not path.is_file():
        return False
    fases = json.loads(path.read_text(encoding="utf-8")).get("phases") or []
    f02 = next((p for p in fases if str(p.get("name", "")).startswith("02 ·")), {})
    return (int(f02.get("run_id") or 0) == int(territorial["run_id"])
            and str(f02.get("artifact_digest") or "").removeprefix("sha256:") == territorial["artifact_sha256"])

class CastillaLaManchaReuseCurrentDurableInputsTests(unittest.TestCase):
    def test_current_complete_product_is_durable_and_reusable(self):
        root = raiz_previo_r3(canonico=True)  # T-322: estado congelado previo a r3
        data = load(root / "configuracion/catalogo_preparacion.yaml")
        row = next(
            r for r in data["territories"]
            if r["territory_id"] == "aut08"
        )
        state = row["editions"]["2025"]
        self.assertTrue(state["territorial_product_available"])
        self.assertTrue(state["electoral_source_prepared"])
        self.assertTrue(state["electoral_product_available"])
        checkpoint = state["last_valid_checkpoint"]
        self.assertIn(checkpoint["stage"], {"M06", "M08"})
        current_run = checkpoint["run_id"]
        self.assertIsInstance(current_run, int)
        territorial = json.loads((root / state["evidence"]["territorial_product"]).read_text())
        electoral = json.loads((root / state["evidence"]["electoral_product"]).read_text())
        enlazado = m08_enlaza_m06_vigente(root, "aut08", territorial, electoral)
        self.assertTrue(enlazado)  # rama fijada por el fixture congelado
        # T-247: el checkpoint es el run del M06 (stage M06) o el del M08 enlazado a él (stage M08, puede ser la 00
        # hija «Reutilizar»); antes exigía que fuera siempre el run del M06.
        if checkpoint["stage"] == "M08":
            self.assertTrue(enlazado)
            self.assertEqual(electoral["run_id"], current_run)
        else:
            self.assertEqual(territorial["run_id"], current_run)
        plan = build_plan(
            territory="Castilla-La Mancha",
            edition="2025",
            execution_mode="reuse",
            catalog=root / "configuracion/catalogo_preparacion.yaml",
            root_dir=root,
        )
        self.assertEqual(plan["existing"]["territorial_product"]["run_id"], territorial["run_id"])
        # Regla de linaje: el M08 sólo se reutiliza si su run enlaza (fase 02) el M06 vigente.
        self.assertEqual(plan["existing"]["electoral_product"]["run_id"], electoral["run_id"])


class TerritorialSourceVerificationShellTests(unittest.TestCase):
    def test_real_workflow_command_invokes_valid_territorial_cli(self):
        """Execute the 00 YAML shell command, not a reconstructed command."""
        import os
        import subprocess
        import sys

        workflow = load(ORCH)
        matching = [
            step
            for job in workflow["jobs"].values()
            for step in job.get("steps", [])
            if step.get("id") == "verify"
            and step.get("name") == "Verificar bytes y contrato territorial efectivos"
        ]
        self.assertEqual(len(matching), 1)
        script_lines = matching[0]["run"].splitlines()
        start = next(
            i for i, line in enumerate(script_lines)
            if "python -m herramientas.consumir_par_fuentes_legislatura" in line
        )
        end = next(
            i for i in range(start, len(script_lines))
            if "--output .ddd-source-check/validation.json" in script_lines[i]
        )
        command = "\n".join(script_lines[start:end + 1]) + "\n"

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            python_stub = bin_dir / "python"
            python_stub.write_text(
                "#!/usr/bin/env python3\n"
                "import json, pathlib, sys\n"
                "pathlib.Path('captured-argv.json').write_text(json.dumps(sys.argv[1:]))\n",
                encoding="utf-8",
            )
            python_stub.chmod(0o755)
            env = {
                **os.environ,
                "PATH": str(bin_dir) + os.pathsep + os.environ.get("PATH", ""),
            }
            result = subprocess.run(
                [
                    "bash",
                    "-c",
                    "set -euo pipefail\nreceipt='fixture-receipt.json'\n" + command,
                ],
                cwd=root,
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(
                json.loads((root / "captured-argv.json").read_text(encoding="utf-8")),
                [
                    "-m", "herramientas.consumir_par_fuentes_legislatura",
                    "--root-dir", ".", "verify-territorial",
                    "--territorial-receipt", "fixture-receipt.json",
                    "--territorial-package", ".ddd-source-check/territorial",
                    "--output", ".ddd-source-check/validation.json",
                ],
            )

        # The genuine CLI must recognize the same subcommand and option layout.
        help_result = subprocess.run(
            [
                sys.executable, "-m", "herramientas.consumir_par_fuentes_legislatura",
                "--root-dir", ".", "verify-territorial", "--help",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(help_result.returncode, 0, help_result.stderr)


class AsturiasIncompatibleGeometricReuseRegressionTests(unittest.TestCase):
    @staticmethod
    def _replan_fixture():
        source = {
            "run_id": 41,
            "artifact_name": "ddd-source-package-asturias-41",
            "artifact_sha256": "a" * 64,
            "package_sha256": "b" * 64,
            "source_commit": "c" * 40,
        }
        plan = {
            "territory_id": "aut03",
            "territory_name": "Principado de Asturias",
            "edition": "2025",
            "execution_mode": "reuse",
            "optimization_algorithm": "Canónico",
            "run_prepare_territorial": False,
            "pre_m04_accreditation_planned": False,
            "run_generate": False,
            "run_incorporate": False,
            "existing": {
                "territorial_source": dict(source),
                "territorial_product": {"run_id": 40, "decision": "INCOMPATIBLE"},
            },
            "electoral_activation": {"execution": "EXECUTE"},
        }
        candidate = {
            "existing": {"territorial_source": dict(source)},
            "run_generate": True,
            "run_prepare_territorial": True,
            "pre_m04_accreditation_planned": True,
            "generation_gate": {"allowed": True, "route": "planned_pre_m04_accreditation"},
            "generation_execution_mode": "from_start",
            "population_year": 2023,
            "section_year": 2023,
        }
        return plan, candidate

    def test_replan_reaccredits_pre_m04_without_switching_source_or_erasing_electoral(self):
        from herramientas.resolver_ejecucion_completa import (
            replan_generation_for_incompatible_product,
        )
        plan, candidate = self._replan_fixture()
        old_source = dict(plan["existing"]["territorial_source"])
        old_product = dict(plan["existing"]["territorial_product"])
        with mock.patch(
            "herramientas.resolver_ejecucion_completa.build_plan", return_value=candidate
        ):
            amended = replan_generation_for_incompatible_product(plan, root_dir=ROOT)
        self.assertIs(amended, plan)
        self.assertEqual(plan["existing"]["territorial_source"], old_source)
        self.assertEqual(plan["existing"]["territorial_product"], old_product)
        self.assertTrue(plan["run_generate"])
        self.assertTrue(plan["run_prepare_territorial"])
        self.assertTrue(plan["pre_m04_accreditation_planned"])
        self.assertEqual(plan["generation_gate"], {"allowed": True, "route": "planned_pre_m04_accreditation"})
        self.assertEqual(plan["generation_execution_mode"], "from_start")
        self.assertEqual((plan["population_year"], plan["section_year"]), (2023, 2023))
        self.assertTrue(plan["run_incorporate"])

    def test_replan_fails_closed_when_receipt_and_catalog_source_disagree(self):
        from herramientas.resolver_ejecucion_completa import (
            replan_generation_for_incompatible_product,
        )
        plan, candidate = self._replan_fixture()
        candidate["existing"]["territorial_source"]["artifact_sha256"] = "f" * 64
        with mock.patch(
            "herramientas.resolver_ejecucion_completa.build_plan", return_value=candidate
        ), self.assertRaisesRegex(ValueError, r"TERRITORIAL_REPLAN_BLOCK.*artifact_sha256"):
            replan_generation_for_incompatible_product(plan, root_dir=ROOT)
        self.assertFalse(plan["run_generate"])
        self.assertFalse(plan["pre_m04_accreditation_planned"])

    def test_real_00_workflow_preserves_new_pre_m04_preparation(self):
        jobs = load(ORCH)["jobs"]
        commands = "\n".join(step.get("run", "") for step in jobs["planificar"]["steps"])
        self.assertIn('replan_generation_for_incompatible_product(p, root_dir=Path("."))', commands)
        self.assertIn('and not p.get("pre_m04_accreditation_planned")', commands)
        self.assertIn("pre_m04_accreditation_planned == 'true'", jobs["acreditar_generacion"]["if"])
        self.assertIn("execution_mode_internal != 'from_start'",
                      jobs["preparar_territorial"]["with"]["reutilizar_si_ya_preparada"])



class P00NuevaTests(unittest.TestCase):
    """T-591a-3b (D-245): equivalentes en la P00 nueva de las aserciones sobre la 00 antigua de FullProjectOrchestratorTests,
    que se quedan como estaban mientras la 00 exista. Lo que no tiene sitio en la P00 (T-613) sigue solo arriba."""

    def test_newly_produced_artifacts_do_not_reuse_previous_digest(self):
        # las huellas del cierre de cada paso salen de las salidas de ESTA ejecución, nunca de un plan previo.
        text = CADENA.read_text(encoding="utf-8")
        self.assertIn("needs.p11.outputs.artifact_digest, needs.p12.outputs.artifact_digest", text)
        self.assertIn("needs.puerta_02.outputs.artifact_digest", text)
        self.assertNotIn("existing_territorial_source_digest", text)
        self.assertNotIn("existing_territorial_product_digest", text)

    def test_orchestrator_exposes_only_functional_controls(self):
        # botón de la P00 nueva (p00-campana.yml); los tres modos llegan a la cadena con sus nombres de siempre.
        data = load(P00)
        self.assertEqual(data["name"], "P00 Campaña")
        inputs = triggers(P00)["workflow_dispatch"]["inputs"]
        self.assertEqual(list(inputs), ["territorios", "eleccion", "inicio", "alcance", "modo", "publicar"])  # T-613
        self.assertEqual(inputs["inicio"]["options"],
                         ["Regenerar desde la fuente acreditada", "Reutilizar lo ya hecho", "Desde el principio",
                          "Recuperar resultados ya calculados"])  # T-613: recuperación del producto electoral
        plan = _paso(load(CADENA)["jobs"]["plan"], "Plan del territorio")["run"]
        for modo in ("Reutilizar progreso existente", "Generar desde fuente territorial acreditada", "Ejecutar desde el principio"):
            self.assertIn(f'"{modo}")', plan)
        self.assertIn("--optimization-algorithm Canónico", plan)
        dumped = yaml.safe_dump(inputs, allow_unicode=True)
        for forbidden in ("checkpoint_run_id:", "from_stage:", "to_stage:", "product:"):
            self.assertNotIn(forbidden, dumped)

    def test_orchestrator_runs_safe_premerge_smoke_directly(self):
        # la prueba de humo de la P00 nueva es la comprobación previa sintética, sin R2 ni cadena.
        t = triggers(P00)
        self.assertIn("pull_request", t)
        jobs = load(P00)["jobs"]
        humo = _paso(jobs["comprobar"], "Hechos sintéticos (prueba de humo)")
        self.assertIn("github.event_name == 'pull_request'", str(humo["if"]))
        for job in ("cadena", "cierre_main"):
            self.assertIn("github.event_name != 'pull_request'", str(jobs[job]["if"]), job)
        self.assertIn("github.ref == 'refs/heads/main'", str(jobs["cierre_main"]["if"]))  # persistencia solo desde main
        cadena = load(CADENA)["jobs"]
        self.assertIn("needs.puerta_01.result == 'success'", str(cadena["p12"]["if"]))
        self.assertIn("needs.acreditar.result == 'success'", str(cadena["p20"]["if"]))

    def test_orchestrator_false_persistence_is_respected_by_generation(self):
        # la cadena registra en ensayo (persist_state true) y solo el cierre escribe en main.
        cadena = load(CADENA)["jobs"]
        for job in ("p11", "p12", "acreditar", "p20"):
            self.assertIs(cadena[job]["with"]["persist_state"], True, job)
        generation = load(WF / "p20-distritos.yml")
        generation_triggers = triggers(WF / "p20-distritos.yml")
        self.assertEqual(generation_triggers["workflow_call"]["inputs"]["invocation_context"]["default"], "reusable")
        self.assertIn('if [[ "$IN_INVOCATION_CONTEXT" != reusable || "$IN_PERSIST_STATE" == true ]]; then persist_state=true; else persist_state=false; fi',
                      generation["jobs"]["entrada"]["steps"][0]["run"])

    def test_manual_generation_does_not_require_gerrychain_contract(self):
        # la cadena llama a P20 con Canónico y motor2, sin contrato de GerryChain.
        p20 = load(CADENA)["jobs"]["p20"]["with"]
        self.assertEqual(p20["optimization_algorithm"], "Canónico")
        self.assertEqual(p20["motor"], "motor2")
        self.assertNotIn("gerrychain_entrypoint", p20)
        self.assertNotIn("require_unique_hashes", p20)
        dispatch_inputs = triggers(P00)["workflow_dispatch"]["inputs"]
        self.assertNotIn("gerrychain_entrypoint", dispatch_inputs)
        self.assertNotIn("require_unique_hashes", dispatch_inputs)

    def test_orchestrator_calls_business_phases_in_order(self):
        # el orden de fases de negocio vive en la cadena de un territorio.
        jobs = load(CADENA)["jobs"]
        self.assertEqual(list(jobs), ["plan", "p11", "puerta_01", "p12", "par", "cerrar_p10", "acreditar", "p20", "puerta_02",  # T-613: par
                                      "cerrar_p20", "puerta_03", "p30", "puerta_04", "cerrar_p30"])
        self.assertEqual(jobs["p11"]["uses"], "./.github/workflows/p10-fuentes.yml")
        self.assertEqual(jobs["p12"]["uses"], "./.github/workflows/p10-fuentes.yml")
        self.assertEqual(jobs["p20"]["uses"], "./.github/workflows/p20-distritos.yml")
        self.assertEqual(jobs["p30"]["uses"], "./.github/workflows/p30-resultados-electorales.yml")
        self.assertEqual(load(P00)["jobs"]["publicar"]["uses"], "./.github/workflows/p40-publicacion.yml")

    def test_from_start_disables_checkpoint_and_prepared_package_reuse(self):
        # «Ejecutar desde el principio» no reutiliza paquetes preparados ni el progreso de P20.
        jobs = load(CADENA)["jobs"]
        plan = _paso(jobs["plan"], "Plan del territorio")["run"]
        self.assertIn('"Ejecutar desde el principio") modo=from_start; reutilizar=false; modo_p20="Ejecutar desde el principio"', plan)
        for job in ("p11", "p12"):
            self.assertEqual(jobs[job]["with"]["reutilizar_si_ya_preparada"], "${{ needs.plan.outputs.reutilizar == 'true' }}")
        self.assertEqual(jobs["p20"]["with"]["execution_mode"], "${{ needs.plan.outputs.modo_p20 }}")
        generation = (WF / "p20-distritos.yml").read_text(encoding="utf-8")
        preparation = (WF / "../../tests/fixtures/p10_vistas/_p11-territoriales.yml").read_text(encoding="utf-8")
        self.assertIn('if [[ "$mode" == from_start ]]', generation)
        self.assertIn('echo "from_stage=M01"', generation)
        self.assertIn("reutilizar_si_ya_preparada", preparation)

    def test_current_run_artifacts_can_feed_next_phase(self):
        # P20 lee el paquete de fuentes de esta ejecución, el que acreditó la puerta 01.
        p20 = load(CADENA)["jobs"]["p20"]["with"]
        self.assertEqual(p20["source_package_run_id"], "${{ github.run_id }}")
        self.assertEqual(p20["source_package_artifact_name"], "${{ needs.puerta_01.outputs.artifact_name }}")
        self.assertEqual(p20["source_package_artifact_sha256"], "${{ needs.puerta_01.outputs.artifact_digest }}")
        self.assertIn("OVERRIDE_SOURCE_RUN_ID", (WF / "p20-distritos.yml").read_text(encoding="utf-8"))
        self.assertIn("OVERRIDE_RUN_ID", (WF / "p30-resultados-electorales.yml").read_text(encoding="utf-8"))
        cadena = load(CADENA)["jobs"]
        self.assertEqual(cadena["p30"]["with"]["territorial_run_id"], "${{ needs.puerta_02.outputs.run_id }}")  # como `incorporar` de la 00

    def test_validation_gates_block_following_phases(self):
        # cada puerta de la cadena bloquea la fase siguiente.
        jobs = load(CADENA)["jobs"]
        self.assertIn("needs.puerta_01.result == 'success'", jobs["p12"]["if"])
        self.assertIn("needs.cerrar_p10.outputs.sano == 'true'", jobs["p20"]["if"])
        self.assertIn("needs.acreditar.result == 'success'", jobs["p20"]["if"])
        self.assertIn("needs.p20.result == 'success'", jobs["puerta_02"]["if"])
        self.assertIn("needs.cierre_main.outputs.sanos", str(load(P00)["jobs"]["publicar"]))
        for name in ("puerta_01", "puerta_02", "puerta_03", "puerta_04"):
            self.assertEqual(jobs[name]["uses"], "./.github/workflows/_reutilizable-puerta-validacion.yml")

    def test_pull_request_smoke_stops_after_territorial_product_gate(self):
        # en la PR no corre la cadena (ni las puertas ni la incorporación); la 03 → 04 exige la 02 → 03.
        p00 = load(P00)["jobs"]
        self.assertIn("github.event_name != 'pull_request'", p00["cadena"]["if"])
        jobs = load(CADENA)["jobs"]
        self.assertIn("cerrar_p20", jobs["puerta_03"]["needs"])
        self.assertIn("puerta_02", jobs["cerrar_p20"]["needs"])
        self.assertIn("puerta_03", jobs["p30"]["needs"])
        gate = (WF / "_reutilizable-puerta-validacion.yml").read_text(encoding="utf-8")
        self.assertIn('audit_name="ddd-audit-electoral-$resolved_run_id"', gate)
        self.assertNotIn('audit_name="ddd-audit-$resolved_run_id"\n              audit_name="ddd-audit-electoral-', gate)

    def test_operational_state_updates_readme_and_dashboard_before_publication(self):
        # el estado lo registra el cierre (un commit) y la publicación espera a ese cierre.
        jobs = load(P00)["jobs"]
        self.assertNotIn("concurrency", jobs["cierre_main"])
        self.assertIn("cierre_main", jobs["publicar"]["needs"])
        generator = (ROOT / "herramientas" / "generar_estado_operativo.py").read_text(encoding="utf-8")
        self.assertIn("orchestracion/estado_operativo.json", generator)
        self.assertIn("publicado/dashboard/status.json", generator)
        self.assertIn("README.md", generator)

    def test_manifest_is_uploaded_and_durable_on_main(self):
        # el manifiesto de ejecución completa lo escribe el cierre en main (campana_registro.py, --source-sha).
        cierre = _paso(load(P00)["jobs"]["cierre_main"], "Un commit con lo de los sanos y objeto «cierre» en R2 (§6.3-§6.5)")["run"]
        self.assertIn('--source-sha "$GITHUB_SHA"', cierre)
        self.assertIn("ejecuciones_completas", (ROOT / "herramientas" / "campana_registro.py").read_text(encoding="utf-8"))

    def test_workflow_downloads_effective_optimization_evidence_for_manifest(self):
        # la evidencia de optimización efectiva la recupera el cierre de P20 de la cadena.
        text = CADENA.read_text(encoding="utf-8")
        self.assertIn("Recuperar evidencia de optimización efectiva", text)
        self.assertIn("OPTIMIZATION_EXECUTION.json", text)
        self.assertIn("El M06 no trae OPTIMIZATION_EXECUTION.json: sin evidencia de estrategia efectiva.", text)

    def test_generation_success_recovers_optimization_evidence_even_if_gate_02_fails(self):
        # la cadena la recupera del M06 que acreditó la puerta 02, de esta ejecución.
        pasos = load(CADENA)["jobs"]["cerrar_p20"]["steps"]
        bajada = _paso({"steps": pasos}, "Recuperar evidencia de optimización efectiva (como `manifestar` de la 00)")
        self.assertEqual(bajada["with"]["name"], "${{ needs.puerta_02.outputs.artifact_name }}")
        self.assertEqual(bajada["with"]["run-id"], "${{ github.run_id }}")

    def test_catalog_source_mode_uses_existing_source_gate_and_never_old_m06(self):
        # «Generar desde fuente territorial acreditada» reutiliza la fuente y genera el M06 de cero.
        jobs = load(CADENA)["jobs"]
        plan = _paso(jobs["plan"], "Plan del territorio")["run"]
        self.assertIn('"Generar desde fuente territorial acreditada") modo=catalog_source; reutilizar=true; modo_p20="Ejecutar desde el principio"', plan)
        dispatch = triggers(P00)["workflow_dispatch"]["inputs"]
        for k in ("reuse_run_id", "reuse_artifact_name", "reuse_artifact_sha256", "reuse_source_sha"):
            self.assertNotIn(k, dispatch)
        self.assertEqual(jobs["puerta_01"]["with"]["run_id"], "${{ github.run_id }}")
        self.assertEqual(jobs["puerta_02"]["with"]["run_id"], "${{ github.run_id }}")
        gate = (ROOT / "herramientas/validar_puerta_ejecucion.py").read_text(encoding="utf-8")
        self.assertIn('phase == "territorial_source"', gate)
        self.assertIn("validate_prepared_package(", gate)
        generation = (WF / "p20-distritos.yml").read_text(encoding="utf-8")
        self.assertNotIn("SOURCE_RECALCULATION_PLANNED", generation)
        self.assertNotIn("source_recalculation_planned=", generation)
        self.assertIn("require_generation_gate", generation)
        self.assertIn("generation_preflight_artifact_name", generation)
        self.assertIs(load(CADENA)["jobs"]["p20"]["with"]["require_generation_gate"], True)

    def test_melilla_from_start_electoral_ignores_prior_sources_and_runs_full_chain(self):
        # La cadena pasa a P11 los años que resolvió su plan (los del contrato, no 2025) y corre P12 y P30.
        jobs = load(CADENA)["jobs"]
        self.assertEqual(jobs["p11"]["with"]["population_year"], "${{ needs.plan.outputs.population_year }}")
        self.assertEqual(jobs["p11"]["with"]["section_year"], "${{ needs.plan.outputs.section_year }}")
        self.assertEqual(jobs["plan"]["outputs"]["population_year"], "${{ steps.plan.outputs.population_year }}")
        self.assertEqual(jobs["plan"]["outputs"]["section_year"], "${{ steps.plan.outputs.section_year }}")
        self.assertIn("p12", jobs)
        self.assertIn("p30", jobs)
        plan = _paso(jobs["plan"], "Plan del territorio")["run"]
        self.assertIn("python3 -m herramientas.resolver_ejecucion_completa", plan)  # el plan de la cadena es este resolutor
        self.assertIn('"Ejecutar desde el principio") modo=from_start', plan)
        self.assertIn("TEMPORAL_CONTRACT_BLOCK", (ROOT / "herramientas/resolver_ejecucion_completa.py").read_text(encoding="utf-8"))
        # FROM_START_CONTRACT_BLOCK (paso de «Planificar» de la 00) no tiene sitio en la cadena: T-613.


if __name__ == "__main__":
    unittest.main()
