"""PROYECTO: Diputado de Distrito
PRUEBA: T-698, la puerta de generación de P20 en campaña lee la habilitación derivada de la evidencia de ESTE run.
VERSIÓN: 1.0.2
CAMBIOS: 1.0.2 M-A8-05 (auditoría 18-12-2026): marca «# foto: 2026-12-18 motivo» en las funciones que el guardián T-728 listaba en foto_vivo_pendientes.json (caducaba el 2027-01-15); la cola de la salida del subproceso va a una variable (el 2000 de [-2000:] no es un año) y el lote de 15 sale de su construcción; sin cambio de lógica de las aserciones.
CAMBIOS: 1.0.1 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t698_habilitacion_campana_v1.0.1_20261218.py
ANTERIOR (1.0.1): archivo/legacy/tests/test_t698_habilitacion_campana_v1.0.0_20261207.py
FECHA: 2026-12-18
ANTERIOR (1.0.0): ninguna (fichero nuevo)
MOTIVO: P00 47049380663 (nac28, nac29 y nac43, «Desde el principio», main f013a295) cayó en «P20 Preparar contrato y
  reanudación» con GENERATION_CONTRACT_BLOCK / CAP_PRE_M04_EVIDENCE. En campaña, P11 (orden 10-11) rematerializa el
  contrato con el paquete de este run y P24 (orden 20) lo habilita con la evidencia de este run, pero en el ensayo, que
  solo llega a main en el cierre. La puerta («Validar puerta efectiva antes de Formación inicial», resolver_interfaz)
  leía catálogo y contrato de main: nac28/nac29 con la habilitación de un run anterior («run/revisión/digest pre-M04 no
  coinciden con la habilitación registrada») y nac43 con el contrato ligado al paquete anterior («el contrato de
  generación cambió respecto a la evidencia»).
QUÉ HACE: la plantilla de pruebas/tests/test_t690_ensayo_campana.py (git real, `gh` de prueba, almacén de campaña en disco y los
  bloques `run:` REALES con `bash -eo pipefail`) con VARIOS territorios en la MISMA P00 (mismo run, misma campaña), cada
  uno en un estado de main distinto:
    - «habilitado_anterior»: main con generation_enabled=true por un run anterior (nac28, nac29);
    - «pendiente»: main con la evaluación PENDING de una P10 anterior y el contrato ligado a su paquete (nac43);
    - «sin_preparar»: main sin contrato ni fuente preparada.
  Por territorio: P11 registrar (orden 10, simulado: su captura rematerializa contrato y catálogo), P11 PENDING (orden 11,
  real), P24 «acreditar» (orden 20, real, con el espacio de artefactos del territorio) y la puerta de P20 (real).
  `ReproduceElFalloReal` ejecuta la puerta de la 1.0.11 (pruebas/tests/_t698.deshacer) y exige los mensajes del run real;
  `LoteEnLaMismaP00` repite el recorrido con 15 territorios (el lote real más grande) en la misma P00.
  `VistaVaciaParaCerrada`: en campaña, sin capturas del territorio (orden <21), la puerta para con 26
  P20_VISTA_CAMPANA_VACIA y no lee main.
  `FueraDeCampanaNoCambia`: sin campaña, la puerta nueva y la de la 1.0.11 dan la misma salida (código, stdout y stderr),
  también con main al día, y no se crea vista.
TRAMO SIMULADO: P11 registrar exige el paquete de fuentes del INE: se escribe su captura (contrato y catálogo, como
  materializar_contrato_generacion). Ningún estado es el vivo de una provincia: los ids son de un repositorio sintético.
"""
from __future__ import annotations

import base64
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

from herramientas.campana_registro import CATALOGO, RegistroError, ruta_en_vista, vista
from herramientas import campana_estado as ce
from tests import _t686, _t698
from tests.test_pre_m04_evidence_pipeline import SHA_A, SHA_B, SHA_C, SHA_D, contract, write_fixture
from tests.test_t690_ensayo_campana import CAMPANA, EDICION, RUN, WF, Escenario, git

PUERTA = _t698.PUERTA
VIEJO = "e" * 64  # paquete de una P10 anterior
ESTADOS = ("habilitado_anterior", "pendiente", "sin_preparar")
# La ruta del catálogo sale de campana_registro (la misma que captura el registro): este test solo escribe un catálogo
# sintético en su repositorio temporal y nunca lee el de main, así que test_t696 no tiene que repetirlo (~200 s en CI).


