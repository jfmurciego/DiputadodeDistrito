"""PROYECTO: Diputado de Distrito
PRUEBA: T-690, la acreditación P24 de la P20 en modo campaña (ruta «acreditar» de la P00) liga la evidencia al
  commit del código (SOURCE_REF) y no al commit local del «Registro en ensayo».
VERSIÓN: 1.0.1
CAMBIOS: 1.0.1 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t690_acreditar_campana_v1.0.0_20261207.py
FECHA: 2026-12-07
ANTERIOR (1.0.0): ninguna (fichero nuevo)
CAMBIOS 1.0.0: fichero nuevo.
MOTIVO: run 46930295861 (nac08), job 143646195905, exit 57 «PRE_M04_HANDOFF_IDENTITY: source_commit no coincide». El
  primer paso del job (`campana_registro.py ensayo`) re-aplica las capturas de la campaña y deja HEAD en un commit local
  encima de SOURCE_REF; materializar_evidencia_pre_m04 escribía `source_commit = HEAD` y el handoff lo compara con
  SOURCE_REF. Tras ese fallo, persistir_evidencia_pre_m04_operacional habría salido igual
  (PRE_M04_SOURCE_CHECKOUT_MISMATCH: compara HEAD con SOURCE_REF).
Reproduce la ruta real con git y las herramientas reales: checkout de SOURCE_REF, `campana_registro.ensayo` con un
  almacén local y una captura anterior (commit local), y las tres órdenes del paso «Vincular fuente, contrato,
  implementación, grafo y particionado» de p20-distritos.yml hasta el push al origin del ensayo.
"""
from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

from tests.test_pre_m04_evidence_pipeline import SHA_A, SHA_C, SHA_D, write_fixture

ROOT = Path(__file__).resolve().parents[2]
P20 = ROOT / ".github/workflows/p20-distritos.yml"
P90 = ROOT / ".github/workflows/p90-automatico.yml"
CAMPANA = "c-t690"
TERRITORIO_CAMPANA = "nac08"  # solo da el prefijo de las capturas en el almacén
ASUNTO_ENSAYO = f"P00 campaña {CAMPANA}: re-aplicación de {TERRITORIO_CAMPANA} (ensayo)"


def git(root: Path, *args: str) -> str:
    r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], cwd=root,
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise AssertionError(f"git {' '.join(args)}: {r.stderr}")
    return r.stdout.strip()


def _python(root: Path, *args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(ROOT / "motor"), str(ROOT)]))
    return subprocess.run([sys.executable, *args], cwd=root, capture_output=True, text=True, env=env)


def _repositorio(base: Path) -> tuple[Path, Path, str, Path, Path]:
    """Remoto con un commit (SOURCE_REF) y checkout desacoplado en él, como actions/checkout."""
    seed = base / "seed"
    seed.mkdir()
    _, m03, job = write_fixture(seed, partitioned=False)
    aux = base / "aux"
    aux.mkdir()
    m03 = Path(shutil.move(str(m03), aux / "m03"))
    job = Path(shutil.move(str(job), aux / "job.json"))
    (seed / "motor/configuracion/catalogo_territorios_espana_2025.yaml").write_text(
        "territories:\n  - {territory_id: demo, name: Demo}\n", encoding="utf-8")
    robot = re.search(r"RUTAS_ROBOT: '[^']+'", P90.read_text(encoding="utf-8")).group(0)
    (seed / ".github/workflows").mkdir(parents=True)
    (seed / ".github/workflows/p90-automatico.yml").write_text(f"env:\n  {robot}\n", encoding="utf-8")
    (seed / "motor/territorios/demo/config/fuentes_oficiales.yaml").write_text(
        yaml.safe_dump({"territory": {"id": "demo", "edition": "2025"}}), encoding="utf-8")
    (seed / "codigo.txt").write_text("motor\n", encoding="utf-8")
    git(seed, "init", "-q", "-b", "main")
    git(seed, "add", ".")
    git(seed, "commit", "-q", "-m", "base")
    source_ref = git(seed, "rev-parse", "HEAD")
    remoto = base / "github.git"
    git(base, "clone", "-q", "--bare", str(seed), str(remoto))
    runner = base / "runner"
    git(base, "clone", "-q", str(remoto), str(runner))
    git(runner, "checkout", "-q", "--detach", source_ref)
    return remoto, runner, source_ref, m03, job


