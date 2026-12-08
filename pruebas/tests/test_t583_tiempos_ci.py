#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: test del reparto al día de la suite (T-583 parte 2, D-232; diseño T-547 «Reparto», D-8)
VERSIÓN: 1.0.0
FECHA: 2026-11-30
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: con `pruebas/tests/tiempos_ci.json` viejo (07-11) la mitad de los ficheros pesaba la mediana y los 5 grupos de `suite` iban
  desequilibrados (max/min 2,8). Falla si hay nombres inexistentes (solo la PR que borra o renombra un test); si más del 5 %
  de los ficheros de test no tiene tiempo, solo avisa (warning y «::warning::» en el log, sin poner en rojo PR ajenas). Se regenera con `python motor/herramientas/tiempos_ci.py --run <id de la última nocturna en verde>`.
"""
import json
import sys
import warnings
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import tiempos_ci  # noqa: E402

TOPE_SIN_TIEMPO = 0.05

LOG = """\
2026-11-30T11:54:50.0000000Z ##[group]Run docker run --rm ...
2026-11-30T11:54:50.5000000Z Grupo 2/5: 3 de 537 ficheros, 4 de 4827 tests, ~9 s estimados.test_a (test_uno.Clase.test_a) ... ok
2026-11-30T11:54:52.0000000Z test_b (test_uno.Clase.test_b) ... skipped 'sin geopandas'
2026-11-30T11:54:53.0000000Z test_c (test_dos.Clase.test_c)
2026-11-30T11:54:57.0000000Z Con docstring: cierra en la línea siguiente. ... ok
2026-11-30T11:54:57.2000000Z salida suelta de un test que imprime
2026-11-30T11:55:00.2000000Z test_d (test_tres.Clase.test_d) ... FAIL
2026-11-30T11:55:00.3000000Z Ran 4 tests in 9.8s
2026-11-30T11:55:05.0000000Z test_x (tests.test_m05_gerrychain_strategy.ContractTests.test_x) ... ok
"""


def cobertura(modulos, ficheros):
    sin_tiempo = sorted(set(ficheros) - set(modulos))
    inexistentes = sorted(set(modulos) - set(ficheros))
    return sin_tiempo, inexistentes


def aviso_sin_tiempo(sin_tiempo, total):
    if len(sin_tiempo) > TOPE_SIN_TIEMPO * total:
        return (f"{len(sin_tiempo)} de {total} ficheros de test sin tiempo en pruebas/tests/tiempos_ci.json (> 5 %): "
                "regenera con python motor/herramientas/tiempos_ci.py --run <última nocturna en verde>")
    return None


class Lector(unittest.TestCase):
    def test_tiempos_por_modulo_del_log(self):
        # test_uno: 0,0 (pegado a «Grupo») + 1,5 (skipped); test_dos: 5,0 (docstring); test_tres: 3,2; lo de después de «Ran», fuera
        self.assertEqual(tiempos_ci.sumar([tiempos_ci.tiempos_de_log(LOG)]), {"test_dos": 5.0, "test_tres": 3.2, "test_uno": 1.5})

    def test_sin_linea_de_grupo_no_cuenta_nada(self):
        self.assertEqual(tiempos_ci.tiempos_de_log(LOG.replace("Grupo 2/5: 3 de 537 ficheros", "Otra cosa")), {})

    def test_suma_de_grupos(self):
        self.assertEqual(tiempos_ci.sumar([{"test_a": 1.04}, {"test_a": 1.0, "test_b": 0.26}]), {"test_a": 2.0, "test_b": 0.3})


class Cobertura(unittest.TestCase):
    def test_tiempos_al_dia(self):
        d = json.loads((ROOT / "pruebas/tests" / "tiempos_ci.json").read_text(encoding="utf-8"))
        self.assertIn("motor/herramientas/tiempos_ci.py", d["_fuente"])
        ficheros = [p.stem for p in (ROOT / "pruebas/tests").glob("test_*.py")]
        sin_tiempo, inexistentes = cobertura(d["modulos"], ficheros)
        self.assertEqual(inexistentes, [], "nombres de pruebas/tests/tiempos_ci.json sin fichero: regenera con motor/herramientas/tiempos_ci.py")
        aviso = aviso_sin_tiempo(sin_tiempo, len(ficheros))
        if aviso:  # aviso, no fallo: un test nuevo sin tiempo no es culpa de la PR que lo encuentra
            warnings.warn(aviso)
            print(f"::warning::{aviso}", flush=True)
        self.assertTrue(all(isinstance(v, (int, float)) and v >= 0 for v in d["modulos"].values()))

    def test_control_negativo(self):
        self.assertEqual(cobertura({"test_a": 1, "test_viejo": 2}, ["test_a", "test_b"]), (["test_b"], ["test_viejo"]))
        self.assertIsNone(aviso_sin_tiempo(["t"] * 5, 100))  # 5 %: sin aviso
        self.assertIn("6 de 100", aviso_sin_tiempo(["t"] * 6, 100))  # más del 5 %: aviso
        with self.assertRaises(AssertionError):  # un nombre inexistente sí pone en rojo
            self.assertEqual(cobertura({"test_borrado": 1}, ["test_a"])[1], [])


if __name__ == "__main__":
    unittest.main()