def contrato_de(t: str) -> str:
    return f"territorios/{t}/config/{t}_2025.yaml"  # valor de datos (relativo a motor/); en el árbol: MOTOR / contrato_de(t)


def _sustituir(obj, t: str):
    return json.loads(json.dumps(obj).replace("demo", t).replace("Demo", t.upper()))


def contrato_fresco(t: str) -> dict:
    """El contrato que deja P11 de ESTE run (paquete SHA_B, sin habilitar)."""
    return _sustituir(contract(partitioned=False), t)


def contrato_en_main(t: str, estado: str) -> dict | None:
    if estado == "sin_preparar":
        return None
    if estado == "al_dia":  # main ya tiene lo de este run (fuera de campaña, P11 y P24 registran en main)
        return contrato_fresco(t)
    c = contrato_fresco(t)
    c["validation"]["source_baseline"]["package_sha256"] = VIEJO
    c["generation_state"]["package_sha256"] = VIEJO
    if estado == "habilitado_anterior":
        c["generation_state"].update(generation_enabled=True, pre_m04_run_id=99, pre_m04_source_commit="9" * 40,
                                     pre_m04_artifact_sha256="9" * 64)
    return c


def fila_fresca(t: str) -> dict:
    return {
        "territory_id": t, "name": t.upper(),
        "editions": {"2025": {
            "territory_declared": True, "preparation_status": "READY",
            "territorial_source_declaration": f"territorios/{t}/config/fuentes_oficiales.yaml",
            "electoral_source_declaration": None, "territorial_sources_prepared": True,
            "contract_path": contrato_de(t), "territorial_contract_complete": True,
            "production_authorization": "AUTHORIZED", "territorial_product_available": False,
            "territorial_certification": "NOT_CERTIFIED", "electoral_source_prepared": False,
            "electoral_product_available": False, "last_valid_checkpoint": {"stage": "M03", "run_id": int(RUN)},
            "preparation_evidence": {
                "run_id": int(RUN), "artifact_name": f"ddd-source-package-{t}-2025-{RUN}",
                "artifact_sha256": SHA_A, "package_sha256": SHA_B, "compatibility_identity_sha256": SHA_C,
                "population_year": 2025, "section_year": 2025,
            },
        }},
    }


def fila_en_main(t: str, estado: str) -> dict:
    f = fila_fresca(t)
    if estado == "al_dia":
        return f
    e = f["editions"]["2025"]
    if estado == "sin_preparar":
        e.update(preparation_status="READY_INITIAL", territorial_sources_prepared=False, contract_path=None,
                 territorial_contract_complete=False, last_valid_checkpoint=None)
        e.pop("preparation_evidence")
        return f
    e["preparation_evidence"].update(run_id=99, artifact_name=f"ddd-source-package-{t}-2025-99", package_sha256=VIEJO)
    e["evidence"] = {"generation_preflight": evidencia_de(t)}
    e["generation_enabled"] = estado == "habilitado_anterior"
    return f


def evidencia_de(t: str) -> str:
    return f"territorios/{t}/evidencia/catalogo/generation_preflight_2025.json"


def evidencia_en_main(t: str, estado: str) -> dict:
    """La evaluación pre-M04 de la P10 anterior (run 99) que main conserva: ENABLED (nac28) o PENDING (nac43)."""
    return {"schema": "ddd.catalog-evidence/1.0", "kind": "generation_preflight", "territory_id": t, "edition": "2025",
            "run_id": 99, "evaluation_status": "ENABLED" if estado == "habilitado_anterior" else "PENDING",
            "decision": "READY_FOR_FIRST_GENERATION" if estado == "habilitado_anterior" else "PENDING",
            "source": {"artifact_sha256": SHA_A, "package_sha256": VIEJO, "compatibility_identity_sha256": SHA_C}}


def _yaml(doc: dict) -> str:
    return yaml.safe_dump(doc, sort_keys=False, allow_unicode=True)


