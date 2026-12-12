# PROYECTO: Diputado de Distrito · VERSIÓN: 1.1.0 · FECHA: 2026-12-11 · ANTERIOR: archivo/legacy/tests/test_t666b_entradas_v1.0.0_20261202.py
"""T-666b (Deslinde 1.5, D-266 punto 1): entradas de la formación con código. Un caso sintético por código, con
control positivo (entrada sana: sin código y sin cambios) y negativo (el defecto para con su código, nunca se rellena).

- ENTRADA_POBLACION_FALTA: sección sin nodo; nodo sin `pop`; población NaN, negativa o no entera.
- ENTRADA_SIN_GEOMETRIA: nodo sin sección; geometría vacía.
- ENTRADA_MUNICIPIO_NO_CONEXO: municipio en dos trozos; el enlace declarado lo repara.
- ENTRADA_CODIGO_CAMBIADO: fila 1:1 de la tabla con sha256 → renombra; sin fila, sha256 distinto, destino sin
  geometría o choque → para.
- ENTRADA_HUECO: bosque mínimo de huecos ≤ tolerancia; un ámbito conexo no recibe aristas; normalizar_huecos une
  solo la provincia partida y dentro de la tolerancia; la tolerancia única sigue sin activar (T-666c).
- Adaptador M04: validar_entradas para con «M04 ENTRADA_…» y deja pasar lo sano.
"""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motor/paquetes" / "deslinde" / "src"))

from deslinde import entradas as E  # noqa: E402

try:
    import geopandas as gpd  # noqa: F401
    from shapely.geometry import Polygon
    HAY_GEO = True
except ImportError:
    HAY_GEO = False


def _sano():
    secs = [E.SeccionEntrada("0100101001", "01001", True), E.SeccionEntrada("0100101002", "01001", True),
            E.SeccionEntrada("0100201001", "01002", True)]
    nodos = {"0100101001": 10, "0100101002": 12, "0100201001": 7}
    aristas = [("0100101001", "0100101002"), ("0100101002", "0100201001")]
    return secs, nodos, aristas


class Validar(unittest.TestCase):
    def test_sano_sin_codigo(self):
        inf = E.validar(*_sano())
        self.assertEqual(inf["codigos"], [])
        self.assertEqual((inf["secciones"], inf["municipios"]), (3, 2))

    def _codigo(self, secs, nodos, aristas):
        with self.assertRaises(E.ErrorEntrada) as cm:
            E.validar(secs, nodos, aristas)
        return cm.exception

    def test_poblacion_falta(self):
        secs, nodos, aristas = _sano()
        for malo in (None, float("nan"), -1, 3.5, True):
            n = dict(nodos, **{"0100101002": malo})
            exc = self._codigo(secs, n, aristas)
            self.assertEqual(exc.codigo, E.POBLACION_FALTA, malo)
            self.assertIn("0100101002", exc.ejemplos)
        n = dict(nodos)
        del n["0100201001"]  # sección sin nodo: hoy se descartaba en silencio
        self.assertEqual(self._codigo(secs, n, aristas).codigo, E.POBLACION_FALTA)
        self.assertEqual(E.validar(secs, dict(nodos, **{"0100101002": 0.0}), aristas)["codigos"], [])  # cero explícito

    def test_sin_geometria(self):
        secs, nodos, aristas = _sano()
        exc = self._codigo(secs, dict(nodos, **{"0100301001": 5}), aristas)
        self.assertEqual((exc.codigo, exc.ejemplos), (E.SIN_GEOMETRIA, ["0100301001"]))
        secs2 = secs[:2] + [E.SeccionEntrada("0100201001", "01002", False)]
        self.assertEqual(self._codigo(secs2, nodos, aristas).codigo, E.SIN_GEOMETRIA)

    def test_municipio_no_conexo_y_enlace_declarado(self):
        secs, nodos, _ = _sano()
        # 01001 en dos trozos: cada uno solo toca 01002
        aristas = [("0100101001", "0100201001"), ("0100101002", "0100201001")]
        exc = self._codigo(secs, nodos, aristas)
        self.assertEqual(exc.codigo, E.MUNICIPIO_NO_CONEXO)
        self.assertEqual(exc.ejemplos, ["01001:[1, 1]"])
        # el enlace declarado (P30) llega al grafo como una arista más y lo repara
        self.assertEqual(E.validar(secs, nodos, aristas + [("0100101001", "0100101002")])["codigos"], [])

    def test_orden_de_codigos(self):
        secs, nodos, _ = _sano()
        n = dict(nodos, **{"0100101001": None, "0100301001": 3})
        self.assertEqual(self._codigo(secs, n, []).codigo, E.POBLACION_FALTA)


