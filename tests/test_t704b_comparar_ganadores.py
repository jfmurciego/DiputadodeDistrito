"""T-704B — la herramienta que compara los ganadores de P26 de dos runs.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-03 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
QUÉ PRUEBA: (1) lee la línea REAL de la competición (literal copiado del log del job 143904624432, P00 46998529785, nac13) con su marca
  de tiempo; (2) la tabla marca igual / cambia / esperado / intérprete / solo en uno; (3) falla cerrada (exit 2) sin líneas o con dos
  ganadores distintos para un mismo territorio en un run.
"""
import tempfile
import unittest
from pathlib import Path

from herramientas import comparar_ganadores_p30 as c

H13 = "678342f0864ba400bb61f8f3c50de7be4da70b3efafff563223a28835ba83537"
LINEA_REAL = ("2026-12-03T00:36:29.9408907Z P30 nac13: P30_GANA_OTRO_PLAN ganador=exacto válido=True candidatos válidos=12/12 "
              f"huella={H13} secciones cambiadas=203 rehacer_m06=true")


def linea(t, g, h):
    return f"P30 {t}: P30_GANA_OTRO_PLAN ganador={g} válido=True candidatos válidos=12/12 huella={h * 64} secciones cambiadas=1 rehacer_m06=true"


class Comparar(unittest.TestCase):
    def test_lee_la_linea_real_del_log(self):
        self.assertEqual(c.extraer("ruido\n" + LINEA_REAL + "\nmás ruido"), {"nac13": ("exacto", H13)})

    def test_tabla_clasifica_cada_caso(self):
        a = {"nac01": ("exacto", "a" * 64), "nac02": ("canonico", "b" * 64), "nac03": ("exacto", "c" * 64), "nac04": ("exacto", "d" * 64)}
        b = {"nac01": ("exacto", "a" * 64), "nac02": ("exacto", "e" * 64), "nac03": ("canonico", "f" * 64)}
        texto, n = c.tabla(a, b, {"nac03"}, "3.13.18", "3.11.13")
        self.assertEqual(n, {"cambia": 2, "esperado": 1, "intérprete": 1, "igual": 1, "solo_en_uno": 1})
        self.assertIn("| nac01 | exacto | exacto |", texto)
        self.assertIn("cambia (intérprete)", texto.split("| nac02 |")[1].split("\n")[0])
        self.assertIn("cambia (esperado", texto.split("| nac03 |")[1].split("\n")[0])
        self.assertIn("solo en 3.13.18", texto.split("| nac04 |")[1].split("\n")[0])

    def test_mismo_ganador_con_otra_huella_cambia(self):
        _, n = c.tabla({"nac01": ("exacto", "a" * 64)}, {"nac01": ("exacto", "b" * 64)})
        self.assertEqual(n["intérprete"], 1)

    def test_dos_lineas_distintas_en_un_run_fallan(self):
        with self.assertRaises(c.ErrorComparacion):
            c.extraer(linea("nac01", "exacto", "a") + "\n" + linea("nac01", "canonico", "b"))

    def test_main_sin_lineas_sale_con_2_y_con_datos_con_0(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            Path(a, "x.log").write_text(LINEA_REAL, encoding="utf-8")
            self.assertEqual(c.main(["x", "--logs-a", a, "--logs-b", b]), 2)
            Path(b, "y.log").write_text(LINEA_REAL, encoding="utf-8")
            self.assertEqual(c.main(["x", "--logs-a", a, "--logs-b", b]), 0)


if __name__ == "__main__":
    unittest.main()
