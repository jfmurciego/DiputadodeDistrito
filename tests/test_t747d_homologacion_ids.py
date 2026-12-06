#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-747d: la tabla de homologación de siglas se busca con el id nuevo (`aut07`) aunque sus filas lleven el nombre viejo (`castilla_y_leon`).

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-06 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)

Causa (P77 47662933638): `homologacion()` indexaba por el texto de la columna `comunidad` (nombres de T-121) y `procesar` busca con `aut07`: ninguna sigla casaba, toda elección salía
«sin homologar» y la P77 paraba. Los valores esperados son literales de las reglas de T-121 (`reglas_autonomicas.json`) y de las siglas de cada fuente, no calculados con el código bajo prueba.
"""
import csv
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "herramientas"))
sys.path.insert(0, str(ROOT))
import reagregacion_autonomicas as ra  # noqa: E402

TABLA = ROOT / "datos/homologacion_siglas/homologacion_siglas_autonomicas.csv"
# Siglas de Aragón 2026 (Observatorio, sekzioa/02-202602): las 15 que ha de tener la tabla (T-747d)
ARAGON_2026 = {"CHA", "COALICIÓN ARAGONESA", "EB", "ENTRE TODOS BAJO / BAIX CINCA", "EXISTE", "IU-SUMAR", "PACMA", "PAR", "PCTE", "PODEMOS-AV", "PP", "PSOE", "PUM+J", "SALF", "VOX"}


class IdsDeLaTabla(unittest.TestCase):
    def setUp(self):
        self.hom = ra.homologacion()

    def test_se_busca_con_el_id_nuevo_aunque_la_fila_lleve_el_nombre_viejo(self):
        self.assertEqual(self.hom[("aut07", "202603", "PP")], "PP")  # fila `castilla_y_leon`
        self.assertEqual(self.hom[("aut07", "202603", "IU-MS-VQ")], "IU")
        self.assertEqual(self.hom[("aut12", "202402", "PSdeG-PSOE")], "PSOE")  # fila `galicia`
        self.assertEqual(self.hom[("aut12", "202402", "SUMAR GALICIA")], "Podemos–Sumar")
        self.assertEqual(self.hom[("aut02", "202602", "PODEMOS-AV")], "Podemos–Sumar")  # fila nueva de T-747d

    def test_ninguna_clave_conserva_el_nombre_viejo_y_no_se_pierde_ninguna_fila(self):
        self.assertTrue(all(c.startswith("aut") for c, _, _ in self.hom), sorted({c for c, _, _ in self.hom if not c.startswith("aut")}))
        filas = list(csv.DictReader(TABLA.open(encoding="utf-8", newline="")))
        self.assertEqual(len(self.hom), len(filas))  # dos filas que normalizasen a la misma clave perderían una

    def test_aragon_2026_tiene_todas_sus_siglas(self):
        siglas = {s for (c, e, s) in self.hom if (c, e) == ("aut02", "202602")}
        self.assertEqual(siglas, ARAGON_2026)

    def test_ganador_h_no_marca_sin_homologar_las_siglas_de_la_tabla_y_si_las_que_faltan(self):
        sin = set()
        ra.ganador_h({"PP": 10, "PSOE": 8, "IU-SUMAR": 2}, self.hom, "aut02", "202602", sin)
        self.assertEqual(sin, set())
        ra.ganador_h({"PP": 10, "SIGLA-QUE-NO-EXISTE": 3}, self.hom, "aut02", "202602", sin)  # control negativo
        self.assertEqual(sin, {("aut02", "202602", "SIGLA-QUE-NO-EXISTE")})

    def test_un_id_desconocido_se_conserva_sin_romper(self):
        self.assertEqual(ra._id_nuevo("comunidad_inventada"), "comunidad_inventada")
        self.assertEqual(ra._id_nuevo("aut07"), "aut07")
        self.assertEqual(ra._id_nuevo("castilla_y_leon"), "aut07")


if __name__ == "__main__":
    unittest.main()
