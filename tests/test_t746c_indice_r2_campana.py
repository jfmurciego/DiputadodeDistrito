#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-746c: el índice de copias R2 reconoce los artefactos de campaña (`…-M06|M08-campaign-<run>-1--01--<id>`).

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-05 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)

Los nombres son literales del índice real (motor/orchestracion/archivo_r2.json): el de aut03 (run 47542153579) y uno de nac, más un nombre sin etapa.
Control negativo: un artefacto sin `-M06|-M08` (`ddd-audit-…-campaign-…`) no entra en el índice.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "motor/herramientas"))
import catalogo_procedencia as cp  # noqa: E402

M08_AUT03 = {"artefacto": "ddd-minimo-47542153579-M08-campaign-47542153579-1--01--aut03", "run_id": "47542153579",
             "territorio": "aut03", "url": "r2://x/aut03/minimo-m08.zip", "sha256": "6fba564e"}
M06_NAC = {"artefacto": "ddd-minimo-46998529785-M06-campaign-46998529785-1--01--nac01", "run_id": "46998529785",
           "territorio": "nac01", "url": "r2://x/nac01/minimo-m06.zip", "sha256": "aa"}
AUDIT = {"artefacto": "ddd-audit-46998529785-campaign-46998529785-1--01--nac15", "run_id": "46998529785",
         "territorio": "nac15", "url": "r2://x/nac15/audit.zip", "sha256": "bb"}
VIEJO = {"artefacto": "ddd-minimo-42409764232-M06", "run_id": "42409764232", "territorio": "aut01",
         "url": "r2://x/aut01/minimo-m06.zip", "sha256": "cc"}


class IndiceR2Campana(unittest.TestCase):
    def setUp(self):
        self.idx = cp._indice_r2({"a": M08_AUT03, "b": M06_NAC, "c": AUDIT, "d": VIEJO})

    def test_campana_m08_se_indexa_y_el_m06_cuenta_su_copia(self):
        self.assertEqual(cp._copias_r2(self.idx, "aut03", "47542153579", "M08"), [{"url": M08_AUT03["url"], "sha256": "6fba564e"}])
        self.assertEqual(cp._copias_r2(self.idx, "aut03", "47542153579", "M06"), [{"url": M08_AUT03["url"], "sha256": "6fba564e"}])

    def test_campana_m06_se_indexa(self):
        self.assertEqual(cp._copias_r2(self.idx, "nac01", "46998529785", "M06"), [{"url": M06_NAC["url"], "sha256": "aa"}])

    def test_nombre_sin_etapa_no_entra(self):
        self.assertEqual(cp._copias_r2(self.idx, "nac15", "46998529785", "M06"), [])
        self.assertEqual(cp._copias_r2(self.idx, "nac15", "46998529785", "M08"), [])

    def test_nombre_viejo_sigue_entrando(self):
        self.assertEqual(cp._copias_r2(self.idx, "aut01", "42409764232", "M06"), [{"url": VIEJO["url"], "sha256": "cc"}])


if __name__ == "__main__":
    unittest.main()
