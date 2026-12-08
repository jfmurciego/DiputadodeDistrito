#!/usr/bin/env python3
# CAMBIOS 2026-11-14 (T-332): contratos `rehearsal: true` (ensayo de las generales 2026-11-29): exigen PROVISIONAL, sin
#   owner_production_exception, production_eligible y promotion_allowed en false, y el sha256 de un fichero de ensayo
#   (64 hex, o la marca explícita «PENDIENTE_T333» hasta que el Operador suba el fichero; la 03 falla cerrado). Devuelven `rehearsal`.
#   Formato del feed Minsait del 29-11: supuesto, sin documento; si no encaja → publicar SOLO con infoelectoral_mesas definitivo (propietario).
# ANTERIOR (b): archivo/legacy/herramientas/resolver_contrato_minsait_provisional_pre_ensayo_20261114.py
# CAMBIOS 2026-10-29: owner_production_exception (decided_at, rationale, evidence, max_delta_ratio)
#   hace production_eligible=true si la diferencia con el definitivo no supera el máximo.
# ANTERIOR: archivo/legacy/herramientas/resolver_contrato_minsait_provisional_pre_excepcion_20261029.py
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
from ddd_core.territorio_ids import mismo_territorio  # noqa: E402  (T-220: id viejo o nuevo)

SCHEMA = "ddd-minsait-provisional-contracts/1.0"
DEFAULT_PATH = Path("motor/configuracion/contratos_minsait_provisionales.yaml")
PENDING_SHA = "PENDIENTE_T333"  # marca explícita: solo contratos `rehearsal` no elegibles; la 03 falla cerrado (exit 53)


def resolve(
    *,
    election_id: str,
    territory_id: str,
    election_date: str,
    root_dir: Path = Path("."),
    contract_path: Path = DEFAULT_PATH,
) -> dict:
    path = root_dir / contract_path
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if raw.get("schema") != SCHEMA:
        raise ValueError(f"Schema de contratos Minsait inválido: {raw.get('schema')!r}")
    row = (raw.get("contracts") or {}).get(election_id)
    if row is None:
        raise KeyError(election_id)

    required = {
        "territory_id", "election_date", "source_status", "production_eligible",
        "promotion_allowed", "publisher", "source_url", "source_sha256",
        "expected", "reconciliation",
    }
    missing = sorted(required - set(row))
    if missing:
        raise ValueError(f"Contrato Minsait incompleto {election_id}: {missing}")
    if not mismo_territorio(str(row["territory_id"]), str(territory_id)):
        raise ValueError(
            f"Contrato Minsait de otro territorio: {row['territory_id']} != {territory_id}"
        )
    if str(row["election_date"]) != election_date:
        raise ValueError(
            f"Contrato Minsait de otra fecha: {row['election_date']} != {election_date}"
        )
    if bool(row["production_eligible"]) or bool(row["promotion_allowed"]):
        raise ValueError("Un contrato Minsait provisional no puede ser promocionable")

    rehearsal = row.get("rehearsal") is True
    if rehearsal:
        if row.get("source_status") != "PROVISIONAL" or row.get("owner_production_exception") is not None:
            raise ValueError(f"Contrato de ensayo {election_id}: debe ser PROVISIONAL y sin excepción de producción")
        sha = str(row.get("source_sha256") or "").strip()
        if not str(row.get("source_url") or "").strip() or not (re.fullmatch(r"[0-9a-f]{64}", sha) or sha == PENDING_SHA):
            raise ValueError(f"Contrato de ensayo {election_id}: source_url vacío o source_sha256 ni 64 hex ni {PENDING_SHA}")
    expected = row["expected"] or {}
    for key in ("ccaa", "provinces", "sections", "polling_stations", "candidate_votes"):
        if expected.get(key) in (None, ""):
            raise ValueError(f"Contrato Minsait sin expected.{key}: {election_id}")

    reconciliation = row["reconciliation"] or {}
    definitive = reconciliation.get("definitive") or {}
    for key in ("publisher", "url", "candidate_votes"):
        if definitive.get(key) in (None, ""):
            raise ValueError(f"Contrato Minsait sin reconciliation.definitive.{key}: {election_id}")
    delta = int(definitive["candidate_votes"]) - int(expected["candidate_votes"])
    declared_delta = int(reconciliation.get("delta_definitive_minus_provisional"))
    if delta != declared_delta:
        raise ValueError(
            f"Delta de reconciliación inválido para {election_id}: {declared_delta} != {delta}"
        )

    # Excepción del propietario: un contrato provisional puede ir a producción si la diferencia con
    # el definitivo declarado no supera max_delta_ratio. Sin excepción completa sigue sin serlo.
    exception = row.get("owner_production_exception")
    production_eligible = False
    if exception is not None:
        if not isinstance(exception, dict) or any(
            exception.get(k) in (None, "") for k in ("decided_at", "rationale", "evidence", "max_delta_ratio")
        ):
            raise ValueError(f"Excepción de producción incompleta para {election_id}")
        ratio = abs(declared_delta) / int(definitive["candidate_votes"])
        if ratio > float(exception["max_delta_ratio"]):
            raise ValueError(
                f"Excepción de producción rechazada para {election_id}: delta {ratio:.4%} > {float(exception['max_delta_ratio']):.4%}"
            )
        production_eligible = True

    return {
        "election_id": election_id,
        **row,
        "production_eligible": production_eligible,
        "rehearsal": rehearsal,
        "expected": {
            "ccaa": str(expected["ccaa"]).zfill(2),
            "provinces": int(expected["provinces"]),
            "sections": int(expected["sections"]),
            "polling_stations": int(expected["polling_stations"]),
            "candidate_votes": int(expected["candidate_votes"]),
        },
        "reconciliation": {
            **reconciliation,
            "definitive": {
                **definitive,
                "candidate_votes": int(definitive["candidate_votes"]),
            },
            "delta_definitive_minus_provisional": declared_delta,
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--election-id", required=True)
    ap.add_argument("--territory-id", required=True)
    ap.add_argument("--election-date", required=True)
    ap.add_argument("--root-dir", type=Path, default=Path("."))
    ap.add_argument("--contract-path", type=Path, default=DEFAULT_PATH)
    ap.add_argument("--output", type=Path)
    ns = ap.parse_args()
    try:
        payload = resolve(
            election_id=ns.election_id,
            territory_id=ns.territory_id,
            election_date=ns.election_date,
            root_dir=ns.root_dir,
            contract_path=ns.contract_path,
        )
    except KeyError:
        raise SystemExit(3)
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if ns.output:
        ns.output.write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()
