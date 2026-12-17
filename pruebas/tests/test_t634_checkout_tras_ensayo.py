"""PROYECTO: Diputado de Distrito
PRUEBA: T-634, el registro de P26 en campaña no confunde el commit de ensayo con un cambio de código.
VERSIÓN: 1.0.2
CAMBIOS: 1.0.2: T-636: sin excusa por asunto del commit (el asunto no cuenta, solo padre único y rutas de registro); el control de HEAD admite `git -c k=v`.
CAMBIOS 1.0.1 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t634_checkout_tras_ensayo_v1.0.1_20261216.py
FECHA: 2026-12-16
ANTERIOR (1.0.1): archivo/legacy/tests/test_t634_checkout_tras_ensayo_v1.0.0_20261207.py
ANTERIOR (1.0.0): ninguna (fichero nuevo)
MOTIVO: run 46759275496, job 143085140172 (nac43): «SHA de checkout distinto del commit inmóvil autorizado» (48). El paso
  «Registro en ensayo (campaña)» confirma las capturas re-aplicadas encima del commit autorizado.
Ejecuta seguidos, bajo `bash -eo pipefail`, los bloques `run` REALES del job `registrar` de p20-distritos: el ensayo (con
`campana_registro.py` y un almacén local `dir:`) y la comprobación de inmovilidad del manifiesto M06. Con la 1.0.6
(legacy) sale 48; con la vigente pasa, salvo que la captura toque código (control negativo: sigue saliendo 48).
"""
from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
VIGENTE = ROOT / ".github/workflows/p20-distritos.yml"
V106 = ROOT / "archivo/legacy/workflows/p20-distritos_v1.0.6_20261202.yml"
CAMPANA = "46759275496"
EXPR = "${{ needs.entrada.outputs.source_ref || github.sha }}"


def _bloques(wf: Path) -> tuple[str, str]:
    steps = yaml.safe_load(wf.read_text(encoding="utf-8"))["jobs"]["registrar"]["steps"]
    ensayo = next(s for s in steps if s.get("name") == "Registro en ensayo (campaña)")["run"]
    manifiesto = next(s for s in steps if s.get("name") == "Construir y materializar manifiesto M06 durable")["run"]
    lineas = manifiesto.splitlines()
    ini = next(i for i, l in enumerate(lineas) if "expected_checkout=" in l or "checkout_sha=" in l)
    fin = next(i for i, l in enumerate(lineas) if "commit inmóvil autorizado" in l)
    return ensayo, "\n".join(lineas[ini:fin + 1])


def _git(d: Path, *args: str) -> str:
    g = ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "-C", str(d)]
    return subprocess.run(g + list(args), check=True, capture_output=True, text=True).stdout.strip()


class CheckoutTrasEnsayo(unittest.TestCase):
    def _escenario(self, td: Path, ruta_capturada: str) -> tuple[Path, str, dict]:
        repo = td / "repo"
        (repo / ".github/workflows").mkdir(parents=True)
        shutil.copy2(ROOT / ".github/workflows/p90-automatico.yml", repo / ".github/workflows/p90-automatico.yml")
        (repo / "motor").mkdir()
        (repo / "motor/herramientas").symlink_to(ROOT / "motor/herramientas")
        (repo / "motor/configuracion").mkdir(parents=True)
        (repo / "motor/configuracion/catalogo_preparacion.yaml").write_text("territories: []\n", encoding="utf-8")
        (repo / "motor/modulos").mkdir(parents=True)
        (repo / "motor/modulos/m.py").write_text("x = 1\n", encoding="utf-8")
        _git(repo, "init", "-q")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "autorizado")
        esperado = _git(repo, "rev-parse", "HEAD")
        _git(repo, "remote", "add", "origin", "https://github.com/x/y.git")  # como lo deja actions/checkout
        captura = {"entradas": [{"ruta": ruta_capturada, "tipo": "nuevo",
                                 "contenido": base64.b64encode(b"capturado\n").decode()}]}
        destino = td / "almacen" / f"campanas/{CAMPANA}/registro/nac43/10-p11_registrar/1.json"
        destino.parent.mkdir(parents=True)
        destino.write_text(json.dumps(captura), encoding="utf-8")
        env = dict(os.environ, CAMPANA=CAMPANA, CAMPANA_TERRITORIO="nac43", ALMACEN=f"dir:{td / 'almacen'}",
                   RUNNER_TEMP=str(td / "tmp"), GITHUB_REF_NAME="main", GITHUB_OUTPUT=str(td / "out.txt"),
                   GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
                   PYTHONPATH=os.pathsep.join([str(ROOT / "motor"), str(ROOT)]))
        (td / "tmp").mkdir()
        return repo, esperado, env

    def _cadena(self, wf: Path, ruta_capturada: str):
        with tempfile.TemporaryDirectory() as t:
            td = Path(t)
            repo, esperado, env = self._escenario(td, ruta_capturada)
            ensayo, comprobacion = _bloques(wf)
            r1 = subprocess.run(["bash", "-eo", "pipefail", "-c", ensayo], cwd=repo, env=env, capture_output=True, text=True)
            self.assertEqual(r1.returncode, 0, r1.stdout + r1.stderr)
            movido = _git(repo, "rev-parse", "HEAD") != esperado
            salidas = dict(l.split("=", 1) for l in (td / "out.txt").read_text(encoding="utf-8").splitlines() if "=" in l)
            env["CHECKOUT_ORIGINAL"] = salidas.get("checkout_original", "")  # como `steps.ensayo_campana.outputs`
            r2 = subprocess.run(["bash", "-eo", "pipefail", "-c", comprobacion.replace(EXPR, esperado)],
                                cwd=repo, env=env, capture_output=True, text=True)
            return movido, r2

    def test_la_1_0_6_reproduce_el_48(self):
        movido, r = self._cadena(V106, "motor/configuracion/catalogo_preparacion.yaml")
        self.assertTrue(movido, "el ensayo debe dejar un commit encima del autorizado")
        self.assertEqual(r.returncode, 48)
        self.assertIn("SHA de checkout distinto del commit inmóvil autorizado", r.stdout + r.stderr)

    def test_la_vigente_acepta_el_commit_de_ensayo_con_rutas_de_registro(self):
        for ruta in ("motor/configuracion/catalogo_preparacion.yaml", "motor/territorios/nac43/evidencia/catalogo/x.json"):
            with self.subTest(ruta=ruta):
                movido, r = self._cadena(VIGENTE, ruta)
                self.assertTrue(movido)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_la_vigente_sigue_saliendo_48_si_el_ensayo_toca_codigo(self):
        movido, r = self._cadena(VIGENTE, "motor/modulos/m.py")
        self.assertTrue(movido)
        self.assertEqual(r.returncode, 48)