def _ensayo(base: Path, runner: Path, ruta: str = "motor/orchestracion/estado_demo.json") -> str:
    """`campana_registro.py ensayo` real con una captura anterior (orden 10 < 20) de una ruta de registro."""
    almacen = base / "almacen"
    captura = almacen / f"campanas/{CAMPANA}/registro/{TERRITORIO_CAMPANA}/10-p21/1.json"
    captura.parent.mkdir(parents=True)
    contenido = base64.b64encode(b'{"p21": "hecho"}\n').decode()
    captura.write_text(json.dumps({"entradas": [{"ruta": ruta, "tipo": "nuevo", "contenido": contenido}]}),
                       encoding="utf-8")
    r = _python(runner, str(ROOT / "motor/herramientas/campana_registro.py"), "ensayo", "--almacen", f"dir:{almacen}",
                "--campana", CAMPANA, "--territorio", TERRITORIO_CAMPANA, "--destino", str(base / "ensayo.git"),
                "--rama", "main", "--antes", "20")
    if r.returncode != 0:
        raise AssertionError(f"ensayo: {r.stdout}{r.stderr}")
    return r.stdout.strip().splitlines()[-1]


def _orden_materializar() -> str:
    """La orden de materializar del paso `persist` del job pre_m04_evidence de p20-distritos.yml."""
    paso = next(s for s in yaml.safe_load(P20.read_text(encoding="utf-8"))["jobs"]["pre_m04_evidence"]["steps"]
                if s.get("id") == "persist")["run"]
    orden = paso[paso.index("python -m herramientas.materializar_evidencia_pre_m04"):]
    return orden[:orden.index("--output")]


def _vincular(base: Path, runner: Path, source_ref: str, m03: Path, job: Path) -> dict:
    """Las tres órdenes del paso `persist` del job pre_m04_evidence, con los argumentos del workflow (si el
    workflow pasa `--source-commit "$SOURCE_REF"` a materializar, también aquí)."""
    tmp = base / "runner_temp"
    tmp.mkdir(exist_ok=True)
    cand, handoff, meta, res = (tmp / n for n in ("candidate.json", "evidence.json", "handoff.json", "persist.json"))
    comun = ["--root-dir", ".", "--territory-id", "demo", "--edition", "2025", "--run-id", "123"]
    contrato = ["--contract-path", "territorios/demo/config/demo_2025.yaml"]
    pasos = {}
    pasos["materializar"] = _python(
        runner, "-m", "herramientas.materializar_evidencia_pre_m04", *comun, *contrato,
        "--m03-state-dir", str(m03), "--partition-job", str(job), "--m03-artifact-sha256", SHA_C,
        "--m03u-artifact-sha256", SHA_D, "--partition-artifact-sha256", SHA_A,
        *(["--source-commit", source_ref] if '--source-commit "$SOURCE_REF"' in _orden_materializar() else []),
        "--output", str(cand))
    if pasos["materializar"].returncode == 0:
        pasos["handoff"] = _python(
            runner, "-m", "herramientas.handoff_evidencia_pre_m04", "stage", "--persisted-evidence", str(cand),
            "--handoff", str(handoff), "--metadata", str(meta), "--territory-id", "demo", "--edition", "2025",
            "--run-id", "123", "--source-commit", source_ref)
    if pasos.get("handoff") and pasos["handoff"].returncode == 0:
        pasos["persistir"] = _python(
            runner, "-m", "herramientas.persistir_evidencia_pre_m04_operacional", *comun, *contrato,
            "--candidate-evidence", str(cand), "--source-commit", source_ref, "--target-branch", "main",
            "--max-attempts", "2", "--result-json", str(res), "--handoff", str(handoff),
            "--handoff-metadata", str(meta))
    pasos["evidencia"] = json.loads(cand.read_text(encoding="utf-8")) if cand.is_file() else None
    return pasos


def _salida(p: subprocess.CompletedProcess | None) -> str:
    return "" if p is None else f"rc={p.returncode}\n{p.stdout[-2000:]}\n{p.stderr[-3000:]}"


