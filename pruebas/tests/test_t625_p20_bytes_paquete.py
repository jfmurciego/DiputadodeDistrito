"""T-625: P20 compara el sha256 de los bytes del paquete de fuentes con su digest antes de usarlo.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.2
CAMBIOS: 1.0.2 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t625_p20_bytes_paquete_v1.0.1_20261207.py
FECHA: 2026-12-07
ESTADO: candidato
QUÉ PRUEBA: ejecuta el paso real «Resolver paquete territorial preparado» de p20-distritos.yml bajo `bash -eo pipefail`
  (como `shell: bash` en Actions) con un `gh` falso que sirve el ZIP del artefacto desde un directorio temporal:
  1. paquete alterado (bytes distintos del digest declarado) → 52;
  2. lo mismo con CHECKPOINT_RUN_ID → 52 (antes salía con 0 sin mirar nada);
  3. paquete correcto → 0 y salidas run_id/artifact_name/artifact_sha256; con checkpoint, 0 y salidas vacías;
  4. paquete explícito sin digest declarado → 52 (SOURCE_PACKAGE_DIGEST_REQUIRED);
  5. el paso del motor «Recuperar datos territoriales preparados» usa solo bytes verificados: alterado → 52 sin extraer nada
     ni llamar a docker; correcto → copia en .ddd-state/in/sources (docker falso que ejecuta el python local).
  El digest esperado es un literal fijado aquí (sha256 de los bytes que se declaran), no se recalcula como el código.
  Nada escribe en motor/territorios/: todo va a directorios temporales.
CAMBIOS 1.0.1: T-598b: los pasos leen el paquete con `motor/herramientas/producto_r2.py` (R2 primero; un run anterior, de Actions con
  el digest de su ZIP): se ejecutan con la herramienta por ruta absoluta (el directorio de trabajo es temporal).
ANTERIOR (1.0.0): archivo/legacy/tests/test_t625_p20_bytes_paquete_v1.0.0_20261204.py
ANTERIOR (1.0.1): ninguna (fichero nuevo)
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

from tests import _t598b  # T-598b: la herramienta por ruta absoluta

ROOT = Path(__file__).resolve().parents[2]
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


FAKE_DOCKER = r'''#!/usr/bin/env python3
import os, subprocess, sys
args = sys.argv[1:]
open(os.environ["FAKE_DOCKER_LOG"], "a").write(" ".join(args) + "\n")
i = next(n for n, a in enumerate(args) if a.startswith("ddd-production:"))
resto = [a.replace("/app/", "./") for a in args[i + 1:]]
entrada = sys.stdin.read().replace("Path('/app')", "Path('.')") if resto[:1] == ["-"] else None
sys.exit(subprocess.run([sys.executable, *resto], input=entrada, text=True).returncode)
'''


def _paso(clave: str, valor: str) -> str:
    doc = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    for job in doc["jobs"].values():
        for step in job.get("steps") or []:
            if step.get(clave) == valor:
                return _t598b.con_ruta_absoluta(step["run"])
    raise AssertionError(f"paso {valor} ausente")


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
        for nombre, texto in (("gh", FAKE_GH), ("docker", FAKE_DOCKER)):
            f = bin_dir / nombre
            f.write_text(texto.replace("/usr/bin/env python3", sys.executable), encoding="utf-8")
            f.chmod(f.stat().st_mode | stat.S_IEXEC)
        cls.bin = bin_dir
        cls.script = _paso("id", "source_package")
        cls.motor = _paso("name", "Recuperar datos territoriales preparados")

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
        self.assertEqual(out, {"run_id": RUN_ID, "artifact_name": NAME, "artifact_sha256": self._digest_bueno()})

    def test_3b_checkpoint_con_paquete_correcto_pasa_con_salidas_vacias(self):
        rc, out, log = self._ejecutar(zip_servido=self.bueno, digest_declarado=self._digest_bueno(),
                                      checkpoint="1111")
        self.assertEqual(rc, 0, log)
        self.assertEqual(out, {"run_id": "", "artifact_name": "", "artifact_sha256": ""})

    def test_control_digest_declarado_ajeno_bloquea_el_paquete_bueno(self):
        # Control negativo: el paquete bueno con un digest declarado literal que no es el suyo también da 52.
        rc, _, log = self._ejecutar(zip_servido=self.bueno, digest_declarado="sha256:" + "0" * 64)
        self.assertEqual(rc, 52, log)

    def test_4_paquete_explicito_sin_digest_sale_con_52(self):
        for checkpoint in ("", "1111"):
            with self.subTest(checkpoint=checkpoint):
                rc, out, log = self._ejecutar(zip_servido=self.bueno, digest_declarado="", checkpoint=checkpoint)
                self.assertEqual(rc, 52, log)
                self.assertIn("SOURCE_PACKAGE_DIGEST_REQUIRED", log)

    def _motor(self, *, zip_servido: Path, digest: str) -> tuple[int, list[str], str, str]:
        with tempfile.TemporaryDirectory(prefix="ddd_t625_motor_") as td:
            cwd = Path(td)
            shutil.copy(ROOT / "motor/territorios/aut17/config/fuentes_oficiales.yaml", cwd / "declaracion.yaml")
            log_docker = cwd / "docker.log"
            env = {**os.environ,
                   "PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}",
                   "PYTHONPATH": os.pathsep.join([str(ROOT / "motor"), str(ROOT)]), "GITHUB_REPOSITORY": "dueno/repo", "GH_TOKEN": "x", "GITHUB_SHA": "x",
                   "TERRITORY_ID": "aut17", "SOURCE_DECLARATION": "declaracion.yaml",
                   "SOURCE_PACKAGE_RUN_ID": RUN_ID, "SOURCE_PACKAGE_ARTIFACT_NAME": NAME,
                   "SOURCE_PACKAGE_ARTIFACT_SHA256": digest, "FAKE_DOCKER_LOG": str(log_docker),
                   "FAKE_NAME": NAME, "FAKE_ZIP": str(zip_servido), "FAKE_DIGEST": "", "TMPDIR": td}
            proc = subprocess.run(["bash", "-eo", "pipefail", "-c", self.motor], cwd=cwd, env=env,
                                  capture_output=True, text=True, timeout=300)
            fuentes = cwd / ".ddd-state/in/sources"
            copiados = sorted(p.relative_to(fuentes).as_posix() for p in fuentes.rglob("*") if p.is_file())
            docker = log_docker.read_text(encoding="utf-8") if log_docker.exists() else ""
            return proc.returncode, copiados, docker, proc.stdout + proc.stderr

    def test_5_motor_con_paquete_alterado_sale_con_52_sin_usarlo(self):
        rc, copiados, docker, log = self._motor(zip_servido=self.alterado, digest=self._digest_bueno())
        self.assertEqual(rc, 52, log)
        self.assertEqual(copiados, [])
        self.assertEqual(docker, "")

    def test_5b_motor_con_paquete_correcto_usa_los_bytes_verificados(self):
        rc, copiados, docker, log = self._motor(zip_servido=self.bueno, digest=self._digest_bueno())
        self.assertEqual(rc, 0, log)
        with zipfile.ZipFile(self.bueno) as zf:
            self.assertEqual(copiados, sorted(zf.namelist()))
        self.assertIn("seleccionar_paquete_fuentes", docker)


if __name__ == "__main__":
    unittest.main()
