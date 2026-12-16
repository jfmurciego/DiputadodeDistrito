#!/usr/bin/env python3
"""Registra la preparación territorial y su evaluación PENDING de generación en UN solo commit.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Registro atómico de preparación y evaluación (P10)
FECHA: 2026-12-16
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: T-673. P10 registraba la preparación (`promover_catalogo_tras_preparacion --persist`) y, en otro job, la evaluación
  PENDING (`persistir_evidencia_pre_m04_operacional`): dos commits en `main` y, entre ambos, un `main` con la fuente registrada
  y sin evaluación (el «parpadeo»).
QUÉ HACE: en cada intento (mecanismo común `persist_rederived_tree`: fetch, reset al HEAD remoto, rederivación) aplica la
  promoción (`promote`), materializa la evaluación PENDING ligada a la fuente recién acreditada y registra su evidencia; luego
  valida el repositorio y empuja un único commit. La identidad de la evaluación es el commit del código (`--source-commit`,
  como en la ruta de campaña de T-690), no el commit del registro, que aún no existe.
SALIDAS: 0 e imprime la promoción en JSON; 59 conflicto con el estado protegido; 76 catálogo de procedencia no regenerado;
  54 empuje agotado o error de registro.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from herramientas.catalogo_preparacion import lookup, validate_repository
from herramientas.materializar_evidencia_pre_m04 import (
    build_generation_evaluation,
    register_evidence_path,
)
from herramientas.persistir_estado_operativo_compartido import persist_rederived_tree
from herramientas.persistir_evidencia_pre_m04_operacional import (
    PreM04PersistenceConflict,
    _evidence_rel,
    _protected_snapshot,
    _validate_non_enabling_identity,
)
from herramientas.promover_catalogo_tras_preparacion import CATALOG, MASTER, promote
from herramientas.rutas_logicas import raiz_motor

ESTADO = "PENDING"
ETAPA = "SOURCE_PREPARED"
MOTIVO_PENDING = "Fuente territorial acreditada; habilitación de generación todavía no evaluada."


def _git(root: Path, *args: str) -> str:
    import subprocess

    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def _evaluacion(root: Path, *, territory_id: str, edition: str, run_id: int, source_commit: str, campana: bool = False) -> dict:
    """Evaluación PENDING con identidad del código. Tras el reset HEAD es el remoto vigente, no `source_commit`."""
    head = _git(root, "rev-parse", "HEAD")
    candidato = build_generation_evaluation(
        root_dir=root,
        territory_id=territory_id,
        edition=edition,
        run_id=run_id,
        status=ESTADO,
        stage=ETAPA,
        reason=MOTIVO_PENDING,
        source_commit=head,  # identidad provisional: HEAD (la validación del origen no aplica tras el reset)
    )
    candidato["source_commit"] = source_commit
    candidato.pop("campaign_state_base", None)
    if campana and head != source_commit:
        candidato["campaign_state_base"] = head  # con campaña HEAD es el commit local del ensayo (T-634, T-690): solo trazabilidad
    return candidato


def persistir(
    *,
    root_dir: Path,
    territory_id: str,
    edition: str,
    package: Path,
    source_declaration: Path,
    run_id: int,
    artifact_name: str,
    artifact_sha256: str,
    source_commit: str,
    target_branch: str = "main",
    max_attempts: int = 4,
    campana: bool = False,
) -> dict:
    root = root_dir.resolve()
    paquete = package if package.is_absolute() else root / package
    declaracion = source_declaration if source_declaration.is_absolute() else root / source_declaration
    caja: dict = {}

    def apply(actual: Path, _intento: int) -> None:
        caja["promocion"] = promote(
            root_dir=actual,
            territory_id=territory_id,
            edition=str(edition),
            package=paquete,
            source_declaration=declaracion,
            run_id=int(run_id),
            artifact_name=artifact_name,
            artifact_sha256=artifact_sha256,
            source_commit=source_commit,
        )
        # `git add` exige que existan todas las rutas; la promoción real crea el recibo de la fuente aquí.
        (raiz_motor(actual) / "territorios" / territory_id / "evidencia" / "fuentes_territoriales").mkdir(parents=True, exist_ok=True)
        fila = lookup(territory_id, str(edition), raiz_motor(actual) / CATALOG)
        contrato = str(fila.get("contract_path") or "")
        if not contrato:
            raise PreM04PersistenceConflict(
                "INCOMPATIBLE_CURRENT_STATE",
                "La fuente acreditada no tiene contrato territorial efectivo.",
            )
        candidato = _evaluacion(
            actual, territory_id=territory_id, edition=str(edition), run_id=int(run_id), source_commit=source_commit, campana=campana
        )
        _validate_non_enabling_identity(
            candidato, territory_id=territory_id, edition=str(edition), run_id=int(run_id), source_commit=source_commit
        )
        antes = _protected_snapshot(actual, territory_id=territory_id, edition=str(edition), contract_path=contrato)
        relativa = _evidence_rel(territory_id, str(edition))
        destino = raiz_motor(actual) / relativa
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(json.dumps(candidato, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        try:
            register_evidence_path(
                root_dir=actual,
                territory_id=territory_id,
                edition=str(edition),
                evidence_path=relativa.as_posix(),
                contract_path=contrato,
                evidence=candidato,
            )
        except ValueError as exc:
            raise PreM04PersistenceConflict("INCOMPATIBLE_CURRENT_STATE", f"PRE_M04_CURRENT_STATE_REJECTED: {exc}") from exc
        despues = _protected_snapshot(actual, territory_id=territory_id, edition=str(edition), contract_path=contrato)
        if despues != antes:
            raise PreM04PersistenceConflict(
                "PROTECTED_STATE_CHANGED",
                "PRE_M04_PROTECTED_STATE_CHANGED: la evaluación alteró estado protegido ajeno a la habilitación pre-M04",
            )
        caja["contract_path"] = contrato
        caja["evaluacion"] = candidato

    def validate(actual: Path) -> None:
        errores = validate_repository(root_dir=actual)
        if errores:
            raise ValueError("Registro atómico deja repositorio inválido: " + "; ".join(errores[:8]))

    rutas = (
        *(
            (raiz_motor(root) / r).relative_to(root).as_posix()
            for r in (
                CATALOG.as_posix(),
                "territorios/%s/config" % territory_id,
                "territorios/%s/evidencia/fuentes_territoriales" % territory_id,
                "territorios/%s/evidencia/catalogo" % territory_id,
            )
        ),
    )
    master = _master_ruta(root)
    persistido = persist_rederived_tree(
        root_dir=root,
        target_branch=target_branch,
        paths=(*rutas, master),
        commit_message=f"chore: registrar preparación territorial y evaluación pendiente de {territory_id}",
        apply=apply,
        validate=validate,
        max_attempts=max_attempts,
        exhausted_message=(
            "No se pudo registrar la preparación y su evaluación tras "
            f"{max_attempts} rederivaciones desde el HEAD vigente"
        ),
    )
    promocion = dict(caja.get("promocion") or {})
    promocion["promotion_sha"] = persistido.head_sha
    promocion["persistence_attempt"] = persistido.attempt
    promocion["persistence_changed"] = persistido.changed
    promocion["contract_path"] = caja.get("contract_path", "")
    promocion["evaluacion"] = caja.get("evaluacion")
    return promocion


def _master_ruta(root: Path) -> str:
    return (raiz_motor(root) / MASTER).relative_to(root).as_posix()


def main(argv: list[str] | None = None) -> int:
    from herramientas.registrar_en_main import SALIDA_CATALOGO, CatalogoNoRegenerado

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root-dir", type=Path, default=Path("."))
    ap.add_argument("--territory-id", required=True)
    ap.add_argument("--edition", required=True)
    ap.add_argument("--package", required=True, type=Path)
    ap.add_argument("--source-declaration", required=True, type=Path)
    ap.add_argument("--run-id", required=True, type=int)
    ap.add_argument("--artifact-name", required=True)
    ap.add_argument("--artifact-sha256", required=True)
    ap.add_argument("--source-commit", required=True)
    ap.add_argument("--target-branch", default="main")
    ap.add_argument("--max-attempts", type=int, default=4)
    ap.add_argument("--campana", action="store_true", help="ruta de campaña: HEAD es el commit local del ensayo")
    ap.add_argument("--promocion-json", type=Path, default=Path(".ddd-catalog-promotion.json"))
    ap.add_argument("--evaluacion-json", type=Path, default=Path(".ddd-generation-pending.json"))
    args = ap.parse_args(argv)
    try:
        res = persistir(
            root_dir=args.root_dir,
            territory_id=args.territory_id,
            edition=args.edition,
            package=args.package,
            source_declaration=args.source_declaration,
            run_id=args.run_id,
            artifact_name=args.artifact_name,
            artifact_sha256=args.artifact_sha256,
            source_commit=args.source_commit.lower(),
            target_branch=args.target_branch,
            max_attempts=args.max_attempts,
            campana=args.campana,
        )
    except PreM04PersistenceConflict as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return 59
    except CatalogoNoRegenerado as exc:
        print(f"::error title=CATALOGO_PROCEDENCIA_NO_REGENERADO::{exc}", file=sys.stderr)
        return SALIDA_CATALOGO
    except RuntimeError as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return 54
    evaluacion = res.pop("evaluacion", None)
    args.promocion_json.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if evaluacion is not None:
        args.evaluacion_json.write_text(json.dumps(evaluacion, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
