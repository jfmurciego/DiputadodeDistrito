from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import Point

ROOT=Path(__file__).resolve().parents[2]
MODULE=ROOT/"motor/modulos/08_integrar_resultados.py"
spec=importlib.util.spec_from_file_location("m08_integrar_resultados",MODULE)
m08=importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(m08)


def _sections():
    return gpd.GeoDataFrame(
        {
            "CUSEC_KEY":["A","B","C"],
            "district_id":[39,39,1],
            "POP_2025":[1200,900,1500],
        },
        geometry=[Point(0,0),Point(1,0),Point(2,0)],
        crs="EPSG:25830",
    )


class MapOnlyPopulationGateTests(unittest.TestCase):
    def test_requires_explicit_population_threshold(self):
        report={"map_only_sections":[{"section_id":"A"},{"section_id":"B"}]}
        with self.assertRaisesRegex(ValueError,"max_map_only_population"):
            m08.derive_declared_missing_districts(
                _sections(),report,
                section_field="CUSEC_KEY",district_field="district_id",
                population_field="POP_2025",max_map_only_population=None,
            )

    def test_blocks_when_declared_population_exceeds_threshold(self):
        report={"map_only_sections":[{"section_id":"A"},{"section_id":"B"}]}
        with self.assertRaisesRegex(ValueError,"2100 > 2000"):
            m08.derive_declared_missing_districts(
                _sections(),report,
                section_field="CUSEC_KEY",district_field="district_id",
                population_field="POP_2025",max_map_only_population=2000,
            )

    def test_can_authorize_only_wholly_declared_district_below_threshold(self):
        report={"map_only_sections":[{"section_id":"A"},{"section_id":"B"}]}
        allowed=m08.derive_declared_missing_districts(
            _sections(),report,
            section_field="CUSEC_KEY",district_field="district_id",
            population_field="POP_2025",max_map_only_population=2200,
        )
        self.assertEqual(allowed,["39"])

    def test_source_missing_district_is_allowed_without_population_threshold(self):
        report={"map_only_sections":[{"section_id":"A","population":1200},{"section_id":"B","population":900}]}
        allowed=m08.derive_source_missing_districts(
            _sections(),report,
            section_field="CUSEC_KEY",district_field="district_id",
        )
        self.assertEqual(allowed,["39"])

    def test_source_missing_district_stays_on_map_without_fabricated_votes(self):
        districts=gpd.GeoDataFrame(
            {"district_id":[39,1],"population":[2100,1500]},
            geometry=[Point(0,0),Point(2,0)],crs="EPSG:25830",
        )
        results=pd.DataFrame({"district_id":[1],"total_votes":[700]})
        integrated=m08.integrate_results(
            districts,results,allowed_missing_districts=["39"]
        )
        missing=integrated.loc[integrated["district_id"]=="39"].iloc[0]
        self.assertEqual(missing["population"],2100)
        self.assertTrue(pd.isna(missing["total_votes"]))
        self.assertEqual(
            missing["electoral_data_status"],"NO_MATCHING_ELECTION_SECTIONS"
        )

    def test_electoral_district_foreign_to_the_map_is_rejected(self):
        # M-A8-01 (mutante M7 de la auditoría 18-12-2026): un distrito con votos que NO existe en el mapa no se descarta
        # en silencio con el merge «left»: M08 para con ajenos_al_mapa (aunque el mapa esté completo).
        districts=gpd.GeoDataFrame(
            {"district_id":[39,1],"population":[2100,1500]},
            geometry=[Point(0,0),Point(2,0)],crs="EPSG:25830",
        )
        results=pd.DataFrame({"district_id":[1,39,7],"total_votes":[700,400,90]})
        with self.assertRaises(ValueError) as caught:
            m08.integrate_results(districts,results)
        self.assertEqual(
            str(caught.exception),
            "Cobertura distrital electoral incompleta: "
            "sin_resultados=[], ajenos_al_mapa=['7'], excepciones_obsoletas=[]",
        )

    def test_foreign_district_is_rejected_even_when_a_missing_one_is_authorized(self):
        districts=gpd.GeoDataFrame(
            {"district_id":[39,1],"population":[2100,1500]},
            geometry=[Point(0,0),Point(2,0)],crs="EPSG:25830",
        )
        results=pd.DataFrame({"district_id":[1,7],"total_votes":[700,90]})
        with self.assertRaisesRegex(ValueError,r"sin_resultados=\[\], ajenos_al_mapa=\['7'\], excepciones_obsoletas=\[\]"):
            m08.integrate_results(districts,results,allowed_missing_districts=["39"])

    def test_authorization_for_a_district_that_has_results_is_rejected_as_obsolete(self):
        districts=gpd.GeoDataFrame(
            {"district_id":[39,1],"population":[2100,1500]},
            geometry=[Point(0,0),Point(2,0)],crs="EPSG:25830",
        )
        results=pd.DataFrame({"district_id":[1,39],"total_votes":[700,400]})
        with self.assertRaises(ValueError) as caught:
            m08.integrate_results(districts,results,allowed_missing_districts=["39"])
        self.assertEqual(
            str(caught.exception),
            "Cobertura distrital electoral incompleta: "
            "sin_resultados=[], ajenos_al_mapa=[], excepciones_obsoletas=['39']",
        )

    def test_exact_coverage_integrates_every_district_as_available(self):
        districts=gpd.GeoDataFrame(
            {"district_id":[39,1],"population":[2100,1500]},
            geometry=[Point(0,0),Point(2,0)],crs="EPSG:25830",
        )
        results=pd.DataFrame({"district_id":[1.0,39.0],"total_votes":[700,400]})
        integrated=m08.integrate_results(districts,results)
        self.assertEqual(list(integrated["district_id"]),["39","1"])
        self.assertEqual(list(integrated["total_votes"]),[400,700])
        self.assertEqual(set(integrated["electoral_data_status"]),{"AVAILABLE"})

    def test_runtime_materializer_does_not_enable_map_only_by_default(self):
        text=(ROOT/"motor/herramientas/materializar_contrato_electoral_runtime.py").read_text(encoding="utf-8")
        self.assertIn('"allow_declared_map_only_districts": False',text)
        self.assertNotIn('"allow_declared_map_only_districts": True',text)


if __name__=="__main__":
    unittest.main()