class EscenarioLote(Escenario):
    """El Escenario de T-690 con varios territorios en el mismo main, cada uno en su estado."""

    def __init__(self, base: Path, territorios: dict[str, str]):
        self.territorios = territorios
        super().__init__(base)

    def _catalogo(self, filas: list[dict]) -> dict:
        return {"schema": "ddd-preparation-catalog/1.1", "default_edition": "2025", "territories": filas}

    def _semilla(self) -> None:
        seed = self.base / "seed"
        seed.mkdir()
        (self.base / "fixture").mkdir()
        _, m03, job = write_fixture(self.base / "fixture", partitioned=False)  # M03 y unidades internas de la fixture
        shutil.move(str(m03), self.base / "m03")
        shutil.move(str(job), self.base / "job.json")
        for t, estado in self.territorios.items():
            c = contrato_en_main(t, estado)
            if c is not None:
                (seed / "motor" / contrato_de(t)).parent.mkdir(parents=True, exist_ok=True)
                (seed / "motor" / contrato_de(t)).write_text(_yaml(c), encoding="utf-8")
            if c is not None and estado != "al_dia":
                (seed / "motor" / evidencia_de(t)).parent.mkdir(parents=True, exist_ok=True)
                (seed / "motor" / evidencia_de(t)).write_text(json.dumps(evidencia_en_main(t, estado), indent=2) + "\n",
                                                    encoding="utf-8")
            (seed / f"motor/territorios/{t}/config").mkdir(parents=True, exist_ok=True)
            (seed / f"motor/territorios/{t}/config/fuentes_oficiales.yaml").write_text(
                yaml.safe_dump({"territory": {"id": t, "edition": EDICION}}), encoding="utf-8")
        self.catalogo_main = _yaml(self._catalogo([fila_en_main(t, s) for t, s in self.territorios.items()]))
        (seed / "motor/configuracion").mkdir(parents=True)
        (seed / CATALOGO).write_text(self.catalogo_main, encoding="utf-8")
        (seed / "motor/configuracion/catalogo_territorios_espana_2025.yaml").write_text(
            "territories:\n" + "".join(f"  - {{territory_id: {t}, name: {t.upper()}}}\n" for t in self.territorios),
            encoding="utf-8")
        import re
        robot = re.search(r"RUTAS_ROBOT: '[^']+'", (WF / "p90-automatico.yml").read_text(encoding="utf-8")).group(0)
        (seed / ".github/workflows").mkdir(parents=True)
        (seed / ".github/workflows/p90-automatico.yml").write_text(f"env:\n  {robot}\n", encoding="utf-8")
        git(seed, "init", "-q", "-b", "main")
        git(seed, "add", ".")
        git(seed, "commit", "-q", "-m", "versión de la campaña")
        self.source_ref = git(seed, "rev-parse", "HEAD")
        self.github = self.base / "github.git"
        git(self.base, "clone", "-q", "--bare", str(seed), str(self.github))

    # ── P11 registrar (orden 10), simulado: rematerializa contrato y catálogo con el paquete de ESTE run ──
    def captura_p11(self, t: str) -> None:
        estado = self.territorios[t]
        entradas = []
        nuevo = _yaml(contrato_fresco(t))
        viejo = contrato_en_main(t, estado)
        if viejo is None:
            entradas.append({"ruta": "motor/" + contrato_de(t), "tipo": "nuevo",
                             "contenido": base64.b64encode(nuevo.encode()).decode()})
        else:
            entradas.append({"ruta": "motor/" + contrato_de(t), "tipo": "texto", "base": _yaml(viejo), "nuevo": nuevo})
        filas = [fila_fresca(x) if x == t else fila_en_main(x, s) for x, s in self.territorios.items()]
        entradas.append({"ruta": CATALOGO, "tipo": "texto", "base": self.catalogo_main,
                         "nuevo": _yaml(self._catalogo(filas))})
        p = self.almacen / f"campanas/{CAMPANA}/registro/{t}/09-p11_promocion/1.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"campana": CAMPANA, "territorio": t, "orden": 9, "nombre": "p11_promocion",
                                 "intento": 1, "entradas": entradas}), encoding="utf-8")

    def temp(self, nombre: str) -> Path:
        d = self.base / f"runner_temp-{nombre}"
        d.mkdir(exist_ok=True)
        return d

    def p11_pending(self, t: str) -> None:
        """T-673: job p11_registrar real: ensayo (re-aplica la promoción simulada de arriba), registro atómico de la evaluación
        PENDING (la promoción ya está re-aplicada: se simula vacía) y captura (orden 10)."""
        from unittest import mock

        from herramientas import registrar_preparacion_atomica as ra

        co = self.checkout(f"p11_registrar-{t}")
        job = dict(TERRITORY_ID=t, EDITION=EDICION, RUN_ID=RUN, TARGET_BRANCH="main", CAMPANA_TERRITORIO=t,
                   RUNNER_TEMP=str(self.temp(f"p11-{t}")))
        base = self.ejecutar(co, "p10-fuentes.yml", "p11_registrar", "ensayo_campana", job)["base"]
        with mock.patch.object(ra, "promote", lambda **_: {}):
            ra.persistir(root_dir=co, territory_id=t, edition=EDICION, package=Path("paquete"),
                         source_declaration=Path("decl.yaml"), run_id=int(RUN), artifact_name=f"ddd-source-package-{t}-{EDICION}-{RUN}",
                         artifact_sha256="a" * 64, source_commit=self.source_ref, campana=True)
        self.ejecutar(co, "p10-fuentes.yml", "p11_registrar", "Capturar el registro (campaña)", dict(job, BASE=base))

    def acreditar(self, t: str) -> str:
        """P24 de la ruta «acreditar» (orden 20) con el espacio del territorio; sube la evidencia como la P20."""
        ns = f"campaign-{RUN}-1--00--{t}"
        for nombre, ficheros, digest in (
                (f"ddd-state-{RUN}-M03-{ns}", {"report.json": self.base / "m03" / "report.json"}, SHA_C),
                (f"ddd-state-{RUN}-M03U-{ns}", {}, SHA_D),
                (f"ddd-internal-units-{RUN}-{ns}", {"job.json": self.base / "job.json"}, SHA_A)):
            self.subir_artefacto(nombre, ficheros, digest)
        co = self.checkout(f"pre_m04_evidence-{t}")
        temp = self.temp(f"p24-{t}")
        job = dict(PARAMS="motor/" + contrato_de(t), TERRITORY_ID=t,  # T-754: en P20, PARAMS es la ruta desde la raíz
                   SOURCE_REF=self.source_ref, GITHUB_RUN_ID=RUN,
                   ARTIFACT_NAMESPACE=ns, SOURCE_EVIDENCE_RUN_ID="", SOURCE_EVIDENCE_ARTIFACT_NAME="",
                   SOURCE_EVIDENCE_ARTIFACT_SHA256="", SOURCE_EVIDENCE_PACKAGE_SHA256="", CAMPANA_TERRITORIO=t,
                   RUNNER_TEMP=str(temp))
        base = self.ejecutar(co, "p20-distritos.yml", "pre_m04_evidence", "ensayo_campana", job)["base"]
        self.ejecutar(co, "p20-distritos.yml", "pre_m04_evidence", "Recuperar artefactos reales pre-M04", job)
        self.ejecutar(co, "p20-distritos.yml", "pre_m04_evidence", "persist", job)
        self.ejecutar(co, "p20-distritos.yml", "pre_m04_evidence", "Capturar el registro (campaña)",
                      dict(job, BASE=base))
        preflight = f"ddd-generation-preflight-{t}-{RUN}"
        handoff = temp / f"ddd-pre-m04-evidence-{RUN}.json"
        self.subir_artefacto(preflight, {handoff.name: handoff})
        return preflight

    def puerta(self, t: str, preflight: str, run: str | None = None, campana: str = CAMPANA) -> subprocess.CompletedProcess:
        """La puerta de P20 (resolver_interfaz) con la evidencia de «acreditar»; `run` sustituye al bloque del YAML."""
        co = self.checkout(f"resolver_interfaz-{t}-{'real' if run is None else 'anterior'}-{campana or 'sin'}")
        shutil.copytree(self.artefactos / preflight, co / ".ddd-generation-preflight")
        from tests.test_t690_ensayo_campana import paso
        bloque = run if run is not None else paso("p20-distritos.yml", "resolver_interfaz", PUERTA)
        entorno = dict(os.environ, PATH=f"{self.bin}{os.pathsep}{os.environ.get('PATH', '')}", PYTHONPATH=os.pathsep.join((str(ROOT / "motor"), str(ROOT))),
                       RUNNER_TEMP=str(self.temp(f"puerta-{t}")), GITHUB_OUTPUT=str(self.base / f"out-puerta-{t}"),
                       ALMACEN=f"dir:{self.almacen}", CAMPANA=campana, TERRITORY_ID=t, EDITION=EDICION,
                       GENERATION_PREFLIGHT_ARTIFACT_NAME=preflight, SOURCE_PACKAGE_RUN_ID=RUN,
                       SOURCE_PACKAGE_ARTIFACT_NAME=f"ddd-source-package-{t}-2025-{RUN}",
                       SOURCE_PACKAGE_ARTIFACT_SHA256=f"sha256:{SHA_A}")
        return subprocess.run(["bash", "-eo", "pipefail", "-c", bloque], cwd=co, capture_output=True, text=True,
                              env=entorno)

    def cadena(self, t: str) -> str:
        self.captura_p11(t)
        self.p11_pending(t)
        return self.acreditar(t)


