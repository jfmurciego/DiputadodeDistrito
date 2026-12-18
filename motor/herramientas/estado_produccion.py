#!/usr/bin/env python3
"""Construye un estado durable separando certificación territorial de despliegue."""
from __future__ import annotations

import argparse
import json
import math
import sys

import yaml
from pathlib import Path
from typing import Any

# Permite ejecutar este entrypoint directamente (`python motor/herramientas/estado_produccion.py`)
# desde la raíz del repositorio, igual que hace GitHub Actions. Python sitúa
# `motor/herramientas/` en sys.path en ese modo, no la raíz que contiene motor/ddd_core/.
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "motor") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "motor"))

from ddd_core.config import load_params_yaml

TARGET_MET = "TARGET_MET"
TARGET_IMPROVED_NOT_MET = "TARGET_IMPROVED_NOT_MET"
TARGET_NOT_MET = "TARGET_NOT_MET"
HARD_BLOCK = "HARD_BLOCK"
GEOMETRIC_PASS = {"PASS", "PASS_WITH_EXCEPTIONS"}
CAUSAL_TYPES = {"ATOMIC_MULTIPART", "GOVERNED_BRIDGE"}
POPULATION_REPAIR = "POPULATION_REPAIR"
SWAP_POLISH = "SWAP_POLISH"
BASE_M05 = "BASE_M05"
MOTOR2_P30 = "MOTOR2_P30"
MOTORES = ("m05", "motor2")
P30_ESTADOS_VALIDOS = {"P30_GANA_CANONICO", "P30_GANA_OTRO_PLAN"}
# `structural_status` del diagnóstico M06: «PASS» es el literal de M06 ≤ 7.2.5 (diagnósticos ya generados); «MATERIALIZED» lo emite
# M06 ≥ 7.2.6 junto con `checks_run` (lo que comprobó de verdad). Ninguno de los dos prueba contigüidad ni disciplina municipal.
M06_ESTRUCTURAL_ACEPTADO = ("PASS", "MATERIALIZED")


