#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-747f: la tabla de homologación de siglas autonómicas trae las 10 siglas de La Rioja 2023 (aut17, 202305).

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-07 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)

Causa (P77 47776557008): la tabla no tenía ninguna fila de aut17 y `reagregar_votos_aut` paraba con SIGLAS_SIN_HOMOLOGAR. Los valores esperados son literales: las siglas de
`datos/resultados/doble_vuelta_autonomicas/aut17/202305/aut17_partidos.csv` (la fuente publicada) y las reglas de T-121 (`reglas_autonomicas.json`).
"""
import csv
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import homologacion_siglas_autonomicas as hsa  # noqa: E402

TABLA = ROOT / "datos/homologacion_siglas/homologacion_siglas_autonomicas.csv"
SIGLAS = {"Cs", "PACMA", "PLRi", "PODEMOS-I.U.", "PP", "PR+E", "PSOE", "VINEA", "VOX", "ESCAÑOS EN BLANCO"}
ESPERADO = {"PP": "PP", "PSOE": "PSOE", "VOX": "VOX", "Cs": "Cs", "PACMA": "PACMA", "VINEA": "VINEA", "PLRi": "PLRi",
            "PODEMOS-I.U.": "Podemos–Sumar", "PR+E": "PR+", "ESCAÑOS EN BLANCO": "ESCAÑOS EN BLANCO"}


def _filas(ruta=TABLA):
    return list(csv.DictReader(ruta.open(encoding="utf-8", newline="")))


class RiojaEnLaTabla(unittest.TestCase):
    def test_las_siglas_de_la_fuente_publicada_estan_todas_en_la_tabla(self):
        pub = ROOT / "datos/resultados/doble_vuelta_autonomicas/aut17/202305/aut17_partidos.csv"
        de_la_fuente = {r["partido"] for r in csv.DictReader(pub.open(encoding="utf-8", newline=""))}
        self.assertEqual(de_la_fuente, SIGLAS)
        en_tabla = {f["sigla_fuente"] for f in _filas() if f["comunidad"] == "aut17" and f["eleccion"] == "202305"}
        self.assertEqual(en_tabla, SIGLAS)

    def test_homologacion_segun_las_reglas_vigentes(self):
        got = {f["sigla_fuente"]: f["partido_homologado"] for f in _filas() if f["comunidad"] == "aut17"}
        self.assertEqual(got, ESPERADO)

    def test_la_tabla_sigue_pasando_comprobar(self):
        self.assertEqual(hsa.comprobar(), [])

    def test_control_negativo_sin_las_filas_de_aut17_faltan_las_10_siglas(self):
        sin = {f["sigla_fuente"] for f in _filas() if f["comunidad"] != "aut17" and f["eleccion"] == "202305"}
        self.assertFalse(SIGLAS <= sin)  # lo que pasaba antes: ninguna sigla de La Rioja casaba


if __name__ == "__main__":
    unittest.main()
