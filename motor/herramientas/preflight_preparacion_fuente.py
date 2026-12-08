#!/usr/bin/env python3
# VERSIÓN: 1.2.1
# CAMBIOS: 1.2.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
# NOMBRE DE VERSIÓN: paquete territorial de otra referencia temporal = no reutilizable (T-600)
# FECHA: 2026-12-07
# CAMBIOS 1.2.0 (T-600, D-236): los años de un paquete territorial registrado son los suyos (preparation_evidence del catálogo
#   o, si faltan, su recibo), no los de la declaración vigente. Si no coinciden con los que pide la declaración (2023 frente a
#   2025 en las 52 provincias del Congreso), registered=false y rejected_reason=REFERENCIA_TEMPORAL_DISTINTA, con los años del
#   paquete y los pedidos: P10 lo prepara de nuevo en vez de bajarlo y abortar (run 46592953095, Tarragona, exit 2).
#   Falla cerrado: sin años acreditados del paquete (ausentes, no numéricos o recibo ilegible), registered=false y
#   rejected_reason=REFERENCIA_TEMPORAL_NO_ACREDITADA; nunca se toman los de la declaración.
# MOTIVO: la declaración ya decía 2025 y el preflight anunciaba 2025 para un paquete de 2023.
# ANTERIOR (1.1.0): archivo/legacy/herramientas/preflight_preparacion_fuente_v1.1.0_20261201.py
# CAMBIOS 1.1.0 (T-568, D-225 opción A): si la evidencia electoral es de otra elección que la del registro (p. ej. 2023 con el
#   registro en 2026-11-29), registered=false y rejected_reason=ELECCION_DISTINTA (se prepara de nuevo) en vez de abortar con rc=2.
#   Un election_id vacío sigue abortando; la procedencia histórica (ddd-election-source-provenance) no cambia.
# MOTIVO: con la vigente del Congreso en 2026, P10 abortaba con «registro electoral obsoleto» para las 52 provincias.
# ANTERIOR (1.0.1): archivo/legacy/herramientas/preflight_preparacion_fuente_v1.0.1_20261129.py
# CAMBIOS 1.0.1 (T-349, D-102): el paquete registrado se acepta solo con el id canónico EXACTO (nombre y territory_id); con alias, registered=false y rejected_reason=ID_NO_CANONICO.
# MOTIVO: la r4 se paró en aut11 al reutilizar un registro con id viejo.
# ANTERIOR: archivo/legacy/herramientas/preflight_preparacion_fuente_pre_t349_20261115.py (1.0.0: versión de origin/main, sin cabecera numerada)
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import yaml
import sys as _sys_t220  # noqa: E402
from pathlib import Path as _Path_t220  # noqa: E402
if str(_Path_t220(__file__).resolve().parents[1]) not in _sys_t220.path:
    _sys_t220.path.insert(0, str(_Path_t220(__file__).resolve().parents[1]))
from ddd_core.territorio_ids import mismo_territorio, variantes, ruta_existente  # noqa: E402  (T-220: id viejo o nuevo)
from herramientas.rutas_logicas import raiz_motor  # T-754: los datos guardan rutas relativas a motor/

try:
    from herramientas.catalogo_territorios import normalize_territory_input
except ModuleNotFoundError:  # ejecución directa como script
    from catalogo_territorios import normalize_territory_input

CATALOG = Path("configuracion/catalogo_preparacion.yaml")
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")


def _otra_eleccion(common: dict, observed: str, expected: str, evidence_rel: str) -> dict:
    """T-568: la evidencia es de otra elección que la registrada; no se reutiliza (registered=false)."""
    common["rejected_reason"] = "ELECCION_DISTINTA"
    common["rejected_election_id"] = observed
    common["expected_election_id"] = expected
    common["rejected_evidence_path"] = evidence_rel
    return common


def _load_yaml(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"YAML inválido: {path}")
    return data