class NingunPasoMueveHeadSalvoElEnsayo(unittest.TestCase):
    """Criterio del Planificador: falla si un paso entre el checkout y P26 cambia el HEAD (salvo el ensayo, que lo declara)."""

    MUEVE = re.compile(r"\bgit\s+(?:(?:-C|-c)\s+\S+\s+)*(commit|checkout|reset|rebase|merge|switch|pull|am|cherry-pick|stash|revert)\b")

    def test_pasos_de_registrar_antes_de_la_comprobacion(self):
        steps = yaml.safe_load(VIGENTE.read_text(encoding="utf-8"))["jobs"]["registrar"]["steps"]
        fin = next(i for i, s in enumerate(steps) if s.get("name") == "Construir y materializar manifiesto M06 durable")
        self.assertTrue(steps[0].get("uses", "").startswith("actions/checkout"))
        for s in steps[1:fin + 1]:
            nombre = s.get("name") or s.get("uses") or "(sin nombre)"
            uses = s.get("uses", "")
            self.assertTrue(not uses or uses.startswith("actions/download-artifact"), nombre)
            run = s.get("run", "")
            if s.get("id") == "ensayo_campana":
                self.assertLess(run.index("checkout_original=$(git rev-parse HEAD)"), run.index("campana_registro.py ensayo"))
                continue
            self.assertNotIn("campana_registro.py ensayo", run, nombre)
            self.assertIsNone(self.MUEVE.search(run), f"{nombre} mueve el HEAD")

    def test_la_comprobacion_usa_el_sha_previo_al_ensayo(self):
        steps = yaml.safe_load(VIGENTE.read_text(encoding="utf-8"))["jobs"]["registrar"]["steps"]
        for nombre in ("Construir y materializar manifiesto M06 durable", "Registrar producto territorial certificado"):
            s = next(x for x in steps if x.get("name") == nombre)
            self.assertEqual(s["env"]["CHECKOUT_ORIGINAL"], "${{ steps.ensayo_campana.outputs.checkout_original }}")
            self.assertIn('--original "${CHECKOUT_ORIGINAL:-}"', s["run"])


class CommitDeCodigo(unittest.TestCase):
    """Casos de `checkout_inmovil.commit_de_codigo` que el workflow no ejercita."""

    def test_el_asunto_no_cuenta_solo_padre_unico_y_rutas_de_registro(self):
        from herramientas.checkout_inmovil import commit_de_codigo

        ensayo = f"P00 campaña {CAMPANA}: re-aplicación de nac43 (ensayo)"
        with tempfile.TemporaryDirectory() as t:
            repo = Path(t)
            (repo / ".github/workflows").mkdir(parents=True)
            shutil.copy2(ROOT / ".github/workflows/p90-automatico.yml", repo / ".github/workflows/p90-automatico.yml")
            (repo / "motor/configuracion").mkdir(parents=True)
            cat = repo / "motor/configuracion/catalogo_preparacion.yaml"
            cat.write_text("territories: []\n", encoding="utf-8")
            _git(repo, "init", "-q")
            _git(repo, "add", "-A")
            _git(repo, "commit", "-q", "-m", "autorizado")
            esperado = _git(repo, "rev-parse", "HEAD")
            self.assertEqual(commit_de_codigo(repo, esperado), esperado)
            cat.write_text("territories: [x]\n", encoding="utf-8")
            _git(repo, "add", "-A")
            _git(repo, "commit", "-q", "-m", "asunto cualquiera")  # un asunto ajeno ya no basta ni sobra
            self.assertEqual(commit_de_codigo(repo, esperado), esperado)
            _git(repo, "commit", "-q", "--amend", "-m", ensayo)
            self.assertEqual(commit_de_codigo(repo, esperado), esperado)
            (repo / "codigo.py").write_text("x\n", encoding="utf-8")  # ruta que no es de registro, con el asunto del ensayo
            _git(repo, "add", "-A")
            _git(repo, "commit", "-q", "--amend", "-m", ensayo)
            self.assertEqual(commit_de_codigo(repo, esperado), _git(repo, "rev-parse", "HEAD"))
            _git(repo, "reset", "-q", "--hard", esperado)
            for n in ("1", "2"):  # dos commits de registro
                cat.write_text(f"territories: [{n}]\n", encoding="utf-8")
                _git(repo, "add", "-A")
                _git(repo, "commit", "-q", "-m", ensayo)
            self.assertEqual(commit_de_codigo(repo, esperado), _git(repo, "rev-parse", "HEAD"))
            self.assertEqual(commit_de_codigo(repo, esperado, original="f" * 40), "f" * 40)  # checkout previo ajeno


if __name__ == "__main__":
    unittest.main()