ROOT = Path(__file__).resolve().parents[2]


def _puerta_anterior() -> str:
    """El bloque `run:` de la puerta en la 1.0.11 (main del run 47049380663), por la equivalencia de T-698."""
    from tests import _t754  # T-754: sin las adaptaciones posteriores a la mudanza (la primera capa)
    doc = _t698.deshacer("p20-distritos", _t686.deshacer("p20-distritos", _t754.deshacer(yaml.safe_load((WF / "p20-distritos.yml").read_text(encoding="utf-8")))))
    paso = next(s for s in doc["jobs"]["resolver_interfaz"]["steps"] if s.get("name") == PUERTA)
    assert "VISTA_CAMPANA" not in paso["run"] and "campana" not in str(paso.get("env"))
    viejo = 'json.loads((root / evidence_path).read_text(encoding="utf-8"))'
    assert paso["run"].count(viejo) == 1
    # T-754: la evidencia del catálogo es relativa a motor/; la 1.0.11 se ejecuta aquí en el árbol con motor/.
    return paso["run"].replace(viejo, 'json.loads((root / "motor" / evidence_path).read_text(encoding="utf-8"))')


MENSAJE_REAL = {  # P00 47049380663
    "habilitado_anterior": "run/revisión/digest pre-M04 no coinciden con la habilitación registrada",  # nac28, nac29
    "pendiente": "el contrato de generación cambió respecto a la evidencia",  # nac43
    "sin_preparar": "contrato territorial efectivo ausente",
}


