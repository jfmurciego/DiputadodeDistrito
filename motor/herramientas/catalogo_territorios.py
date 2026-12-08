"""Catálogo territorial maestro.

CAMBIOS 2026-10-30: ``load_all_territories`` añade a las 19 comunidades y ciudades autónomas los
``pilot_territories`` (ámbitos no autonómicos, p. ej. el piloto Congreso Huesca); ``load_master``
sigue exigiendo exactamente las 19 con CODAUTO 01–19.
CAMBIOS 2026-11-01 (T-05): ``visible_name`` y ``visible_label`` dan el nombre público («Nacional Huesca»);
``format_territory_label`` conserva el nombre interno («Congreso Huesca»), que es el valor de los selectores.
CAMBIOS 2026-11-08 (T-102): los gemelos «Congreso 350» (scope congreso_350) se muestran como «Nacional 350 …».
ANTERIOR: archivo/legacy/herramientas/catalogo_territorios_pre_t102_20261108.py
"""
from __future__ import annotations

import re
from pathlib import Path
import sys as _sys
_RAIZ = str(Path(__file__).resolve().parents[1])
if _RAIZ not in _sys.path:
    _sys.path.insert(0, _RAIZ)
from ddd_core import territorio_ids  # noqa: E402  (T-220: ámbito por el resolutor, nunca por prefijo)

import yaml

MASTER = Path("motor/configuracion/catalogo_territorios_espana_2025.yaml")
COUNTRY_CODE = "ES"
COUNTRY_NAME = "España"
TERRITORY_CODE_RE = re.compile(r"^(\d{2})(?:\s*·\s*|\s+)(.+)$")
COUNTRY_LABEL_RE = re.compile(r"^([A-Z]{2})\s*·\s*(.+)$")


def _yaml(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"YAML inválido: {path}")
    return data


def load_master(path: Path = MASTER) -> list[dict]:
    rows = _yaml(path).get("territories")
    if not isinstance(rows, list) or len(rows) != 19:
        raise ValueError("El catálogo territorial maestro debe contener exactamente 19 territorios")
    seen_ids: set[str] = set()
    seen_codes: set[str] = set()
    result: list[dict] = []
    for row in rows:
        territory_id = str(row.get("territory_id") or "")
        name = str(row.get("name") or "")
        code = str(row.get("autonomous_community_code_ine") or "")
        if not territory_id or not name:
            raise ValueError("Catálogo territorial maestro con identidad incompleta")
        if not re.fullmatch(r"\d{2}", code):
            raise ValueError(f"{territory_id}: autonomous_community_code_ine inválido: {code!r}")
        if territory_id in seen_ids:
            raise ValueError(f"territory_id duplicado: {territory_id}")
        if code in seen_codes:
            raise ValueError(f"autonomous_community_code_ine duplicado: {code}")
        seen_ids.add(territory_id)
        seen_codes.add(code)
        result.append(dict(row))
    expected = {f"{n:02d}" for n in range(1, 20)}
    if seen_codes != expected:
        raise ValueError(
            f"CODAUTO incompletos: esperados {sorted(expected)}, observados {sorted(seen_codes)}"
        )
    return sorted(result, key=lambda row: row["autonomous_community_code_ine"])


def load_pilot_territories(path: Path = MASTER) -> list[dict]:
    """Ámbitos piloto no autonómicos: sin CODAUTO, con identidad propia y fuera de las campañas."""
    rows = _yaml(path).get("pilot_territories") or []
    if not isinstance(rows, list):
        raise ValueError("pilot_territories debe ser una lista")
    autonomous = {row["territory_id"] for row in load_master(path)}
    seen: set[str] = set()
    result: list[dict] = []
    for row in rows:
        territory_id = str(row.get("territory_id") or "")
        if not territory_id or not str(row.get("name") or ""):
            raise ValueError("Territorio piloto con identidad incompleta")
        if territory_id in autonomous or territory_id in seen:
            raise ValueError(f"territory_id piloto duplicado: {territory_id}")
        if row.get("autonomous_community_code_ine") not in (None, ""):
            raise ValueError(f"{territory_id}: un territorio piloto no lleva CODAUTO")
        if not re.fullmatch(r"[A-Z]\d{2}", str(row.get("pilot_code") or "")):
            raise ValueError(f"{territory_id}: pilot_code inválido")
        seen.add(territory_id)
        result.append(dict(row))
    return result


