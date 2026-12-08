#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba del calendario de autonómicas (T-121)
VERSIÓN: 1.1.0 · FECHA: 2026-12-02 · ESTADO: candidato
CAMBIOS 1.1.0 (T-676): 19 comunidades (Ceuta y Melilla con su Asamblea 2023-05, de Interior); `fuente_sha256` de sus filas = texto del BOE ; ZIP de Interior.
CAMBIOS 1.0.1 (T-220): ids de territorio nuevos de la tabla maestra (aut01…nac52, D-61); el id viejo se lee vía ddd_core.territorio_ids.
ANTERIOR: archivo/legacy/tests/test_calendario_autonomicas_v1.0.1_20261112.py
FUNCIÓN: valores escritos a mano desde la tabla pública del Observatorio (iturriak.html); el CSV real debe estar al día.
"""
import csv
import hashlib
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import calendario_autonomicas as cal  # noqa: E402


def filas():
    with (ROOT / cal.SALIDA).open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


class Parseo(unittest.TestCase):
    def test_fila_de_tabla(self):
        h = ('<tr><th>Galiza</th><td class="data">octubre de 2012</td><td><a href="https://x/y" rel="n">Xunta</a></td>'
             '<td>por mesa</td><td>completos</td><td>la misma fuente</td></tr>')
        r = cal.parsear_iturriak(h)
        self.assertEqual(r, [{"etiqueta": "Galiza", "mes": "201210", "proveedor": "Xunta", "url": "https://x/y",
                              "granularidad": "por mesa", "completitud": "completos", "verificacion": ""}])


class CalendarioReal(unittest.TestCase):
    def meses(self, c):
        return [f["mes"] for f in filas() if f["comunidad"] == c]

    def test_al_dia(self):
        self.assertEqual(cal.main(["comprobar"]), 0)

    def test_sha256_de_las_fuentes(self):
        for f in filas():
            if f["comunidad"] in ("aut18", "aut19"):
                continue  # su huella es la del BOE y la del ZIP de Interior: test_t676_asambleas_ceuta_melilla
            h = [hashlib.sha256((ROOT / cal.FUENTE_DIR / n).read_bytes()).hexdigest() for n in ("index.json", "iturriak.html")]
            self.assertEqual(f["fuente_sha256"], " ; ".join(h))

    def test_galicia_calendario_propio(self):
        self.assertEqual(self.meses("aut12"), ["2009-03", "2012-10", "2016-09", "2020-07", "2024-02"])
        g = {f["mes"]: f for f in filas() if f["comunidad"] == "aut12"}
        self.assertEqual(g["2012-10"]["duracion_meses"], "47")
        self.assertEqual(g["2016-09"]["duracion_meses"], "46")
        self.assertEqual(g["2020-07"]["duracion_meses"], "43")
        self.assertEqual(g["2024-02"]["vigente"], "si")
        self.assertEqual(g["2024-02"]["fecha"], "2024-02-18")

    def test_castilla_y_leon_adelantos(self):
        self.assertEqual(self.meses("aut07"), ["2011-05", "2015-05", "2019-05", "2022-02", "2026-03"])

    def test_cantabria_2011_sin_datos(self):
        c = {f["mes"]: f for f in filas() if f["comunidad"] == "aut06"}
        self.assertEqual(c["2011-05"]["completitud"], "sin datos")

    def test_19_comunidades_con_ceuta_y_melilla(self):
        ids = {f["comunidad"] for f in filas()}
        self.assertEqual(len(ids), 19)
        for c in ("aut18", "aut19"):
            self.assertEqual(self.meses(c), ["2023-05"])
            self.assertEqual([f["fecha"] for f in filas() if f["comunidad"] == c], ["2023-05-28"])

    def test_una_vigente_por_comunidad_y_orden(self):
        for c in {f["comunidad"] for f in filas()}:
            fs = [f for f in filas() if f["comunidad"] == c]
            self.assertEqual(sum(f["vigente"] == "si" for f in fs), 1, c)
            self.assertEqual(fs[-1]["vigente"], "si", c)


if __name__ == "__main__":
    unittest.main()
