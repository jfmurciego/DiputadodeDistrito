from __future__ import annotations

import importlib.util
from pathlib import Path
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]
ADAPTER = ROOT / "motor/herramientas/adaptador_eleccionesdb.py"


def load_adapter():
    spec = importlib.util.spec_from_file_location("ddd_eleccionesdb_guard", ADAPTER)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


class EleccionesDBProvisionalGuard(unittest.TestCase):
    def test_extremadura_provisional_is_not_promoted_as_verified_election(self):
        adapter = load_adapter()
        self.assertNotIn("extremadura_asamblea_2025-12-21", adapter.ELECTIONS)

    def test_extremadura_provisional_is_governed_but_not_selectable(self):
        declaration = yaml.safe_load(
            (ROOT / "pruebas/tests/fixtures/t730/aut11_fuentes_oficiales_2025.yaml").read_text(encoding="utf-8")  # copia congelada (T-730)
        )
        evidence = declaration["provisional_evidence"]
        self.assertEqual(evidence["status"], "PROVISIONAL")
        self.assertFalse(evidence["promotion_allowed"])
        self.assertEqual(evidence["sha256"], "d09a4ad4be094f230ed84e17160fbfc801f5d0c2f51e3d931073a06cc094003d")
        self.assertEqual(evidence["provinces"], 2)
        self.assertEqual(evidence["sections"], 966)
        self.assertEqual(evidence["polling_stations"], 1400)
        self.assertEqual(evidence["candidate_votes"], 522418)
        self.assertEqual(evidence["definitive_reference"]["candidate_votes"], 524837)
        self.assertEqual(evidence["delta_definitive_minus_provisional"], 2419)
        self.assertIn("contratos_minsait_provisionales.yaml", evidence["contract"])
        selectable_urls = {str(x.get("url") or "") for x in declaration.get("sources") or []}
        self.assertNotIn(evidence["url"], selectable_urls)


    def test_extremadura_has_no_public_granular_definitive_source(self):
        declaration = yaml.safe_load(
            (ROOT / "pruebas/tests/fixtures/t730/aut11_fuentes_oficiales_2025.yaml").read_text(encoding="utf-8")  # copia congelada (T-730)
        )
        granular = {"section", "polling_station"}
        public_granular = [
            source for source in declaration.get("sources") or []
            if source.get("access") == "public"
            and source.get("declared_resolution") in granular
            and source.get("promotion_allowed", True)
            and source.get("data_status") != "provisional_only"
        ]
        self.assertEqual(public_granular, [])
        press = next(source for source in declaration["sources"] if source["id"] == "junta_repositorio_prensa")
        self.assertEqual(press["data_status"], "provisional_only")
        self.assertFalse(press["promotion_allowed"])
        self.assertEqual(press["access"], "credentials_required")
        self.assertIn("Dossier_Elecciones_Asamblea_de_Extremadura", press["official_documentation_url"])


if __name__ == "__main__":
    unittest.main()
