# -*- coding: utf-8 -*-
"""T-573 PR-2: el cierre de la ejecución completa deja la copia durable del producto territorial en R2.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.2 · FECHA: 2026-12-02 · ESTADO: candidato
CAMBIOS 1.1.2: T-598b: `conservar` llama a `producto_r2.py conservar` (copia en R2 lo que P20 escribió en R2; sin leer Actions).
ANTERIOR (1.1.1): archivo/legacy/tests/test_t573_cierre_conserva_v1.1.1_20261202.py
CAMBIOS 1.1.1: T-591a-3c: la 00 y la Legislatura se borran; sus aserciones se retiran con gemelo o motivo (ver documentacion/registro).
ANTERIOR: archivo/legacy/tests/test_t573_cierre_conserva_v1.1.0_20261201.py
CAMBIOS: 1.1.0: T-628 (decisión 5 del Planificador): `CierreConservaP00Tests`, gemelo en la cadena de P00 Campaña
  (`p00-cadena.yml`, job `conservar`) de las mismas siete comprobaciones; los nombres llevan el namespace de la cadena.
  La clase de la 00 sigue igual mientras el fichero exista.
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: criterio 2 del diseño de T-573 (#1078). Falla si desaparece el job que guarda el producto territorial y su
auditoría tras la puerta de certificación, si cambia de qué depende, si deja de usar el entorno con las claves de R2,
si no comprueba las claves antes de subir o si la llamada a `almacen_m06_r2 conservar` cambia de artefactos.
"""
from __future__ import annotations

from tests._t655 import con as _con_puerta  # T-655: las puertas son pasos con la acción compuesta
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WF = ROOT / ".github" / "workflows" / "p00-cadena.yml"  # T-591a-3c: la 00 se retiró; queda la cadena de la P00
JOB = "conservar"


