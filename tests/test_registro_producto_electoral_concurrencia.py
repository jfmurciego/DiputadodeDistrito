from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

import yaml

from herramientas.persistir_producto_electoral_operacional import persist_electoral_product


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "p30-resultados-electorales.yml"
SOURCE_COMMIT = "36efca2ee7a025dee93f179d3b9caa2799eada4b"


def git(root: Path, *args: str) -> str:
    completed = subprocess.run(
        ["git", *args],
        cwd=root,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    )
    return completed.stdout.strip()


def territory_state(tid: str, name: str) -> dict:
    return {
        "territory_id": tid,
        "name": name,
        "editions": {
            "2025": {
                "territory_declared": True,
                "preparation_status": "READY",
                "contract_path": f"motor/territorios/{tid}/config/{tid}_2025.yaml",
                "territorial_source_declaration": f"motor/territorios/{tid}/config/fuentes.yaml",
                "electoral_source_declaration": f"motor/territorios/{tid}/config/elecciones/vigente.yaml",
                "territorial_sources_prepared": True,
                "territorial_contract_complete": True,
                "territorial_product_available": True,
                "electoral_source_prepared": True,
                "electoral_product_available": False,
                "territorial_certification": "PASS",
                "production_authorization": "AUTHORIZED",
                "last_valid_checkpoint": {"run_id": 10, "stage": "M06"},
                "evidence": {
                    "territorial_product": f"motor/territorios/{tid}/evidencia/catalogo/territorial_product_2025.json",
                    "electoral_source": f"motor/territorios/{tid}/evidencia/catalogo/electoral_source_2025.json",
                },
            }
        },
    }


