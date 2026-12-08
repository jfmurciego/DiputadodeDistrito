#!/usr/bin/env python3
# CAMBIOS 2026-11-30 (T-586): la excepción territorial (par de años distinto del de la evidencia temporal) sale de las
#   decisiones registradas del propietario (`territorial_2025_pair_decision` y la lista `territorial_reference_decisions`):
#   territorios y años se leen del JSON, sin territorios escritos en el código; con decisión, el par lo fija ella.
# ANTERIOR (d): archivo/legacy/herramientas/resolver_preparacion_legislatura_pre_t586_20261130.py
# CAMBIOS 2026-11-15 (T-349): un paquete electoral o territorial registrado con id no canónico (alias del id viejo) ya no es
#   reutilizable: razones ELECTORAL_ID_NO_CANONICO / TERRITORIAL_ID_NO_CANONICO y acción ACQUIRE; igualdad exacta, sin alias
#   (también declaración, recibo territorial, referencias de procedencia y huella sellada con el id viejo, que solo se reconoce).
# ANTERIOR (c): archivo/legacy/herramientas/resolver_preparacion_legislatura_pre_t349_20261115.py
# CAMBIOS 2026-10-30: territorios piloto (pilot_code, p. ej. Congreso Huesca) en matriz y registro; la
#   invariante de 19 se aplica a las comunidades y ciudades autónomas.
# ANTERIOR (b): archivo/legacy/herramientas/resolver_preparacion_legislatura_pre_pilotos_20261030.py
# CAMBIOS 2026-10-29: electoral_2026_crosswalk_status admite ACCEPTED_M07_RECONCILIATION (decisión del
# propietario con crosswalk_decided_at y crosswalk_rationale): el crosswalk 2025→2026 deja de bloquear
# y la salvaguarda pasa a la reconciliación de M07 (pérdida atribuible a DDD acotada).
# ANTERIOR: archivo/legacy/herramientas/resolver_preparacion_legislatura_pre_crosswalk_m07_20261029.py
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

# Ejecución directa: `python motor/herramientas/resolver_preparacion_legislatura.py`
# debe conservar acceso a los paquetes del repositorio (herramientas, ddd_core).
# Al ejecutar un fichero, Python pone motor/herramientas/ en sys.path[0], no la raíz.
_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT / "motor") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "motor"))

import yaml
import sys as _sys_t220  # noqa: E402
from pathlib import Path as _Path_t220  # noqa: E402
if str(_Path_t220(__file__).resolve().parents[1]) not in _sys_t220.path:
    _sys_t220.path.insert(0, str(_Path_t220(__file__).resolve().parents[1]))
from ddd_core.territorio_ids import mismo_territorio, variantes, ruta_existente  # noqa: E402  (T-220: id viejo o nuevo)
from herramientas.rutas_logicas import raiz_motor  # T-754: los datos guardan rutas relativas a motor/
from ddd_core import territorio_ids as _ti  # noqa: E402


def _id(x) -> str:
    """Id nuevo si está en la tabla maestra; si no, tal cual (T-220: evidencias con el id viejo)."""
    try:
        return _ti.resolver_id(str(x))
    except (_ti.IdTerritorioDesconocido, _ti.IdReservado):
        return str(x)

try:
    from herramientas.identidad_fuentes_legislatura import (
        digest,
        territorial_identity,
    )
    from herramientas.catalogo_territorios import normalize_territory_input
    from herramientas.adquirir_fuentes_oficiales import resolve_runtime_bindings
    from herramientas.resolver_fuentes_territorio import build_declaration
    from herramientas.resolver_adquisicion_electoral_especial import resolve as resolve_special_electoral_acquisition
except ModuleNotFoundError:  # ejecución directa: python motor/herramientas/...
    from identidad_fuentes_legislatura import (
        digest,
        territorial_identity,
    )
    from catalogo_territorios import normalize_territory_input
    from adquirir_fuentes_oficiales import resolve_runtime_bindings
    from resolver_fuentes_territorio import build_declaration
    from resolver_adquisicion_electoral_especial import resolve as resolve_special_electoral_acquisition

MATRIX = Path("configuracion/preparacion_legislatura_vigente.yaml")
CATALOG = Path("configuracion/catalogo_preparacion.yaml")
REGISTRY = Path("configuracion/registro_electoral.yaml")
OFFICIAL_SOURCES = Path("datos/fuentes/catalogo_oficial.yaml")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
GIT_SHA = re.compile(r"^[0-9a-f]{40}$")


def _yaml(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"YAML inválido: {path}")
    return data


def _json(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"JSON inválido: {path}")
    return data


def _document(path: Path) -> dict:
    return _json(path) if path.suffix.lower() == ".json" else _yaml(path)


def _sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _digest(value: object) -> str | None:
    text = str(value or "").removeprefix("sha256:").strip().lower()
    return text if SHA256.fullmatch(text) else None


def _catalog_state(root: Path, territory_id: str, edition: str) -> tuple[dict, dict]:
    data = _yaml(raiz_motor(root) / CATALOG)
    rows = [r for r in data.get("territories") or [] if mismo_territorio(str(r.get("territory_id") or ""), str(territory_id))]
    if len(rows) != 1:
        raise ValueError(f"Territorio ausente/duplicado en catálogo: {territory_id}")
    state = (rows[0].get("editions") or {}).get(str(edition))
    if not isinstance(state, dict):
        raise ValueError(f"Edición operativa ausente: {territory_id}/{edition}")
    return rows[0], state


