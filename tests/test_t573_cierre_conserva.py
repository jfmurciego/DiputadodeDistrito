# -*- coding: utf-8 -*-
"""T-573 PR-2: el cierre de la ejecución completa deja la copia durable del producto territorial en R2.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-11-30 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: criterio 2 del diseño de T-573 (#1078). Falla si desaparece el job que guarda el producto territorial y su
auditoría tras la puerta de certificación, si cambia de qué depende, si deja de usar el entorno con las claves de R2,
si no comprueba las claves antes de subir o si la llamada a `almacen_m06_r2 conservar` cambia de artefactos.
"""
from __future__ import annotations

import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github" / "workflows" / "ejecucion-completa-proyecto.yml"
JOB = "conservar_producto_territorial"


class CierreConservaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jobs = yaml.safe_load(WF.read_text(encoding="utf-8"))["jobs"]

    def _job(self):
        self.assertIn(JOB, self.jobs, "la ejecución completa ya no guarda la copia durable del producto territorial")
        return self.jobs[JOB]

    def test_depende_de_generar_y_de_la_puerta_certificada(self):
        job = self._job()
        self.assertTrue({"generar", "puerta_02"} <= set(job["needs"]))
        cond = job["if"]
        for parte in ("needs.generar.result == 'success'", "needs.puerta_02.result == 'success'",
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
        self.assertEqual(2, len(pasos))
        claves, conservar = pasos
        self.assertIn("CONSERVAR_SIN_CLAVES_R2", claves["run"])
        self.assertIn("exit 1", claves["run"])
        self.assertIn("python -m herramientas.almacen_m06_r2 conservar", conservar["run"])
        self.assertIn('--run-id "$GITHUB_RUN_ID"', conservar["run"])
        env = conservar["env"]
        self.assertEqual("ddd-state-${{ github.run_id }}-M06${{ needs.planificar.outputs.artifact_suffix }}", env["ESTADO"])
        self.assertEqual("ddd-audit-${{ github.run_id }}${{ needs.planificar.outputs.artifact_suffix }}", env["AUDITORIA"])
        for arg in ('--estado "$ESTADO"', '--auditoria "$AUDITORIA"'):
            self.assertIn(arg, conservar["run"])

    def test_los_nombres_coinciden_con_los_que_certifica_la_puerta(self):
        puerta = self.jobs["puerta_02"]["with"]
        self.assertIn("format('ddd-state-{0}-M06{1}', github.run_id, needs.planificar.outputs.artifact_suffix)",
                      puerta["artifact_name"])
        self.assertIn("format('ddd-audit-{0}{1}', github.run_id, needs.planificar.outputs.artifact_suffix)",
                      puerta["audit_artifact_name"])


if __name__ == "__main__":
    unittest.main()
