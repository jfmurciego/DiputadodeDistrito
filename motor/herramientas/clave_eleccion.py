#!/usr/bin/env python3
"""Clave de elección y expansión elección → territorios.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.3.1 · FECHA: 2026-12-01 · ESTADO: candidato
CAMBIOS: 1.3.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
QUÉ HACE: define la clave `ES-<ámbito>-[<unidad>-]<AAAAMMDD>` y la resuelve contra el registro electoral.
  - Ámbito NAC (Congreso): unidad = número INE de provincia (canónico, D-2) o letras de matrícula (alias).
    `ES-NAC-20230723` es la elección entera (todas sus provincias); `ES-NAC-22-20230723` = `ES-NAC-HU-20230723`.
  - Ámbito AUT (autonómicas): unidad = CODAUTO. `ES-AUT-02-20260208` es Aragón; `ES-AUT-20230528` agrupa
    todas las autonómicas registradas con esa fecha.
  La fecha forma parte de la clave: dos elecciones distintas nunca resuelven al mismo territorio, y cada
  elección histórica necesita su propio territory_id (catálogo, checkpoints y artefactos van por territory_id).
  `validar` comprueba que ninguna clave canónica ni territory_id se repite en el registro.
NO HACE: lanzar ejecuciones. El workflow que consumía el plan (`activacion-por-eleccion.yml`) se retiró en T-589; el plan sigue disponible por línea de comandos.
CAMBIOS 1.0.1: D-2 confirmada (INE canónico); solo matrículas en español, las del catálogo maestro
  (PM, GE, OR…); IB, GI u OU se rechazan.
CAMBIOS 1.1.0: T-102, producto paralelo «Congreso 350» (pilot_code Rnn, variant congreso_350): clave
  `ES-NAC-R<CPRO>-AAAAMMDD`; la elección entera (`ES-NAC-AAAAMMDD`) no incluye las variantes.
CAMBIOS 1.2.0: T-375 (D-136): la fase `electoral` lanza `p10-fuentes.yml` (tipo «P12 electorales», `territorio` = código canónico, `regenerar` en lugar de `reutilizar_si_ya_preparada`; sin `data_edition`).
CAMBIOS 1.2.1: T-589, solo el docstring: el workflow `activacion-por-eleccion.yml` está retirado (su última versión, en archivo/legacy/workflows). Código intacto.
CAMBIOS 1.3.0: T-591a-3a: la 00 (`ejecucion-completa-proyecto.yml`) y la Legislatura (`preparacion-legislatura-vigente.yml`)
  se retiran. `completa` compone UNA «P00 Campaña» (`p00-campana.yml`, D-130: una campaña = una ejecución) con los códigos
  canónicos de la elección en `territorios`, «legislatura vigente», «Solo comprobar» y sin publicar (las `inputs` pueden
  cambiar `inicio` y `modo`); `activar` prepara el electoral con P10 como `electoral` (lo que hacía `prepare_one`).
ANTERIOR: archivo/legacy/herramientas/clave_eleccion_v1.2.1_20261130.py
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
import sys as _sys_t754  # noqa: E402
from pathlib import Path as _Path_t754  # noqa: E402
if str(_Path_t754(__file__).resolve().parents[1]) not in _sys_t754.path:  # T-754: los paquetes viven en motor/
    _sys_t754.path.insert(0, str(_Path_t754(__file__).resolve().parents[1]))
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)

import yaml

REGISTRY = Path("configuracion/registro_electoral.yaml")
MASTER = Path("configuracion/catalogo_territorios_espana_2025.yaml")


# Workflow, input del territorio y entradas fijas de cada fase.
PHASES = {
    "activar": ("p10-fuentes.yml", "territorio", {"tipo": "P12 electorales"}),  # T-591a-3a: antes la Legislatura (prepare_one)
    "electoral": ("p10-fuentes.yml", "territorio", {"tipo": "P12 electorales"}),
    "completa": ("p00-campana.yml", "territorios", {"eleccion": "legislatura vigente", "modo": "Solo comprobar",
                                                    "publicar": "no"}),  # T-591a-3a: una campaña con todos los códigos
}

_KEY = re.compile(r"^ES-(NAC|AUT)-(?:([0-9A-Z]{1,3})-)?(\d{8})$")


class ClaveError(ValueError):
    pass


def normalize(key: str) -> str:
    """Admite minúsculas, `/`, `_` o espacios como separador y la fecha con guiones (2023-07-23)."""
    text = str(key or "").strip().upper()
    text = re.sub(r"(\d{4})-(\d{2})-(\d{2})$", r"\1\2\3", text)
    return re.sub(r"[\s/_]+|-+", "-", text)


def parse(key: str) -> dict:
    m = _KEY.match(normalize(key))
    if not m:
        raise ClaveError(f"Clave de elección no válida: {key!r} (esperado ES-NAC|AUT-[unidad-]AAAAMMDD)")
    scope, unit, raw = m.groups()
    try:
        day = date(int(raw[:4]), int(raw[4:6]), int(raw[6:]))
    except ValueError as exc:
        raise ClaveError(f"Fecha inválida en la clave {key!r}") from exc
    return {"scope": scope, "unit": unit, "date": day.isoformat()}


def _load(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return data if isinstance(data, dict) else {}


def load_units(root: Path = Path(".")) -> list[dict]:
    """Una unidad por territorio del registro electoral, con su clave canónica y alias."""
    registry = _load(raiz_motor(root) / REGISTRY)
    master = _load(raiz_motor(root) / MASTER) if (raiz_motor(root) / MASTER).is_file() else {}
    plates = {str(p.get("territory_id")): str(p.get("plate_code") or "")
              for p in master.get("pilot_territories") or []}
    edition = str(registry.get("edition") or "")
    units = []
    for tid, row in (registry.get("territories") or {}).items():
        row = row or {}
        pilot = str(row.get("pilot_code") or "")
        variant = ""
        if re.fullmatch(r"C\d{2}", pilot):
            scope, code = "NAC", pilot[1:]
            aliases = [a for a in [plates.get(str(tid), "")] if a]
            dispatch = str(row["name"])
        elif re.fullmatch(r"R\d{2}", pilot):
            # Congreso 350 (T-102): misma elección, K = escaños reales; unidad propia, sin alias.
            scope, code, aliases, variant = "NAC", pilot, [], "congreso_350"
            dispatch = str(row["name"])
        elif re.fullmatch(r"\d{2}", str(row.get("codauto") or "")):
            scope, code, aliases = "AUT", str(row["codauto"]), []
            dispatch = f"{row['codauto']} {row['name']}"
        else:
            raise ClaveError(f"Territorio sin pilot_code Cnn/Rnn ni CODAUTO: {tid}")
        day = date.fromisoformat(str(row["election_date"]))
        units.append({
            "key": f"ES-{scope}-{code}-{day:%Y%m%d}", "scope": scope, "code": code,
            "aliases": [f"ES-{scope}-{a}-{day:%Y%m%d}" for a in dict.fromkeys(aliases)],
            "territory_id": str(tid), "name": str(row["name"]), "dispatch_name": dispatch,
            "election_id": str(row["election_id"]), "election_date": day.isoformat(), "edition": edition,
            "variant": variant,
        })
    return units


def _unit_code(scope: str, unit: str, units: list[dict]) -> str:
    if unit.isdigit():
        return unit.zfill(2)
    if any(u["scope"] == scope and u["code"] == unit for u in units):
        return unit
    for u in units:
        if u["scope"] == scope and any(a.split("-")[2] == unit for a in u["aliases"]):
            return u["code"]
    raise ClaveError(f"Matrícula desconocida: {unit}")


def canonical(key: str, units: list[dict]) -> str:
    p = parse(key)
    if p["unit"] is None:
        return f"ES-{p['scope']}-{p['date'].replace('-', '')}"
    return f"ES-{p['scope']}-{_unit_code(p['scope'], p['unit'], units)}-{p['date'].replace('-', '')}"


def _matches_filter(u: dict, token: str) -> bool:
    t = normalize(token)
    if t.isdigit():
        return u["code"] == t.zfill(2)
    names = {normalize(u["name"]), normalize(u["territory_id"]), normalize(u["dispatch_name"])}
    names |= {n.removeprefix("CONGRESO-") for n in names}
    return t in {a.split("-")[2] for a in u["aliases"]} or t in names


def expand(key: str, units: list[dict], only: list[str] | None = None) -> list[dict]:
    """Territorios de una elección (o de una sola unidad), ordenados por código."""
    p = parse(key)
    canon = canonical(key, units)
    if p["unit"] is None:
        rows = [u for u in units if u["scope"] == p["scope"] and u["election_date"] == p["date"]
                and not u.get("variant")]
    else:
        rows = [u for u in units if u["key"] == canon]
    if not rows:
        raise ClaveError(f"Elección no registrada: {canon}")
    if only:
        tokens = [t for t in only if str(t).strip()]
        unknown = [t for t in tokens if not any(_matches_filter(u, t) for u in rows)]
        if unknown:
            raise ClaveError(f"Filtro fuera de la elección {canon}: {', '.join(unknown)}")
        rows = [u for u in rows if any(_matches_filter(u, t) for t in tokens)]
    return sorted(rows, key=lambda u: u["code"])


def validate(units: list[dict]) -> list[str]:
    """Errores de colisión: misma clave canónica, mismo alias o mismo territory_id."""
    errors, seen = [], {}
    for u in units:
        for k in [u["key"], *u["aliases"]]:
            if k in seen and seen[k] != u["territory_id"]:
                errors.append(f"Clave {k} compartida por {seen[k]} y {u['territory_id']}")
            seen.setdefault(k, u["territory_id"])
    tids = [u["territory_id"] for u in units]
    errors += [f"territory_id repetido: {t}" for t in sorted({t for t in tids if tids.count(t) > 1})]
    return errors


def plan(key: str, phase: str, units: list[dict], only: list[str] | None = None, inputs: dict | None = None) -> dict:
    """Lanzamientos (workflow + inputs) de una fase para toda la elección; no lanza nada."""
    if phase not in PHASES:
        raise ClaveError(f"Fase desconocida: {phase}")
    workflow, field, fixed = PHASES[phase]
    rows = expand(key, units, only)
    dispatches = []
    if phase == "completa":
        # T-591a-3a (D-130): una sola «P00 Campaña» con todos los códigos canónicos; sin publicar.
        extra = {k: v for k, v in (inputs or {}).items() if k in ("inicio", "modo")}
        args = {field: ", ".join(u["territory_id"] for u in rows), **fixed, **extra}
        dispatches = [{"key": canonical(key, units), "territory_id": "", "workflow": workflow, "inputs": args}] if rows else []
        return {"election": canonical(key, units), "phase": phase, "count": len(rows), "dispatches": dispatches}
    for u in rows:
        args = {field: u["dispatch_name"], **fixed}
        if phase in ("electoral", "activar"):
            # T-375 (D-136): P10 Fuentes recibe UN código canónico (`territorio`) (sin edición: va fijada en el código)
            # y «regenerar aunque exista» en lugar de reutilizar_si_ya_preparada.
            args[field] = u["territory_id"]
            extra = dict(inputs or {})
            if "reutilizar_si_ya_preparada" in extra:
                extra["regenerar"] = "false" if str(extra.pop("reutilizar_si_ya_preparada")).lower() == "true" else "true"
            args.update(extra)
        dispatches.append({"key": u["key"], "territory_id": u["territory_id"], "workflow": workflow, "inputs": args})
    return {"election": canonical(key, units), "phase": phase, "count": len(dispatches), "dispatches": dispatches}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("accion", choices=["canonica", "expandir", "validar", "plan"])
    ap.add_argument("--clave", default="")
    ap.add_argument("--fase", default="completa", choices=sorted(PHASES))
    ap.add_argument("--solo", default="", help="Lista separada por comas (INE, matrícula, CODAUTO o nombre)")
    ap.add_argument("--input", action="append", default=[], help="k=v añadido a cada lanzamiento")
    ap.add_argument("--root-dir", type=Path, default=Path("."))
    a = ap.parse_args(argv)
    try:
        units = load_units(a.root_dir)
        only = [t.strip() for t in a.solo.split(",") if t.strip()] or None
        if a.accion == "validar":
            errors = validate(units)
            print(json.dumps({"ok": not errors, "units": len(units), "errors": errors}, ensure_ascii=False))
            return 1 if errors else 0
        if a.accion == "canonica":
            out = {"canonical": canonical(a.clave, units)}
        elif a.accion == "expandir":
            out = {"election": canonical(a.clave, units), "territories": expand(a.clave, units, only)}
        else:
            extra = dict(kv.split("=", 1) for kv in a.input)
            out = plan(a.clave, a.fase, units, only, extra)
    except ClaveError as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return 2
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