@unittest.skipUnless(shutil.which("git") and shutil.which("bash") and shutil.which("jq"), "git, bash y jq necesarios")
class TresTerritoriosEnLaMismaP00(unittest.TestCase):
    """Criterio (3) del Planificador: una P00, tres territorios en estados distintos; la puerta real pasa en los tres."""

    TERRITORIOS = {"nac28": "habilitado_anterior", "nac43": "pendiente", "nac51": "sin_preparar"}

    def test_la_puerta_habilita_con_la_evidencia_de_este_run(self):
        with tempfile.TemporaryDirectory() as td:
            e = EscenarioLote(Path(td), self.TERRITORIOS)
            evidencias = {t: e.cadena(t) for t in self.TERRITORIOS}
            for t, estado in self.TERRITORIOS.items():
                r = e.puerta(t, evidencias[t])
                detalle = f"{t} ({estado}): {r.stdout[-2000:]}{r.stderr[-3000:]}"  # cola de la salida; no es un año
                self.assertEqual(r.returncode, 0, detalle)
                gate = json.loads(next(l for l in r.stdout.splitlines() if l.startswith("{")))
                self.assertEqual(gate, {"allowed": True, "route": "validated_pre_m04_topology"}, t)
            # La puerta no toca el checkout ni main: la habilitación sigue solo en la campaña hasta el cierre.
            for t, estado in self.TERRITORIOS.items():
                co = e.base / f"resolver_interfaz-{t}-real-{CAMPANA}"
                self.assertEqual(git(co, "status", "--porcelain", "--untracked-files=no"), "", t)
                self.assertEqual(git(co, "rev-parse", "HEAD"), e.source_ref, t)
                en_main = contrato_en_main(t, estado)
                ruta = co / "motor" / contrato_de(t)
                if en_main is None:
                    self.assertFalse(ruta.exists(), t)
                else:
                    self.assertEqual(yaml.safe_load(ruta.read_text(encoding="utf-8")), en_main, t)


