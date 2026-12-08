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
        self.assertIn("motor/herramientas/reagregar_votos_aut.py", TEXTO)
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

    def _correr_encadenado(self, rc_herramienta, instala):
        """Ejecuta de verdad los pasos «Reagregar», «Registrar» y «Resultado» sobre un repositorio temporal con un origin local: `python3` es un doble que (si `instala`) deja un fichero
        nuevo bajo datos/resultados/doble_vuelta_autonomicas y sale con `rc_herramienta`. Aplica la semántica de GitHub: un paso corre si los anteriores terminaron bien (o su `if` lo permite)."""
        import os
        import stat
        import subprocess
        import tempfile
        pasos = {x["name"].split(" (")[0]: x for x in JOB["steps"] if "name" in x}
        reag, reg, res = pasos["Reagregar los votos"], pasos["Registrar los votos en main"], pasos["Resultado de la reagregación"]
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            origen, trabajo = t / "origin.git", t / "w"
            git = lambda *a, cwd=None: subprocess.run(["git", *a], cwd=cwd or trabajo, check=True, capture_output=True, text=True)  # noqa: E731
            subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origen)], check=True)
            git("clone", "-q", str(origen), str(trabajo), cwd=t)
            git("config", "user.name", "t"); git("config", "user.email", "t@t")  # noqa: E702
            (trabajo / "datos/resultados/doble_vuelta_autonomicas").mkdir(parents=True)
            (trabajo / "datos/resultados/doble_vuelta_autonomicas/previo.txt").write_text("previo\n")
            git("add", "-A"); git("commit", "-q", "-m", "base"); git("push", "-q", "origin", "HEAD:main")  # noqa: E702
            falso = t / "bin/python3"
            falso.parent.mkdir()
            nuevo = "datos/resultados/doble_vuelta_autonomicas/aut12/instalado.txt"
            falso.write_text(f'#!/bin/sh\n{"mkdir -p $(dirname " + nuevo + ") && echo ok > " + nuevo if instala else ":"}\nexit {rc_herramienta}\n')
            falso.chmod(falso.stat().st_mode | stat.S_IEXEC)
            salida_gh = t / "gh_output"
            base = {**os.environ, "PATH": f"{falso.parent}:{os.environ['PATH']}", "GITHUB_OUTPUT": str(salida_gh), "RUNNER_TEMP": str(t), "ITEMS": "aut02:2,aut12:2"}
            correr = lambda paso, **extra: subprocess.run(["bash", "-c", paso["run"]], cwd=trabajo, env={**base, **extra}, capture_output=True, text=True)  # noqa: E731
            r1 = correr(reag)
            rc_salida = dict(l.split("=", 1) for l in salida_gh.read_text().split()) if salida_gh.exists() else {}
            r2 = correr(reg) if r1.returncode == 0 else None  # sin `if:` propio: corre solo si el paso anterior terminó bien
            r3 = correr(res, RC_REAGREGAR=rc_salida.get("rc", ""))  # `if: !cancelled()`: corre siempre
            en_origin = git("show", "origin/main:" + nuevo, cwd=trabajo).stdout if (r2 and r2.returncode == 0 and git("fetch", "-q", "origin", "main") is not None and subprocess.run(["git", "cat-file", "-e", "origin/main:" + nuevo], cwd=trabajo).returncode == 0) else None
            return r1, r2, r3, rc_salida, en_origin

    def test_fallo_parcial_registra_lo_instalado_y_el_job_termina_rojo(self):
        """aut12 se instaló y aut02 falló (rc 1): el paso de la herramienta NO corta el job, lo instalado llega a main y el último paso deja el job rojo."""
        r1, r2, r3, salida, en_origin = self._correr_encadenado(1, instala=True)
        self.assertEqual((r1.returncode, salida["rc"]), (0, "1"), r1.stderr)
        self.assertIsNotNone(r2, "el registro debe correr aunque falle un par")
        self.assertEqual(r2.returncode, 0, r2.stderr)
        self.assertEqual(en_origin, "ok\n", "lo instalado se registró en main")
        self.assertEqual(r3.returncode, 1)
        self.assertIn("Algún par no se regeneró", r3.stdout)

    def test_todo_bien_registra_y_el_job_termina_verde(self):
        r1, r2, r3, salida, en_origin = self._correr_encadenado(0, instala=True)
        self.assertEqual((r1.returncode, salida["rc"], r2.returncode, r3.returncode), (0, "0", 0, 0))
        self.assertEqual(en_origin, "ok\n")

    def test_fallo_sin_nada_instalado_no_registra_y_el_job_termina_rojo(self):
        r1, r2, r3, salida, en_origin = self._correr_encadenado(1, instala=False)
        self.assertEqual(salida["rc"], "1")
        self.assertIn("Votos sin cambios", r2.stdout)
        self.assertIsNone(en_origin)
        self.assertEqual(r3.returncode, 1)

    def test_el_paso_final_corre_siempre_y_falla_si_no_hay_codigo(self):
        paso = next(x for x in JOB["steps"] if x.get("name", "").startswith("Resultado de la reagregación"))
        self.assertEqual(paso["if"], "${{ !cancelled() }}")
        self.assertEqual(paso["env"]["RC_REAGREGAR"], "${{ steps.reagregar.outputs.rc }}")
        self.assertEqual(next(x for x in JOB["steps"] if x.get("name", "").startswith("Reagregar los votos"))["id"], "reagregar")

    def test_deshacer_quita_exactamente_la_accion_y_el_job_y_falla_si_faltan(self):
        sin = _t747a.deshacer(WF)
        self.assertNotIn("reagregar_votos_aut", sin["jobs"])
        self.assertNotIn(_t747a.ACCION, (sin.get("on") or sin[True])["workflow_dispatch"]["inputs"]["accion"]["options"])
        with self.assertRaises(AssertionError):
            _t747a.deshacer(sin)


if __name__ == "__main__":
    unittest.main()