class Codigos(unittest.TestCase):
    def _tabla(self, td, filas, sha=None, fuentes=True):
        csvp = Path(td) / "eq.csv"
        csvp.write_text("origen,destino,tipo\n" + "".join(f"{a},{b},{t}\n" for a, b, t in filas), encoding="utf-8")
        real = hashlib.sha256(csvp.read_bytes()).hexdigest()
        meta = {"csv": {"ruta": "eq.csv", "sha256": sha or real}}
        if fuentes:
            meta["fuentes"] = {"seccionado": {"url": "https://www.ine.es/x.zip", "sha256": "0" * 64}}
        (Path(td) / "eq.json").write_text(json.dumps(meta), encoding="utf-8")
        return E.cargar_tabla_equivalencias("eq.json", td, columna_origen="origen", columna_destino="destino")

    def test_sin_huerfanas_no_cambia(self):
        self.assertEqual(E.reconciliar_codigos(["a", "b"], ["a", "b", "c"], None), {})

    def test_renombra_con_fila_1a1(self):
        with tempfile.TemporaryDirectory() as td:
            t = self._tabla(td, [("0100109001", "0100109009", "1:1"), ("0100109002", "0100109008", "contenida")])
            self.assertEqual(t.uno_a_uno, (("0100109001", "0100109009"),))
            m = E.reconciliar_codigos(["0100101001", "0100109001"], ["0100101001", "0100109009"], t)
            self.assertEqual(m, {"0100109001": "0100109009"})

    def test_para_sin_fila_o_con_tabla_alterada(self):
        with tempfile.TemporaryDirectory() as td:
            t = self._tabla(td, [("0100109002", "0100109008", "contenida")])
            with self.assertRaises(E.ErrorEntrada) as cm:
                E.reconciliar_codigos(["0100109002"], ["0100109008"], t)
            self.assertEqual(cm.exception.codigo, E.CODIGO_CAMBIADO)
            with self.assertRaises(E.ErrorEntrada):
                E.reconciliar_codigos(["0100109002"], ["0100109008"], None)
            with self.assertRaisesRegex(E.ErrorEntrada, "sha256"):
                self._tabla(td, [("a", "b", "1:1")], sha="f" * 64)
            with self.assertRaisesRegex(E.ErrorEntrada, "fuentes"):
                self._tabla(td, [("a", "b", "1:1")], fuentes=False)

    def test_para_si_destino_sin_geometria_o_choque(self):
        with tempfile.TemporaryDirectory() as td:
            t = self._tabla(td, [("x1", "y1", "1:1"), ("x2", "y2", "1:1")])
            with self.assertRaisesRegex(E.ErrorEntrada, "sin geometría"):
                E.reconciliar_codigos(["x1"], ["z"], t)
            with self.assertRaisesRegex(E.ErrorEntrada, "dos poblaciones"):
                E.reconciliar_codigos(["x2", "y2"], ["y2"], t)  # y2 ya tiene población


class Hueco(unittest.TestCase):
    def test_conexo_no_recibe_aristas(self):
        self.assertEqual(E.enlaces_hueco([["a", "b", "c"]], [("a", "c", 10.0)], 1000), [])

    def test_bosque_minimo_deterministico(self):
        comps = [["a1", "a2"], ["b1"], ["c1"]]
        cand = [("b1", "a2", 758.0), ("a1", "b1", 900.0), ("c1", "a1", 622.0), ("c1", "b1", 1500.0)]
        out = E.enlaces_hueco(comps, list(reversed(cand)), 1000)
        self.assertEqual([(e["u"], e["v"]) for e in out], [("a1", "c1"), ("a2", "b1")])
        self.assertTrue(all(e["edge_type"] == "cartographic_gap" for e in out))
        self.assertEqual(out, E.enlaces_hueco(comps, cand, 1000))

    def test_sobre_la_tolerancia_queda_partido(self):
        self.assertEqual(E.enlaces_hueco([["a"], ["b"]], [("a", "b", 1001.0)], 1000), [])
        with self.assertRaises(ValueError):
            E.enlaces_hueco([["a"]], [], 0)


