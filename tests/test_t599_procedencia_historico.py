"""T-599 PR 5a (diseño T-395 C4): el catálogo de procedencia, privado y público, ve los productos por época.

Raíz sintética con el par `historico_m06/m08` junto a lo vigente; valores esperados literales.
"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import catalogo_procedencia as cp  # noqa: E402
import catalogo_procedencia_publico as pub  # noqa: E402
from tests.test_catalogo_procedencia import H, escribir, repo_sintetico  # noqa: E402


def _hist(kind, run, sha, **extra):
    e = {"repository": "r", "territory_id": "t1", "territory_label": "T1", "publication_status": "PUBLICABLE",
         "id": f"{kind}-t1-{run}", "kind": kind, "run_id": run, "blob_sha": f"b{run}{kind[-2:]}", "sha256": sha,
         "election_date": "2019-11-10", "historico_id": "nac22_h2019_11", "semaforo": "verde", "aviso_epoca": None,
         "datos_epoca": {"seccionado": "2020", "padron": "2020", "k_oficial": 3}}
    e.update(extra)
    return e


def con_historico(raiz: Path, runs=("1001",), **extra):
    registro = json.loads((raiz / "motor/orchestracion/publicaciones_visor.json").read_text(encoding="utf-8"))
    for run in runs:
        registro["products"] += [_hist("historico_m06", run, "e6" * 32, **extra), _hist("historico_m08", run, "e8" * 32, **extra)]
    escribir(raiz, "motor/orchestracion/publicaciones_visor.json", registro)


class Privado(unittest.TestCase):
    def test_solo_anade_los_productos_historicos(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            repo_sintetico(Path(a))
            repo_sintetico(Path(b))
            con_historico(Path(b), runs=("1001", "1010"))
            sin, con = cp.generar(Path(a)), cp.generar(Path(b))
        vigentes = lambda c: [p for p in c["territorios"]["t1"]["productos"] if not p["producto"].startswith("historico")]  # noqa: E731
        self.assertEqual(vigentes(sin), vigentes(con))  # lo vigente no cambia: ni sus productos ni su `vigente`
        hist = [p for p in con["territorios"]["t1"]["productos"] if p["producto"].startswith("historico")]
        self.assertEqual(sorted((p["producto"], p["run_id"], p["vigente"]) for p in hist), [
            ("historico_m06", "1001", False), ("historico_m06", "1010", True),
            ("historico_m08", "1001", False), ("historico_m08", "1010", True)])
        self.assertEqual(con["resumen"]["errores"], 0)
        self.assertEqual(sin["incoherencias"], [i for i in con["incoherencias"]])

    def test_eleccion_declarada_y_datos_de_epoca(self):
        # foto: 2026-12-05 años y K de la propia entrada sintética que construye este módulo (no se leen de un fichero vivo)
        with tempfile.TemporaryDirectory() as d:
            repo_sintetico(Path(d))
            con_historico(Path(d), semaforo="ambar", aviso_epoca="Población estimada en parte")
            p = next(p for p in cp.generar(Path(d))["territorios"]["t1"]["productos"] if p["producto"] == "historico_m08")
        self.assertEqual((p["eleccion"], p["eleccion_declarada"], p["semaforo"], p["aviso_epoca"]),
                         ("2019-11-10", True, "ambar", "Población estimada en parte"))
        self.assertEqual(p["datos_epoca"], {"seccionado": "2020", "padron": "2020", "k_oficial": 3})
        self.assertEqual(p["historico_id"], "nac22_h2019_11")


def _catalogo(productos):
    return {"motor": {"nombre": "Deslinde", "version": "1.0.0"},
            "fuentes_oficiales": {"poblacion_por_sexo_y_edad": {"url": "https://www.ine.es/x", "proveedor": "INE"},
                                  "secciones_censales": {"url": "https://www.ine.es/y", "proveedor": "INE"},
                                  "resultados_electorales": {"2019-11-10": {"url": "https://www.boe.es/z", "proveedor": "BOE"}}},
            "territorios": {"nac22": {"fuente_territorial": {"population_year": 2020, "section_year": 2020}, "productos": productos}}}


def _p(**extra):
    p = {"producto": "historico_m08", "eleccion": "2019-11-10", "eleccion_declarada": True, "vigente": True, "sha256": "e8" * 32,
         "run_id": "1001", "historico_id": "nac22_h2019_11", "semaforo": "verde", "aviso_epoca": None,
         "datos_epoca": {"seccionado": "2020", "padron": "2020", "k_oficial": 3}}
    p.update(extra)
    return p


class Publico(unittest.TestCase):
    def test_el_producto_historico_se_publica_con_sus_campos_publicos(self):
        sal = pub.filtrar(_catalogo([_p(semaforo="ambar", aviso_epoca="Población estimada en parte")]))
        self.assertEqual(sal["territorios"]["nac22"]["productos"], [{
            "producto": "historico_m08", "eleccion": "2019-11-10", "eleccion_declarada": True, "vigente": True, "sha256": "e8" * 32,
            "semaforo": "ambar", "aviso_epoca": "Población estimada en parte",
            "datos_epoca": {"seccionado": "2020", "padron": "2020", "k_oficial": 3}}])  # sin run_id ni historico_id

    def test_un_producto_vigente_no_gana_campos_de_epoca(self):
        sal = pub.filtrar(_catalogo([{"producto": "M08", "eleccion": "2023-07-23", "eleccion_declarada": False, "vigente": True,
                                      "sha256": "a" * 64, "semaforo": "verde", "datos_epoca": {"k_oficial": 3}}]))
        self.assertEqual(sorted(sal["territorios"]["nac22"]["productos"][0]),
                         ["eleccion", "eleccion_declarada", "producto", "sha256", "vigente"])

    def test_rechazos(self):
        casos = {
            "semáforo rojo": _p(semaforo="rojo"),
            "semáforo ausente": {k: v for k, v in _p().items() if k != "semaforo"},
            "aviso con ruta interna": _p(semaforo="ambar", aviso_epoca="ver motor/territorios/nac22/x"),
            "datos de época sin K": _p(datos_epoca={"seccionado": "2020", "padron": "2020"}),
            "año de seccionado raro": _p(datos_epoca={"seccionado": "mañana", "padron": "2020", "k_oficial": 3}),
            "producto desconocido": _p(producto="historico_m09"),
        }
        for nombre, p in casos.items():
            with self.subTest(nombre), self.assertRaises(pub.ErrorCatalogo):
                pub.filtrar(copy.deepcopy(_catalogo([p])))


if __name__ == "__main__":
    unittest.main()