def _temporal_evidence(root: Path, matrix: dict) -> dict:
    policy = matrix.get("population_section_policy") or {}
    rel = str(policy.get("availability_evidence") or "")
    if not rel:
        raise ValueError("TEMPORAL_EVIDENCE_MISSING: falta availability_evidence")
    path = ruta_existente(raiz_motor(root), rel)
    if not path.is_file():
        raise ValueError(f"TEMPORAL_EVIDENCE_MISSING: no existe {rel}")
    data = _json(path)
    if data.get("schema") != "ddd.official-temporal-availability-evidence/1.0":
        raise ValueError("TEMPORAL_EVIDENCE_INVALID: schema no reconocido")
    provider = str(data.get("provider") or "").strip()
    checked_at = str(data.get("checked_at") or "").strip()
    if not provider or not checked_at:
        raise ValueError("TEMPORAL_EVIDENCE_INVALID: proveedor/fecha de consulta ausentes")
    checks = data.get("checks") or {}
    for kind in ("population_by_section", "census_sections"):
        row = checks.get(kind)
        if not isinstance(row, dict):
            raise ValueError(f"TEMPORAL_EVIDENCE_INVALID: falta {kind}")
        query = str(row.get("query") or "").strip()
        response = str(row.get("preserved_response") or "")
        declared = str(row.get("response_sha256") or "").lower()
        years = row.get("available_years")
        if not query or not response or not isinstance(years, list) or not years:
            raise ValueError(f"TEMPORAL_EVIDENCE_INVALID: {kind} incompleto")
        actual = _sha256_bytes(response.encode("utf-8"))
        if declared != actual:
            raise ValueError(
                f"TEMPORAL_EVIDENCE_DIGEST_MISMATCH: {kind} {declared} != {actual}"
            )
        normalized = sorted({int(x) for x in years})
        if int(row.get("latest_available_year")) != max(normalized):
            raise ValueError(f"TEMPORAL_EVIDENCE_INVALID: latest_available_year incoherente en {kind}")
        row["available_years"] = normalized
    return {
        "path": rel,
        "sha256": _sha256_bytes(path.read_bytes()),
        "provider": provider,
        "checked_at": checked_at,
        "checks": checks,
    }


def _years_from_declaration(declaration: dict, edition: str) -> tuple[int, int]:
    territory = declaration.get("territory") or {}
    legacy = territory.get("source_year")
    population = territory.get("population_year", legacy)
    section = territory.get("section_year", legacy)
    if population in (None, "") or section in (None, ""):
        raise ValueError(
            f"TERRITORIAL_TEMPORAL_IDENTITY_MISSING: {territory.get('id') or '?'}"
        )
    return int(population), int(section)


def _resolved_source_plan(
    root: Path,
    *,
    territory_id: str,
    edition: str,
    population_year: int,
    section_year: int,
    state: dict,
) -> dict:
    """Plan físico previo a adquisición: intención sin fingir bytes observados."""
    declaration_rel = str(
        state.get("territorial_source_declaration")
        or f"territorios/{territory_id}/config/fuentes_oficiales.yaml"
    )
    declaration = build_declaration(
        territory_id,
        int(edition),
        population_year=int(population_year),
        section_year=int(section_year),
        registry_path=root / "datos/fuentes/territorios_espana.yaml",
        catalog_path=root / OFFICIAL_SOURCES,
    )
    catalog = _yaml(root / OFFICIAL_SOURCES)
    source_catalog = catalog.get("sources") or {}
    required = declaration.get("required_sources") or []
    bindings = declaration.get("source_bindings") or {}
    population_rules = declaration.get("population_validation") or {}
    runtime = resolve_runtime_bindings(
        root,
        declaration,
        territory_id=territory_id,
        edition=int(edition),
        population_year=int(population_year),
        section_year=int(section_year),
    )

    sources: dict[str, dict] = {}
    for source_id in required:
        source_id = str(source_id)
        source = source_catalog.get(source_id) or {}
        binding = bindings.get(source_id) or {}
        kind = str(source.get("kind") or "")
        role = "population" if kind == "static_csv" else "sectioning"
        effective_year = population_year if role == "population" else section_year
        entry = {
            "source_id": source_id,
            "role": role,
            "effective_year": int(effective_year),
            "adapter_kind": kind,
            "provider": source.get("provider"),
            "artifact": {
                "planned_path": str(binding.get("materialized_path") or ""),
                "planned_archive_member": str(
                    binding.get("archive_member")
                    or source.get("output_name")
                    or ""
                ),
            },
            "format": {
                "declared_type": source.get("format"),
                "declared_crs": source.get("crs"),
            },
        }
        if role == "population":
            entry["fields"] = {
                "section_id": str(population_rules.get("section_col") or "Secciones"),
                "population": str(population_rules.get("population_col") or "Total"),
                "year": str(population_rules.get("year_col") or "Periodo"),
                "sex": str(population_rules.get("sex_col") or "Sexo"),
                "age": str(population_rules.get("age_col") or "Edad"),
            }
            entry["filters"] = {
                "year_value": int(population_year),
                "sex_total_values": list(
                    population_rules.get("sex_total_values") or ["Total"]
                ),
                "age_total_values": list(
                    population_rules.get("age_total_values") or ["Todas las edades"]
                ),
            }
        else:
            entry["fields"] = {
                "section_id": str(source.get("section_id_field") or ""),
                "territorial_filter": str(source.get("territorial_filter_field") or ""),
            }
        sources[role] = entry

    return {
        "schema": "ddd.resolved-source-plan/1.0",
        "status": "RESOLVED",
        "territory": {
            "territory_id": territory_id,
            "project_edition": str(edition),
        },
        "temporal": {
            "population_year": int(population_year),
            "section_year": int(section_year),
        },
        "declaration": declaration_rel,
        "sources": sources,
        "runtime": runtime,
    }