@unittest.skipUnless(HAY_GEO, "sin geopandas")
class NormalizarHuecos(unittest.TestCase):
    """entradas.normalizar_huecos sobre geometría sintética en metros (la llamada desde M02 va en T-666c)."""

    def _geo(self):
        cuadro = lambda x0, x1: Polygon([(x0, 0), (x1, 0), (x1, 100), (x0, 100)])
        # A y B se tocan; C está a 758 m de B; D, a 1.500 m de C (otra provincia, sola)
        geoms = {"0900101001": cuadro(0, 100), "0900101002": cuadro(100, 200), "0900201001": cuadro(958, 1058),
                 "3400101001": cuadro(2558, 2658)}
        prov = {i: i[:2] for i in geoms}
        return geoms, prov

    def test_une_solo_lo_partido_y_dentro_de_la_tolerancia(self):
        geoms, prov = self._geo()
        out = E.normalizar_huecos(geoms, prov, [("0900101001", "0900101002")], 1000)
        self.assertEqual([(e["u"], e["v"], e["gap_m"], e["admin_scope"]) for e in out],
                         [("0900101002", "0900201001", 758.0, "province:09")])
        self.assertEqual(E.normalizar_huecos(geoms, prov, [("0900101001", "0900101002")], 700), [])
        conexo = [("0900101001", "0900101002"), ("0900101002", "0900201001")]
        self.assertEqual(E.normalizar_huecos(geoms, prov, conexo, 1000), [])

    def test_sin_activar_hoy(self):
        # la tolerancia única está sin activar hasta medirla en las 52 y las 19 (criterio del planificador, T-666c)
        self.assertIsNone(E.TOLERANCIA_HUECO_M)


