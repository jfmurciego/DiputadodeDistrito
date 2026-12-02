"""PROYECTO: Diputado de Distrito
PRUEBA: T-690 (ampliada), ensayo completo del recorrido en campaña con la identidad del código.
VERSIÓN: 1.0.0
FECHA: 2026-12-02
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS 1.0.0: fichero nuevo.
MOTIVO: run 46930295861 (nac08). En campaña, cada job de registro empieza con el «Registro en ensayo» y HEAD pasa a
  ser un commit local que nunca llega a GitHub; varios pasos lo tomaban como identidad del código. Regla (propietario,
  T-690 ampliada): la identidad del código es SOURCE_REF (el github.sha de la P00); la base del ensayo solo es
  trazabilidad (`campaign_state_base`); el commit del ensayo se acepta solo con `checkout_inmovil.commit_de_codigo`.
QUÉ HACE: repositorios git locales reales (un «GitHub» bare con SOURCE_REF, un almacén de campaña en disco y un
  checkout por job, desacoplado en SOURCE_REF como actions/checkout) y los bloques `run:` REALES de cada paso, leídos de
  los YAML y ejecutados con `bash -eo pipefail` (como `shell: bash`), en el orden de la cadena:
    P11 registrar (orden 10) → P11 PENDING (orden 11) → P24 acreditar (orden 20) → puerta de generación de P20 →
    P30 «Acreditar SHA efectivo…» → re-aplicación del cierre (`campana_registro.py componer`) sobre main.
  En cada tramo comprueba que la identidad que queda escrita es SOURCE_REF y que todo commit citado existe en «GitHub».
  Con el código de main falla en el primer punto roto (P11 PENDING guarda el commit del ensayo); con el arreglo, entero.
TRAMOS SIMULADOS (necesitan Actions o R2):
  - P11 registrar: exige el paquete de fuentes del INE; su captura (orden 10) se escribe a mano con una ruta de registro.
  - Artefactos de Actions (`gh api …/artifacts`, `gh run download`, upload-artifact): un `gh` de prueba que lee una carpeta.
  - Cierre: `cerrar` exige R2 y los manifiestos de P20/P30; se ejecuta `componer`, la misma re-aplicación sobre main.
"""
from __future__ import annotations

import base64
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

import yaml

from tests.test_pre_m04_evidence_pipeline import SHA_A, SHA_C, SHA_D, write_fixture

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github" / "workflows"
TID = "nac08"
EDICION = "2025"
CAMPANA = "c-t690-ensayo"
# Un solo run: la P00 llama a P10, P20 y P30 como reutilizables (mismo github.run_id; source_package_run_id = github.run_id).
RUN = "123"  # el run del paquete de fuentes de la fixture
RUN_P10 = RUN_P20 = RUN_P30 = RUN
PAQUETE = f"ddd-source-package-{TID}-2025-{RUN}"
CONTRATO = f"territorios/{TID}/config/{TID}_2025.yaml"
CLAVES_COMMIT = ("source_commit", "pre_m04_source_commit", "checkout_sha", "head_sha")


def git(root: Path, *args: str) -> str:
    r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], cwd=root,
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise AssertionError(f"git {' '.join(args)}: {r.stderr}")
    return r.stdout.strip()


def paso(workflow: str, job: str, nombre: str) -> str:
    """El bloque `run:` real de un paso (por `name` o `id`)."""
    doc = yaml.safe_load((WF / workflow).read_text(encoding="utf-8"))
    for s in doc["jobs"][job]["steps"]:
        if nombre in (s.get("name"), s.get("id")):
            run = s["run"]
            if "${{" in run:
                raise AssertionError(f"{workflow}/{job}/{nombre}: el paso usa expresiones de GitHub; no se puede ejecutar tal cual")
            return run
    raise AssertionError(f"{workflow}/{job}: no existe el paso {nombre!r}")


def commits_citados(valor) -> list[str]:
    if isinstance(valor, dict):
        out = []
        for k, v in valor.items():
            if k in CLAVES_COMMIT and isinstance(v, str) and re.fullmatch(r"[0-9a-f]{40}", v):
                out.append(v)
            out += commits_citados(v)
        return out
    if isinstance(valor, list):
        return [c for v in valor for c in commits_citados(v)]
    return []


