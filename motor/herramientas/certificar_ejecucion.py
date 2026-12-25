#!/usr/bin/env python3
"""Emite una certificación técnica consolidada desde evidencias ya producidas.

Esquema 1.2 (auditoría 2026-12-18, M-A4CERT-10). Los campos nuevos son aditivos: lo que se certifica no cambia.
- Sello propio: `certificate_sha256` = sha256 del JSON canónico (claves ordenadas, sin espacios, UTF-8) del certificado sin
  `certificate_sha256` ni `attestation` (la firma se hace sobre el certificado ya sellado: su referencia no puede estar dentro de
  lo que firma). `attestation` es hoy siempre `null`: es el hueco documentado de una firma opcional del workflow (Sigstore o
  `gh attestation`), que NO se implementa aquí (exige permiso del propietario); mientras no exista una firma real,
  `verify_certificate` rechaza cualquier valor distinto de `null` (`ATTESTATION_NOT_SUPPORTED`).
- `output_sha256` y `output_verification`: con `outputs_dir` (línea de órdenes: `--outputs-dir`, la vía recomendada) se recalcula
  el sha256 de los ficheros y un manifiesto con un sha256 falso, un fichero ausente o un nombre con ruta bloquea
  (`output_verification: RECOMPUTED`). Sin él solo consta lo que declara el manifiesto (`output_verification: DECLARED_ONLY`): el
  certificado puede salir técnicamente `CERTIFIED`, pero la compuerta de producción NO es PASS (`production_gate` = BLOCK con
  `block_cause: OUTPUTS_NOT_VERIFIED`) y la línea de órdenes sale con código 3. La compuerta tampoco es PASS cuando el recálculo
  falla (`OUTPUT_*`) o falta una salida requerida: solo es PASS con las salidas recalculadas y coincidentes.
- Combinaciones (decisión técnica / `production_gate` / código de salida de la línea de órdenes):
    con `--outputs-dir`, todo en regla ......... CERTIFIED*  / PASS                          / 0  (único caso aprobado)
    sin `--outputs-dir`, todo lo demás en regla . CERTIFIED*  / BLOCK OUTPUTS_NOT_VERIFIED   / 3  (salidas sin verificar)
    cualquier error de evidencia ................ BLOCKED    / BLOCK o PASS (según la causa)  / 1
  (2 queda para los errores de uso de `argparse`.) Quien lea el certificado debe exigir `production_gate.decision != "BLOCK"` y
  `decision != "BLOCKED"`; el código 0 es solo ambas cosas a la vez.
- `validator_version` y `policy_version`: versión de `motor/herramientas/validar_ejecucion.py` y de
  `documentacion/POLITICA_PUBLICABILIDAD.md` con la que se certificó (la línea de órdenes las lee del repositorio).
- Una sola compuerta: la política de ejecución, población y geometría es `estado_produccion.certification_gate`; `certify` la
  recalcula con lo que el estado de producción dejó escrito y no puede certificar lo que esa compuerta bloquea. Lo propio de
  este módulo es el cruce de evidencias (identidades, manifiesto, validación, reconciliación electoral). Quedan dos puntos de
  entrada (el estado de producción y este certificado) y dos diferencias de criterio que ESTE módulo no decide: (i) la auditoría
  geométrica M06 v1 (histórica) se juzga aquí con `_validate_geometric_v1` porque la compuerta actual no admite excepciones
  sin estructura v2; (ii) con v2 este módulo exige además `geometry_sha256` en cada excepción y prohíbe política por `district_id`,
  que la compuerta de producción no exige: igualarlas cambiaría qué estado de producción es PASS (criterio del propietario).
  Límites conocidos (no se tocan): la política inline de ejecución y población sigue duplicada junto a la compuerta (falla
  cerrado), y un nombre de salida con `/` da `OUTPUT_NAME_UNSAFE` mientras `registrar_ejecucion` usa `relative_to(run)`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
import sys as _sys_t220  # noqa: E402
from pathlib import Path as _Path_t220  # noqa: E402
if str(_Path_t220(__file__).resolve().parents[1]) not in _sys_t220.path:
    _sys_t220.path.insert(0, str(_Path_t220(__file__).resolve().parents[1]))
from ddd_core.territorio_ids import mismo_territorio  # noqa: E402  (T-220: id viejo o nuevo)
from herramientas.estado_produccion import certification_gate  # noqa: E402  (la única compuerta de ejecución/población/geometría)

ROOT = Path(__file__).resolve().parents[2]
RUTA_VALIDADOR = ROOT / "motor/herramientas/validar_ejecucion.py"
RUTA_POLITICA = ROOT / "documentacion/POLITICA_PUBLICABILIDAD.md"
SCHEMA = "ddd.technical-certification/1.2"
SELLO_EXCLUIDOS = ("certificate_sha256", "attestation")
SHA256_HEX = re.compile(r"[0-9a-f]{64}")
PASS_STATUSES = {"PASS", "PASS_WITH_EXCEPTIONS"}
CAUSAL_TYPES = {"ATOMIC_MULTIPART", "GOVERNED_BRIDGE"}
GEOMETRIC_V2_SCHEMA = "ddd.geometric-components-audit/2.0"
POPULATION_TARGET_MET = "TARGET_MET"
OUTPUTS_NOT_VERIFIED = "OUTPUTS_NOT_VERIFIED"  # causa de la compuerta: salidas no recalculadas (DECLARED_ONLY), recálculo fallido o salida requerida ausente
DECISIONES = ("BLOCKED", "CERTIFIED", "CERTIFIED_WITH_GOVERNED_EXCEPTIONS")  # tuplas y no conjuntos: `in` no lanza con listas o dicts
VERIFICACIONES = ("DECLARED_ONLY", "RECOMPUTED")
GATE_DECISIONES = ("BLOCK", "PASS", "PASS_WITH_EXCEPTIONS")
ERRORES_DE_SALIDAS = ("OUTPUT_", "MISSING_REQUIRED_OUTPUTS")  # prefijos de los errores que dejan las salidas sin verificar
RC_APROBADO, RC_BLOQUEADO, RC_SALIDAS_SIN_VERIFICAR = 0, 1, 3  # 2 es el de los errores de uso de argparse


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def canonical_json(payload) -> bytes:
    """JSON canónico (claves ordenadas, sin espacios, UTF-8 sin escapar, sin NaN): los bytes que sella `certificate_sha256`."""
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def certificate_digest(certificate: dict) -> str:
    """sha256 del certificado sin `certificate_sha256` ni `attestation` (ver `SELLO_EXCLUIDOS`)."""
    cuerpo = {k: v for k, v in certificate.items() if k not in SELLO_EXCLUIDOS}
    return hashlib.sha256(canonical_json(cuerpo)).hexdigest()


def _incoherencias(c: dict) -> list[str]:
    """Reglas de coherencia interna (ver `verify_certificate`). Nunca lanza: cada campo se comprueba antes de usarse."""
    out: list[str] = []
    decision, errores, verificacion, gate = c.get("decision"), c.get("errors"), c.get("output_verification"), c.get("production_gate")
    decision_ok = decision in DECISIONES
    errores_ok = isinstance(errores, list) and all(isinstance(e, str) for e in errores)
    if not decision_ok:
        out.append("CERTIFICATE_INCOHERENT:decision")
    if not errores_ok:
        out.append("CERTIFICATE_INCOHERENT:errors")
    if decision_ok and errores_ok and (decision == "BLOCKED") != bool(errores):
        out.append("CERTIFICATE_INCOHERENT:decision_errors")
    if verificacion not in VERIFICACIONES:
        out.append("CERTIFICATE_INCOHERENT:output_verification")
    es_dict = isinstance(gate, dict)
    bloquea = es_dict and gate.get("decision") == "BLOCK"
    causa = gate.get("block_cause") if es_dict else None
    if not (es_dict and gate.get("decision") in GATE_DECISIONES and ((isinstance(causa, str) and causa != "") if bloquea else causa is None)):
        out.append("CERTIFICATE_INCOHERENT:production_gate")
        return out
    if errores_ok and causa not in (None, OUTPUTS_NOT_VERIFIED) and causa not in errores:
        out.append("CERTIFICATE_INCOHERENT:gate_cause_not_in_errors")
    sin_verificar = verificacion == "DECLARED_ONLY" or (errores_ok and any(e.startswith(ERRORES_DE_SALIDAS) for e in errores))
    if sin_verificar and not bloquea:
        out.append("CERTIFICATE_INCOHERENT:outputs_not_verified_gate_pass")
    if causa == OUTPUTS_NOT_VERIFIED and not sin_verificar:
        out.append("CERTIFICATE_INCOHERENT:outputs_gate_cause")
    return out


def verify_certificate(certificate) -> list[str]:
    """Comprueba el propio certificado y devuelve SIEMPRE una lista de errores (vacía = válido); nunca lanza, ni con NaN/Infinity ni
    con campos que no son del tipo esperado. Códigos:
    - `CERTIFICATE_NOT_OBJECT`: no es un objeto JSON.
    - `CERTIFICATE_SHA256_MISSING` / `CERTIFICATE_SHA256_MISMATCH`: sello ausente, mal formado o que no coincide con el contenido;
      `CERTIFICATE_NOT_CANONICAL`: el contenido no admite JSON canónico (NaN, Infinity, claves no textuales) y no se puede sellar.
    - `ATTESTATION_NOT_SUPPORTED`: `attestation` distinto de `null` (no existe aún firma real que verificar: texto, dict, número o
      lista allí no es una firma y no debe poder leerse como tal).
    - `CERTIFICATE_INCOHERENT:<regla>`: un sello rehecho no basta; el contenido ha de ser coherente. Reglas (un certificado construido
      por `certify` las cumple siempre):
        decision ........... `decision` es BLOCKED, CERTIFIED o CERTIFIED_WITH_GOVERNED_EXCEPTIONS.
        errors ............. `errors` es una lista de textos.
        decision_errors .... `decision` es BLOCKED si y solo si `errors` no está vacía.
        output_verification  vale DECLARED_ONLY o RECOMPUTED.
        production_gate .... es un objeto con `decision` BLOCK, PASS o PASS_WITH_EXCEPTIONS y `block_cause` texto no vacío si y solo
                             si la decisión es BLOCK (null en los demás casos).
        gate_cause_not_in_errors: una causa de la compuerta distinta de OUTPUTS_NOT_VERIFIED consta también en `errors`.
        outputs_not_verified_gate_pass: con `output_verification` DECLARED_ONLY, o con algún error `OUTPUT_*` o
                             `MISSING_REQUIRED_OUTPUTS`, la compuerta es BLOCK (nunca PASS con salidas sin verificar).
        outputs_gate_cause . la causa OUTPUTS_NOT_VERIFIED solo aparece si las salidas están sin verificar (mismo criterio).
    """
    if not isinstance(certificate, dict):
        return ["CERTIFICATE_NOT_OBJECT"]
    out: list[str] = []
    if certificate.get("attestation") is not None:
        out.append("ATTESTATION_NOT_SUPPORTED")
    declarado = certificate.get("certificate_sha256")
    if not isinstance(declarado, str) or not SHA256_HEX.fullmatch(declarado):
        out.append("CERTIFICATE_SHA256_MISSING")
    else:
        try:
            if declarado != certificate_digest(certificate):
                out.append("CERTIFICATE_SHA256_MISMATCH")
        except (ValueError, TypeError, RecursionError):  # NaN/Infinity, claves no textuales o anidamiento excesivo: no se puede sellar
            out.append("CERTIFICATE_NOT_CANONICAL")
    return out + _incoherencias(certificate)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for bloque in iter(lambda: fh.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def _read_version(path: Path, patron: str) -> str:
    encontrada = re.search(patron, Path(path).read_text(encoding="utf-8"), re.MULTILINE)
    if not encontrada:
        raise ValueError(f"{path}: no declara versión")
    return encontrada.group(1)


def read_validator_version(path: Path = RUTA_VALIDADOR) -> str:
    """Versión de `motor/herramientas/validar_ejecucion.py` (la línea de versión de su cabecera)."""
    return _read_version(path, r"^VERSIÓN:\s*(\d+\.\d+\.\d+)\s*$")


def read_policy_version(path: Path = RUTA_POLITICA) -> str:
    """Versión de `documentacion/POLITICA_PUBLICABILIDAD.md` (línea `**Versión:**`)."""
    return _read_version(path, r"^\*\*Versión:\*\*\s*(\d+\.\d+\.\d+)\s*$")


def _verify_output_files(outputs_dir: Path, declared: dict) -> tuple[dict, list[str]]:
    """Recalcula el sha256 de cada salida requerida: (sha256 recalculados, errores). Un nombre con ruta no se sigue."""
    base, recalculated, errors = Path(outputs_dir), {}, []
    for name, sha in declared.items():
        if name in ("", ".", "..") or name != Path(name).name or "\\" in name:
            errors.append(f"OUTPUT_NAME_UNSAFE:{name}")
            continue
        fichero = base / name
        if not fichero.is_file():
            errors.append(f"OUTPUT_FILE_MISSING:{name}")
            continue
        recalculated[name] = sha256_file(fichero)
        if sha != recalculated[name]:
            errors.append(f"OUTPUT_SHA256_MISMATCH:{name}")
    return recalculated, errors


def _contains_district_policy(value, *, root=True) -> bool:
    """Detecta política por district_id, sin confundir filas factuales del informe.

    En v2 district_id identifica el distrito auditado y es dato, no autorización.
    Solo se inspeccionan campos que declaran política/configuración embebida.
    """
    if not isinstance(value, dict):
        return False
    for key in ("policy", "policies", "geometric_policy", "allowed_disconnected_districts"):
        if key in value:
            payload = value[key]
            text = json.dumps(payload, sort_keys=True)
            if "district_id" in text or key == "allowed_disconnected_districts":
                return True
    return False


def _validate_geometric_v2(audit: dict) -> list[str]:
    errors: list[str] = []
    if _contains_district_policy(audit):
        errors.append("GEOMETRIC_EXCEPTION_NOT_PROVEN")

    districts = audit.get("districts")
    if not isinstance(districts, list):
        return ["GEOMETRIC_EXCEPTION_NOT_PROVEN"]
    exception_rows = [row for row in districts if row.get("decision") == "PASS_WITH_EXCEPTIONS"]
    if int(audit.get("governed_exceptions", -1)) != len(exception_rows):
        errors.append("GEOMETRIC_EXCEPTION_NOT_PROVEN")

    for row in exception_rows:
        causes = row.get("causal_exceptions")
        if not isinstance(causes, list) or not causes:
            errors.append("GEOMETRIC_EXCEPTION_NOT_PROVEN")
            continue
        if row.get("unexplained_components") not in ([], None):
            errors.append("GEOMETRIC_EXCEPTION_NOT_PROVEN")
        if not row.get("geometry_sha256"):
            errors.append("GEOMETRIC_EXCEPTION_NOT_PROVEN")
        for cause in causes:
            if cause.get("type") not in CAUSAL_TYPES:
                errors.append("GEOMETRIC_EXCEPTION_NOT_PROVEN")
                continue
            if not cause.get("components") or len(cause.get("components") or []) < 2:
                errors.append("GEOMETRIC_EXCEPTION_NOT_PROVEN")
            if not cause.get("geometry_sha256"):
                errors.append("GEOMETRIC_EXCEPTION_NOT_PROVEN")
            if cause.get("type") == "ATOMIC_MULTIPART":
                if not cause.get("sections"):
                    errors.append("GEOMETRIC_EXCEPTION_NOT_PROVEN")
            else:
                if len(cause.get("endpoints") or []) != 2 or not cause.get("contract_sha256"):
                    errors.append("GEOMETRIC_EXCEPTION_NOT_PROVEN")
                if not cause.get("source"):
                    errors.append("GEOMETRIC_EXCEPTION_NOT_PROVEN")
    for row in districts:
        if row.get("decision") == "BLOCK" or row.get("unexplained_components"):
            errors.append("GEOMETRIC_EXCEPTION_NOT_PROVEN")
    return errors


def _validate_geometric_v1(audit: dict) -> list[str]:
    """Compatibilidad explícita con el contrato M06 v1 ya certificado."""
    errors: list[str] = []
    governed = int(audit.get("governed_exceptions", 0))
    if governed:
        governed_rows = [row for row in audit.get("districts", []) if row.get("status") == "GOVERNED_EXCEPTION"]
        if len(governed_rows) != governed or any(
            not row.get("policy_applied") or not row.get("atomic_multipart_cause_proven")
            for row in governed_rows
        ):
            errors.append("GEOMETRIC_EXCEPTION_NOT_PROVEN")
    return errors


def certify(
    decision: dict,
    status: dict,
    audit: dict,
    manifest: dict,
    validation: dict,
    reconciliation: dict,
    *,
    source_commit: str,
    workflow_run_id: str,
    outputs_dir: Path | str | None = None,
    validator_version: str | None = None,
    policy_version: str | None = None,
) -> dict:
    errors: list[str] = []
    territory = status.get("territory_id")
    run_id = status.get("run_id")

    if decision.get("decision") != "ADMITTED" or decision.get("production_authorization") != "AUTHORIZED":
        errors.append("CONTRACT_NOT_AUTHORIZED")
    if not territory or not mismo_territorio(str(decision.get("territory_id") or ""), str(territory)):
        errors.append("TERRITORY_ID_MISMATCH")
    if not run_id or manifest.get("run_id") != run_id or validation.get("run_id") != run_id:
        errors.append("RUN_ID_MISMATCH")
    if status.get("from_stage") != "M01" or status.get("to_stage") != "M08":
        errors.append("INCOMPLETE_STAGE_RANGE")
    if status.get("execution_outcome") != "success":
        errors.append("EXECUTION_FAILED")
    if status.get("decision") not in PASS_STATUSES:
        errors.append("PRODUCTION_NOT_PASSED")

    population_decision = status.get("population_decision")
    population_target_required = bool(status.get("population_target_required", False))
    # Una sola compuerta (M-A4CERT-10): ejecución, población y geometría las decide `certification_gate`, recalculada con lo que
    # el estado de producción dejó escrito; este certificado no puede aceptar lo que esa compuerta bloquea. Con auditoría v1
    # (histórica) la parte geométrica de la compuerta no se aplica (la juzga `_validate_geometric_v1`, ver el docstring del módulo).
    geometria_v2 = audit.get("schema") == GEOMETRIC_V2_SCHEMA
    gate_decision, gate_cause = certification_gate(
        execution_outcome=status.get("execution_outcome"),
        population=status,
        geometric_outcome=(status.get("geometric_outcome") or ("success" if audit.get("decision") in PASS_STATUSES else "missing"))
        if geometria_v2 else "success",
        geometric_decision=(status.get("geometric_decision") or audit.get("decision")) if geometria_v2 else "PASS",
        geometric_audit=audit,
        population_target_required=population_target_required,
    )
    if gate_cause:
        errors.append(gate_cause)
    if population_decision == "HARD_BLOCK":
        errors.append("POPULATION_HARD_BLOCK")
    if status.get("population_hard_constraints_after") != 0:
        errors.append("POPULATION_HARD_CONSTRAINTS")
    if population_target_required:
        if population_decision != POPULATION_TARGET_MET:
            errors.append("POPULATION_TARGET_NOT_MET")
        if status.get("population_outliers_after") != 0:
            errors.append("POPULATION_OUTLIERS_REMAIN")

    if validation.get("estado") != "PASS" or validation.get("failures"):
        errors.append("TERRITORIAL_VALIDATION_FAILED")
    if validation.get("expected_districts") != validation.get("districts_found"):
        errors.append("DISTRICT_COUNT_MISMATCH")
    if audit.get("decision") not in PASS_STATUSES:
        errors.append("GEOMETRIC_AUDIT_FAILED")
    if audit.get("blocked_districts") or audit.get("policy_mismatches") or audit.get("contract_blockers"):
        errors.append("UNGOVERNED_GEOMETRIC_BLOCK")

    if audit.get("schema") == GEOMETRIC_V2_SCHEMA:
        errors.extend(_validate_geometric_v2(audit))
    else:
        errors.extend(_validate_geometric_v1(audit))

    if reconciliation.get("status") not in {"PASS", "PASS_WITH_DECLARED_EXCEPTIONS", "PASS_WITH_UNDECLARED_LOSS"}:
        errors.append("ELECTORAL_RECONCILIATION_FAILED")
    if reconciliation.get("errors"):
        errors.append("ELECTORAL_RECONCILIATION_ERRORS")
    if reconciliation.get("input_votes") != (
        reconciliation.get("assigned_votes", 0) + reconciliation.get("unassigned_votes", 0)
    ):
        errors.append("ELECTORAL_VOTE_IDENTITY_FAILED")
    outputs = manifest.get("outputs") or {}
    required_suffixes = (
        "_m06_distritos.geojson.zip",
        "_m07_reconciliacion.json",
        "_m08_distritos_resultados.geojson.zip",
    )
    selected_outputs = {
        suffix: next((name for name in outputs if name.endswith(suffix)), None)
        for suffix in required_suffixes
    }
    missing = [suffix for suffix, name in selected_outputs.items() if name is None]
    if missing:
        errors.append("MISSING_REQUIRED_OUTPUTS:" + ",".join(missing))
    declared_sha256 = {
        name: (outputs[name] if isinstance(outputs[name], dict) else {}).get("sha256")
        for name in selected_outputs.values() if name is not None
    }
    output_sha256, output_verification, output_errors = dict(declared_sha256), "DECLARED_ONLY", []
    if outputs_dir is not None:
        recalculated, output_errors = _verify_output_files(Path(outputs_dir), declared_sha256)
        errors.extend(output_errors)
        output_sha256, output_verification = {**declared_sha256, **recalculated}, "RECOMPUTED"
    # La compuerta única tampoco es PASS con las salidas sin verificar (H-A4CERT-09): no se recalcularon (DECLARED_ONLY), el
    # recálculo falló o falta una salida requerida. No se añade a `errors`: la decisión técnica es la de siempre; quien lea la
    # compuerta (o el código de salida 3 de la línea de órdenes) no puede tomar por aprobado un certificado así.
    if gate_cause is None and (output_verification != "RECOMPUTED" or output_errors or missing):
        gate_decision, gate_cause = "BLOCK", OUTPUTS_NOT_VERIFIED
    if not re.fullmatch(r"[0-9a-f]{40}", source_commit):
        errors.append("INVALID_SOURCE_COMMIT")

    errors = list(dict.fromkeys(errors))
    governed = int(audit.get("governed_exceptions", 0))
    certification = "BLOCKED"
    if not errors:
        certification = "CERTIFIED_WITH_GOVERNED_EXCEPTIONS" if (
            status.get("decision") == "PASS_WITH_EXCEPTIONS"
            or audit.get("decision") == "PASS_WITH_EXCEPTIONS"
            or reconciliation.get("status") in {"PASS_WITH_DECLARED_EXCEPTIONS", "PASS_WITH_UNDECLARED_LOSS"}
        ) else "CERTIFIED"

    certificate = {
        "schema": SCHEMA,
        "decision": certification,
        "territory_id": territory,
        "production_run_id": run_id,
        "workflow_run_id": str(workflow_run_id),
        "source_commit": source_commit,
        "contract_sha256": (decision.get("contract") or {}).get("contract_sha256"),
        "stage_range": {"from": status.get("from_stage"), "to": status.get("to_stage")},
        "population": {
            "decision": population_decision,
            "target_required": population_target_required,
            "repair_result": status.get("population_repair_result"),
            "outliers_after": status.get("population_outliers_after"),
            "hard_constraints_after": status.get("population_hard_constraints_after"),
        },
        "districts": {
            "expected": validation.get("expected_districts"),
            "observed": validation.get("districts_found"),
            "connected": audit.get("connected_districts"),
            "governed_exceptions": governed,
            "blocked": audit.get("blocked_districts"),
        },
        "electoral_reconciliation": {
            "status": reconciliation.get("status"),
            "input_votes": reconciliation.get("input_votes"),
            "assigned_votes": reconciliation.get("assigned_votes"),
            "unassigned_votes": reconciliation.get("unassigned_votes"),
        },
        "output_sha256": output_sha256,
        "output_verification": output_verification,
        "production_gate": {"decision": gate_decision, "block_cause": gate_cause, "geometry_in_gate": geometria_v2},
        "validator_version": validator_version,
        "policy_version": policy_version,
        "errors": errors,
        "publication": {
            "status": "BLOCKED",
            "reason": "La certificación técnica no sustituye la política P01-P09/G01-G04.",
        },
        "attestation": None,
    }
    certificate["certificate_sha256"] = certificate_digest(certificate)
    return certificate


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--decision", type=Path, required=True)
    parser.add_argument("--production-status", type=Path, required=True)
    parser.add_argument("--geometric-audit", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--validation", type=Path, required=True)
    parser.add_argument("--reconciliation", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--workflow-run-id", required=True)
    parser.add_argument("--outputs-dir", type=Path, default=None,
                        help="directorio con las salidas del manifiesto: se recalcula su sha256 (sin él solo consta lo declarado)")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = certify(
        load(args.decision), load(args.production_status), load(args.geometric_audit),
        load(args.manifest), load(args.validation), load(args.reconciliation),
        source_commit=args.source_commit, workflow_run_id=args.workflow_run_id,
        outputs_dir=args.outputs_dir, validator_version=read_validator_version(), policy_version=read_policy_version(),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(result["decision"])
    if result["decision"] == "BLOCKED":
        raise SystemExit(RC_BLOQUEADO)
    if result["production_gate"]["decision"] == "BLOCK":
        print(f"AVISO: compuerta de producción en BLOCK ({result['production_gate']['block_cause']}): las salidas no se han recalculado; "
              "pasa --outputs-dir. Código de salida 3.", file=_sys_t220.stderr)
        raise SystemExit(RC_SALIDAS_SIN_VERIFICAR)
    raise SystemExit(RC_APROBADO)


if __name__ == "__main__":
    main()
