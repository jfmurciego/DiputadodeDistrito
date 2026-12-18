#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: contrato autonómico por época, mitad de ESTADO VIVO: los contratos versionados están al día con sus entradas
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: auditoría M-A7-03 (H-A7-01). `test_al_dia` salió de `test_contrato_epoca_autonomica`: regenera los cinco contratos desde el contrato nacional, los CSV,
  el catálogo y las configuraciones VIVAS (los reescriben las campañas y los robots) y se ponía rojo en `main` sin que cambiara el código (3 de 20 rojos en 14 días).
CÓMO SE EJECUTA: solo con DDD_ESTADO_VIVO=1, hoy a mano: `DDD_ESTADO_VIVO=1 python -m unittest tests.test_contrato_epoca_autonomica_vivo`. Ningún job de CI
  lo exporta todavía: el cableado en el job `estado_vivo` y la nocturna de `p90-automatico.yml` (ruta protegida) está propuesto en `PROPUESTA_p90_estado_vivo.diff`.
  Sin la variable se salta con motivo (declarado en skips_declarados.json); NO está desactivado.
"""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import contrato_epoca_autonomica as cea  # noqa: E402

EPOCAS = ["2011-11", "2015-12", "2016-06", "2019-04", "2019-11"]


@unittest.skipUnless(os.environ.get("DDD_ESTADO_VIVO") == "1", "estado vivo: solo con DDD_ESTADO_VIVO=1 (el cableado en el workflow está propuesto y aún no aplicado)")
class ContratosAlDia(unittest.TestCase):
    def test_al_dia(self):
        for e in EPOCAS:
            self.assertEqual((cea.SALIDA_DIR / f"contrato_{e.replace('-', '_')}.json").read_text(encoding="utf-8"), cea.texto(cea.construir(e)), e)


if __name__ == "__main__":
    unittest.main()
