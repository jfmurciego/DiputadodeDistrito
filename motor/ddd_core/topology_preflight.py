#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: Preflight topológico territorial genérico
VERSIÓN: 1.3.0
FECHA: 2026-12-18
ESTADO: candidato
QUÉ HACE: separa grafo físico, componentes administrativas acreditadas, pasarelas declaradas y grafo operativo; emite READY, NEEDS_POLICY o BLOCKED sin ejecutar M01-M03.
CAMBIOS: 1.3.0 (auditoría P40; M-A2-14): `validate_topology_bridges` comprueba el `source` de cada puente. Un `source` con forma de
  referencia `<ruta>#<clave>` debe resolver a un fichero existente bajo `motor/` y a una clave que liste el par `u,v` (registro
  `configuracion/particiones_insulares_2025.json#<territorio>` o un contrato gobernado con ruta punteada); si no, el puente se rechaza.
  Política `source_policy`: «references» (por defecto; un `source` de texto libre se acepta como hasta 1.2.0), «strict» (todo `source` debe
  resolver) y «off». Parámetro opcional `endpoint_distance_m` (par ordenado → metros): lo escribe en cada puente aceptado como dato
  (`endpoint_distance_m`), sin umbral; sin él, la salida es la de 1.2.0. Función nueva `resolve_bridge_source`.
  1.2.0: una re-descarga INE de la misma edición y año de secciones con otra huella de paquete
  conserva la acreditación (binding=SECTION_YEAR_REBOUND); la pertenencia exacta de cada componente
  declarada se sigue verificando en M03. Otra edición o año de secciones sigue siendo obsoleta.
MOTIVO: 1.3.0 — la auditoría del 18-12 (H-A2-12) añadió a un contrato de Baleares un puente Menorca–Formentera con un `source`
  inexistente y otro Mallorca–Menorca ausente del registro: M02 aceptó ambos. Solo 3 contratos (nac07, nac35, nac38) declaran un
  `source` resoluble; el resto usa texto libre (hallazgo para el propietario): por eso la política por defecto no lo rechaza.
