#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: contrato del Worker de página 404 (T-661, D-262)
VERSIÓN: 1.0.0
FECHA: 2026-12-02
ESTADO: candidato
ANTERIOR: ninguna
FUNCIÓN: ejecuta las pruebas node del Worker y comprueba que no registra ni usa datos personales.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path

W = Path(__file__).resolve().parents[1] / "web/workers" / "pagina_404"
PROHIBIDO = re.compile(r"console\.|cookie|localStorage|CF-Connecting-IP|User-Agent|Referer\b|X-Forwarded", re.I)


class WorkerPagina404(unittest.TestCase):
    def test_sin_logs_ni_datos_personales(self):
        js = re.sub(r"(?m)^\s*//.*$", "", (W / "worker.js").read_text(encoding="utf-8"))
        js = js.replace("Set-Cookie", "")
        self.assertIsNone(PROHIBIDO.search(js), PROHIBIDO.search(js))

    def test_observabilidad_apagada_y_sin_desplegar(self):
        t = (W / "wrangler.toml").read_text(encoding="utf-8")
        self.assertRegex(t, r"(?s)\[observability\]\s*enabled\s*=\s*false")
        self.assertNotRegex(t, r"(?m)^routes\s*=")  # la ruta la pone el propietario al cortar

    @unittest.skipUnless(shutil.which("node"), "node no disponible")
    def test_pruebas_node(self):
        r = subprocess.run(["node", "--test", "prueba.mjs"], cwd=W, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