def _territorial_candidate(
    root: Path,
    territory_id: str,
    edition: str,
    state: dict,
    population_year: int,
    section_year: int,
) -> dict:
    independent = state.get("independent_source_evidence")
    if independent is not None:
        if (
            not isinstance(independent, dict)
            or independent.get("status") != "AUTHENTIC_EVIDENCE_ONLY_HISTORICAL_PRODUCT_LINEAGE_PRESERVED"
            or independent.get("promoted") is not False
        ):
            return {"reusable": False, "reason": "TERRITORIAL_RECEIPT_CONTRADICTORY"}
    # La fuente F10 independiente acredita la referencia temporal sin suplantar
    # preparation_evidence, que sigue identificando el producto M06 histórico.
    prep = independent if independent is not None else state.get("preparation_evidence")
    declaration_rel = state.get("territorial_source_declaration")
    if not state.get("territorial_sources_prepared") or not isinstance(prep, dict) or not declaration_rel:
        return {"reusable": False, "reason": "TERRITORIAL_PACKAGE_MISSING"}
    declaration_path = ruta_existente(raiz_motor(root), str(declaration_rel))
    if not declaration_path.is_file():
        return {"reusable": False, "reason": "TERRITORIAL_DECLARATION_MISSING"}
    declaration = _yaml(declaration_path)
    territory = declaration.get("territory") or {}
    if not mismo_territorio(str(territory.get("id") or ""), str(territory_id)):
        return {"reusable": False, "reason": "TERRITORIAL_IDENTITY_MISMATCH"}
    if str(territory.get("id") or "") != str(territory_id):  # T-349: declaración con id canónico exacto
        return {"reusable": False, "reason": "TERRITORIAL_ID_NO_CANONICO"}
    run_id = prep.get("run_id")
    artifact_name = str(prep.get("artifact_name") or "")
    artifact_sha256 = _digest(prep.get("artifact_sha256"))
    package_sha256 = _digest(prep.get("package_sha256"))
    try:
        observed_population_year, observed_section_year = _years_from_declaration(declaration, edition)
    except ValueError:
        # Un receipt histórico puede acreditar años aunque su declaración predatara
        # la separación edition/population_year/section_year. Se preserva esa
        # evidencia explícita; si tampoco existe, el candidato queda bloqueado,
        # nunca se sustituye silenciosamente por la edición.
        prep_population = prep.get("population_year")
        prep_section = prep.get("section_year")
        if prep_population in (None, "") or prep_section in (None, ""):
            return {
                "reusable": False,
                "reason": "TERRITORIAL_TEMPORAL_IDENTITY_MISSING",
                "run_id": run_id,
                "artifact_name": artifact_name or None,
                "artifact_sha256": artifact_sha256,
                "package_sha256": package_sha256,
                "declaration": str(declaration_rel),
            }
        observed_population_year = int(prep_population)
        observed_section_year = int(prep_section)
    if not isinstance(run_id, int) or run_id <= 0:
        return {"reusable": False, "reason": "TERRITORIAL_RUN_INVALID"}
    if artifact_name != f"ddd-source-package-{territory_id}-{edition}-{run_id}":
        # T-349: igualdad exacta con el id canónico (sin alias).
        if artifact_name in {f"ddd-source-package-{v}-{edition}-{run_id}" for v in variantes(territory_id)}:
            return {"reusable": False, "reason": "TERRITORIAL_ID_NO_CANONICO", "registered_artifact_name": artifact_name}
        return {"reusable": False, "reason": "TERRITORIAL_ARTIFACT_IDENTITY_MISMATCH"}
    if not artifact_sha256 or not package_sha256:
        return {"reusable": False, "reason": "TERRITORIAL_DIGEST_MISSING"}
    compatibility_report_sha256 = _digest(prep.get("compatibility_report_sha256"))
    compatibility_identity_sha256 = _digest(prep.get("compatibility_identity_sha256"))
    compatibility_report_member = str(prep.get("compatibility_report_member") or "")
    if not compatibility_report_sha256 or not compatibility_identity_sha256 or not compatibility_report_member:
        return {
            "reusable": False,
            "reason": "TERRITORIAL_COMPATIBILITY_REPORT_MISSING",
            "run_id": run_id,
            "artifact_name": artifact_name,
            "artifact_sha256": artifact_sha256,
            "package_sha256": package_sha256,
            "population_year": observed_population_year,
            "section_year": observed_section_year,
            "declaration": str(declaration_rel),
            "receipt_path": str(prep.get("receipt_path") or "") or None,
            "source_commit": prep.get("source_commit"),
        }

    receipt_rel = str(prep.get("receipt_path") or "")
    esperado = None  # T-220: un receipt ya emitido fija con qué id se selló su identidad
    if receipt_rel and ruta_existente(raiz_motor(root), receipt_rel).is_file():
        esperado = str(_json(ruta_existente(raiz_motor(root), receipt_rel)).get("territorial_identity_sha256") or "") or None
    identity = territorial_identity(
        territory_id=territory_id,
        edition=edition,
        population_year=observed_population_year,
        section_year=observed_section_year,
        package_sha256=package_sha256,
        compatibility_identity_sha256=compatibility_identity_sha256,
        esperado=esperado,
    )
    if str(identity["territory_id"]) != str(territory_id):
        # T-349 (D-102), SOLO_LECTURA_RECONCILIACION: la huella sellada con el id viejo se reconoce, no se reutiliza.
        return {"reusable": False, "reason": "TERRITORIAL_ID_NO_CANONICO", "registered_identity_territory_id": identity["territory_id"]}
    if receipt_rel:
        receipt_path = ruta_existente(raiz_motor(root), receipt_rel)
        if not receipt_path.is_file():
            return {"reusable": False, "reason": "TERRITORIAL_RECEIPT_MISSING"}
        receipt = _json(receipt_path)
        if (
            receipt.get("schema") != "ddd.territorial-source-receipt/1.0"
            or receipt.get("kind") != "territorial_source"
            or str(receipt.get("territory_id") or "") != str(territory_id)  # T-349: recibo con id canónico exacto
            or str(receipt.get("edition") or "") != edition
            or int(receipt.get("run_id") or 0) != run_id
            or str(receipt.get("artifact_name") or "") != artifact_name
            or _digest(receipt.get("artifact_sha256")) != artifact_sha256
            or _digest(receipt.get("package_sha256")) != package_sha256
            or int(receipt.get("population_year") or 0) != observed_population_year
            or int(receipt.get("section_year") or 0) != observed_section_year
            or str(receipt.get("territorial_identity_sha256") or "") != identity["territorial_identity_sha256"]
            or _digest(receipt.get("compatibility_report_sha256")) != compatibility_report_sha256
            or _digest(receipt.get("compatibility_identity_sha256")) != compatibility_identity_sha256
            or str(receipt.get("compatibility_report_member") or "") != compatibility_report_member
        ):
            return {"reusable": False, "reason": "TERRITORIAL_RECEIPT_CONTRADICTORY"}

    durable_candidate = {
        "run_id": run_id,
        "artifact_name": artifact_name,
        "artifact_sha256": artifact_sha256,
        "package_sha256": package_sha256,
        "declaration": str(declaration_rel),
        "receipt_path": receipt_rel or None,
        "source_commit": prep.get("source_commit"),
        "compatibility_report_sha256": compatibility_report_sha256,
        "compatibility_identity_sha256": compatibility_identity_sha256,
        "compatibility_report_member": compatibility_report_member,
    }
    if observed_population_year != population_year:
        return {
            "reusable": False,
            "reason": "TERRITORIAL_POPULATION_YEAR_MISMATCH",
            "observed_population_year": observed_population_year,
            "observed_section_year": observed_section_year,
            **durable_candidate,
            **identity,
        }
    if observed_section_year != section_year:
        return {
            "reusable": False,
            "reason": "TERRITORIAL_SECTION_YEAR_MISMATCH",
            "observed_population_year": observed_population_year,
            "observed_section_year": observed_section_year,
            **durable_candidate,
            **identity,
        }
    source_commit = str(prep.get("source_commit") or "")
    if not receipt_rel or not GIT_SHA.fullmatch(source_commit):
        return {
            "reusable": False,
            "reason": "TERRITORIAL_PROVENANCE_MISSING",
            "observed_population_year": observed_population_year,
            "observed_section_year": observed_section_year,
            **identity,
        }
    return {
        "reusable": True,
        "reason": "TERRITORIAL_DURABLE_CANDIDATE",
        "run_id": run_id,
        "artifact_name": artifact_name,
        "artifact_sha256": artifact_sha256,
        "package_sha256": package_sha256,
        "population_year": observed_population_year,
        "section_year": observed_section_year,
        "declaration": str(declaration_rel),
        "receipt_path": receipt_rel or None,
        "source_commit": source_commit,
        "compatibility_report_sha256": compatibility_report_sha256,
        "compatibility_identity_sha256": compatibility_identity_sha256,
        "compatibility_report_member": compatibility_report_member,
        **identity,
    }