ANTERIOR: archivo/legacy/ddd_core/topology_preflight_v1.2.0_20261218.py
"""
from __future__ import annotations

import json
from collections import defaultdict, deque
from pathlib import Path
from typing import Any, Iterable, Mapping

DECISIONS = {"READY", "NEEDS_POLICY", "BLOCKED"}
REQUIRED_BRIDGE_KEYS = ("u", "v", "admin_scope", "edge_type", "reason", "source")
TOPOLOGY_ACCREDITATION_SCHEMA = "ddd.topology-accreditation.v1"
REQUIRED_COMPONENT_KEYS = ("admin_scope", "components", "reason", "source", "evidence")
BRIDGE_SOURCE_POLICIES = ("off", "references", "strict")
DEFAULT_BRIDGE_SOURCE_POLICY = "references"
MOTOR_ROOT = Path(__file__).resolve().parents[1]  # las rutas de `source` son relativas a motor/


def _components(nodes: Iterable[str], edges: Iterable[tuple[str, str]]) -> list[list[str]]:
    nodes = sorted({str(n) for n in nodes})
    adj = {n: set() for n in nodes}
    for u, v in edges:
        u, v = str(u), str(v)
        if u in adj and v in adj and u != v:
            adj[u].add(v)
            adj[v].add(u)
    seen = set()
    out = []
    for start in nodes:
        if start in seen:
            continue
        q = deque([start])
        seen.add(start)
        comp = []
        while q:
            cur = q.popleft()
            comp.append(cur)
            for nxt in sorted(adj[cur]):
                if nxt not in seen:
                    seen.add(nxt)
                    q.append(nxt)
        out.append(sorted(comp))
    return out


def _group_components(units: Mapping[str, Mapping[str, Any]], edges: set[tuple[str, str]], field: str) -> dict[str, list[list[str]]]:
    groups: dict[str, list[str]] = defaultdict(list)
    for uid, meta in units.items():
        groups[str(meta.get(field, ""))].append(str(uid))
    result = {}
    for key, members in groups.items():
        member_set = set(members)
        group_edges = {(u, v) for u, v in edges if u in member_set and v in member_set}
        result[key] = _components(members, group_edges)
    return result


def _edge(u: Any, v: Any) -> tuple[str, str]:
    a, b = str(u), str(v)
    return (a, b) if a < b else (b, a)


def _scope_nodes(units: Mapping[str, Mapping[str, Any]], admin_scope: str) -> tuple[set[str], str | None]:
    if admin_scope.startswith("province:"):
        expected = admin_scope.split(":", 1)[1].zfill(2)
        return {
            str(uid) for uid, meta in units.items()
            if str(meta.get("province", "")).zfill(2) == expected
        }, None
    if admin_scope.startswith("municipality:"):
        expected = admin_scope.split(":", 1)[1]
        return {
            str(uid) for uid, meta in units.items()
            if str(meta.get("municipality", "")) == expected
        }, None
    return set(), f"unsupported admin_scope: {admin_scope}"


def _canonical_components(groups: Iterable[Iterable[Any]]) -> tuple[tuple[str, ...], ...]:
    rows = [tuple(sorted(str(value) for value in group)) for group in groups]
    return tuple(sorted(rows, key=lambda row: (-len(row), row[0] if row else "")))


def topology_source_binding(cfg: Mapping[str, Any]) -> dict[str, Any]:
    """Identity of the prepared source that topology exceptions are accredited against."""
    meta = cfg.get("meta") or {}
    validation = cfg.get("validation") or {}
    baseline = validation.get("source_baseline") or {}
    section_year = meta.get("source_section_year", baseline.get("section_year"))
    try:
        section_year = int(section_year) if section_year not in (None, "") else None
    except (TypeError, ValueError):
        section_year = None
    return {
        "edition": str(meta.get("year") or ""),
        "section_year": section_year,
        "package_sha256": str(baseline.get("package_sha256") or ""),
        "compatibility_identity_sha256": str(baseline.get("compatibility_identity_sha256") or ""),
    }


def validate_topology_accreditation_binding(cfg: Mapping[str, Any]) -> dict[str, Any]:
    """Fail closed when a source-bound topology accreditation no longer matches the input."""
    validation = cfg.get("validation") or {}
    accreditation = validation.get("topology_accreditation")
    if not accreditation:
        return {"present": False, "valid": True, "declared": None, "current": topology_source_binding(cfg)}

    if not isinstance(accreditation, Mapping):
        return {
            "present": True, "valid": False,
            "reason": "topology_accreditation must be an object",
            "declared": None, "current": topology_source_binding(cfg),
        }
    if accreditation.get("schema") != TOPOLOGY_ACCREDITATION_SCHEMA:
        return {
            "present": True, "valid": False,
            "reason": f"unsupported topology accreditation schema: {accreditation.get('schema')}",
            "declared": accreditation.get("source_binding"),
            "current": topology_source_binding(cfg),
        }

    declared = accreditation.get("source_binding")
    current = topology_source_binding(cfg)
    required = ("edition", "section_year", "package_sha256", "compatibility_identity_sha256")
    if not isinstance(declared, Mapping) or any(declared.get(key) in (None, "") for key in required):
        return {
            "present": True, "valid": False,
            "reason": "topology accreditation source_binding is incomplete",
            "declared": dict(declared) if isinstance(declared, Mapping) else declared,
            "current": current,
        }
    normalized = {
        "edition": str(declared.get("edition") or ""),
        "section_year": int(declared["section_year"]),
        "package_sha256": str(declared.get("package_sha256") or ""),
        "compatibility_identity_sha256": str(declared.get("compatibility_identity_sha256") or ""),
    }
    if normalized != current:
        mismatch = [key for key in required if normalized.get(key) != current.get(key)]
        if set(mismatch) <= {"package_sha256", "compatibility_identity_sha256"}:
            return {
                "present": True, "valid": True, "binding": "SECTION_YEAR_REBOUND",
                "reason": "same edition and section_year; package re-downloaded: " + ", ".join(mismatch),
                "declared": normalized, "current": current,
            }
        return {
            "present": True, "valid": False,
            "reason": "stale topology accreditation; source binding changed: " + ", ".join(mismatch),
            "declared": normalized, "current": current,
        }
    return {"present": True, "valid": True, "binding": "EXACT", "declared": normalized, "current": current}


def _validate_administrative_component_evidence(
    *,
    evidence: Any,
    scope: str,
    scope_nodes: set[str],
    declared_components: list[list[str]],
) -> str | None:
    """Require structured evidence tied to exact declared members and components."""
    if not isinstance(evidence, Mapping) or not evidence:
        return "evidence must be a non-empty object"

    correspondence = evidence.get("section_correspondence")
    if isinstance(correspondence, Mapping):
        records = [dict(correspondence)]
    elif (
        isinstance(correspondence, list)
        and correspondence
        and all(isinstance(item, Mapping) for item in correspondence)
    ):
        records = [dict(item) for item in correspondence]
    else:
        return "evidence.section_correspondence must be a non-empty object or list of objects"

    canonical_declared = {
        tuple(sorted(str(value) for value in component))
        for component in declared_components
    }
    for index, record in enumerate(records):
        prefix = f"evidence.section_correspondence[{index}]"
        section = str(record.get("section") or "")
        component_raw = record.get("component_sections")
        if not section:
            return f"{prefix}.section is required"
        if section not in scope_nodes:
            return f"{prefix}.section does not belong to declared scope {scope}: {section}"
        if (
            not isinstance(component_raw, list)
            or not component_raw
            or any(value in (None, "") for value in component_raw)
        ):
            return f"{prefix}.component_sections must be a non-empty unit list"

        component = tuple(sorted(str(value) for value in component_raw))
        if len(component) != len(set(component)):
            return f"{prefix}.component_sections contains duplicate units"
        foreign = sorted(set(component) - scope_nodes)
        if foreign:
            return f"{prefix}.component_sections contains units outside {scope}: {foreign[:12]}"
        if component not in canonical_declared:
            return f"{prefix}.component_sections does not match any declared component"
        if section not in component:
            return f"{prefix}.section does not belong to the evidenced declared component"

    return None


def validate_administrative_components(
    *,
    units: Mapping[str, Mapping[str, Any]],
    declarations: Iterable[Mapping[str, Any]],
    operational_edges: Iterable[tuple[str, str]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Validate exact administrative component membership without adding operational edges."""
    edges = {_edge(u, v) for u, v in operational_edges if str(u) != str(v)}
    accepted: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    seen_scopes: set[str] = set()

    for raw in declarations:
        if not isinstance(raw, Mapping):
            rejected.append({"rejection_reason": "administrative component declaration must be an object"})
            continue
        rec = dict(raw)
        missing = [key for key in REQUIRED_COMPONENT_KEYS if rec.get(key) in (None, "")]
        if missing:
            rejected.append({**rec, "rejection_reason": "missing declarative fields: " + ", ".join(missing)})
            continue
        if "district_id" in rec:
            rejected.append({**rec, "rejection_reason": "district_id-dependent component declarations are forbidden"})
            continue
        scope = str(rec["admin_scope"])
        if scope in seen_scopes:
            rejected.append({**rec, "rejection_reason": f"duplicate administrative component declaration: {scope}"})
            continue
        seen_scopes.add(scope)

        scope_nodes, scope_error = _scope_nodes(units, scope)
        if scope_error:
            rejected.append({**rec, "rejection_reason": scope_error})
            continue
        if not scope_nodes:
            rejected.append({**rec, "rejection_reason": f"declared scope has no units: {scope}"})
            continue

        raw_components = rec.get("components")
        if (
            not isinstance(raw_components, list)
            or len(raw_components) < 2
            or any(not isinstance(group, list) or not group for group in raw_components)
        ):
            rejected.append({**rec, "rejection_reason": "components must contain at least two non-empty unit lists"})
            continue
        declared_components = [[str(value) for value in group] for group in raw_components]
        flattened = [value for group in declared_components for value in group]
        if len(flattened) != len(set(flattened)):
            rejected.append({**rec, "rejection_reason": "administrative components contain duplicate units"})
            continue
        if set(flattened) != scope_nodes:
            missing_nodes = sorted(scope_nodes - set(flattened))
            foreign_nodes = sorted(set(flattened) - scope_nodes)
            rejected.append({
                **rec,
                "rejection_reason": (
                    f"administrative component membership no longer covers {scope}; "
                    f"missing={missing_nodes[:12]} foreign={foreign_nodes[:12]}"
                ),
            })
            continue

        evidence_error = _validate_administrative_component_evidence(
            evidence=rec.get("evidence"),
            scope=scope,
            scope_nodes=scope_nodes,
            declared_components=declared_components,
        )
        if evidence_error:
            rejected.append({**rec, "rejection_reason": evidence_error})
            continue

        scope_edges = {(u, v) for u, v in edges if u in scope_nodes and v in scope_nodes}
        observed = _components(scope_nodes, scope_edges)
        if _canonical_components(declared_components) != _canonical_components(observed):
            rejected.append({
                **rec,
                "rejection_reason": (
                    f"accredited administrative components no longer match observed topology for {scope}; "
                    f"observed={observed}"
                ),
            })
            continue
        accepted.append({
            **rec,
            "admin_scope": scope,
            "components": [list(group) for group in _canonical_components(declared_components)],
            "component_count": len(observed),
        })

    return accepted, rejected


