"""T-784: la herramienta de solo lectura que mide los trozos de un municipio encuentra la isla suelta y su sección costera más cercana."""
import importlib.util
import pathlib
import unittest

RAIZ = pathlib.Path(__file__).resolve().parents[2]


class MedirTrozos(unittest.TestCase):
    def test_isla_suelta_y_su_cercana(self):
        import geopandas as gpd
        from shapely.geometry import box
        spec = importlib.util.spec_from_file_location("medir", RAIZ / "motor/herramientas/medir_trozos_municipio.py")
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        # EPSG:25830, metros: dos secciones costeras que se tocan, una isla a 5 km al sur de la segunda y otro municipio al lado
        g = gpd.GeoDataFrame({"CUSEC": ["0301401001", "0301401002", "0301401003", "0301501001"]},
                             geometry=[box(0, 0, 1000, 1000), box(1000, 0, 2000, 1000), box(1500, -5100, 1600, -5000), box(2000, 0, 3000, 1000)], crs=25830)
        r = m.medir(g, "03014")
        self.assertEqual(r["cusec_duplicados"], [])
        self.assertEqual(len(r["trozos_sueltos"]), 1)
        s = r["trozos_sueltos"][0]
        self.assertEqual((s["secciones"], s["mas_cercana"], s["distancia_m"], s["comparte_seccion_con_el_resto"]), (["0301401003"], "0301401002", 5000.0, []))

    def test_parte_de_multipoligono_y_duplicados(self):
        import geopandas as gpd
        from shapely.geometry import MultiPolygon, box
        spec = importlib.util.spec_from_file_location("medir", RAIZ / "motor/herramientas/medir_trozos_municipio.py")
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        multi = MultiPolygon([box(1000, 0, 2000, 1000), box(1500, -5100, 1600, -5000)])  # la sección 002 tiene una parte isla
        g = gpd.GeoDataFrame({"CUSEC": ["0301401001", "0301401002", "0301401001"]},
                             geometry=[box(0, 0, 1000, 1000), multi, box(0, 1000, 1000, 2000)], crs=25830)
        r = m.medir(g, "03014")
        self.assertEqual(r["cusec_duplicados"], ["0301401001"])
        s = r["trozos_sueltos"][0]
        self.assertEqual((s["secciones"], s["poligonos"], s["comparte_seccion_con_el_resto"]), (["0301401002"], 1, ["0301401002"]))


    def test_provincia_solo_los_municipios_con_trozos(self):
        import geopandas as gpd
        from shapely.geometry import box
        spec = importlib.util.spec_from_file_location("medir", RAIZ / "motor/herramientas/medir_trozos_municipio.py")
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        g = gpd.GeoDataFrame({"CUSEC": ["0301401001", "0301401002", "0301501001", "0301501002", "0401401001"]},
                             geometry=[box(0, 0, 1000, 1000), box(1000, 0, 2000, 1000), box(0, 3000, 1000, 4000), box(0, 5000, 1000, 6000), box(0, 0, 9, 9)], crs=25830)
        r = m.medir_provincia(g, "03")
        self.assertEqual(r["municipios_medidos"], 2)
        self.assertEqual([x["municipio"] for x in r["con_trozos_sueltos_o_duplicados"]], ["03015"])


if __name__ == "__main__":
    unittest.main()