def _state(root: Path, territory: str, edition: str) -> tuple[str, str, dict]:
    catalog_path = raiz_motor(root) / CATALOG
    if not catalog_path.is_file():
        raise ValueError(f"Catálogo inexistente: {catalog_path}")
    catalog = _load_yaml(catalog_path)
    token = normalize_territory_input(territory)
    rows = [
        row for row in (catalog.get("territories") or [])
        if token in {str(row.get("territory_id") or ""), str(row.get("name") or "")}
    ]
    if len(rows) != 1:
        raise ValueError(f"Territorio no resoluble de forma unívoca: {territory!r}")
    row = rows[0]
    tid = str(row.get("territory_id") or "")
    name = str(row.get("name") or tid)
    state = (row.get("editions") or {}).get(str(edition))
    if not isinstance(state, dict):
        raise ValueError(f"Edición no registrada: {tid}/{edition}")
    return tid, name, state


def _digest(value: object, label: str) -> str:
    digest = str(value or "").removeprefix("sha256:").strip()
    if not SHA256_RE.fullmatch(digest):
        raise ValueError(f"{label}: SHA-256 ausente o inválido")
    return digest.lower()


def _artifact_fields(data: dict, *, expected_prefix: str | tuple[str, ...], label: str) -> tuple[int, str, str]:
    try:
        run_id = int(data.get("run_id"))
    except Exception as exc:
        raise ValueError(f"{label}: run_id ausente o inválido") from exc
    if run_id <= 0:
        raise ValueError(f"{label}: run_id debe ser positivo")
    artifact_name = str(data.get("artifact_name") or "").strip()
    if not artifact_name.startswith(expected_prefix):
        raise ValueError(
            f"{label}: artifact_name no corresponde al territorio/edición: {artifact_name!r}"
        )
    artifact_sha256 = _digest(data.get("artifact_sha256"), label)
    return run_id, artifact_name, artifact_sha256


class ReferenciaNoAcreditada(ValueError):
    """T-600: el paquete registrado no acredita sus años (ausentes, no numéricos o recibo ilegible)."""


def _package_years(root: Path, evidence: dict) -> tuple[int, int]:
    """Años del paquete territorial registrado: los de preparation_evidence o, si faltan, los de su recibo.
    Falla cerrado (ReferenciaNoAcreditada) si ninguno los acredita: nunca se sustituyen por los de la declaración."""
    pop, sec = evidence.get("population_year"), evidence.get("section_year")
    if pop in (None, "") or sec in (None, ""):
        rel = str(evidence.get("receipt_path") or "")
        path = ruta_existente(raiz_motor(root), rel) if rel else None
        if path is None or not path.is_file():
            raise ReferenciaNoAcreditada("sin años en el registro del paquete ni recibo legible")
        try:
            receipt = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            raise ReferenciaNoAcreditada(f"recibo ilegible: {rel}") from exc
        if not isinstance(receipt, dict):
            raise ReferenciaNoAcreditada(f"recibo sin objeto JSON: {rel}")
        pop, sec = receipt.get("population_year"), receipt.get("section_year")
        if pop in (None, "") or sec in (None, ""):
            raise ReferenciaNoAcreditada(f"recibo sin años: {rel}")
    try:
        return int(pop), int(sec)
    except (TypeError, ValueError) as exc:
        raise ReferenciaNoAcreditada(f"años no numéricos: {pop!r}, {sec!r}") from exc