def _normalized_id(value: Any) -> str:
    """Section ids compare as text; digit strings also ignore leading zeros that a YAML integer drops."""
    text = str(value).strip()
    return str(int(text)) if text.isdecimal() else text


def _load_source_document(path: Path) -> Any:
    suffix = path.suffix.lower()
    text = path.read_text(encoding="utf-8")
    if suffix == ".json":
        return json.loads(text)
    if suffix in (".yaml", ".yml"):
        import yaml  # solo si hace falta: el módulo no depende de PyYAML para el resto de funciones

        return yaml.safe_load(text)
    raise ValueError(f"unsupported source file type: {suffix or '(none)'}")


def _source_node(document: Any, key: str) -> tuple[bool, Any]:
    """(exists, node): `key` is a dotted path from the document root or, in a registry, a name under `territories`."""
    node = document
    for part in key.split("."):
        if isinstance(node, Mapping) and part in node:
            node = node[part]
        else:
            node = None
            break
    else:
        return True, node
    territories = document.get("territories") if isinstance(document, Mapping) else None
    if isinstance(territories, Mapping) and key in territories:
        return True, territories[key]
    return False, None


def resolve_bridge_source(
    source: Any,
    u: Any,
    v: Any,
    *,
    root: Path | str | None = None,
    cache: dict[Path, Any] | None = None,
) -> dict[str, Any]:
    """Resolve a bridge `source` written as `<path>#<key>` against files under `root` (default: `motor/`).

    `status` is `resolved` (the file exists, the key exists and lists the pair u,v), `free_text` (no `#`: nothing to
    resolve) or `unresolved` (with `reason`). Paths that leave `root` never resolve.
    """
    text = str(source or "").strip()
    if "#" not in text:
        return {"status": "free_text", "reason": "source is free text, not '<path>#<key>'"}
    path_text, _, key = (part.strip() for part in text.partition("#"))
    if not path_text or not key:
        return {"status": "unresolved", "reason": f"source must be '<path>#<key>': {text}"}
    base = Path(root if root is not None else MOTOR_ROOT).resolve()
    target = (base / path_text).resolve()
    if target != base and base not in target.parents:
        return {"status": "unresolved", "reason": f"source path leaves the root: {path_text}"}
    if not target.is_file():
        return {"status": "unresolved", "reason": f"source file does not exist: {path_text}"}
    cache = cache if cache is not None else {}
    if target not in cache:
        try:
            cache[target] = _load_source_document(target)
        except Exception as exc:  # ValueError, OSError, JSON/YAML errors: all mean "cannot be read"
            return {"status": "unresolved", "reason": f"source file unreadable: {path_text} ({type(exc).__name__})"}
    exists, node = _source_node(cache[target], key)
    if not exists:
        return {"status": "unresolved", "reason": f"source key does not exist in {path_text}: {key}"}
    if isinstance(node, Mapping):
        node = node.get("bridges")
    if not isinstance(node, list):
        return {"status": "unresolved", "reason": f"source key does not list bridges: {key}"}
    wanted = frozenset((_normalized_id(u), _normalized_id(v)))
    for item in node:
        if isinstance(item, Mapping):
            pair = (item.get("u"), item.get("v"))
        elif isinstance(item, (list, tuple)) and len(item) == 2:
            pair = (item[0], item[1])
        else:
            continue
        if pair[0] is not None and pair[1] is not None and frozenset(map(_normalized_id, pair)) == wanted:
            return {"status": "resolved", "file": path_text, "key": key}
    return {"status": "unresolved", "reason": f"bridge pair is not listed under source key {key} in {path_text}"}


