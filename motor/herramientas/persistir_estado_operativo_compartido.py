#!/usr/bin/env python3
from __future__ import annotations

import argparse
import random
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)

ROOT = Path(__file__).resolve().parents[2]  # T-608: por ruta (promover_catalogo_operacional.py) `herramientas.*` se importa en funciones
if str(ROOT / "motor") not in sys.path:
    sys.path.insert(0, str(ROOT / "motor"))

SHARED_PATHS = (
    "motor/orchestracion/estado_operativo.json",
    "datos/publicado/dashboard/status.json",
)


@dataclass(frozen=True)
class PersistenceResult:
    head_sha: str
    attempt: int
    changed: bool


def _git(root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=root,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=check,
    )


def persist_rederived_tree(
    *,
    root_dir: Path,
    target_branch: str,
    paths: Iterable[str],
    commit_message: str,
    apply: Callable[[Path, int], None],
    validate: Callable[[Path], None] | None = None,
    max_attempts: int = 4,
    before_push: Callable[[int], None] | None = None,
    exhausted_message: str | None = None,
    backoff: Callable[[int], float] | None = None,
    max_seconds: float | None = None,
) -> PersistenceResult:
    """Persist a semantic operation by re-deriving it from current remote HEAD.

    The operation callback is executed again after every rejected push. No local
    commit is rebased or conflict-resolved textually: each retry discards the
    stale tree, reloads the remote target branch and reapplies the operation.

    T-231: un push rechazado significa que otra ejecución avanzó el remoto (progreso del sistema, no un
    fallo propio); con ``max_seconds`` esos rechazos no agotan ``max_attempts`` mientras quede plazo, así
    N ejecuciones simultáneas (N > intentos) terminan todas. Sin ``max_seconds`` el comportamiento es el de siempre.
    """
    root = root_dir.resolve()
    tracked_paths = tuple(dict.fromkeys(str(path) for path in paths))
    if not tracked_paths:
        raise ValueError("paths no puede estar vacío")
    if max_attempts < 1:
        raise ValueError("max_attempts debe ser >= 1")

    _git(root, "config", "user.name", "github-actions")
    _git(root, "config", "user.email", "github-actions@github.com")

    deadline = time.monotonic() + max_seconds if max_seconds else None
    attempt = 0
    while True:
        attempt += 1
        _git(root, "fetch", "origin", target_branch)
        _git(root, "reset", "--hard", f"origin/{target_branch}")

        apply(root, attempt)
        if validate is not None:
            validate(root)

        _git(root, "add", *tracked_paths)
        changed = _git(root, "diff", "--cached", "--quiet", check=False).returncode != 0
        if changed:
            # T-360: el catálogo de procedencia va en el MISMO commit que el registro que lo cambia.
            from herramientas.registrar_en_main import anadir_catalogo_procedencia

            anadir_catalogo_procedencia(root)
        if not changed:
            validated_head = _git(root, "rev-parse", "HEAD").stdout.strip()
            if before_push is not None:
                before_push(attempt)
            remote = _git(
                root,
                "ls-remote",
                "--exit-code",
                "origin",
                f"refs/heads/{target_branch}",
                check=False,
            )
            remote_head = (
                remote.stdout.split()[0]
                if remote.returncode == 0 and remote.stdout.strip()
                else ""
            )
            if remote_head == validated_head:
                return PersistenceResult(
                    head_sha=validated_head,
                    attempt=attempt,
                    changed=False,
                )
            if attempt >= max_attempts:
                prefix = exhausted_message or (
                    "No se pudo persistir la operación semántica tras "
                    f"{max_attempts} derivaciones desde el HEAD vigente"
                )
                raise RuntimeError(
                    f"{prefix}: el remoto avanzó durante la validación NO_OP "
                    f"(validado={validated_head}, remoto={remote_head or 'desconocido'})"
                )
            time.sleep(backoff(attempt) if backoff else min(attempt * 0.2, 1.0))
            continue

        _git(root, "commit", "-m", commit_message)
        if before_push is not None:
            before_push(attempt)

        pushed = _git(
            root,
            "push",
            "origin",
            f"HEAD:{target_branch}",
            check=False,
        )
        if pushed.returncode == 0:
            return PersistenceResult(
                head_sha=_git(root, "rev-parse", "HEAD").stdout.strip(),
                attempt=attempt,
                changed=True,
            )

        if attempt >= max_attempts and not (deadline is not None and time.monotonic() < deadline):
            prefix = exhausted_message or (
                "No se pudo persistir la operación semántica tras "
                f"{max_attempts} derivaciones desde el HEAD vigente"
            )
            raise RuntimeError(f"PUSH_RECHAZADO_TRAS_{max_attempts}: {prefix}: {pushed.stderr.strip()}")
        time.sleep(backoff(attempt) if backoff else min(attempt * 0.2, 1.0))