GH_FALSO = textwrap.dedent('''\
    #!{python}
    """`gh` de prueba: artefactos del run desde $GH_FALSO_DIR (lista en artifacts.json, contenido en <nombre>/)."""
    import json, os, shutil, sys
    from pathlib import Path
    base = Path(os.environ["GH_FALSO_DIR"])
    a = sys.argv[1:]
    if a[:1] == ["api"] and "/artifacts" in a[1]:
        print((base / "artifacts.json").read_text())
    elif a[:2] == ["run", "download"]:
        nombre, destino = a[a.index("--name") + 1], a[a.index("--dir") + 1]
        shutil.copytree(base / nombre, destino, dirs_exist_ok=True)
    else:
        sys.exit("gh de prueba: orden no prevista: " + " ".join(a))
    ''')


class Escenario:
    def __init__(self, base: Path):
        self.base = base
        self.almacen = base / "almacen"
        self.artefactos = base / "artefactos"
        self.artefactos.mkdir()
        (self.artefactos / "artifacts.json").write_text(json.dumps({"artifacts": []}), encoding="utf-8")
        self.bin = base / "bin"
        self.bin.mkdir()
        for nombre in ("python", "python3"):
            os.symlink(sys.executable, self.bin / nombre)
        gh = self.bin / "gh"
        gh.write_text(GH_FALSO.format(python=sys.executable), encoding="utf-8")
        gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
        self._semilla()

    def _semilla(self) -> None:
        seed = self.base / "seed"
        seed.mkdir()
        _, m03, job = write_fixture(seed, partitioned=False)
        shutil.move(str(m03), self.base / "m03")
        shutil.move(str(job), self.base / "job.json")
        os.rename(seed / "territorios/demo", seed / f"territorios/{TID}")
        os.rename(seed / f"territorios/{TID}/config/demo_2025.yaml", seed / CONTRATO)
        for rel in ("configuracion/catalogo_preparacion.yaml", CONTRATO):
            p = seed / rel
            p.write_text(p.read_text(encoding="utf-8").replace("demo", TID), encoding="utf-8")
        (seed / f"territorios/{TID}/config/fuentes_oficiales.yaml").write_text(
            yaml.safe_dump({"territory": {"id": TID, "edition": EDICION}}), encoding="utf-8")
        (seed / "configuracion/catalogo_territorios_espana_2025.yaml").write_text(
            f"territories:\n  - {{territory_id: {TID}, name: Demo}}\n", encoding="utf-8")
        robot = re.search(r"RUTAS_ROBOT: '[^']+'", (WF / "p90-automatico.yml").read_text(encoding="utf-8")).group(0)
        (seed / ".github/workflows").mkdir(parents=True)
        (seed / ".github/workflows/p90-automatico.yml").write_text(f"env:\n  {robot}\n", encoding="utf-8")
        git(seed, "init", "-q", "-b", "main")
        git(seed, "add", ".")
        git(seed, "commit", "-q", "-m", "versión de la campaña")
        self.source_ref = git(seed, "rev-parse", "HEAD")
        self.github = self.base / "github.git"
        git(self.base, "clone", "-q", "--bare", str(seed), str(self.github))

    def checkout(self, nombre: str) -> Path:
        """actions/checkout de SOURCE_REF; el código del repositorio (herramientas, ddd_core) se enlaza sin versionarlo."""
        co = self.base / nombre
        git(self.base, "clone", "-q", str(self.github), str(co))
        git(co, "checkout", "-q", "--detach", self.source_ref)
        for d in ("herramientas", "ddd_core"):
            os.symlink(ROOT / d, co / d)
        with (co / ".git/info/exclude").open("a", encoding="utf-8") as f:
            f.write("/herramientas\n/ddd_core\n/.ddd-*\n")
        return co

    def ejecutar(self, co: Path, workflow: str, job: str, nombre: str, env: dict, salidas: dict | None = None) -> dict:
        """Ejecuta el `run:` real con `bash -eo pipefail` y devuelve sus salidas ($GITHUB_OUTPUT)."""
        out = self.base / f"output-{job}-{abs(hash(nombre))}"
        out.write_text("", encoding="utf-8")
        temp = self.base / f"runner_temp-{job}"
        temp.mkdir(exist_ok=True)
        entorno = dict(os.environ, PATH=f"{self.bin}{os.pathsep}{os.environ.get('PATH', '')}",
                       PYTHONPATH=str(ROOT), GITHUB_OUTPUT=str(out), RUNNER_TEMP=str(temp),
                       GITHUB_REF_NAME="main", GITHUB_REPOSITORY="propietario/ddd", GITHUB_RUN_ATTEMPT="1",
                       GITHUB_SHA=self.source_ref, GH_FALSO_DIR=str(self.artefactos), GH_TOKEN="x",
                       ALMACEN=f"dir:{self.almacen}", CAMPANA=CAMPANA, CAMPANA_TERRITORIO=TID, **env)
        r = subprocess.run(["bash", "-eo", "pipefail", "-c", paso(workflow, job, nombre)], cwd=co,
                           capture_output=True, text=True, env=entorno)
        if r.returncode != 0:
            raise AssertionError(f"{workflow} / {job} / {nombre}: rc={r.returncode}\n{r.stdout[-3000:]}\n{r.stderr[-4000:]}")
        return dict(l.split("=", 1) for l in out.read_text(encoding="utf-8").splitlines() if "=" in l)

    def subir_artefacto(self, nombre: str, ficheros: dict[str, Path]) -> None:
        d = self.artefactos / nombre
        d.mkdir(parents=True, exist_ok=True)
        for rel, origen in ficheros.items():
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(origen, d / rel) if origen.is_file() else shutil.copytree(origen, d / rel)
        lista = json.loads((self.artefactos / "artifacts.json").read_text(encoding="utf-8"))
        digest = {f"ddd-state-{RUN_P20}-M03": SHA_C, f"ddd-state-{RUN_P20}-M03U": SHA_D,
                  f"ddd-internal-units-{RUN_P20}": SHA_A}.get(nombre, "0" * 64)
        lista["artifacts"].append({"name": nombre, "expired": False, "digest": f"sha256:{digest}"})
        (self.artefactos / "artifacts.json").write_text(json.dumps(lista), encoding="utf-8")

    def existe_en_github(self, sha: str) -> bool:
        return subprocess.run(["git", "cat-file", "-e", f"{sha}^{{commit}}"], cwd=self.github,
                              capture_output=True).returncode == 0