def validate_topology_bridges(
    *,
    units: Mapping[str, Mapping[str, Any]],
    bridges: Iterable[Mapping[str, Any]],
    base_edges: Iterable[tuple[str, str]],
    source_policy: str = DEFAULT_BRIDGE_SOURCE_POLICY,
    source_root: Path | str | None = None,
    endpoint_distance_m: Mapping[tuple[str, str], float] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], set[tuple[str, str]]]:
    """Validate bridges once, against the induced graph of each declared scope.

    `source_policy`: "references" rejects a `source` written as `<path>#<key>` that does not resolve (see
    `resolve_bridge_source`) and accepts free text; "strict" also rejects free text; "off" skips the check.
    `endpoint_distance_m` (ordered pair -> metres) is copied to each accepted bridge as data, with no threshold.
    """
    if source_policy not in BRIDGE_SOURCE_POLICIES:
        raise ValueError(f"unknown bridge source_policy: {source_policy}")
    source_cache: dict[Path, Any] = {}
    ids = {str(x) for x in units}
    operational_edges = {_edge(u, v) for u, v in base_edges if str(u) != str(v)}
    accepted: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []

    for raw in bridges:
        if not isinstance(raw, Mapping):
            rejected.append({"rejection_reason": "bridge must be an object"})
            continue
        b = dict(raw)
        missing = [k for k in REQUIRED_BRIDGE_KEYS if b.get(k) in (None, "")]
        if missing:
            rejected.append({**b, "rejection_reason": f"missing declarative fields: {', '.join(missing)}"})
            continue
        if "district_id" in b:
            rejected.append({**b, "rejection_reason": "district_id-dependent exceptions are forbidden"})
            continue

        u, v = str(b["u"]), str(b["v"])
        if u == v:
            rejected.append({**b, "rejection_reason": "bridge endpoints must be different"})
            continue
        if u not in ids or v not in ids:
            rejected.append({**b, "rejection_reason": "bridge endpoint does not exist"})
            continue

        scope = str(b["admin_scope"])
        scope_nodes, scope_error = _scope_nodes(units, scope)
        if scope_error:
            rejected.append({**b, "rejection_reason": scope_error})
            continue
        if u not in scope_nodes or v not in scope_nodes:
            rejected.append({**b, "rejection_reason": f"bridge endpoints do not belong to declared scope {scope}"})
            continue

        scope_edges = {(a, c) for a, c in operational_edges if a in scope_nodes and c in scope_nodes}
        before_components = _components(scope_nodes, scope_edges)
        component_of = {uid: i for i, comp in enumerate(before_components) for uid in comp}
        if component_of.get(u) == component_of.get(v):
            rejected.append({**b, "rejection_reason": "bridge does not resolve a diagnosed disconnection inside declared scope"})
            continue

        candidate = _edge(u, v)
        after_scope_edges = set(scope_edges)
        after_scope_edges.add(candidate)
        after_components = _components(scope_nodes, after_scope_edges)
        if len(after_components) >= len(before_components):
            rejected.append({**b, "rejection_reason": "bridge does not reduce components inside declared scope"})
            continue

        if source_policy != "off":
            resolution = resolve_bridge_source(b["source"], u, v, root=source_root, cache=source_cache)
            if resolution["status"] == "unresolved" or (source_policy == "strict" and resolution["status"] != "resolved"):
                rejected.append({**b, "rejection_reason": f"bridge source does not resolve: {resolution['reason']}"})
                continue

        operational_edges.add(candidate)
        row = {**b, "u": candidate[0], "v": candidate[1]}
        if endpoint_distance_m is not None and endpoint_distance_m.get(candidate) is not None:
            row["endpoint_distance_m"] = round(float(endpoint_distance_m[candidate]), 3)
        accepted.append(row)

    return accepted, rejected, operational_edges