def write_fixture(root: Path) -> None:
    territories = [("alpha", "Alpha"), ("beta", "Beta")]
    (root / "motor/configuracion").mkdir(parents=True)
    master = {
        "territories": [
            {"territory_id": tid, "name": name}
            for tid, name in territories
        ]
    }
    (root / "motor/configuracion/catalogo_territorios_espana_2025.yaml").write_text(
        yaml.safe_dump(master, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    catalog = {
        "schema": "ddd-preparation-catalog/1.1",
        "default_edition": "2025",
        "territories": [territory_state(tid, name) for tid, name in territories],
    }
    (root / "motor/configuracion/catalogo_preparacion.yaml").write_text(
        yaml.safe_dump(catalog, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )

    for tid, name in territories:
        config = root / f"motor/territorios/{tid}/config"
        evidence = root / f"motor/territorios/{tid}/evidencia/catalogo"
        (config / "elecciones").mkdir(parents=True)
        evidence.mkdir(parents=True)
        (config / f"{tid}_2025.yaml").write_text(
            yaml.safe_dump(
                {
                    "meta": {
                        "territory_id": tid,
                        "year": 2025,
                        "contract_level": "production_m01_m06",
                        "production_authorization": "AUTHORIZED",
                    }
                },
                sort_keys=False,
            ),
            encoding="utf-8",
        )
        (config / "fuentes.yaml").write_text(
            yaml.safe_dump(
                {"territory": {"id": tid, "edition": "2025"}},
                sort_keys=False,
            ),
            encoding="utf-8",
        )
        (config / "elecciones/vigente.yaml").write_text(
            yaml.safe_dump({"territory_id": tid, "election_id": f"{tid}_2025"}),
            encoding="utf-8",
        )
        (evidence / "territorial_product_2025.json").write_text(
            json.dumps({"durable": True}) + "\n",
            encoding="utf-8",
        )
        (evidence / "electoral_source_2025.json").write_text(
            json.dumps(
                {
                    "schema": "ddd.catalog-evidence/1.0",
                    "kind": "electoral_source",
                    "territory_id": tid,
                    "territory_name": name,
                    "edition": "2025",
                    "run_id": 20,
                    "artifact_name": f"ddd-electoral-package-{tid}-2025-20",
                    "artifact_sha256": "1" * 64,
                    "election_id": f"{tid}_2025",
                    "declaration": f"motor/territorios/{tid}/config/elecciones/vigente.yaml",
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )


def make_remote(base: Path) -> Path:
    seed = base / "seed"
    remote = base / "remote.git"
    seed.mkdir()
    write_fixture(seed)
    git(seed, "init", "-b", "main")
    git(seed, "config", "user.name", "test")
    git(seed, "config", "user.email", "test@example.invalid")
    git(seed, "add", ".")
    git(seed, "commit", "-m", "base")
    subprocess.run(["git", "init", "--bare", str(remote)], check=True, stdout=subprocess.PIPE)
    git(seed, "remote", "add", "origin", str(remote))
    git(seed, "push", "-u", "origin", "main")
    subprocess.run(
        ["git", "--git-dir", str(remote), "symbolic-ref", "HEAD", "refs/heads/main"],
        check=True,
    )
    return remote


def clone(remote: Path, destination: Path) -> None:
    subprocess.run(
        ["git", "clone", "--branch", "main", str(remote), str(destination)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


class ElectoralProductConcurrentRegistrationTests(unittest.TestCase):
    def test_workflow_loads_current_persistor_but_preserves_calculation_source_sha(self):
        data = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
        incorporate = data["jobs"]["incorporar"]
        source_checkout = incorporate["steps"][0]
        self.assertEqual(source_checkout["with"]["ref"], "${{ inputs.source_ref || github.sha }}")
        capture = next(step for step in incorporate["steps"] if step.get("id") == "capture_source")
        self.assertIn('source_commit="$(git rev-parse HEAD)"', capture["run"])
        # T-376: el registro va dentro del job; el checkout de main (persistidor) se hace en `persistidor/` y DESPUÉS de capturar el SHA del cálculo
        all_steps = incorporate["steps"]
        compatible_checkout = next(step for step in all_steps
                                   if step.get("name") == "Cargar persistidor vigente compatible con main")
        # T-379 3b: sin campaña, main como siempre; con campaña, la versión fija de la campaña (registro en ensayo)
        self.assertEqual(compatible_checkout["with"]["ref"], "${{ inputs.campana && github.sha || 'main' }}")
        self.assertEqual(compatible_checkout["with"]["path"], "persistidor")
        register_steps = all_steps[all_steps.index(compatible_checkout):]
        self.assertLess(all_steps.index(capture), all_steps.index(compatible_checkout))
        self.assertFalse(any(step.get("id") == "capture_source" for step in register_steps))
        self.assertFalse(any(step.get("with", {}).get("ref") ==
                             "${{ inputs.source_ref || github.ref_name }}" for step in register_steps))
        register = next(step for step in register_steps
                        if step.get("name") == "Registrar disponibilidad del producto electoral")
        self.assertLess(register_steps.index(compatible_checkout), register_steps.index(register))
        self.assertEqual(register["working-directory"], "persistidor")
        run = register["run"]
        self.assertIn('source_commit="${{ steps.capture_source.outputs.source_commit }}"', run)
        self.assertNotIn('source_commit="$(git rev-parse HEAD)"', run)
        self.assertIn("python -m herramientas.persistir_producto_electoral_operacional", run)
        self.assertIn("--target-branch main", run)
        self.assertNotIn("git pull --rebase", run)

    @unittest.skipUnless(shutil.which("git"), "git executable required")
    def test_branch_advance_between_jobs_cannot_change_calculation_sha(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            remote = make_remote(root)
            computed_checkout = root / "computed"
            clone(remote, computed_checkout)
            source_sha = git(computed_checkout, "rev-parse", "HEAD")
            latest_checkout = root / "latest"
            clone(remote, latest_checkout)
            git(latest_checkout, "config", "user.name", "test")
            git(latest_checkout, "config", "user.email", "test@example.invalid")
            (latest_checkout / "new-pilot-marker").write_text("B", encoding="utf-8")
            git(latest_checkout, "add", ".")
            git(latest_checkout, "commit", "-m", "advance branch before registrar")
            git(latest_checkout, "push", "origin", "HEAD:main")
            compatible_checkout = root / "compatible"
            clone(remote, compatible_checkout)
            self.assertNotEqual(source_sha, git(compatible_checkout, "rev-parse", "HEAD"))
            persisted_head = persist_electoral_product(
                root_dir=compatible_checkout, territory_id="alpha", edition="2025",
                run_id=920, artifact_name="ddd-state-920-M08",
                artifact_sha256="a" * 64, source_commit=source_sha, target_branch="main",
            )
            self.assertEqual(persisted_head, git(compatible_checkout, "rev-parse", "HEAD"))
            receipt = json.loads((
                compatible_checkout / "motor/territorios/alpha/evidencia/catalogo/electoral_product_2025.json"
            ).read_text(encoding="utf-8"))
            self.assertEqual(receipt["source_commit"], source_sha)
            self.assertNotEqual(receipt["source_commit"], persisted_head)

    def run_two(
        self,
        remote: Path,
        first: tuple[str, int, str],
        second: tuple[str, int, str],
    ) -> tuple[dict[str, str], Path]:
        writer_a = remote.parent / "writer-a"
        writer_b = remote.parent / "writer-b"
        verify = remote.parent / "verify"
        clone(remote, writer_a)
        clone(remote, writer_b)
        barrier = threading.Barrier(2)
        results: dict[str, str] = {}
        errors: list[BaseException] = []

        def worker(label: str, root: Path, spec: tuple[str, int, str]) -> None:
            territory_id, run_id, digest_char = spec

            def before_push(attempt: int) -> None:
                if attempt == 1:
                    barrier.wait(timeout=10)

            try:
                results[label] = persist_electoral_product(
                    root_dir=root,
                    territory_id=territory_id,
                    edition="2025",
                    run_id=run_id,
                    artifact_name=f"ddd-state-{run_id}-M08",
                    artifact_sha256=digest_char * 64,
                    source_commit=SOURCE_COMMIT,
                    target_branch="main",
                    max_attempts=4,
                    before_push=before_push,
                )
            except BaseException as exc:
                errors.append(exc)

        threads = [
            threading.Thread(target=worker, args=("a", writer_a, first)),
            threading.Thread(target=worker, args=("b", writer_b, second)),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
        self.assertTrue(all(not thread.is_alive() for thread in threads))
        if errors:
            raise errors[0]

        clone(remote, verify)
        return results, verify

    @unittest.skipUnless(shutil.which("git"), "git executable required for real concurrent-push test")
    def test_two_concurrent_different_territories_preserve_both_registrations(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            remote = make_remote(base)
            results, verify = self.run_two(
                remote,
                ("alpha", 101, "a"),
                ("beta", 202, "b"),
            )

            self.assertEqual(set(results), {"a", "b"})
            catalog = yaml.safe_load(
                (verify / "motor/configuracion/catalogo_preparacion.yaml").read_text(encoding="utf-8")
            )
            states = {
                row["territory_id"]: row["editions"]["2025"]
                for row in catalog["territories"]
            }
            for tid, run_id in (("alpha", 101), ("beta", 202)):
                self.assertTrue(states[tid]["electoral_product_available"])
                self.assertEqual(
                    states[tid]["last_valid_checkpoint"],
                    {"run_id": run_id, "stage": "M08"},
                )
                receipt = json.loads(
                    (
                        verify
                        / f"motor/territorios/{tid}/evidencia/catalogo/electoral_product_2025.json"
                    ).read_text(encoding="utf-8")
                )
                self.assertEqual(receipt["run_id"], run_id)
                self.assertEqual(receipt["source_commit"], SOURCE_COMMIT)

    @unittest.skipUnless(shutil.which("git"), "git executable required for real concurrent-push test")
    def test_two_concurrent_same_territory_rederive_from_new_head_without_rebase(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            remote = make_remote(base)
            results, verify = self.run_two(
                remote,
                ("alpha", 301, "c"),
                ("alpha", 302, "d"),
            )

            self.assertEqual(set(results), {"a", "b"})
            self.assertNotEqual(results["a"], results["b"])
            catalog = yaml.safe_load(
                (verify / "motor/configuracion/catalogo_preparacion.yaml").read_text(encoding="utf-8")
            )
            alpha = next(
                row["editions"]["2025"]
                for row in catalog["territories"]
                if row["territory_id"] == "alpha"
            )
            receipt = json.loads(
                (
                    verify
                    / "motor/territorios/alpha/evidencia/catalogo/electoral_product_2025.json"
                ).read_text(encoding="utf-8")
            )
            self.assertIn(receipt["run_id"], {301, 302})
            self.assertEqual(
                alpha["last_valid_checkpoint"],
                {"run_id": receipt["run_id"], "stage": "M08"},
            )
            self.assertTrue(alpha["electoral_product_available"])
            self.assertEqual(receipt["source_commit"], SOURCE_COMMIT)


if __name__ == "__main__":
    unittest.main()
