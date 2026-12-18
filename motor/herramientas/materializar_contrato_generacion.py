#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Materializa un contrato de generación M01-M06 a partir de fuentes ya preparadas.

La puerta contractual se conserva como validación estructural, pero deja de exigir
industrialización manual territorio a territorio. 01 prepara fuentes y este
materializador completa automáticamente el contrato que 02 necesita.

CAMBIOS 2026-12-18 (i): M-A2-06 (auditoría), `hamilton` y el reparto base de `component_hamilton` calculan cociente y resto en
  enteros (`divmod(k·p, T)`) y comparan los restos sin coma flotante: comparten el denominador T, así que el producto cruzado
  r_i·T > r_j·T se reduce a r_i > r_j. El desempate vigente (resto, población y clave, los tres descendentes) no cambia; tampoco
  suelo, techo, K, atomicidad ni el paso de `component_hamilton` que reasigna asientos por el suelo (sigue como estaba).
MOTIVO (i): con coma flotante el ruido de redondeo contradecía el propio desempate (resto igual y gana el último asiento la de
  menor población: 1.060 de 200.000 repartos aleatorios, 0,53 %). Con los 71 territorios del catálogo (y los 120 de la lista)
  no cambia ningún reparto. Pruebas: test_hamilton_exacto_enteros (propiedad frente a `fractions.Fraction`).
ANTERIOR (i): archivo/legacy/herramientas/materializar_contrato_generacion_pre_hamilton_exacto_20261218.py
CAMBIOS 2026-12-01 (h): T-612, el catálogo territorial maestro es dato de referencia y la preparación ya no lo
  escribe: `update_master_entry` nunca toca `status`; con la fila ya en producción solo comprueba K, k_source,
  k_rationale, contract_level y production_authorization (MASTER_DESALINEADO si difieren); solo el alta (fila
  bootstrap sin K) recibe esos datos.
MOTIVO (h): run 46637207433 (nac43, campaña) cayó con CAPTURA_RUTA_NO_ROBOT porque la preparación reescribía el
  `status` del maestro (generation_ready → source_prepared_pending_pre_m04), fuera de RUTAS_ROBOT (D-147).
ANTERIOR (h): archivo/legacy/herramientas/materializar_contrato_generacion_pre_maestro_solo_lectura_20261201.py
CAMBIOS 2026-11-14 (g): T-311, el resolved_source_contract que se copia al contrato lleva siempre el id canónico
  (aut01…nac52, D-61) en territory.territory_id aunque el paquete P10 reutilizado traiga el legacy (andalucia);
  se recalcula contract_sha256 y el SHA del paquete queda en package_contract_sha256.
MOTIVO (g): la campaña r3 reutilizó paquetes anteriores a T-307 y escribió ids legacy en aut0N_2025.yaml.
ANTERIOR (g): archivo/legacy/herramientas/materializar_contrato_generacion_pre_id_canonico_20261114.py
CAMBIOS 2026-11-02 (f): T-20, un contrato ya completo recibe de nuevo los límites de población que la política declara
  para su territorio (techo, tolerancia, atomicidad, perfil de excepción); antes conservaba los de su creación.
ANTERIOR (f): archivo/legacy/herramientas/materializar_contrato_generacion_pre_limites_politica_20261102.py
CAMBIOS 2026-10-31 (e): component_districts en la política fija el reparto por componentes decidido por
  el propietario (Baleares: Mallorca 7, Menorca 1, Ibiza y Formentera 2) en lugar de Hamilton.
ANTERIOR (e): archivo/legacy/herramientas/materializar_contrato_generacion_pre_reparto_fijo_20261031.py
CAMBIOS 2026-10-31: en componentes físicos, M02 recibe los puentes declarados en el lookup del territorio
  (grupo de islas en un mismo distrito del Congreso; Santa Cruz de Tenerife).
ANTERIOR (d): archivo/legacy/herramientas/materializar_contrato_generacion_pre_puentes_grupo_20261031.py
CAMBIOS 2026-10-30: la entrada del catálogo maestro se busca también en pilot_territories (piloto Congreso).
ANTERIOR (c): archivo/legacy/herramientas/materializar_contrato_generacion_pre_pilotos_20261030.py
CAMBIOS 2026-10-29 (b): population_limits admite municipality_atomicity_limit_ratio por territorio
(1 < ratio <= techo), con rationale/evidence/decided_at; sin otras claves el perfil sigue siendo estándar.
ANTERIOR (b): archivo/legacy/herramientas/materializar_contrato_generacion_pre_atomicidad_territorial_20261029.py
CAMBIOS 2026-10-29: conserva las exenciones de suelo estructurales declaradas en la política
(territories.<id>.structural_floor_exemptions, con rationale, evidence y decided_at). Antes cada
preparación territorial recalculaba las exenciones y sólo eximía componentes de un único distrito,
y borró la de Menorca (07-C02) que había introducido #313.
ANTERIOR: archivo/legacy/herramientas/materializar_contrato_generacion_pre_exenciones_estructurales_20261029.py
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import csv
import io
import json
import math
import re
import tempfile
import zipfile
from pathlib import Path
from typing import Any

import yaml

from ddd_core.territory_contract import validate_production_contract
from herramientas.compatibilidad_poblacion_seccionado import validate_compatibility_package
import sys as _sys_t220  # noqa: E402
from pathlib import Path as _Path_t220  # noqa: E402
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)
if str(_Path_t220(__file__).resolve().parents[1]) not in _sys_t220.path:
    _sys_t220.path.insert(0, str(_Path_t220(__file__).resolve().parents[1]))
from ddd_core.territorio_ids import IdReservado, IdTerritorioDesconocido, mismo_territorio, carpeta_de, resolver_id  # noqa: E402  (T-220: id viejo o nuevo)

POLICY = Path("configuracion/politica_generacion_territorial_2025.yaml")
MASTER = Path("configuracion/catalogo_territorios_espana_2025.yaml")
PARTITIONS = Path("configuracion/particiones_insulares_2025.json")