def load_all_territories(path: Path = MASTER) -> list[dict]:
    return load_master(path) + load_pilot_territories(path)


def master_index(path: Path = MASTER) -> dict[str, dict]:
    return {row["territory_id"]: row for row in load_all_territories(path)}


def format_territory_label(row: dict) -> str:
    if row.get("pilot_code"):
        return str(row["name"])
    return f"{row['autonomous_community_code_ine']} {row['name']}"


def visible_name(row: dict) -> str:
    """Nombre público: los ámbitos del Congreso se muestran como «nacional»; el interno no cambia."""
    name = str(row["name"])
    tid = str(row.get("territory_id") or "")
    if row.get("scope") in ("congreso", "congreso_350") or territorio_ids.es_nacional(tid) or territorio_ids.es_variante_350(tid):
        return "Nacional " + name.removeprefix("Congreso ").strip()
    return name


def visible_label(row: dict) -> str:
    if row.get("pilot_code"):
        return visible_name(row)
    return format_territory_label(row)


def selector_labels(path: Path = MASTER) -> list[str]:
    """Etiquetas de los selectores humanos: 19 CODAUTO en orden y, al final, los territorios piloto."""
    return [format_territory_label(row) for row in load_master(path)] + [
        format_territory_label(row) for row in load_pilot_territories(path)
    ]


def format_country_label(code: str = COUNTRY_CODE, name: str = COUNTRY_NAME) -> str:
    if code != COUNTRY_CODE or name != COUNTRY_NAME:
        raise ValueError(f"País no soportado: {code!r} / {name!r}")
    return f"{COUNTRY_CODE} · {COUNTRY_NAME}"


def normalize_territory_input(value: str, path: Path = MASTER) -> str:
    text = str(value or "").strip()
    match = TERRITORY_CODE_RE.fullmatch(text)
    if not match:
        return text

    code = match.group(1)
    name_or_id = match.group(2).strip()
    rows = load_master(path)
    by_code = {str(row["autonomous_community_code_ine"]): row for row in rows}
    coded = by_code.get(code)
    if coded is None:
        raise KeyError(
            f"CODAUTO territorial fuera de 01..19: {code!r} en {value!r}"
        )

    named = [
        row
        for row in rows
        if name_or_id in {str(row["name"]), str(row["territory_id"])}
    ]
    if len(named) != 1:
        raise KeyError(
            f"Nombre o identificador territorial no registrado en etiqueta: {name_or_id!r}"
        )
    if str(named[0]["territory_id"]) != str(coded["territory_id"]):
        raise KeyError(
            "Etiqueta territorial contradictoria: "
            f"CODAUTO {code} identifica {coded['name']!r} "
            f"({coded['territory_id']}), pero {name_or_id!r} identifica "
            f"{named[0]['name']!r} ({named[0]['territory_id']})"
        )
    return str(coded["name"])


def normalize_country_input(value: str) -> str:
    text = str(value or "").strip()
    match = COUNTRY_LABEL_RE.fullmatch(text)
    if match and match.group(1) == COUNTRY_CODE and match.group(2).strip() == COUNTRY_NAME:
        return COUNTRY_CODE
    if text in {COUNTRY_CODE, COUNTRY_NAME}:
        return COUNTRY_CODE
    raise KeyError(f"País no registrado: {value!r}")


def resolve_master(value: str, path: Path = MASTER) -> dict:
    wanted = normalize_territory_input(value)
    matches = [
        row
        for row in load_master(path)
        if wanted in {str(row["territory_id"]), str(row["name"])}
    ]
    if len(matches) != 1:
        raise KeyError(f"Territorio no registrado de forma única: {value!r}")
    return matches[0]