def preflight(root: Path, kind: str, territory: str, edition: str) -> dict:
    root = root.resolve()
    tid, name, state = _state(root, territory, edition)
    common = {
        "schema": "ddd.preparation-preflight/1.0",
        "kind": kind,
        "territory_id": tid,
        "territory_name": name,
        "edition": str(edition),
        "registered": False,
        "run_id": None,
        "artifact_name": None,
        "artifact_sha256": None,
        "evidence_path": None,
    }

    if kind == "territorial":
        prepared = bool(state.get("territorial_sources_prepared"))
        evidence = state.get("preparation_evidence")
        if not prepared:
            if isinstance(evidence, dict) and evidence.get("artifact_name"):
                raise ValueError(
                    f"{tid}/{edition}: preparation_evidence existe pero territorial_sources_prepared=false"
                )
            return common
        if not isinstance(evidence, dict):
            raise ValueError(
                f"{tid}/{edition}: fuente territorial marcada preparada sin preparation_evidence"
            )
        # T-349: solo el id canónico exacto es reutilizable; un registro con id legacy se informa y no se reutiliza.
        prefix = (f"ddd-source-package-{tid}-{edition}-",)
        legacy_prefix = tuple(f"ddd-source-package-{v}-{edition}-" for v in variantes(tid))
        if str(evidence.get("artifact_name") or "").startswith(legacy_prefix) and not str(evidence.get("artifact_name") or "").startswith(prefix):
            common["rejected_reason"] = "ID_NO_CANONICO"
            common["rejected_artifact_name"] = str(evidence.get("artifact_name"))
            return common
        run_id, artifact_name, artifact_sha256 = _artifact_fields(
            evidence, expected_prefix=prefix, label=f"{tid}/{edition} registro territorial"
        )
        declaration_rel = state.get("territorial_source_declaration")
        population_year = int(edition)
        section_year = int(edition)
        if declaration_rel:
            declaration_path = ruta_existente(raiz_motor(root), str(declaration_rel))
            if not declaration_path.is_file():
                raise ValueError(f"{tid}/{edition}: declaración territorial inexistente: {declaration_rel}")
            declaration = _load_yaml(declaration_path)
            territory = declaration.get("territory") or {}
            if str(territory.get("id") or "") != str(tid):  # T-349: id canónico exacto
                raise ValueError(f"{tid}/{edition}: declaración territorial pertenece a otro territorio")
            legacy_year = int(territory.get("source_year", territory.get("edition", edition)))
            population_year = int(territory.get("population_year", legacy_year))
            section_year = int(territory.get("section_year", legacy_year))
        try:
            pkg_population, pkg_section = _package_years(root, evidence)
        except ReferenciaNoAcreditada as exc:
            # T-600: falla cerrado: sin años acreditados del paquete no se reutiliza; P10 lo prepara de nuevo.
            common.update(rejected_reason="REFERENCIA_TEMPORAL_NO_ACREDITADA", rejected_artifact_name=artifact_name,
                          rejected_detail=str(exc), population_year=population_year, section_year=section_year)
            return common
        if (pkg_population, pkg_section) != (population_year, section_year):
            # T-600: el paquete registrado es de otra referencia temporal: no se reutiliza, se prepara de nuevo.
            common.update(
                rejected_reason="REFERENCIA_TEMPORAL_DISTINTA",
                rejected_artifact_name=artifact_name,
                package_population_year=pkg_population,
                package_section_year=pkg_section,
                population_year=population_year,
                section_year=section_year,
            )
            return common
        common.update(
            registered=True,
            run_id=run_id,
            artifact_name=artifact_name,
            artifact_sha256=artifact_sha256,
            population_year=population_year,
            section_year=section_year,
            source_year=population_year if population_year == section_year else None,
            receipt_path=(state.get("preparation_evidence") or {}).get("receipt_path"),
            evidence_path="configuracion/catalogo_preparacion.yaml#preparation_evidence",
        )
        return common

    if kind == "electoral":
        prepared = bool(state.get("electoral_source_prepared"))
        evidence_map = state.get("evidence") or {}
        evidence_rel = evidence_map.get("electoral_source") if isinstance(evidence_map, dict) else None
        if not prepared:
            if evidence_rel:
                raise ValueError(
                    f"{tid}/{edition}: evidence.electoral_source existe pero electoral_source_prepared=false"
                )
            return common
        if not evidence_rel:
            raise ValueError(
                f"{tid}/{edition}: fuente electoral marcada preparada sin evidence.electoral_source"
            )
        receipt = ruta_existente(raiz_motor(root), str(evidence_rel))
        if not receipt.is_file():
            raise ValueError(f"{tid}/{edition}: registro electoral inexistente: {evidence_rel}")
        try:
            data = json.loads(receipt.read_text(encoding="utf-8"))
        except Exception as exc:
            raise ValueError(f"{tid}/{edition}: registro electoral ilegible: {evidence_rel}") from exc
        if data.get("schema") == "ddd-election-source-provenance/1.0":
            if not mismo_territorio(str(data.get("territory_id") or ""), str(tid)):
                raise ValueError(f"{tid}/{edition}: procedencia electoral histórica pertenece a otro territorio")
            registry_path = raiz_motor(root) / "configuracion" / "registro_electoral.yaml"
            if registry_path.is_file():
                registry = yaml.safe_load(registry_path.read_text(encoding="utf-8")) or {}
                registered_election = (registry.get("territories") or {}).get(tid)
                if isinstance(registered_election, dict):
                    expected_election_id = str(registered_election.get("election_id") or "")
                    observed_election_id = str(data.get("election_id") or "")
                    if not expected_election_id or observed_election_id != expected_election_id:
                        raise ValueError(
                            f"{tid}/{edition}: procedencia electoral histórica obsoleta: "
                            f"{observed_election_id!r} != {expected_election_id!r}"
                        )
            common.update(
                evidence_path=str(evidence_rel),
                election_id=data.get("election_id"),
                legacy_provenance=True,
            )
            return common
        if data.get("schema") != "ddd.catalog-evidence/1.0":
            raise ValueError(f"{tid}/{edition}: schema electoral no soportado")
        if data.get("kind") != "electoral_source":
            raise ValueError(f"{tid}/{edition}: registro no es electoral_source")
        if not mismo_territorio(str(data.get("territory_id") or ""), str(tid)) or str(data.get("edition") or "") != str(edition):
            raise ValueError(f"{tid}/{edition}: identidad del registro electoral no coincide")
        registry_path = raiz_motor(root) / "configuracion" / "registro_electoral.yaml"
        if registry_path.is_file():
            registry = yaml.safe_load(registry_path.read_text(encoding="utf-8")) or {}
            registered_election = (registry.get("territories") or {}).get(tid)
            if isinstance(registered_election, dict):
                expected_election_id = str(registered_election.get("election_id") or "")
                receipt_election_id = str(data.get("election_id") or "")
                if not expected_election_id or not receipt_election_id:
                    raise ValueError(
                        f"{tid}/{edition}: registro electoral obsoleto: "
                        f"{receipt_election_id!r} != {expected_election_id!r}"
                    )
                if receipt_election_id != expected_election_id:
                    # T-568: evidencia de otra elección (2023 con el registro en 2026): no reutilizable, se prepara.
                    return _otra_eleccion(common, receipt_election_id, expected_election_id, str(evidence_rel))
        # T-349: igualdad exacta con el id canónico; el paquete electoral registrado con id legacy no se reutiliza.
        prefix = (f"ddd-electoral-package-{tid}-{edition}-",)
        legacy_prefix = tuple(f"ddd-electoral-package-{v}-{edition}-" for v in variantes(tid))
        if str(data.get("territory_id") or "") != str(tid) or (
            str(data.get("artifact_name") or "").startswith(legacy_prefix) and not str(data.get("artifact_name") or "").startswith(prefix)
        ):
            common["rejected_reason"] = "ID_NO_CANONICO"
            common["rejected_artifact_name"] = str(data.get("artifact_name") or "")
            return common
        run_id, artifact_name, artifact_sha256 = _artifact_fields(
            data, expected_prefix=prefix, label=f"{tid}/{edition} registro electoral"
        )
        common.update(
            registered=True,
            run_id=run_id,
            artifact_name=artifact_name,
            artifact_sha256=artifact_sha256,
            evidence_path=str(evidence_rel),
            election_id=data.get("election_id"),
        )
        return common

    raise ValueError(f"Tipo de preflight desconocido: {kind}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root-dir", type=Path, default=Path("."))
    ap.add_argument("--kind", required=True, choices=["territorial", "electoral"])
    ap.add_argument("--territory", required=True)
    ap.add_argument("--edition", required=True)
    args = ap.parse_args()
    try:
        result = preflight(args.root_dir, args.kind, args.territory, args.edition)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False))
        return 2
    print(json.dumps({"ok": True, **result}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
