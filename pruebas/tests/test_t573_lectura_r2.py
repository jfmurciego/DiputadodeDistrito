# -*- coding: utf-8 -*-
"""T-573 PR-3: la puerta del producto territorial y la carga de resultados leen la copia durable cuando Actions ya no la tiene.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.4 · FECHA: 2026-12-04 · ESTADO: candidato
CAMBIOS: 1.0.4 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t573_lectura_r2_v1.0.3_20261207.py
CAMBIOS 1.0.3: T-598b: la puerta y P30 leen primero R2 con `python3 motor/herramientas/producto_r2.py`; el entorno de los pasos trae
  `python3` (el intérprete real; en la imagen de CI no está en /usr/bin) y la herramienta por ruta absoluta. Sin claves de R2
  (rc 2) siguen el camino de siempre.
ANTERIOR (1.0.2): archivo/legacy/tests/test_t573_lectura_r2_v1.0.2_20261204.py
CAMBIOS 1.0.1: T-591a-3c PR 2: se retira la aserción sobre la 00 (CadenaTests); gemelos en test_t591b_cadena_huecos (d) y P30Tests.
ANTERIOR (1.0.3): archivo/legacy/tests/test_t573_lectura_r2_v1.0.1_20261204.py
CAMBIOS 1.0.2: T-721: las descargas de P30 pasan por `herramientas.descargar_artefacto` (con el `gh` de prueba debajo): el entorno lleva PYTHONPATH a la raíz del repositorio y el PATH incluye el directorio del Python real (en la imagen de CI `python3` no está en /usr/bin) y el directorio de trabajo un enlace `herramientas` (el paso hace `source motor/herramientas/descargar_candidato.sh`). Nada más cambia.
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: criterio de PR-3 de T-573: un producto territorial de más de 14 días (artefacto de Actions borrado) se reutiliza y se
incorpora el electoral sin regenerar; con el artefacto vivo, como hoy; si la copia no casa con su sha256, se para. Ejecuta de
verdad los bloques `run:` de P30 y de la puerta con `bash -eo pipefail`, con `gh` y `python` falsos (sin red ni claves).
"""
from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

from tests import _t598b  # T-598b: la herramienta por ruta absoluta

ROOT = Path(__file__).resolve().parents[2]
WF = ROOT / ".github" / "workflows"
RUN = "123"
SHA = "ab" * 32
ESTADO = f"ddd-state-{RUN}-M06"
AUDIT = f"ddd-audit-{RUN}"

FAKE_GH = r"""#!/bin/bash
if [[ "$1" == api ]]; then
  case "$2" in
    *"/actions/runs/$FAKE_RUN/artifacts"*) if [[ -n "${FAKE_ARTIFACTS:-}" ]]; then printf '%s' "$FAKE_ARTIFACTS"; else printf '{"artifacts":[]}'; fi ;;
    *) printf '{"artifacts":[]}' ;;
  esac
  exit 0
fi
if [[ "$1 $2" == "run download" ]]; then
  name=""; dir=""
  while (( $# )); do case "$1" in --name) name="$2"; shift ;; --dir) dir="$2"; shift ;; esac; shift; done
  echo "gh-download $name" >> "$FAKE_LOG"
  "$FAKE_PY" "$FAKE_MATERIALIZE" "$name" "$dir"
  exit 0
fi
exit 1
"""

