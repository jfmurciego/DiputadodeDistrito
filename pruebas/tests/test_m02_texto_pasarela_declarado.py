"""PROYECTO: Diputado de Distrito
PRUEBA: M02 7.5.2 — los textos de las pasarelas salen tal como los declara el contrato, sin la ruta del checkout.
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: la comprobación de equivalencia del 18-12 encontró que `load_params_yaml` resuelve como ruta cualquier cadena con «/» y que
  M02 copiaba el `source` de cada pasarela al JSONL con la ruta absoluta del checkout delante (19 contratos): la huella del JSONL y
  la del grafo de M03 dependían del directorio de ejecución (en la CI es siempre /app, por eso no se veía).
Valor esperado: el texto literal del YAML (`yaml.safe_load`), nunca lo que devuelve el cargador ni el propio M02.
"""
from __future__ import annotations

import glob
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import geopandas as gpd
import yaml
from shapely.geometry import box

ROOT = Path(__file__).resolve().parents[2]
M02_PATH = ROOT / "motor/modulos/02_construir_adyacencias.py"
SPEC = importlib.util.spec_from_file_location("ddd_m02_texto_declarado", M02_PATH)
M02 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M02)

from ddd_core.config import load_params_yaml, module_cfg  # noqa: E402

TEXTO_LIBRE = "R023 run 34688393979; heredado de territorios/aut10/config/aut10_2025.yaml"


class TextoDeclarado(unittest.TestCase):
    """`texto_declarado` y `pasarelas_declaradas` con valores escritos a mano."""

    def test_quita_la_raiz_de_un_texto_libre_con_barras(self):
        self.assertEqual(M02.texto_declarado("/srv/ddd/motor/" + TEXTO_LIBRE, "/srv/ddd/motor"), TEXTO_LIBRE)

    def test_quita_la_raiz_de_una_referencia_a_fichero(self):
        self.assertEqual(
            M02.texto_declarado("/otro/sitio/motor/configuracion/particiones_insulares_2025.json#nac07", "/otro/sitio/motor"),
            "configuracion/particiones_insulares_2025.json#nac07",
        )

    def test_no_toca_lo_que_no_cuelga_de_la_raiz(self):
        raiz = "/srv/ddd/motor"
        for valor in (
            "T-703",                            # texto sin «/»
            "/srv/ddd/motor2/x.json",           # otra carpeta que solo empieza igual
            "/srv/ddd/motor",                   # la propia raíz, sin nada detrás
            "/var/datos/fuente.json",           # ruta absoluta declarada a propósito
            "",                                  # vacío
        ):
            self.assertEqual(M02.texto_declarado(valor, raiz), valor, valor)
        for valor in (7, 1.5, None, True, ["/srv/ddd/motor/a"]):
            self.assertIs(M02.texto_declarado(valor, raiz), valor)

    def test_sin_raiz_no_cambia_nada(self):
        self.assertEqual(M02.texto_declarado("/srv/ddd/motor/x/y", ""), "/srv/ddd/motor/x/y")

    def test_raiz_con_barra_final(self):
        self.assertEqual(M02.texto_declarado("/srv/ddd/motor/a/b", "/srv/ddd/motor/"), "a/b")

    def test_pasarelas_declaradas_devuelve_copias_y_no_muta_las_originales(self):
        original = [{"u": "A", "v": "B", "source": "/r/motor/" + TEXTO_LIBRE, "reason": "isla sin enlace"}]
        copia = M02.pasarelas_declaradas(original, "/r/motor")
        self.assertEqual(copia, [{"u": "A", "v": "B", "source": TEXTO_LIBRE, "reason": "isla sin enlace"}])
        self.assertEqual(original[0]["source"], "/r/motor/" + TEXTO_LIBRE)
        self.assertIsNot(copia[0], original[0])


