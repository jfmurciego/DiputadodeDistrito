#!/usr/bin/env python3
"""Consumo de fuentes acreditadas de la legislatura.

Versión: 1.3.1; nombre: Registros con id canónico exacto; fecha: 2026-11-15.
Cambios: 1.3.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
Cambios 1.3.0 (T-349, D-102): receipt territorial, par y recibo del M06 con id canónico exacto; la huella o el linaje
         sellados con el id viejo se reconocen (SOLO_LECTURA_RECONCILIACION) pero nunca habilitan reuso ni consumo
         (TERRITORIAL_ID_NO_CANONICO, PRODUCT_ID_NO_CANONICO). Predecesor: archivo/legacy/herramientas/consumir_par_fuentes_legislatura_v1.2.0_20261115.py.
Versión anterior: 1.2.0; nombre: Linaje M06 desde el manifiesto del productor; fecha: 2026-10-29.
Alcance: consumidor territorial compartido; estado: candidato.
Cambios: sin linaje producto→fuente versionado, la reutilización geométrica acepta el manifiesto
         del productor M06 cuando su paquete fuente es exactamente el receipt territorial vigente.
Motivo: los M06 generados con la re-descarga (Aragón, Extremadura, Castilla y León) no tienen
        linaje separado y el 00 en reutilización los regeneraba o bloqueaba.
Predecesor: archivo/legacy/herramientas/consumir_par_fuentes_legislatura_v1.1.0_pre_producer_manifest_lineage_20261029.py
Origen: origin/main@f87445f5d75a53cee17cd3bcc711854318b795ff.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from ddd_core.territorio_ids import mismo_territorio, ruta_existente  # T-220

from herramientas.rutas_logicas import raiz_motor  # T-754: los datos guardan rutas relativas a motor/
from herramientas import catalogo_preparacion
from herramientas.compatibilidad_poblacion_seccionado import REPORT_NAME, validate_compatibility_package
from herramientas.identidad_fuentes_legislatura import (
    geometric_reuse_compatible,
    territorial_identity,
)
from herramientas.registrar_par_fuentes_legislatura import (
    PAIR_SCHEMA,
    validate_pair_receipt,
)
from herramientas.seleccionar_paquete_fuentes import validate_prepared_package
from herramientas.validar_paquete_electoral import validate_package as validate_electoral_package


class PreparedPairExecutionBlock(ValueError):
    pass


def _json(path: Path, *, label: str) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PreparedPairExecutionBlock(f"PREPARED_SOURCE_BLOCK: {label} ilegible") from exc
    if not isinstance(data, dict):
        raise PreparedPairExecutionBlock(f"PREPARED_SOURCE_BLOCK: {label} inválido")
    return data


def _catalog_row(root: Path, territory: str, edition: str) -> dict:
    return catalogo_preparacion.lookup(
        territory,
        str(edition),
        raiz_motor(root) / "configuracion/catalogo_preparacion.yaml",
    )


def _territorial_receipt_evidence(row: dict) -> dict | None:
    """Resolve #179's source receipt without conflating it with product lineage.

    A separately accredited F10 receipt is consumable only while explicitly marked
    evidence-only and unpromoted. The historical preparation evidence remains intact
    for products produced from that older source.
    """
    independent = row.get("independent_source_evidence")
    if independent is not None:
        if not isinstance(independent, dict):
            raise PreparedPairExecutionBlock(
                "PREPARED_TERRITORIAL_BLOCK: independent_source_evidence inválido"
            )
        if (
            independent.get("status")
            != "AUTHENTIC_EVIDENCE_ONLY_HISTORICAL_PRODUCT_LINEAGE_PRESERVED"
            or independent.get("promoted") is not False
        ):
            raise PreparedPairExecutionBlock(
                "PREPARED_TERRITORIAL_BLOCK: receipt independiente requiere evidencia auténtica no promovida"
            )
        return independent
    evidence = row.get("preparation_evidence")
    return evidence if isinstance(evidence, dict) else None


def validate_territorial_receipt(
    *,
    root_dir: Path,
    territory: str,
    edition: str,
) -> tuple[dict, dict]:
    """Consume sólo la acreditación territorial durable de #179, sin construir un par."""
    root = root_dir.resolve()
    row = _catalog_row(root, territory, edition)
    if row.get("territorial_sources_prepared") is not True:
        raise PreparedPairExecutionBlock(
            f"PREPARED_TERRITORIAL_BLOCK: fuente territorial no preparada para {row['name']} {edition}"
        )
    evidence = _territorial_receipt_evidence(row)
    if not isinstance(evidence, dict):
        raise PreparedPairExecutionBlock(
            "PREPARED_TERRITORIAL_BLOCK: falta preparation_evidence territorial"
        )
    receipt_rel = str(evidence.get("receipt_path") or "")
    if not receipt_rel:
        raise PreparedPairExecutionBlock(
            "PREPARED_TERRITORIAL_BLOCK: falta receipt territorial versionado de #179"
        )
    receipt_path = ruta_existente(raiz_motor(root), receipt_rel)
    if not receipt_path.is_file():
        raise PreparedPairExecutionBlock(
            f"PREPARED_TERRITORIAL_BLOCK: receipt territorial no disponible: {receipt_rel}"
        )
    receipt = _json(receipt_path, label="receipt territorial")
    if receipt.get("schema") != "ddd.territorial-source-receipt/1.0":
        raise PreparedPairExecutionBlock(
            "PREPARED_TERRITORIAL_BLOCK: schema de receipt territorial no reconocido"
        )
    if receipt.get("kind") != "territorial_source":
        raise PreparedPairExecutionBlock(
            "PREPARED_TERRITORIAL_BLOCK: kind de receipt territorial no reconocido"
        )
    if (
        str(receipt.get("territory_id") or "") != str(row["territory_id"])  # T-349: id canónico exacto
        or str(receipt.get("edition") or "") != str(edition)
    ):
        raise PreparedPairExecutionBlock(
            "PREPARED_TERRITORIAL_BLOCK: receipt territorial pertenece a otra identidad"
        )

    required = (
        "run_id",
        "artifact_name",
        "artifact_sha256",
        "package_sha256",
        "population_year",
        "section_year",
        "territorial_identity_sha256",
        "compatibility_report_member",
        "compatibility_report_sha256",
        "compatibility_identity_sha256",
    )
    missing = [key for key in required if receipt.get(key) in (None, "")]
    if missing:
        raise PreparedPairExecutionBlock(
            "PREPARED_TERRITORIAL_BLOCK: receipt territorial incompleto para #179: "
            + ", ".join(missing)
        )
    if receipt["compatibility_report_member"] != REPORT_NAME:
        raise PreparedPairExecutionBlock(
            "PREPARED_TERRITORIAL_BLOCK: miembro de compatibilidad no reconocido"
        )
    for key in required:
        expected = evidence.get(key)
        if expected not in (None, "") and str(receipt.get(key)) != str(expected):
            raise PreparedPairExecutionBlock(
                f"PREPARED_TERRITORIAL_BLOCK: receipt territorial contradice preparation_evidence.{key}"
            )

    identity = territorial_identity(
        territory_id=str(row["territory_id"]),
        edition=str(edition),
        population_year=int(receipt["population_year"]),
        section_year=int(receipt["section_year"]),
        package_sha256=str(receipt["package_sha256"]),
        compatibility_identity_sha256=str(receipt["compatibility_identity_sha256"]),
        esperado=str(receipt["territorial_identity_sha256"]),
    )
    if identity["territorial_identity_sha256"] != str(receipt["territorial_identity_sha256"]):
        raise PreparedPairExecutionBlock(
            "PREPARED_TERRITORIAL_BLOCK: territorial_identity_sha256 no reconcilia"
        )
    if str(identity["territory_id"]) != str(row["territory_id"]):
        # T-349 (D-102), SOLO_LECTURA_RECONCILIACION: la huella sellada con el id viejo se reconoce, pero no se consume.
        raise PreparedPairExecutionBlock(
            "PREPARED_TERRITORIAL_BLOCK: TERRITORIAL_ID_NO_CANONICO: identidad territorial sellada con id no canónico"
        )
    return row, receipt


