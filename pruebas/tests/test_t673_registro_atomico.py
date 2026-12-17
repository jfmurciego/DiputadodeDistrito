"""T-673: la preparación y su evaluación PENDING entran en `main` en UN solo commit (sin el parpadeo intermedio)."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

from herramientas import registrar_preparacion_atomica as ra
from tests.test_pre_m04_persistencia_concurrente import clone, git, make_remote, state

PREP = {
    "run_id": 11, "artifact_name": "ddd-source-package-alpha-2025-11", "artifact_sha256": "a" * 64,
    "package_sha256": "b" * 64, "compatibility_identity_sha256": "c" * 64, "population_year": 2023, "section_year": 2023,
}


def promote_falso(*, root_dir, territory_id, edition, **_):
    """Sustituye la promoción real: deja en el catálogo la evidencia de preparación de la fuente."""
    ruta = Path(root_dir) / "motor/configuracion/catalogo_preparacion.yaml"
    cat = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    fila = next(r for r in cat["territories"] if r["territory_id"] == territory_id)
    fila["editions"][edition]["preparation_evidence"] = dict(PREP)
    ruta.write_text(yaml.safe_dump(cat, allow_unicode=True, sort_keys=False), encoding="utf-8")
    carpeta = Path(root_dir) / f"motor/territorios/{territory_id}/evidencia/fuentes_territoriales"
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "receipt.json").write_text("{}\n", encoding="utf-8")
    return {"artifact_sha256": PREP["artifact_sha256"], "package_sha256": PREP["package_sha256"]}


class RegistroAtomicoTests(unittest.TestCase):
    def ejecutar(self, root: Path, source: str, **extra):
        (root / "paquete").mkdir(exist_ok=True)
        (root / "decl.yaml").write_text("x: 1\n", encoding="utf-8")
        with mock.patch.object(ra, "promote", promote_falso):
            return ra.persistir(
                root_dir=root, territory_id="alpha", edition="2025", package=Path("paquete"),
                source_declaration=Path("decl.yaml"), run_id=11, artifact_name=PREP["artifact_name"],
                artifact_sha256=PREP["artifact_sha256"], source_commit=source, **extra)

    def test_un_solo_commit_con_preparacion_y_evaluacion(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            remote, base_sha = make_remote(base)
            co = base / "co"
            clone(remote, co)
            res = self.ejecutar(co, base_sha)
            git(co, "fetch", "origin", "main")
            self.assertEqual(git(co, "rev-list", "--count", f"{base_sha}..origin/main"), "1")
            self.assertEqual(git(co, "rev-parse", "origin/main"), res["promotion_sha"])
            cambiados = git(co, "diff", "--name-only", base_sha, "origin/main").splitlines()
            self.assertIn("motor/territorios/alpha/evidencia/catalogo/generation_preflight_2025.json", cambiados)
            self.assertIn("motor/configuracion/catalogo_preparacion.yaml", cambiados)
            ev = json.loads(git(co, "show", "origin/main:motor/territorios/alpha/evidencia/catalogo/generation_preflight_2025.json"))
            self.assertEqual((ev["evaluation_status"], ev["source_commit"], ev["run_id"]), ("PENDING", base_sha, 11))
            self.assertIs(state(co, "alpha")["generation_enabled"], False)

    def test_si_el_remoto_avanza_se_rederiva_y_sigue_siendo_un_commit(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            remote, base_sha = make_remote(base)
            co, otro = base / "co", base / "otro"
            clone(remote, co)
            clone(remote, otro)
            git(otro, "config", "user.name", "t"); git(otro, "config", "user.email", "t@e.invalid")
            (otro / "otro.txt").write_text("x\n", encoding="utf-8")
            git(otro, "add", "."); git(otro, "commit", "-m", "otro"); git(otro, "push", "origin", "main")
            self.ejecutar(co, base_sha)
            git(co, "fetch", "origin", "main")
            self.assertEqual(git(co, "rev-list", "--count", f"{base_sha}..origin/main"), "2")
            self.assertEqual(git(co, "show", "-s", "--format=%s", "origin/main"),
                             "chore: registrar preparación territorial y evaluación pendiente de alpha")

    def test_campana_deja_la_base_del_ensayo_solo_como_traza(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            remote, base_sha = make_remote(base)
            co = base / "co"
            clone(remote, co)
            self.ejecutar(co, "a" * 40, campana=True)  # HEAD (el ensayo) no es el commit del código
            ev = json.loads(git(co, "show", "HEAD:motor/territorios/alpha/evidencia/catalogo/generation_preflight_2025.json"))
            self.assertEqual((ev["source_commit"], ev["campaign_state_base"]), ("a" * 40, base_sha))

    def test_codigo_encima_en_el_checkout_no_se_acredita(self):
        """T-673 (antes rc=58 en `generation_pending`): un commit de código encima del checkout no entra en main ni cambia la identidad."""
        for campana in (False, True):
            with self.subTest(campana=campana), tempfile.TemporaryDirectory() as td:
                base = Path(td)
                remote, base_sha = make_remote(base)
                co = base / "co"
                clone(remote, co)
                git(co, "config", "user.name", "t"); git(co, "config", "user.email", "t@e.invalid")
                (co / "codigo.txt").write_text("otro motor\n", encoding="utf-8")
                git(co, "add", "codigo.txt"); git(co, "commit", "-q", "-m", "codigo encima")
                self.ejecutar(co, base_sha, campana=campana)
                git(co, "fetch", "origin", "main")
                self.assertNotIn("codigo.txt", git(co, "ls-tree", "-r", "--name-only", "origin/main").splitlines())
                ev = json.loads(git(co, "show", "origin/main:motor/territorios/alpha/evidencia/catalogo/generation_preflight_2025.json"))
                self.assertEqual(ev["source_commit"], base_sha)

    def test_sin_evaluacion_no_se_empuja_nada(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            remote, base_sha = make_remote(base)
            co = base / "co"
            clone(remote, co)
            with mock.patch.object(ra, "_evaluacion", side_effect=ValueError("SOURCE_EVIDENCE_INCOMPLETE")):
                with self.assertRaises(ValueError):
                    self.ejecutar(co, base_sha)
            git(co, "fetch", "origin", "main")
            self.assertEqual(git(co, "rev-parse", "origin/main"), base_sha)


if __name__ == "__main__":
    unittest.main()
