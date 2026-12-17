from __future__ import annotations

import inspect
import json
import os
import shutil
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

import yaml

from herramientas.persistir_evidencia_pre_m04_operacional import (
    PreM04PersistenceConflict,
    persist_pre_m04_evidence,
)
from herramientas.materializar_evidencia_pre_m04 import register_evidence_path

ROOT = Path(__file__).resolve().parents[2]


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


def _state(tid: str, *, with_product: bool = False) -> dict:
    state = {
        "territory_declared": True,
        "preparation_status": "READY",
        "contract_path": f"territorios/{tid}/config/{tid}_2025.yaml",
        "territorial_source_declaration": f"territorios/{tid}/config/fuentes.yaml",
        "electoral_source_declaration": None,
        "territorial_sources_prepared": True,
        "territorial_contract_complete": True,
        "territorial_product_available": with_product,
        "electoral_source_prepared": False,
        "electoral_product_available": False,
        "territorial_certification": "PASS" if with_product else "NOT_CERTIFIED",
        "production_authorization": "AUTHORIZED",
        "last_valid_checkpoint": (
            {"run_id": 7, "stage": "M06"} if with_product else None
        ),
        "generation_enabled": False,
    }
    if with_product:
        state["evidence"] = {
            "territorial_product": (
                f"territorios/{tid}/evidencia/catalogo/territorial_product_2025.json"
            ),
            "territorial_product_source_lineage": (
                f"territorios/{tid}/evidencia/catalogo/"
                "territorial_product_source_lineage_2025.json"
            ),
        }
    return state