def resolve_territorial_source(
    *,
    root_dir: Path,
    territory: str,
    edition: str,
) -> dict:
    root = root_dir.resolve()
    row, receipt = validate_territorial_receipt(
        root_dir=root,
        territory=territory,
        edition=edition,
    )
    evidence = _territorial_receipt_evidence(row) or {}
    return {
        "receipt_path": str(evidence["receipt_path"]),
        "territorial_source": receipt,
        "geometric_reuse": resolve_geometric_reuse(
            root_dir=root,
            territory_id=str(row["territory_id"]),
            edition=str(edition),
            current_identity=str(receipt["territorial_identity_sha256"]),
            current_source=receipt,
        ),
    }


def resolve_pair(
    *,
    root_dir: Path,
    territory: str,
    edition: str,
) -> dict:
    """Consume exclusivamente el receipt durable del par para el camino electoral."""
    root = root_dir.resolve()
    row = _catalog_row(root, territory, edition)
    pair_rel = str((row.get("evidence") or {}).get("prepared_source_pair") or "")
    if not pair_rel:
        raise PreparedPairExecutionBlock(
            f"PREPARED_PAIR_BLOCK: falta evidence.prepared_source_pair para "
            f"{row['name']} edición {edition}; complete la preparación conjunta antes de ejecutar"
        )
    pair_path = ruta_existente(raiz_motor(root), pair_rel)
    if not pair_path.is_file():
        raise PreparedPairExecutionBlock(
            f"PREPARED_PAIR_BLOCK: receipt durable del par no disponible: {pair_rel}"
        )
    try:
        pair = validate_pair_receipt(
            root_dir=root,
            pair_path=pair_path,
            expected_territory_id=str(row["territory_id"]),
            expected_edition=str(edition),
        )
    except Exception as exc:
        raise PreparedPairExecutionBlock(str(exc)) from exc
    if pair.get("schema") != PAIR_SCHEMA:
        raise PreparedPairExecutionBlock("PREPARED_PAIR_BLOCK: schema de par no reconocido")
    territorial = pair.get("territorial_source") or {}
    return {
        "receipt_path": pair_rel,
        "pair": pair,
        "geometric_reuse": resolve_geometric_reuse(
            root_dir=root,
            territory_id=str(pair["territory_id"]),
            edition=str(pair["edition"]),
            current_identity=str(territorial.get("territorial_identity_sha256") or ""),
            current_source=territorial,
        ),
    }


