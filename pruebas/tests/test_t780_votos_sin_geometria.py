# -*- coding: utf-8 -*-
"""T-780: medición de los votos en secciones sin geometría en el seccionado del año (nac12, 2019-11: 1205002001).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-09 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: T-780. Sin red ni ZIP: geometrías sintéticas y el literal del espejo del Observatorio
  (data/201911/sekzioa/12.json, «1205002001»: [723, 532, 523, …] = 523 votos a candidaturas; son los 523 perdidos del run 48195105330).
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import contrato_historico_epoca as che  # noqa: E402
from shapely.geometry import box  # noqa: E402

SECCION = "1205002001"
VOTOS_ESPEJO = 523  # literal del espejo, no calculado


def _seccionado_2020():
    """Dos secciones del año (A a la izquierda, B a la derecha); la 1205002001 no está."""
    return {"1205001001": box(0, 0, 10, 10), "1205001002": box(10, 0, 20, 10)}


def _votos():
    return {"1205001001": 400, "1205001002": 300, SECCION: VOTOS_ESPEJO, "4600000001": 50}


class VotosSinGeometria(unittest.TestCase):
    def test_1205002001_toma_la_geometria_del_donante_mas_cercano(self):
        donante_2019 = {SECCION: box(12, 2, 14, 4), "1205001001": box(0, 0, 10, 10)}  # cae dentro de B
        r = che.votos_sin_geometria(_votos(), _seccionado_2020(), [(2019, lambda: donante_2019)], "12")
        self.assertEqual(r["votos_sin_geometria"], VOTOS_ESPEJO)
        self.assertEqual(len(r["secciones"]), 1)  # la de otra provincia (46) no cuenta
        f = r["secciones"][0]
        self.assertEqual((f["seccion"], f["votos"], f["destino"], f["donante_anio"], f["sucesora"]),
                         (SECCION, VOTOS_ESPEJO, "asignada", 2019, "1205001002"))
        self.assertEqual(r["votos_sin_donante_ni_sucesora"], 0)

    def test_control_negativo_sin_donante_sigue_siendo_perdida_declarada(self):
        r = che.votos_sin_geometria(_votos(), _seccionado_2020(), [(2019, lambda: {}), (2021, lambda: {})], "12")
        f = r["secciones"][0]
        self.assertEqual((f["destino"], f["donante_anio"], f["sucesora"]), ("excluida", None, None))
        self.assertEqual(r["votos_sin_donante_ni_sucesora"], VOTOS_ESPEJO)

    def test_mutacion_la_geometria_del_donante_decide_la_sucesora(self):
        """Si la geometría del donante cae en A en vez de B, la sucesora cambia: el resultado sale de la geometría, no de una constante."""
        donante = {SECCION: box(2, 2, 4, 4)}
        f = che.votos_sin_geometria(_votos(), _seccionado_2020(), [(2019, lambda: donante)], "12")["secciones"][0]
        self.assertEqual(f["sucesora"], "1205001001")
        self.assertNotEqual(f["sucesora"], "1205001002")

    def test_donante_mas_cercano_primero(self):
        """La primera lista que tiene la sección da la geometría (los donantes llegan ordenados por cercanía)."""
        cerca, lejos = {SECCION: box(12, 2, 14, 4)}, {SECCION: box(2, 2, 4, 4)}
        f = che.votos_sin_geometria(_votos(), _seccionado_2020(), [(2019, lambda: cerca), (2016, lambda: lejos)], "12")["secciones"][0]
        self.assertEqual((f["donante_anio"], f["sucesora"]), (2019, "1205001002"))

    def test_seccion_en_el_seccionado_no_se_mide(self):
        geo = {**_seccionado_2020(), SECCION: box(15, 2, 16, 3)}
        r = che.votos_sin_geometria(_votos(), geo, [], "12")
        self.assertEqual((r["votos_sin_geometria"], r["secciones"]), (0, []))


if __name__ == "__main__":
    unittest.main()
