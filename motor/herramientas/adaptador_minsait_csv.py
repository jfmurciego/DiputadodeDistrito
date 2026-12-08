#!/usr/bin/env python3
# CAMBIOS 2026-11-14 (T-291, D-65): --section-equivalence declara en el contrato la tabla gobernada de equivalencia de
#   seccionados (section_reconciliation.equivalence_table: ruta relativa al repo, sha256 y columnas) que consume M07 7.4.0.
#   Sin el argumento, el contrato no cambia.
# ANTERIOR (d): archivo/legacy/herramientas/adaptador_minsait_csv_pre_equivalencia_20261114.py
# CAMBIOS 2026-10-30: --source-class y --adapter-label para fuentes oficiales convertidas al mismo CSV
#   largo por mesa (Infoelectoral, Ministerio del Interior); por defecto, provisional_mirror/minsait_csv/1.1.
# ANTERIOR (c): archivo/legacy/herramientas/adaptador_minsait_csv_pre_source_class_20261030.py
# CAMBIOS 2026-10-29 (b): el contrato declara sources[0].retrieved_at (M07 lo exige; Extremadura fallaba).
# ANTERIOR (b): archivo/legacy/herramientas/adaptador_minsait_csv_pre_retrieved_at_20261029.py
# CAMBIOS 2026-10-29: --production-eligible para contratos con owner_production_exception.
# ANTERIOR: archivo/legacy/herramientas/adaptador_minsait_csv_pre_excepcion_20261029.py
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
import sys as _sys_t754  # noqa: E402
if str(Path(__file__).resolve().parents[1]) not in _sys_t754.path:  # T-754: los paquetes viven en motor/ (se ejecuta por ruta)
    _sys_t754.path.insert(0, str(Path(__file__).resolve().parents[1]))
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)

