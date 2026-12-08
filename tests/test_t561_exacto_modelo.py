#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: tests de T-561: HILOS y TIEMPO_DETERMINISTA del exacto de Deslinde no cambian sin subir MODELO
VERSIÓN: 1.0.0
FECHA: 2026-11-29
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: fichero nuevo.
MOTIVO: T-561 (D-223, archivo/docs/ESTUDIOS/T561_DISENO_HILOS1/DISENO.md): HILOS no entra en la huella (T-558: nac15 da la
  misma huella_resultado con 1 y 4 hilos), pero cambia el plan; MODELO sí entra. Cambiar HILOS o TIEMPO_DETERMINISTA
  sin subir MODELO (y sin fila nueva aquí) rompe la CI.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import ddd_motor2  # noqa: E402,F401  (pone motor/paquetes/deslinde/src en el camino, como en test_t503)

# MODELO → (HILOS, TIEMPO_DETERMINISTA). Las filas no se borran: son la historia de la huella.
PARAMETROS = {
    "1.0.0": (4, 60.0),
    "1.1.0": (1, 60.0),
}


def comprobar(modelo: str, hilos: int, tiempo: float) -> str | None:
    """None si (hilos, tiempo) es el de `modelo`; si no, el motivo."""
    if modelo not in PARAMETROS:
        return f"MODELO {modelo} sin fila en PARAMETROS"
    if PARAMETROS[modelo] != (hilos, tiempo):
        return f"MODELO {modelo} es {PARAMETROS[modelo]}, no ({hilos}, {tiempo}): sube MODELO y añade la fila"
    return None


class ModeloFijaHilosYTiempo(unittest.TestCase):
    def test_el_motor_coincide_con_su_fila(self):
        from deslinde import exacto
        self.assertIsNone(comprobar(exacto.MODELO, exacto.HILOS, exacto.TIEMPO_DETERMINISTA))

    def test_cambiar_hilos_sin_subir_modelo_falla(self):
        self.assertIsNotNone(comprobar("1.1.0", 4, 60.0))
        self.assertIsNotNone(comprobar("1.1.0", 1, 120.0))
        self.assertIsNotNone(comprobar("1.2.0", 1, 60.0))
        self.assertIsNone(comprobar("1.0.0", 4, 60.0))

    def test_el_resolutor_declara_el_modelo(self):
        from ddd_motor2.reglas import Criterio, Problema, Reglas, Unidad
        from deslinde import exacto
        from tests.test_t297_deslinde_1_1 import _Natural, contrato
        us = tuple(Unidad(f"u{i}", 100, municipio=f"30{i:03d}", provincia="30") for i in range(6))
        p = Problema(us, tuple((f"u{i}", f"u{i + 1}") for i in range(5)))
        nat = _Natural({u.id: None for u in us}, {u.id: None for u in us}, {})
        _, info = exacto.resolver(p, Reglas.desde_contrato(contrato(2), Criterio()), nat, None)
        self.assertEqual(info["estado"], "OPTIMO", info)
        self.assertEqual(info["version"], exacto.MODELO)  # lo que entra en la huella

if __name__ == "__main__":
    unittest.main()