class ContratosReales(unittest.TestCase):
    """Con los contratos reales: en cualquier raíz el texto vuelve a ser el del YAML."""

    @staticmethod
    def _pasarelas_crudas(yaml_path: Path) -> list:
        crudo = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
        return list(module_cfg(crudo, "modulo_02_construir_adyacencias", legacy_step_key="step2_export_edges").get("topology_bridges") or [])

    def test_todas_las_pasarelas_de_todos_los_contratos_vuelven_a_su_texto(self):
        contratos = sorted(glob.glob(str(ROOT / "motor/territorios/*/config/*_2025.yaml")))
        self.assertTrue(contratos, "no hay contratos _2025 en motor/territorios")
        con_pasarelas = distintas = 0
        with tempfile.TemporaryDirectory() as tmp:
            for n, origen in enumerate(contratos):
                origen = Path(origen)
                crudas = self._pasarelas_crudas(origen)
                if not crudas:
                    continue
                con_pasarelas += 1
                for raiz_falsa in (Path(tmp) / "a", Path(tmp) / "otra_ruta_bastante_mas_larga" / "b"):
                    destino = raiz_falsa / "motor" / origen.relative_to(ROOT / "motor")
                    destino.parent.mkdir(parents=True, exist_ok=True)
                    destino.write_text(origen.read_text(encoding="utf-8"), encoding="utf-8")
                    cfg = load_params_yaml(str(destino))
                    resueltas = list(module_cfg(cfg, "modulo_02_construir_adyacencias", legacy_step_key="step2_export_edges")["topology_bridges"])
                    raiz = cfg["_internal"]["root"]
                    self.assertEqual(raiz, str((raiz_falsa / "motor").resolve()), origen.name)
                    if resueltas != crudas:
                        distintas += 1  # el cargador sí las había resuelto contra la raíz
                    self.assertEqual(M02.pasarelas_declaradas(resueltas, raiz), crudas, origen.name)
        self.assertGreater(con_pasarelas, 0)
        self.assertGreater(distintas, 0, "ningún contrato real tiene una pasarela con «/» en un texto: la prueba no ejerce nada")


class M02DeExtremoAExtremo(unittest.TestCase):
    """M02 completo sobre cuatro secciones sintéticas y una pasarela: mismos bytes en dos directorios distintos."""

    # A-B y C-D se tocan (1.000 m de borde); entre B y C hay 1.000 m de hueco: dos componentes que la pasarela B-C une.
    CELDAS = {"A": (0, 1000), "B": (1000, 2000), "C": (3000, 4000), "D": (4000, 5000)}

    def _ejecutar(self, base: Path) -> bytes:
        (base / "datos").mkdir(parents=True)
        filas = [{"CUSEC_KEY": uid, "CPRO": "01", "CUMUN": "01001", "geometry": box(x0, 0, x1, 1000)} for uid, (x0, x1) in self.CELDAS.items()]
        gpd.GeoDataFrame(filas, crs="EPSG:25830").to_file(base / "datos" / "secciones.geojson", driver="GeoJSON")
        contrato = {
            "meta": {"run_name": "sintetico", "year": 2025},
            "validation": {"province_field": "CPRO", "municipality_field": "CUMUN"},
            "modulos": {
                "modulo_02_construir_adyacencias": {
                    "in_geojson": "datos/secciones.geojson",
                    "id_field": "CUSEC_KEY",
                    "out_edges_jsonl": "salida/m02_adyacencias.jsonl",
                    "min_shared_border_m": 1.0,
                    "predicate": "contact",
                    "working_crs": "EPSG:25830",
                    "topology_bridges": [{
                        "u": "B", "v": "C", "admin_scope": "province:01", "edge_type": "maritime_group",
                        "reason": "hueco sintético entre B y C", "source": TEXTO_LIBRE,
                    }],
                },
            },
        }
        (base / "contrato.yaml").write_text(yaml.safe_dump(contrato, allow_unicode=True), encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(M02_PATH), "--params", str(base / "contrato.yaml")],
            cwd=str(base), capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout[-800:] + proc.stderr[-800:])
        self.assertIn("edges=3 geometric=2 bridges=1", proc.stdout)
        return (base / "salida" / "m02_adyacencias.jsonl").read_bytes()

    def test_el_jsonl_no_depende_del_directorio_y_conserva_el_source_declarado(self):
        with tempfile.TemporaryDirectory() as tmp:
            uno = self._ejecutar(Path(tmp) / "a")
            dos = self._ejecutar(Path(tmp) / "un_directorio_con_otro_nombre_y_mas_largo" / "b")
        self.assertEqual(hashlib.sha256(uno).hexdigest(), hashlib.sha256(dos).hexdigest())
        lineas = [json.loads(x) for x in uno.decode("utf-8").splitlines()]
        pasarelas = [x for x in lineas if x["edge_type"] == "maritime_group"]
        self.assertEqual(len(pasarelas), 1)
        self.assertEqual(pasarelas[0]["source"], TEXTO_LIBRE)
        self.assertEqual(pasarelas[0]["reason"], "hueco sintético entre B y C")
        self.assertEqual(sorted((x["u"], x["v"]) for x in lineas if x["edge_type"] == "geometric"), [("A", "B"), ("C", "D")])
        self.assertNotIn("/tmp", uno.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
