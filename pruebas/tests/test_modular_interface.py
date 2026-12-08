from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import yaml

from ddd_ensemble.gallery import build_gallery
import ddd_ensemble.gallery as _galeria_t754  # noqa: E402
# T-754: gallery.py (blob del motor, sin cambios; ensembles retirados en D-138) busca la carpeta del visor v2 junto a motor/; sigue en la raíz.
_galeria_t754._VENDOR = Path(__file__).resolve().parents[2] / "web/visor" / "v2" / "vendor" / "maplibre-gl" / "5.7.0"

ROOT = Path(__file__).resolve().parents[2]


class EnsembleWebCrsTests(unittest.TestCase):
    def test_gallery_reprojects_only_web_copy_from_epsg25830(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "candidate.geojson"
            original = {
                "type": "FeatureCollection",
                "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::25830"}},
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"district_id": 1},
                        "geometry": {
                            "type": "Polygon",
                            "coordinates": [[
                                [710284.5263, 4671203.0561],
                                [710384.5263, 4671203.0561],
                                [710384.5263, 4671303.0561],
                                [710284.5263, 4671203.0561],
                            ]],
                        },
                    }
                ],
            }
            source.write_text(json.dumps(original), encoding="utf-8")
            summary = {
                "territory_id": "aut02",
                "candidate_count_valid": 1,
                "candidate_count_expected": 1,
                "candidates": [{"candidate_id": "balanced-01", "geojson": str(source)}],
            }
            summary_path = root / "summary.json"
            summary_path.write_text(json.dumps(summary), encoding="utf-8")

            build_gallery(str(summary_path), str(root / "site"))

            analytical = json.loads(source.read_text(encoding="utf-8"))
            web = json.loads((root / "site/assets/balanced-01.geojson").read_text(encoding="utf-8"))
            self.assertIn("crs", analytical)
            self.assertGreater(analytical["features"][0]["geometry"]["coordinates"][0][0][0], 100000)
            self.assertNotIn("crs", web)
            lon, lat = web["features"][0]["geometry"]["coordinates"][0][0]
            self.assertAlmostEqual(lon, -0.4543801425, places=7)
            self.assertAlmostEqual(lat, 42.1647294708, places=7)
            self.assertGreaterEqual(lon, -180)
            self.assertLessEqual(lon, 180)
            self.assertGreaterEqual(lat, -90)
            self.assertLessEqual(lat, 90)


class ModularWorkflowContractTests(unittest.TestCase):
    def test_main_interface_exposes_only_resolver_and_selected_route(self):
        workflow = yaml.safe_load((ROOT / ".github/workflows/p20-distritos.yml").read_text(encoding="utf-8"))
        # T-377 (D-139, D-148): el motor va dentro (sin reutilizable); el botón lleva un territorio por ejecución.
        self.assertEqual(list(workflow["jobs"])[:4], ["interfaz", "resolver_interfaz", "entrada", "resolve"])
        self.assertFalse(any("uses" in j for j in workflow["jobs"].values()))



    def test_launcher_supports_explicit_chain_state_without_changing_stage_map(self):
        text = (ROOT / "operacion/procedimiento.sh").read_text(encoding="utf-8")
        self.assertIn('CHAIN_STATE="${DDD_CHAIN_STATE:-}"', text)
        for stage in range(1, 9):
            self.assertIn(f"M{stage:02d}) echo {stage}", text)



if __name__ == "__main__":
    unittest.main()