def _electoral_candidate(root: Path, territory_id: str, state: dict, election_id: str) -> dict:
    evidence = state.get("evidence") or {}
    rel = evidence.get("electoral_source") if isinstance(evidence, dict) else None
    if not state.get("electoral_source_prepared") or not rel:
        return {"reusable": False, "reason": "ELECTORAL_PACKAGE_MISSING"}
    path = ruta_existente(raiz_motor(root), str(rel))
    if not path.is_file():
        return {"reusable": False, "reason": "ELECTORAL_RECEIPT_MISSING"}
    data = _json(path)
    schema = data.get("schema")
    if not mismo_territorio(str(data.get("territory_id") or ""), str(territory_id)):
        return {"reusable": False, "reason": "ELECTORAL_IDENTITY_MISMATCH"}
    if str(data.get("territory_id") or "") != str(territory_id):
        # T-349: igualdad EXACTA con el id canónico; el registro con id legacy no se reutiliza (sin alias): se prepara de nuevo.
        return {"reusable": False, "reason": "ELECTORAL_ID_NO_CANONICO", "registered_territory_id": str(data.get("territory_id") or "")}
    if str(data.get("election_id") or "") != election_id:
        return {"reusable": False, "reason": "ELECTORAL_ELECTION_MISMATCH"}

    if schema == "ddd.catalog-evidence/1.0":
        if data.get("kind") != "electoral_source":
            return {"reusable": False, "reason": "ELECTORAL_RECEIPT_KIND"}
        run_id = data.get("run_id")
        artifact_name = str(data.get("artifact_name") or "")
        artifact_sha256 = _digest(data.get("artifact_sha256"))
        source_commit = str(data.get("source_commit") or "")
        if not isinstance(run_id, int) or run_id <= 0:
            return {"reusable": False, "reason": "ELECTORAL_RUN_INVALID"}
        if artifact_name != f"ddd-electoral-package-{territory_id}-2025-{run_id}":
            # T-349: solo el artefacto con el id canónico exacto es reutilizable.
            if artifact_name in {f"ddd-electoral-package-{v}-2025-{run_id}" for v in variantes(territory_id)}:
                return {"reusable": False, "reason": "ELECTORAL_ID_NO_CANONICO", "registered_artifact_name": artifact_name}
            return {"reusable": False, "reason": "ELECTORAL_ARTIFACT_IDENTITY_MISMATCH"}
        if not artifact_sha256:
            return {"reusable": False, "reason": "ELECTORAL_DIGEST_MISSING"}
        if not GIT_SHA.fullmatch(source_commit):
            return {"reusable": False, "reason": "ELECTORAL_PROVENANCE_MISSING"}

        provenance_reference = None
        provenance_election_date = ""
        declaration_rel = str(data.get("declaration") or "").strip()
        registry_rel = str(data.get("election_registry") or "").strip()
        contract_rel = str(data.get("election_contract") or "").strip()
        if declaration_rel:
            ref_path = ruta_existente(raiz_motor(root), declaration_rel)
            if not ref_path.is_file():
                return {"reusable": False, "reason": "ELECTORAL_PROVENANCE_REFERENCE_MISSING"}
            ref = _document(ref_path)
            if str(ref.get("territory_id") or "") != str(territory_id) or str(ref.get("election_id") or "") != election_id:  # T-349: exacto
                return {"reusable": False, "reason": "ELECTORAL_PROVENANCE_MISMATCH"}
            provenance_reference = declaration_rel
            provenance_election_date = str(ref.get("election_date") or "")
        elif registry_rel:
            if registry_rel != REGISTRY.as_posix():
                return {"reusable": False, "reason": "ELECTORAL_PROVENANCE_MISMATCH"}
            registry = _yaml(raiz_motor(root) / REGISTRY)
            registered = (registry.get("territories") or {}).get(territory_id) or {}
            if str(registered.get("election_id") or "") != election_id:
                return {"reusable": False, "reason": "ELECTORAL_PROVENANCE_MISMATCH"}
            provenance_reference = registry_rel
            provenance_election_date = str(registered.get("election_date") or "")
        elif contract_rel:
            ref_path = ruta_existente(raiz_motor(root), contract_rel)
            if not ref_path.is_file():
                return {"reusable": False, "reason": "ELECTORAL_PROVENANCE_REFERENCE_MISSING"}
            ref = _document(ref_path)
            if str(ref.get("territory_id") or "") != str(territory_id) or str(ref.get("election_id") or "") != election_id:  # T-349: exacto
                return {"reusable": False, "reason": "ELECTORAL_PROVENANCE_MISMATCH"}
            provenance_reference = contract_rel
            provenance_election_date = str(ref.get("election_date") or "")
        else:
            return {"reusable": False, "reason": "ELECTORAL_PROVENANCE_REFERENCE_MISSING"}

        return {
            "reusable": True,
            "reason": "ELECTORAL_DURABLE_CANDIDATE",
            "run_id": run_id,
            "artifact_name": artifact_name,
            "artifact_sha256": artifact_sha256,
            "source_commit": source_commit,
            "election_id": election_id,
            "election_date": str(data.get("election_date") or provenance_election_date),
            "receipt": str(rel),
            "provenance_reference": provenance_reference,
        }

    if schema == "ddd-election-source-provenance/1.0":
        source_digest = _digest(data.get("normalized_sha256")) or _digest(data.get("source_sha256"))
        if not source_digest or not data.get("publisher") or not data.get("source_url") or not data.get("retrieved_at"):
            return {"reusable": False, "reason": "ELECTORAL_LEGACY_PROVENANCE_INCOMPLETE"}
        return {
            "reusable": False,
            "legacy": True,
            "reason": "ELECTORAL_PACKAGE_IDENTITY_NOT_DURABLE",
            "artifact_sha256": source_digest,
            "receipt": str(rel),
        }
    return {"reusable": False, "reason": "ELECTORAL_RECEIPT_SCHEMA"}