class _CierreConserva:
    """Comprobaciones comunes (T-573). T-591a-3c: la clase de la 00 se retira; gemelo: CierreConservaP00Tests."""
    WF, JOB, GENERAR, PLAN = WF, JOB, "generar", "planificar"
    ESTADO = "ddd-state-${{ github.run_id }}-M06${{ needs.planificar.outputs.artifact_suffix }}"
    AUDITORIA = "ddd-audit-${{ github.run_id }}${{ needs.planificar.outputs.artifact_suffix }}"
    PUERTA_ESTADO = "format('ddd-state-{0}-M06{1}', github.run_id, needs.planificar.outputs.artifact_suffix)"
    PUERTA_AUDITORIA = "format('ddd-audit-{0}{1}', github.run_id, needs.planificar.outputs.artifact_suffix)"

    @classmethod
    def setUpClass(cls):
        cls.jobs = yaml.safe_load(cls.WF.read_text(encoding="utf-8"))["jobs"]

    def _job(self):
        self.assertIn(self.JOB, self.jobs, f"{self.WF.name} ya no guarda la copia durable del producto territorial")
        return self.jobs[self.JOB]

    def test_depende_de_generar_y_de_la_puerta_certificada(self):
        job = self._job()
        self.assertTrue({self.GENERAR, "puerta_02"} <= set(job["needs"]))
        cond = job["if"]
        for parte in (f"needs.{self.GENERAR}.result == 'success'", "needs.puerta_02.result == 'success'",
                      "needs.puerta_02.outputs.decision == 'VALIDADO'", "github.event_name != 'pull_request'"):
            self.assertIn(parte, cond)

    def test_entorno_publicacion_y_permisos_minimos(self):
        job = self._job()
        self.assertEqual("publicacion", job["environment"])
        self.assertEqual({"contents": "read", "actions": "read"}, job["permissions"])
        for var in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "R2_ACCOUNT_ID", "R2_BUCKET"):
            self.assertIn(var, job["env"])

    def test_comprueba_las_claves_y_luego_conserva_estado_y_auditoria(self):
        pasos = [p for p in self._job()["steps"] if "run" in p]
        self.assertEqual(2, len(pasos))  # validar y conservar
        claves, conservar = pasos
        self.assertIn("CONSERVAR_SIN_CLAVES_R2", claves["run"])
        self.assertIn("exit 1", claves["run"])
        self.assertIn("python3 motor/herramientas/producto_r2.py conservar", conservar["run"])  # T-598b
        self.assertIn('--run "$GITHUB_RUN_ID"', conservar["run"])
        env = conservar["env"]
        self.assertEqual(self.ESTADO, env["ESTADO"])
        self.assertEqual(self.AUDITORIA, env["AUDITORIA"])
        for arg in ('--estado "$ESTADO"', '--auditoria "$AUDITORIA"'):
            self.assertIn(arg, conservar["run"])

    def test_checkout_sin_credenciales_persistidas(self):
        checkout = [p for p in self._job()["steps"] if str(p.get("uses", "")).startswith("actions/checkout@")]
        self.assertEqual(1, len(checkout))
        self.assertIs(False, checkout[0]["with"]["persist-credentials"])

    def _ejecutar(self, env_extra: dict) -> tuple[subprocess.CompletedProcess, Path]:
        """Ejecuta de verdad los dos bloques `run:` con `bash -eo pipefail`, con `aws` y `python` falsos en el PATH."""
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(tmp))
        log = tmp / "python.args"
        for nombre, cuerpo in (("aws", "exit 0"), ("python", f'printf "%s\\n" "$@" > "{log}"'),
                               ("python3", f'printf "%s\\n" "$@" > "{log}"')):
            f = tmp / nombre
            f.write_text(f"#!/bin/bash\n{cuerpo}\n")
            f.chmod(f.stat().st_mode | stat.S_IEXEC)
        pasos = [p for p in self._job()["steps"] if "run" in p]
        env = {"PATH": f"{tmp}:/usr/bin:/bin", "GITHUB_REPOSITORY": "o/r", "GITHUB_RUN_ID": "123", "GITHUB_SHA": "abc",
               "AWS_ACCESS_KEY_ID": "k", "AWS_SECRET_ACCESS_KEY": "s", "R2_ACCOUNT_ID": "a", "R2_BUCKET": "b",
               "ESTADO": "ddd-state-123-M06", "AUDITORIA": "ddd-audit-123", "TERRITORIO": "nac51", "EDICION": "2025"}
        env.update(env_extra)
        res = None
        for paso in pasos:
            res = subprocess.run(["bash", "-eo", "pipefail", "-c", paso["run"]], env=env, capture_output=True, text=True)
            if res.returncode:
                break
        return res, log

    def test_los_bloques_run_pasan_con_las_variables(self):
        res, log = self._ejecutar({})
        self.assertEqual(0, res.returncode, res.stdout + res.stderr)
        self.assertEqual(["motor/herramientas/producto_r2.py", "conservar", "--run", "123",
                          "--estado", "ddd-state-123-M06", "--auditoria", "ddd-audit-123", "--territorio", "nac51",
                          "--edicion", "2025", "--commit", "abc"], log.read_text().splitlines())

    def test_una_clave_vacia_falla_con_conservar_sin_claves_r2(self):
        for var in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "R2_ACCOUNT_ID", "R2_BUCKET"):
            with self.subTest(var=var):
                res, log = self._ejecutar({var: ""})
                self.assertNotEqual(0, res.returncode)
                self.assertIn("CONSERVAR_SIN_CLAVES_R2", res.stdout)
                self.assertFalse(log.exists(), "no debe llegar a conservar")

    def test_los_nombres_coinciden_con_los_que_certifica_la_puerta(self):
        puerta = _con_puerta(self.jobs["puerta_02"])
        self.assertIn(self.PUERTA_ESTADO, puerta["artifact_name"])
        self.assertIn(self.PUERTA_AUDITORIA, puerta["audit_artifact_name"])


