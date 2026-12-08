# -*- coding: utf-8 -*-
"""Ensayo en CI del histórico de P00 Campaña con R2 simulado: el producto del paso A llega a R2 y no queda artefacto de Actions.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-05 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: tema 6 (orden D-286, tarea B), criterio «un ensayo en CI por familia con R2 simulado». Ejecuta el bloque `run:` REAL de
  los tres jobs del histórico de `p00-campana.yml` bajo `bash -eo pipefail`, con la `aws` de prueba de `test_t598b_producto_r2`
  (un directorio hace de bucket), y comprueba la clave, la identidad (sha256 del índice canónico) y el caso de salida vacía.
"""
from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

from tests.test_t598b_producto_r2 import FAKE_AWS

ROOT = Path(__file__).resolve().parents[2]
JOBS = ("historico_prueba", "historico", "historico_2")
RUN = "50000000001"


def _pasos():
    doc = yaml.safe_load((ROOT / ".github/workflows/p00-campana.yml").read_text(encoding="utf-8"))
    for j in JOBS:
        pasos = [s for s in doc["jobs"][j]["steps"] if "producto_r2.py subir" in str(s.get("run", ""))]
        yield j, pasos


class HistoricoARe2(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        b = self.tmp / "bin"
        b.mkdir()
        (b / "aws").write_text(FAKE_AWS, encoding="utf-8")
        (b / "aws").chmod((b / "aws").stat().st_mode | stat.S_IEXEC)
        self.bucket = self.tmp / "bucket"
        self.bucket.mkdir()
        self.env = dict(os.environ, PATH=f"{b}:{os.environ['PATH']}", FAKE_BUCKET=str(self.bucket), AWS_ACCESS_KEY_ID="k",
                        AWS_SECRET_ACCESS_KEY="s", R2_ACCOUNT_ID="a", R2_BUCKET="b", GITHUB_RUN_ID=RUN, GITHUB_OUTPUT=os.devnull)

    def _ejecutar(self, paso: dict, salida: Path, clave: str, terr: str) -> subprocess.CompletedProcess:
        env = dict(self.env, PRODUCTO=paso["env"]["PRODUCTO"].replace("${{ matrix.clave }}", clave)
                   .replace("${{ matrix.territorio }}", terr), PRODUCTO_RUTA=str(salida))
        return subprocess.run(["bash", "-eo", "pipefail", "-c", paso["run"]], cwd=ROOT, env=env, capture_output=True, text=True)

    def test_los_tres_jobs_suben_a_r2_en_cualquier_caso_y_no_a_actions(self):
        for j, pasos in _pasos():
            self.assertEqual(1, len(pasos), j)
            self.assertIn("always()", str(pasos[0].get("if")), j)
            self.assertNotIn("upload-artifact", json.dumps(pasos[0]), j)

    def test_producto_llega_a_r2_con_identidad_y_clave_del_run(self):
        for j, pasos in _pasos():
            salida = self.tmp / j
            (salida / "202311" / "nac22").mkdir(parents=True)
            (salida / "202311" / "nac22" / "reconciliacion.json").write_text('{"ok": true}\n', encoding="utf-8")
            (salida / "PUERTA_nac22_202311.json").write_text("{}\n", encoding="utf-8")
            r = self._ejecutar(pasos[0], salida, "202311", "nac22")
            self.assertEqual(0, r.returncode, r.stdout + r.stderr)
            clave = f"ci-productos/territorial/{RUN}/ddd-historico-202311-nac22.tar.gz"
            self.assertTrue((self.bucket / clave).exists(), j)
            meta = json.loads((self.bucket / (clave + ".meta")).read_text())
            self.assertRegex(meta["identidad"], r"^[0-9a-f]{64}$")
            self.assertIn("PRODUCTO_R2", r.stdout + r.stderr)

    def test_salida_vacia_solo_avisa_y_no_escribe(self):
        for j, pasos in _pasos():
            vacia = self.tmp / ("v" + j)
            vacia.mkdir()
            r = self._ejecutar(pasos[0], vacia, "202311", "nac22")
            self.assertEqual(0, r.returncode, r.stdout + r.stderr)
            self.assertEqual([], [p for p in self.bucket.rglob("*") if p.is_file()], j)

    def test_control_negativo_r2_caido_falla_el_paso(self):
        j, pasos = next(_pasos())
        salida = self.tmp / "c"
        salida.mkdir()
        (salida / "x.json").write_text("{}", encoding="utf-8")
        env_roto = dict(self.env, FALLA_TAR="1")
        paso = pasos[0]
        env = dict(env_roto, PRODUCTO="ddd-historico-202311-nac22", PRODUCTO_RUTA=str(salida))
        r = subprocess.run(["bash", "-eo", "pipefail", "-c", paso["run"]], cwd=ROOT, env=env, capture_output=True, text=True)
        self.assertNotEqual(0, r.returncode)


if __name__ == "__main__":
    unittest.main()
