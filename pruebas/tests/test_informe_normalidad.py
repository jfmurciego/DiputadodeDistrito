#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba del informe de normalidad (T-778)
VERSIÓN: 1.0.0 · FECHA: 2026-12-11 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: territorio sintético de 3 distritos con valores esperados escritos a mano: población entre suelo y techo (y techo
  exento), determinismo por sha256, escaños por partido frente a la base, votos perdidos frente a la base y código de salida.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import informe_normalidad as inn  # noqa: E402

DISTRITOS = (
    "district_id,district_pop,population_floor,population_cap,population_cap_exempt\n"
    "0,100,80,120,False\n1,110,80,120,False\n2,90,80,120,False\n"
)
ELECTORAL = "district_id,winner_party\n0,A\n1,A\n2,B\n"


def _escribir(d: Path, distritos=DISTRITOS, electoral=ELECTORAL, perdidos=10, total=10000):
    d.mkdir(parents=True, exist_ok=True)
    (d / "resumen_distritos.csv").write_text(distritos, encoding="utf-8")
    (d / "resumen_electoral.csv").write_text(electoral, encoding="utf-8")
    (d / "informe_p31.json").write_text(json.dumps({"unassigned_votes": perdidos, "total_votes": total}), encoding="utf-8")
    return d


class Poblacion(unittest.TestCase):
    def filas(self, texto):
        lineas = texto.strip().split("\n")
        cab = lineas[0].split(",")
        return [dict(zip(cab, l.split(","))) for l in lineas[1:]]

    def test_dentro_de_suelo_y_techo(self):
        r = inn.comprobar_poblacion(self.filas(DISTRITOS))
        self.assertEqual((r["estado"], r["fuera"]), ("OK", []))

    def test_bajo_el_suelo_y_sobre_el_techo(self):
        t = DISTRITOS.replace("0,100,", "0,79,").replace("2,90,", "2,121,")
        r = inn.comprobar_poblacion(self.filas(t))
        self.assertEqual(r["estado"], "FALLA")
        self.assertEqual([x["distrito"] for x in r["fuera"]], ["0", "2"])

    def test_techo_exento_no_cuenta(self):
        t = DISTRITOS.replace("2,90,80,120,False", "2,500,80,120,True")
        self.assertEqual(inn.comprobar_poblacion(self.filas(t))["estado"], "OK")

    def test_sin_distritos_falla(self):
        self.assertEqual(inn.comprobar_poblacion([])["estado"], "FALLA")


class Escanos(unittest.TestCase):
    def test_recuento_de_ganadores(self):
        filas = [{"winner_party": p} for p in "AAB"]
        self.assertEqual(inn.escanos(filas), {"A": 2, "B": 1})

    def test_diferencia_dentro_y_fuera_de_tolerancia(self):
        base = [{"winner_party": p} for p in "AAB"]
        cand = [{"winner_party": p} for p in "BBB"]  # A: 0 (−2), B: 3 (+2)
        self.assertEqual(inn.comprobar_escanos(cand, base, 2)["estado"], "OK")
        r = inn.comprobar_escanos(cand, base, 1)
        self.assertEqual(r["estado"], "FALLA")
        self.assertEqual(r["fuera"]["A"]["diferencia"], -2)

    def test_partido_nuevo_cuenta(self):
        base = [{"winner_party": "A"}] * 3
        cand = [{"winner_party": "A"}, {"winner_party": "C"}, {"winner_party": "C"}]
        r = inn.comprobar_escanos(cand, base, 1)
        self.assertEqual(sorted(r["fuera"]), ["A", "C"])


class VotosPerdidos(unittest.TestCase):
    def test_hasta_la_base_mas_tolerancia(self):
        # base 10 + 0,001 × 10000 = 20
        self.assertEqual(inn.comprobar_votos_perdidos({"unassigned_votes": 20, "total_votes": 10000},
                                                      {"unassigned_votes": 10}, 0.001)["estado"], "OK")
        r = inn.comprobar_votos_perdidos({"unassigned_votes": 21, "total_votes": 10000}, {"unassigned_votes": 10}, 0.001)
        self.assertEqual((r["estado"], r["limite"]), ("FALLA", 20.0))

    def test_sin_total_con_tolerancia_falla_cerrado(self):
        r = inn.comprobar_votos_perdidos({"unassigned_votes": 0}, {"unassigned_votes": 0}, 0.001)
        self.assertEqual(r["estado"], "FALLA")


class Informe(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_normal_con_repeticion_identica(self):
        c = _escribir(self.tmp / "c")
        b = _escribir(self.tmp / "b")
        r = _escribir(self.tmp / "r")
        inf = inn.informe(c, b, r, 2, 0.001)
        self.assertTrue(inf["normal"])
        self.assertEqual({k: v["estado"] for k, v in inf["comprobaciones"].items()},
                         {"POBLACION": "OK", "DETERMINISMO": "OK", "ESCANOS": "OK", "VOTOS_PERDIDOS": "OK"})

    def test_repeticion_distinta_falla(self):
        c = _escribir(self.tmp / "c")
        b = _escribir(self.tmp / "b")
        r = _escribir(self.tmp / "r", electoral=ELECTORAL.replace("2,B", "2,A"))
        inf = inn.informe(c, b, r, 5, 0.001)
        self.assertFalse(inf["normal"])
        self.assertEqual(inf["comprobaciones"]["DETERMINISMO"]["distintos"], ["resumen_electoral.csv"])

    def test_sin_repeticion_es_no_aplica_y_no_falla(self):
        c = _escribir(self.tmp / "c")
        b = _escribir(self.tmp / "b")
        inf = inn.informe(c, b, None, 2, 0.001)
        self.assertEqual(inf["comprobaciones"]["DETERMINISMO"]["estado"], "NO_APLICA")
        self.assertTrue(inf["normal"])

    def test_entrada_incompleta_para(self):
        c = _escribir(self.tmp / "c")
        b = _escribir(self.tmp / "b")
        (b / "informe_p31.json").unlink()
        with self.assertRaises(SystemExit) as cm:
            inn.informe(c, b, None, 2, 0.001)
        self.assertIn("INFORME_NORMALIDAD_ENTRADA_INCOMPLETA", str(cm.exception))

    def test_main_escribe_ficheros_y_codigo_de_salida(self):
        c = _escribir(self.tmp / "c", distritos=DISTRITOS.replace("0,100,", "0,70,"))
        b = _escribir(self.tmp / "b")
        salida = self.tmp / "s"
        rc = inn.main(["--candidato", str(c), "--base", str(b), "--salida", str(salida)])
        self.assertEqual(rc, 1)
        self.assertIn("NO NORMAL", (salida / "INFORME_NORMALIDAD.md").read_text(encoding="utf-8"))
        self.assertFalse(json.loads((salida / "INFORME_NORMALIDAD.json").read_text(encoding="utf-8"))["normal"])
        rc = inn.main(["--candidato", str(b), "--base", str(b), "--salida", str(self.tmp / "s2")])
        self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