def _m05_report_path(params: Path, run_id: str | None = None) -> Path:
    """Resuelve la evidencia M05 con el run solicitado, sin depender de DDD_RUN_ID del proceso."""
    params = params.expanduser().resolve()
    raw = yaml.safe_load(params.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        raise ValueError("El YAML debe tener un objeto raíz")
    s5 = (raw.get("modulos", {}) or {}).get("modulo_05_optimizar_distritos") or raw.get("step5_optimize_swaps") or {}
    value = s5.get("out_report")
    if not value:
        raise ValueError("M05 no declara out_report")
    return _render_output_path(params, raw, value, run_id)


def _render_output_path(params: Path, raw_cfg: dict, value: str, run_id: str | None) -> Path:
    meta = raw_cfg.get("meta") or {}
    run_name = meta.get("run_name", params.stem)
    year_raw = meta.get("year")
    if year_raw in (None, ""):
        raise ValueError("meta.year (edición DDD) ausente")
    year = int(year_raw)
    population_year = meta.get("source_population_year")
    section_year = meta.get("source_section_year")
    effective_run_id = run_id or meta.get("run_id") or "local"
    io_cfg = raw_cfg.get("io", {}) or {}
    project_root = (io_cfg.get("project_root", {}) or {}).get("path", "")
    root = params.parent.resolve()
    if project_root:
        p = Path(str(project_root)).expanduser()
        root = p.resolve() if p.is_absolute() else (params.parent / p).resolve()
    rendered = str(value).format(
        year=year,
        population_year=population_year if population_year not in (None, "") else "",
        section_year=section_year if section_year not in (None, "") else "",
        run_name=run_name,
        run_id=effective_run_id,
    )
    path = Path(rendered).expanduser()
    return path if path.is_absolute() else (root / path).resolve()


def _m06_diagnostic_path(params: Path, run_id: str | None = None) -> Path | None:
    """Resuelve sólo diagnósticos M06 declarados explícitamente por el contrato.

    Los contratos anteriores a este campo siguen usando la evidencia M05; no se
    les atribuye por inferencia un artefacto M06 obligatorio.
    """
    params = params.expanduser().resolve()
    raw = yaml.safe_load(params.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        raise ValueError("El YAML debe tener un objeto raíz")
    s6 = (raw.get("modulos", {}) or {}).get("modulo_06_consolidar_distritos") or raw.get("step6_export_final") or {}
    value = s6.get("out_diagnostic_json")
    if not value:
        return None
    return _render_output_path(params, raw, value, run_id)


def _load_m06_population_evidence(params: Path, run_id: str) -> dict | None:
    try:
        path = _m06_diagnostic_path(params, run_id)
    except Exception as exc:
        return {
            "m06_population_diagnostic_status": "INVALID_PATH",
            "m06_population_diagnostic_path": None,
            "m06_population_diagnostic_error": f"{type(exc).__name__}: {exc}",
        }
    if path is None:
        return None
    if not path.exists():
        return {
            "m06_population_diagnostic_status": "MISSING",
            "m06_population_diagnostic_path": path.as_posix(),
            "m06_population_diagnostic_error": f"FileNotFoundError: diagnóstico M06 declarado y ausente: {path}",
        }
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {
            "m06_population_diagnostic_status": "INVALID_CONTENT",
            "m06_population_diagnostic_path": path.as_posix(),
            "m06_population_diagnostic_error": f"{type(exc).__name__}: {exc}",
        }
    try:
        hard = int(payload["hard_population_violations"])
        if hard < 0:
            raise ValueError("hard_population_violations negativo")
        structural = str(payload.get("structural_status") or "")
        conformance = str(payload.get("population_conformance") or "")
        checks_run = payload.get("checks_run")
        if structural == "MATERIALIZED" and not (
            isinstance(checks_run, list) and checks_run and all(isinstance(c, str) and c for c in checks_run)
        ):
            raise ValueError("structural_status MATERIALIZED sin checks_run (lista no vacía de comprobaciones)")
    except Exception as exc:
        return {
            "m06_population_diagnostic_status": "INVALID_CONTENT",
            "m06_population_diagnostic_path": path.as_posix(),
            "m06_population_diagnostic_error": f"{type(exc).__name__}: {exc}",
        }
    evidence = {
        "m06_population_diagnostic_status": "VALID",
        "m06_population_diagnostic_path": path.as_posix(),
        "m06_population_diagnostic_error": None,
        "m06_structural_status": structural,
        "m06_population_conformance": conformance,
        "m06_hard_population_violations": hard,
        "m06_population_violations": payload.get("violations") or [],
    }
    # M06 ≥ 7.2.6: se copia tal cual lo que declara (solo si está), para que el estado diga qué se comprobó y cuántos distritos
    # quedan fuera de la tolerancia. Es información: ninguna de las dos claves interviene en la decisión.
    for source, target in (("checks_run", "m06_checks_run"), ("tolerance_conformance", "m06_tolerance_conformance")):
        if source in payload:
            evidence[target] = payload[source]
    return evidence


def _merge_m06_population_evidence(population: dict, m06: dict | None) -> dict:
    if not m06:
        return population
    merged = dict(population)
    merged.update(m06)
    if m06.get("m06_population_diagnostic_status") != "VALID":
        diagnostic_status = str(m06.get("m06_population_diagnostic_status") or "INVALID_CONTENT")
        merged.update(
            population_outcome="failure",
            population_decision=HARD_BLOCK,
            population_evidence_source="M06_DIAGNOSTIC",
            population_evidence_status=diagnostic_status,
            population_evidence_path=m06.get("m06_population_diagnostic_path"),
            population_evidence_error=m06.get("m06_population_diagnostic_error"),
        )
        return merged
    if m06.get("m06_structural_status") not in M06_ESTRUCTURAL_ACEPTADO:
        merged.update(
            population_outcome="failure",
            population_decision=HARD_BLOCK,
            population_evidence_status="INVALID_CONTENT",
            population_evidence_error="M06 no declara integridad estructural (" + " o ".join(M06_ESTRUCTURAL_ACEPTADO) + ")",
        )
        return merged

    hard = int(m06.get("m06_hard_population_violations", 0))
    merged["population_hard_constraints_after"] = hard
    if population.get("population_evidence_source") == MOTOR2_P30:
        # Con motor2 la fuente sigue siendo el P30; el diagnóstico M06 del plan rehecho consta aparte y manda en las duras.
        merged["population_hard_constraints_source"] = "M06_DIAGNOSTIC"
    else:
        merged["population_evidence_source"] = "M06_DIAGNOSTIC"
    merged["population_evidence_status"] = "VALID"
    merged["population_evidence_error"] = None
    if hard:
        merged["population_decision"] = HARD_BLOCK
    return merged


def _objective_pair(container: dict, *, before_key: str, after_key: str, indexes: tuple[int, int, int]):
    before = container.get(before_key)
    after = container.get(after_key)
    needed = max(indexes) + 1
    if not isinstance(before, (list, tuple)) or not isinstance(after, (list, tuple)):
        return None
    if len(before) < needed or len(after) < needed:
        return None
    try:
        values_before = [float(before[i]) for i in indexes]
        values_after = [float(after[i]) for i in indexes]
    except (TypeError, ValueError, OverflowError):
        return None
    if not all(math.isfinite(v) and v >= 0 for v in values_before + values_after):
        return None
    hard_before, outliers_before, max_before = values_before
    hard_after, outliers_after, max_after = values_after
    if any(not float(v).is_integer() for v in (hard_before, outliers_before, hard_after, outliers_after)):
        return None
    return {
        "hard_before": int(hard_before),
        "outliers_before": int(outliers_before),
        "max_before": float(max_before),
        "hard_after": int(hard_after),
        "outliers_after": int(outliers_after),
        "max_after": float(max_after),
    }


def _repair_result(repair) -> str:
    if not isinstance(repair, dict):
        return "NOT_APPLICABLE"
    if not bool(repair.get("enabled", False)):
        return "DISABLED"
    return str(repair.get("result") or "UNKNOWN")


def _population_failure(*, status: str, path: str | None, error: str | None, source: str | None = None) -> dict:
    return {
        "population_outcome": "failure",
        "population_decision": HARD_BLOCK,
        "population_evidence_source": source,
        "population_evidence_status": status,
        "population_evidence_path": path,
        "population_evidence_error": error,
        "population_repair_result": "NOT_VERIFIABLE",
        "population_outliers_before": None,
        "population_outliers_after": None,
        "population_max_deviation_before": None,
        "population_max_deviation_after": None,
        "population_termination_reason": None,
        "population_baseline_restored": False,
        "population_hard_constraints_before": None,
        "population_hard_constraints_after": None,
    }


def population_dimension(m05_report: dict) -> dict:
    """Normaliza evidencia poblacional M05 sin modificar ni reinterpretar el algoritmo."""
    repair = m05_report.get("population_repair")
    repair_result = _repair_result(repair)
    selected = None
    source = None

    if isinstance(repair, dict) and bool(repair.get("enabled", False)):
        selected = _objective_pair(
            repair,
            before_key="objective_before",
            after_key="objective_after",
            indexes=(0, 1, 2),
        )
        if selected is not None:
            source = POPULATION_REPAIR

    if selected is None:
        swap = m05_report.get("swap_polish")
        if isinstance(swap, dict):
            selected = _objective_pair(
                swap,
                before_key="objective_start",
                after_key="objective_final",
                indexes=(0, 2, 3),
            )
            if selected is not None:
                source = SWAP_POLISH

    if selected is None:
        selected = _objective_pair(
            m05_report,
            before_key="objective_start",
            after_key="objective_final",
            indexes=(0, 2, 3),
        )
        if selected is not None:
            source = BASE_M05

    if selected is None:
        return _population_failure(status="INVALID_CONTENT", path=None, error="M05 no contiene objetivos poblacionales verificables") | {
            "population_repair_result": repair_result,
        }

    hard_before = selected["hard_before"]
    outliers_before = selected["outliers_before"]
    max_before = selected["max_before"]
    hard_after = selected["hard_after"]
    outliers_after = selected["outliers_after"]
    max_after = selected["max_after"]

    if hard_after != 0:
        decision = HARD_BLOCK
    elif outliers_after == 0:
        decision = TARGET_MET
    elif outliers_after < outliers_before or max_after < max_before:
        decision = TARGET_IMPROVED_NOT_MET
    else:
        decision = TARGET_NOT_MET

    return {
        "population_outcome": "success",
        "population_decision": decision,
        "population_evidence_source": source,
        "population_evidence_status": "VALID",
        "population_evidence_path": None,
        "population_evidence_error": None,
        "population_repair_result": repair_result,
        "population_outliers_before": outliers_before,
        "population_outliers_after": outliers_after,
        "population_max_deviation_before": max_before,
        "population_max_deviation_after": max_after,
        "population_termination_reason": repair.get("termination_reason") if source == POPULATION_REPAIR and isinstance(repair, dict) else None,
        "population_baseline_restored": bool(repair.get("baseline_restored", False)) if source == POPULATION_REPAIR and isinstance(repair, dict) else False,
        "population_hard_constraints_before": hard_before,
        "population_hard_constraints_after": hard_after,
    }


def _load_population_evidence(params: Path, run_id: str) -> dict:
    try:
        report_path = _m05_report_path(params, run_id)
    except Exception as exc:
        return _population_failure(status="UNDECLARED", path=None, error=f"{type(exc).__name__}: {exc}")

    path_text = report_path.as_posix()
    try:
        raw = report_path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        return _population_failure(status="MISSING", path=path_text, error=f"{type(exc).__name__}: {exc}")
    except OSError as exc:
        return _population_failure(status="UNREADABLE", path=path_text, error=f"{type(exc).__name__}: {exc}")

    try:
        report = json.loads(raw)
    except json.JSONDecodeError as exc:
        return _population_failure(status="INVALID_JSON", path=path_text, error=f"{type(exc).__name__}: {exc}")
    if not isinstance(report, dict):
        return _population_failure(status="INVALID_CONTENT", path=path_text, error="M05 debe ser un objeto JSON")

    result = population_dimension(report)
    result["population_evidence_path"] = path_text
    if result["population_outcome"] == "success":
        result["population_evidence_status"] = "VALID"
        result["population_evidence_error"] = None
    elif not result.get("population_evidence_error"):
        result["population_evidence_error"] = "M05 no contiene objetivos poblacionales verificables"
    return result


def _p30_invalid(path: str, error: str) -> dict:
    return _population_failure(status="INVALID_CONTENT", path=path, error=error, source=MOTOR2_P30)


def _sha256_file(path: Path) -> str:
    import hashlib  # noqa: PLC0415
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _m06_composition_path(params: Path, run_id: str) -> Path | None:
    raw = yaml.safe_load(params.expanduser().resolve().read_text(encoding="utf-8")) or {}
    s6 = (raw.get("modulos", {}) or {}).get("modulo_06_consolidar_distritos") or raw.get("step6_export_final") or {}
    value = s6.get("out_composition_csv")
    return _render_output_path(params.expanduser().resolve(), raw, value, run_id) if value else None


def motor2_population_dimension(p30: dict) -> dict:
    """Evidencia poblacional del plan GANADOR del motor 2 (P30.json); antes = canónico del run, después = ganador."""
    metricas = p30.get("metricas") if isinstance(p30.get("metricas"), dict) else {}
    pares = {}
    for clave in ("canonico", "ganador"):
        m = metricas.get(clave)
        if not isinstance(m, dict):
            return {"error": f"P30 sin metricas.{clave}"}
        try:
            fuera = m["fuera_tolerancia"]
            duras = m["violaciones_duras"]
            desvio = float(m["desvio_max"])
            for nombre, valor in (("fuera_tolerancia", fuera), ("violaciones_duras", duras)):
                if isinstance(valor, bool) or not isinstance(valor, int) or valor < 0:
                    raise ValueError(f"{nombre} no es un entero >= 0")
            if not math.isfinite(desvio) or desvio < 0:
                raise ValueError("desvio_max no es finito >= 0")
        except (KeyError, TypeError, ValueError) as exc:
            return {"error": f"P30 metricas.{clave} inválidas: {type(exc).__name__}: {exc}"}
        pares[clave] = (int(fuera), desvio, int(duras))
    (outliers_before, max_before, hard_before), (outliers_after, max_after, hard_after) = pares["canonico"], pares["ganador"]
    # Las violaciones duras del ganador salen del P30 (evaluar del certificador); el diagnóstico M06 del plan rehecho,
    # si el contrato lo declara, se fusiona después y manda.
    if hard_after != 0:
        decision = HARD_BLOCK
    elif outliers_after == 0:
        decision = TARGET_MET
    elif outliers_after < outliers_before or max_after < max_before:
        decision = TARGET_IMPROVED_NOT_MET
    else:
        decision = TARGET_NOT_MET
    return {
        "population_outcome": "success",
        "population_decision": decision,
        "population_evidence_source": MOTOR2_P30,
        "population_evidence_status": "VALID",
        "population_evidence_path": None,
        "population_evidence_error": None,
        "population_repair_result": "NOT_APPLICABLE",
        "population_outliers_before": outliers_before,
        "population_outliers_after": outliers_after,
        "population_max_deviation_before": max_before,
        "population_max_deviation_after": max_after,
        "population_termination_reason": None,
        "population_baseline_restored": False,
        "population_hard_constraints_before": hard_before,
        "population_hard_constraints_after": hard_after,
        "motor": "motor2",
        "motor2_ganador": p30.get("ganador"),
        "motor2_estado": p30.get("estado"),
        "motor2_huella_resultado": p30.get("huella_resultado"),
        "motor2_secciones_cambiadas": p30.get("secciones_cambiadas"),
    }


def _load_motor2_population_evidence(params: Path, run_id: str, runs_dir: Path) -> dict:
    """Con motor=motor2 la certificación lee el ganador del P30; cualquier hueco falla cerrado (nunca el M05)."""
    path = Path(runs_dir) / "p30_motor2" / "P30.json"
    path_text = path.as_posix()
    try:
        p30 = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        return _population_failure(status="MISSING", path=path_text, error=f"{type(exc).__name__}: {exc}", source=MOTOR2_P30)
    except (OSError, json.JSONDecodeError) as exc:
        return _p30_invalid(path_text, f"{type(exc).__name__}: {exc}")
    if not isinstance(p30, dict):
        return _p30_invalid(path_text, "P30 debe ser un objeto JSON")
    if p30.get("valido") is not True or p30.get("estado") not in P30_ESTADOS_VALIDOS or p30.get("estado_ganador") != "VALIDO":
        return _p30_invalid(path_text, f"P30 sin ganador válido: estado={p30.get('estado')} valido={p30.get('valido')}")
    # La composición M06 certificada debe ser la del ganador: la verificada tras rehacer M06 si gana otro plan, o la
    # canónica con la que compitió el P30 si gana el canónico.
    if p30.get("rehacer_m06"):
        verif = p30.get("verificacion_m06") if isinstance(p30.get("verificacion_m06"), dict) else {}
        if verif.get("igual_al_ganador") is not True:
            return _p30_invalid(path_text, "P30_M06_NO_ES_EL_GANADOR: el M06 rehecho no está verificado como el plan ganador")
        if p30.get("m05_restaurada") is not True:
            return _p30_invalid(path_text, "P30_M05_NO_RESTAURADA")
        esperado, que = verif.get("composicion_sha256"), "verificada como ganadora"
    else:
        esperado, que = p30.get("composicion_m06_sha256"), "canónica con la que compitió"
    if not esperado:
        return _p30_invalid(path_text, f"P30 sin sha256 de la composición M06 {que}")
    try:
        composicion = _m06_composition_path(params, run_id)
    except Exception as exc:  # noqa: BLE001
        return _p30_invalid(path_text, f"composición M06 no resoluble: {type(exc).__name__}: {exc}")
    if composicion is None or not composicion.is_file():
        return _p30_invalid(path_text, f"composición M06 ausente: {composicion}")
    if _sha256_file(composicion) != esperado:
        return _p30_invalid(path_text, f"la composición M06 certificada no es la {que} en el P30")
    result = motor2_population_dimension(p30)
    if "error" in result:
        return _p30_invalid(path_text, result["error"])
    result["population_evidence_path"] = path_text
    return result


def load_population_evidence(params: Path, run_id: str, *, motor: str = "m05", runs_dir: Path | None = None) -> dict:
    if motor not in MOTORES:
        raise ValueError(f"motor desconocido: {motor} ({' | '.join(MOTORES)})")
    if motor == "motor2":
        if runs_dir is None:
            raise ValueError("motor2 exige --runs-dir (donde está p30_motor2/P30.json)")
        return _load_motor2_population_evidence(params, run_id, runs_dir)
    return _load_population_evidence(params, run_id)


def geometric_exceptions_causally_governed(audit: dict) -> bool:
    if audit.get("decision") == "PASS":
        return not audit.get("blocked_districts") and not audit.get("policy_mismatches") and not audit.get("contract_blockers")
    if audit.get("decision") != "PASS_WITH_EXCEPTIONS":
        return False
    if audit.get("blocked_districts") or audit.get("policy_mismatches") or audit.get("contract_blockers"):
        return False
    districts = audit.get("districts")
    if not isinstance(districts, list):
        return False
    exception_rows = [row for row in districts if row.get("decision") == "PASS_WITH_EXCEPTIONS"]
    if int(audit.get("governed_exceptions", -1)) != len(exception_rows):
        return False
    for row in exception_rows:
        causes = row.get("causal_exceptions")
        if not isinstance(causes, list) or not causes or row.get("unexplained_components") not in ([], None):
            return False
        for cause in causes:
            if cause.get("type") not in CAUSAL_TYPES:
                return False
            if not cause.get("components") or len(cause.get("components") or []) < 2:
                return False
            if cause.get("type") == "ATOMIC_MULTIPART":
                if not cause.get("sections"):
                    return False
            elif len(cause.get("endpoints") or []) != 2 or not cause.get("contract_sha256") or not cause.get("source"):
                return False
    return True


def certification_gate(*, execution_outcome: str, population: dict, geometric_outcome: str, geometric_decision: str, geometric_audit: dict, population_target_required: bool = False) -> tuple[str, str | None]:
    if execution_outcome != "success":
        return "BLOCK", "EXECUTION_FAILED"
    if population.get("population_outcome") != "success":
        evidence_status = population.get("population_evidence_status")
        evidence_source = population.get("population_evidence_source")
        if evidence_source == MOTOR2_P30:
            if evidence_status == "MISSING":
                return "BLOCK", "P30_POPULATION_EVIDENCE_MISSING"
            return "BLOCK", "P30_POPULATION_EVIDENCE_INVALID"
        if evidence_source == "M06_DIAGNOSTIC":
            if evidence_status == "MISSING":
                return "BLOCK", "M06_POPULATION_EVIDENCE_MISSING"
            return "BLOCK", "M06_POPULATION_EVIDENCE_INVALID"
        if evidence_status == "MISSING":
            return "BLOCK", "M05_POPULATION_EVIDENCE_MISSING"
        if evidence_status == "UNDECLARED":
            return "BLOCK", "M05_POPULATION_EVIDENCE_UNDECLARED"
        return "BLOCK", "M05_POPULATION_EVIDENCE_INVALID"
    if population.get("population_decision") == HARD_BLOCK:
        return "BLOCK", "POPULATION_HARD_BLOCK"
    if population.get("population_hard_constraints_after") != 0:
        return "BLOCK", "POPULATION_HARD_BLOCK"
    if population_target_required:
        if population.get("population_decision") != TARGET_MET or population.get("population_outliers_after") != 0:
            return "BLOCK", "POPULATION_TARGET_NOT_MET"
    if geometric_outcome != "success" or geometric_decision not in GEOMETRIC_PASS:
        return "BLOCK", "GEOMETRIC_BLOCK"
    if geometric_decision == "PASS_WITH_EXCEPTIONS" and not geometric_exceptions_causally_governed(geometric_audit):
        return "BLOCK", "GEOMETRIC_EXCEPTION_NOT_PROVEN"
    return geometric_decision, None


def build_production_status(*, territory_id: str, params: str, run_id: str, from_stage: str, to_stage: str, execution_outcome: str, geometric_outcome: str, geometric_decision: str, m05_report: dict | None, geometric_audit: dict, population_evidence: dict | None = None, population_target_required: bool = False) -> dict:
    population = population_evidence if population_evidence is not None else population_dimension(m05_report or {})
    decision, block_cause = certification_gate(
        execution_outcome=execution_outcome,
        population=population,
        geometric_outcome=geometric_outcome,
        geometric_decision=geometric_decision,
        geometric_audit=geometric_audit,
        population_target_required=population_target_required,
    )
    payload = {
        "schema": "ddd.production-status/1.3",
        "decision": decision,
        "territorial_certification_status": decision,
        "territory_id": territory_id,
        "params": params,
        "run_id": run_id,
        "from_stage": from_stage,
        "to_stage": to_stage,
        "execution_outcome": execution_outcome,
        "geometric_outcome": geometric_outcome,
        "geometric_decision": geometric_decision,
        "population_target_required": bool(population_target_required),
        **population,
        "scope_through_stage": "M06",
    }
    if block_cause:
        payload["block_cause"] = block_cause
    return payload


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _block_causes(payload: dict) -> dict:
    return {
        "schema": "ddd.production-block-causes/1.0",
        "decision": payload.get("decision"),
        "block_cause": payload.get("block_cause"),
        "population_evidence_status": payload.get("population_evidence_status"),
        "population_evidence_path": payload.get("population_evidence_path"),
        "population_evidence_error": payload.get("population_evidence_error"),
        "population_decision": payload.get("population_decision"),
        "geometric_decision": payload.get("geometric_decision"),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--params", type=Path, required=True)
    parser.add_argument("--territory-id", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--from-stage", required=True)
    parser.add_argument("--to-stage", required=True)
    parser.add_argument("--execution-outcome", default="success")
    parser.add_argument("--geometric-outcome", required=True)
    parser.add_argument("--geometric-decision", required=True)
    parser.add_argument("--geometric-audit", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--motor", choices=MOTORES, default="m05")
    parser.add_argument("--runs-dir", type=Path, default=None)
    args = parser.parse_args()
    if args.motor == "motor2" and args.runs_dir is None:
        parser.error("--motor motor2 exige --runs-dir")

    geometric_audit = json.loads(args.geometric_audit.read_text(encoding="utf-8"))
    if not isinstance(geometric_audit, dict):
        raise ValueError("La auditoría geométrica no es un objeto JSON")

    population = load_population_evidence(args.params, args.run_id, motor=args.motor, runs_dir=args.runs_dir)
    if not (args.motor == "motor2" and population.get("population_outcome") != "success"):
        # Un P30 fallido conserva su causa (P30_*): el diagnóstico M06 no puede rehabilitarlo.
        m06_population = _load_m06_population_evidence(args.params, args.run_id)
        population = _merge_m06_population_evidence(population, m06_population)
    params_cfg = load_params_yaml(str(args.params))
    population_target_required = bool(
        ((params_cfg.get("validation") or {}).get("require_zero_outside_tolerance_after_m05", False))
    )
    payload = build_production_status(
        territory_id=args.territory_id,
        params=str(args.params),
        run_id=args.run_id,
        from_stage=args.from_stage,
        to_stage=args.to_stage,
        execution_outcome=args.execution_outcome,
        geometric_outcome=args.geometric_outcome,
        geometric_decision=args.geometric_decision,
        m05_report=None,
        geometric_audit=geometric_audit,
        population_evidence=population,
        population_target_required=population_target_required,
    )
    _write_json(args.output, payload)
    _write_json(args.output.parent / "block_causes.json", _block_causes(payload))
    print(payload["decision"])
    if payload.get("block_cause"):
        print(payload["block_cause"])


if __name__ == "__main__":
    main()
