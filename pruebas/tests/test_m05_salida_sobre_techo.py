"""VERSIÓN: 1.1.0 · FECHA: 2026-12-21 · ANTERIOR: archivo/legacy/tests/test_m05_salida_sobre_techo_v1.0.0_20261108.py
T-115: el M05 canónico deja ceder unidades a un distrito que ya está sobre el techo (o bajo el suelo)."""
import unittest

from ddd_core import m05_opt_engine_v741 as m05

FLOOR, CAP = 157868.04, 213586.17


class BoundsMoveTests(unittest.TestCase):
    """7.4.8: P38 retirado; solo se acepta un movimiento que deja al distrito dentro de límites (como en 7.4.3)."""

    def test_only_moves_that_stay_inside_are_accepted(self):
        self.assertFalse(m05.bounds_move_ok(303941, 303941 - 28714, FLOOR, CAP))
        self.assertFalse(m05.bounds_move_ok(303941, 303941 + 1, FLOOR, CAP))
        self.assertTrue(m05.bounds_move_ok(150000, 160000, FLOOR, CAP))
        self.assertFalse(m05.bounds_move_ok(150000, 155000, FLOOR, CAP))

    def test_feasible_district_never_leaves_bounds(self):
        self.assertTrue(m05.bounds_move_ok(200000, 213000, FLOOR, CAP))
        self.assertFalse(m05.bounds_move_ok(200000, 214000, FLOOR, CAP))
        self.assertFalse(m05.bounds_move_ok(160000, 157000, FLOOR, CAP))


if __name__ == "__main__":
    unittest.main()