def _producer_manifest_reuse(
    root: Path, product_rel: str, *, current_source: dict | None, current_identity: str, territory_id: str = "",
) -> dict | None:
    """Linaje implícito: el manifiesto M06 declara el paquete fuente que consumió.

    Sólo se acepta si el manifiesto pertenece al mismo run del producto y su
    ``inputs.source_package_artifact`` coincide byte a byte (run, nombre y SHA-256)
    con el receipt territorial vigente; en otro caso se mantiene el bloqueo.
    """
    if not current_source or not product_rel or not (ruta_existente(raiz_motor(root), product_rel)).is_file():
        return None
    product = _json(ruta_existente(raiz_motor(root), product_rel), label="receipt de producto territorial")
    if territory_id and str(product.get("territory_id") or "") != str(territory_id):
        return None  # T-349 (D-102): el M06 que entra al par exige id exacto en su recibo
    manifest_rel = str(product.get("producer_manifest_path") or "")
    if not manifest_rel or not (ruta_existente(raiz_motor(root), manifest_rel)).is_file():
        return None
    manifest = _json(ruta_existente(raiz_motor(root), manifest_rel), label="manifiesto del productor M06")
    identity = manifest.get("identity") or {}
    source = (manifest.get("inputs") or {}).get("source_package_artifact") or {}
    m06 = (manifest.get("artifacts") or {}).get("m06") or {}
    try:
        same_run = int(identity.get("workflow_run_id")) == int(product.get("run_id"))
    except (TypeError, ValueError):
        return None
    if not same_run or str(m06.get("artifact_sha256") or "") != str(product.get("artifact_sha256") or ""):
        return None
    if any(
        str(source.get(key) or "") != str(current_source.get(key) or "") or not source.get(key)
        for key in ("run_id", "artifact_name", "artifact_sha256")
    ):
        return None
    return {
        "available": True,
        "compatible": True,
        "reason": "SOURCE_PRODUCER_MANIFEST_MATCH",
        "product_run_id": product.get("run_id"),
        "product_artifact_name": product.get("artifact_name"),
        "product_artifact_sha256": product.get("artifact_sha256"),
        "product_source_territorial_identity_sha256": current_identity,
        "current_territorial_identity_sha256": current_identity,
        "producer_manifest_path": manifest_rel,
        "product_receipt_path": product_rel,
    }