@unittest.skipUnless(shutil.which("git"), "git necesario")
class AcreditarEnCampanaTests(unittest.TestCase):
    def test_ensayo_con_commit_local_acredita_hasta_p24_con_source_ref(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            remoto, runner, source_ref, m03, job = _repositorio(base)
            ensayo = _ensayo(base, runner)
            self.assertNotEqual(ensayo, source_ref, "el ensayo debe dejar un commit local, como en el run real")
            self.assertEqual(git(runner, "rev-parse", "HEAD^"), source_ref)

            pasos = _vincular(base, runner, source_ref, m03, job)
            for nombre in ("materializar", "handoff", "persistir"):
                self.assertIn(nombre, pasos, f"no se llegó a {nombre}")
                self.assertEqual(pasos[nombre].returncode, 0, f"{nombre}:\n{_salida(pasos[nombre])}")

            evidencia = pasos["evidencia"]
            self.assertEqual(evidencia["source_commit"], source_ref)
            self.assertEqual(evidencia["campaign_state_base"], ensayo)
            habilitado = pasos["persistir"].stdout.strip().splitlines()[-1]
            self.assertRegex(habilitado, r"^[0-9a-f]{40}$")
            # El push va al origin del ensayo, nunca al remoto de GitHub.
            self.assertEqual(git(remoto, "rev-parse", "refs/heads/main"), source_ref)
            self.assertEqual(git(base / "ensayo.git", "rev-parse", "refs/heads/main"), habilitado)
            contrato = yaml.safe_load(git(runner, "show", f"{habilitado}:motor/territorios/demo/config/demo_2025.yaml"))
            self.assertEqual(contrato["generation_state"]["pre_m04_source_commit"], source_ref)

    def test_sin_campana_no_hay_base_de_ensayo(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            _, runner, source_ref, m03, job = _repositorio(base)
            pasos = _vincular(base, runner, source_ref, m03, job)
            for nombre in ("materializar", "handoff", "persistir"):
                self.assertEqual(pasos[nombre].returncode, 0, f"{nombre}:\n{_salida(pasos[nombre])}")
            self.assertEqual(pasos["evidencia"]["source_commit"], source_ref)
            self.assertNotIn("campaign_state_base", pasos["evidencia"])

    def test_un_commit_de_codigo_encima_de_source_ref_no_se_acredita(self):
        """Control negativo: solo el commit del ensayo (asunto y rutas de registro) se descuenta; el código no."""
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            _, runner, source_ref, m03, job = _repositorio(base)
            (runner / "codigo.txt").write_text("otro motor\n", encoding="utf-8")
            git(runner, "commit", "-q", "-am", ASUNTO_ENSAYO)
            pasos = _vincular(base, runner, source_ref, m03, job)
            self.assertNotEqual(pasos["materializar"].returncode, 0)
            self.assertIn("PRE_M04_SOURCE_CHECKOUT_MISMATCH", pasos["materializar"].stderr)
            self.assertNotIn("handoff", pasos)

    def test_persistir_rechaza_un_checkout_con_codigo_distinto(self):
        from herramientas.persistir_evidencia_pre_m04_operacional import persist_pre_m04_evidence

        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            _, runner, source_ref, _, _ = _repositorio(base)
            (runner / "codigo.txt").write_text("otro motor\n", encoding="utf-8")
            git(runner, "commit", "-q", "-am", ASUNTO_ENSAYO)
            cand = base / "cand.json"
            cand.write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "PRE_M04_SOURCE_CHECKOUT_MISMATCH"):
                persist_pre_m04_evidence(
                    root_dir=runner, territory_id="demo", edition="2025", run_id=123,
                    contract_path="territorios/demo/config/demo_2025.yaml", candidate_evidence=cand,
                    source_commit=source_ref)


@unittest.skipUnless(shutil.which("git") and shutil.which("bash"), "git y bash necesarios")
class DiagnosticoUsaCommitDeCodigoTests(unittest.TestCase):
    """La línea nueva de `pre_m04_diagnostic`, ejecutada tal cual bajo `bash -eo pipefail` (como `shell: bash`)."""

    def _linea(self) -> str:
        job = yaml.safe_load(P20.read_text(encoding="utf-8"))["jobs"]["pre_m04_diagnostic"]
        run = next(s["run"] for s in job["steps"] if "checkout_inmovil.py" in str(s.get("run")))
        return next(l for l in run.splitlines() if l.startswith("code_commit="))

    def _ejecutar(self, runner: Path, source_ref: str) -> subprocess.CompletedProcess:
        (runner / "motor/herramientas").mkdir(parents=True, exist_ok=True)
        for f in ("checkout_inmovil.py", "campana_estado.py"):
            shutil.copy(ROOT / "motor/herramientas" / f, runner / "motor/herramientas" / f)
        env = dict(os.environ, SOURCE_REF=source_ref, PYTHONPATH=os.pathsep.join([str(ROOT / "motor"), str(ROOT)]))
        return subprocess.run(["bash", "-eo", "pipefail", "-c", self._linea() + '\necho "$code_commit"'],
                              cwd=runner, capture_output=True, text=True, env=env)

    def test_en_campana_da_source_ref(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            _, runner, source_ref, _, _ = _repositorio(base)
            _ensayo(base, runner)
            r = self._ejecutar(runner, source_ref)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), source_ref)

    def test_con_codigo_distinto_da_head(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            _, runner, source_ref, _, _ = _repositorio(base)
            (runner / "codigo.txt").write_text("otro motor\n", encoding="utf-8")
            git(runner, "commit", "-q", "-am", ASUNTO_ENSAYO)
            r = self._ejecutar(runner, source_ref)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), git(runner, "rev-parse", "HEAD"))


class WorkflowPasaSourceRefTests(unittest.TestCase):
    def test_materializar_recibe_source_ref_en_pre_m04_evidence(self):
        self.assertIn('--source-commit "$SOURCE_REF"', _orden_materializar())


if __name__ == "__main__":
    unittest.main()
