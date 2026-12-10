"""T-784: la herramienta de solo lectura que mide los trozos de un municipio encuentra la isla suelta y su sección costera más cercana."""
import importlib.util
import pathlib
import unittest

RAIZ = pathlib.Path(__file__).resolve().parents[2]


class MedirTrozos(unittest.TestCase):
    def test_isla_suelta_y_su_cercana(self):
        try:
            import geopandas as gpd
            from shapely.geometry import box
        except ImportError:  # pragma: no cover
            self.skipTest("sin geopandas")
        spec = importlib.util.spec_from_file_location("medir", RAIZ / "motor/herramientas/medir_trozos_municipio.py")
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        # EPSG:25830, metros: dos secciones costeras que se tocan, una isla a 5 km al sur de la segunda y otro municipio al lado
        g = gpd.GeoDataFrame({"CUSEC": ["0301401001", "0301401002", "0301401003", "0301501001"]},
                             geometry=[box(0, 0, 1000, 1000), box(1000, 0, 2000, 1000), box(1500, -5100, 1600, -5000), box(2000, 0, 3000, 1000)], crs=25830)
        r = m.medir(g, "03014")
        self.assertEqual([f["seccion"] for f in r["secciones"]], ["0301401001", "0301401002", "0301401003"])
        self.assertEqual(len(r["sin_vecinas_en_el_municipio"]), 1)
        s = r["sin_vecinas_en_el_municipio"][0]
        self.assertEqual((s["seccion"], s["mas_cercana"], s["distancia_m"]), ("0301401003", "0301401002", 5000.0))


if __name__ == "__main__":
    unittest.main()
