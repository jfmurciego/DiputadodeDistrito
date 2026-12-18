#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Desempate de los restos en `component_hamilton` y `hamilton` (auditoría 18-12-2026, M-A8-01 c; mutante M5 superviviente).

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)

`herramientas.materializar_contrato_generacion.component_hamilton(poblaciones, k, razon_suelo)` reparte los K distritos entre
las componentes físicas (islas): un asiento base por componente y el resto por Hamilton; `hamilton(poblaciones, k)` reparte K
entre las provincias. En los dos, el orden de los asientos que sobran es (parte fraccionaria, población, clave) de MAYOR a menor. Estos casos fijan el comportamiento ACTUAL; no lo cambian ni lo
valoran: el criterio del reparto y K son del propietario, y una variación aquí cambia K por partición en los contratos.

Cada reparto está calculado a mano en el comentario del caso (sobre 2, 3 o 4 componentes con totales redondos):
exact_rest = (K − nº de componentes) · población / total; cada componente recibe 1 + parte entera, y los asientos que faltan
van por el orden de arriba.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor"))

from herramientas.materializar_contrato_generacion import component_hamilton, hamilton  # noqa: E402


class DesempateDeRestos(unittest.TestCase):
    def test_con_el_mismo_resto_gana_la_mayor_poblacion(self):
        # A 100, B 60, C 40 (total 200), K=8: sobran 5 asientos → A 2,5 · B 1,5 · C 1,0; base 1 + parte entera = 3, 2, 2 (7).
        # Falta 1: A y B empatan con 0,5; gana la mayor población (A, 100 > 60) aunque la clave B sea mayor.
        self.assertEqual(component_hamilton({"A": 100, "B": 60, "C": 40}, 8, 0.80), ({"A": 4, "B": 2, "C": 2}, []))

    def test_con_el_mismo_resto_gana_la_mayor_poblacion_tambien_si_es_la_clave_mayor(self):
        # El mismo reparto con los nombres cambiados: B 100, A 60, C 40 → B gana el asiento (4) y A queda en 2.
        self.assertEqual(component_hamilton({"A": 60, "B": 100, "C": 40}, 8, 0.80), ({"A": 2, "B": 4, "C": 2}, []))

    def test_con_el_mismo_resto_y_la_misma_poblacion_gana_la_clave_mayor(self):
        # A 100, B 100, C 80 (total 280), K=10: sobran 7 asientos → 2,5 · 2,5 · 2,0; base 3, 3, 3 (9). Falta 1: empate de resto
        # y de población entre A y B; el orden es de mayor a menor también en la clave, así que gana «B».
        self.assertEqual(component_hamilton({"A": 100, "B": 100, "C": 80}, 10, 0.80), ({"A": 3, "B": 4, "C": 3}, []))

    def test_el_resto_manda_sobre_la_poblacion(self):
        # A 100, B 60, C 40 (total 200), K=7, suelo 0,5: sobran 4 asientos → A 2,0 · B 1,2 · C 0,8; base 3, 2, 1 (6).
        # Falta 1: gana el mayor resto (C, 0,8), no la mayor población (A); el suelo (14,3) no obliga a reajustar.
        self.assertEqual(component_hamilton({"A": 100, "B": 60, "C": 40}, 7, 0.50), ({"A": 3, "B": 2, "C": 2}, []))

    def test_el_reparto_conserva_k_en_todos_los_casos(self):
        for pobs, k, razon in (({"A": 100, "B": 60, "C": 40}, 8, 0.80), ({"A": 100, "B": 100, "C": 80}, 10, 0.80),
                               ({"A": 100, "B": 60, "C": 40}, 7, 0.50)):
            cuota, _ = component_hamilton(pobs, k, razon)
            self.assertEqual(sum(cuota.values()), k)

    def test_k_menor_que_las_componentes_se_rechaza(self):
        with self.assertRaises(ValueError):
            component_hamilton({"A": 100, "B": 60, "C": 40}, 2, 0.80)


class DesempateDeRestosProvincial(unittest.TestCase):
    """`hamilton(poblaciones, k)`: exact = k · población / total; cada provincia recibe la parte entera y los asientos que
    faltan van por (parte fraccionaria, población, clave), de mayor a menor."""

    def test_con_el_mismo_resto_gana_la_mayor_poblacion(self):
        # A 100, B 60, C 40 (total 200), K=5 → A 2,5 · B 1,5 · C 1,0: partes enteras 2, 1, 1 (4). Falta 1: empatan A y B (0,5); gana A.
        self.assertEqual(hamilton({"A": 100, "B": 60, "C": 40}, 5), {"A": 3, "B": 1, "C": 1})
        self.assertEqual(hamilton({"A": 60, "B": 100, "C": 40}, 5), {"A": 1, "B": 3, "C": 1})

    def test_con_el_mismo_resto_y_la_misma_poblacion_gana_la_clave_mayor(self):
        # A 100, B 100, C 80 (total 280), K=7 → 2,5 · 2,5 · 2,0: partes enteras 2, 2, 2 (6). Falta 1: A y B empatan en todo; gana «B».
        self.assertEqual(hamilton({"A": 100, "B": 100, "C": 80}, 7), {"A": 2, "B": 3, "C": 2})

    def test_el_resto_manda_sobre_la_poblacion(self):
        # A 100, B 60, C 40 (total 200), K=4 → A 2,0 · B 1,2 · C 0,8: partes enteras 2, 1, 0 (3). Falta 1: gana C (0,8), no A (la mayor población).
        self.assertEqual(hamilton({"A": 100, "B": 60, "C": 40}, 4), {"A": 2, "B": 1, "C": 1})

    def test_conserva_k_y_rechaza_datos_invalidos(self):
        self.assertEqual(hamilton({"22": 230087, "44": 136091, "50": 998443}, 67), {"22": 11, "44": 7, "50": 49})
        for pobs, k in (({"A": 0}, 3), ({"A": 10}, 0)):
            with self.assertRaises(ValueError):
                hamilton(pobs, k)


if __name__ == "__main__":
    unittest.main()