@unittest.skipUnless(shutil.which("git") and shutil.which("bash") and shutil.which("jq"), "git, bash y jq necesarios")
class ReproduceElFalloReal(unittest.TestCase):
    """Con la puerta de la 1.0.11 (la de main en el run 47049380663), los mismos mensajes que en el run real."""

    def test_la_puerta_anterior_mezcla_main_con_la_evidencia_de_este_run(self):
        # nac28 y nac29 cayeron igual (habilitación de un run anterior en main); los dos, por separado.
        territorios = {"nac28": "habilitado_anterior", "nac29": "habilitado_anterior", "nac43": "pendiente",
                       "nac51": "sin_preparar"}
        anterior = _puerta_anterior()
        with tempfile.TemporaryDirectory() as td:
            e = EscenarioLote(Path(td), territorios)
            for t, estado in territorios.items():
                r = e.puerta(t, e.cadena(t), run=anterior)
                self.assertNotEqual(r.returncode, 0, f"{t}: la puerta anterior debía caer")
                self.assertIn("GENERATION_CONTRACT_BLOCK", r.stderr, t)
                self.assertIn(MENSAJE_REAL[estado], r.stderr, f"{t} ({estado})")


@unittest.skipUnless(shutil.which("git") and shutil.which("bash") and shutil.which("jq"), "git, bash y jq necesarios")
class LoteEnLaMismaP00(unittest.TestCase):
    """Condición del propietario: el número real de provincias de un lote (15) en la misma P00."""

    def test_quince_territorios_con_estados_mezclados(self):
        lote = range(30, 45)  # quince provincias, el número real de un lote (condición del propietario)
        territorios = {f"nac{n:02d}": ESTADOS[n % 3] for n in lote}
        self.assertEqual(len(territorios), len(lote))  # sin ids repetidos
        with tempfile.TemporaryDirectory() as td:
            e = EscenarioLote(Path(td), territorios)
            evidencias = {t: e.cadena(t) for t in territorios}
            nombres = [a["name"] for a in json.loads((e.artefactos / "artifacts.json").read_text())["artifacts"]]
            self.assertEqual(sorted(n for n in set(nombres) if nombres.count(n) > 1), [],
                             "nombres de artefacto repetidos en la misma P00")
            for t, estado in territorios.items():
                r = e.puerta(t, evidencias[t])
                detalle = f"{t} ({estado}): {r.stdout[-2000:]}{r.stderr[-3000:]}"  # cola de la salida; no es un año
                self.assertEqual(r.returncode, 0, detalle)
                self.assertIn('"route": "validated_pre_m04_topology"', r.stdout, t)


@unittest.skipUnless(shutil.which("git") and shutil.which("bash") and shutil.which("jq"), "git, bash y jq necesarios")
class FueraDeCampanaNoCambia(unittest.TestCase):
    """Condición del Coordinador: sin campaña (botón de P20), la puerta 1.0.12 decide exactamente como la 1.0.11."""

    def test_sin_campana_la_puerta_es_la_anterior(self):
        territorios = {"nac08": "al_dia", "nac28": "habilitado_anterior", "nac43": "pendiente", "nac51": "sin_preparar"}
        anterior = _puerta_anterior()
        with tempfile.TemporaryDirectory() as td:
            e = EscenarioLote(Path(td), territorios)
            for t, estado in territorios.items():
                preflight = e.cadena(t)
                nueva, vieja = e.puerta(t, preflight, campana=""), e.puerta(t, preflight, run=anterior, campana="")
                self.assertEqual((nueva.returncode, nueva.stdout, nueva.stderr),
                                 (vieja.returncode, vieja.stdout, vieja.stderr), f"{t} ({estado})")
                self.assertEqual(nueva.returncode == 0, estado == "al_dia", f"{t} ({estado}): {nueva.stderr[-500:]}")
                self.assertEqual(list(e.temp(f"puerta-{t}").iterdir()), [], f"{t}: sin campaña no hay vista")


@unittest.skipUnless(shutil.which("git") and shutil.which("bash") and shutil.which("jq"), "git, bash y jq necesarios")
class VistaVaciaParaCerrada(unittest.TestCase):
    """En campaña, sin capturas del territorio hasta P24 la puerta no lee main: para con 26 P20_VISTA_CAMPANA_VACIA."""

    def test_campana_sin_capturas_del_territorio(self):
        with tempfile.TemporaryDirectory() as td:
            e = EscenarioLote(Path(td), {"nac28": "habilitado_anterior", "nac08": "al_dia"})
            preflight = e.cadena("nac28")
            # Otra campaña (sin capturas) y otro territorio de la misma campaña (nac08 no ha corrido P11 ni P24).
            for t, campana in (("nac28", "c-t698-otra"), ("nac08", CAMPANA)):
                r = e.puerta(t, preflight, campana=campana)
                self.assertEqual(r.returncode, 26, f"{t} {campana}: {r.stdout[-500:]}{r.stderr[-1500:]}")
                self.assertIn("P20_VISTA_CAMPANA_VACIA", r.stdout + r.stderr)
                self.assertNotIn("GENERATION_CONTRACT_BLOCK", r.stdout + r.stderr, "no debe llegar a leer main")