def resolve_geometric_reuse(
    *,
    root_dir: Path,
    territory_id: str,
    edition: str,
    current_identity: str,
    current_source: dict | None = None,
) -> dict:
    """La reutilización M06 depende sólo de la identidad territorial acreditada."""
    root = root_dir.resolve()
    if not current_identity:
        raise PreparedPairExecutionBlock(
            "PREPARED_TERRITORIAL_BLOCK: falta identidad territorial acreditada"
        )
    row = _catalog_row(root, territory_id, edition)
    if row.get("territorial_product_available") is not True:
        return {
            "available": False,
            "compatible": False,
            "reason": "NO_TERRITORIAL_PRODUCT",
            "current_territorial_identity_sha256": current_identity,
        }
    evidence = row.get("evidence") or {}
    lineage_rel = str(evidence.get("territorial_product_source_lineage") or "")
    product_rel = str(evidence.get("territorial_product") or "")
    if not lineage_rel or not (ruta_existente(raiz_motor(root), lineage_rel)).is_file():
        from_manifest = _producer_manifest_reuse(
            root, product_rel, current_source=current_source, current_identity=current_identity,
            territory_id=territory_id,
        )
        if from_manifest is not None:
            return from_manifest
        return {
            "available": True,
            "compatible": False,
            "reason": "PRODUCT_SOURCE_LINEAGE_MISSING",
            "current_territorial_identity_sha256": current_identity,
        }
    if not product_rel or not (ruta_existente(raiz_motor(root), product_rel)).is_file():
        return {
            "available": True,
            "compatible": False,
            "reason": "PRODUCT_RECEIPT_MISSING",
            "current_territorial_identity_sha256": current_identity,
        }
    lineage = _json(ruta_existente(raiz_motor(root), lineage_rel), label="linaje producto→fuente")
    product = _json(ruta_existente(raiz_motor(root), product_rel), label="receipt de producto territorial")
    if (
        lineage.get("schema") != "ddd.territorial-product-source-lineage/1.0"
        or not mismo_territorio(str(lineage.get("territory_id") or ""), str(territory_id))  # SOLO_LECTURA_RECONCILIACION: documento de linaje ya sellado (T-349, D-102); el M06 reutilizable exige id exacto en su recibo
        or str(lineage.get("edition") or "") != str(edition)
    ):
        raise PreparedPairExecutionBlock(
            "PREPARED_TERRITORIAL_BLOCK: linaje del producto territorial inválido"
        )
    if str(product.get("territory_id") or "") != str(territory_id):
        # T-349 (D-102): la reconciliación del linaje solo reconoce; el M06 que entra al par exige id exacto en su recibo.
        return {
            "available": True,
            "compatible": False,
            "reason": "PRODUCT_ID_NO_CANONICO",
            "product_receipt_path": product_rel,
            "current_territorial_identity_sha256": current_identity,
        }
    historical_identity = str(
        (lineage.get("territorial_source") or {}).get("territorial_identity_sha256") or ""
    )
    compatible = geometric_reuse_compatible(
        product_territorial_identity_sha256=historical_identity,
        current_territorial_identity_sha256=current_identity,
    )
    return {
        "available": True,
        "compatible": bool(compatible),
        "reason": "SOURCE_IDENTITY_MATCH" if compatible else "SOURCE_IDENTITY_MISMATCH",
        "product_run_id": product.get("run_id"),
        "product_artifact_name": product.get("artifact_name"),
        "product_artifact_sha256": product.get("artifact_sha256"),
        "product_source_territorial_identity_sha256": historical_identity,
        "current_territorial_identity_sha256": current_identity,
        "lineage_path": lineage_rel,
        "product_receipt_path": product_rel,
    }


