# -*- coding: utf-8 -*-
"""P40 sin M08 (opción A del propietario): el registro admite el M06 de una 00 sin puerta 04 si los votos P77 son de ese run.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-16 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: `linaje_m06_m08.pares_incompletos`: con votos P77 del run (y sin puerta 04) el par incompleto no falla; sin votos, con otro run, con puerta 04
  o para un territorio que no es aut, sigue fallando (cierre estricto).
"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motor"))
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import linaje_m06_m08 as lin  # noqa: E402
from tests.test_p40_puerta04_votos_p77 import montar  # noqa: E402

ELEC = "2023-07-23"


def prod(kind, terr, run):
    return {"kind": kind, "territory_id": terr, "run_id": run, "eleccion": ELEC}


class SoloMapaConVotos(unittest.TestCase):
    def err(self, terr="aut01", con_m08_viejo=True, **kw):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            montar(root, terr=terr, **kw)
            prods = [prod("canonical_m06", terr, "100"), prod("canonical_m06", terr, "300")]
            if con_m08_viejo:
                prods.append(prod("canonical_m08", terr, "100"))
            return lin.pares_incompletos(prods, {(terr, ELEC)}, root)

    def test_con_votos_del_run_y_m08_viejo_pasa(self):
        self.assertEqual(self.err(), [])

    def test_con_votos_del_run_y_sin_m08_pasa(self):
        self.assertEqual(self.err(con_m08_viejo=False), [])

    def test_sin_votos_sigue_fallando(self):
        self.assertEqual(len(self.err(votos=False)), 1)

    def test_votos_de_otro_run_sigue_fallando(self):
        self.assertEqual(len(self.err(run_votos="100")), 1)

    def test_cuadre_no_ok_sigue_fallando(self):
        self.assertEqual(len(self.err(cuadre={"ok": False})), 1)

    def test_un_nac_sigue_fallando(self):
        self.assertEqual(len(self.err(terr="nac01", votos=False)), 1)

    def test_con_puerta_04_se_exige_el_par(self):
        from tests.test_t372_p40_equivalencia import registro_00
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            montar(root)
            registro_00(root, "aut01", "300")  # ahora con puerta 04 propia (M08 de su run)
            prods = [prod("canonical_m06", "aut01", "300"), prod("canonical_m08", "aut01", "100")]
            self.assertEqual(len(lin.pares_incompletos(prods, {("aut01", ELEC)}, root)), 1)


if __name__ == "__main__":
    unittest.main()