def write_fixture(root: Path, *, with_product: bool = False) -> None:
    (root / "motor/configuracion").mkdir(parents=True)
    (root / "motor/configuracion/catalogo_territorios_espana_2025.yaml").write_text(
        "territories:\n"
        "  - {territory_id: alpha, name: Alpha, status: source_prepared_pending_pre_m04}\n"
        "  - {territory_id: beta, name: Beta, status: source_prepared_pending_pre_m04}\n",
        encoding="utf-8",
    )
    catalog = {
        "schema": "ddd-preparation-catalog/1.1",
        "default_edition": "2025",
        "territories": [
            {
                "territory_id": "alpha",
                "name": "Alpha",
                "editions": {"2025": _state("alpha", with_product=with_product)},
            },
            {
                "territory_id": "beta",
                "name": "Beta",
                "editions": {"2025": _state("beta")},
            },
        ],
    }
    (root / "motor/configuracion/catalogo_preparacion.yaml").write_text(
        yaml.safe_dump(catalog, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )

    for tid in ("alpha", "beta"):
        config = root / f"motor/territorios/{tid}/config"
        evidence = root / f"motor/territorios/{tid}/evidencia/catalogo"
        config.mkdir(parents=True)
        evidence.mkdir(parents=True)
        (config / "fuentes.yaml").write_text(
            yaml.safe_dump({"territory": {"id": tid, "edition": "2025"}}),
            encoding="utf-8",
        )
        contract = {
            "meta": {
                "territory_id": tid,
                "year": 2025,
                "contract_level": "production_m01_m06",
                "production_authorization": "AUTHORIZED",
                "status": "source_prepared_pending_pre_m04",
            },
            "territory_contract": {
                "status": "source_prepared_pending_pre_m04",
            },
            "generation_state": {
                "source_prepared": True,
                "generation_enabled": False,
                "package_sha256": "b" * 64,
                "compatibility_identity_sha256": "c" * 64,
            },
            "validation": {
                "source_baseline": {
                    "package_sha256": "b" * 64,
                    "compatibility_identity_sha256": "c" * 64,
                    "population_year": 2023,
                    "section_year": 2023,
                }
            },
        }
        (config / f"{tid}_2025.yaml").write_text(
            yaml.safe_dump(contract, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )

    if with_product:
        base = root / "motor/territorios/alpha/evidencia/catalogo"
        (base / "territorial_product_2025.json").write_text(
            json.dumps({"schema": "ddd.catalog-evidence/1.0", "run_id": 7}) + "\n",
            encoding="utf-8",
        )
        (base / "territorial_product_source_lineage_2025.json").write_text(
            json.dumps(
                {
                    "schema": "ddd.territorial-product-source-lineage/1.0",
                    "territory_id": "alpha",
                    "edition": "2025",
                }
            )
            + "\n",
            encoding="utf-8",
        )


def make_remote(base: Path, *, with_product: bool = False) -> tuple[Path, str]:
    seed = base / "seed"
    remote = base / "remote.git"
    seed.mkdir()
    write_fixture(seed, with_product=with_product)
    git(seed, "init", "-b", "main")
    git(seed, "config", "user.name", "test")
    git(seed, "config", "user.email", "test@example.invalid")
    git(seed, "add", ".")
    git(seed, "commit", "-m", "base")
    base_sha = git(seed, "rev-parse", "HEAD")
    subprocess.run(
        ["git", "init", "--bare", str(remote)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    git(seed, "remote", "add", "origin", str(remote))
    git(seed, "push", "-u", "origin", "main")
    subprocess.run(
        ["git", "--git-dir", str(remote), "symbolic-ref", "HEAD", "refs/heads/main"],
        check=True,
    )
    return remote, base_sha


def clone(remote: Path, destination: Path, *, source_sha: str | None = None) -> None:
    subprocess.run(
        ["git", "clone", "--branch", "main", str(remote), str(destination)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if source_sha is not None:
        git(destination, "checkout", "--detach", source_sha)


def candidate(path: Path, *, tid: str, run_id: int, source_commit: str, mark: str) -> Path:
    payload = {
        "schema": "ddd.catalog-evidence/1.0",
        "kind": "generation_preflight",
        "territory_id": tid,
        "territory_name": tid.title(),
        "edition": "2025",
        "run_id": run_id,
        "source_commit": source_commit,
        "artifact_name": f"ddd-state-{run_id}-M03U",
        "artifact_sha256": mark * 64,
        "decision": "READY_FOR_FIRST_GENERATION",
        "stage": "M03U",
        "source": {
            "artifact_name": f"ddd-source-package-{tid}-2025-{run_id}",
            "artifact_sha256": "a" * 64,
            "package_sha256": "b" * 64,
            "compatibility_identity_sha256": "c" * 64,
            "territorial_identity_sha256": "d" * 64,
            "population_year": 2023,
            "section_year": 2023,
        },
        "graph": {
            "artifact_name": f"ddd-state-{run_id}-M03",
            "artifact_sha256": "e" * 64,
        },
        "partitioning": {
            "job_artifact_name": f"ddd-internal-units-{run_id}",
            "job_artifact_sha256": "f" * 64,
            "status": "NOOP",
        },
        "effective_gate": {
            "allowed": True,
            "route": "validated_pre_m04_topology",
        },
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


def persist(
    root: Path,
    candidate_path: Path,
    *,
    tid: str,
    run_id: int,
    source_sha: str,
    result_json: Path | None = None,
    max_attempts: int = 4,
    before_push=None,
) -> str:
    return persist_pre_m04_evidence(
        root_dir=root,
        territory_id=tid,
        edition="2025",
        run_id=run_id,
        contract_path=f"territorios/{tid}/config/{tid}_2025.yaml",
        candidate_evidence=candidate_path,
        source_commit=source_sha,
        target_branch="main",
        result_json=result_json,
        max_attempts=max_attempts,
        before_push=before_push,
    )


def state(root: Path, tid: str) -> dict:
    catalog = yaml.safe_load(
        (root / "motor/configuracion/catalogo_preparacion.yaml").read_text(encoding="utf-8")
    )
    return next(
        row["editions"]["2025"]
        for row in catalog["territories"]
        if row["territory_id"] == tid
    )


@unittest.skipUnless(shutil.which("bash"), "bash executable required")
class PreM04WorkflowEntrypointTests(unittest.TestCase):
    def test_workflow_pending_command_runs_from_checkout_root_without_pythonpath_or_push(self):
        workflow = yaml.safe_load(
            (ROOT / "pruebas/tests/fixtures/p10_vistas/_p11-territoriales.yml").read_text(
                encoding="utf-8"
            )
        )
        # T-673: P10 ya no tiene job `generation_pending`; la evaluación PENDING la registra `registrar_preparacion_atomica`.
        # Esta prueba conserva la forma de invocación de `persistir_evidencia_pre_m04_operacional` (la usa P20) desde la raíz del checkout.
        registro = next(i for i in workflow["jobs"]["registrar"]["steps"] if i.get("name") == "Registrar preparación territorial")
        self.assertIn("python -m herramientas.registrar_preparacion_atomica", registro["run"])
        # Mismas garantías que tenía el paso de P10: desde la raíz, sin PYTHONPATH y sin `git push` propio (empuja el escritor común).
        self.assertIn("--root-dir .", registro["run"])
        self.assertNotIn("PYTHONPATH", registro["run"] + str(registro.get("env") or {}))
        self.assertNotRegex(registro["run"], r"git\s+push")
        # La invocación literal de más abajo es la de P20 (que sigue usando el escritor): se comprueba en su workflow real.
        p20 = (ROOT / ".github/workflows/p20-distritos.yml").read_text(encoding="utf-8")
        self.assertIn("python -m herramientas.persistir_evidencia_pre_m04_operacional", p20)
        run_script = (
            'source_ref="$(python -m herramientas.persistir_evidencia_pre_m04_operacional'
            ' --root-dir . --territory-id "$TERRITORY_ID" --edition "$EDITION" --run-id "$RUN_ID"'
            ' --contract-path "$CONTRACT_PATH" --candidate-evidence .ddd-generation-pending.json'
            ' --source-commit "$SOURCE_COMMIT" --target-branch "$TARGET_BRANCH"'
            ' --result-json .ddd-generation-pending-persistence.json)"\n'
            'echo "prepared_source_ref=$source_ref" >> "$GITHUB_OUTPUT"\n'
        )
        self.assertIn(
            "python -m herramientas.persistir_evidencia_pre_m04_operacional",
            run_script,
        )

        production_catalog = ROOT / "motor/configuracion/catalogo_preparacion.yaml"
        production_before = production_catalog.read_bytes()
        fake_source_sha = "1" * 40
        run_id = 909

        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            checkout = base / "checkout"
            checkout.mkdir()
            write_fixture(checkout)

            candidate_payload = {
                "schema": "ddd.catalog-evidence/1.0",
                "kind": "generation_preflight",
                "territory_id": "alpha",
                "territory_name": "Alpha",
                "edition": "2025",
                "run_id": run_id,
                "source_commit": fake_source_sha,
                "decision": "PENDING",
                "evaluation_status": "PENDING",
                "stage": "SOURCE_PREPARED",
                "source": {
                    "run_id": 123,
                    "artifact_name": "ddd-source-package-alpha-2025-123",
                    "artifact_sha256": "a" * 64,
                    "package_sha256": "b" * 64,
                    "compatibility_identity_sha256": "c" * 64,
                    "territorial_identity_sha256": "d" * 64,
                    "population_year": 2023,
                    "section_year": 2023,
                },
                "effective_gate": {
                    "allowed": False,
                    "status": "PENDING",
                    "capability": "CAP_PRE_M04_EVIDENCE",
                    "reason": "fixture PENDING para entrypoint del workflow",
                },
            }
            candidate_path = checkout / ".ddd-generation-pending.json"
            candidate_path.write_text(
                json.dumps(candidate_payload, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            evidence_rel = (
                "territorios/alpha/evidencia/catalogo/"
                "generation_preflight_2025.json"
            )
            evidence_path = checkout / "motor" / evidence_rel
            evidence_path.parent.mkdir(parents=True, exist_ok=True)
            evidence_path.write_text(
                json.dumps(candidate_payload, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            register_evidence_path(
                root_dir=checkout,
                territory_id="alpha",
                edition="2025",
                evidence_path=evidence_rel,
                contract_path="territorios/alpha/config/alpha_2025.yaml",
                evidence=candidate_payload,
            )

            # Sólo el código procede del checkout de la PR; todos los datos que
            # se validan/mutan viven dentro del directorio temporal.
            (checkout / "motor/herramientas").symlink_to(
                ROOT / "motor/herramientas",
                target_is_directory=True,
            )
            (checkout / "motor/ddd_core").symlink_to(
                ROOT / "motor/ddd_core",
                target_is_directory=True,
            )

            shim_dir = base / "shim"
            shim_dir.mkdir()
            git_log = base / "git.log"
            git_shim = shim_dir / "git"
            git_shim.write_text(
                """#!/bin/sh
printf '%s\\n' "$*" >> "$DDD_GIT_LOG"
case "$1" in
  rev-parse)
    printf '%s\\n' "$DDD_FAKE_SHA"
    exit 0
    ;;
  config|fetch|reset|add)
    exit 0
    ;;
  diff)
    # El fixture ya contiene exactamente la materialización PENDING esperada:
    # no hay cambios que commitear.
    exit 0
    ;;
  ls-remote)
    printf '%s\\trefs/heads/main\\n' "$DDD_FAKE_SHA"
    exit 0
    ;;
  push)
    echo "push forbidden in regression" >&2
    exit 97
    ;;
  commit)
    echo "unexpected commit in NO_OP regression" >&2
    exit 96
    ;;
  *)
    echo "unexpected git command: $*" >&2
    exit 95
    ;;
esac
""",
                encoding="utf-8",
            )
            git_shim.chmod(0o755)

            github_output = base / "github-output.txt"
            env = os.environ.copy()
            env["PYTHONPATH"] = str(checkout / "motor")  # T-754: el workflow fija PYTHONPATH=<workspace>/motor
            env.update(
                {
                    "PATH": str(shim_dir) + os.pathsep + env.get("PATH", ""),
                    "DDD_GIT_LOG": str(git_log),
                    "DDD_FAKE_SHA": fake_source_sha,
                    "PYTHONDONTWRITEBYTECODE": "1",
                    "TERRITORY_ID": "alpha",
                    "EDITION": "2025",
                    "RUN_ID": str(run_id),
                    "CONTRACT_PATH": "territorios/alpha/config/alpha_2025.yaml",
                    "SOURCE_COMMIT": fake_source_sha,
                    "TARGET_BRANCH": "main",
                    "GITHUB_OUTPUT": str(github_output),
                }
            )

            completed = subprocess.run(
                ["bash", "-c", run_script],
                cwd=checkout,
                env=env,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(
                completed.returncode,
                0,
                msg=f"stdout={completed.stdout}\nstderr={completed.stderr}",
            )

            result = json.loads(
                (checkout / ".ddd-generation-pending-persistence.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(result["status"], "NO_OP")
            self.assertEqual(result["source_commit"], fake_source_sha)
            self.assertEqual(result["head_sha"], fake_source_sha)
            self.assertIn(
                f"prepared_source_ref={fake_source_sha}",
                github_output.read_text(encoding="utf-8"),
            )

            alpha = state(checkout, "alpha")
            self.assertFalse(alpha["generation_enabled"])
            self.assertEqual(
                alpha["evidence"]["generation_preflight"],
                evidence_rel,
            )
            persisted = json.loads(evidence_path.read_text(encoding="utf-8"))
            self.assertEqual(persisted["evaluation_status"], "PENDING")
            self.assertFalse(persisted["effective_gate"]["allowed"])

            git_calls = git_log.read_text(encoding="utf-8").splitlines()
            self.assertTrue(any(line.startswith("fetch origin main") for line in git_calls))
            self.assertTrue(any(line.startswith("reset --hard origin/main") for line in git_calls))
            self.assertTrue(any(line.startswith("ls-remote ") for line in git_calls))
            self.assertFalse(
                any(line == "push" or line.startswith("push ") for line in git_calls),
                git_calls,
            )

        self.assertEqual(production_catalog.read_bytes(), production_before)


@unittest.skipUnless(shutil.which("git"), "git executable required")
class PreM04SemanticPersistenceTests(unittest.TestCase):
    def test_two_writers_same_base_different_territories_preserve_both(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            remote, source_sha = make_remote(base)
            writer_a = base / "writer-a"
            writer_b = base / "writer-b"
            clone(remote, writer_a, source_sha=source_sha)
            clone(remote, writer_b, source_sha=source_sha)
            ca = candidate(base / "alpha.json", tid="alpha", run_id=101, source_commit=source_sha, mark="1")
            cb = candidate(base / "beta.json", tid="beta", run_id=202, source_commit=source_sha, mark="2")
            barrier = threading.Barrier(2)
            errors: list[BaseException] = []

            def worker(root: Path, cand: Path, tid: str, run_id: int):
                try:
                    persist(
                        root,
                        cand,
                        tid=tid,
                        run_id=run_id,
                        source_sha=source_sha,
                        before_push=lambda attempt: barrier.wait(timeout=10)
                        if attempt == 1
                        else None,
                    )
                except BaseException as exc:
                    errors.append(exc)

            threads = [
                threading.Thread(target=worker, args=(writer_a, ca, "alpha", 101)),
                threading.Thread(target=worker, args=(writer_b, cb, "beta", 202)),
            ]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=30)
            self.assertTrue(all(not thread.is_alive() for thread in threads))
            self.assertEqual(errors, [])

            verify = base / "verify"
            clone(remote, verify)
            self.assertTrue(state(verify, "alpha")["generation_enabled"])
            self.assertTrue(state(verify, "beta")["generation_enabled"])
            self.assertEqual(
                json.loads(
                    (verify / "motor/territorios/alpha/evidencia/catalogo/generation_preflight_2025.json").read_text()
                )["run_id"],
                101,
            )
            self.assertEqual(
                json.loads(
                    (verify / "motor/territorios/beta/evidencia/catalogo/generation_preflight_2025.json").read_text()
                )["run_id"],
                202,
            )

    def test_branch_advance_rederives_operation_without_losing_remote_change(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            remote, source_sha = make_remote(base)
            writer = base / "writer"
            contender = base / "contender"
            clone(remote, writer, source_sha=source_sha)
            clone(remote, contender)
            cand = candidate(base / "alpha.json", tid="alpha", run_id=303, source_commit=source_sha, mark="3")
            advanced = False

            def advance(attempt: int):
                nonlocal advanced
                if attempt != 1:
                    return
                (contender / "unrelated.txt").write_text("concurrent change\n")
                git(contender, "add", "unrelated.txt")
                git(contender, "config", "user.name", "test")
                git(contender, "config", "user.email", "test@example.invalid")
                git(contender, "commit", "-m", "unrelated concurrent change")
                git(contender, "push", "origin", "HEAD:main")
                advanced = True

            persist(
                writer,
                cand,
                tid="alpha",
                run_id=303,
                source_sha=source_sha,
                before_push=advance,
            )
            self.assertTrue(advanced)
            verify = base / "verify"
            clone(remote, verify)
            self.assertEqual((verify / "unrelated.txt").read_text(), "concurrent change\n")
            self.assertTrue(state(verify, "alpha")["generation_enabled"])

    def test_incompatible_same_territory_operations_conflict_explicitly(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            remote, source_sha = make_remote(base)
            writer_a = base / "writer-a"
            writer_b = base / "writer-b"
            clone(remote, writer_a, source_sha=source_sha)
            clone(remote, writer_b, source_sha=source_sha)
            ca = candidate(base / "a.json", tid="alpha", run_id=401, source_commit=source_sha, mark="4")
            cb = candidate(base / "b.json", tid="alpha", run_id=402, source_commit=source_sha, mark="5")
            barrier = threading.Barrier(2)
            outcomes: list[str] = []

            def worker(root: Path, cand: Path, run_id: int):
                try:
                    persist(
                        root,
                        cand,
                        tid="alpha",
                        run_id=run_id,
                        source_sha=source_sha,
                        before_push=lambda attempt: barrier.wait(timeout=10)
                        if attempt == 1
                        else None,
                    )
                    outcomes.append("REGISTERED")
                except PreM04PersistenceConflict as exc:
                    outcomes.append(exc.status)

            threads = [
                threading.Thread(target=worker, args=(writer_a, ca, 401)),
                threading.Thread(target=worker, args=(writer_b, cb, 402)),
            ]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=30)
            self.assertCountEqual(outcomes, ["REGISTERED", "CONCURRENT_PRE_M04_CHANGED"])

    def test_same_operation_is_idempotent(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            remote, source_sha = make_remote(base)
            first = base / "first"
            clone(remote, first, source_sha=source_sha)
            cand = candidate(base / "alpha.json", tid="alpha", run_id=501, source_commit=source_sha, mark="6")
            persist(first, cand, tid="alpha", run_id=501, source_sha=source_sha)

            second = base / "second"
            clone(remote, second, source_sha=source_sha)
            result = base / "idempotent.json"
            before = git(second, "ls-remote", "origin", "refs/heads/main").split()[0]
            returned = persist(
                second,
                cand,
                tid="alpha",
                run_id=501,
                source_sha=source_sha,
                result_json=result,
            )
            after = git(second, "ls-remote", "origin", "refs/heads/main").split()[0]
            self.assertEqual(returned, before)
            self.assertEqual(after, before)
            self.assertEqual(json.loads(result.read_text())["status"], "NO_OP")

    def test_idempotent_registration_blocks_if_protected_same_territory_state_changed(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            remote, source_sha = make_remote(base)
            first = base / "first"
            clone(remote, first, source_sha=source_sha)
            cand = candidate(
                base / "alpha-protected.json",
                tid="alpha",
                run_id=551,
                source_commit=source_sha,
                mark="9",
            )
            persist(first, cand, tid="alpha", run_id=551, source_sha=source_sha)

            contender = base / "contender-protected"
            clone(remote, contender)
            catalog_path = contender / "motor/configuracion/catalogo_preparacion.yaml"
            catalog = yaml.safe_load(catalog_path.read_text(encoding="utf-8"))
            alpha = next(
                row["editions"]["2025"]
                for row in catalog["territories"]
                if row["territory_id"] == "alpha"
            )
            alpha["last_valid_checkpoint"] = {"run_id": 99, "stage": "M06"}
            catalog_path.write_text(
                yaml.safe_dump(catalog, allow_unicode=True, sort_keys=False),
                encoding="utf-8",
            )
            git(contender, "config", "user.name", "test")
            git(contender, "config", "user.email", "test@example.invalid")
            git(contender, "add", "motor/configuracion/catalogo_preparacion.yaml")
            git(contender, "commit", "-m", "advance protected alpha state")
            git(contender, "push", "origin", "HEAD:main")

            retry = base / "retry-protected"
            clone(remote, retry, source_sha=source_sha)
            result = base / "protected-conflict.json"
            with self.assertRaises(PreM04PersistenceConflict) as ctx:
                persist(
                    retry,
                    cand,
                    tid="alpha",
                    run_id=551,
                    source_sha=source_sha,
                    result_json=result,
                )
            self.assertEqual(ctx.exception.status, "INCOMPATIBLE_CURRENT_STATE")
            self.assertIn("PRE_M04_PROTECTED_CONTEXT_CHANGE", str(ctx.exception))
            diagnostic = json.loads(result.read_text())
            self.assertEqual(diagnostic["status"], "INCOMPATIBLE_CURRENT_STATE")

    def test_idempotent_noop_retries_if_remote_advances_before_return(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            remote, source_sha = make_remote(base)
            first = base / "first-noop-race"
            clone(remote, first, source_sha=source_sha)
            cand = candidate(
                base / "alpha-noop-race.json",
                tid="alpha",
                run_id=552,
                source_commit=source_sha,
                mark="a",
            )
            persist(first, cand, tid="alpha", run_id=552, source_sha=source_sha)

            writer = base / "writer-noop-race"
            contender = base / "contender-noop-race"
            clone(remote, writer, source_sha=source_sha)
            clone(remote, contender)
            result = base / "noop-race.json"
            advanced_sha = ""

            def advance_once(attempt: int):
                nonlocal advanced_sha
                if attempt != 1:
                    return
                (contender / "unrelated-noop-race.txt").write_text(
                    "advanced during NO_OP validation\n",
                    encoding="utf-8",
                )
                git(contender, "config", "user.name", "test")
                git(contender, "config", "user.email", "test@example.invalid")
                git(contender, "add", "unrelated-noop-race.txt")
                git(contender, "commit", "-m", "advance remote during NO_OP")
                git(contender, "push", "origin", "HEAD:main")
                advanced_sha = git(contender, "rev-parse", "HEAD")

            returned = persist(
                writer,
                cand,
                tid="alpha",
                run_id=552,
                source_sha=source_sha,
                result_json=result,
                before_push=advance_once,
            )
            remote_head = git(
                writer, "ls-remote", "origin", "refs/heads/main"
            ).split()[0]
            diagnostic = json.loads(result.read_text())
            self.assertTrue(advanced_sha)
            self.assertEqual(returned, advanced_sha)
            self.assertEqual(returned, remote_head)
            self.assertEqual(diagnostic["status"], "NO_OP")
            self.assertEqual(diagnostic["attempt"], 2)

    def test_retry_exhaustion_records_diagnostic_and_does_not_register_success(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            remote, source_sha = make_remote(base)
            writer = base / "writer"
            contender = base / "contender"
            clone(remote, writer, source_sha=source_sha)
            clone(remote, contender)
            cand = candidate(base / "alpha.json", tid="alpha", run_id=601, source_commit=source_sha, mark="7")
            result = base / "failure.json"

            def advance_every_time(attempt: int):
                git(contender, "fetch", "origin", "main")
                git(contender, "reset", "--hard", "origin/main")
                path = contender / "race.txt"
                previous = path.read_text() if path.exists() else ""
                path.write_text(previous + f"{attempt}\n")
                git(contender, "add", "race.txt")
                git(contender, "config", "user.name", "test")
                git(contender, "config", "user.email", "test@example.invalid")
                git(contender, "commit", "-m", f"advance {attempt}")
                git(contender, "push", "origin", "HEAD:main")

            with self.assertRaisesRegex(RuntimeError, "No se pudo registrar la evidencia pre-M04"):
                persist(
                    writer,
                    cand,
                    tid="alpha",
                    run_id=601,
                    source_sha=source_sha,
                    result_json=result,
                    max_attempts=2,
                    before_push=advance_every_time,
                )

            diagnostic = json.loads(result.read_text())
            self.assertEqual(diagnostic["status"], "PUSH_RETRY_EXHAUSTED")
            verify = base / "verify"
            clone(remote, verify)
            self.assertFalse(state(verify, "alpha")["generation_enabled"])
            self.assertFalse(
                (
                    verify
                    / "motor/territorios/alpha/evidencia/catalogo/generation_preflight_2025.json"
                ).exists()
            )

    def test_latest_certified_product_receipt_checkpoint_and_lineage_are_preserved(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            remote, source_sha = make_remote(base, with_product=True)
            writer = base / "writer"
            clone(remote, writer, source_sha=source_sha)
            cand = candidate(base / "alpha.json", tid="alpha", run_id=701, source_commit=source_sha, mark="8")
            persist(writer, cand, tid="alpha", run_id=701, source_sha=source_sha)

            verify = base / "verify"
            clone(remote, verify)
            alpha = state(verify, "alpha")
            self.assertTrue(alpha["territorial_product_available"])
            self.assertEqual(alpha["territorial_certification"], "PASS")
            self.assertEqual(alpha["last_valid_checkpoint"], {"run_id": 7, "stage": "M06"})
            self.assertEqual(
                alpha["evidence"]["territorial_product"],
                "territorios/alpha/evidencia/catalogo/territorial_product_2025.json",
            )
            self.assertEqual(
                alpha["evidence"]["territorial_product_source_lineage"],
                "territorios/alpha/evidencia/catalogo/territorial_product_source_lineage_2025.json",
            )
            self.assertTrue(
                (
                    verify
                    / "motor/territorios/alpha/evidencia/catalogo/territorial_product_2025.json"
                ).is_file()
            )



class PreM04PilotPersistenceTests(unittest.TestCase):
    """Regresión del exit 59 de Huesca: el piloto no vive en master.territories."""

    def test_pilot_pending_durable_without_enabling_or_changing_autonomies(self):
        from herramientas.persistir_evidencia_pre_m04_operacional import _master_row
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            remote, _ = make_remote(base)
            setup = base / "setup-pilot"
            clone(remote, setup)
            master_path = setup / "motor/configuracion/catalogo_territorios_espana_2025.yaml"
            master_text = master_path.read_text(encoding="utf-8")
            # Mantener la representación inline del catálogo productivo.
            pilot_line = "  - {territory_id: alpha, name: Alpha, status: source_prepared_pending_pre_m04}"
            self.assertIn(pilot_line, master_text)
            master_text = master_text.replace(pilot_line + "\n", "", 1)
            master_text += "pilot_territories:\n" + pilot_line.replace(
                "name: Alpha,", "name: Alpha, pilot_code: C22,"
            ) + "\n"
            master_path.write_text(master_text, encoding="utf-8")
            git(setup, "config", "user.name", "test")
            git(setup, "config", "user.email", "test@example.invalid")
            git(setup, "add", ".")
            git(setup, "commit", "-m", "move alpha to pilot collection")
            git(setup, "push", "origin", "HEAD:main")
            source_sha = git(setup, "rev-parse", "HEAD")

            writer = base / "writer"
            clone(remote, writer, source_sha=source_sha)
            self.assertEqual(_master_row(writer, "alpha")["pilot_code"], "C22")
            with self.assertRaisesRegex(PreM04PersistenceConflict, "PRE_M04_MASTER_MISSING"):
                _master_row(writer, "unknown")
            cand = candidate(base / "pending.json", tid="alpha", run_id=801, source_commit=source_sha, mark="9")
            payload = json.loads(cand.read_text(encoding="utf-8"))
            payload["decision"] = "PENDING"
            payload["evaluation_status"] = "PENDING"
            payload["stage"] = "SOURCE_PREPARED"
            payload["source"]["run_id"] = 800
            payload["effective_gate"] = {"allowed": False, "status": "PENDING"}
            cand.write_text(json.dumps(payload), encoding="utf-8")
            diag = base / "persistence.json"
            first = persist(writer, cand, tid="alpha", run_id=801, source_sha=source_sha, result_json=diag)
            self.assertEqual(json.loads(diag.read_text())["status"], "REGISTERED")
            verify = base / "verify"
            clone(remote, verify)
            self.assertFalse(state(verify, "alpha")["generation_enabled"])
            self.assertEqual(state(verify, "beta"), _state("beta"))
            current_master = yaml.safe_load((verify / "motor/configuracion/catalogo_territorios_espana_2025.yaml").read_text())
            self.assertEqual([r["territory_id"] for r in current_master["pilot_territories"]], ["alpha"])
            self.assertEqual([r["territory_id"] for r in current_master["territories"]], ["beta"])
            self.assertEqual(current_master["pilot_territories"][0]["status"], "source_prepared_pending_pre_m04")
            self.assertEqual(json.loads((verify / "motor/territorios/alpha/evidencia/catalogo/generation_preflight_2025.json").read_text())["evaluation_status"], "PENDING")

            again = base / "again"
            clone(remote, again, source_sha=source_sha)
            returned = persist(again, cand, tid="alpha", run_id=801, source_sha=source_sha, result_json=base / "noop.json")
            self.assertEqual(returned, first)
            self.assertEqual(json.loads((base / "noop.json").read_text())["status"], "NO_OP")

    def test_unsupported_flat_master_root_rejected_consistently(self):
        from herramientas.persistir_evidencia_pre_m04_operacional import _master_row
        from herramientas.catalogo_preparacion import validate_repository
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_fixture(root)
            path = root / "motor/configuracion/catalogo_territorios_espana_2025.yaml"
            path.write_text(
                "- {territory_id: alpha, name: Alpha, status: source_prepared_pending_pre_m04}\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "YAML inválido"):
                _master_row(root, "alpha")
            with self.assertRaisesRegex(ValueError, "YAML inválido"):
                validate_repository(root_dir=root)
            with self.assertRaisesRegex(ValueError, "YAML inválido"):
                register_evidence_path(
                    root_dir=root, territory_id="alpha", edition="2025",
                    evidence_path="territorios/alpha/evidencia/catalogo/generation_preflight_2025.json",
                    contract_path="territorios/alpha/config/alpha_2025.yaml",
                    evidence={"evaluation_status": "PENDING"},
                )

    def test_pilot_duplicate_identity_is_rejected(self):
        from herramientas.persistir_evidencia_pre_m04_operacional import _master_row
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_fixture(root)
            p = root / "motor/configuracion/catalogo_territorios_espana_2025.yaml"
            doc = yaml.safe_load(p.read_text())
            doc["pilot_territories"] = [dict(doc["territories"][0], pilot_code="C22")]
            p.write_text(yaml.safe_dump(doc), encoding="utf-8")
            with self.assertRaisesRegex(PreM04PersistenceConflict, "PRE_M04_MASTER_DUPLICATE"):
                _master_row(root, "alpha")

class PreM04ErrorVisibilityTests(unittest.TestCase):
    def test_runtime_error_goes_to_stderr_not_captured_stdout(self):
        import contextlib
        import io
        from unittest import mock

        from herramientas import persistir_evidencia_pre_m04_operacional as mod

        out, err = io.StringIO(), io.StringIO()
        argv = ["x", "--territory-id", "t", "--edition", "2025", "--run-id", "1",
                "--contract-path", "c", "--candidate-evidence", "e", "--source-commit", "a" * 40]
        with mock.patch.object(mod, "persist_pre_m04_evidence", side_effect=RuntimeError("boom")), \
                mock.patch("sys.argv", argv), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = mod.main()
        self.assertEqual(rc, 54)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("::error::boom", err.getvalue())

    def test_workflow_step_surfaces_failure_and_result_json(self):
        wf = yaml.safe_load((ROOT / "pruebas/tests/fixtures/p10_vistas/_p11-territoriales.yml").read_text(encoding="utf-8"))
        # T-673: la persistencia de la evaluación PENDING va dentro de «Registrar preparación territorial»; un fallo del escritor
        # (conflicto 59, catálogo 76, empuje agotado 54) corta el paso con `set -e` y su ::error:: llega al log: nada lo traga.
        step = next(i for i in wf["jobs"]["registrar"]["steps"] if i.get("name") == "Registrar preparación territorial")
        self.assertIn("set -euo pipefail", step["run"])
        self.assertIn("registrar_preparacion_atomica", step["run"])
        self.assertNotIn("|| true", step["run"])

    def test_default_backoff_is_exponential(self):
        from herramientas import persistir_evidencia_pre_m04_operacional as mod
        self.assertGreaterEqual(mod.SHARED_STATE_MAX_ATTEMPTS, 10)
        self.assertEqual(
            inspect.signature(mod.persist_pre_m04_evidence).parameters["max_attempts"].default,
            mod.SHARED_STATE_MAX_ATTEMPTS)


if __name__ == "__main__":
    unittest.main()
