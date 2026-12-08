"""PROYECTO: Diputado de Distrito
PRUEBA: T-726, en campaña la partición física de P24 se sella y se acredita con el mismo contrato.
VERSIÓN: 1.0.2
CAMBIOS: 1.0.2 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
FECHA: 2026-12-07
ANTERIOR: archivo/legacy/tests/test_t726_identidad_particion_campana_v1.0.0_20261204.py
CAMBIOS 1.0.1 (T-727): el test de datos reales ya no fija el `package_sha256` vivo de nac35 (b8af7854…): el cierre
  de Las Palmas (b787fcca) lo cambió y puso main en rojo. Ahora se compara con el paquete del propio contrato.
MOTIVO: P00 47259703909, job 144810148661 (nac35): «particionado físico materializado no coincide con contrato, lookup
  y reparto DDD». «Preparar unidades internas» selló la partición con el contrato de SOURCE_REF (paquete b8af7854…,
  identidad 50859d57…); la acreditación pre-M04 la comparó con el contrato que P11 registró en la campaña (identidad
  5eaf4aaa…). Reparto 7/1/2, secciones, CUSEC, lookup e inventario coincidían: solo difería `source_identity`.
QUÉ PRUEBA:
  - Datos: con el contrato real de nac35 y el lookup real, los dos contratos de la run solo difieren en la identidad;
    con un contrato sin partición física (nac45) no hay partición que comparar.
  - Ensayo: ejecuta bajo `bash -eo pipefail`, con git real y un almacén local `dir:`, los bloques `run` REALES de
    p20-distritos: el paso «Contrato registrado en la campaña (T-726)» de «Preparar unidades internas» y de M01-M03
    (`*module_steps`) y el «Registro en ensayo (campaña)» de la acreditación. La captura de P11 (orden 10)
    rematerializa el contrato con otro paquete, como en la run. Con la vigente, la partición sellada y la acreditada
    coinciden en los cinco territorios con partición física (aut04, aut05, nac07, nac35, nac38) y en nac45 el contrato
    es el mismo. Con la 1.0.13 (legacy) se reproduce el fallo en los cinco (control negativo).
  - Sin campaña el paso no corre; en M04-M06 tampoco.
El paquete nuevo de la run no está en los logs (los artefactos dan 403 desde la nube): se simula con otro SHA-256.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

from herramientas._resolver_ejecucion_completa_core import _hard_partition_spec

ROOT = Path(__file__).resolve().parents[2]
VIGENTE = ROOT / ".github/workflows/p20-distritos.yml"
V1013 = ROOT / "archivo/legacy/workflows/p20-distritos_v1.0.13_20261204.yml"
LOOKUP = "motor/configuracion/particiones_insulares_2025.json"
CAMPANA = "47259703909"
PAQUETE_P11 = "c" * 64
PASO = "Contrato registrado en la campaña (T-726)"
FISICOS = ("aut04", "aut05", "nac07", "nac35", "nac38")
SIN_PARTICION = "nac45"
CAMPOS = ("lookup", "lookup_sha256", "inventory_id", "source_identity", "partition_field", "municipality_field",
          "expected_graph_nodes", "universe_cusec_set_sha256", "component_sections", "component_cusec_set_sha256",
          "component_districts")


def _contrato_rel(t: str) -> str:
    return f"motor/territorios/{t}/config/{t}_2025.yaml"


def _paquete(texto: str) -> str:
    return yaml.safe_load(texto)["validation"]["source_baseline"]["package_sha256"]


def _rematerializado_por_p11(texto: str) -> str:
    """Contrato que P11 registra en la campaña: el mismo, ligado al paquete nuevo de la run."""
    viejo = _paquete(texto)
    assert texto.count(viejo) >= 2, "baseline y generation_state llevan el paquete"
    return texto.replace(viejo, PAQUETE_P11)


def _jobs(wf: Path) -> dict:
    return yaml.safe_load(wf.read_text(encoding="utf-8"))["jobs"]


def _paso(wf: Path, job: str, nombre: str) -> dict | None:
    return next((s for s in _jobs(wf)[job]["steps"] if s.get("name") == nombre), None)


def _git(d: Path, *args: str) -> str:
    g = ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "-C", str(d)]
    return subprocess.run(g + list(args), check=True, capture_output=True, text=True).stdout.strip()


def _spec(repo: Path, t: str) -> dict | None:
    contrato = yaml.safe_load((repo / _contrato_rel(t)).read_text(encoding="utf-8"))
    return _hard_partition_spec(contrato, repo)


class DatosReales(unittest.TestCase):
    def test_nac35_dos_contratos_de_la_run_solo_difieren_en_la_identidad(self):
        texto = (ROOT / _contrato_rel("nac35")).read_text(encoding="utf-8")
        job = _hard_partition_spec(yaml.safe_load(texto), ROOT)
        acreditada = _hard_partition_spec(yaml.safe_load(_rematerializado_por_p11(texto)), ROOT)
        self.assertEqual(job["component_districts"], {"35-C01": 7, "35-C02": 1, "35-G01": 2})
        self.assertEqual(job["component_sections"], {"35-C01": 589, "35-C02": 56, "35-G01": 78})
        # Sin literal vivo (T-727): el paquete del job es el del propio contrato, el de la acreditada es el de P11.
        self.assertEqual(job["source_identity"]["package_sha256"], _paquete(texto))
        self.assertEqual(acreditada["source_identity"]["package_sha256"], PAQUETE_P11)
        self.assertNotEqual(_paquete(texto), PAQUETE_P11)
        distintos = [c for c in CAMPOS if job[c] != acreditada[c]]
        self.assertEqual(distintos, ["source_identity"])

    def test_nac35_control_un_solo_contrato_misma_particion(self):
        texto = _rematerializado_por_p11((ROOT / _contrato_rel("nac35")).read_text(encoding="utf-8"))
        self.assertEqual(_hard_partition_spec(yaml.safe_load(texto), ROOT),
                         _hard_partition_spec(yaml.safe_load(texto), ROOT))

    def test_contrato_sin_particion_fisica_no_compara_identidad(self):
        texto = (ROOT / _contrato_rel(SIN_PARTICION)).read_text(encoding="utf-8")
        self.assertIsNone(_hard_partition_spec(yaml.safe_load(texto), ROOT))
        self.assertIsNone(_hard_partition_spec(yaml.safe_load(_rematerializado_por_p11(texto)), ROOT))

    def test_los_cinco_territorios_fisicos_son_los_del_lookup(self):
        lookup = json.loads((ROOT / LOOKUP).read_text(encoding="utf-8"))
        self.assertEqual(sorted(lookup["territories"]), sorted(FISICOS))
        for t in FISICOS:
            self.assertIsNotNone(_spec(ROOT, t), t)


class EnsayoDeLaCadena(unittest.TestCase):
    """Bloques `run` reales de P20 en campaña, con la captura de P11 de la misma run."""

    def _repo(self, td: Path, t: str, nombre: str) -> Path:
        repo = td / nombre
        (repo / _contrato_rel(t)).parent.mkdir(parents=True)
        shutil.copy2(ROOT / _contrato_rel(t), repo / _contrato_rel(t))
        (repo / "motor/configuracion").mkdir(parents=True)
        shutil.copy2(ROOT / LOOKUP, repo / LOOKUP)
        (repo / "motor/herramientas").symlink_to(ROOT / "motor/herramientas")
        _git(repo, "init", "-q")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "SOURCE_REF")
        _git(repo, "remote", "add", "origin", "https://github.com/x/y.git")  # como lo deja actions/checkout
        return repo

    def _escenario(self, td: Path, t: str) -> dict:
        base = (ROOT / _contrato_rel(t)).read_text(encoding="utf-8")
        captura = {"entradas": [{"ruta": _contrato_rel(t), "tipo": "texto", "base": base,
                                 "nuevo": _rematerializado_por_p11(base)}]}
        destino = td / "almacen" / f"campanas/{CAMPANA}/registro/{t}/10-p11_registrar/1.json"
        destino.parent.mkdir(parents=True)
        destino.write_text(json.dumps(captura), encoding="utf-8")
        (td / "tmp").mkdir()
        return dict(os.environ, CAMPANA=CAMPANA, CAMPANA_TERRITORIO=t, ALMACEN=f"dir:{td / 'almacen'}",
                    RUNNER_TEMP=str(td / "tmp"), GITHUB_REF_NAME="main", GITHUB_OUTPUT=str(td / "out.txt"),
                    GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
                    PYTHONPATH=str(ROOT))

    def _bash(self, run: str, repo: Path, env: dict) -> None:
        r = subprocess.run(["bash", "-eo", "pipefail", "-c", run], cwd=repo, env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def _run(self, wf: Path, t: str, job: str = "internal_units") -> tuple[Path, Path]:
        """Devuelve (checkout de «Preparar unidades internas», checkout de la acreditación) tras sus pasos reales."""
        td = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, td, True)
        env = self._escenario(td, t)
        sellado, acreditado = self._repo(td, t, "sellado"), self._repo(td, t, "acreditado")
        paso = _paso(wf, job, PASO)
        if paso is not None:
            self._bash(paso["run"], sellado, env)
        self._bash(_paso(wf, "pre_m04_evidence", "Registro en ensayo (campaña)")["run"], acreditado, env)
        return sellado, acreditado

    def test_vigente_sella_y_acredita_con_el_mismo_contrato_en_los_cinco(self):
        for t in FISICOS:
            with self.subTest(territorio=t):
                sellado, acreditado = self._run(VIGENTE, t)
                a, b = _spec(sellado, t), _spec(acreditado, t)
                self.assertEqual([c for c in CAMPOS if a[c] != b[c]], [])
                self.assertEqual(a["source_identity"]["package_sha256"], PAQUETE_P11)
                self.assertEqual(_git(sellado, "status", "--porcelain", "--untracked-files=no"),
                                 f"M {_contrato_rel(t)}", "superponer cambia el árbol sin commit")

    def test_vigente_m01_m03_leen_el_mismo_contrato(self):
        for job in ("m01", "m02", "m03"):
            with self.subTest(job=job):
                sellado, acreditado = self._run(VIGENTE, "nac35", job)
                self.assertEqual((sellado / _contrato_rel("nac35")).read_bytes(),
                                 (acreditado / _contrato_rel("nac35")).read_bytes())

    def test_la_1_0_13_reproduce_el_fallo_en_los_cinco(self):
        self.assertIsNone(_paso(V1013, "internal_units", PASO))
        for t in FISICOS:
            with self.subTest(territorio=t):
                sellado, acreditado = self._run(V1013, t)
                a, b = _spec(sellado, t), _spec(acreditado, t)
                self.assertEqual([c for c in CAMPOS if a[c] != b[c]], ["source_identity"])

    def test_vigente_sin_particion_fisica_mismo_contrato(self):
        sellado, acreditado = self._run(VIGENTE, SIN_PARTICION)
        self.assertIsNone(_spec(sellado, SIN_PARTICION))
        self.assertEqual((sellado / _contrato_rel(SIN_PARTICION)).read_bytes(),
                         (acreditado / _contrato_rel(SIN_PARTICION)).read_bytes())


class Condiciones(unittest.TestCase):
    def test_solo_en_campana_y_solo_hasta_p24(self):
        jobs = _jobs(VIGENTE)
        self.assertEqual(_paso(VIGENTE, "internal_units", PASO)["if"], "${{ inputs.campana }}")
        cond = _paso(VIGENTE, "m01", PASO)["if"]
        self.assertTrue(cond.startswith("${{ inputs.campana && "), cond)
        for etapa in ("M01", "M02", "M03"):
            self.assertIn(f"env.STAGE == '{etapa}'", cond)
        for etapa in ("M04", "M05", "M06"):
            self.assertNotIn(etapa, cond)
        for job in ("m01", "m02", "m03", "internal_units"):
            steps = jobs[job]["steps"]
            i = next(k for k, s in enumerate(steps) if s.get("name") == PASO)
            lectores = [k for k, s in enumerate(steps) if "$PARAMS" in str(s.get("run", ""))]
            self.assertLess(i, min(lectores), f"{job}: el contrato se superpone antes de leerlo")
            self.assertIn("superponer", steps[i]["run"])
            self.assertIn("--antes 20", steps[i]["run"])
        ensayo = _paso(VIGENTE, "pre_m04_evidence", "Registro en ensayo (campaña)")["run"]
        self.assertIn("--antes 20", ensayo)

    def test_secretos_r2_en_el_paso(self):
        for job in ("m01", "internal_units"):
            env = _paso(VIGENTE, job, PASO)["env"]
            self.assertEqual(env["AWS_ACCESS_KEY_ID"], "${{ secrets.R2_ACCESS_KEY_ID }}")
            self.assertNotIn("AWS_ACCESS_KEY_ID", _jobs(VIGENTE)[job].get("env") or {})


if __name__ == "__main__":
    unittest.main()
