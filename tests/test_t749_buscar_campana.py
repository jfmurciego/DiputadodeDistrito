#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-749: `restaurar_estado_r2.buscar` acepta el paquete de campaña `-campaign-<run>-<intento>--<ranura>--<territorio>`."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "herramientas"))
import restaurar_estado_r2 as r2  # noqa: E402

RUN = "47542153579"


def _man(*nombres: tuple[str, str, str]) -> dict:
    return {"artefactos": {f"k/{i}.zip": {"run_id": RUN, "artefacto": n, "territorio": t} for i, (n, t, _) in enumerate(nombres)}}


class BuscarCampana(unittest.TestCase):
    def test_exacto(self):
        m = _man((f"ddd-minimo-{RUN}-M08", "nac01", ""))
        self.assertEqual(r2.buscar(RUN, "M08", m)[0], "k/0.zip")

    def test_campana_con_territorio(self):
        m = _man((f"ddd-minimo-{RUN}-M08-campaign-{RUN}-1--01--aut03", "aut03", ""))
        self.assertEqual(r2.buscar(RUN, "M08", m, "aut03")[0], "k/0.zip")

    def test_campana_sin_territorio_no_se_acepta(self):
        m = _man((f"ddd-minimo-{RUN}-M08-campaign-{RUN}-1--01--aut03", "aut03", ""))
        self.assertIsNone(r2.buscar(RUN, "M08", m))

    def test_territorio_distinto(self):
        m = _man((f"ddd-minimo-{RUN}-M08-campaign-{RUN}-1--01--aut03", "aut03", ""))
        self.assertIsNone(r2.buscar(RUN, "M08", m, "aut01"))
        self.assertIsNone(r2.buscar(RUN, "M08", m, "aut0"))  # sufijo parcial

    def test_entrada_con_otro_territorio_declarado(self):
        m = _man((f"ddd-minimo-{RUN}-M08-campaign-{RUN}-1--01--aut03", "aut01", ""))
        self.assertIsNone(r2.buscar(RUN, "M08", m, "aut03"))

    def test_ambiguo_falla_cerrado(self):
        m = _man((f"ddd-minimo-{RUN}-M08-campaign-{RUN}-1--01--aut03", "aut03", ""),
                 (f"ddd-minimo-{RUN}-M08-campaign-{RUN}-2--01--aut03", "aut03", ""))
        self.assertIsNone(r2.buscar(RUN, "M08", m, "aut03"))

    def test_otro_estado_y_otro_run(self):
        m = _man((f"ddd-minimo-{RUN}-M06-campaign-{RUN}-1--01--aut03", "aut03", ""))
        self.assertIsNone(r2.buscar(RUN, "M08", m, "aut03"))
        self.assertIsNone(r2.buscar("1", "M06", m, "aut03"))

    def test_exacto_gana_a_campana(self):
        m = _man((f"ddd-minimo-{RUN}-M08-campaign-{RUN}-1--01--aut03", "aut03", ""), (f"ddd-minimo-{RUN}-M08", "aut03", ""))
        self.assertEqual(r2.buscar(RUN, "M08", m, "aut03")[0], "k/1.zip")


if __name__ == "__main__":
    unittest.main()