def _electoral_plan(
    root: Path,
    territory_id: str,
    state: dict,
    row: dict,
) -> tuple[dict, str]:
    special = resolve_special_electoral_acquisition(
        root_dir=root,
        election_id=str(row["election_id"]),
        territory_id=territory_id,
        election_date=str(row["election_date"]),
    )
    if special is not None:
        candidate = _electoral_candidate(root, territory_id, state, str(row["election_id"]))
        if candidate.get("reusable"):
            return candidate, "REUSE"
        return {
            **candidate,
            "reason": "OFFICIAL_SPECIAL_ACQUISITION_AVAILABLE",
            "acquisition_kind": special["kind"],
            "provider": special["provider"],
            "source_status": special["source_status"],
        }, "ACQUIRE"

    electoral = row.get("electoral") or {}
    if electoral.get("action") == "BLOCKED_PROVISIONAL":
        return {"reusable": False, "reason": "PROVISIONAL_NOT_PRODUCTION_ELIGIBLE"}, "BLOCKED_PROVISIONAL"

    candidate = _electoral_candidate(root, territory_id, state, str(row["election_id"]))
    return candidate, "REUSE" if candidate.get("reusable") else "ACQUIRE"


_TERRITORIAL_ADMISSIBILITY_BY_REASON = {
    "TERRITORIAL_DURABLE_CANDIDATE": "ADMISSIBLE",
    "TERRITORIAL_IDENTITY_MISMATCH": "INCOMPATIBLE",
    "TERRITORIAL_ARTIFACT_IDENTITY_MISMATCH": "INCOMPATIBLE",
    "TERRITORIAL_RECEIPT_CONTRADICTORY": "INCOMPATIBLE",
    "TERRITORIAL_POPULATION_YEAR_MISMATCH": "INCOMPATIBLE",
    "TERRITORIAL_SECTION_YEAR_MISMATCH": "INCOMPATIBLE",
    "TERRITORIAL_ID_NO_CANONICO": "NOT_ACCREDITED",
    "TERRITORIAL_PACKAGE_MISSING": "NOT_ACCREDITED",
    "TERRITORIAL_DECLARATION_MISSING": "NOT_ACCREDITED",
    "TERRITORIAL_TEMPORAL_IDENTITY_MISSING": "NOT_ACCREDITED",
    "TERRITORIAL_RUN_INVALID": "NOT_ACCREDITED",
    "TERRITORIAL_DIGEST_MISSING": "NOT_ACCREDITED",
    "TERRITORIAL_COMPATIBILITY_REPORT_MISSING": "NOT_ACCREDITED",
    "TERRITORIAL_RECEIPT_MISSING": "NOT_ACCREDITED",
    "TERRITORIAL_PROVENANCE_MISSING": "NOT_ACCREDITED",
}

_ELECTORAL_ADMISSIBILITY_BY_REASON = {
    "ELECTORAL_DURABLE_CANDIDATE": "ADMISSIBLE",
    "ELECTORAL_IDENTITY_MISMATCH": "INCOMPATIBLE",
    "ELECTORAL_ELECTION_MISMATCH": "INCOMPATIBLE",
    "ELECTORAL_ARTIFACT_IDENTITY_MISMATCH": "INCOMPATIBLE",
    "ELECTORAL_PROVENANCE_MISMATCH": "INCOMPATIBLE",
    "ELECTORAL_ID_NO_CANONICO": "NOT_ACCREDITED",
    "ELECTORAL_PACKAGE_MISSING": "NOT_ACCREDITED",
    "ELECTORAL_RECEIPT_MISSING": "NOT_ACCREDITED",
    "ELECTORAL_RECEIPT_KIND": "NOT_ACCREDITED",
    "ELECTORAL_RUN_INVALID": "NOT_ACCREDITED",
    "ELECTORAL_DIGEST_MISSING": "NOT_ACCREDITED",
    "ELECTORAL_PROVENANCE_MISSING": "NOT_ACCREDITED",
    "ELECTORAL_PROVENANCE_REFERENCE_MISSING": "NOT_ACCREDITED",
    "ELECTORAL_LEGACY_PROVENANCE_INCOMPLETE": "NOT_ACCREDITED",
    "ELECTORAL_PACKAGE_IDENTITY_NOT_DURABLE": "NOT_ACCREDITED",
    "ELECTORAL_RECEIPT_SCHEMA": "NOT_ACCREDITED",
    "OFFICIAL_SPECIAL_ACQUISITION_AVAILABLE": "ACQUISITION_REQUIRED",
    "PROVISIONAL_NOT_PRODUCTION_ELIGIBLE": "BLOCKED",
}