def validate_effective_territorial_package(
    *,
    root_dir: Path,
    territorial_receipt_path: Path,
    territorial_package: Path,
) -> dict:
    """Valida todos los bytes territoriales efectivos con el contrato de #179."""
    root = root_dir.resolve()
    receipt_path = (
        territorial_receipt_path
        if territorial_receipt_path.is_absolute()
        else raiz_motor(root) / territorial_receipt_path
    )
    receipt = _json(receipt_path, label="receipt territorial")
    if receipt.get("schema") != "ddd.territorial-source-receipt/1.0":
        raise PreparedPairExecutionBlock(
            "PREPARED_TERRITORIAL_BLOCK: schema de receipt territorial no reconocido"
        )
    territory_id = str(receipt.get("territory_id") or "")
    edition = str(receipt.get("edition") or "")
    _, durable_receipt = validate_territorial_receipt(
        root_dir=root, territory=territory_id, edition=edition,
    )
    if receipt != durable_receipt:
        raise PreparedPairExecutionBlock(
            "PREPARED_TERRITORIAL_BLOCK: receipt efectivo no coincide con la acreditación durable"
        )
    population_year = int(receipt.get("population_year"))
    section_year = int(receipt.get("section_year"))

    valid, reasons = validate_prepared_package(
        territorial_package,
        territory_id=territory_id,
        edition=edition,
        population_year=population_year,
        section_year=section_year,
    )
    if not valid:
        raise PreparedPairExecutionBlock(
            "PREPARED_TERRITORIAL_BLOCK: paquete territorial efectivo inválido: "
            + "; ".join(reasons)
        )

    manifest = _json(territorial_package / "manifest.json", label="manifest territorial efectivo")
    if str(manifest.get("sha256") or "") != str(receipt.get("package_sha256") or ""):
        raise PreparedPairExecutionBlock(
            "PREPARED_TERRITORIAL_BLOCK: package_sha256 efectivo no coincide con el receipt"
        )

    report, report_sha, compatibility_reasons = validate_compatibility_package(
        territorial_package,
        territory_id=territory_id,
        edition=edition,
        population_year=population_year,
        section_year=section_year,
        require_ready=True,
    )
    if compatibility_reasons:
        raise PreparedPairExecutionBlock(
            "PREPARED_TERRITORIAL_BLOCK: compatibilidad población↔seccionado inválida: "
            + "; ".join(compatibility_reasons)
        )
    if report_sha != str(receipt.get("compatibility_report_sha256") or ""):
        raise PreparedPairExecutionBlock(
            "PREPARED_TERRITORIAL_BLOCK: digest del informe de compatibilidad no coincide"
        )
    compatibility_identity = str(report.get("compatibility_identity_sha256") or "")
    if compatibility_identity != str(receipt.get("compatibility_identity_sha256") or ""):
        raise PreparedPairExecutionBlock(
            "PREPARED_TERRITORIAL_BLOCK: identidad de compatibilidad no coincide"
        )
    identity = territorial_identity(
        territory_id=territory_id,
        edition=edition,
        population_year=population_year,
        section_year=section_year,
        package_sha256=str(receipt["package_sha256"]),
        compatibility_identity_sha256=compatibility_identity,
        esperado=str(receipt.get("territorial_identity_sha256") or ""),
    )
    if str(identity["territory_id"]) != str(territory_id):
        # T-349 (D-102), SOLO_LECTURA_RECONCILIACION: reconoce la huella vieja; el paquete efectivo exige id exacto.
        raise PreparedPairExecutionBlock(
            "PREPARED_TERRITORIAL_BLOCK: TERRITORIAL_ID_NO_CANONICO: identidad territorial sellada con id no canónico"
        )
    identity = identity["territorial_identity_sha256"]
    if identity != str(receipt.get("territorial_identity_sha256") or ""):
        raise PreparedPairExecutionBlock(
            "PREPARED_TERRITORIAL_BLOCK: identidad territorial efectiva no coincide"
        )
    return {
        "schema": "ddd.prepared-territorial-source-execution-validation/1.0",
        "decision": "READY",
        "territory_id": territory_id,
        "edition": edition,
        "territorial_identity_sha256": identity,
        "compatibility_report_sha256": report_sha,
        "compatibility_identity_sha256": compatibility_identity,
    }