@unittest.skipUnless(HAY_GEO, "sin geopandas")
class AdaptadorM04(unittest.TestCase):
    def _cfg(self, td, nodos, aristas, geoms):
        import geopandas as gpd
        from ddd_core import m04_formacion_global as G
        geo = gpd.GeoDataFrame({"CUSEC": [i for i, _, _ in geoms], "CUMUN": [m for _, m, _ in geoms]},
                               geometry=[g for _, _, g in geoms], crs="EPSG:25830")
        grafo = {"nodes": [{"id": i, "pop": p} for i, p in nodos.items()],
                 "edges": [{"u": u, "v": v} for u, v in aristas]}
        gp = Path(td) / "g.json"
        gp.write_text(json.dumps(grafo), encoding="utf-8")
        cfg = {"modulos": {"modulo_04_generar_semillas": {
            "in_graph_json": str(gp), "in_geojson": "x", "id_field": "CUSEC", "municipality_field": "CUMUN"}}}
        return G, cfg, (lambda _ruta: geo)

    def test_sano_y_defecto(self):
        cuadro = lambda x: Polygon([(x, 0), (x + 1, 0), (x + 1, 1), (x, 1)])
        geoms = [("0100101001", "01001", cuadro(0)), ("0100101002", "01001", cuadro(1)),
                 ("0100201001", "01002", cuadro(2))]
        nodos = {"0100101001": 10, "0100101002": 12, "0100201001": 7}
        with tempfile.TemporaryDirectory() as td:
            G, cfg, lg = self._cfg(td, nodos, [("0100101001", "0100101002"), ("0100101002", "0100201001")], geoms)
            self.assertEqual(G.validar_entradas(cfg, lg)["codigos"], [])
            G, cfg, lg = self._cfg(td, dict(nodos, **{"0100101002": None}), [], geoms)
            with self.assertRaisesRegex(SystemExit, "^M04 ENTRADA_POBLACION_FALTA"):
                G.validar_entradas(cfg, lg)
            G, cfg, lg = self._cfg(td, nodos, [("0100101001", "0100201001"), ("0100101002", "0100201001")], geoms)
            with self.assertRaisesRegex(SystemExit, "^M04 ENTRADA_MUNICIPIO_NO_CONEXO"):
                G.validar_entradas(cfg, lg)

    def test_municipio_acreditado_no_conexo_pasa_solo_con_los_componentes_declarados(self):
        """T-784: la acreditación T-405 (Alicante 2011-11, [248, 1]) evita ENTRADA_MUNICIPIO_NO_CONEXO si coincide exactamente."""
        cuadro = lambda x: Polygon([(x, 0), (x + 1, 0), (x + 1, 1), (x, 1)])
        geoms = [("0100101001", "01001", cuadro(0)), ("0100101002", "01001", cuadro(1)),
                 ("0100101003", "01001", cuadro(5)), ("0100201001", "01002", cuadro(6))]
        nodos = {i: 5 for i, _, _ in geoms}
        aristas = [("0100101001", "0100101002"), ("0100101003", "0100201001")]  # 01001 en dos trozos; el 3.º enlaza con 01002
        decl = lambda comps: {"validation": {"topology_accreditation": {"administrative_components": [
            {"admin_scope": "municipality:01001", "components": comps}]}}}
        with tempfile.TemporaryDirectory() as td:
            G, cfg, lg = self._cfg(td, nodos, aristas, geoms)
            with self.assertRaisesRegex(SystemExit, "^M04 ENTRADA_MUNICIPIO_NO_CONEXO"):
                G.validar_entradas(cfg, lg)  # sin acreditación, como antes
            cfg.update(decl([["0100101001", "0100101002"], ["0100101003"]]))
            self.assertEqual(G.validar_entradas(cfg, lg)["codigos"], [])
            cfg.update(decl([["0100101001"], ["0100101002", "0100101003"]]))  # otros componentes: para
            with self.assertRaisesRegex(SystemExit, "^M04 ENTRADA_MUNICIPIO_NO_CONEXO"):
                G.validar_entradas(cfg, lg)

    def test_composicion_certificada_sin_geometria_pasa_con_aviso(self):
        # ruta de test_m04_default_certified_regression: tabla sin tipo geográfico ni columna de geometría
        import contextlib
        import io

        import pandas as pd
        from ddd_core import m04_formacion_global as G
        nodos = {"0100101001": 10, "0100101002": 12, "0100201001": 7}
        tabla = pd.DataFrame({"CUSEC": list(nodos), "CUMUN": ["01001", "01001", "01002"]})
        with tempfile.TemporaryDirectory() as td:
            _, cfg, _ = self._cfg(td, nodos, [("0100101001", "0100101002"), ("0100101002", "0100201001")], [])
            salida = io.StringIO()
            with contextlib.redirect_stdout(salida):
                self.assertEqual(G.validar_entradas(cfg, lambda _ruta: tabla)["codigos"], [])
            self.assertIn("no se comprueba ENTRADA_SIN_GEOMETRIA", salida.getvalue())
            # en esa ruta, ids, población y municipios se siguen comprobando
            _, cfg, _ = self._cfg(td, dict(nodos, **{"0100101002": None}), [], [])
            with self.assertRaisesRegex(SystemExit, "^M04 ENTRADA_POBLACION_FALTA"):
                G.validar_entradas(cfg, lambda _ruta: tabla)

    def test_m01_sin_columna_de_geometria_para(self):
        import geopandas as gpd
        from ddd_core import m04_formacion_global as G
        nodos = {"0100101001": 10, "0100201001": 7}
        m01 = gpd.GeoDataFrame({"CUSEC": list(nodos), "CUMUN": ["01001", "01002"]})  # geográfica, sin geometría
        with tempfile.TemporaryDirectory() as td:
            _, cfg, _ = self._cfg(td, nodos, [("0100101001", "0100201001")], [])
            with self.assertRaisesRegex(SystemExit, "^M04 ENTRADA_SIN_GEOMETRIA"):
                G.validar_entradas(cfg, lambda _ruta: m01)


if __name__ == "__main__":
    unittest.main()
