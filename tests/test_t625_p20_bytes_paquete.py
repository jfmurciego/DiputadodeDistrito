"""T-625: P20 compara el sha256 de los bytes del paquete de fuentes con su digest antes de usarlo.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
FECHA: 2026-12-01
ESTADO: candidato
QUÉ PRUEBA: ejecuta el paso real «Resolver paquete territorial preparado» de p20-distritos.yml bajo `bash -eo pipefail`
  (como `shell: bash` en Actions) con un `gh` falso que sirve el ZIP del artefacto desde un directorio temporal:
  1. paquete alterado (bytes distintos del digest declarado) → 52;
  2. lo mismo con CHECKPOINT_RUN_ID → 52 (antes salía con 0 sin mirar nada);
  3. paquete correcto → 0 y salidas run_id/artifact_name; con checkpoint, 0 y salidas vacías.
  El digest esperado es un literal fijado aquí (sha256 de los bytes que se declaran), no se recalcula como el código.
  Nada escribe en territorios/: todo va a directorios temporales.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/p20-distritos.yml"
RUN_ID = "4242"
NAME = "ddd-source-package-aut17-2025-prueba"

FAKE_GH = r'''#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
if args[:1] != ["api"]:
    sys.exit("gh falso: solo api")
ruta = args[-1]
if "/actions/runs/" in ruta and "/artifacts" in ruta:
    print(json.dumps({"total_count": 1, "artifacts": [{"id": 77, "name": os.environ["FAKE_NAME"], "expired": False,
                                                       "digest": os.environ.get("FAKE_DIGEST", "")}]}))
elif ruta.endswith("/actions/artifacts/77/zip"):
    sys.stdout.buffer.write(open(os.environ["FAKE_ZIP"], "rb").read())
else:
    sys.exit("HTTP 404: Not Found (gh falso: " + ruta + ")")
'''


def _paso() -> str:
    doc = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    for job in doc["jobs"].values():
        for step in job.get("steps") or []:
            if step.get("id") == "source_package":
                return step["run"]
    raise AssertionError("paso source_package ausente")


def _zip_de(directorio: Path, extra: bytes | None = None) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(p for p in directorio.rglob("*") if p.is_file()):
            info = zipfile.ZipInfo(f.relative_to(directorio).as_posix(), date_time=(2026, 12, 1, 0, 0, 0))
            zf.writestr(info, f.read_bytes())
        if extra is not None:
            zf.writestr(zipfile.ZipInfo("nota.txt", date_time=(2026, 12, 1, 0, 0, 0)), extra)
    return out.getvalue()


@unittest.skipUnless(shutil.which("jq"), "el paso usa jq")
class P20BytesPaquete(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from tests.test_preparacion_fuentes_reutilizacion import build_package

        cls.td = tempfile.TemporaryDirectory(prefix="ddd_t625_")
        base = Path(cls.td.name)
        paquete = build_package(base / "paquete", territory="aut17", edition=2025,
                                population_year=2023, section_year=2023)
        cls.bueno = base / "bueno.zip"
        cls.bueno.write_bytes(_zip_de(paquete))
        # Alterado: mismo contenido válido más un fichero; la validación de contenido lo aceptaría.
        cls.alterado = base / "alterado.zip"
        cls.alterado.write_bytes(_zip_de(paquete, extra=b"manipulado"))
        bin_dir = base / "bin"
        bin_dir.mkdir()
        gh = bin_dir / "gh"
        gh.write_text(FAKE_GH.replace("/usr/bin/env python3", sys.executable), encoding="utf-8")
        gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
        cls.bin = bin_dir
        cls.script = _paso()

    @classmethod
    def tearDownClass(cls):
        cls.td.cleanup()

    def _ejecutar(self, *, zip_servido: Path, digest_declarado: str, checkpoint: str = "") -> tuple[int, dict, str]:
        with tempfile.TemporaryDirectory(prefix="ddd_t625_run_") as td:
            salida = Path(td) / "output"
            salida.touch()
            env = {**os.environ,
                   "PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}",
                   "GITHUB_OUTPUT": str(salida), "GITHUB_REPOSITORY": "dueno/repo", "GH_TOKEN": "x",
                   "TERRITORY_ID": "aut17", "EDITION": "2025", "CHECKPOINT_RUN_ID": checkpoint,
                   "PREPARED_SOURCE_RUN_ID": "", "PREPARED_SOURCE_ARTIFACT_NAME": "",
                   "OVERRIDE_SOURCE_RUN_ID": RUN_ID, "OVERRIDE_SOURCE_ARTIFACT_NAME": NAME,
                   "OVERRIDE_SOURCE_ARTIFACT_SHA256": digest_declarado,
                   "FAKE_NAME": NAME, "FAKE_ZIP": str(zip_servido), "FAKE_DIGEST": "",
                   "TMPDIR": td}
            proc = subprocess.run(["bash", "-eo", "pipefail", "-c", self.script], cwd=ROOT, env=env,
                                  capture_output=True, text=True, timeout=300)
            out = dict(l.split("=", 1) for l in salida.read_text(encoding="utf-8").splitlines() if "=" in l)
            return proc.returncode, out, proc.stdout + proc.stderr

    def _digest_bueno(self) -> str:
        return "sha256:" + hashlib.sha256(self.bueno.read_bytes()).hexdigest()

    def test_1_paquete_alterado_sale_con_52(self):
        rc, out, log = self._ejecutar(zip_servido=self.alterado, digest_declarado=self._digest_bueno())
        self.assertEqual(rc, 52, log)
        self.assertIn("SOURCE_PACKAGE_DIGEST_BLOCK", log)
        self.assertNotIn("run_id", out)

    def test_2_checkpoint_con_paquete_alterado_sale_con_52(self):
        rc, out, log = self._ejecutar(zip_servido=self.alterado, digest_declarado=self._digest_bueno(),
                                      checkpoint="1111")
        self.assertEqual(rc, 52, log)
        self.assertIn("SOURCE_PACKAGE_DIGEST_BLOCK", log)

    def test_3_paquete_correcto_pasa(self):
        rc, out, log = self._ejecutar(zip_servido=self.bueno, digest_declarado=self._digest_bueno())
        self.assertEqual(rc, 0, log)
        self.assertEqual(out, {"run_id": RUN_ID, "artifact_name": NAME})

    def test_3b_checkpoint_con_paquete_correcto_pasa_con_salidas_vacias(self):
        rc, out, log = self._ejecutar(zip_servido=self.bueno, digest_declarado=self._digest_bueno(),
                                      checkpoint="1111")
        self.assertEqual(rc, 0, log)
        self.assertEqual(out, {"run_id": "", "artifact_name": ""})

    def test_control_digest_declarado_ajeno_bloquea_el_paquete_bueno(self):
        # Control negativo: el paquete bueno con un digest declarado literal que no es el suyo también da 52.
        rc, _, log = self._ejecutar(zip_servido=self.bueno, digest_declarado="sha256:" + "0" * 64)
        self.assertEqual(rc, 52, log)


if __name__ == "__main__":
    unittest.main()