REPO_ROOT = Path(__file__).resolve().parents[2]
EQUIVALENCE_REQUIRED_COLUMNS = {"tipo", "peso_poblacion"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _code(value: object, width: int) -> str:
    text = str(value or "").strip()
    if not text:
        raise ValueError("Código territorial vacío")
    try:
        text = str(int(float(text)))
    except ValueError:
        pass
    if not text.isdigit():
        raise ValueError(f"Código territorial no numérico: {value!r}")
    return text.zfill(width)


def section_equivalence_record(path: Path, *, root: Path = REPO_ROOT) -> dict[str, str]:
    """Registro equivalence_table de una tabla versionada en el repo: las dos primeras columnas son origen y destino."""
    resolved = (path if path.is_absolute() else root / path).resolve()
    try:
        relative = resolved.relative_to(raiz_motor(root).resolve()).as_posix()  # T-754: el contrato guarda rutas relativas a motor/
    except ValueError as exc:
        raise ValueError(f"La tabla de equivalencia debe estar versionada en el repositorio: {path}") from exc
    with resolved.open(encoding="utf-8", newline="") as fh:
        header = next(csv.reader(fh))
    if len(header) < 2 or not EQUIVALENCE_REQUIRED_COLUMNS <= set(header):
        raise ValueError(f"Tabla de equivalencia sin columnas origen/destino/tipo/peso_poblacion: {header}")
    return {"path": relative, "sha256": sha256(resolved), "source_column": header[0],
            "target_column": header[1], "decision": "D-65"}


def build(
    source: Path,
    out: Path,
    *,
    territory_id: str,
    election_id: str,
    election_date: str,
    edition: str,
    expected_sha256: str,
    expected_ccaa: str,
    expected_provinces: int,
    expected_sections: int,
    expected_polling_stations: int,
    expected_candidate_votes: int,
    source_url: str,
    publisher: str,
    source_status: str = "PROVISIONAL",
    definitive_reference_publisher: str = "",
    definitive_reference_url: str = "",
    definitive_candidate_votes: int | None = None,
    expected_delta_definitive_minus_provisional: int | None = None,
    production_eligible: bool = False,
    retrieved_at: str = "",
    source_class: str = "provisional_mirror",
    adapter_label: str = "minsait_csv/1.1",
    section_equivalence: Path | None = None,
) -> dict:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).isoformat()
    actual_sha = sha256(source)
    if actual_sha.lower() != expected_sha256.lower():
        raise ValueError(f"SHA-256 Minsait no coincide: {actual_sha}")

    aggregated: dict[tuple[str, str], int] = defaultdict(int)
    sections: set[str] = set()
    polling_stations: set[tuple[str, str]] = set()
    parties: set[str] = set()
    candidate_votes = 0
    raw_rows = 0
    provinces: set[str] = set()

    with source.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        required = {
            "codigo_ccaa", "codigo_provincia", "codigo_municipio",
            "codigo_distrito", "codigo_seccion", "codigo_mesa",
            "partido", "votos",
        }
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"CSV Minsait sin columnas requeridas: {sorted(missing)}")

        for row in reader:
            raw_rows += 1
            ccaa = _code(row["codigo_ccaa"], 2)
            if ccaa != expected_ccaa:
                raise ValueError(f"CCAA inesperada: {ccaa} != {expected_ccaa}")
            prov = _code(row["codigo_provincia"], 2)
            muni = _code(row["codigo_municipio"], 3)
            dist = _code(row["codigo_distrito"], 2)
            sec = _code(row["codigo_seccion"], 3)
            mesa = str(row["codigo_mesa"] or "").strip()
            if not mesa:
                raise ValueError("Mesa vacía")
            cusec = prov + muni + dist + sec
            if len(cusec) != 10:
                raise ValueError(f"CUSEC inválido: {cusec}")
            party = str(row["partido"] or row.get("siglas") or row.get("denominacion") or "").strip()
            if not party:
                raise ValueError("Fila sin candidatura")
            votes = int(str(row["votos"] or "0").strip())
            if votes < 0:
                raise ValueError("Votos negativos")

            provinces.add(prov)
            sections.add(cusec)
            polling_stations.add((cusec, mesa))
            parties.add(party)
            aggregated[(cusec, party)] += votes
            candidate_votes += votes

    if len(sections) != expected_sections:
        raise ValueError(f"Secciones Minsait: {len(sections)} != {expected_sections}")
    if len(polling_stations) != expected_polling_stations:
        raise ValueError(
            f"Mesas Minsait: {len(polling_stations)} != {expected_polling_stations}"
        )
    if candidate_votes != expected_candidate_votes:
        raise ValueError(
            f"Votos a candidaturas Minsait: {candidate_votes} != {expected_candidate_votes}"
        )
    if len(provinces) != expected_provinces:
        raise ValueError(
            f"Provincias Minsait: {len(provinces)} != {expected_provinces}"
        )

    reconciliation: dict[str, object] = {
        "policy": "provisional_source_only",
        "status": "PROVISIONAL_ONLY",
        "allowed_result_only_sections": [],
        "allowed_map_only_sections": [],
    }
    if definitive_candidate_votes is not None:
        delta = definitive_candidate_votes - candidate_votes
        if (
            expected_delta_definitive_minus_provisional is not None
            and delta != expected_delta_definitive_minus_provisional
        ):
            raise ValueError(
                "Delta definitivo-provisional Minsait: "
                f"{delta} != {expected_delta_definitive_minus_provisional}"
            )
        reconciliation = {
            "policy": "provisional_vs_definitive_candidate_votes",
            "status": "KNOWN_PROVISIONAL_DELTA",
            "provisional_candidate_votes": candidate_votes,
            "definitive_candidate_votes": definitive_candidate_votes,
            "delta_definitive_minus_provisional": delta,
            "definitive_reference": {
                "publisher": definitive_reference_publisher,
                "url": definitive_reference_url,
            },
            "allowed_result_only_sections": [],
            "allowed_map_only_sections": [],
        }

    out.mkdir(parents=True, exist_ok=True)
    data_dir = out / "data"
    contract_dir = out / "contract"
    data_dir.mkdir(exist_ok=True)
    contract_dir.mkdir(exist_ok=True)

    normalized = data_dir / "resultados_electorales_normalizados.csv"
    with normalized.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=["CUSEC_KEY", "party", "votes"], delimiter=";"
        )
        writer.writeheader()
        for (cusec, party), votes in sorted(aggregated.items()):
            writer.writerow({"CUSEC_KEY": cusec, "party": party, "votes": votes})

    dictionary = contract_dir / "party_dictionary.json"
    dictionary.write_text(
        json.dumps(
            {
                "schema_family": "ddd-party-dictionary",
                "schema_version": "1.0.0",
                "unknown_party_policy": "reject",
                "parties": [
                    {
                        "canonical_id": party,
                        "display_name": party,
                        "aliases": [],
                        "classification": "",
                    }
                    for party in sorted(parties)
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    normalized_sha = sha256(normalized)
    contract = contract_dir / "election_contract.json"
    contract_payload = {
        "schema_family": "ddd-election",
        "schema_version": "1.0.0",
        "election_id": election_id,
        "territory_id": territory_id,
        "title": election_id,
        "election_date": election_date,
        "input_mode": "verifiable_file",
        "boundary_independence": True,
        "sources": [
            {
                "path": "data/resultados_electorales_normalizados.csv",
                "sha256": normalized_sha,
                "publisher": publisher,
                "source_url": source_url,
                "retrieved_at": retrieved_at,
                "source_class": source_class,
                "source_status": source_status,
                "production_eligible": production_eligible,
                "adapter": {
                    "kind": "long_csv",
                    "separator": ";",
                    "section_field": "CUSEC_KEY",
                    "party_field": "party",
                    "votes_field": "votes",
                },
                "upstream_snapshot": {
                    "adapter": adapter_label,
                    "source_sha256": actual_sha,
                    "codigo_ccaa": expected_ccaa,
                    "expected_provinces": expected_provinces,
                    "expected_sections": expected_sections,
                    "expected_polling_stations": expected_polling_stations,
                    "expected_candidate_votes": expected_candidate_votes,
                },
            }
        ],
        "party_dictionary": {
            "path": "contract/party_dictionary.json",
            "sha256": sha256(dictionary),
        },
        "reconciliation": reconciliation,
        "source_verification": {
            "status": source_status,
            "production_eligible": production_eligible,
            "provinces": len(provinces),
            "sections": len(sections),
            "polling_stations": len(polling_stations),
            "raw_rows": raw_rows,
            "records": len(aggregated),
            "candidate_votes": candidate_votes,
            "source_sha256": actual_sha,
        },
    }
    if section_equivalence:
        contract_payload["section_reconciliation"] = {
            "equivalence_table": section_equivalence_record(section_equivalence)
        }
    contract.write_text(
        json.dumps(contract_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    manifest = {
        "schema": "ddd-electoral-package/1.0",
        "decision": "ACQUIRE",
        "adapter": adapter_label,
        "territory_id": territory_id,
        "edition": str(edition),
        "election_id": election_id,
        "election_date": election_date,
        "source_status": source_status,
        "production_eligible": production_eligible,
        "selected_source": {
            "path": "data/resultados_electorales_normalizados.csv",
            "sha256": normalized_sha,
            "bytes": normalized.stat().st_size,
            "source_class": source_class,
            "source_status": source_status,
            "production_eligible": production_eligible,
        },
        "embedded_contract": {
            "election_contract": "contract/election_contract.json",
            "party_dictionary": "contract/party_dictionary.json",
            "contract_sha256": sha256(contract),
            "party_dictionary_sha256": sha256(dictionary),
        },
        "source_sha256": actual_sha,
        "provinces": len(provinces),
        "sections": len(sections),
        "polling_stations": len(polling_stations),
        "raw_rows": raw_rows,
        "records": len(aggregated),
        "parties": len(parties),
        "candidate_votes": candidate_votes,
        "reconciliation": reconciliation,
        "provenance": {
            "publisher": publisher,
            "source_url": source_url,
            "source_status": source_status,
        },
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    (out / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--territory-id", required=True)
    ap.add_argument("--election-id", required=True)
    ap.add_argument("--election-date", required=True)
    ap.add_argument("--edition", default="2025")
    ap.add_argument("--expected-sha256", required=True)
    ap.add_argument("--expected-ccaa", required=True)
    ap.add_argument("--expected-provinces", type=int, required=True)
    ap.add_argument("--expected-sections", type=int, required=True)
    ap.add_argument("--expected-polling-stations", type=int, required=True)
    ap.add_argument("--expected-candidate-votes", type=int, required=True)
    ap.add_argument("--source-url", required=True)
    ap.add_argument("--publisher", required=True)
    ap.add_argument("--source-class", default="provisional_mirror")
    ap.add_argument("--adapter-label", default="minsait_csv/1.1")
    ap.add_argument("--retrieved-at", default="", help="Fecha ISO de obtención del CSV (por defecto, ahora en UTC)")
    ap.add_argument("--source-status", default="PROVISIONAL")
    ap.add_argument("--definitive-reference-publisher", default="")
    ap.add_argument("--definitive-reference-url", default="")
    ap.add_argument("--definitive-candidate-votes", type=int)
    ap.add_argument("--expected-delta-definitive-minus-provisional", type=int)
    ap.add_argument("--production-eligible", action="store_true",
                    help="sólo con owner_production_exception validada por el resolver del contrato")
    ap.add_argument("--section-equivalence", type=Path, default=None,
                    help="tabla de equivalencia de seccionados versionada (D-65), p. ej. "
                         "motor/configuracion/equivalencia_seccionado_ine_2026_a_2023.csv")
    args = ap.parse_args()
    print(
        json.dumps(
            build(
                args.source,
                args.out,
                territory_id=args.territory_id,
                election_id=args.election_id,
                election_date=args.election_date,
                edition=args.edition,
                expected_sha256=args.expected_sha256,
                expected_ccaa=args.expected_ccaa,
                expected_provinces=args.expected_provinces,
                expected_sections=args.expected_sections,
                expected_polling_stations=args.expected_polling_stations,
                expected_candidate_votes=args.expected_candidate_votes,
                source_url=args.source_url,
                publisher=args.publisher,
                source_status=args.source_status,
                definitive_reference_publisher=args.definitive_reference_publisher,
                definitive_reference_url=args.definitive_reference_url,
                definitive_candidate_votes=args.definitive_candidate_votes,
                expected_delta_definitive_minus_provisional=args.expected_delta_definitive_minus_provisional,
                production_eligible=args.production_eligible,
                retrieved_at=args.retrieved_at,
                source_class=args.source_class,
                adapter_label=args.adapter_label,
                section_equivalence=args.section_equivalence,
            ),
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
