#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-747a (p70-archivo 1.6.0): la acción «P77 Reagregar votos aut con el mapa vigente» y su job `reagregar_votos_aut` hacen solo lo que dicen.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-06 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)

Lee el workflow sin ejecutarlo. Fija: una sola acción y un solo job; entorno `registro` (app de registro + llaves de R2 de solo lectura aprobadas);
el valor del formulario llega por `env`, nunca dentro del script; solo escribe bajo datos/resultados/doble_vuelta_autonomicas y en main; no sube nada a R2;
el deshacer de T-747a falla si falta la acción o el job (control negativo).
"""
import unittest
from pathlib import Path

import yaml

from tests import _t747a

ROOT = Path(__file__).resolve().parents[1]
WF = yaml.safe_load((ROOT / ".github/workflows/p70-archivo.yml").read_text(encoding="utf-8"))
JOB = WF["jobs"]["reagregar_votos_aut"]
TEXTO = "\n".join(paso.get("run", "") for paso in JOB["steps"])  # los scripts tal cual, sin el plegado de yaml.dump


class JobP77(unittest.TestCase):
    def test_una_accion_y_un_job(self):
        on = WF.get("on") or WF[True]
        self.assertEqual(on["workflow_dispatch"]["inputs"]["accion"]["options"].count(_t747a.ACCION), 1)
        self.assertEqual([j for j, d in WF["jobs"].items() if _t747a.ACCION in str(d.get("if"))], ["reagregar_votos_aut"])

    def test_entorno_registro_y_permisos_minimos(self):
        self.assertEqual(JOB["environment"], "registro")
        self.assertEqual(JOB["permissions"], {"contents": "write"})
        self.assertEqual(JOB["concurrency"]["group"], "reagregar-votos-aut")
        self.assertEqual(JOB["concurrency"]["queue"], "max")

    def test_el_formulario_llega_por_env_no_dentro_del_script(self):
        self.assertEqual(JOB["env"]["ITEMS"], "${{ inputs.territorios }}")
        for paso in JOB["steps"]:
            self.assertNotIn("inputs.", paso.get("run", ""), paso.get("name"))

    def test_solo_lee_r2_y_solo_escribe_votos_en_main(self):
        for escritura in ("aws s3 cp", "aws s3 sync", "aws s3 rm", "subir_", "producto_ci_r2", "fuente_r2.py subir"):
            self.assertNotIn(escritura, TEXTO)
        self.assertIn("herramientas/reagregar_votos_aut.py", TEXTO)
        self.assertEqual(TEXTO.count("git add "), 1)
        self.assertIn("git add datos/resultados/doble_vuelta_autonomicas", TEXTO)
        self.assertIn("git push origin HEAD:main", TEXTO)

    def test_validacion_estricta_de_los_pares_ejecutada_de_verdad(self):
        import os
        import subprocess
        paso = next(s for s in JOB["steps"] if s.get("name") == "Validar configuración de R2")["run"]
        env = {**os.environ, "AWS_ACCESS_KEY_ID": "x", "AWS_SECRET_ACCESS_KEY": "x", "R2_ACCOUNT_ID": "x", "R2_BUCKET": "x"}
        for items, rc in (("aut02:47557396352", 0), ("aut02:47557396352,aut07:47557396352", 0), ("aut02:47557396352 aut12:5", 0),
                          ("", 1), (" , ", 1), ("nac01:5", 1), ("aut02:", 1), ("aut02:5x", 1), ("aut02:47557396352,xx", 1), ("aut02:٣٣", 1), ("aut*", 1), ("aut02:5;ls", 1)):
            r = subprocess.run(["bash", "-eo", "pipefail", "-c", paso], capture_output=True, text=True, env={**env, "ITEMS": items})
            self.assertEqual(r.returncode, rc, (items, r.stdout, r.stderr))

    def test_deshacer_quita_exactamente_la_accion_y_el_job_y_falla_si_faltan(self):
        sin = _t747a.deshacer(WF)
        self.assertNotIn("reagregar_votos_aut", sin["jobs"])
        self.assertNotIn(_t747a.ACCION, (sin.get("on") or sin[True])["workflow_dispatch"]["inputs"]["accion"]["options"])
        with self.assertRaises(AssertionError):
            _t747a.deshacer(sin)


if __name__ == "__main__":
    unittest.main()
