#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-746b (P00 1.5.2): con la publicación fallida, el job `resultado` registra el estado de la campaña y DESPUÉS sale en rojo.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-06 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)

Ejecuta de verdad el `run:` del paso «Resultado de la campaña» con un `python3` de pruebas en el PATH (registra sus llamadas y sale con el código que se
le dé). Comprueba las dos cosas de la decisión del Planificador: (1) `campana_estado.py resultado --almacen r2` se ejecuta SIEMPRE, también cuando
`publicar` falló; (2) con `publicar` fallido el job sale 1 y lo dice en el resumen. Controles negativos: publicación en verde (0), el estado rojo
sigue propagando su código, un cierre que no terminó sigue fallando y los casos anteriores (sin lanzar, comprobación roja) no cambian.
"""
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WF = yaml.safe_load((ROOT / ".github/workflows/p00-campana.yml").read_text(encoding="utf-8"))
RUN = next(s for s in WF["jobs"]["resultado"]["steps"] if s.get("name") == "Resultado de la campaña")["run"]
BASE = {"COMPROBAR": "success", "LANZAR": "true", "CIERRE_MAIN": "success", "CIERRE_RAMA": "skipped", "PUBLICAR": "success",
        "HISTORICO": "false", "MODO_BOTON": "Comprobar y lanzar", "RECUPERAR": "false", "GITHUB_RUN_ID": "123"}


def correr(rc_estado=0, **estado):
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        falso = t / "bin" / "python3"
        falso.parent.mkdir()
        falso.write_text('#!/bin/sh\necho "$@" >> "$LLAMADAS"\nexit "${RC_ESTADO:-0}"\n', encoding="utf-8")
        falso.chmod(falso.stat().st_mode | stat.S_IEXEC)
        env = {**os.environ, **BASE, **estado, "PATH": f"{falso.parent}:{os.environ['PATH']}", "LLAMADAS": str(t / "llamadas"),
               "RC_ESTADO": str(rc_estado), "GITHUB_STEP_SUMMARY": str(t / "resumen.md")}
        r = subprocess.run(["bash", "-eo", "pipefail", "-c", RUN], capture_output=True, text=True, env=env, cwd=ROOT)
        llamadas = (t / "llamadas").read_text(encoding="utf-8").splitlines() if (t / "llamadas").exists() else []
        resumen = (t / "resumen.md").read_text(encoding="utf-8") if (t / "resumen.md").exists() else ""
        return r, llamadas, resumen


class Resultado(unittest.TestCase):
    def test_publicacion_fallida_registra_el_estado_y_sale_en_rojo(self):
        r, llamadas, resumen = correr(PUBLICAR="failure")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(len(llamadas), 1, llamadas)  # el estado se registró ANTES de salir
        self.assertIn("campana_estado.py resultado --almacen r2 --campana 123", llamadas[0])
        self.assertIn("La publicación falló", r.stdout)
        self.assertIn("Publicación fallida", resumen)

    def test_publicacion_fallida_con_estado_rojo_sale_en_rojo_y_lo_registra(self):
        r, llamadas, _ = correr(rc_estado=1, PUBLICAR="failure")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(len(llamadas), 1)

    def test_publicacion_en_verde_sale_0_y_registra_el_estado(self):
        r, llamadas, resumen = correr()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(llamadas), 1)
        self.assertNotIn("Publicación fallida", resumen)

    def test_estado_rojo_sigue_propagando_su_codigo(self):
        r, llamadas, _ = correr(rc_estado=1)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(len(llamadas), 1)

    def test_cierre_sin_terminar_sigue_fallando(self):
        r, _, _ = correr(CIERRE_MAIN="failure", CIERRE_RAMA="skipped")
        self.assertEqual(r.returncode, 1)
        self.assertIn("El cierre no terminó en verde", r.stdout)

    def test_casos_anteriores_no_cambian(self):
        r, llamadas, _ = correr(LANZAR="false", PUBLICAR="failure")  # solo comprobar: sin cadena ni cierre, no mira la publicación
        self.assertEqual(r.returncode, 0)
        self.assertEqual(llamadas, [])
        r, llamadas, _ = correr(COMPROBAR="failure")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(llamadas, [])


if __name__ == "__main__":
    unittest.main()