def _regenerate(root: Path, edition: str, *, sync_dashboard_assets: bool) -> None:
    # Import diferido: persist_rederived_tree es infraestructura común y no debe
    # arrastrar el generador de estado (que a su vez valida pares de fuentes).
    from herramientas.generar_estado_operativo import build, update_readme, write_state

    state = build(root, edition)
    write_state(
        state,
        raiz_motor(root) / "orchestracion/estado_operativo.json",
        root / "datos/publicado/dashboard/status.json",
    )
    if (root / "README.md").is_file():  # T-751: no-op si el README no lleva marcadores de estado
        update_readme(root / "README.md", state)
    if sync_dashboard_assets:
        target = root / "datos/publicado/dashboard"
        target.mkdir(parents=True, exist_ok=True)
        for name in ("index.html", "app.js", "styles.css"):
            shutil.copy2(root / "web/dashboard" / name, target / name)


SHARED_STATE_MAX_ATTEMPTS = 10
SHARED_STATE_MAX_SECONDS = 1200.0  # T-231: plazo para rechazos por carrera (51 ejecuciones a la vez, D-81)


def shared_state_backoff(attempt: int) -> float:
    """Espera exponencial con jitter (2, 4, 8… s, tope 30): regenerar tarda segundos y varios robots empujan a la vez."""
    return min(2.0 ** attempt, 30.0) * random.uniform(0.5, 1.0)


def persist_shared_state(
    *,
    root_dir: Path,
    edition: str,
    target_branch: str = "main",
    sync_dashboard_assets: bool = False,
    max_attempts: int = SHARED_STATE_MAX_ATTEMPTS,
    before_push: Callable[[int], None] | None = None,
    max_seconds: float | None = SHARED_STATE_MAX_SECONDS,
) -> str:
    """
    Persist the repository-wide derived state without rebasing generated files.

    Each retry starts from the current remote HEAD and regenerates README/status
    from durable catalog/receipt identities. A rejected push therefore causes a
    fresh derivation, not a merge of stale snapshots.
    """
    paths = list(SHARED_PATHS)
    if sync_dashboard_assets:
        paths.append("datos/publicado/dashboard")

    result = persist_rederived_tree(
        root_dir=root_dir,
        target_branch=target_branch,
        paths=paths,
        commit_message="chore: sincronizar estado operativo compartido",
        apply=lambda root, _attempt: _regenerate(
            root,
            edition,
            sync_dashboard_assets=sync_dashboard_assets,
        ),
        max_attempts=max_attempts,
        max_seconds=max_seconds,
        before_push=before_push,
        backoff=shared_state_backoff,
        exhausted_message=(
            "No se pudo persistir el estado operativo compartido tras "
            f"{max_attempts} regeneraciones desde el HEAD vigente"
        ),
    )
    return result.head_sha


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root-dir", type=Path, default=Path("."))
    ap.add_argument("--edition", default="2025")
    ap.add_argument("--target-branch", default="main")
    ap.add_argument("--sync-dashboard-assets", action="store_true")
    ap.add_argument("--max-attempts", type=int, default=SHARED_STATE_MAX_ATTEMPTS)
    ap.add_argument("--max-seconds", type=float, default=SHARED_STATE_MAX_SECONDS)
    args = ap.parse_args()
    from herramientas.registrar_en_main import SALIDA_CATALOGO, CatalogoNoRegenerado

    try:
        sha = persist_shared_state(
            root_dir=args.root_dir,
            edition=args.edition,
            target_branch=args.target_branch,
            sync_dashboard_assets=args.sync_dashboard_assets,
            max_attempts=args.max_attempts,
            max_seconds=args.max_seconds,
        )
    except CatalogoNoRegenerado as exc:  # T-360: falla cerrado, sin push, salida 76 como registrar_en_main
        print(f"::error title=CATALOGO_PROCEDENCIA_NO_REGENERADO::{exc}", file=sys.stderr)
        return SALIDA_CATALOGO
    print(sha)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