def validate_effective_packages(
    *,
    root_dir: Path,
    pair_path: Path,
    territorial_package: Path,
    electoral_package: Path,
    params: Path,
) -> dict:
    """Camino electoral: valida par completo y bytes territoriales + electorales."""
    root = root_dir.resolve()
    pair = validate_pair_receipt(root_dir=root, pair_path=pair_path)
    territorial = pair["territorial_source"]
    territorial_validation = validate_effective_territorial_package(
        root_dir=root,
        territorial_receipt_path=Path(str(territorial["receipt_path"])),
        territorial_package=territorial_package,
    )
    if (
        territorial_validation["territorial_identity_sha256"]
        != str(territorial.get("territorial_identity_sha256") or "")
    ):
        raise PreparedPairExecutionBlock(
            "PREPARED_PAIR_BLOCK: fuente territorial efectiva no coincide con el par"
        )

    electoral_validation = validate_electoral_package(
        package=electoral_package,
        params=params,
        territory_id=str(pair["territory_id"]),
        edition=str(pair["edition"]),
        root=root,
        materialize=False,
    )
    if electoral_validation.get("decision") != "READY_PACKAGE":
        raise PreparedPairExecutionBlock(
            "PREPARED_PAIR_BLOCK: paquete electoral efectivo no está READY_PACKAGE"
        )
    expected_election_id = str((pair.get("election") or {}).get("election_id") or "")
    if str(electoral_validation.get("election_id") or "") != expected_election_id:
        raise PreparedPairExecutionBlock(
            "PREPARED_PAIR_BLOCK: election_id efectivo no coincide con el receipt"
        )

    return {
        "schema": "ddd.prepared-source-pair-execution-validation/1.0",
        "decision": "READY",
        "pair_sha256": pair["pair_sha256"],
        "territory_id": pair["territory_id"],
        "edition": pair["edition"],
        "territorial_identity_sha256": territorial_validation["territorial_identity_sha256"],
        "compatibility_report_sha256": territorial_validation["compatibility_report_sha256"],
        "compatibility_identity_sha256": territorial_validation["compatibility_identity_sha256"],
        "electoral_identity_sha256": pair["electoral_source"]["electoral_identity_sha256"],
        "electoral_package_sha256": electoral_validation.get("package_sha256"),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root-dir", type=Path, default=Path("."))
    sub = ap.add_subparsers(dest="command", required=True)

    resolve_pair_cmd = sub.add_parser("resolve")
    resolve_pair_cmd.add_argument("--territory", required=True)
    resolve_pair_cmd.add_argument("--edition", required=True)
    resolve_pair_cmd.add_argument("--output", type=Path)

    resolve_t_cmd = sub.add_parser("resolve-territorial")
    resolve_t_cmd.add_argument("--territory", required=True)
    resolve_t_cmd.add_argument("--edition", required=True)
    resolve_t_cmd.add_argument("--output", type=Path)

    verify_pair_cmd = sub.add_parser("verify")
    verify_pair_cmd.add_argument("--pair-receipt", type=Path, required=True)
    verify_pair_cmd.add_argument("--territorial-package", type=Path, required=True)
    verify_pair_cmd.add_argument("--electoral-package", type=Path, required=True)
    verify_pair_cmd.add_argument("--params", type=Path, required=True)
    verify_pair_cmd.add_argument("--output", type=Path)

    verify_t_cmd = sub.add_parser("verify-territorial")
    verify_t_cmd.add_argument("--territorial-receipt", type=Path, required=True)
    verify_t_cmd.add_argument("--territorial-package", type=Path, required=True)
    verify_t_cmd.add_argument("--output", type=Path)

    args = ap.parse_args()
    try:
        if args.command == "resolve":
            payload = {"decision": "READY", **resolve_pair(
                root_dir=args.root_dir,
                territory=args.territory,
                edition=args.edition,
            )}
        elif args.command == "resolve-territorial":
            payload = {"decision": "READY", **resolve_territorial_source(
                root_dir=args.root_dir,
                territory=args.territory,
                edition=args.edition,
            )}
        elif args.command == "verify-territorial":
            payload = validate_effective_territorial_package(
                root_dir=args.root_dir,
                territorial_receipt_path=args.territorial_receipt,
                territorial_package=args.territorial_package,
            )
        else:
            payload = validate_effective_packages(
                root_dir=args.root_dir,
                pair_path=args.pair_receipt,
                territorial_package=args.territorial_package,
                electoral_package=args.electoral_package,
                params=args.params,
            )
    except Exception as exc:
        payload = {"decision": "BLOCKED", "reason": str(exc)}
        print(json.dumps(payload, ensure_ascii=False))
        return 2

    output = getattr(args, "output", None)
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
