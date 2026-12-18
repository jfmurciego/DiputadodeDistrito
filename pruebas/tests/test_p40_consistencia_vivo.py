#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba de la guardia de consistencia sitio-registro-R2, mitad de ESTADO VIVO (M-A6-11; integración con M-A7-03)
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: `ConElRegistroReal` salió de `test_p40_consistencia`: lee `motor/orchestracion/publicaciones_visor.json` (497 productos que reescriben las P00 y P40) y el trinquete
  de `test_sin_reloj_ni_estado_vivo` no admite que un test bloqueante lea ese estado vivo (un robot que lo toca sin pasar la suite pondría `main` en rojo). Las pruebas de código
  (`Guardia`, `LeerHttpLocal`, `ConsistenciaPorHttp`) siguen bloqueando en `test_p40_consistencia`, sin leer el registro real.
FUNCIÓN: el registro versionado de `main` (todos sus productos) frente a un sitio construido a partir de él: al día pasa (0) y con el último producto sin persistir sale con 46.
CÓMO SE EJECUTA: solo con DDD_ESTADO_VIVO=1 (job `estado_vivo` y nocturna; a mano: `DDD_ESTADO_VIVO=1 python -m unittest tests.test_p40_consistencia_vivo`).
  Sin la variable se salta con motivo (declarado en skips_declarados.json); NO está desactivado.
"""
import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor"))
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import p40_resolver as r  # noqa: E402
from tests.test_p40_consistencia import ACTUAL, WEB, red  # noqa: E402  (ayudantes, no clases de prueba: no se cargan dos veces)


@unittest.skipUnless(os.environ.get("DDD_ESTADO_VIVO") == "1", "estado vivo: solo en el job de estado vivo y la nocturna (DDD_ESTADO_VIVO=1)")
class ConElRegistroReal(unittest.TestCase):
    """El registro versionado de main (todos sus productos) frente a un sitio construido a partir de él."""

    def setUp(self):
        self.reg = json.loads((ROOT / "motor/orchestracion/publicaciones_visor.json").read_text(encoding="utf-8"))
        self.productos = {p["id"]: p["sha256"] for p in self.reg["products"]}
        self.assertTrue(self.productos)
        self.assertEqual(len(self.productos), len(self.reg["products"]))  # ids únicos: el registro real, sin repetidos

    def test_con_el_registro_al_dia_pasa_y_con_uno_retrasado_falla_con_codigo_nuevo(self):
        publico = red(self.productos, self.productos)
        info = r.comprobar_consistencia(self.reg, WEB, ACTUAL, publico)
        self.assertEqual((info["sitio"]["estado"], info["r2"]["estado"], info["productos_registro"]), ("AL_DIA", "AL_DIA", len(self.productos)))
        retrasado = {**self.reg, "products": self.reg["products"][:-1]}  # main no persistió el último producto que el sitio ya trae
        with self.assertRaises(r.ErrorConsistencia) as cm:
            r.comprobar_consistencia(retrasado, WEB, ACTUAL, publico)
        self.assertEqual(cm.exception.codigo, 46)
        self.assertIn(self.reg["products"][-1]["id"], str(cm.exception))


if __name__ == "__main__":
    unittest.main()
