#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Informe «sombra» de reglas sobre los datos REALES versionados (M-A4CERT-11): estado vivo, fuera de la suite bloqueante.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
MOTIVO: `motor/datos/composicion/runs/` lo reescriben las campañas (P00): una prueba bloqueante que lea el run vigente de un territorio pone `main` en rojo
  cuando una campaña cambia ese run sin pasar la suite (guardián `test_sin_reloj_ni_estado_vivo`, auditoría M-A7-03). Estas comprobaciones salieron de
  `test_informe_sombra_reglas` en la revisión de M-A4CERT-11; allí quedan los casos escritos a mano y el mismo recorrido de punta a punta sobre
  territorios inventados en una carpeta temporal.
CÓMO SE EJECUTA: solo con DDD_ESTADO_VIVO=1, hoy a mano: `DDD_ESTADO_VIVO=1 python -m unittest tests.test_informe_sombra_reglas_vivo`. Ningún job de CI lo
  exporta todavía (el cableado en el job `estado_vivo` y la nocturna de `p90-automatico.yml`, ruta protegida, está propuesto en `PROPUESTA_p90_estado_vivo.diff`).
  Sin la variable se omite con motivo (declarado en skips_declarados.json); NO está desactivado.
No cambia ningún criterio del motor; solo lee. Sin red.
"""
import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path

from herramientas import informe_sombra_reglas as S

COMPAT = "compatibilidad_produccion()"
INFORME = S.RAIZ / "documentacion/ARQUITECTURA/INFORME_SOMBRA_REGLAS_2026-12-18.md"


@unittest.skipUnless(os.environ.get("DDD_ESTADO_VIVO") == "1", "estado vivo: solo con DDD_ESTADO_VIVO=1 (el cableado en el workflow está propuesto y aún no aplicado)")
class TerritorioRealVersionado(unittest.TestCase):
    """Una provincia pequeña con composición y contrato versionados (sin red, sin motor): la herramienta corre de punta a punta."""

    def test_nac22_no_da_discrepancias(self):
        # foto: 2026-12-18 composición vigente de nac22 (Huesca) en motor/datos/composicion/runs: producción y Deslinde dan PASS con los dos perfiles
        res = S.ejecutar(["nac22"])
        (r,) = res["territorios"]
        self.assertEqual("nac22", r["territorio"])
        self.assertEqual(["PASS", "PASS", "PASS"], [r["produccion"].estado] + [r["perfiles"][n].estado for n in ("Criterio()", COMPAT)])
        self.assertEqual([], r["filas"])
        self.assertTrue(r["manifiesto_ok"], "el sha256 de la composición debe constar en MANIFEST.json o MANIFEST_RUNS.json")

    def test_cli_escribe_el_informe_y_el_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            md, js = Path(tmp) / "i.md", Path(tmp) / "i.json"
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(0, S.main(["--solo", "nac22", "--salida", str(md), "--json", str(js), "--estricto"]))
            texto = md.read_text(encoding="utf-8")
            self.assertIn("## 3. Discrepancias por territorio", texto)
            self.assertIn("| nac22 |", texto)
            self.assertIn('"nac22"', js.read_text(encoding="utf-8"))

    def test_territorio_con_unidades_internas_no_es_evaluable_y_dice_por_que(self):
        res = S.ejecutar(["aut11"])
        self.assertEqual([], res["territorios"])
        (n,) = res["no_evaluables"]
        self.assertEqual("aut11", n["territorio"])
        self.assertIn("M04_PARTITION_UNIT", n["motivo"])

    def test_el_informe_versionado_cita_el_codigo_actual(self):
        # Si falla, el informe de documentacion/ARQUITECTURA/ ya no es la foto del código que hay: regenerarlo (ver «USO» de la herramienta).
        self.assertEqual([], S.comprobar_foto(INFORME.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
