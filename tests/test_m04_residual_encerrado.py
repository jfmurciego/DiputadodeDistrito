"""
PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
FECHA: 2026-12-02
FUNCIÓN: pruebas del reintento con pasarela abierta del motor M04 7.6.9 (residual encerrado y unidad abierta
  infactible).
CAMBIOS: fichero nuevo.
MOTIVO: Madrid 2025, run 46834486074, job 143337962518 (P24): «componente abierto sin cardinalidad factible
  provincia 28: {'units': 1, 'pop': 75363, 'kmin': 1, 'kmax': 0, 'ids': ['28:28074:R']}». El residual de Leganés
  quedaba entre su núcleo, el de Alcorcón y uno de Madrid; y Pozuelo (89.474) entre núcleos de Madrid, con
  Boadilla (66.319) y Majadahonda (73.662) como únicos vecinos abiertos (ambas sumas sobre el techo).
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import geopandas as gpd
from shapely.geometry import box

from ddd_core import m04_seed_engine as canonical

MENSAJE_RUN = ("M04: componente abierto sin cardinalidad factible provincia 28: "
               "{'units': 1, 'pop': 75363, 'kmin': 1, 'kmax': 0, 'ids': ['28:28074:R']}")


def _adj(edges):
    out = {}
    for a, b in edges:
        out.setdefault(a, set()).add(b)
        out.setdefault(b, set()).add(a)
    return out


class MensajeDeEncierro(unittest.TestCase):
    def test_mensaje_del_run_da_leganes(self):
        self.assertEqual(canonical._enclosed_residual_municipalities(MENSAJE_RUN), {"28:28074"})

    def test_sin_residual_o_otro_error_no_reintenta(self):
        sin_r = MENSAJE_RUN.replace("28:28074:R", "28:28115:M")
        self.assertEqual(canonical._enclosed_residual_municipalities(sin_r), set())
        self.assertEqual(canonical._enclosed_residual_municipalities("M04: municipio 28/28074 no conexo en M03"), set())
        self.assertEqual(canonical._enclosed_residual_municipalities(None), set())

    def test_grupo_administrativo_conserva_la_clave(self):
        msg = MENSAJE_RUN.replace("28:28074:R", "07:07040|07011:R")
        self.assertEqual(canonical._enclosed_residual_municipalities(msg), {"07:07040|07011"})


class PasarelaAbierta(unittest.TestCase):
    # Municipio dividido a1-a2-a3 (cadena). a1 linda con un núcleo cerrado c1; a3 con la zona abierta o1-o2
    # (más poblada) y a2 con una isla abierta pequeña s1 rodeada de núcleos.
    ADJ = _adj([("a1", "a2"), ("a2", "a3"), ("a1", "c1"), ("a3", "o1"), ("a3", "o2"), ("o1", "o2"),
                ("a2", "s1"), ("s1", "c1")])
    POP = {"a1": 10, "a2": 10, "a3": 10, "c1": 100, "o1": 50, "o2": 50, "s1": 5}

    def test_candidatas_lindan_con_la_zona_abierta_mayor(self):
        provincia = set(self.POP)
        got = canonical._open_gateway_candidates({"a1", "a2", "a3"}, provincia, {"c1"}, self.ADJ, self.POP, set())
        self.assertEqual(got, ["a3"])

    def test_sin_zona_abierta_no_hay_candidatas(self):
        got = canonical._open_gateway_candidates({"a1", "a2", "a3"}, {"a1", "a2", "a3", "c1"}, {"c1"},
                                                 self.ADJ, self.POP, set())
        self.assertEqual(got, [])

    def test_hacia_una_zona_ordena_por_contactos_e_id(self):
        adj = _adj([("a1", "z1"), ("a2", "z1"), ("a2", "z2"), ("a3", "x")])
        self.assertEqual(canonical._gateways_towards({"a1", "a2", "a3"}, {"z1", "z2"}, adj), ["a2", "a1"])


class UnidadAbiertaInfactible(unittest.TestCase):
    """Pozuelo en miniatura: K=3, media 100, suelo 85, techo 115."""

    def _escribir(self, td, unidades, aristas):
        rows = []
        for i, (sid, uid, pop, cerrada) in enumerate(unidades):
            rows.append({"CUSEC": sid, "ddd_unit_id": uid, "ddd_closed_urban": cerrada, "POP": pop,
                         "geometry": box(i, 0, i + 1, 1)})
        out = Path(td) / "m04.geojson"
        gpd.GeoDataFrame(rows, geometry="geometry", crs="EPSG:4326").to_file(out, driver="GeoJSON")
        graph = Path(td) / "grafo.json"
        graph.write_text(json.dumps({"nodes": [{"id": s, "pop": p} for s, _u, p, _c in unidades],
                                     "edges": [{"u": a, "v": b} for a, b in aristas]}), encoding="utf-8")
        step = {"out_geojson": str(out), "in_graph_json": str(graph), "id_field": "CUSEC", "k_districts": 3}
        cfg = {"validation": {"population_floor_ratio": 0.85, "population_cap_ratio": 1.15,
                              "target_tolerance_ratio": 0.15}}
        return cfg, step

    def test_encerrada_por_nucleos_se_atribuye_al_municipio_de_los_nucleos(self):
        unidades = [("m1", "28:28079:U1", 100, True), ("m2", "28:28079:R", 40, False),
                    ("p1", "28:28115:M", 70, False), ("b1", "28:28022:M", 50, False),
                    ("j1", "28:28080:M", 40, False)]
        # Pozuelo (70) linda con el núcleo de Madrid (100) y con Boadilla (50): 120 > 115 en ambos casos.
        aristas = [("p1", "m1"), ("p1", "b1"), ("m1", "m2"), ("b1", "j1"), ("m2", "j1")]
        with tempfile.TemporaryDirectory() as td:
            cfg, step = self._escribir(td, unidades, aristas)
            self.assertEqual(canonical._infeasible_open_units(cfg, step), {"28:28079": {"p1"}})

    def test_con_un_vecino_que_cabe_no_reintenta(self):
        unidades = [("m1", "28:28079:U1", 100, True), ("m2", "28:28079:R", 40, False),
                    ("p1", "28:28115:M", 70, False), ("b1", "28:28022:M", 44, False),
                    ("j1", "28:28080:M", 46, False)]
        aristas = [("p1", "m1"), ("p1", "b1"), ("m1", "m2"), ("b1", "j1"), ("m2", "j1")]
        with tempfile.TemporaryDirectory() as td:
            cfg, step = self._escribir(td, unidades, aristas)
            self.assertEqual(canonical._infeasible_open_units(cfg, step), {})

    def test_particion_exenta_de_suelo_no_reintenta(self):
        unidades = [("m1", "28:28079:U1", 100, True), ("p1", "28:28115:M", 70, False),
                    ("b1", "28:28022:M", 130, False)]
        aristas = [("p1", "m1"), ("p1", "b1")]
        with tempfile.TemporaryDirectory() as td:
            cfg, step = self._escribir(td, unidades, aristas)
            self.assertTrue(canonical._infeasible_open_units(cfg, step))
            cfg["validation"]["population_floor_exempt_partitions"] = ["28"]
            self.assertEqual(canonical._infeasible_open_units(cfg, step), {})


class DosRestosD261(unittest.TestCase):
    """Pozuelo en miniatura: el resto de Madrid sirve al este; un núcleo del oeste pasa a segundo resto."""

    def test_capital_grande_por_distritos_completos(self):
        w = {"a": 50, "b": 50}
        self.assertTrue(canonical._is_large_capital({"a", "b"}, w, 10, 10))
        self.assertFalse(canonical._is_large_capital({"a", "b"}, w, 10.1, 10))
        self.assertFalse(canonical._is_large_capital({"a", "b"}, w, 10, None))

    def test_nucleo_que_linda_con_la_unidad_pasa_a_segundo_resto(self):
        adj = _adj([("r1", "este"), ("u1", "u2"), ("u2", "p1"), ("u1", "r1"), ("u3", "p1"), ("u3", "u2")])
        result = ([{"u1"}, {"u2"}, {"u3"}], {"r1"}, "global_q_partition", set())
        closed, residuals, mode, _ = canonical._second_residual_partition(result, {"p1"}, adj)
        self.assertEqual(residuals, [{"r1"}, {"u2"}])  # u2 y u3 lindan una vez; gana el de menor id
        self.assertEqual(closed, [{"u1"}, {"u3"}])
        self.assertIn("second_residual_d261", mode)

    def test_si_el_resto_ya_linda_no_abre_otro(self):
        adj = _adj([("r1", "p1"), ("u1", "p1")])
        self.assertIsNone(canonical._second_residual_partition(([{"u1"}], {"r1"}, "m", set()), {"p1"}, adj))


class VersionDelMotor(unittest.TestCase):
    def test_registro_y_fachada_en_7_6_9(self):
        root = Path(__file__).resolve().parents[1]
        reg = json.loads((root / "configuracion/m04_engine.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["engine_version"], canonical.ENGINE_VERSION)
        self.assertEqual(canonical.ENGINE_VERSION, "7.6.9")
        self.assertTrue((root / reg["previous"]).is_file())
        self.assertTrue((root / "legacy/ddd_core/m04_seed_engine_v7.6.8.py").is_file())


if __name__ == "__main__":
    unittest.main()