class VistaDeCampana(unittest.TestCase):
    """`campana_registro.vista`: estado de campaña de un territorio sin tocar el árbol."""

    def _captura(self, alm_dir: Path, t: str, orden: int, nombre: str, intento: int, entradas: list) -> None:
        p = alm_dir / f"campanas/{CAMPANA}/registro/{t}/{orden:02d}-{nombre}/{intento}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"entradas": entradas}), encoding="utf-8")

    def test_aplica_las_capturas_anteriores_sin_tocar_el_arbol(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            root, alm_dir = td / "arbol", td / "almacen"
            (root / "c").mkdir(parents=True)
            (root / "c/contrato.yaml").write_text("a: 1\nb: 1\n", encoding="utf-8")
            (root / "c/borrar.json").write_text("{}\n", encoding="utf-8")
            (root / "c/intacto.txt").write_text("x\n", encoding="utf-8")
            nuevo = base64.b64encode(b"nuevo\n").decode()
            self._captura(alm_dir, "nac28", 10, "p11_registrar", 1,
                          [{"ruta": "c/contrato.yaml", "tipo": "texto", "base": "a: 1\nb: 1\n", "nuevo": "a: 2\nb: 1\n"}])
            self._captura(alm_dir, "nac28", 20, "pre_m04_evidence", 1,  # intento 1, superado por el 2
                          [{"ruta": "c/contrato.yaml", "tipo": "texto", "base": "a: 2\nb: 1\n", "nuevo": "a: 2\nb: 9\n"}])
            self._captura(alm_dir, "nac28", 20, "pre_m04_evidence", 2,
                          [{"ruta": "c/contrato.yaml", "tipo": "texto", "base": "a: 2\nb: 1\n", "nuevo": "a: 2\nb: 2\n"},
                           {"ruta": "c/borrar.json", "tipo": "borrar"},
                           {"ruta": "c/nuevo.bin", "tipo": "nuevo", "contenido": nuevo}])
            self._captura(alm_dir, "nac28", 22, "registrar", 1,  # orden 22: fuera de `antes=21`
                          [{"ruta": "c/contrato.yaml", "tipo": "texto", "base": "a: 2\nb: 2\n", "nuevo": "a: 3\nb: 2\n"}])
            self._captura(alm_dir, "nac43", 10, "p11_registrar", 1,  # otro territorio: no entra
                          [{"ruta": "c/intacto.txt", "tipo": "texto", "base": "x\n", "nuevo": "y\n"}])
            alm = ce.almacen(f"dir:{alm_dir}")
            destino = td / "vista"
            tocadas = vista(root, destino, alm, CAMPANA, "nac28", 21)
            self.assertEqual(tocadas, ["c/contrato.yaml", "c/borrar.json", "c/nuevo.bin"])
            self.assertEqual(ruta_en_vista(root, destino, "c/contrato.yaml").read_text(encoding="utf-8"), "a: 2\nb: 2\n")
            self.assertFalse(ruta_en_vista(root, destino, "c/borrar.json").exists(), "un borrado no cae en el árbol")
            self.assertEqual(ruta_en_vista(root, destino, "c/nuevo.bin").read_bytes(), b"nuevo\n")
            self.assertEqual(ruta_en_vista(root, destino, "c/intacto.txt"), root / "c/intacto.txt")
            self.assertEqual(ruta_en_vista(root, "", "c/contrato.yaml"), root / "c/contrato.yaml")
            # El árbol no cambia.
            self.assertEqual((root / "c/contrato.yaml").read_text(encoding="utf-8"), "a: 1\nb: 1\n")
            self.assertTrue((root / "c/borrar.json").is_file())
            self.assertFalse((root / "c/nuevo.bin").exists())
            with self.assertRaises(RegistroError):  # la vista empieza vacía: nunca mezcla con otra anterior
                vista(root, destino, alm, CAMPANA, "nac28", 21)


if __name__ == "__main__":
    unittest.main()
