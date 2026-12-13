#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba de las épocas del histórico autonómico
VERSIÓN: 1.1.0 · FECHA: 2026-12-12 · ESTADO: candidato
CAMBIOS: 1.1.0: aut03 y aut08 aproximadas por municipio.
ANTERIOR: archivo/legacy/tests/test_epocas_autonomicas_v1.0.0_20261212.py
FUNCIÓN: valores escritos a mano (calendario del Observatorio); el CSV versionado debe estar al día.
"""
import csv
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import epocas_autonomicas as ea  # noqa: E402


def fila(epoca, c):
    with ea.SALIDA.open(encoding="utf-8") as fh:
        return next(r for r in csv.DictReader(fh) if r["epoca"] == epoca and r["comunidad"] == c)


class Epocas(unittest.TestCase):
    def test_csv_al_dia(self):
        self.assertEqual(ea.SALIDA.read_text(encoding="utf-8"), ea.texto(ea.construir()))

    def test_cinco_epocas_19_comunidades(self):
        self.assertEqual([e for e, _ in ea.epocas()], ["2011-11", "2015-12", "2016-06", "2019-04", "2019-11"])
        self.assertEqual(len(ea.construir()), 5 * 19)

    def test_eleccion_vigente(self):
        self.assertEqual(fila("2019-11", "aut07")["eleccion"], "2019-05")
        self.assertEqual(fila("2016-06", "aut12")["eleccion"], "2012-10")   # Galicia: la de 2016-09 aún no
        self.assertEqual(fila("2019-04", "aut01")["eleccion"], "2018-12")

    def test_coincidencia_de_mes(self):
        self.assertEqual(fila("2019-04", "aut10")["coincide_mes"], "si")
        self.assertEqual(fila("2019-04", "aut07")["coincide_mes"], "no")

    def test_d113_sin_datos_por_seccion(self):
        for c in ("aut06", "aut11"):
            r = fila("2019-11", c)
            self.assertEqual(r["aplicable"], "no")
            self.assertIn("D-113", r["motivo"])

    def test_asturias_y_clm_aproximadas(self):
        self.assertEqual(fila("2019-11", "aut03")["aplicable"], "aproximado")
        self.assertEqual(fila("2019-11", "aut08")["aplicable"], "si")           # 2019: por mesa
        self.assertEqual(fila("2015-12", "aut08")["aplicable"], "no")           # municipal incompleta

    def test_previa_y_ceuta(self):
        self.assertEqual(fila("2011-11", "aut12")["aplicable"], "no")      # 2009-03, previa a 2011
        self.assertEqual(fila("2019-11", "aut18")["eleccion"], "")         # Ceuta: solo 2023


if __name__ == "__main__":
    unittest.main()
