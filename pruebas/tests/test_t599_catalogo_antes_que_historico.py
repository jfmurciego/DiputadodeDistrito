"""T-599 PR 5b (orden del Planificador, 05-12): no se puede publicar un mapa por época sin la versión del catálogo de procedencia que lo admite.

Recorre el camino que sigue P40: registro con el par `historico_m06/m08` → catálogo de procedencia → catálogo público (lista blanca, falla cerrado).
Si alguien vuelve a una versión del catálogo que no conoce los kinds históricos, este test falla antes de que P40 «Histórico» publique nada.
"""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import catalogo_procedencia as cp  # noqa: E402
import catalogo_procedencia_publico as pub  # noqa: E402
from tests.test_catalogo_procedencia import repo_sintetico  # noqa: E402
from tests.test_t599_procedencia_historico import con_historico  # noqa: E402


def _version(modulo: str) -> tuple:
    txt = (ROOT / "motor/herramientas" / modulo).read_text(encoding="utf-8")
    return tuple(int(x) for x in re.search(r"VERSIÓN: (\d+)\.(\d+)\.(\d+)", txt).groups())


class CatalogoAntesQueHistorico(unittest.TestCase):
    def test_el_camino_de_p40_admite_el_par_historico(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            repo_sintetico(raiz)
            con_historico(raiz, semaforo="ambar", aviso_epoca="Población estimada en parte")
            catalogo = cp.generar(raiz)
            catalogo["motor"] = {"nombre": "Deslinde", "version": "1.0.0"}
            catalogo["fuentes_oficiales"] = {"poblacion_por_sexo_y_edad": {"url": "https://www.ine.es/x"}, "secciones_censales": {"url": "https://www.ine.es/y"},
                                             "resultados_electorales": {"2019-11-10": {"url": "https://www.boe.es/z"}}}
            for t in catalogo["territorios"].values():
                t["fuente_territorial"] = {"population_year": 2020, "section_year": 2020}
            publico = pub.filtrar(json.loads(json.dumps(catalogo)))
        productos = {p["producto"] for t in publico["territorios"].values() for p in t["productos"]}
        self.assertIn("historico_m06", productos)
        self.assertIn("historico_m08", productos)

    def test_las_versiones_minimas_que_lo_admiten(self):
        self.assertGreaterEqual(_version("catalogo_procedencia.py"), (1, 6, 0))
        self.assertGreaterEqual(_version("catalogo_procedencia_publico.py"), (1, 1, 0))

    def test_p40_sigue_pasando_por_el_catalogo_publico(self):
        # la red de seguridad: P40 construye el catálogo público con el filtro que falla cerrado
        p40 = (ROOT / ".github/workflows/p40-publicacion.yml").read_text(encoding="utf-8")
        self.assertIn("python motor/herramientas/catalogo_procedencia_publico.py --salida /tmp/site-candidate/datos/catalogo_procedencia.json", p40)

    def test_sin_la_lista_blanca_ampliada_el_historico_no_pasa(self):
        # control negativo: con la lista blanca de 1.0.1 el producto histórico se rechaza (por eso la 5a va antes)
        antiguos = {"M06", "M08", "composicion", "resultados", "static", "ensemble", "datos_abiertos"}
        original = pub.PRODUCTOS
        try:
            pub.PRODUCTOS = antiguos
            cat = {"motor": {"nombre": "Deslinde"}, "fuentes_oficiales": {"poblacion_por_sexo_y_edad": {"url": "https://www.ine.es/x"},
                   "secciones_censales": {"url": "https://www.ine.es/y"}, "resultados_electorales": {"2019-11-10": {"url": "https://www.boe.es/z"}}},
                   "territorios": {"nac22": {"productos": [{"producto": "historico_m08", "vigente": False, "eleccion": "2019-11-10"}]}}}
            with self.assertRaises(pub.ErrorCatalogo):
                pub.filtrar(cat)
        finally:
            pub.PRODUCTOS = original


if __name__ == "__main__":
    unittest.main()