@unittest.skipUnless(shutil.which("git") and shutil.which("bash"), "git y bash necesarios")
class EnsayoCompletoCampanaTests(unittest.TestCase):
    def assertIdentidad(self, tramo: str, doc: dict, e: Escenario) -> None:
        self.assertEqual(doc.get("source_commit"), e.source_ref,
                         f"{tramo}: source_commit no es SOURCE_REF (¿el commit local del ensayo?)")
        for sha in commits_citados(doc):
            self.assertTrue(e.existe_en_github(sha), f"{tramo}: cita {sha}, que no existe en GitHub")

    def test_recorrido_en_campana_con_la_identidad_del_codigo(self):
        with tempfile.TemporaryDirectory() as td:
            e = Escenario(Path(td))
            evidencia = f"territorios/{TID}/evidencia/catalogo/generation_preflight_{EDICION}.json"

            # P11 registrar (orden 10), simulado: su captura, con una ruta de registro.
            captura = e.almacen / f"campanas/{CAMPANA}/registro/{TID}/10-p11_registrar/1.json"
            captura.parent.mkdir(parents=True)
            contenido = base64.b64encode(b'{"registro": "P11"}\n').decode()
            captura.write_text(json.dumps({"entradas": [{"ruta": f"territorios/{TID}/evidencia/p11_registro.json",
                                                         "tipo": "nuevo", "contenido": contenido}]}), encoding="utf-8")

            # P11 PENDING (orden 11): ensayo, evaluación PENDING, persistencia y captura.
            co = e.checkout("p11_generation_pending")
            job = dict(TERRITORY_ID=TID, EDITION=EDICION, RUN_ID=RUN_P10, TARGET_BRANCH="main")
            base = e.ejecutar(co, "p10-fuentes.yml", "p11_generation_pending", "ensayo_campana", job)["base"]
            self.assertNotEqual(base, e.source_ref, "el ensayo debe dejar un commit local, como en el run real")
            cand = e.ejecutar(co, "p10-fuentes.yml", "p11_generation_pending", "candidate", job)
            e.ejecutar(co, "p10-fuentes.yml", "p11_generation_pending", "persist",
                       dict(job, CONTRACT_PATH=cand["contract_path"], SOURCE_COMMIT=cand["source_commit"]))
            self.assertIdentidad("P11 PENDING", json.loads((co / evidencia).read_text(encoding="utf-8")), e)
            e.ejecutar(co, "p10-fuentes.yml", "p11_generation_pending", "Capturar el registro (campaña)",
                       dict(job, BASE=base))

            # P24 acreditar (orden 20): ensayo con las capturas 10 y 11, artefactos del run y los tres comandos reales.
            co = e.checkout("pre_m04_evidence")
            job = dict(PARAMS=CONTRATO, TERRITORY_ID=TID, SOURCE_REF=e.source_ref, GITHUB_RUN_ID=RUN_P20,
                       SOURCE_EVIDENCE_RUN_ID="", SOURCE_EVIDENCE_ARTIFACT_NAME="",
                       SOURCE_EVIDENCE_ARTIFACT_SHA256="", SOURCE_EVIDENCE_PACKAGE_SHA256="")
            e.subir_artefacto(f"ddd-state-{RUN_P20}-M03", {"report.json": e.base / "m03" / "report.json"})
            e.subir_artefacto(f"ddd-state-{RUN_P20}-M03U", {})
            e.subir_artefacto(f"ddd-internal-units-{RUN_P20}", {"job.json": e.base / "job.json"})
            base = e.ejecutar(co, "p20-distritos.yml", "pre_m04_evidence", "ensayo_campana", job)["base"]
            self.assertEqual(git(co, "rev-parse", "HEAD^"), e.source_ref)
            e.ejecutar(co, "p20-distritos.yml", "pre_m04_evidence", "Recuperar artefactos reales pre-M04", job)
            habilitado = e.ejecutar(co, "p20-distritos.yml", "pre_m04_evidence", "persist", job)["enabled_source_ref"]
            handoff = e.base / "runner_temp-pre_m04_evidence" / f"ddd-pre-m04-evidence-{RUN_P20}.json"
            entregada = json.loads(handoff.read_text(encoding="utf-8"))
            self.assertIdentidad("P24 evidencia", entregada, e)
            self.assertEqual(entregada.get("campaign_state_base"), base)
            self.assertFalse(e.existe_en_github(habilitado), "el registro de P24 no debe llegar a GitHub")
            contrato = yaml.safe_load((co / CONTRATO).read_text(encoding="utf-8"))
            self.assertEqual(contrato["generation_state"]["pre_m04_source_commit"], e.source_ref)
            e.ejecutar(co, "p20-distritos.yml", "pre_m04_evidence", "Capturar el registro (campaña)",
                       dict(job, BASE=base))
            preflight = f"ddd-generation-preflight-{TID}-{RUN_P20}"
            e.subir_artefacto(preflight, {handoff.name: handoff})

            # Puerta de generación de P20 (resolver_interfaz, sin ensayo): recibe la evidencia de P24.
            co = e.checkout("resolver_interfaz")
            shutil.copytree(e.artefactos / preflight, co / ".ddd-generation-preflight")
            e.ejecutar(co, "p20-distritos.yml", "resolver_interfaz", "Validar puerta efectiva antes de Formación inicial",
                       dict(TERRITORY_ID=TID, EDITION=EDICION, GENERATION_PREFLIGHT_ARTIFACT_NAME=preflight,
                            SOURCE_PACKAGE_RUN_ID=RUN, SOURCE_PACKAGE_ARTIFACT_NAME=PAQUETE,
                            SOURCE_PACKAGE_ARTIFACT_SHA256=f"sha256:{SHA_A}"))

            # P30: el SHA de cálculo sale del checkout de incorporación (sin ensayo).
            co = e.checkout("incorporar")
            sha_p30 = e.ejecutar(co, "p30-resultados-electorales.yml", "incorporar",
                                 "Acreditar SHA efectivo del checkout de incorporación M08",
                                 dict(GITHUB_RUN_ID=RUN_P30))["source_commit"]
            self.assertEqual(sha_p30, e.source_ref)

            # Cierre: re-aplica sobre main las capturas de la campaña; nada de lo que entra cita un commit del ensayo.
            destino = e.base / "destino"
            git(e.base, "clone", "-q", "--branch", "main", str(e.github), str(destino))
            r = subprocess.run([sys.executable, str(ROOT / "herramientas/campana_registro.py"), "componer",
                                "--almacen", f"dir:{e.almacen}", "--campana", CAMPANA, "--territorios", TID,
                                "--root-dir", str(destino)], capture_output=True, text=True,
                               env=dict(os.environ, PYTHONPATH=str(ROOT)))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIdentidad("cierre (evidencia en main)",
                                 json.loads((destino / evidencia).read_text(encoding="utf-8")), e)
            contrato = yaml.safe_load((destino / CONTRATO).read_text(encoding="utf-8"))
            self.assertEqual(contrato["generation_state"]["pre_m04_source_commit"], e.source_ref)
            for sha in commits_citados(contrato) + commits_citados(
                    yaml.safe_load((destino / "configuracion/catalogo_preparacion.yaml").read_text(encoding="utf-8"))):
                self.assertTrue(e.existe_en_github(sha), f"cierre: cita {sha}, que no existe en GitHub")


if __name__ == "__main__":
    unittest.main()
