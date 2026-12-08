#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-747g: la tabla de homologación de siglas autonómicas cubre las comunidades vigentes con votos publicados.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-08 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)

Causa: la P77 paraba con SIGLAS_SIN_HOMOLOGAR en toda comunidad sin filas (aut17, T-747f). Valores esperados: las siglas del
`<aut>_partidos.csv` publicado de cada comunidad (fuente independiente de la tabla) y las decisiones de `reglas_autonomicas.json`.
"""
import csv
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "motor/herramientas"), str(ROOT / "motor"), str(ROOT)]
import homologacion_siglas_autonomicas as hsa  # noqa: E402

TABLA = ROOT / "datos/homologacion_siglas/homologacion_siglas_autonomicas.csv"
PUB = ROOT / "datos/resultados/doble_vuelta_autonomicas"
VIGENTES = {"aut01": "202605", "aut03": "202305", "aut04": "202305", "aut05": "202305", "aut06": "202305", "aut08": "202305",
            "aut09": "202405", "aut10": "202305", "aut14": "202305", "aut15": "202305", "aut16": "202404"}


def _filas():
    return list(csv.DictReader(TABLA.open(encoding="utf-8", newline="")))


class TablaAutonomicas(unittest.TestCase):
    def test_toda_sigla_publicada_esta_en_la_tabla(self):
        filas = _filas()
        for aut, ele in VIGENTES.items():
            pub = {r["partido"] for r in csv.DictReader((PUB / aut / ele / f"{aut}_partidos.csv").open(encoding="utf-8", newline=""))}
            en_tabla = {f["sigla_fuente"] for f in filas if f["comunidad"] == aut and f["eleccion"] == ele}
            self.assertTrue(pub <= en_tabla, f"{aut}: sin homologar {sorted(pub - en_tabla)}")

    def test_decisiones_literales(self):
        got = {(f["comunidad"], f["sigla_fuente"]): (f["partido_homologado"], f["nivel_certeza"]) for f in _filas()}
        esperado = {("aut03", "C's"): ("C's", "ALTA"), ("aut08", "CS"): ("Cs", "ALTA"),
                    ("aut08", "UNIDAS PODEMOS CLM"): ("Podemos–Sumar", "MEDIA"),
                    ("aut03", "IU-MÁS PAÍS-IAS"): ("IU", "MEDIA"), ("aut14", "PP"): ("PP", "ALTA"),
                    ("aut08", "P.C.P.E."): ("PCPE", "ALTA"), ("aut01", "SALF"): ("SALF", "DECIDIDA")}
        for k, v in esperado.items():
            self.assertEqual(got.get(k), v, k)

    def test_la_tabla_pasa_comprobar(self):
        self.assertEqual(hsa.comprobar(), [])

    def test_control_negativo_sin_filas_de_la_comunidad_faltan_siglas(self):
        sin = {f["sigla_fuente"] for f in _filas() if f["comunidad"] != "aut14"}
        pub = {r["partido"] for r in csv.DictReader((PUB / "aut14/202305/aut14_partidos.csv").open(encoding="utf-8", newline=""))}
        self.assertFalse(pub <= sin)  # MC REG, MR-VE… solo existen en aut14


if __name__ == "__main__":
    unittest.main()
