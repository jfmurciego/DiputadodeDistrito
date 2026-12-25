from pathlib import Path
import unittest
import yaml

ROOT = Path(__file__).resolve().parents[2]


class TerritorialOnlyManualSelectorRegression(unittest.TestCase):
    # T-591a-3c: retirado `TerritorialOnlyManualSelectorRegression.test_manual_selector_drives_existing_territorial_only_path` (gemelo: tests.test_t613_funciones_p00.TerritorialOnlyP00).

    # T-591a-3c: retirado `TerritorialOnlyManualSelectorRegression.test_electoral_mode_is_resolved_before_electoral_jobs` (gemelo: tests.test_t613_funciones_p00.TerritorialOnlyP00).

    def test_all_19_registered_identities_preserve_requested_electoral_mode(self):
        from herramientas.resolver_ejecucion_completa import resolve_publication_mode
        registry = yaml.safe_load((ROOT / "motor/configuracion/registro_electoral.yaml").read_text(encoding="utf-8"))
        self.assertEqual(len(registry["territories"]), 19 + len(__import__("herramientas.catalogo_territorios",fromlist=["x"]).load_pilot_territories(ROOT / "motor/configuracion/catalogo_territorios_espana_2025.yaml")))
        for territory_id, entry in registry["territories"].items():
            with self.subTest(territory=territory_id):
                plan = {
                    "territory_id": territory_id,
                    "territory_name": entry["name"],
                    "edition": "2025",
                    "run_prepare_electoral": True,
                }
                self.assertEqual(resolve_publication_mode(plan, "electoral", root_dir=ROOT), "electoral")

    def test_registered_identity_without_declaration_enters_03_instead_of_downgrading(self):
        from herramientas.resolver_ejecucion_completa import resolve_publication_mode
        from herramientas.resolver_eleccion_vigente import resolve_for_preparation
        row = resolve_for_preparation("Andalucía", root_dir=ROOT, edition="2025")
        self.assertEqual(row["resolution_mode"], "registered_identity_pending_source")
        plan = {"territory_name": "Andalucía", "edition": "2025", "run_prepare_electoral": True}
        self.assertEqual(resolve_publication_mode(plan, "electoral", root_dir=ROOT), "electoral")

    def test_materialized_election_contract_keeps_electoral_mode(self):
        from herramientas.resolver_ejecucion_completa import resolve_publication_mode
        from herramientas.resolver_eleccion_vigente import resolve_for_preparation
        row = resolve_for_preparation("Castilla y León", root_dir=ROOT, edition="2025")
        self.assertEqual(row["resolution_mode"], "materialized_election_contract")
        plan = {"territory_name": "Castilla y León", "edition": "2025", "run_prepare_electoral": True}
        self.assertEqual(resolve_publication_mode(plan, "electoral", root_dir=ROOT), "electoral")

    def test_reusable_electoral_product_keeps_requested_mode_without_repreparing(self):
        from herramientas.resolver_ejecucion_completa import resolve_publication_mode
        plan = {
            "territory_id": "aut03",
            "territory_name": "Principado de Asturias",
            "edition": "2025",
            "run_prepare_electoral": False,
        }
        self.assertEqual(resolve_publication_mode(plan, "electoral", root_dir=ROOT), "electoral")

    def test_provisional_non_promotable_source_does_not_downgrade_scope(self):
        from herramientas.resolver_ejecucion_completa import resolve_publication_mode
        adapter = (ROOT / "motor/herramientas/adaptador_minsait_csv.py").read_text(encoding="utf-8")
        workflow = (ROOT / "pruebas/tests/fixtures/p10_vistas/_p12-electorales.yml").read_text(encoding="utf-8")
        self.assertIn("production_eligible: bool = False", adapter)
        self.assertIn("needs.electorales.outputs.production_eligible == 'true'", workflow)
        plan = {"territory_name": "Andalucía", "edition": "2025", "run_prepare_electoral": True}
        self.assertEqual(resolve_publication_mode(plan, "electoral", root_dir=ROOT), "electoral")

    # foto: 2026-12-18 edición del proyecto 2025 (decisión del propietario D-231/D-236): bloque real de Extremadura (aut11, fuentes_oficiales_2025.yaml); cambia solo por decisión
    def test_extremadura_real_block_remains_explicitly_electoral(self):
        from herramientas.resolver_ejecucion_completa import resolve_publication_mode
        declaration = yaml.safe_load(
            (ROOT / "motor/territorios/aut11/config/elecciones/fuentes_oficiales_2025.yaml").read_text(encoding="utf-8")
        )
        candidate = next(row for row in declaration["sources"] if row.get("role") == "candidate_data_source")
        self.assertEqual(candidate["data_status"], "provisional_only")
        self.assertFalse(candidate["promotion_allowed"])
        self.assertEqual(declaration["provisional_evidence"]["blocker"], "BLOCKED_FINAL_GRANULAR_SOURCE")
        plan = {"territory_name": "Extremadura", "edition": "2025", "run_prepare_electoral": True}
        self.assertEqual(resolve_publication_mode(plan, "electoral", root_dir=ROOT), "electoral")

    # T-591a-3c: retirado `TerritorialOnlyManualSelectorRegression.test_only_explicit_territorial_only_omits_electoral_scope` (gemelo: tests.test_t613_funciones_p00.TerritorialOnlyP00).

    # T-591a-3c: retirado `TerritorialOnlyManualSelectorRegression.test_electoral_block_does_not_update_or_publish_territorial_success` (gemelo: tests.test_t613_funciones_p00.TerritorialOnlyP00).


if __name__ == "__main__":
    unittest.main()