def _mapped_admissibility(mapping: dict[str, str], reason: str, domain: str) -> str:
    if reason not in mapping:
        raise ValueError(
            f"{domain}: reason no clasificado por la autoridad semántica: "
            f"{reason or '<vacío>'}"
        )
    return mapping[reason]


def _territorial_admissibility(action: str, candidate: dict) -> str:
    reason = str(candidate.get("reason") or "").strip()
    mapped = _mapped_admissibility(
        _TERRITORIAL_ADMISSIBILITY_BY_REASON,
        reason,
        "territorial",
    )
    if action == "REUSE":
        if mapped != "ADMISSIBLE":
            raise ValueError(
                f"territorial: acción REUSE incompatible con reason {reason}: {mapped}"
            )
        return "ADMISSIBLE"
    if action == "REUSE_TEMPORAL_SUBSTITUTION":
        if mapped != "ADMISSIBLE":
            raise ValueError(
                "territorial: acción REUSE_TEMPORAL_SUBSTITUTION incompatible "
                f"con reason {reason}: {mapped}"
            )
        return "ADMISSIBLE_TEMPORAL_SUBSTITUTION"
    if action == "ACQUIRE":
        if mapped in {"ADMISSIBLE", "BLOCKED"}:
            raise ValueError(
                f"territorial: acción ACQUIRE incompatible con reason {reason}: {mapped}"
            )
        return mapped
    raise ValueError(f"territorial: acción no clasificada: {action!r}")


CROSSWALK_STATUSES = {"BLOCKED_PENDING_OFFICIAL_EVIDENCE", "ACCEPTED_M07_RECONCILIATION"}
# Una decisión territorial nunca acredita la equivalencia electoral: queda bloqueada o preparada sin acreditar.
DECISION_CROSSWALK_NOT_ACCREDITED = ("BLOCKED_PENDING_OFFICIAL_EVIDENCE", "PREPARED_NOT_ACCREDITED")


def _electoral_admissibility(action: str, candidate: dict) -> str:
    reason = str(candidate.get("reason") or "").strip()
    mapped = _mapped_admissibility(
        _ELECTORAL_ADMISSIBILITY_BY_REASON,
        reason,
        "electoral",
    )
    if action == "REUSE":
        if mapped != "ADMISSIBLE":
            raise ValueError(
                f"electoral: acción REUSE incompatible con reason {reason}: {mapped}"
            )
        return "ADMISSIBLE"
    if action == "BLOCKED_PROVISIONAL":
        if mapped != "BLOCKED":
            raise ValueError(
                "electoral: acción BLOCKED_PROVISIONAL incompatible "
                f"con reason {reason}: {mapped}"
            )
        return "BLOCKED"
    if action == "ACQUIRE":
        if mapped in {"ADMISSIBLE", "BLOCKED"}:
            raise ValueError(
                f"electoral: acción ACQUIRE incompatible con reason {reason}: {mapped}"
            )
        return mapped
    raise ValueError(f"electoral: acción no clasificada: {action!r}")


def _sources_status(territorial_status: str, electoral_status: str) -> str:
    if "BLOCKED" in {territorial_status, electoral_status}:
        return "BLOCKED"
    territorial_ok = territorial_status in {
        "ADMISSIBLE",
        "ADMISSIBLE_TEMPORAL_SUBSTITUTION",
    }
    electoral_ok = electoral_status == "ADMISSIBLE"
    if territorial_ok and electoral_ok:
        return "ADMISSIBLE"
    if not territorial_ok and electoral_ok:
        return "TERRITORIAL_ACTION_REQUIRED"
    if territorial_ok and not electoral_ok:
        return "ELECTORAL_ACTION_REQUIRED"
    return "ACTION_REQUIRED"


def _source_next_steps(
    territorial_action: str,
    territorial_candidate: dict,
    electoral_action: str,
    electoral_candidate: dict,
) -> list[dict]:
    steps: list[dict] = []
    if not territorial_action.startswith("REUSE"):
        steps.append(
            {
                "domain": "territorial",
                "planner_action": territorial_action,
                "reason": territorial_candidate.get("reason"),
            }
        )
    if electoral_action != "REUSE":
        steps.append(
            {
                "domain": "electoral",
                "planner_action": electoral_action,
                "reason": electoral_candidate.get("reason"),
            }
        )
    return steps


def _decision_pair(root: Path, rel: str) -> dict:
    """Una decisión registrada del propietario: territorios y par de años salen del JSON, no del código."""
    if not rel.startswith("configuracion/decisiones/") or not rel.endswith(".json"):
        raise ValueError("TERRITORIAL_REFERENCE_DECISION_PATH_MISSING_OR_INVALID")
    path = ruta_existente(raiz_motor(root), rel)
    if not path.is_file():
        raise ValueError("TERRITORIAL_REFERENCE_DECISION_MISSING")
    decision = _json(path)
    ids = [_id(x) for x in decision.get("territory_ids") or []]
    crosswalk = [v for k, v in decision.items() if k.startswith("electoral_crosswalk_")]
    years = [decision.get(k) for k in ("selected_population_year", "selected_section_year", "election_year")]
    if (
        decision.get("schema") != "ddd.territorial-reference-owner-decision/1.0"
        or not str(decision.get("decision_id") or "").strip()
        or decision.get("status") != "OWNER_APPROVED_TERRITORIAL_REFERENCE_ONLY"
        or not ids
        or len(set(ids)) != len(ids)
        or not all(isinstance(y, int) and not isinstance(y, bool) for y in years)
        or not (years[0] <= years[2] and years[1] <= years[2])
        or len(crosswalk) != 1
        or not str(crosswalk[0]).startswith(DECISION_CROSSWALK_NOT_ACCREDITED)
        or decision.get("generation_authorized_by_this_decision") is not False
        or decision.get("source_promotion_authorized_by_this_decision") is not False
    ):
        raise ValueError("TERRITORIAL_REFERENCE_DECISION_INVALID")
    return {
        "decision_id": str(decision["decision_id"]),
        "population_year": years[0],
        "section_year": years[1],
        "election_year": years[2],
        "ids": set(ids),
    }