FAKE_PYTHON = r"""import json, os, sys
from pathlib import Path
args = sys.argv[1:]
log = Path(os.environ["FAKE_LOG"])

def materializar(name, out):
    out = Path(out)
    if name.startswith("ddd-state-"):
        (out / "run").mkdir(parents=True, exist_ok=True)
        (out / "run/CHAIN_STATE.json").write_text('{"completed_stage": 6}')
        (out / "cache").mkdir(exist_ok=True)
        (out / "sources").mkdir(exist_ok=True)
        (out / "sources/manifest.json").write_text("{}")
    else:
        out.mkdir(parents=True, exist_ok=True)
        (out / "production_status.json").write_text(json.dumps(
            {"decision": "PASS", "territory_id": os.environ.get("TERRITORY_ID", "")}))

def opt(flag):
    return args[args.index(flag) + 1] if flag in args else ""

if args[:1] == ["materializar"]:
    materializar(args[1], args[2]); sys.exit(0)
mod = args[1] if args[:1] == ["-m"] else args[0]
with log.open("a") as f:
    f.write(json.dumps([mod] + args[2:]) + "\n")
if mod == "herramientas.localizar_artefacto_durable":
    rc = int(os.environ.get("FAKE_LOC_RC", "0")) if opt("--name").startswith(os.environ.get("FAKE_LOC_FAIL", "~")) else 0
    if rc:
        sys.exit(rc)
    materializar(opt("--name"), opt("--out-dir"))
    print(json.dumps({"source": "r2", "artifact_sha256": opt("--sha256") or "cd" * 32}))
elif mod == "herramientas.seleccionar_checkpoint_productivo":
    print(json.dumps({"valid": True, "requires_derivation": False, "effective_stage": "M06"}))
elif mod == "herramientas.descargar_artefacto":
    print("::error::ARTIFACT_MISSING", file=sys.stderr); sys.exit(44)
elif mod == "motor/herramientas/catalogo_preparacion.py":
    print("{}")
elif mod == "herramientas.validar_puerta_ejecucion":
    Path(opt("--output")).write_text(json.dumps({"decision": "VALIDADO", "artifact_digest": opt("--artifact-digest")}))
"""


ACCION_PUERTA = WF.parent / "actions/puerta-validacion/action.yml"  # T-655: la puerta es una acción compuesta


def _paso(fichero: str, job: str, step_id: str) -> str:
    if fichero == "puerta-validacion":  # acción compuesta: sin jobs
        steps = yaml.safe_load(ACCION_PUERTA.read_text(encoding="utf-8"))["runs"]["steps"]
    else:
        steps = yaml.safe_load((WF / fichero).read_text(encoding="utf-8"))["jobs"][job]["steps"]
    return _t598b.con_ruta_absoluta(next(s for s in steps if s.get("id") == step_id)["run"])


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.bin, self.work = self.tmp / "bin", self.tmp / "work"
        self.bin.mkdir(); self.work.mkdir()
        (self.work / "motor").mkdir(exist_ok=True)
        (self.work / "motor/herramientas").symlink_to(Path(__file__).resolve().parents[2] / "motor/herramientas")  # T-721
        (self.bin / "gh").write_text(FAKE_GH)
        (self.bin / "fake_python.py").write_text(FAKE_PYTHON)
        (self.bin / "python").write_text(f'#!/bin/bash\nexec "{sys.executable}" "{self.bin}/fake_python.py" "$@"\n')
        for f in ("gh", "python"):
            (self.bin / f).chmod((self.bin / f).stat().st_mode | stat.S_IEXEC)
        os.symlink(sys.executable, self.bin / "python3")  # T-598b: producto_r2.py de verdad (sin claves de R2: rc 2)
        self.log, self.out = self.tmp / "llamadas.log", self.tmp / "github_output"
        self.env = {"PATH": f"{self.bin}:{Path(sys.executable).parent}:/usr/bin:/bin", "TMPDIR": str(self.tmp), "FAKE_LOG": str(self.log),
                    "FAKE_RUN": RUN, "FAKE_PY": str(self.bin / "python"), "FAKE_MATERIALIZE": "materializar",
                    "GITHUB_OUTPUT": str(self.out), "GITHUB_REPOSITORY": "o/r", "TERRITORY_ID": "nac51",
                    "R2_BUCKET": "b", "R2_ACCOUNT_ID": "a", "PYTHONPATH": os.pathsep.join([str(Path(__file__).resolve().parents[2] / "motor"), str(Path(__file__).resolve().parents[2])])}

    def _bash(self, script: str, **extra) -> subprocess.CompletedProcess:
        env = dict(self.env, **extra)
        return subprocess.run(["bash", "-eo", "pipefail", "-c", script], cwd=self.work, env=env, capture_output=True, text=True)

    def _llamadas(self, mod: str) -> list[list[str]]:
        if not self.log.exists():
            return []
        filas = [json.loads(l) for l in self.log.read_text().splitlines() if l.startswith("[")]
        return [f[1:] for f in filas if f[0] == mod]

    def _salidas(self) -> dict:
        return dict(l.split("=", 1) for l in self.out.read_text().splitlines()) if self.out.exists() else {}


