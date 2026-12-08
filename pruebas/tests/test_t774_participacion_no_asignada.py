#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: participación del histórico con secciones no asignadas declaradas por M07 (T-774)
VERSIÓN: 1.0.0 · FECHA: 2026-12-08 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: run 48166640465 (histórico 2019-11): nac12/14/27/32/49/50 caían con KeyError en `participacion()` por una sección
  que M07 declara no asignada (la tabla 2020→2023 no la lista). Valores a mano: la participación total cuadra
  (asignadas + no asignadas = CSV) y una sección desconocida que M07 NO declara sigue fallando cerrado.
"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import historico_m07m08 as hm  # noqa: E402

CSV = ("section_id,censo,votantes,votos_candidaturas\n"
       "1205001001,1000,700,690\n"
       "1205001002,500,300,295\n"
       "1205002001,200,150,148\n")  # la última no está en la asignación (código 2019 que la tabla 2020 no lista)
ASIGN = {"1205001001": "2", "1205001002": "3"}


class ParticipacionNoAsignada(unittest.TestCase):
    def setUp(self):
        self.p = Path(tempfile.mkdtemp()) / "participacion.csv"
        self.p.write_text(CSV, encoding="utf-8")

    def test_declarada_se_aparta_con_censo_y_votantes(self):
        part, fuera = hm.participacion_y_fuera(self.p, ASIGN, {"1205002001"})
        self.assertEqual(fuera, {"1205002001": {"censo": 200, "votantes": 150, "votos_candidaturas": 148}})
        self.assertEqual(dict(part["2"]), {"censo": 1000, "votantes": 700, "votos_candidaturas": 690})
        self.assertEqual(sorted(part), ["2", "3"])  # fuera de los distritos

    def test_total_cuadra_con_el_csv(self):
        part, fuera = hm.participacion_y_fuera(self.p, ASIGN, {"1205002001"})
        for c, esperado in (("censo", 1700), ("votantes", 1150), ("votos_candidaturas", 1133)):
            self.assertEqual(sum(v[c] for v in part.values()) + sum(v[c] for v in fuera.values()), esperado)

    def test_no_declarada_falla_cerrado(self):  # control negativo
        for declaradas in ((), {"9999999999"}):
            with self.assertRaises(SystemExit) as cm:
                hm.participacion_y_fuera(self.p, ASIGN, declaradas)
            self.assertIn("PARTICIPACION_SECCION_NO_DECLARADA 1205002001", str(cm.exception))

    def test_participacion_estricta_sin_declaradas(self):
        with self.assertRaises(SystemExit):
            hm.participacion(self.p, ASIGN)
        self.p.write_text(CSV.rsplit("\n", 2)[0] + "\n", encoding="utf-8")
        self.assertEqual(sorted(hm.participacion(self.p, ASIGN)), ["2", "3"])

    def test_declarada_en_la_asignacion_no_se_aparta(self):  # mutación: declarar no desplaza una sección asignada
        part, fuera = hm.participacion_y_fuera(self.p, {**ASIGN, "1205002001": "3"}, {"1205002001"})
        self.assertEqual(fuera, {})
        self.assertEqual(part["3"]["censo"], 700)


if __name__ == "__main__":
    unittest.main()