def _owner_approved_reference_decisions(root: Path, matrix: dict) -> dict[str, dict]:
    """Territorio → decisión registrada. Sólo la referencia territorial, nunca la equivalencia electoral."""
    policy = matrix.get("population_section_policy") or {}
    rels = [str(policy.get("territorial_2025_pair_decision") or "")]
    rels += [str(x) for x in policy.get("territorial_reference_decisions") or []]
    by_territory: dict[str, dict] = {}
    for rel in rels:
        decision = _decision_pair(root, rel)
        for tid in decision["ids"]:
            if tid in by_territory:
                raise ValueError("TERRITORIAL_REFERENCE_DECISION_DUPLICATED_TERRITORY")
            by_territory[tid] = decision
    return by_territory


def validate_matrix(root: Path) -> list[dict]:
    matrix = _yaml(raiz_motor(root) / MATRIX)
    registry = _yaml(raiz_motor(root) / REGISTRY)
    evidence = _temporal_evidence(root, matrix)
    decisions = _owner_approved_reference_decisions(root, matrix)
    rows = matrix.get("territories") or []
    registered = registry.get("territories") or {}
    autonomous_rows = [r for r in rows if not r.get("pilot_code")]
    autonomous_registered = {k: v for k, v in registered.items() if not (v or {}).get("pilot_code")}
    if len(autonomous_rows) != 19 or len(autonomous_registered) != 19:
        raise ValueError(
            f"La matriz y el registro deben contener 19 territorios: {len(autonomous_rows)}/{len(autonomous_registered)}"
        )
    ids = [str(r.get("territory_id") or "") for r in rows]
    if len(set(ids)) != len(ids) or set(ids) != set(registered):
        raise ValueError("La matriz no coincide exactamente con los 19 territorios del registro electoral")

    pop_available = set(evidence["checks"]["population_by_section"]["available_years"])
    section_available = set(evidence["checks"]["census_sections"]["available_years"])
    latest_pop = max(pop_available)
    latest_section = max(section_available)
    for row in rows:
        tid = row["territory_id"]
        reg = registered[tid]
        if row.get("election_id") != reg.get("election_id") or str(row.get("election_date")) != str(reg.get("election_date")):
            raise ValueError(f"{tid}: identidad electoral de matriz no coincide con registro")
        election_year = int(str(row["election_date"])[:4])
        terr = row.get("territorial") or {}
        pop_required = int(terr.get("population_required_year"))
        pop_selected = int(terr.get("population_selected_year"))
        section_required = int(terr.get("section_required_year"))
        section_selected = int(terr.get("section_selected_year"))
        if pop_required != election_year or section_required != election_year:
            raise ValueError(f"{tid}: población y seccionado requeridos deben referir al año electoral")
        if str(terr.get("temporal_evidence") or "") != evidence["path"]:
            raise ValueError(f"{tid}: evidencia temporal no coincide con la fuente durable común")

        decision = decisions.get(_id(tid))
        if decision is not None:
            if (
                election_year != decision["election_year"]
                or pop_selected not in pop_available
                or section_selected not in section_available
                or pop_selected != decision["population_year"]
                or int(terr.get("population_lag_years", 0)) != pop_required - pop_selected
                or section_selected != decision["section_year"]
                or int(terr.get("section_lag_years", 0)) != section_required - section_selected
                or terr.get("section_reference_label") != f"Secciones_{section_selected}"
                or terr.get("territorial_reference_decision") != decision["decision_id"]
                or not str(terr.get("reason") or "").strip()
                or terr.get("electoral_2026_crosswalk_status") not in CROSSWALK_STATUSES
                or (
                    terr.get("electoral_2026_crosswalk_status") == "ACCEPTED_M07_RECONCILIATION"
                    and not (terr.get("crosswalk_decided_at") and terr.get("crosswalk_rationale"))
                )
            ):
                raise ValueError(f"{tid}: excepción territorial de la decisión registrada inconsistente o sin aprobación")
        elif terr.get("territorial_reference_decision") or terr.get("electoral_2026_crosswalk_status"):
            raise ValueError(f"{tid}: excepción territorial no autorizada para este territorio")

        # Con decisión registrada, el par de años lo fija la decisión, no la fecha de la evidencia temporal.
        if decision is not None:
            pass
        elif pop_required in pop_available:
            if pop_selected != pop_required or int(terr.get("population_lag_years", 0)) != 0:
                raise ValueError(f"{tid}: población oficial del año requerida existe y no admite sustitución")
        else:
            if pop_selected != latest_pop or int(terr.get("population_lag_years", 0)) != pop_required - latest_pop:
                raise ValueError(f"{tid}: sustitución poblacional no acredita la última edición oficial")
            if not str(terr.get("reason") or "").strip():
                raise ValueError(f"{tid}: sustitución poblacional sin razón explícita")

        if decision is not None:
            pass
        elif section_required in section_available:
            if section_selected != section_required or int(terr.get("section_lag_years", 0)) != 0:
                raise ValueError(f"{tid}: seccionado oficial del año requerido existe y no admite sustitución")
        else:
            if section_selected != latest_section or int(terr.get("section_lag_years", 0)) != section_required - latest_section:
                raise ValueError(f"{tid}: sustitución de seccionado no acredita la última edición oficial")

        if not str(terr.get("population_reference_date") or "") or not str(terr.get("section_reference_label") or ""):
            raise ValueError(f"{tid}: faltan fechas/etiquetas de referencia territorial")
    return rows