class P30Tests(Base):
    def _territorial(self, **extra):
        env = {"PARAMS": "contrato.yaml", "OVERRIDE_RUN_ID": RUN, "OVERRIDE_PRODUCT_ARTIFACT_NAME": ESTADO,
               "OVERRIDE_AUDIT_ARTIFACT_NAME": "", "OVERRIDE_PRODUCT_DIGEST": f"sha256:{SHA}"}
        env.update(extra)
        return self._bash(_paso("p30-resultados-electorales.yml", "incorporar", "territorial"), **env)

    def test_producto_caducado_se_lee_de_la_copia_durable(self):
        res = self._territorial()
        self.assertEqual(0, res.returncode, res.stdout + res.stderr)
        self.assertEqual("true", self._salidas()["durable"])
        self.assertEqual({"completed_stage": 6},
                         json.loads((self.work / ".ddd-territorial-product/run/CHAIN_STATE.json").read_text()))
        self.assertTrue((self.work / ".ddd-territorial-certification/production_status.json").is_file())
        producto, auditoria = self._llamadas("herramientas.localizar_artefacto_durable")
        self.assertEqual(["--name", ESTADO, "--sha256", SHA], [producto[i] for i in (4, 5, 6, 7)])
        self.assertIn("--estado-sha256", auditoria)
        self.assertEqual(SHA, auditoria[auditoria.index("--estado-sha256") + 1])
        self.assertEqual(AUDIT, auditoria[auditoria.index("--name") + 1])

    def test_copia_que_no_casa_con_su_sha256_para_con_45(self):
        res = self._territorial(FAKE_LOC_RC="45", FAKE_LOC_FAIL="ddd-state-")
        self.assertEqual(45, res.returncode)
        self.assertIn("no coincide con su sha256", res.stdout)
        self.assertFalse((self.work / ".ddd-territorial-product").exists())

    def test_sin_digest_o_sin_r2_sale_con_44_como_hoy(self):
        for extra in ({"OVERRIDE_PRODUCT_DIGEST": ""}, {"R2_BUCKET": ""}):
            with self.subTest(extra=extra):
                res = self._territorial(**extra)
                self.assertEqual(44, res.returncode)
                self.assertEqual([], self._llamadas("herramientas.localizar_artefacto_durable"))

    def test_con_el_artefacto_vivo_se_usa_actions_como_hoy(self):
        vivos = {"artifacts": [{"name": ESTADO, "expired": False}, {"name": AUDIT, "expired": False}]}
        res = self._territorial(FAKE_ARTIFACTS=json.dumps(vivos))
        self.assertEqual(0, res.returncode, res.stdout + res.stderr)
        self.assertEqual("false", self._salidas()["durable"])
        self.assertEqual([], self._llamadas("herramientas.localizar_artefacto_durable"))
        self.assertFalse((self.work / ".ddd-territorial-product").exists())  # lo baja el paso de Actions, como hoy

    def test_las_descargas_de_actions_se_saltan_solo_con_la_copia_durable(self):
        steps = yaml.safe_load((WF / "p30-resultados-electorales.yml").read_text(encoding="utf-8"))["jobs"]["incorporar"]["steps"]
        for nombre in ("Recuperar producto territorial consolidado", "Recuperar certificación territorial existente"):
            paso = next(s for s in steps if s.get("name") == nombre)
            self.assertEqual("${{ steps.territorial.outputs.durable != 'true' }}", paso["if"])