class CierreConservaP00Tests(_CierreConserva, unittest.TestCase):
    """T-628: el mismo job en la cadena de P00 Campaña (archivar en origen, lección T-67)."""
    WF, JOB, GENERAR, PLAN = ROOT / ".github" / "workflows" / "p00-cadena.yml", "conservar", "p20", "plan"
    ESTADO = "ddd-state-${{ github.run_id }}-M06-${{ needs.plan.outputs.ns }}"
    AUDITORIA = "ddd-audit-${{ github.run_id }}-${{ needs.plan.outputs.ns }}"
    PUERTA_ESTADO = "format('ddd-state-{0}-M06-{1}', github.run_id, needs.plan.outputs.ns)"
    PUERTA_AUDITORIA = "format('ddd-audit-{0}-{1}', github.run_id, needs.plan.outputs.ns)"

    def test_entorno_publicacion_y_permisos_minimos(self):  # en la cadena, los secretos de R2 van en cada paso
        job = self._job()
        self.assertEqual("publicacion", job["environment"])
        self.assertEqual({"contents": "read", "actions": "read"}, job["permissions"])
        self.assertNotIn("env", job)
        for paso in [p for p in job["steps"] if "run" in p]:
            for var in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "R2_ACCOUNT_ID", "R2_BUCKET"):
                self.assertIn(var, paso["env"], paso["name"])

    def test_control_negativo_sin_el_job_falla(self):
        import copy
        jobs = copy.deepcopy(self.jobs)
        del jobs[self.JOB]
        t = CierreConservaP00Tests("test_depende_de_generar_y_de_la_puerta_certificada")
        t.jobs = jobs
        with self.assertRaises(AssertionError):
            t.test_depende_de_generar_y_de_la_puerta_certificada()



class ConservarEnUnRunDeCampana(unittest.TestCase):
    """T-628: en P00 Campaña la matriz comparte run; con más de 100 artefactos, `conservar` los busca por nombre."""

    def _conservar(self, muchos: int):
        import hashlib
        from herramientas import almacen_m06_r2 as am
        zips = {11: b"estado", 12: b"auditoria"}
        nombres = {11: "ddd-state-9-M06-campaign-9-1--01--nac43", 12: "ddd-audit-9-campaign-9-1--01--nac43"}
        propios = [{"id": i, "name": n, "expired": False, "digest": "sha256:" + hashlib.sha256(zips[i]).hexdigest()}
                   for i, n in nombres.items()]
        ajenos = [{"id": 1000 + i, "name": f"ddd-state-9-M06-campaign-9-1--01--otro{i}", "expired": False, "digest": "x"}
                  for i in range(muchos)]
        todos = ajenos + propios

        def api(path):  # como la API: sin `name`, solo la primera página de 100
            from urllib.parse import parse_qs, urlparse
            q = parse_qs(urlparse(path).query)
            if "name" in q:
                return {"artifacts": [a for a in todos if a["name"] == q["name"][0]]}
            return {"artifacts": todos[:100]}

        subidos = {}
        with tempfile.TemporaryDirectory() as td:
            man, fallos = am.conservar("o/r", 9, nombres[11], nombres[12], Path(td), api=api,
                                       download=lambda p, t, r: t.write_bytes(zips[int(p.split("/")[-2])]),
                                       r2_sha=lambda k: subidos.get(k), r2_subir=lambda k, f, sha, **kw: subidos.__setitem__(k, sha),
                                       territorio="nac43", edicion="2025", commit="c")
        return man, fallos

    def test_con_150_artefactos_en_el_run_encuentra_los_suyos(self):
        man, fallos = self._conservar(150)
        self.assertEqual(0, fallos)
        self.assertEqual("nac43", man["territorio"])

    def test_control_negativo_buscando_en_la_primera_pagina_no_los_encontraria(self):
        from herramientas import almacen_m06_r2 as am
        import inspect
        fuente = inspect.getsource(am.conservar)
        self.assertIn("artifacts?name={quote(nombre)}", fuente)
        self.assertNotIn('artifacts?per_page=100") or {}).get("artifacts")', fuente)


if __name__ == "__main__":
    unittest.main()