def resolve(root: Path, territory: str = "Todos") -> dict:
    root = root.resolve()
    matrix = _yaml(raiz_motor(root) / MATRIX)
    temporal = _temporal_evidence(root, matrix)
    rows = validate_matrix(root)
    edition = str(matrix.get("project_edition") or "2025")
    raw_territory = territory.strip()
    normalized_territory = raw_territory if raw_territory.casefold() in {"todos", "all"} else normalize_territory_input(raw_territory)
    wanted = normalized_territory.casefold()
    selected_rows = rows if wanted in {"todos", "all"} else [
        r for r in rows
        if wanted in {str(r["territory_id"]).casefold(), str(r["name"]).casefold()}
    ]
    if not selected_rows:
        raise ValueError(f"Territorio no encontrado: {territory}")

    plans = []
    for row in selected_rows:
        tid = row["territory_id"]
        _, state = _catalog_state(root, tid, edition)
        terr = row["territorial"]
        electoral = row["electoral"]
        population_year = int(terr["population_selected_year"])
        section_year = int(terr["section_selected_year"])
        t_candidate = _territorial_candidate(
            root,
            tid,
            edition,
            state,
            population_year,
            section_year,
        )
        if t_candidate.get("reusable"):
            t_action = (
                "REUSE_TEMPORAL_SUBSTITUTION"
                if int(terr["population_required_year"]) != population_year
                or int(terr["section_required_year"]) != section_year
                else "REUSE"
            )
        else:
            t_action = "ACQUIRE"

        e_candidate, e_action = _electoral_plan(root, tid, state, row)
        territorial_admissibility = _territorial_admissibility(t_action, t_candidate)
        electoral_admissibility = _electoral_admissibility(e_action, e_candidate)
        # La pareja territorial 2025/2025 no acredita la identidad electoral 2026.
        # Impide declarar listas las fuentes conjuntas sin crosswalk independiente.
        electoral_crosswalk_pending = (
            terr.get("electoral_2026_crosswalk_status") == "BLOCKED_PENDING_OFFICIAL_EVIDENCE"
        )
        if electoral_crosswalk_pending:
            electoral_admissibility = "BLOCKED"
        sources_status = _sources_status(
            territorial_admissibility,
            electoral_admissibility,
        )

        current_population_year = int(
            t_candidate.get("population_year", t_candidate.get("observed_population_year", terr["population_current_year"]))
        )
        current_section_year = int(
            t_candidate.get("section_year", t_candidate.get("observed_section_year", terr["section_current_year"]))
        )
        plans.append({
            "territory_id": tid,
            "name": row["name"],
            "election_id": row["election_id"],
            "election_date": str(row["election_date"]),
            "project_edition": edition,
            "population_year_required": int(terr["population_required_year"]),
            "population_year_current": current_population_year,
            "population_year_selected": population_year,
            "population_reference_date": str(terr["population_reference_date"]),
            "section_year_required": int(terr["section_required_year"]),
            "section_year_current": current_section_year,
            "section_year_selected": section_year,
            "territorial_reference_decision": terr.get("territorial_reference_decision"),
            "electoral_2026_crosswalk_status": terr.get("electoral_2026_crosswalk_status"),
            "generation_authorized_by_reference_decision": False if terr.get("territorial_reference_decision") else None,
            "section_reference_label": str(terr["section_reference_label"]),
            "population_temporal_lag_years": int(terr.get("population_lag_years", 0)),
            "section_temporal_lag_years": int(terr.get("section_lag_years", 0)),
            "temporal_reason": terr.get("reason"),
            "temporal_evidence": {
                "path": temporal["path"],
                "sha256": temporal["sha256"],
                "provider": temporal["provider"],
                "checked_at": temporal["checked_at"],
            },
            "territorial_action": t_action,
            "territorial_admissibility": territorial_admissibility,
            "territorial_package_state": "READY_REUSABLE" if t_action.startswith("REUSE") else "ACQUIRE_REQUIRED",
            "territorial_reason": t_candidate.get("reason"),
            "territorial_candidate": t_candidate,
            "resolved_source_plan": _resolved_source_plan(
                root,
                territory_id=tid,
                edition=edition,
                population_year=population_year,
                section_year=section_year,
                state=state,
            ),
            "electoral_source": electoral.get("source"),
            "electoral_granularity": electoral.get("granularity"),
            "electoral_action": e_action,
            "electoral_admissibility": electoral_admissibility,
            "sources_status": sources_status,
            "source_next_steps": _source_next_steps(
                t_action,
                t_candidate,
                e_action,
                e_candidate,
            ) + ([{
                "domain": "electoral_section_crosswalk",
                "planner_action": "ACQUIRE_OR_ACCREDIT_2025_TO_2026_CORRESPONDENCE",
                "reason": "BLOCKED_PENDING_OFFICIAL_EVIDENCE",
            }] if electoral_crosswalk_pending else []),
            "electoral_package_state": (
                "BLOCKED_PROVISIONAL" if e_action == "BLOCKED_PROVISIONAL"
                else "READY_REUSABLE" if e_action == "REUSE"
                else "ACQUIRE_REQUIRED"
            ),
            "electoral_reason": e_candidate.get("reason"),
            "electoral_candidate": e_candidate,
            "definitive_gap": {
                k: v for k, v in electoral.items()
                if k.startswith("definitive_") or k.endswith("_candidate_votes")
            },
            "blocked": e_action.startswith("BLOCKED"),
            "block_reason": e_candidate.get("reason") if e_action.startswith("BLOCKED") else None,
        })
    return {
        "schema": "ddd-current-legislature-preparation-plan/1.1",
        "project_edition": edition,
        "as_of": matrix.get("as_of"),
        "temporal_evidence": {
            "path": temporal["path"],
            "sha256": temporal["sha256"],
            "provider": temporal["provider"],
            "checked_at": temporal["checked_at"],
        },
        "plans": plans,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root-dir", type=Path, default=Path("."))
    ap.add_argument("--territory", default="Todos")
    ap.add_argument("--output", type=Path)
    args = ap.parse_args()
    try:
        result = resolve(args.root_dir, args.territory)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False))
        return 2
    payload = json.dumps({"ok": True, **result}, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