class PuertaTests(Base):
    def _puerta(self, **extra):
        env = {"PHASE": "territorial_product", "EDITION": "2025", "SOURCE_RUN_ID": RUN, "ARTIFACT_NAME": ESTADO,
               "EXPECTED_DIGEST": SHA, "AUDIT_ARTIFACT_NAME": "", "ARTIFACT_NAMESPACE": ""}
        env.update(extra)
        return self._bash(_paso("puerta-validacion", "", "gate"), **env)

    def test_producto_caducado_valida_con_la_auditoria_atada_por_el_manifiesto(self):
        res = self._puerta()
        self.assertEqual(0, res.returncode, res.stdout + res.stderr)
        self.assertEqual("VALIDADO", self._salidas()["decision"])
        producto, auditoria = self._llamadas("herramientas.localizar_artefacto_durable")
        self.assertEqual(SHA, producto[producto.index("--sha256") + 1])
        self.assertEqual([SHA, ESTADO], [auditoria[auditoria.index(f) + 1] for f in ("--estado-sha256", "--estado-nombre")])

    def test_sin_r2_la_auditoria_se_localiza_como_hoy(self):
        res = self._puerta(R2_BUCKET="", R2_ACCOUNT_ID="")
        self.assertEqual(0, res.returncode, res.stdout + res.stderr)
        self.assertNotIn("--estado-sha256", self._llamadas("herramientas.localizar_artefacto_durable")[1])

    def test_copia_que_no_casa_bloquea(self):
        res = self._puerta(FAKE_LOC_RC="45", FAKE_LOC_FAIL="ddd-state-")
        self.assertEqual(41, res.returncode)
        self.assertEqual("BLOQUEADO", self._salidas()["decision"])

    def test_la_puerta_sigue_sin_entorno_y_lee_r2_del_repositorio(self):
        accion = yaml.safe_load(ACCION_PUERTA.read_text(encoding="utf-8"))
        env = next(s for s in accion["runs"]["steps"] if s.get("id") == "gate")["env"]
        self.assertEqual("${{ inputs.r2_access_key_id }}", env["AWS_ACCESS_KEY_ID"])  # la clave entra por la entrada de la acción
        self.assertIn("inputs.r2_bucket", env["R2_BUCKET"])
        # los llamadores: sin entorno (claves de R2 a nivel de repositorio: sin aprobaciones ni reglas de rama) y con las claves del repositorio
        for fichero, jobs in (("p00-cadena.yml", ("puerta_01", "puerta_02", "puerta_03", "puerta_04")), ("p70-archivo.yml", ("validar_m08",))):
            docs = yaml.safe_load((WF / fichero).read_text(encoding="utf-8"))["jobs"]
            for nombre in jobs:
                self.assertNotIn("environment", docs[nombre], (fichero, nombre))
                con = next(s for s in docs[nombre]["steps"] if s.get("uses") == "./.github/actions/puerta-validacion")["with"]
                self.assertEqual("${{ secrets.R2_ACCESS_KEY_ID }}", con["r2_access_key_id"], (fichero, nombre))
                self.assertIn("vars.R2_BUCKET", con["r2_bucket"], (fichero, nombre))


class CadenaTests(unittest.TestCase):
    # T-591a-3c: retirado `CadenaTests.test_la_ejecucion_completa_pasa_a_p30_el_digest_acreditado_por_la_puerta` (gemelo: tests.test_t591b_cadena_huecos.Huecos.test_d_p30_recibe_el_digest_de_la_puerta_02 y P30Tests.test_producto_caducado_se_lee_de_la_copia_durable).
    pass


if __name__ == "__main__":
    unittest.main()
