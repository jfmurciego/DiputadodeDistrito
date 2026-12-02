"""T-685: el entorno del motor (numpy, shapely, GEOS) está fijado y LINEA_BASE.json anota las mismas versiones."""
import json
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
LB = RAIZ / "docs/ESTUDIOS/T666_DESLINDE_FORMACION_GLOBAL/comparacion/LINEA_BASE.json"


def pines(ruta):
    return dict((k.lower(), v) for k, v in re.findall(r"(?im)^([A-Za-z0-9_.-]+)==(\S+)", ruta.read_text(encoding="utf-8")))


class EntornoFijo(unittest.TestCase):
    def setUp(self):
        self.entorno = json.loads(LB.read_text(encoding="utf-8"))["entorno"]

    def test_el_lock_fija_las_versiones_de_la_linea_base(self):
        p = pines(RAIZ / "requirements.lock")
        for paquete in ("numpy", "shapely", "pandas", "geopandas", "pyogrio", "pyproj"):
            self.assertEqual(p.get(paquete), self.entorno[paquete], paquete)

    def test_el_entorno_instalado_coincide_con_la_linea_base(self):
        try:
            import numpy
            import shapely
        except ImportError:
            self.skipTest("sin numpy/shapely (entorno mínimo); la CI de la imagen los trae")
        self.assertEqual(numpy.__version__, self.entorno["numpy"])
        self.assertEqual(shapely.__version__, self.entorno["shapely"])
        self.assertEqual(shapely.geos_version_string, self.entorno["geos"])

    def test_la_huella_de_resultado_anota_las_versiones(self):
        from ddd_motor2 import produccion
        e = produccion.entorno()
        for clave in ("numpy", "shapely", "geos", "python"):
            self.assertIn(clave, e)


if __name__ == "__main__":
    unittest.main()