def yload(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _leading_comment_block(path: Path) -> str:
    """Cabecera de gobernanza (comentarios iniciales) que safe_dump no conserva."""
    if not path.is_file():
        return ""
    header = []
    for line in path.read_text(encoding="utf-8").splitlines(keepends=True):
        if not line.startswith("#"):
            break
        header.append(line)
    return "".join(header)


def ywrite(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    header = _leading_comment_block(path)
    path.write_text(header + yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")



def update_master_entry(path: Path, territory_id: str, *, status: str | None = None, authorization: str, k: int, k_source: str, k_rationale: str) -> None:
    """Fila del catálogo maestro (T-612): nunca escribe `status` (`status` se ignora).

    Una fila ya en producción (`contract_level: production_m01_m06` con K) es dato de referencia que solo cambia por
    PR: aquí solo se comprueba y, si difiere, falla con MASTER_DESALINEADO. Solo el alta de un territorio (fila
    bootstrap, sin K) recibe K, k_source, k_rationale, contract_level y production_authorization.
    """
    del status
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    rows = [r for r in list(data.get("territories") or []) + list(data.get("pilot_territories") or [])
            if isinstance(r, dict) and str(r.get("territory_id") or "") == str(territory_id)]
    if not rows:
        raise ValueError(f"{territory_id}: ausente del catálogo territorial maestro")
    if len(rows) > 1:
        raise ValueError(f"{territory_id}: repetido en el catálogo territorial maestro")
    row = rows[0]
    expected = {
        "contract_level": "production_m01_m06",
        "production_authorization": authorization,
        "k_districts": str(int(k)),
        "k_source": str(k_source),
        "k_rationale": str(k_rationale),
    }
    if row.get("contract_level") == "production_m01_m06" and row.get("k_districts") not in (None, ""):
        diffs = [key for key, value in expected.items() if str(row.get(key)) != value]
        if diffs:
            raise ValueError(
                f"MASTER_DESALINEADO: {territory_id}: el catálogo maestro difiere en {', '.join(diffs)}; "
                "corrígelo por PR con su fuente (la preparación no lo escribe, T-612)"
            )
        return
    # Alta: la fila bootstrap recibe los datos de producción; su `status` no se toca.
    lines = path.read_text(encoding="utf-8").splitlines()
    idx = next((i for i, line in enumerate(lines) if f"territory_id: {territory_id}," in line), None)
    if idx is None:
        raise ValueError(f"{territory_id}: ausente del catálogo territorial maestro")
    line = lines[idx]
    values = dict(expected, k_rationale=json.dumps(str(k_rationale), ensure_ascii=False))
    for key, value in values.items():
        pattern = re.compile(rf"{re.escape(key)}:\s*(?:\"[^\"]*\"|'[^']*'|[^,}}]+)")
        replacement = f"{key}: {value}"
        if pattern.search(line):
            line = pattern.sub(lambda _m, r=replacement: r, line)
        else:
            line = line[:-1] + f", {replacement}" + "}"
    lines[idx] = line
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

def _source_by_role(source_inputs: list[dict[str, Any]], role: str) -> dict[str, Any]:
    matches = [row for row in source_inputs if str(row.get("role") or "") == role]
    if len(matches) != 1:
        raise ValueError(f"Contrato de fuentes requiere exactamente un role={role}: {len(matches)}")
    return matches[0]


def _prepared_source_bytes(package: Path, source: dict[str, Any]) -> bytes:
    path = str(source.get("path") or "").strip()
    if not path:
        raise ValueError("Fuente preparada sin path")
    direct = [p for p in package.rglob(Path(path).name) if p.is_file()]
    exact = [p for p in direct if p.as_posix().endswith(path)]
    if len(exact) == 1:
        return exact[0].read_bytes()
    bundle = package / "prepared_sources.zip"
    if not bundle.is_file():
        raise FileNotFoundError(f"No se localiza {path!r} ni prepared_sources.zip en {package}")
    with zipfile.ZipFile(bundle) as archive:
        preferred = f"materialized/{path}"
        if preferred in archive.namelist():
            return archive.read(preferred)
        candidates = [
            name for name in archive.namelist()
            if name == path or name.endswith("/" + path)
        ]
        if len(candidates) != 1:
            raise ValueError(f"Paquete territorial ambiguo para {path!r}: {candidates}")
        return archive.read(candidates[0])


def _legacy_open_population_zip(package: Path) -> zipfile.ZipFile:
    """Puente explícito para paquetes previos al contrato físico resuelto."""
    direct = list(package.rglob("65034.csv.zip")) if package.exists() else []
    if direct:
        return zipfile.ZipFile(direct[0])
    bundles = list(package.rglob("prepared_sources.zip")) if package.exists() else []
    if not bundles:
        raise FileNotFoundError(f"No se localiza 65034.csv.zip ni prepared_sources.zip en {package}")
    with zipfile.ZipFile(bundles[0]) as outer:
        candidates = [n for n in outer.namelist() if n.endswith("/65034.csv.zip") or n == "65034.csv.zip"]
        if len(candidates) != 1:
            raise ValueError(f"Paquete territorial ambiguo: 65034.csv.zip={candidates}")
        payload = outer.read(candidates[0])
    return zipfile.ZipFile(io.BytesIO(payload))


def _legacy_section_populations(package: Path, edition: str, province_codes: list[str]) -> dict[str, int]:
    wanted = {str(x).zfill(2) for x in province_codes}
    result: dict[str, int] = {}
    with _legacy_open_population_zip(package) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".csv") and "__MACOSX" not in n]
        if not names:
            raise ValueError("65034.csv.zip no contiene CSV")
        with z.open(names[0]) as raw:
            text = io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")
            header = text.readline()
            if not header:
                raise ValueError("65034.csv está vacío")
            delimiter = ";" if header.count(";") > header.count("\t") else "\t"
            fieldnames = next(csv.reader([header], delimiter=delimiter))
            required = {"Periodo", "Sexo", "Edad", "Secciones", "Total"}
            if not required.issubset(set(fieldnames)):
                raise ValueError(
                    "65034.csv no contiene las columnas esperadas; "
                    f"delimitador={delimiter!r}; columnas={fieldnames}"
                )
            reader = csv.DictReader(text, fieldnames=fieldnames, delimiter=delimiter)
            for row in reader:
                if str(row.get("Periodo") or "") != str(edition):
                    continue
                if str(row.get("Sexo") or "") != "Total" or str(row.get("Edad") or "") != "Todas las edades":
                    continue
                sec = str(row.get("Secciones") or "").split(" ", 1)[0].strip()
                if len(sec) != 10 or sec[:2] not in wanted:
                    continue
                raw_total = str(row.get("Total") or "").strip()
                if raw_total == "":
                    raise ValueError(f"Población ausente para sección {sec}")
                if sec in result:
                    raise ValueError(f"Clave poblacional duplicada antes de sobrescribir: {sec}")
                result[sec] = int(raw_total.replace(".", "").replace(",", ""))
    if not result:
        raise ValueError("La fuente de población preparada no contiene secciones para el territorio")
    return result


def section_populations(
    package: Path,
    source_inputs: list[dict[str, Any]],
    population_year: str,
    province_codes: list[str],
    resolved_contract: dict[str, Any] | None = None,
) -> dict[str, int]:
    population_source = _source_by_role(source_inputs, "population")
    contract = None
    if isinstance(resolved_contract, dict):
        contract = ((resolved_contract.get("sources") or {}).get("population"))
    if not isinstance(contract, dict):
        contract = population_source.get("consumer_contract")
    if not isinstance(contract, dict):
        return _legacy_section_populations(package, population_year, province_codes)

    if contract.get("schema") != "ddd.resolved-source-binding/1.0":
        raise ValueError("Contrato físico de población con schema no soportado")
    if str(contract.get("materialized_format") or "") != "csv":
        raise ValueError(
            "Formato poblacional aún no soportado por el adaptador: "
            + str(contract.get("materialized_format") or contract.get("source_format") or "")
        )
    fields = contract.get("fields") or {}
    filters = contract.get("filters") or {}
    section_col = str(fields.get("section_id") or "")
    population_col = str(fields.get("population") or "")
    year_col = str(fields.get("year") or "")
    sex_col = str(fields.get("sex") or "")
    age_col = str(fields.get("age") or "")
    if not section_col or not population_col:
        raise ValueError("Contrato físico de población sin section_id/population")

    payload = _prepared_source_bytes(package, population_source)
    if str(contract.get("container") or "") == "zip":
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            member = str(contract.get("archive_member") or "")
            if member and member in archive.namelist():
                raw_payload = archive.read(member)
            else:
                candidates = [
                    name for name in archive.namelist()
                    if not name.endswith("/") and name.lower().endswith((".csv", ".tsv", ".txt"))
                ]
                if len(candidates) != 1:
                    raise ValueError(f"Contrato poblacional ambiguo: archive_member={member!r}, candidatos={candidates}")
                raw_payload = archive.read(candidates[0])
    else:
        raw_payload = payload

    encoding = str(contract.get("encoding") or "utf-8-sig")
    text = raw_payload.decode(encoding)
    delimiter = str(contract.get("delimiter") or "auto")
    if delimiter == "auto":
        first = text.splitlines()[0] if text.splitlines() else ""
        delimiter = max(("\t", ";", ","), key=first.count)
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    if not reader.fieldnames:
        raise ValueError("Fuente poblacional sin cabecera")
    required = {section_col, population_col}
    required.update(x for x in (year_col, sex_col, age_col) if x)
    missing = sorted(required - set(reader.fieldnames))
    if missing:
        raise ValueError(f"Contrato poblacional refiere columnas ausentes: {missing}")

    wanted = {str(x).zfill(2) for x in province_codes}
    result: dict[str, int] = {}
    for row in reader:
        if year_col and str(row.get(year_col) or "").strip() != str(filters.get("year_value", population_year)):
            continue
        if sex_col and str(row.get(sex_col) or "").strip() not in {
            str(x) for x in (filters.get("sex_total_values") or [])
        }:
            continue
        if age_col and str(row.get(age_col) or "").strip() not in {
            str(x) for x in (filters.get("age_total_values") or [])
        }:
            continue
        sec = str(row.get(section_col) or "").split(" ", 1)[0].strip()
        if len(sec) != 10 or sec[:2] not in wanted:
            continue
        raw_total = str(row.get(population_col) or "").strip()
        if raw_total == "":
            raise ValueError(f"Población ausente para sección {sec}")
        if sec in result:
            raise ValueError(f"Clave poblacional duplicada antes de sobrescribir: {sec}")
        result[sec] = int(raw_total.replace(".", "").replace(",", ""))
    if not result:
        raise ValueError("La fuente de población preparada no contiene secciones para el territorio")
    return result


def source_baseline(
    package: Path,
    *,
    territory_id: str,
    edition: str,
    population_year: int,
    section_year: int,
) -> dict[str, Any]:
    report, report_sha256, reasons = validate_compatibility_package(
        package,
        territory_id=territory_id,
        edition=edition,
        population_year=population_year,
        section_year=section_year,
        require_ready=True,
    )
    if reasons:
        raise ValueError("Paquete sin compatibilidad acreditada: " + "; ".join(reasons))
    manifest = json.loads((package / "manifest.json").read_text(encoding="utf-8"))
    baseline = report.get("baseline") or {}
    population_total = baseline.get("population_total")
    section_count = baseline.get("target_section_count")
    identity = str(report.get("compatibility_identity_sha256") or "")
    package_sha256 = str(manifest.get("sha256") or "")
    if (
        not isinstance(population_total, int)
        or isinstance(population_total, bool)
        or population_total < 0
        or not isinstance(section_count, int)
        or isinstance(section_count, bool)
        or section_count <= 0
        or len(identity) != 64
        or len(package_sha256) != 64
    ):
        raise ValueError("Baseline de fuente incompleto o inválido")
    return {
        "schema": "ddd.source-baseline/1.0",
        "edition": str(edition),
        "population_year": int(population_year),
        "section_year": int(section_year),
        "population_total": int(population_total),
        "target_section_count": int(section_count),
        "package_sha256": package_sha256,
        "compatibility_report_sha256": report_sha256,
        "compatibility_identity_sha256": identity,
    }


def resolved_source_contract(package: Path) -> dict[str, Any] | None:
    bundle = package / "prepared_sources.zip"
    if not bundle.is_file():
        return None
    try:
        with zipfile.ZipFile(bundle) as archive:
            if "resolved_source_contract.json" in archive.namelist():
                contract = json.loads(archive.read("resolved_source_contract.json"))
            else:
                inventory = json.loads(archive.read("inventario_fuentes.json"))
                contract = inventory.get("resolved_source_contract")
    except (KeyError, json.JSONDecodeError, zipfile.BadZipFile) as exc:
        raise ValueError("Paquete territorial con contrato resuelto ilegible") from exc
    if contract is None:
        return None
    if not isinstance(contract, dict) or contract.get("schema") != "ddd.resolved-source-contract/1.0":
        raise ValueError("resolved_source_contract con schema no soportado")
    expected = str(contract.get("contract_sha256") or "")
    canonical = dict(contract)
    canonical.pop("contract_sha256", None)
    actual = hashlib.sha256(
        json.dumps(
            canonical,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    if expected != actual:
        raise ValueError(
            f"resolved_source_contract SHA-256 inválido: {expected} != {actual}"
        )
    return canonicalize_contract_territory(contract)


def _contract_sha256(contract: dict[str, Any]) -> str:
    canonical = dict(contract)
    canonical.pop("contract_sha256", None)
    return hashlib.sha256(
        json.dumps(canonical, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def canonicalize_contract_territory(contract: dict[str, Any]) -> dict[str, Any]:
    """T-311: territory.territory_id siempre canónico; un id fuera de la tabla maestra se conserva."""
    territory = contract.get("territory")
    if not isinstance(territory, dict):
        return contract
    current = str(territory.get("territory_id") or "").strip()
    if not current:
        return contract
    try:
        canonical_id = resolver_id(current)
    except (IdTerritorioDesconocido, IdReservado):
        return contract
    if canonical_id == current:
        return contract
    out = copy.deepcopy(contract)
    out["territory"]["territory_id"] = canonical_id
    out.setdefault("package_contract_sha256", str(contract.get("contract_sha256") or ""))
    out["contract_sha256"] = _contract_sha256(out)
    return out


def source_input_manifest(package: Path) -> list[dict[str, Any]]:
    bundle = package / "prepared_sources.zip"
    if not bundle.is_file():
        raise ValueError("Paquete territorial sin prepared_sources.zip")
    try:
        with zipfile.ZipFile(bundle) as archive:
            inventory = json.loads(archive.read("inventario_fuentes.json"))
    except (KeyError, json.JSONDecodeError, zipfile.BadZipFile) as exc:
        raise ValueError("Paquete territorial sin inventario de fuentes válido") from exc

    sources = inventory.get("sources") or []
    if not isinstance(sources, list) or not sources:
        raise ValueError("Inventario territorial sin fuentes")
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for source in sources:
        if not isinstance(source, dict):
            raise ValueError("Entrada de inventario territorial inválida")
        path = str(source.get("path") or "").strip()
        digest = str(source.get("sha256") or "").strip().lower()
        role = str(source.get("role") or "").strip()
        source_id = str(source.get("source_id") or "").strip()
        if not path.startswith("inputs/"):
            raise ValueError(f"Ruta de fuente territorial no contractual: {path!r}")
        if path in seen:
            raise ValueError(f"Ruta de fuente territorial duplicada: {path}")
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError(f"SHA-256 territorial inválido para {path}")
        seen.add(path)
        consumer_contract = source.get("consumer_contract")
        if consumer_contract is not None:
            if not isinstance(consumer_contract, dict):
                raise ValueError(f"consumer_contract inválido para {source_id or path}")
            if consumer_contract.get("schema") != "ddd.resolved-source-binding/1.0":
                raise ValueError(f"consumer_contract con schema no soportado para {source_id or path}")
            for key, expected in (
                ("path", path),
                ("role", role),
                ("source_id", source_id),
            ):
                observed = str(consumer_contract.get(key) or "")
                if observed != expected:
                    raise ValueError(
                        f"consumer_contract inconsistente {key}: {observed!r} != {expected!r}"
                    )
        out.append({
            "path": path,
            "sha256": digest,
            "role": role,
            "source_id": source_id,
            "consumer_contract": copy.deepcopy(consumer_contract) if consumer_contract is not None else None,
        })
    return out


def _apply_source_contract(
    cfg: dict[str, Any],
    *,
    population_year: int,
    section_year: int,
    baseline: dict[str, Any],
    source_inputs: list[dict[str, Any]],
    resolved_contract: dict[str, Any] | None = None,
) -> None:
    meta = cfg.setdefault("meta", {})
    meta["source_population_year"] = int(population_year)
    meta["source_section_year"] = int(section_year)
    meta["status"] = "source_prepared_pending_pre_m04"

    io_cfg = cfg.setdefault("io", {}).setdefault("input", {})
    population_source = _source_by_role(source_inputs, "population")
    section_source = _source_by_role(source_inputs, "target_sectioning")
    population_contract = None
    section_contract = None
    runtime_bindings: dict[str, Any] = {}
    if isinstance(resolved_contract, dict):
        sources = resolved_contract.get("sources") or {}
        population_contract = sources.get("population")
        section_contract = sources.get("sectioning")
        runtime_bindings = dict(resolved_contract.get("runtime") or {})
    if not isinstance(population_contract, dict):
        population_contract = population_source.get("consumer_contract")
    if not isinstance(section_contract, dict):
        section_contract = section_source.get("consumer_contract")

    if isinstance(section_contract, dict):
        section_fields = section_contract.get("fields") or {}
        seccionado_cfg = io_cfg.setdefault("seccionado", {})
        seccionado_cfg["path"] = str(section_contract["path"])
        seccionado_cfg["layer"] = str(section_contract.get("layer") or "")
        seccionado_cfg["container"] = str(section_contract.get("container") or "file")
        seccionado_cfg["materialized_format"] = str(
            section_contract.get("materialized_format")
            or section_contract.get("source_format")
            or ""
        )
        seccionado_cfg["archive_member"] = str(
            section_contract.get("archive_member") or ""
        )
        if section_fields.get("section_id"):
            seccionado_cfg["section_key_col"] = str(section_fields["section_id"])
    else:
        # Compatibilidad sólo para paquetes durables creados antes de este contrato.
        io_cfg.setdefault("seccionado", {})["path"] = f"inputs/seccionado_{section_year}.zip"

    population_cfg = io_cfg.setdefault("population_cip", {})
    if isinstance(population_contract, dict):
        population_fields = population_contract.get("fields") or {}
        population_filters = population_contract.get("filters") or {}
        population_cfg["paths"] = [str(population_contract["path"])]
        population_cfg["container"] = str(population_contract.get("container") or "file")
        population_cfg["materialized_format"] = str(
            population_contract.get("materialized_format")
            or population_contract.get("source_format")
            or ""
        )
        population_cfg["archive_member"] = str(
            population_contract.get("archive_member") or ""
        )
        population_cfg["encoding"] = str(
            population_contract.get("encoding") or "utf-8-sig"
        )
        population_cfg["sep"] = str(population_contract.get("delimiter") or "auto")
        population_cfg["section_key_col"] = str(population_fields.get("section_id") or "")
        population_cfg["pop_col"] = str(population_fields.get("population") or "")
        filters_cfg = population_cfg.setdefault("filters", {})
        mapping = {
            "year_col": "year",
            "sexo_col": "sex",
            "edad_col": "age",
        }
        for target, semantic in mapping.items():
            value = str(population_fields.get(semantic) or "")
            if value:
                filters_cfg[target] = value
        filters_cfg["year_value"] = population_filters.get("year_value", int(population_year))
        if "sex_total_values" in population_filters:
            filters_cfg["sexo_total_values"] = list(population_filters["sex_total_values"])
        if "age_total_values" in population_filters:
            filters_cfg["edad_total_values"] = list(population_filters["age_total_values"])
    else:
        population_cfg.setdefault("filters", {})["year_value"] = int(population_year)

    if not runtime_bindings:
        runtime_bindings = {
            "section_id_field": "CUSEC_KEY",
            "population_field": f"POP_{int(population_year)}",
            "province_field": (cfg.get("validation") or {}).get("province_field", "CPRO"),
            "municipality_field": (cfg.get("validation") or {}).get("municipality_field", "CUMUN"),
        }
    if isinstance(resolved_contract, dict):
        cfg["resolved_source_contract"] = copy.deepcopy(resolved_contract)
    else:
        cfg["resolved_source_contract"] = {
            "schema": "ddd.resolved-source-contract/legacy-bridge",
            "temporal": {
                "population_year": int(population_year),
                "section_year": int(section_year),
            },
            "sources": {
                "population": copy.deepcopy(population_contract),
                "sectioning": copy.deepcopy(section_contract),
            },
            "runtime": copy.deepcopy(runtime_bindings),
        }

    modules = cfg.setdefault("modulos", {})
    runtime_population_field = str(runtime_bindings.get("population_field") or "")
    runtime_section_id_field = str(runtime_bindings.get("section_id_field") or "")
    runtime_province_field = str(runtime_bindings.get("province_field") or "")
    runtime_municipality_field = str(
        runtime_bindings.get("municipality_field") or ""
    )

    validation = cfg.setdefault("validation", {})
    partitioning = cfg.get("partitioning")
    partitioning_enabled = bool(
        isinstance(partitioning, dict)
        and partitioning.get("enabled") is not False
        and str(partitioning.get("strategy") or "").strip()
    )
    partition_unit_field = (
        str(partitioning.get("partition_unit_field") or "")
        if isinstance(partitioning, dict)
        else ""
    )

    # Los nombres administrativos del contrato resuelto son autoritativos.
    # Una unidad interna puede sustituir al municipio sólo como input derivado
    # de M04; no cambia el nombre del municipio administrativo aguas arriba/abajo.
    if runtime_province_field:
        validation["province_field"] = runtime_province_field
    if runtime_municipality_field:
        validation["municipality_field"] = runtime_municipality_field
        if isinstance(partitioning, dict):
            partitioning["municipality_field"] = runtime_municipality_field

    for name in (
        "modulo_03_construir_grafo",
        "modulo_04_generar_semillas",
        "modulo_05_optimizar_distritos",
        "modulo_06_consolidar_distritos",
    ):
        module = modules.get(name)
        if isinstance(module, dict):
            if runtime_population_field:
                module["pop_field"] = runtime_population_field
            if runtime_section_id_field and "id_field" in module:
                module["id_field"] = runtime_section_id_field
            if runtime_province_field and "province_field" in module:
                module["province_field"] = runtime_province_field

    m04 = modules.get("modulo_04_generar_semillas")
    if isinstance(m04, dict) and runtime_municipality_field:
        if partitioning_enabled and partition_unit_field:
            m04["municipality_field"] = partition_unit_field
        elif "municipality_field" in m04:
            m04["municipality_field"] = runtime_municipality_field
        if "source_municipality_field" in m04:
            m04["source_municipality_field"] = runtime_municipality_field

    for name in (
        "modulo_05_optimizar_distritos",
        "modulo_06_consolidar_distritos",
    ):
        module = modules.get(name)
        if (
            isinstance(module, dict)
            and runtime_municipality_field
            and "municipality_field" in module
        ):
            module["municipality_field"] = runtime_municipality_field

    m02 = modules.get("modulo_02_construir_adyacencias")
    if isinstance(m02, dict) and runtime_section_id_field:
        m02["id_field"] = runtime_section_id_field
    electoral = modules.get("modulo_07_agregar_resultados_electorales")
    if isinstance(electoral, dict) and electoral.get("population_field") and runtime_population_field:
        electoral["population_field"] = runtime_population_field
    if isinstance(partitioning, dict) and partitioning.get("population_field") and runtime_population_field:
        partitioning["population_field"] = runtime_population_field

    validation["source_baseline"] = copy.deepcopy(baseline)
    state = cfg.setdefault("generation_state", {})
    # Una nueva identidad de fuente invalida atómicamente cualquier acreditación
    # pre-generación anterior. No debe existir una ventana durable con la fuente
    # nueva deshabilitada pero fingerprints pre-M04 de la fuente precedente.
    for key in (
        "pre_m04_run_id",
        "pre_m04_source_commit",
        "pre_m04_artifact_sha256",
    ):
        state.pop(key, None)
    state.update({
        "source_prepared": True,
        "generation_enabled": False,
        "package_sha256": baseline["package_sha256"],
        "compatibility_identity_sha256": baseline["compatibility_identity_sha256"],
        "source_inputs": copy.deepcopy(source_inputs),
    })
    territory_contract = cfg.setdefault("territory_contract", {})
    territory_contract["status"] = "source_prepared_pending_pre_m04"


def _component_quota(pentry: dict, territory_id: str, component_pop: dict[str, int], k: int,
                     floor_ratio: float) -> tuple[dict[str, int], list[str]]:
    """Reparto por componentes: el fijado por el propietario en la política o, si no hay, Hamilton."""
    fixed = pentry.get("component_districts")
    if not fixed:
        return component_hamilton(component_pop, k, floor_ratio)
    quota = {str(key): int(value) for key, value in fixed.items()}
    if set(quota) != set(component_pop) or sum(quota.values()) != k or min(quota.values()) < 1:
        raise ValueError(f"{territory_id}: component_districts debe cubrir las componentes y sumar K={k}")
    # Como en Hamilton: una componente de un distrito bajo el suelo queda declarada como excepción.
    floor = sum(component_pop.values()) / k * floor_ratio
    return quota, sorted(key for key, n in quota.items() if n == 1 and component_pop[key] < floor)


def _declared_physical_bridges(root: Path, territory_id: str) -> list[dict[str, Any]]:
    pdata = json.loads((raiz_motor(root) / PARTITIONS).read_text(encoding="utf-8"))
    return copy.deepcopy(((pdata.get("territories") or {}).get(territory_id) or {}).get("bridges") or [])


def _component_populations(root: Path, territory_id: str, section_pop: dict[str, int]) -> dict[str, int]:
    pdata = json.loads((raiz_motor(root) / PARTITIONS).read_text(encoding="utf-8"))
    territory = (pdata.get("territories") or {}).get(territory_id)
    if not territory:
        raise ValueError(f"Sin particiones físicas declaradas: {territory_id}")
    mun_map = territory.get("municipality_to_partition") or {}
    overrides = territory.get("section_overrides") or {}
    populations = {str(key): 0 for key in (territory.get("components") or {})}
    missing: list[str] = []
    for section, population in section_pop.items():
        component = overrides.get(section) or mun_map.get(section[:5])
        if not component:
            missing.append(section)
            continue
        populations.setdefault(str(component), 0)
        populations[str(component)] += int(population)
    if missing:
        raise ValueError(
            f"Partición insular incompleta para la fuente acreditada: {len(missing)} secciones; ejemplo={missing[:5]}"
        )
    return populations


def _cociente_y_resto(populations: dict[str, int], escanos: int) -> tuple[dict[str, int], dict[str, int]]:
    """Cociente y resto enteros exactos de la cuota `escanos`·p/T de cada clave (T = Σ p): cuota = cociente + resto/T.

    Todos los restos comparten el denominador T: r_i/T > r_j/T equivale a r_i > r_j (el producto cruzado r_i·T > r_j·T
    se reduce a eso), así que se comparan los restos enteros y no hay ruido de coma flotante (M-A2-06).
    """
    total = sum(populations.values())
    partes = {key: divmod(escanos * value, total) for key, value in populations.items()}
    return {key: int(q) for key, (q, _) in partes.items()}, {key: r for key, (_, r) in partes.items()}


def hamilton(populations: dict[str, int], k: int) -> dict[str, int]:
    total = sum(populations.values())
    if total <= 0 or k <= 0:
        raise ValueError("Población/K inválidos para Hamilton")
    out, resto = _cociente_y_resto(populations, k)
    remaining = k - sum(out.values())
    # Desempate vigente, los tres descendentes: resto, población, clave.
    order = sorted(resto, key=lambda key: (resto[key], populations[key], key), reverse=True)
    for key in order[:remaining]:
        out[key] += 1
    if sum(out.values()) != k:
        raise AssertionError("Hamilton no conserva K")
    return out


def component_hamilton(populations: dict[str, int], k: int, floor_ratio: float) -> tuple[dict[str, int], list[str]]:
    """Hamilton con al menos un distrito por componente y suelo factible.

    Si una componente completa no alcanza el suelo global, recibe exactamente un
    distrito y queda declarada como excepción. No se crean conexiones marítimas.
    """
    if k < len(populations):
        raise ValueError(f"K={k} menor que componentes físicas={len(populations)}")
    keys = sorted(populations)
    total = sum(populations.values())
    target = total / k
    floor = target * floor_ratio

    # Un asiento base por componente; Hamilton reparte el resto.
    q = {key: 1 for key in keys}
    rest = k - len(keys)
    cociente, resto = _cociente_y_resto(populations, rest)
    for key in keys:
        q[key] += cociente[key]
    remaining = k - sum(q.values())
    order = sorted(keys, key=lambda key: (resto[key], populations[key], key), reverse=True)
    for key in order[:remaining]:
        q[key] += 1

    # Ninguna componente con más de un distrito puede forzar medias bajo el suelo.
    freed = 0
    for key in keys:
        maximum = max(1, int(math.floor(populations[key] / floor + 1e-12)))
        if q[key] > maximum:
            freed += q[key] - maximum
            q[key] = maximum

    # Redistribuir sólo donde el nuevo promedio sigue sobre el suelo.
    while freed:
        candidates = [
            key for key in keys
            if populations[key] / (q[key] + 1) >= floor - 1e-9
        ]
        if not candidates:
            raise ValueError("No existe reparto de K compatible con componentes y suelo poblacional")
        ideal = {key: k * populations[key] / total for key in keys}
        chosen = max(candidates, key=lambda key: (ideal[key] - q[key], populations[key] / (q[key] + 1), key))
        q[chosen] += 1
        freed -= 1

    exempt = sorted(key for key in keys if q[key] == 1 and populations[key] < floor - 1e-9)
    if sum(q.values()) != k:
        raise AssertionError("Reparto por componentes no conserva K")
    return q, exempt

def structural_floor_exemptions(pentry: dict, territory_id: str) -> dict[str, dict[str, Any]]:
    """Exenciones de suelo que la geometría impone (unidades indivisibles), gobernadas en la política."""
    declared = pentry.get("structural_floor_exemptions") or {}
    if not isinstance(declared, dict):
        raise ValueError(f"{territory_id}: structural_floor_exemptions debe ser un objeto")
    for key, entry in declared.items():
        if not isinstance(entry, dict) or any(entry.get(f) in (None, "") for f in ("rationale", "evidence", "decided_at")):
            raise ValueError(f"{territory_id}: exención estructural {key} exige rationale, evidence y decided_at")
    return {str(key): entry for key, entry in declared.items()}


def component_apportionment_audit(
    populations: dict[str, int],
    quota: dict[str, int],
    k: int,
    floor_ratio: float,
    floor_exempt: list[str],
    *,
    exception_policy: str | None,
    structural: frozenset[str] = frozenset(),
) -> dict[str, dict[str, Any]]:
    """Explica el reparto DDD por componente sin atribuirlo a la norma electoral."""
    total = sum(populations.values())
    if total <= 0 or k <= 0:
        raise ValueError("Población/K inválidos para auditar reparto por componentes")
    target = total / k
    floor = target * floor_ratio
    exempt = set(floor_exempt)
    out: dict[str, dict[str, Any]] = {}
    for key in sorted(populations):
        districts = int(quota[key])
        population = int(populations[key])
        average = population / districts
        required = (districts == 1 and population < floor - 1e-9) or key in structural
        governed = (not required) or (
            key in exempt and exception_policy == "one_contiguous_district_floor_exception"
        )
        if required and not governed:
            raise ValueError(
                f"{key}: excepción de suelo necesaria pero no gobernada por la política insular"
            )
        out[key] = {
            "population": population,
            "districts": districts,
            "target_population": round(target, 6),
            "average_population_per_district": round(average, 6),
            "relative_deviation_from_target": round((average - target) / target, 9),
            "population_floor": round(floor, 6),
            "floor_exception_required": required,
            "floor_exception_governed": governed,
        }
    return out



def existing_or_bootstrap(
    root: Path,
    territory_id: str,
    territory_name: str,
    province_codes: list[str],
    edition: str,
    section_year: str | None = None,
) -> tuple[dict[str, Any], Path]:
    path = raiz_motor(root) / "territorios" / carpeta_de(raiz_motor(root), territory_id) / "config" / f"{territory_id}_{edition}.yaml"
    if path.is_file():
        return yload(path), path
    run_name = f"{territory_id}_{edition}"
    base = f"territorios/{territory_id}/.cache/ddd/preparacion/{{run_name}}"
    cfg = {
        "meta": {
            "procedure_name": "Diputado de Distrito", "territory_id": territory_id,
            "territory": territory_name, "run_name": run_name, "year": int(edition),
            "scope": "provincial", "schema_version": "1.0.0", "status": "generated_bootstrap",
        },
        "io": {
            "project_root": {"path": "../../.."},
            "input": {
                "seccionado": {"path": f"inputs/seccionado_{section_year or edition}.zip", "layer": "", "section_key_col": "CUSEC"},
                "population_cip": {
                    "paths": ["inputs/65034.csv.zip"], "sep": "auto", "section_key_col": "Secciones",
                    "pop_col": "Total",
                    "filters": {"year_col": "Periodo", "sexo_col": "Sexo", "edad_col": "Edad",
                                "sexo_total_values": ["Total"], "edad_total_values": ["Todas las edades"]},
                },
            },
            "cache": {"dir": base},
        },
        "territory_contract": {
            "unit_id_role": "census_section", "admin_level_1_role": "province",
            "admin_level_2_role": "municipality", "province_codes": province_codes,
        },
        "modulos": {
            "modulo_01_preparar_base_territorial": {
                "province_codes": province_codes, "drop_missing_population": False,
                "out_geojson": base + f"/{run_name}_m01_secciones_poblacion.geojson.zip",
                "out_report": base + f"/{run_name}_m01_informe.json",
            },
            "modulo_02_construir_adyacencias": {
                "in_geojson": base + f"/{run_name}_m01_secciones_poblacion.geojson.zip",
                "id_field": "CUSEC_KEY", "out_edges_jsonl": base + f"/{run_name}_m02_adyacencias.jsonl",
                "predicate": "contact", "working_crs": "EPSG:3035", "min_shared_border_m": 1.0,
                "max_precision_overlap_area_m2": 1.0, "buffer_m": 0.0, "simplify_m": 0.0,
                "max_candidates": 0, "log_every": 10000, "topology_bridges": [],
            },
            "modulo_03_construir_grafo": {
                "in_geojson": base + f"/{run_name}_m01_secciones_poblacion.geojson.zip",
                "in_edges_jsonl": base + f"/{run_name}_m02_adyacencias.jsonl",
                "id_field": "CUSEC_KEY", "pop_field": "POP_{population_year}",
                "out_graph_json": base + f"/{run_name}_m03_grafo.json",
                "out_report": base + f"/{run_name}_m03_informe.json",
            },
        },
        "validation": {
            "expected_province_codes": province_codes, "require_unique_section_id": True,
            "require_non_null_population": True, "province_field": "CPRO",
            "municipality_field": "CUMUN", "municipality_name_field": "NMUN",
            "audit_graph_components": True, "audit_admin_level_1_components": True,
            "audit_admin_level_2_components": True, "require_one_graph_component_per_province": False,
            "require_connected_municipalities": False,
        },
    }
    return cfg, path


LIMIT_KEYS = ("population_floor_ratio", "population_cap_ratio", "target_tolerance_ratio")
ATOMICITY_KEY = "municipality_atomicity_limit_ratio"


def territory_population_limits(defaults: dict, pentry: dict, territory_id: str) -> dict:
    """Aplica los límites de población propios que la política declara para un territorio.

    Solo admite las tres claves de población, exige una justificación y mantiene
    suelo < 1 < techo; el resto de la política nacional no se puede sobrescribir aquí.
    """
    limits = pentry.get("population_limits")
    if not limits:
        return defaults
    unknown = set(limits) - set(LIMIT_KEYS) - {ATOMICITY_KEY, "rationale", "evidence", "decided_at"}
    if unknown:
        raise ValueError(f"Límites de población no admitidos para {territory_id}: {sorted(unknown)}")
    for key in ("rationale", "evidence", "decided_at"):
        if not str(limits.get(key) or "").strip():
            raise ValueError(f"Límites de población excepcionales sin {key}: {territory_id}")
    merged = dict(defaults)
    merged.update({key: float(limits[key]) for key in LIMIT_KEYS if key in limits})
    floor, cap, tol = (float(merged[k]) for k in LIMIT_KEYS)
    if not (0 < floor < 1 < cap and 0 < tol < 1):
        raise ValueError(f"Límites de población incoherentes para {territory_id}: {floor}, {cap}, {tol}")
    if ATOMICITY_KEY in limits:
        atomicity = float(limits[ATOMICITY_KEY])
        if not (1 < atomicity <= cap):
            raise ValueError(f"Umbral de atomicidad municipal incoherente para {territory_id}: {atomicity}")
        merged[ATOMICITY_KEY] = atomicity
    if not any(key in limits for key in LIMIT_KEYS):
        # Sólo cambia la atomicidad: suelo, techo y tolerancia siguen siendo los comunes y el perfil
        # de límites es el estándar; la justificación queda en la política.
        return merged
    merged["limits_exception"] = {
        "limits_profile": "exception",
        "limits_exception_rationale": str(limits["rationale"]),
        "limits_exception_evidence": str(limits["evidence"]),
        "limits_exception_decided_at": str(limits["decided_at"]),
    }
    return merged


def apply_policy_population_limits(cfg: dict, defaults: dict) -> None:
    """Reaplica a un contrato ya completo los límites de población propios de su territorio en la política.

    T-20: sin esto el contrato conservaba el techo con el que se creó (Cádiz 1,15) aunque la política
    dijera 1,16 y la 00 leía el valor antiguo. Solo se llama si la política declara population_limits.
    """
    contract = cfg.setdefault("territory_contract", {})
    val = cfg.setdefault("validation", {})
    for section in (contract, val):
        for key in (*LIMIT_KEYS, ATOMICITY_KEY):
            section[key] = float(defaults[key])
    for key in ("limits_profile", "limits_exception_rationale", "limits_exception_evidence", "limits_exception_decided_at"):
        contract.pop(key, None)
    contract.update(defaults.get("limits_exception") or {"limits_profile": "standard-1.0.0"})
    m04 = (cfg.get("modulos") or {}).get("modulo_04_generar_semillas")
    if isinstance(m04, dict):
        m04[ATOMICITY_KEY] = float(defaults[ATOMICITY_KEY])


def materialize(
    root: Path,
    territory_id: str,
    edition: str,
    package: Path,
    source_year: str | None = None,
    population_year: str | None = None,
    section_year: str | None = None,
) -> dict[str, Any]:
    legacy_year = str(source_year) if source_year not in (None, "") else None
    if population_year in (None, ""):
        population_year = legacy_year
    if section_year in (None, ""):
        section_year = legacy_year
    if population_year in (None, "") or section_year in (None, ""):
        raise ValueError("population_year y section_year son obligatorios; la edición no es un fallback temporal")
    population_year = str(population_year)
    section_year = str(section_year)
    policy = yload(raiz_motor(root) / POLICY)
    master_path = raiz_motor(root) / MASTER
    master = yload(master_path)
    rows = [
        x for x in list(master.get("territories") or []) + list(master.get("pilot_territories") or [])
        if mismo_territorio(str(x.get("territory_id") or ""), str(territory_id))
    ]
    if len(rows) != 1:
        raise ValueError(f"Territorio no único en catálogo maestro: {territory_id}")
    row = rows[0]
    pentry = (policy.get("territories") or {}).get(territory_id)
    if not pentry:
        raise ValueError(f"Sin política nacional de generación: {territory_id}")

    name = str(row["name"])
    provinces = [str(x).zfill(2) for x in row["province_codes"]]
    k = int(pentry["k"])
    defaults = territory_population_limits(policy["defaults"], pentry, territory_id)
    source_inputs = source_input_manifest(package)
    resolved_contract = resolved_source_contract(package)
    section_pop = section_populations(
        package,
        source_inputs,
        population_year,
        provinces,
        resolved_contract=resolved_contract,
    )
    baseline = source_baseline(
        package,
        territory_id=territory_id,
        edition=str(edition),
        population_year=int(population_year),
        section_year=int(section_year),
    )
    required_roles = {"population", "target_sectioning"}
    declared_roles = {str(item.get("role") or "") for item in source_inputs}
    if not required_roles.issubset(declared_roles):
        missing = sorted(required_roles - declared_roles)
        raise ValueError("Inventario territorial no cubre roles contractuales: " + ", ".join(missing))
    province_pop = {code: sum(v for sec, v in section_pop.items() if sec[:2] == code) for code in provinces}
    if sum(section_pop.values()) != baseline["population_total"]:
        raise ValueError("La suma poblacional usada por el contrato contradice el baseline acreditado")

    cfg, contract_path = existing_or_bootstrap(root, territory_id, name, provinces, edition, section_year)
    modules = cfg.setdefault("modulos", {})

    # Los contratos ya industrializados no se regeneran: se conservan sus
    # parámetros territoriales específicos y sólo se normaliza la autorización.
    already_complete = all(
        isinstance(modules.get(key), dict)
        for key in (
            "modulo_01_preparar_base_territorial", "modulo_02_construir_adyacencias",
            "modulo_03_construir_grafo", "modulo_04_generar_semillas",
            "modulo_05_optimizar_distritos", "modulo_06_consolidar_distritos",
        )
    ) and bool((cfg.get("territory_contract") or {}).get("k_districts"))
    if already_complete:
        cfg.setdefault("meta", {})["year"] = int(edition)
        _apply_source_contract(
            cfg,
            population_year=int(population_year),
            section_year=int(section_year),
            baseline=baseline,
            source_inputs=source_inputs,
            resolved_contract=resolved_contract,
        )
        if pentry.get("population_limits"):
            apply_policy_population_limits(cfg, defaults)
        current_k = int((cfg.get("territory_contract") or {})["k_districts"])
        if current_k != k:
            raise ValueError(f"K vigente {current_k} no coincide con política nacional {k}")
        cfg.setdefault("meta", {}).update({
            "schema_family": "ddd-territory", "contract_level": "production_m01_m06",
            "contract_schema_version": "1.0.0", "production_authorization": "AUTHORIZED",
            "status": "source_prepared_pending_pre_m04",
        })
        if str(pentry.get("partition_mode") or "") == "physical_components_hamilton":
            component_pop = _component_populations(root, territory_id, section_pop)
            floor_ratio = float(defaults["population_floor_ratio"])
            quota, floor_exempt = _component_quota(pentry, territory_id, component_pop, current_k, floor_ratio)
            structural = structural_floor_exemptions(pentry, territory_id)
            unknown = set(structural) - set(component_pop)
            if unknown:
                raise ValueError(f"{territory_id}: exención estructural de componentes inexistentes {sorted(unknown)}")
            floor_exempt = sorted(set(floor_exempt) | set(structural))
            cfg.setdefault("validation", {})["partition_populations"] = component_pop
            cfg["validation"]["province_districts"] = quota
            cfg["validation"]["population_floor_exempt_partitions"] = floor_exempt
            cfg["validation"]["partition_apportionment_audit"] = component_apportionment_audit(
                component_pop,
                quota,
                current_k,
                floor_ratio,
                floor_exempt,
                exception_policy=(policy.get("archipelago") or {}).get("small_component_policy"),
                structural=frozenset(structural),
            )
        row.update({
            "contract_level": "production_m01_m06", "production_authorization": "AUTHORIZED",
            "k_districts": current_k,
            "k_source": (cfg.get("territory_contract") or {}).get("k_source", pentry["k_source"]),
            "k_rationale": (cfg.get("territory_contract") or {}).get("k_rationale", pentry["rationale"]),
            "status": "source_prepared_pending_pre_m04",
        })
        update_master_entry(
            master_path, territory_id, status="source_prepared_pending_pre_m04", authorization="AUTHORIZED",
            k=current_k,
            k_source=(cfg.get("territory_contract") or {}).get("k_source", pentry["k_source"]),
            k_rationale=(cfg.get("territory_contract") or {}).get("k_rationale", pentry["rationale"]),
        )
        ywrite(contract_path, cfg)
        admitted = validate_production_contract(contract_path, expected_territory=territory_id)
        if admitted["status"] != "ADMITTED" or not admitted.get("production_authorized"):
            raise ValueError("Contrato existente no admitido: " + "; ".join(admitted.get("errors") or []))
        return {
            "schema": "ddd-generation-contract-materialization/1.0",
            "territory_id": territory_id,
            "edition": edition,
            "population_year": population_year,
            "section_year": section_year,
            "contract_path": str(contract_path.relative_to(raiz_motor(root))),
            "k": current_k, "partition_mode": "existing_contract",
            "partition_districts": (cfg.get("validation") or {}).get("province_districts") or {},
            "population_floor_exempt_partitions": (cfg.get("validation") or {}).get("population_floor_exempt_partitions") or [],
            "contract_sha256": admitted["contract_sha256"],
            "source_baseline": baseline,
            "generation_enabled": False,
            "status": "SOURCE_PREPARED_PENDING_PRE_M04",
            "preserved_existing_contract": True,
        }
    val = cfg.setdefault("validation", {})
    meta = cfg.setdefault("meta", {})
    contract = cfg.setdefault("territory_contract", {})
    io_cfg = cfg.setdefault("io", {})
    io_cfg.setdefault("runs", {"dir": f"territorios/{territory_id}/resultados/ejecuciones/{{run_id}}"})

    meta.update({
        "procedure_name": "Diputado de Distrito", "territory_id": territory_id, "territory": name,
        "run_name": f"{territory_id}_{edition}",
        "year": int(edition),
        "source_population_year": int(population_year),
        "source_section_year": int(section_year),
        "schema_family": "ddd-territory",
        "contract_level": "production_m01_m06", "contract_schema_version": "1.0.0",
        "production_authorization": "AUTHORIZED", "status": "source_prepared_pending_pre_m04",
    })
    meta.setdefault("schema_version", "1.0.0")
    meta.setdefault("scope", "provincial")

    partition_mode = str(pentry.get("partition_mode") or "province_hamilton")
    partition_field = "CPRO"
    municipality_field = "CUMUN"
    partition_lookup = None
    source_geo = modules["modulo_01_preparar_base_territorial"]["out_geojson"]
    quota: dict[str, int]
    floor_exempt: list[str] = []
    partition_audit: dict[str, dict[str, Any]] = {}

    if partition_mode == "physical_components_hamilton":
        component_pop = _component_populations(root, territory_id, section_pop)
        quota, floor_exempt = _component_quota(pentry, territory_id, component_pop, k, float(defaults["population_floor_ratio"]))
        structural = structural_floor_exemptions(pentry, territory_id)
        floor_exempt = sorted(set(floor_exempt) | set(structural))
        partition_audit = component_apportionment_audit(
            component_pop,
            quota,
            k,
            float(defaults["population_floor_ratio"]),
            floor_exempt,
            exception_policy=(policy.get("archipelago") or {}).get("small_component_policy"),
            structural=frozenset(structural),
        )
        partition_field = "DDD_PARTITION"
        municipality_field = "DDD_MUNICIPALITY_PARTITION"
        partition_lookup = str(PARTITIONS)
        val["partition_populations"] = component_pop
    else:
        quota = hamilton(province_pop, k)

    if partition_mode == "physical_components_hamilton":
        modules["modulo_02_construir_adyacencias"].update({
            "bridge_admin_level_1_field": "CPRO",
            "bridge_admin_level_2_field": "CUMUN",
            "topology_bridges": _declared_physical_bridges(root, territory_id),
        })

    contract.update({
        "unit_id_role": "census_section", "admin_level_1_role": "province",
        "admin_level_2_role": "municipality", "province_codes": provinces,
        "k_districts": k, "k_source": pentry["k_source"], "k_rationale": pentry["rationale"],
        "k_reference_scope": pentry.get("k_reference_scope", "institutional_or_contractual_reference"),
        "k_reference_source": pentry.get("k_reference_source"),
        "apportionment_source": pentry.get("apportionment_source", "ddd_design_policy"),
        "legal_apportionment_reused": bool(pentry.get("legal_apportionment_reused", False)),
        "legal_apportionment_context": pentry.get("legal_context"),
        "district_apportionment": "hamilton_components" if partition_mode == "physical_components_hamilton" else "hamilton",
        "population_floor_ratio": float(defaults["population_floor_ratio"]),
        "population_cap_ratio": float(defaults["population_cap_ratio"]),
        "target_tolerance_ratio": float(defaults["target_tolerance_ratio"]),
        **(defaults.get("limits_exception") or {"limits_profile": "standard-1.0.0"}),
        "require_graph_contiguity": True, "require_single_admin_level_1_per_district": True,
        "require_municipality_discipline": True,
        "oversized_municipality_rule": defaults["oversized_municipality_rule"],
        "municipality_atomicity_limit_ratio": float(defaults["municipality_atomicity_limit_ratio"]),
        "require_auditable_district_catalogue": True,
    })
    if floor_exempt:
        contract["population_floor_exempt_partitions"] = floor_exempt
        contract["small_component_exception_policy"] = policy["archipelago"]["small_component_policy"]

    base = f"territorios/{territory_id}/.cache/ddd/preparacion/{{run_name}}"
    run_name = f"{territory_id}_{edition}"
    m04_in = source_geo
    if partition_lookup:
        m04_in = base + f"/{run_name}_m03_particiones.geojson.zip"

    modules["modulo_04_generar_semillas"] = {
        "in_graph_json": modules["modulo_03_construir_grafo"]["out_graph_json"],
        "in_geojson": m04_in,
        "id_field": "CUSEC_KEY", "pop_field": "POP_{population_year}",
        "province_field": partition_field, "municipality_field": municipality_field,
        "municipality_name_field": "NMUN",
        "district_apportionment": contract["district_apportionment"], "k_districts": k,
        "municipality_atomicity_limit_ratio": float(defaults["municipality_atomicity_limit_ratio"]),
        "preserve_province_residual_feasibility": True, "seed": 12345,
        "out_geojson": base + f"/{run_name}_m04_semillas.geojson.zip",
        "out_report": base + f"/{run_name}_m04_informe.json",
    }
    if partition_lookup:
        modules["modulo_04_generar_semillas"].update({
            "source_geojson": source_geo,
            "hard_partition_lookup": partition_lookup,
            "hard_partition_territory_id": territory_id,
        })

    modules["modulo_05_optimizar_distritos"] = {
        "in_graph_json": modules["modulo_03_construir_grafo"]["out_graph_json"],
        "in_geojson": modules["modulo_04_generar_semillas"]["out_geojson"],
        "id_field": "CUSEC_KEY", "pop_field": "POP_{population_year}", "district_field": "district_id",
        "province_field": partition_field, "municipality_field": municipality_field,
        "greedy_moves_limit": 1000, "anneal_iters": 20000, "seed": 12345,
        "anneal_seed_offset": 0, "anneal_outside_penalty": 0.01,
        "anneal_maxdev_weight": 0.05, "anneal_churn_weight": 0.0016,
        "anneal_temp_start": 0.02, "anneal_temp_end": 0.0005,
        "swap_polish_max": 0,
        "out_geojson": base + f"/{run_name}_m05_distritos_optimizados.geojson.zip",
        "out_report": base + f"/{run_name}_m05_informe.json",
    }
    modules["modulo_06_consolidar_distritos"] = {
        "in_geojson": modules["modulo_05_optimizar_distritos"]["out_geojson"],
        "id_field": "CUSEC_KEY", "district_field": "district_id", "pop_field": "POP_{population_year}",
        "province_field": partition_field, "province_name_field": "NPRO",
        "municipality_field": municipality_field, "municipality_name_field": "NMUN",
        "cudis_field": "CUDIS", "metric_crs": "EPSG:3035", "expected_districts": k,
        "strict_expected_k": True,
        "out_summary_csv": base + f"/{run_name}_m06_resumen_distritos.csv",
        "out_catalog_csv": base + f"/{run_name}_m06_catalogo_distritos.csv",
        "out_composition_csv": base + f"/{run_name}_m06_composicion_distritos.csv",
        "out_geojson": base + f"/{run_name}_m06_secciones.geojson.zip",
        "out_district_geojson": base + f"/{run_name}_m06_distritos.geojson.zip",
    }

    val.update({
        "expected_province_codes": provinces, "expected_districts": k,
        "population_floor_ratio": float(defaults["population_floor_ratio"]),
        "population_cap_ratio": float(defaults["population_cap_ratio"]),
        "target_tolerance_ratio": float(defaults["target_tolerance_ratio"]),
        "province_apportionment": contract["district_apportionment"],
        "province_districts": quota,
        "require_unique_section_id": True, "require_non_null_population": True,
        "require_graph_contiguity": True,
        "require_single_province_per_district": True,
        "require_municipality_discipline": True,
        "province_field": partition_field, "municipality_field": municipality_field,
        "municipality_name_field": "NMUN",
        "municipality_atomicity_limit_ratio": float(defaults["municipality_atomicity_limit_ratio"]),
        "max_mixed_districts_per_split_municipality": 1,
        "require_m06_population_conservation": True,
        "require_m06_assignment_identity_with_m05": True,
        "population_floor_exempt_partitions": floor_exempt,
        "partition_apportionment_audit": partition_audit,
    })
    if partition_mode == "physical_components_hamilton":
        val.update({
            "require_one_graph_component_per_province": False,
            "require_connected_municipalities": False,
            "hard_partition_mode": "physical_components",
            "hard_partition_lookup": str(PARTITIONS),
        })

    _apply_source_contract(
        cfg,
        population_year=int(population_year),
        section_year=int(section_year),
        baseline=baseline,
        source_inputs=source_inputs,
        resolved_contract=resolved_contract,
    )

    # La fuente preparada no habilita generación: la puerta pre-M04 lo hará después.
    row.update({
        "contract_level": "production_m01_m06", "production_authorization": "AUTHORIZED",
        "k_districts": k, "k_source": pentry["k_source"], "k_rationale": pentry["rationale"],
        "status": "source_prepared_pending_pre_m04",
    })
    update_master_entry(
        master_path, territory_id, status="source_prepared_pending_pre_m04", authorization="AUTHORIZED",
        k=k, k_source=pentry["k_source"], k_rationale=pentry["rationale"],
    )
    ywrite(contract_path, cfg)

    report = validate_production_contract(contract_path, expected_territory=territory_id)
    if report["status"] != "ADMITTED" or not report.get("production_authorized"):
        raise ValueError("Contrato auto-materializado rechazado: " + "; ".join(report.get("errors") or []))
    return {
        "schema": "ddd-generation-contract-materialization/1.0",
        "territory_id": territory_id,
        "edition": edition,
        "population_year": population_year,
        "section_year": section_year,
        "contract_path": str(contract_path.relative_to(raiz_motor(root))),
        "k": k, "partition_mode": partition_mode,
        "k_reference_scope": pentry.get("k_reference_scope", "institutional_or_contractual_reference"),
        "apportionment_source": pentry.get("apportionment_source", "ddd_design_policy"),
        "legal_apportionment_reused": bool(pentry.get("legal_apportionment_reused", False)),
        "legal_apportionment_context": pentry.get("legal_context"),
        "partition_districts": quota,
        "partition_apportionment_audit": partition_audit,
        "population_floor_exempt_partitions": floor_exempt,
        "source_baseline": baseline,
        "contract_sha256": report["contract_sha256"],
        "generation_enabled": False,
        "status": "SOURCE_PREPARED_PENDING_PRE_M04",
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root-dir", default=".")
    ap.add_argument("--territory-id", required=True)
    ap.add_argument("--edition", required=True)
    ap.add_argument("--package", required=True)
    ap.add_argument("--source-year")
    ap.add_argument("--population-year")
    ap.add_argument("--section-year")
    ap.add_argument("--output")
    args = ap.parse_args()
    root = Path(args.root_dir).resolve()
    result = materialize(
        root,
        args.territory_id,
        str(args.edition),
        Path(args.package).resolve(),
        args.source_year,
        args.population_year,
        args.section_year,
    )
    payload = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        Path(args.output).write_text(payload, encoding="utf-8")
    print(payload, end="")


if __name__ == "__main__":
    main()
