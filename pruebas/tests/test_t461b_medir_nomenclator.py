# -*- coding: utf-8 -*-
"""T-461b: `descubrir` mide como página un PDF grande del Ministerio de Justicia (tope_pagina) sin red.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-14 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: fijar la huella del nomenclátor de partidos judiciales antes de pasarlo al modo URL directa.
"""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import espejo_fuente_oficial as ef  # noqa: E402

CLAVE = "nomenclator-partidos-judiciales"


class MedirNomenclator(unittest.TestCase):
    def test_mide_pdf_mayor_de_2_mb(self):
        datos = b"%PDF-1.7\n" + b"x" * 3_000_000
        with tempfile.TemporaryDirectory() as t:
            r = ef.descubrir(CLAVE, Path(t), peticion=lambda u, tope: (200, {"content-type": "application/pdf"}, datos[: tope + 1]))
        p = r["paginas"][0]
        self.assertEqual(p["estado"], 200)
        self.assertEqual(p["bytes"], len(datos))
        self.assertFalse(p["truncada"])
        self.assertEqual(p["sha256"], hashlib.sha256(datos).hexdigest())

    def test_host_declarado(self):
        e = json.loads((ROOT / "motor/configuracion/espejos_fuentes_oficiales.json").read_text(encoding="utf-8"))["espejos"][CLAVE]
        self.assertEqual(e["hosts_permitidos"], ["www.mjusticia.gob.es"])
        self.assertNotIn("url", e)


if __name__ == "__main__":
    unittest.main()
