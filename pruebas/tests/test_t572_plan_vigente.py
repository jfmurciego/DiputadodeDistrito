"""T-572: `build_plan` del Gestor mira la fecha vigente de cada territorio, no la 2023-07-23 por defecto.

VERSIÓN: 1.1.0 · FECHA: 2026-11-30
CAMBIOS 1.1.0: T-594 (D-237), sin borrar casos: el plan con la elección de 2026 con datos parte del registro de 2023 congelado
  (`pruebas/tests/fixtures/t568_2023`) y lo pasa a 2026 sin la marca de pendiente; `PlanConRegistro2023` se comprueba sobre ese registro
  congelado (las elecciones con datos, igual que hoy); el repositorio vivo (52 con los datos oficiales pendientes) espera literales:
  52 PENDIENTE_DATOS_OFICIALES, solo los mapas y sin publicar.
ANTERIOR (1.0.1): archivo/legacy/tests/test_t572_plan_vigente_v1.0.1_20261130.py
ANTERIOR (1.0.0): archivo/legacy/tests/test_t572_plan_vigente_v1.0.0_20261130.py
Raíz temporal de T-568 (`raiz_temporal` + `a_2026`: registro y preparación en 2026-11-29, M08/M06 publicados de 2023).
Los valores esperados son literales: 52 provincias del Congreso, vigente 2026-11-29 (BOE-A-2026-20742) y 2023-07-23.
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
sys.path.insert(0, str(ROOT))
import legislatura_vigente as lv  # noqa: E402
from tests.test_t568_vigente_2026 import a_2026, raiz_2023  # noqa: E402

HOY = date(2026, 11, 30)


def plan(root: Path, inicio: str = "auto") -> dict:
    return lv.build_plan(lv.build_config(root), "nacional", [], False, {}, root=root, today=HOY, inicio=inicio)


class PlanConRegistro2026(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.TemporaryDirectory()
        cls.r = raiz_2023(Path(cls.td.name))
        a_2026(cls.r)  # filas 2026 sin la marca de pendiente: el estado al llegar los datos oficiales
        (cls.r / lv.CONFIG).write_text(lv.dump_config(lv.build_config(cls.r)), encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.td.cleanup()

    def test_reutilizar_incorpora_la_electoral_y_no_da_nada(self):
        p = plan(self.r)
        self.assertEqual(p["count"], 52)
        self.assertEqual({t["fecha"] for t in p["territorios"]}, {"2026-11-29"})
        self.assertEqual(p["acciones"].get("nada", 0), 0)
        self.assertNotIn("PUBLICADO", {t["estado"] for t in p["territorios"]})
        nac22 = next(t for t in p["territorios"] if t["territory_id"] == "nac22")  # Huesca: M06 de 2023 localizable
        self.assertEqual(nac22["accion"], "reutilizar")  # con la 00 caducada o solo el M06: se incorpora la electoral
        self.assertEqual(p["acciones"], {"reutilizar": 52})

    def test_aprovechar_fuentes_sigue_generando_desde_fuente(self):
        p = plan(self.r, "aprovechar_fuentes")
        self.assertEqual(p["acciones"], {"aprovechar_fuentes": 52})
        self.assertEqual(lv.MODES["aprovechar_fuentes"], "Generar desde fuente territorial acreditada")


class EstadoDelTerritorio(unittest.TestCase):
    def estado(self, productos: list[dict], eleccion: str) -> str:
        with tempfile.TemporaryDirectory() as td:  # sin manifiestos de 00: solo cuenta el registro del visor
            return lv.territory_state(Path(td), "nac22", {"products": productos}, HOY, eleccion)["estado"]

    def test_m08_de_2023_no_publica_la_vigente_2026(self):
        m08 = {"territory_id": "nac22", "kind": "canonical_m08", "run_id": "7"}
        self.assertEqual(self.estado([m08], "2023-07-23"), "PUBLICADO")
        self.assertEqual(self.estado([m08], "2026-11-29"), "SIN_PRODUCTO")
        self.assertEqual(self.estado([dict(m08, election_date="2026-11-29")], "2026-11-29"), "PUBLICADO")

    def test_m06_territorial_de_2023_vale_para_2026_y_otra_eleccion_no(self):
        m06 = {"territory_id": "nac22", "kind": "canonical_m06", "run_id": "7"}
        self.assertEqual(self.estado([m06], "2026-11-29"), "TERRITORIAL_CERTIFICADO")
        self.assertEqual(self.estado([dict(m06, election_date="2024-05-12")], "2026-11-29"), "SIN_PRODUCTO")


class PlanConRegistro2023(unittest.TestCase):
    """Registro de 2023 congelado (elecciones con datos): el plan no cambia respecto a main."""

    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.TemporaryDirectory()
        cls.r = raiz_2023(Path(cls.td.name))

    @classmethod
    def tearDownClass(cls):
        cls.td.cleanup()

    def test_sin_cambio_respecto_a_main(self):
        p = lv.build_plan(lv.build_config(self.r), "nacional", [], False, {}, root=self.r, today=HOY)
        self.assertEqual(p["acciones"], {"nada": 52})
        self.assertEqual(Counter(t["estado"] for t in p["territorios"]), {"PUBLICADO": 52})

    def test_52_nacionales_y_autonomicas_sin_cambio_respecto_a_main(self):  # T-586
        cfg = lv.build_config(self.r)
        nac = lv.build_plan(cfg, "nacional", [], False, {}, root=self.r, today=HOY)
        aut = lv.build_plan(cfg, "autonómicas", [], False, {}, root=self.r, today=HOY)
        self.assertEqual((nac["count"], nac["acciones"]), (52, {"nada": 52}))
        self.assertEqual((aut["count"], aut["acciones"]), (19, {"nada": 19}))
        self.assertEqual({t["estado"] for t in nac["territorios"] + aut["territorios"]}, {"PUBLICADO"})



class PlanConDatosOficialesPendientes(unittest.TestCase):
    """Repositorio vivo (T-594): las 52 de 2026 con los datos oficiales pendientes; las autonómicas, igual que hoy."""

    def test_52_pendientes_solo_mapas_sin_publicar(self):
        cfg = lv.load_config(ROOT)
        for publicar, forzar in ((None, False), (True, False), (True, True)):
            p = lv.build_plan(cfg, "nacional", [], forzar, {}, root=ROOT, today=HOY, publicar=publicar)
            self.assertEqual((p["count"], p["acciones"]), (52, {"solo_mapas": 52}))
            self.assertEqual(Counter(t["estado"] for t in p["territorios"]), {"PENDIENTE_DATOS_OFICIALES": 52})
            self.assertEqual({t["publicar"] for t in p["territorios"]}, {False})
        aut = lv.build_plan(cfg, "autonómicas", [], False, {}, root=ROOT, today=HOY)
        self.assertEqual((aut["count"], aut["acciones"]), (19, {"nada": 19}))
        self.assertEqual({t["estado"] for t in aut["territorios"]}, {"PUBLICADO"})


if __name__ == "__main__":
    unittest.main()