def evaluate_topology_preflight(
    *,
    units: Mapping[str, Mapping[str, Any]],
    contacts: Iterable[Mapping[str, Any]],
    bridges: Iterable[Mapping[str, Any]],
    min_shared_border_m: float,
    productive_continental: bool = True,
    administrative_components: Iterable[Mapping[str, Any]] = (),
    accreditation_error: str | None = None,
) -> dict[str, Any]:
    ids = {str(x) for x in units}
    bridge_list = [dict(x) for x in bridges]
    component_declarations = [dict(x) for x in administrative_components]
    reasons: list[str] = []
    blocking: list[str] = []
    physical_edges: set[tuple[str, str]] = set()
    point_contacts_removed: list[dict[str, Any]] = []
    edges_below_threshold: list[dict[str, Any]] = []

    if productive_continental and (not isinstance(min_shared_border_m, (int, float)) or min_shared_border_m <= 0):
        blocking.append("productive continental territories require min_shared_border_m > 0")

    for item in contacts:
        u, v = str(item.get("u")), str(item.get("v"))
        if u not in ids or v not in ids or u == v:
            continue
        shared = float(item.get("shared_border_m", 0.0))
        rec = {"u": min(u, v), "v": max(u, v), "shared_border_m": shared}
        if shared <= 0:
            point_contacts_removed.append(rec)
        elif shared < min_shared_border_m:
            edges_below_threshold.append(rec)
        else:
            physical_edges.add(_edge(u, v))

    physical_components = _components(ids, physical_edges)
    accepted, rejected, operational_edges = validate_topology_bridges(
        units=units,
        bridges=bridge_list,
        base_edges=physical_edges,
    )
    if rejected:
        blocking.extend(item["rejection_reason"] for item in rejected)
    component_accepted, component_rejected = validate_administrative_components(
        units=units,
        declarations=component_declarations,
        operational_edges=operational_edges,
    )
    if accreditation_error:
        blocking.append(accreditation_error)
    if component_rejected:
        blocking.extend(item["rejection_reason"] for item in component_rejected)

    operational_components = _components(ids, operational_edges)
    province_components = _group_components(units, operational_edges, "province")
    municipality_components = _group_components(units, operational_edges, "municipality")
    isolated = sorted(uid for uid in ids if not any(uid in e for e in operational_edges))
    multipart = sorted(uid for uid, meta in units.items() if bool(meta.get("multipart")))

    admitted_scopes = {str(item["admin_scope"]) for item in component_accepted}
    unresolved_provinces = sorted(
        k for k, comps in province_components.items()
        if k and len(comps) > 1 and f"province:{k}" not in admitted_scopes
    )
    unresolved_municipalities = sorted(
        k for k, comps in municipality_components.items()
        if k and len(comps) > 1 and f"municipality:{k}" not in admitted_scopes
    )

    if blocking:
        decision = "BLOCKED"
        reasons.extend(sorted(set(blocking)))
    elif unresolved_provinces or unresolved_municipalities:
        decision = "NEEDS_POLICY"
        if unresolved_provinces:
            reasons.append("disconnected provinces: " + ", ".join(unresolved_provinces))
        if unresolved_municipalities:
            reasons.append("disconnected municipalities: " + ", ".join(unresolved_municipalities))
    else:
        decision = "READY"
        if component_accepted:
            reasons.append("disconnected administrative scopes match source-bound accredited components")
        else:
            reasons.append("each administrative scope is operationally connected under declared policy")

    return {
        "schema_version": "1.0.1",
        "decision": decision,
        "reasons": reasons,
        "min_shared_border_m": min_shared_border_m,
        "physical_edges": len(physical_edges),
        "point_contacts_removed": point_contacts_removed,
        "edges_below_threshold": edges_below_threshold,
        "components": {
            "territorial_physical": physical_components,
            "territorial_operational": operational_components,
            "provincial": province_components,
            "municipal": municipality_components,
        },
        "isolated_sections": isolated,
        "multipart_sections": multipart,
        "bridges": {
            "requested": len(bridge_list),
            "accepted": accepted,
            "rejected": rejected,
        },
        "administrative_components": {
            "requested": len(component_declarations),
            "accepted": component_accepted,
            "rejected": component_rejected,
        },
        "operational_edges": len(operational_edges),
    }
