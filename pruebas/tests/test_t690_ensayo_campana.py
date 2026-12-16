"""PROYECTO: Diputado de Distrito
PRUEBA: T-690 (ampliada), ensayo completo del recorrido en campaña con la identidad del código.
VERSIÓN: 1.2.1
CAMBIOS: 1.2.1 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t690_ensayo_campana_v1.2.0_20261207.py
FECHA: 2026-12-07
ANTERIOR (1.1.1): archivo/legacy/tests/test_t690_ensayo_campana_v1.1.1_20261204.py
CAMBIOS 1.2.0: T-598b: los productos de la cadena van a R2 (`motor/herramientas/producto_r2.py`), no a Actions. El escenario trae una
  `aws` de prueba sobre una carpeta (bucket); cada artefacto simulado se sube también a R2 (el primero de cada nombre, como el
  `gh` de prueba entrega el primero), los nombres se leen también de los pasos `producto_r2.py subir|bajar --nombre "$PRODUCTO"`
  y el manifiesto M06 lleva la identidad de R2; la auditoría de nombres con run_id mira también esos pasos (sin ellos era
  vacua). Los pasos `run:` siguen siendo los reales.
ANTERIOR (1.1.0): archivo/legacy/tests/test_t690_ensayo_campana_v1.1.0_20261204.py
CAMBIOS 1.1.1: T-721: `_artefactos_de(..., "download")` reconoce también el paso que baja por `herramientas.descargar_artefacto` (nombre en `env.ART_NAME`). Nada más cambia.
ANTERIOR de la 1.1.0: archivo/legacy/tests/test_t690_ensayo_campana_v1.0.0_20261202.py
CAMBIOS 1.1.0: T-694: ensayo con DOS territorios en la misma P00 (`DosTerritoriosEnLaMismaP00`): los nombres de artefacto
  se calculan con las expresiones REALES de los YAML (P00 cadena → P20 «acreditar» → P21-P24, y la ruta «generar»), y los
  pasos `run:` reales (`entrada`, «Resolver estado anterior», P24) corren con `bash -eo pipefail`. El `gh` de prueba admite,
  como GitHub, varios artefactos con el mismo nombre en un run (baja el primero) y el filtro `?name=`. Con el código de
  T-690 cae en el primer choque (P21 baja el paquete del otro territorio); con T-694 pasa. Más: la guarda cerrada de
  `entrada` y de P30 (código 23) y la auditoría estática de nombres (todo nombre con run_id lleva territorio o espacio).
CAMBIOS 1.0.0: fichero nuevo.
MOTIVO: run 46930295861 (nac08). En campaña, cada job de registro empieza con el «Registro en ensayo» y HEAD pasa a
  ser un commit local que nunca llega a GitHub; varios pasos lo tomaban como identidad del código. Regla (propietario,
  T-690 ampliada): la identidad del código es SOURCE_REF (el github.sha de la P00); la base del ensayo solo es
  trazabilidad (`campaign_state_base`); el commit del ensayo se acepta solo con `checkout_inmovil.commit_de_codigo`.
QUÉ HACE: repositorios git locales reales (un «GitHub» bare con SOURCE_REF, un almacén de campaña en disco y un
  checkout por job, desacoplado en SOURCE_REF como actions/checkout) y los bloques `run:` REALES de cada paso, leídos de
  los YAML y ejecutados con `bash -eo pipefail` (como `shell: bash`; solo se sustituyen las expresiones `${{ }}`
  declaradas), en el orden de la cadena:
    P10 (P11 registrar, P11 PENDING) → acreditar (P24) → puerta de generación de P20 → P26 registrar → puerta 02 →
    P30 (SHA de cálculo y registro en `persistidor/`) → cierre en main.
  Entre jobs main avanza en GitHub (un robot y un cambio ajeno), para no confundir «main se movió» con «HEAD local».
  En cada tramo comprueba que la identidad escrita es SOURCE_REF y que todo commit citado existe en «GitHub»; al final,
  que el cierre conserva los avances de main. Con el código de main falla en el primer punto roto (P11 PENDING guarda el
  commit del ensayo); con el arreglo pasa entero.
TRAMOS SIMULADOS (necesitan Actions, R2 o el motor; una línea cada uno):
  - P11 registrar: exige el paquete de fuentes del INE; se escribe su captura (orden 10) con una ruta de registro.
  - M04-M06 (motor) y el manifiesto M06: artefactos mínimos (auditoría PASS, un M06) y un manifiesto con los campos que
    lee el registro y el checkout_sha de `checkout_inmovil`.
  - Artefactos de Actions (`gh api …/artifacts`, `gh run download`, upload-artifact): un `gh` de prueba sobre una carpeta.
  - «Archivo en origen» de P26 y P30: exige R2 y no lee identidad de git; no se ejecuta.
  - Puerta 02: exige el runtime geoespacial y el M06 real; se comprueba en su YAML que no hace ensayo ni lee git.
  - Cierre: `cerrar` exige el estado de campaña en R2 (semáforo, pasos y huellas); se ejecuta `componer`, su
    re-aplicación, sobre el main avanzado, y el commit se empuja.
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

from tests import _t598b  # T-598b: R2 simulado
from tests.test_pre_m04_evidence_pipeline import SHA_A, SHA_C, SHA_D, write_fixture

ROOT = Path(__file__).resolve().parents[2]
WF = ROOT / ".github" / "workflows"
TID = "nac08"
EDICION = "2025"
CAMPANA = "c-t690-ensayo"
# Un solo run: la P00 llama a P10, P20 y P30 como reutilizables (mismo github.run_id; source_package_run_id = github.run_id).
RUN = "123"  # el run del paquete de fuentes de la fixture
RUN_P10 = RUN_P20 = RUN_P30 = RUN
PAQUETE = f"ddd-source-package-{TID}-2025-{RUN}"
CONTRATO = f"motor/territorios/{TID}/config/{TID}_2025.yaml"
CLAVES_COMMIT = ("source_commit", "pre_m04_source_commit", "checkout_sha", "head_sha")


def git(root: Path, *args: str) -> str:
    r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], cwd=root,
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise AssertionError(f"git {' '.join(args)}: {r.stderr}")
    return r.stdout.strip()


def paso(workflow: str, job: str, nombre: str, expresiones: dict | None = None) -> str:
    """El bloque `run:` real de un paso (por `name` o `id`); solo se sustituyen las expresiones `${{ … }}` declaradas."""
    doc = yaml.safe_load((WF / workflow).read_text(encoding="utf-8"))
    for s in doc["jobs"][job]["steps"]:
        if nombre in (s.get("name"), s.get("id")):
            run = s["run"]
            for expr, valor in (expresiones or {}).items():
                run = run.replace("${{ " + expr + " }}", valor)
            if "${{" in run:
                raise AssertionError(f"{workflow}/{job}/{nombre}: expresión de GitHub sin valor declarado")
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
        texto = (base / "artifacts.json").read_text()
        if "name=" in a[1]:  # como GitHub: `?name=` filtra por nombre exacto (T-694)
            nombre = a[1].split("name=", 1)[1].split("&", 1)[0]
            lista = json.loads(texto)
            lista["artifacts"] = [x for x in lista["artifacts"] if x["name"] == nombre]
            texto = json.dumps(lista)
        if "--jq" in a:  # como `gh --jq`: cadenas sin comillas
            import subprocess
            texto = subprocess.run(["jq", "-r", a[a.index("--jq") + 1]], input=texto, capture_output=True,
                                   text=True, check=True).stdout
        print(texto, end="")
    elif a[:2] == ["run", "download"]:
        nombre, destino = a[a.index("--name") + 1], a[a.index("--dir") + 1]
        # Con nombres repetidos en el run, GitHub entrega uno (aquí, el primero subido): el de otro territorio (T-694).
        lista = json.loads((base / "artifacts.json").read_text())["artifacts"]
        hit = next((x for x in lista if x["name"] == nombre), None)
        if hit is None:
            sys.exit("gh de prueba: no existe el artefacto " + nombre)
        shutil.copytree(base / hit.get("dir", nombre), destino, dirs_exist_ok=True)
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
        # T-598b: los productos van a R2 (`motor/herramientas/producto_r2.py`): `aws` de prueba sobre una carpeta que hace de bucket.
        self.r2, self.identidades = _t598b.r2_simulado(base), {}
        os.symlink(Path(self.r2["PATH_R2"]) / "aws", self.bin / "aws")
        self._semilla()

    def _semilla(self) -> None:
        seed = self.base / "seed"
        seed.mkdir()
        _, m03, job = write_fixture(seed, partitioned=False)
        shutil.move(str(m03), self.base / "m03")
        shutil.move(str(job), self.base / "job.json")
        os.rename(seed / "motor/territorios/demo", seed / f"motor/territorios/{TID}")
        os.rename(seed / f"motor/territorios/{TID}/config/demo_2025.yaml", seed / CONTRATO)
        for rel in ("motor/configuracion/catalogo_preparacion.yaml", CONTRATO):
            p = seed / rel
            p.write_text(p.read_text(encoding="utf-8").replace("demo", TID), encoding="utf-8")
        (seed / f"motor/territorios/{TID}/config/fuentes_oficiales.yaml").write_text(
            yaml.safe_dump({"territory": {"id": TID, "edition": EDICION}}), encoding="utf-8")
        (seed / "motor/configuracion/catalogo_territorios_espana_2025.yaml").write_text(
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

    def avanzar_main(self, n: int) -> str:
        """Otro commit llega a main en GitHub entre dos jobs (un robot de registro y un cambio ajeno)."""
        tmp = self.base / f"avance-{n}"
        git(self.base, "clone", "-q", "--branch", "main", str(self.github), str(tmp))
        (tmp / "motor/orchestracion").mkdir(parents=True, exist_ok=True)
        (tmp / f"motor/orchestracion/robot_{n}.json").write_text(json.dumps({"avance": n}) + "\n", encoding="utf-8")
        (tmp / f"ajeno_{n}.txt").write_text(f"{n}\n", encoding="utf-8")
        git(tmp, "add", ".")
        git(tmp, "commit", "-q", "-m", f"main avanza {n}")
        git(tmp, "push", "-q", "origin", "HEAD:main")
        sha = git(tmp, "rev-parse", "HEAD")
        shutil.rmtree(tmp)
        return sha

    def checkout(self, nombre: str) -> Path:
        """actions/checkout de SOURCE_REF; el código del repositorio (herramientas, ddd_core) se enlaza sin versionarlo."""
        co = self.base / nombre
        git(self.base, "clone", "-q", str(self.github), str(co))
        git(co, "checkout", "-q", "--detach", self.source_ref)
        (co / "motor").mkdir(exist_ok=True)
        for d in ("herramientas", "ddd_core"):
            os.symlink(ROOT / "motor" / d, co / "motor" / d)
        with (co / ".git/info/exclude").open("a", encoding="utf-8") as f:
            f.write("/motor/herramientas\n/motor/ddd_core\n/.ddd-*\n")
        return co

    def ejecutar(self, co: Path, workflow: str, job: str, nombre: str, env: dict,
                 expresiones: dict | None = None) -> dict:
        """Ejecuta el `run:` real con `bash -eo pipefail` y devuelve sus salidas ($GITHUB_OUTPUT)."""
        out = self.base / f"output-{job}-{abs(hash(nombre))}"
        out.write_text("", encoding="utf-8")
        temp = self.base / f"runner_temp-{job}"
        temp.mkdir(exist_ok=True)
        entorno = dict(os.environ, PATH=f"{self.bin}{os.pathsep}{os.environ.get('PATH', '')}",
                       PYTHONPATH=os.pathsep.join((str(ROOT / "motor"), str(ROOT))), GITHUB_OUTPUT=str(out), RUNNER_TEMP=str(temp),
                       GITHUB_REF_NAME="main", GITHUB_REPOSITORY="propietario/ddd", GITHUB_RUN_ATTEMPT="1",
                       GITHUB_SHA=self.source_ref, GH_FALSO_DIR=str(self.artefactos), GH_TOKEN="x",
                       ALMACEN=f"dir:{self.almacen}", CAMPANA=CAMPANA, CAMPANA_TERRITORIO=TID,
                       **{k: v for k, v in self.r2.items() if k != "PATH_R2"})
        entorno.update(env)
        r = subprocess.run(["bash", "-eo", "pipefail", "-c", paso(workflow, job, nombre, expresiones)], cwd=co,
                           capture_output=True, text=True, env=entorno)
        if r.returncode != 0:
            raise AssertionError(f"{workflow} / {job} / {nombre}: rc={r.returncode}\n{r.stdout[-3000:]}\n{r.stderr[-4000:]}")
        return dict(l.split("=", 1) for l in out.read_text(encoding="utf-8").splitlines() if "=" in l)

    def subir_artefacto(self, nombre: str, ficheros: dict[str, Path], digest: str | None = None) -> None:
        """Como upload-artifact: un nombre repetido en el run NO falla (GitHub lo admitió 15 veces en 46961719612)."""
        lista = json.loads((self.artefactos / "artifacts.json").read_text(encoding="utf-8"))
        repes = sum(1 for x in lista["artifacts"] if x["name"] == nombre)
        carpeta = nombre if not repes else f"{nombre}#{repes}"
        d = self.artefactos / carpeta
        d.mkdir(parents=True, exist_ok=True)
        for rel, origen in ficheros.items():
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(origen, d / rel) if origen.is_file() else shutil.copytree(origen, d / rel)
        digest = digest or {f"ddd-state-{RUN_P20}-M03": SHA_C, f"ddd-state-{RUN_P20}-M03U": SHA_D,
                            f"ddd-internal-units-{RUN_P20}": SHA_A}.get(nombre, "0" * 64)
        lista["artifacts"].append({"name": nombre, "expired": False, "digest": f"sha256:{digest}", "dir": carpeta})
        (self.artefactos / "artifacts.json").write_text(json.dumps(lista), encoding="utf-8")
        if not repes:  # T-598b: también a R2 (el primero, como el `gh` de prueba entrega el primero)
            if not any(d.iterdir()):  # R2 no guarda un producto vacío: el mínimo del ensayo lleva una marca
                (d / "vacio.txt").write_text(nombre, encoding="utf-8")
            self.identidades[nombre] = _t598b.subir_producto(self.r2, RUN, nombre, d)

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
            evidencia = f"motor/territorios/{TID}/evidencia/catalogo/generation_preflight_{EDICION}.json"
            avances = []

            # P11 registrar (orden 10), simulado: su captura, con una ruta de registro.
            captura = e.almacen / f"campanas/{CAMPANA}/registro/{TID}/10-p11_registrar/1.json"
            captura.parent.mkdir(parents=True)
            contenido = base64.b64encode(b'{"registro": "P11"}\n').decode()
            captura.write_text(json.dumps({"entradas": [{"ruta": f"motor/territorios/{TID}/evidencia/p11_registro.json",
                                                         "tipo": "nuevo", "contenido": contenido}]}), encoding="utf-8")

            # P11 PENDING (orden 11): ensayo, evaluación PENDING, persistencia y captura.
            co = e.checkout("p11_generation_pending")
            job = dict(TERRITORY_ID=TID, EDITION=EDICION, RUN_ID=RUN, TARGET_BRANCH="main")
            base = e.ejecutar(co, "p10-fuentes.yml", "p11_generation_pending", "ensayo_campana", job)["base"]
            self.assertNotEqual(base, e.source_ref, "el ensayo debe dejar un commit local, como en el run real")
            cand = e.ejecutar(co, "p10-fuentes.yml", "p11_generation_pending", "candidate", job)
            e.ejecutar(co, "p10-fuentes.yml", "p11_generation_pending", "persist",
                       dict(job, CONTRACT_PATH=cand["contract_path"], SOURCE_COMMIT=cand["source_commit"]))
            self.assertIdentidad("P11 PENDING", json.loads((co / evidencia).read_text(encoding="utf-8")), e)
            e.ejecutar(co, "p10-fuentes.yml", "p11_generation_pending", "Capturar el registro (campaña)",
                       dict(job, BASE=base))
            avances.append(e.avanzar_main(1))

            # Acreditar, P24 (orden 20): ensayo con las capturas 10 y 11, artefactos del run y los tres comandos reales.
            co = e.checkout("pre_m04_evidence")
            job = dict(PARAMS=CONTRATO, TERRITORY_ID=TID, SOURCE_REF=e.source_ref, GITHUB_RUN_ID=RUN,
                       SOURCE_EVIDENCE_RUN_ID="", SOURCE_EVIDENCE_ARTIFACT_NAME="",
                       SOURCE_EVIDENCE_ARTIFACT_SHA256="", SOURCE_EVIDENCE_PACKAGE_SHA256="")
            e.subir_artefacto(f"ddd-state-{RUN}-M03", {"report.json": e.base / "m03" / "report.json"})
            e.subir_artefacto(f"ddd-state-{RUN}-M03U", {})
            e.subir_artefacto(f"ddd-internal-units-{RUN}", {"job.json": e.base / "job.json"})
            base = e.ejecutar(co, "p20-distritos.yml", "pre_m04_evidence", "ensayo_campana", job)["base"]
            self.assertEqual(git(co, "rev-parse", "HEAD^"), e.source_ref)
            e.ejecutar(co, "p20-distritos.yml", "pre_m04_evidence", "Recuperar artefactos reales pre-M04", job)
            habilitado = e.ejecutar(co, "p20-distritos.yml", "pre_m04_evidence", "persist", job)["enabled_source_ref"]
            handoff = e.base / "runner_temp-pre_m04_evidence" / f"ddd-pre-m04-evidence-{RUN}.json"
            entregada = json.loads(handoff.read_text(encoding="utf-8"))
            self.assertIdentidad("P24 evidencia", entregada, e)
            self.assertEqual(entregada.get("campaign_state_base"), base)
            self.assertFalse(e.existe_en_github(habilitado), "el registro de P24 no debe llegar a GitHub")
            contrato = yaml.safe_load((co / CONTRATO).read_text(encoding="utf-8"))
            self.assertEqual(contrato["generation_state"]["pre_m04_source_commit"], e.source_ref)
            e.ejecutar(co, "p20-distritos.yml", "pre_m04_evidence", "Capturar el registro (campaña)",
                       dict(job, BASE=base))
            preflight = f"ddd-generation-preflight-{TID}-{RUN}"
            e.subir_artefacto(preflight, {handoff.name: handoff})
            avances.append(e.avanzar_main(2))

            # P20, puerta de generación (resolver_interfaz, sin ensayo): recibe la evidencia de P24.
            co = e.checkout("resolver_interfaz")
            shutil.copytree(e.artefactos / preflight, co / ".ddd-generation-preflight")
            e.ejecutar(co, "p20-distritos.yml", "resolver_interfaz", "Validar puerta efectiva antes de Formación inicial",
                       dict(TERRITORY_ID=TID, EDITION=EDICION, GENERATION_PREFLIGHT_ARTIFACT_NAME=preflight,
                            SOURCE_PACKAGE_RUN_ID=RUN, SOURCE_PACKAGE_ARTIFACT_NAME=PAQUETE,
                            SOURCE_PACKAGE_ARTIFACT_SHA256=f"sha256:{SHA_A}"))
            # M04-M06 (motor) son demasiado pesados para la CI: sus artefactos son mínimos (auditoría PASS y un M06).

            # P26 registrar (orden 22): ensayo con 10, 11 y 20; registro real del producto con su manifiesto M06.
            co = e.checkout("registrar")
            job = dict(PARAMS=CONTRATO, TERRITORY_ID=TID, ARTIFACT_NAMESPACE="", GH_REPO="propietario/ddd",
                       GITHUB_RUN_ID=RUN, FROM_STAGE="M01", M04_RESULT="success", M05_RESULT="success")
            e.subir_artefacto(f"ddd-state-{RUN}-M06", {"m06.geojson": e.base / "job.json"})
            auditoria = e.base / "production_status.json"
            auditoria.write_text(json.dumps({"decision": "PASS"}), encoding="utf-8")
            e.subir_artefacto(f"ddd-audit-{RUN}", {"production_status.json": auditoria})
            salida = e.ejecutar(co, "p20-distritos.yml", "registrar", "ensayo_campana", job)
            self.assertEqual(salida["checkout_original"], e.source_ref)
            e.ejecutar(co, "p20-distritos.yml", "registrar", "Recuperar los bytes M06 y auditoría ya empaquetados", job)
            self._manifiesto_m06(co, salida["checkout_original"], e)
            e.ejecutar(co, "p20-distritos.yml", "registrar", "Registrar producto territorial certificado",
                       dict(job, CHECKOUT_ORIGINAL=salida["checkout_original"]),
                       {"needs.entrada.outputs.source_ref || github.sha": e.source_ref})
            recibo = f"motor/territorios/{TID}/evidencia/catalogo/territorial_product_{EDICION}.json"
            self.assertIdentidad("P26 producto territorial", json.loads((co / recibo).read_text(encoding="utf-8")), e)
            # «Archivo en origen» (M06 a R2) no lee identidad de git y exige R2: no se ejecuta.
            e.ejecutar(co, "p20-distritos.yml", "registrar", "Capturar el registro (campaña)",
                       dict(job, BASE=salida["base"]))
            avances.append(e.avanzar_main(3))

            # Puerta 02 (_reutilizable-puerta-validacion): checkout de SOURCE_REF, sin ensayo ni identidad de git;
            # exige el runtime geoespacial y el M06 real. Se comprueba en el YAML que no toca git.
            puerta = yaml.safe_load((WF.parent / "actions/puerta-validacion/action.yml").read_text(encoding="utf-8"))  # T-655
            for s in puerta["runs"]["steps"]:
                if s.get("uses", "").startswith("actions/checkout"):
                    self.assertEqual(s["with"]["ref"], "${{ inputs.source_ref || github.sha }}")
                self.assertNotRegex(str(s.get("run", "")), r"campana_registro|rev-parse|git (commit|push)")

            # P30 incorporar (orden 30): SHA de cálculo del checkout raíz; registro en `persistidor/` con ensayo.
            co = e.checkout("incorporar")
            sha_p30 = e.ejecutar(co, "p30-resultados-electorales.yml", "incorporar", "capture_source",
                                 dict(GITHUB_RUN_ID=RUN))["source_commit"]
            self.assertEqual(sha_p30, e.source_ref)
            per = e.checkout("incorporar/persistidor")
            job = dict(TERRITORY_ID=TID, EDITION=EDICION, GITHUB_RUN_ID=RUN, ARTIFACT_NAMESPACE="")
            base = e.ejecutar(per, "p30-resultados-electorales.yml", "incorporar", "Registro en ensayo (campaña)",
                              job)["base"]
            self.assertNotEqual(base, e.source_ref)
            e.ejecutar(per, "p30-resultados-electorales.yml", "incorporar",
                       "Registrar disponibilidad del producto electoral",
                       dict(job, PRODUCT_DIGEST=f"sha256:{'e' * 64}"),
                       {"steps.capture_source.outputs.source_commit": sha_p30})
            recibo = f"motor/territorios/{TID}/evidencia/catalogo/electoral_product_{EDICION}.json"
            self.assertIdentidad("P30 producto electoral", json.loads((per / recibo).read_text(encoding="utf-8")), e)
            e.ejecutar(per, "p30-resultados-electorales.yml", "incorporar", "Capturar el registro (campaña)",
                       dict(job, BASE=base))
            avances.append(e.avanzar_main(4))

            # Cierre en main: `cerrar` exige el estado de campaña en R2 (semáforo, pasos y huellas); se ejecuta
            # `componer`, su re-aplicación, sobre el main que ha avanzado, y el commit se empuja a GitHub.
            destino = e.base / "destino"
            git(e.base, "clone", "-q", "--branch", "main", str(e.github), str(destino))
            r = subprocess.run([sys.executable, str(ROOT / "motor/herramientas/campana_registro.py"), "componer",
                                "--almacen", f"dir:{e.almacen}", "--campana", CAMPANA, "--territorios", TID,
                                "--root-dir", str(destino)], capture_output=True, text=True,
                               env=dict(os.environ, PYTHONPATH=os.pathsep.join((str(ROOT / "motor"), str(ROOT)))))
            self.assertEqual(r.returncode, 0, r.stderr)
            git(destino, "add", "-A")
            git(destino, "commit", "-q", "-m", f"P00 campaña {CAMPANA}: cierre")
            git(destino, "push", "-q", "origin", "HEAD:main")
            for n, sha in enumerate(avances, 1):
                self.assertTrue((destino / f"ajeno_{n}.txt").is_file(), f"el cierre perdió el avance {n} de main")
                self.assertEqual(subprocess.run(["git", "merge-base", "--is-ancestor", sha, "main"], cwd=e.github)
                                 .returncode, 0, f"el avance {n} de main no está en la historia del cierre")
            self.assertIdentidad("cierre (evidencia pre-M04)",
                                 json.loads((destino / evidencia).read_text(encoding="utf-8")), e)
            for rel in (f"motor/territorios/{TID}/evidencia/catalogo/territorial_product_{EDICION}.json",
                        f"motor/territorios/{TID}/evidencia/catalogo/electoral_product_{EDICION}.json"):
                self.assertIdentidad(f"cierre ({rel})", json.loads((destino / rel).read_text(encoding="utf-8")), e)
            contrato = yaml.safe_load((destino / CONTRATO).read_text(encoding="utf-8"))
            self.assertEqual(contrato["generation_state"]["pre_m04_source_commit"], e.source_ref)
            for rel in ("motor/configuracion/catalogo_preparacion.yaml", CONTRATO):
                for sha in commits_citados(yaml.safe_load((destino / rel).read_text(encoding="utf-8"))):
                    self.assertTrue(e.existe_en_github(sha), f"cierre: {rel} cita {sha}, que no existe en GitHub")
            for f in (destino / "motor/territorios").rglob("*.json"):
                for sha in commits_citados(json.loads(f.read_text(encoding="utf-8"))):
                    self.assertTrue(e.existe_en_github(sha), f"cierre: {f.relative_to(destino)} cita {sha}")

    def _codigo_encima(self, e: Escenario, nombre: str) -> Path:
        """Checkout de SOURCE_REF con un commit que toca código encima, aunque lleve el asunto del ensayo."""
        co = e.checkout(nombre)
        (co / "codigo.txt").write_text("otro motor\n", encoding="utf-8")
        git(co, "add", "codigo.txt")
        git(co, "commit", "-q", "-m", f"P00 campaña {CAMPANA}: re-aplicación de {TID} (ensayo)")
        return co

    def test_p11_pending_en_campana_rechaza_un_commit_de_codigo_encima(self):
        with tempfile.TemporaryDirectory() as td:
            e = Escenario(Path(td))
            co = self._codigo_encima(e, "p11_codigo")
            with self.assertRaisesRegex(AssertionError, r"rc=58[\s\S]*no es el commit del código"):
                e.ejecutar(co, "p10-fuentes.yml", "p11_generation_pending", "candidate",
                           dict(TERRITORY_ID=TID, EDITION=EDICION, RUN_ID=RUN, TARGET_BRANCH="main"))

    def test_p11_pending_sin_campana_conserva_el_checkout_de_la_promocion(self):
        """Sin campaña el checkout es promotion_sha (no GITHUB_SHA) y su HEAD es la identidad, como antes."""
        with tempfile.TemporaryDirectory() as td:
            e = Escenario(Path(td))
            co = self._codigo_encima(e, "p11_promocion")
            salida = e.ejecutar(co, "p10-fuentes.yml", "p11_generation_pending", "candidate",
                                dict(TERRITORY_ID=TID, EDITION=EDICION, RUN_ID=RUN, TARGET_BRANCH="main", CAMPANA=""))
            self.assertEqual(salida["source_commit"], git(co, "rev-parse", "HEAD"))

    def _manifiesto_m06(self, co: Path, original: str, e: Escenario) -> None:
        """Simulado (lo escribe manifest_generacion_territorial con el M06 real): solo los campos que lee el registro,
        con el checkout_sha que da `checkout_inmovil`, como el paso «Construir y materializar manifiesto M06 durable»."""
        from herramientas.checkout_inmovil import commit_de_codigo
        from herramientas.manifest_generacion_territorial import manifest_sha256

        # T-598b: el digest del M06 es la identidad de su índice canónico en R2 (la salida `identidad` de la subida).
        digest = f"sha256:{e.identidades[f'ddd-state-{RUN}-M06']}"
        manifiesto = {
            "schema": "ddd.territorial-generation-manifest/1.0",
            "identity": {"territory_id": TID, "edition": EDICION, "workflow_run_id": int(RUN),
                         "checkout_sha": commit_de_codigo(co, e.source_ref, original)},
            "artifacts": {"m06": {"artifact_name": f"ddd-state-{RUN}-M06", "artifact_sha256": digest}},
            "certification": {"decision": "PASS"},
        }
        manifiesto["manifest_sha256"] = manifest_sha256(manifiesto)
        ruta = co / f"motor/territorios/{TID}/evidencia/generaciones_m06/{RUN}.json"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps(manifiesto, indent=2) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------------------------------------------------
# T-694: dos territorios en la misma P00 (mismo github.run_id). Run 46961719612: 15 territorios, 14 con
# «PAQUETE_OTRO_TERRITORIO: el paquete es de nac02 y el contrato de nac05» en «P20 acreditar / P21».
# ---------------------------------------------------------------------------------------------------------------------
OTRO = "nac09"  # el segundo territorio de la matriz (TID = nac08 lleva la fixture completa de P24)
_REF = re.compile(r"(github\.run_id|inputs\.[a-z_]+|env\.[A-Z_]+|needs\.[a-z0-9_]+\.outputs\.[a-z0-9_]+"
                  r"|steps\.[a-z0-9_]+\.outputs\.[a-z0-9_]+)")


def _valor(expr: str, ctx: dict) -> str:
    """Evalúa SOLO las formas de expresión de GitHub que usan los nombres de artefacto; cualquier otra, error."""
    e = expr.strip()
    m = re.fullmatch(r"(.+?) != '' && format\('([^']*)', (.+?)\) \|\| ''", e)
    if m:
        return m.group(2).replace("{0}", _valor(m.group(3), ctx)) if _valor(m.group(1), ctx) != "" else ""
    m = re.fullmatch(r"(.+?) == 'true' && (format\(.+\)) \|\| ''", e)
    if m:
        return _valor(m.group(2), ctx) if _valor(m.group(1), ctx) == "true" else ""
    m = re.fullmatch(r"format\('([^']*)', (.+)\)", e)
    if m:
        s = m.group(1)
        for i, arg in enumerate(m.group(2).split(", ")):
            s = s.replace("{%d}" % i, _valor(arg, ctx))
        return s
    if _REF.fullmatch(e):
        if e not in ctx:
            raise AssertionError(f"el ensayo no declara el valor de {e}")
        return str(ctx[e])
    raise AssertionError(f"expresión de GitHub no prevista en un nombre de artefacto: {e}")


def nombre_yaml(plantilla: str, ctx: dict) -> str:
    return re.sub(r"\$\{\{ (.*?) \}\}", lambda m: _valor(m.group(1), ctx), plantilla)


def _wf(nombre: str) -> dict:
    return yaml.safe_load((WF / nombre).read_text(encoding="utf-8"))


def _artefactos_de(doc: dict, job: str, accion: str) -> list[tuple[str, str]]:
    """(nombre del paso, plantilla de `with.name`) de cada upload/download-artifact del job; T-721: (paso, `env.ART_NAME`) de cada
    bajada por `herramientas.descargar_artefacto`; T-598b: (paso, `env.PRODUCTO`) de cada `producto_r2.py subir|bajar --nombre
    "$PRODUCTO"` (el mismo nombre, ahora en R2)."""
    pasos = doc["jobs"][job]["steps"]
    orden = {"upload": "subir", "download": "bajar"}[accion]
    res = [(s.get("name") or s.get("id") or "", s["with"]["name"]) for s in pasos
           if f"{accion}-artifact" in s.get("uses", "") and "name" in (s.get("with") or {})]
    if accion == "download":  # T-721: el envoltorio único sustituye a `actions/download-artifact`
        res += [(s.get("name") or s.get("id") or "", s["env"]["ART_NAME"]) for s in pasos
                if "herramientas.descargar_artefacto" in str(s.get("run", "")) and "ART_NAME" in (s.get("env") or {})]
    res += [(s.get("name") or s.get("id") or "", s["env"]["PRODUCTO"]) for s in pasos  # T-598b
            if f'producto_r2.py {orden} --nombre "$PRODUCTO"' in str(s.get("run", "")) and "PRODUCTO" in (s.get("env") or {})]
    return res


class DosTerritoriosEnLaMismaP00(unittest.TestCase):
    """Ensayo de T-694: P00 cadena → P20 «acreditar» (P21-P24) y la ruta «generar» para nac08 y nac09 en el mismo run."""

    def _entrada(self, e: Escenario, territorio: str, ns: str, campana: str = CAMPANA) -> subprocess.CompletedProcess:
        run = paso("p20-distritos.yml", "entrada", "entrada")
        out = e.base / f"entrada-{territorio}-{abs(hash(ns))}"
        out.write_text("", encoding="utf-8")
        env = dict(os.environ, GITHUB_OUTPUT=str(out), GITHUB_RUN_ID=RUN, RUTA="acreditar",
                   IN_PARAMS=f"motor/territorios/{territorio}/config/{territorio}_2025.yaml", IN_MODE="execute",
                   IN_ARTIFACT_NAMESPACE=ns, IN_CAMPANA=campana, IN_PERSIST_STATE="true", IN_PREFLIGHT_ONLY="true",
                   IN_REQUIRE_UNIQUE_HASHES="false", IN_MOTOR="")
        for k in ("FROM_STAGE", "TO_STAGE", "CHECKPOINT_RUN_ID", "SOURCE_PACKAGE_RUN_ID", "SOURCE_PACKAGE_ARTIFACT_NAME",
                  "SOURCE_PACKAGE_ARTIFACT_SHA256", "EXECUTION_AUTHORIZATION", "SOURCE_REF", "INVOCATION_CONTEXT",
                  "OPTIMIZATION_ALGORITHM", "GERRYCHAIN_ENTRYPOINT", "SOURCE_EVIDENCE_RUN_ID",
                  "SOURCE_EVIDENCE_ARTIFACT_NAME", "SOURCE_EVIDENCE_ARTIFACT_SHA256", "SOURCE_EVIDENCE_PACKAGE_SHA256"):
            env.setdefault(f"IN_{k}", "")
        r = subprocess.run(["bash", "-eo", "pipefail", "-c", run], capture_output=True, text=True, env=env)
        r.salidas = dict(l.split("=", 1) for l in out.read_text(encoding="utf-8").splitlines() if "=" in l)
        return r

    def _marca(self, e: Escenario, territorio: str) -> Path:
        m = e.base / f"marca-{territorio}"
        m.mkdir(exist_ok=True)
        (m / "territorio.txt").write_text(territorio, encoding="utf-8")
        return m / "territorio.txt"

    def _bajar(self, e: Escenario, nombre: str, territorio: str, donde: str) -> None:
        destino = e.base / f"bajada-{territorio}-{abs(hash(nombre))}"
        r = subprocess.run(["gh", "run", "download", RUN, "--name", nombre, "--dir", str(destino)], capture_output=True,
                           text=True, env=dict(os.environ, PATH=f"{e.bin}{os.pathsep}{os.environ['PATH']}",
                                               GH_FALSO_DIR=str(e.artefactos)))
        self.assertEqual(r.returncode, 0, r.stderr)
        de = (destino / "territorio.txt").read_text(encoding="utf-8")
        self.assertEqual(de, territorio, f"{donde}: PAQUETE_OTRO_TERRITORIO: «{nombre}» es de {de} y el contrato de "
                                         f"{territorio} (run 46961719612)")

    def test_dos_territorios_no_comparten_ni_cruzan_artefactos(self):
        cadena, p20 = _wf("p00-cadena.yml"), _wf("p20-distritos.yml")
        with tempfile.TemporaryDirectory() as td:
            e = Escenario(Path(td))
            ns, subidos = {}, []

            def subir(nombre: str, territorio: str, ficheros: dict | None = None, digest: str | None = None):
                subidos.append(nombre)
                e.subir_artefacto(nombre, {"territorio.txt": self._marca(e, territorio), **(ficheros or {})}, digest)

            # P00 cadena → P20 `acreditar` (con el `with:` real) → `entrada` real: el espacio de cada territorio.
            for t in (OTRO, TID):  # el otro primero: con nombres repetidos, GitHub le entrega a nac08 el de nac09
                plantilla = cadena["jobs"]["acreditar"]["with"].get("artifact_namespace", "")
                entrada = self._entrada(e, t, nombre_yaml(plantilla, {"github.run_id": RUN,
                                                                      "needs.plan.outputs.territory_id": t}))
                self.assertEqual(entrada.returncode, 0, entrada.stderr)
                ns[t] = entrada.salidas["artifact_namespace"]
            ctx = {t: {"github.run_id": RUN, "needs.entrada.outputs.artifact_namespace": ns[t],
                       "needs.resolve.outputs.territory_id": t} for t in ns}

            # P21 «Verificar datos territoriales preparados» (official_sources): sus tres subidas, en los dos territorios.
            for t in (OTRO, TID):
                for _, plantilla in _artefactos_de(p20, "official_sources", "upload"):
                    subir(nombre_yaml(plantilla, ctx[t]), t)
            # P21 «Base territorial y población» (m01): baja las fuentes y el paquete. Aquí cayó el run 46961719612.
            for t in (TID, OTRO):
                for donde, plantilla in _artefactos_de(p20, "m01", "download"):
                    if "steps.state" in plantilla:
                        continue  # M01 no tiene estado anterior
                    self._bajar(e, nombre_yaml(plantilla, ctx[t]), t, f"P21 m01 / {donde}")

            # M01 → M02 → M03 → unidades internas: cada etapa sube su estado y la siguiente lo baja con el sufijo que
            # calcula el paso real «Resolver estado anterior».
            etapas = [("m01", "M01", ""), ("m02", "M02", "M01"), ("m03", "M03", "M02"), ("internal_units", None, "M03")]
            for job, etapa, previa in etapas:
                for t in (OTRO, TID):
                    if previa:
                        run = paso("p20-distritos.yml", job, "state",
                                   {"needs.entrada.outputs.artifact_namespace": ns[t]})
                        out = e.base / f"state-{job}-{t}"
                        out.write_text("", encoding="utf-8")
                        r = subprocess.run(["bash", "-eo", "pipefail", "-c", run], capture_output=True, text=True,
                                           env=dict(os.environ, GITHUB_OUTPUT=str(out), GITHUB_RUN_ID=RUN,
                                                    PREVIOUS_RESULT="success", M03_RESULT="success",
                                                    CHECKPOINT_RUN_ID=""))
                        self.assertEqual(r.returncode, 0, r.stderr)
                        st = dict(l.split("=", 1) for l in out.read_text(encoding="utf-8").splitlines())
                        bajada = [p for d, p in _artefactos_de(p20, job, "download") if "steps.state" in p][0]
                        self._bajar(e, nombre_yaml(bajada, {**ctx[t], "steps.state.outputs.run_id": st["run_id"],
                                                            "steps.state.outputs.artifact_suffix": st["artifact_suffix"],
                                                            "env.PREVIOUS_STAGE": previa}), t, f"{job} / estado {previa}")
                    if etapa:
                        estado = [p for d, p in _artefactos_de(p20, job, "upload") if p.startswith("ddd-state-")][0]
                        ficheros = {"report.json": e.base / "m03" / "report.json"} if (etapa == "M03" and t == TID) else {}
                        subir(nombre_yaml(estado, {**ctx[t], "env.STAGE": etapa}), t, ficheros,
                              SHA_C if (etapa == "M03" and t == TID) else None)
            for t in (OTRO, TID):  # internal_units: M03U y unidades internas (los digests de la fixture, solo nac08)
                for _, plantilla in _artefactos_de(p20, "internal_units", "upload"):
                    nombre = nombre_yaml(plantilla, ctx[t])
                    es_unidades = nombre.startswith("ddd-internal-units-")
                    ficheros = {"job.json": e.base / "job.json"} if (es_unidades and t == TID) else {}
                    digest = (SHA_A if es_unidades else SHA_D) if t == TID else None
                    subir(nombre, t, ficheros, digest)

            # P24 «Acreditar evidencia durable previa a Formación inicial»: pasos reales, con el `env` del job.
            env_p24 = p20["jobs"]["pre_m04_evidence"].get("env") or {}
            for t in (OTRO, TID):
                ns_p24 = nombre_yaml(env_p24.get("ARTIFACT_NAMESPACE", ""), ctx[t])
                co = e.checkout(f"pre_m04_evidence-{t}")
                e.ejecutar(co, "p20-distritos.yml", "pre_m04_evidence", "Recuperar artefactos reales pre-M04",
                           dict(GITHUB_RUN_ID=RUN, ARTIFACT_NAMESPACE=ns_p24))
                for carpeta in (".ddd-pre-m04-m03", ".ddd-pre-m04-partition"):
                    self.assertEqual((co / carpeta / "territorio.txt").read_text(encoding="utf-8"), t,
                                     f"P24 {carpeta}: artefacto de otro territorio")
                if t == TID:  # la fixture de P24 es de nac08: su digest se acredita con un único artefacto por nombre
                    job = dict(PARAMS=CONTRATO, TERRITORY_ID=TID, SOURCE_REF=e.source_ref, GITHUB_RUN_ID=RUN,
                               ARTIFACT_NAMESPACE=ns_p24, SOURCE_EVIDENCE_RUN_ID="", SOURCE_EVIDENCE_ARTIFACT_NAME="",
                               SOURCE_EVIDENCE_ARTIFACT_SHA256="", SOURCE_EVIDENCE_PACKAGE_SHA256="")
                    e.ejecutar(co, "p20-distritos.yml", "pre_m04_evidence", "ensayo_campana", job)
                    e.ejecutar(co, "p20-distritos.yml", "pre_m04_evidence", "persist", job)
                for _, plantilla in _artefactos_de(p20, "pre_m04_evidence", "upload"):
                    subir(nombre_yaml(plantilla, ctx[t]), t)

            # Ruta «generar» del mismo run (job `p20` de la cadena): su espacio y la evidencia que pide a «acreditar».
            for t in (OTRO, TID):
                w = cadena["jobs"]["p20"]["with"]
                cplan = {"github.run_id": RUN, "needs.plan.outputs.territory_id": t, "needs.plan.outputs.acreditar": "true",
                         "needs.plan.outputs.ns": f"campaign-{RUN}-1--01--{t}"}
                ns_p20 = nombre_yaml(w["artifact_namespace"], cplan)
                self.assertNotEqual(ns_p20, ns[t], f"{t}: «acreditar» y «generar» comparten espacio en el mismo run")
                pedido = nombre_yaml(w["generation_preflight_artifact_name"], cplan)
                self._bajar(e, pedido, t, "P20 «generar» / evidencia pre-M04 de «acreditar»")
                for job in ("resolve", "official_sources", "m01", "internal_units", "auditoria"):
                    for _, plantilla in _artefactos_de(p20, job, "upload"):
                        if "env.STAGE" in plantilla:
                            continue  # las etapas del motor: mismo patrón que M01-M03, ya ensayado
                        subir(nombre_yaml(plantilla, {**ctx[t], "needs.entrada.outputs.artifact_namespace": ns_p20}), t)

            repetidos = sorted({n for n in subidos if subidos.count(n) > 1})
            self.assertEqual(repetidos, [], "nombres de artefacto repetidos en el mismo run (uno por territorio)")

    def test_entrada_para_cerrada_sin_el_territorio_en_campana(self):
        with tempfile.TemporaryDirectory() as td:
            e = Escenario(Path(td))
            for ns in ("", f"campaign-{RUN}-1--00--{OTRO}", f"campaign-999-1--00--{TID}", TID):
                r = self._entrada(e, TID, ns)
                self.assertEqual(r.returncode, 23, f"espacio {ns!r}: {r.stderr}")
                self.assertIn("P20_ARTIFACT_NAMESPACE_SIN_TERRITORIO", r.stderr)
            self.assertEqual(self._entrada(e, TID, f"campaign-{RUN}-1--00--{TID}").returncode, 0)
            sin_campana = self._entrada(e, TID, "", campana="")  # botón: un territorio por run, nombres sin espacio
            self.assertEqual(sin_campana.returncode, 0, sin_campana.stderr)
            self.assertEqual(sin_campana.salidas["artifact_namespace"], "")

    def test_p30_para_cerrada_sin_el_territorio_en_campana(self):
        from tests._t694 import GUARDA_P30
        doc = _wf("p30-resultados-electorales.yml")
        run = next(s["run"] for s in doc["jobs"]["incorporar"]["steps"] if s.get("id") == "resolve")
        self.assertIn(GUARDA_P30, run, "la guarda de P30 no está en «Verificar elegibilidad del territorio»")
        for ns, campana, rc in ((f"campaign-{RUN}-1--01--{TID}", CAMPANA, 0), ("", CAMPANA, 23),
                                (f"campaign-{RUN}-1--01--{OTRO}", CAMPANA, 23), ("", "", 0)):
            r = subprocess.run(["bash", "-eo", "pipefail", "-c", "territory_id=" + TID + "\n" + GUARDA_P30],
                               capture_output=True, text=True,
                               env=dict(os.environ, CAMPANA=campana, NAMESPACE=ns, GITHUB_RUN_ID=RUN))
            self.assertEqual(r.returncode, rc, f"{ns!r} {campana!r}: {r.stdout}{r.stderr}")
            if rc:
                self.assertIn("P30_ARTIFACT_NAMESPACE_SIN_TERRITORIO", r.stdout)

    def test_busqueda_por_nombre_exige_uno_y_para_si_falla_la_api(self):
        """`unico` (P20, punto de control) y `vivo_unico` (P30), extraídos del YAML real: uno → sí; repetido → no; API caída → 1."""
        casos = (("p20-distritos.yml", "resolver_interfaz", "unico"),
                 ("p30-resultados-electorales.yml", "incorporar", "vivo_unico"))
        with tempfile.TemporaryDirectory() as td:
            e = Escenario(Path(td))
            marca = self._marca(e, TID)
            e.subir_artefacto("ddd-decision-123", {"territorio.txt": marca})
            for _ in range(2):  # repetido, como los 15 `ddd-decision-<run>` del run 46961719612
                e.subir_artefacto("ddd-state-123-M03", {"territorio.txt": marca})
            caido = e.base / "bin-caido"
            caido.mkdir()
            (caido / "gh").write_text("#!/bin/sh\necho 'HTTP 503' >&2\nexit 1\n", encoding="utf-8")
            (caido / "gh").chmod(0o755)
            for wf, job, fn in casos:
                texto = next(s["run"] for s in _wf(wf)["jobs"][job]["steps"] if f"{fn}() {{" in str(s.get("run")))
                definicion = re.search(rf"(?ms)^ *{fn}\(\) \{{.*?^ *\}}\n", texto).group(0)
                for nombre, binario, rc in (("ddd-decision-123", e.bin, 0), ("ddd-state-123-M03", e.bin, 1),
                                            ("ddd-state-123-M04", e.bin, 1), ("ddd-decision-123", caido, 1)):
                    guion = definicion + f'if {fn} 123 {nombre}; then echo SI; else echo NO; fi\n'
                    r = subprocess.run(["bash", "-eo", "pipefail", "-c", guion], capture_output=True, text=True,
                                       env=dict(os.environ, PATH=f"{binario}{os.pathsep}{os.environ['PATH']}",
                                                GH_FALSO_DIR=str(e.artefactos), GITHUB_REPOSITORY="propietario/ddd"))
                    if binario == caido:
                        self.assertEqual(r.returncode, 1, f"{fn}: con la API caída debe parar")
                        self.assertIn("No se pudieron consultar", r.stdout)
                    else:
                        self.assertEqual(r.returncode, 0, r.stderr)
                        self.assertEqual(r.stdout.strip(), "SI" if rc == 0 else "NO", f"{fn} {nombre}")

    def test_auditoria_de_nombres_con_run_id(self):
        """Todo nombre de artefacto con run_id de la cadena lleva territorio o espacio, o es legítimo (único por run)."""
        legitimos = {  # nombre → por qué es único en su run
            "imagenes-distritos-${{ github.run_id }}": "P14 (botón de P10, tipo imágenes): no lo llama la P00",
        }
        por_territorio = re.compile(r"artifact_namespace|ARTIFACT_NAMESPACE|territory_id|inputs\.territorio|"
                                    r"generation_preflight_artifact_name|steps\.state\.outputs\.artifact_suffix|"
                                    r"product_artifact_name|audit_artifact_name|steps\.electoral\.outputs\.artifact_name|"
                                    r"needs\.puerta_0[1-4]\.outputs\.artifact_name")  # la puerta devuelve el nombre que recibió
        sin_territorio, vistos = [], 0
        for f in ("p00-cadena.yml", "p10-fuentes.yml", "p20-distritos.yml", "p30-resultados-electorales.yml"):
            doc = _wf(f)
            for jn, job in doc["jobs"].items():
                for s in job.get("steps") or []:
                    nombre = (s.get("with") or {}).get("name") if "-artifact" in s.get("uses", "") else None
                    if "producto_r2.py subir" in str(s.get("run", "")):  # T-598b: el mismo nombre, ahora en R2
                        nombre = (s.get("env") or {}).get("PRODUCTO")
                    vistos += bool(nombre)
                    if nombre and not por_territorio.search(nombre) and nombre not in legitimos:
                        sin_territorio.append(f"{f}/{jn}: {nombre}")
        self.assertEqual(sin_territorio, [])
        self.assertGreater(vistos, 40)  # no vacuo: la cadena sube decenas de productos con nombre
        cadena = _wf("p00-cadena.yml")
        for jn, job in cadena["jobs"].items():  # cada llamada de la cadena a P20, P30 o una puerta lleva su espacio
            if any(x in job.get("uses", "") for x in ("p20-distritos", "p30-resultados")):
                self.assertIn("artifact_namespace", job.get("with") or {}, f"p00-cadena/{jn} sin artifact_namespace")
            for paso in job.get("steps") or []:  # T-655: las puertas son pasos con la acción compuesta
                if "puerta-validacion" in str(paso.get("uses", "")):
                    self.assertIn("artifact_namespace", paso.get("with") or {}, f"p00-cadena/{jn} sin artifact_namespace")


if __name__ == "__main__":
    unittest.main()
