#!/usr/bin/env python3
"""Resolución de la elección vigente por territorio.

CAMBIOS 2026-10-30: un territorio piloto (pilot_code, p. ej. Congreso Huesca) se identifica por su
pilot_code en lugar de CODAUTO.
ANTERIOR: archivo/legacy/herramientas/resolver_eleccion_vigente_pre_pilotos_20261030.py
CAMBIOS 2026-11-30 (T-594): estado «datos oficiales pendientes» (`datos_oficiales: PENDIENTES` en el registro electoral
  común). `resolve_for_preparation` lo devuelve en la fila (`datos_oficiales_pendientes`) y `errores_ruta_03` fija la regla:
  toda elección con datos tiene ruta técnica a la 03; sin ruta solo pasa si está marcada; marca y ruta a la vez = fallo.
ANTERIOR (T-594): archivo/legacy/herramientas/resolver_eleccion_vigente_pre_t594_20261130.py
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import yaml
import sys as _sys_t220  # noqa: E402
from pathlib import Path as _Path_t220  # noqa: E402
if str(_Path_t220(__file__).resolve().parents[1]) not in _sys_t220.path:
    _sys_t220.path.insert(0, str(_Path_t220(__file__).resolve().parents[1]))
from ddd_core.territorio_ids import mismo_territorio, ruta_existente, carpeta_de  # noqa: E402  (T-220: id viejo o nuevo)
from herramientas.rutas_logicas import raiz_motor  # T-754: los datos guardan rutas relativas a motor/

try:
    from herramientas.catalogo_territorios import normalize_territory_input
except ModuleNotFoundError:  # ejecución directa como script
    from catalogo_territorios import normalize_territory_input

DEFAULT = Path("motor/configuracion/elecciones_vigentes.yaml")
PREPARATION_CATALOG = Path("configuracion/catalogo_preparacion.yaml")
ELECTION_REGISTRY = Path("configuracion/registro_electoral.yaml")
DECLARATION_SCHEMA = "ddd-election-official-source-declaration/1.0"


def load_catalog(path: Path) -> dict:
    if not path.is_file(): return {"territories": []}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data.get("territories"), list): raise ValueError("Catálogo de elecciones vigentes sin territories")
    return data


def _load_yaml(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return data if isinstance(data, dict) else {}


def _catalog_preparation_row(root_dir: Path, territory: str, edition: str | None):
    path = raiz_motor(root_dir) / PREPARATION_CATALOG
    if not path.is_file(): return None
    data = _load_yaml(path); token = territory.strip()
    rows = [r for r in (data.get("territories") or []) if token in {str(r.get("territory_id") or ""), str(r.get("name") or "")}]
    if len(rows) != 1: return None
    row=rows[0]; tid=str(row.get("territory_id") or ""); name=str(row.get("name") or ""); selected=str(edition or data.get("default_edition") or ""); state=(row.get("editions") or {}).get(selected)
    return (tid,name,state) if tid and name and isinstance(state,dict) else None


def _declaration_candidates(root_dir, territory_id, state):
    result=[]; explicit=state.get("electoral_source_declaration")
    if explicit and (ruta_existente(raiz_motor(root_dir), str(explicit))).is_file(): result.append(ruta_existente(raiz_motor(root_dir), str(explicit)))
    folder=raiz_motor(root_dir)/"territorios"/carpeta_de(raiz_motor(root_dir), territory_id)/"config"/"elecciones"
    if folder.is_dir():
        for p in sorted(folder.glob("*.yaml")):
            if p not in result and _load_yaml(p).get("schema")==DECLARATION_SCHEMA: result.append(p)
    return result


def _row_from_materialized_contract(*,territory_id,name,territorial_edition,state,root_dir):
    raw=state.get("contract_path")
    if not raw or not (ruta_existente(raiz_motor(root_dir), str(raw))).is_file(): return None
    params=_load_yaml(ruta_existente(raiz_motor(root_dir), str(raw))); eraw=((params.get("modulos") or {}).get("modulo_07_agregar_resultados_electorales") or {}).get("election_contract")
    if not eraw or not (ruta_existente(raiz_motor(root_dir), str(eraw))).is_file(): return None
    try: data=json.loads((ruta_existente(raiz_motor(root_dir), str(eraw))).read_text(encoding="utf-8"))
    except Exception: return None
    if any(data.get(k) in (None,"") for k in ("territory_id","election_id","election_date")): return None
    if not mismo_territorio(str(data["territory_id"]), str(territory_id)): raise SystemExit(f"Contrato electoral de otro territorio: {eraw}")
    return {"territory_id":territory_id,"name":name,"territorial_edition":territorial_edition,"election_id":str(data["election_id"]),"election_date":str(data["election_date"]),"declaration":"","election_contract":str(eraw),"resolution_mode":"materialized_election_contract"}


def _row_from_declaration(*,territory_id,name,territorial_edition,declaration,root_dir):
    data=_load_yaml(declaration)
    for k in ("territory_id","election_id","election_date"):
        if data.get(k) in (None,""): raise SystemExit(f"Declaración electoral incompleta: {declaration}; falta {k}")
    if not mismo_territorio(str(data["territory_id"]), str(territory_id)): raise SystemExit(f"Declaración electoral de otro territorio: {declaration}")
    return {"territory_id":territory_id,"name":name,"territorial_edition":territorial_edition,"election_id":str(data["election_id"]),"election_date":str(data["election_date"]),"declaration":declaration.relative_to(raiz_motor(root_dir)).as_posix(),"resolution_mode":"auto_discovered_declaration"}


def resolve(territory:str,path:Path=DEFAULT,root_dir:Path=Path("."),edition:str|None=None)->dict:
    root=root_dir.resolve(); token=normalize_territory_input(territory); override=path if path.is_absolute() else root/path
    rows=[r for r in load_catalog(override)["territories"] if token in {str(r.get("territory_id") or ""),str(r.get("name") or "")}]
    if len(rows)>1: raise SystemExit(f"Elección vigente ambigua para territorio={territory!r}")
    if len(rows)==1:
        row=dict(rows[0]); declaration=ruta_existente(raiz_motor(root), str(row.get("declaration") or ""))
        if any(row.get(k) in (None,"") for k in ("territory_id","name","territorial_edition","election_id","election_date","declaration")) or not declaration.is_file():
            raise SystemExit("Elección vigente incompleta")
        declared=_load_yaml(declaration)
        if not mismo_territorio(str(declared.get("territory_id") or ""), str(row["territory_id"])):
            raise SystemExit("territory_id de declaración vigente no coincide")
        if declared.get("election_id")!=row["election_id"]:
            raise SystemExit("election_id de declaración vigente no coincide")
        if str(declared.get("election_date"))!=str(row["election_date"]):
            raise SystemExit("election_date de declaración vigente no coincide")
        row["resolution_mode"]="governed_override"; return row
    found=_catalog_preparation_row(root,token,edition)
    if found is None: raise SystemExit(f"Territorio o edición no declarados: territorio={territory!r}, edición={edition!r}")
    tid,name,state=found; ed=str(edition or _load_yaml(raiz_motor(root) / PREPARATION_CATALOG).get("default_edition") or "")
    resolved=[_row_from_declaration(territory_id=tid,name=name,territorial_edition=ed,declaration=p,root_dir=root) for p in _declaration_candidates(root,tid,state)]
    if not resolved:
        materialized=_row_from_materialized_contract(territory_id=tid,name=name,territorial_edition=ed,state=state,root_dir=root)
        if materialized is not None:return materialized
        raise SystemExit(f"No existe elección resoluble para territorio={territory!r}: no hay declaración de adquisición ni contrato electoral materializado.")
    resolved.sort(key=lambda r:date.fromisoformat(str(r["election_date"])),reverse=True)
    if len(resolved)>1 and resolved[0]["election_date"]==resolved[1]["election_date"]:
        raise SystemExit(
            f"Elección vigente ambigua para territorio={territory!r}: "
            f"{resolved[0]['election_id']} / {resolved[1]['election_id']}"
        )
    return resolved[0]


DATOS_OFICIALES_PENDIENTES = "PENDIENTES"
RUTAS_POR_DECLARACION = frozenset({"governed_override", "auto_discovered_declaration", "materialized_election_contract"})


def datos_oficiales_pendientes(entry: dict | None) -> bool:
    """T-594: la elección está registrada pero sus datos oficiales aún no existen."""
    return str((entry or {}).get("datos_oficiales") or "").strip().upper() == DATOS_OFICIALES_PENDIENTES


def errores_ruta_03(filas, contratos) -> list[tuple[str, str, str]]:
    """Regla de la ruta técnica a la 03 (T-594). `filas`: (registry_id, election_id, resolution_mode, pendiente);
    `contratos`: election_id con contrato o adaptador de resultados oficiales (un ensayo no cuenta). Devuelve (registry_id, election_id, motivo) por cada fallo."""
    errores = []
    for registry_id, election_id, mode, pendiente in filas:
        con_ruta = election_id in contratos or mode in RUTAS_POR_DECLARACION
        if pendiente and con_ruta:
            errores.append((registry_id, election_id, "MARCA_PENDIENTE_CON_CONTRATO"))
        elif not pendiente and not con_ruta:
            errores.append((registry_id, election_id, "SIN_RUTA_A_LA_03_Y_SIN_MARCA"))
    return errores


def resolve_for_preparation(territory:str,path:Path=DEFAULT,root_dir:Path=Path("."),edition:str|None=None)->dict:
    """Identidad electoral permite iniciar 03; no implica fuente adquirible ni paquete."""
    root=root_dir.resolve(); registry=_load_yaml(raiz_motor(root) / ELECTION_REGISTRY); selected=str(edition or _load_yaml(raiz_motor(root) / PREPARATION_CATALOG).get("default_edition") or "")
    entries=registry.get("territories") or {}; token=normalize_territory_input(territory); reg_id=None; entry=None
    for tid,row in entries.items():
        if token in {str(tid),str((row or {}).get("name") or "")}:
            reg_id=str(tid); entry=row; break
    if not isinstance(entry,dict): raise SystemExit(f"Territorio no inscrito en el registro electoral: {territory}")
    codauto=str(entry.get("codauto") or entry.get("pilot_code") or "")
    if not entry.get("pilot_code") and (len(codauto)!=2 or not codauto.isdigit()):
        raise SystemExit(f"CODAUTO electoral inválido para {reg_id}: {codauto!r}")
    # Resolve catalog through canonical name, avoiding id aliases that differ historically (e.g. Madrid).
    found=_catalog_preparation_row(root,str(entry.get("name") or ""),selected)
    if found is None: raise SystemExit(f"Territorio o edición no registrados: {territory!r}, {selected!r}")
    tid,name,_state=found
    if tid!=reg_id: raise SystemExit(f"Registro electoral y catálogo territorial discrepan: {reg_id} != {tid}")
    try:
        resolved=resolve(name,path,root,selected)
        resolved["codauto"]=codauto
        if datos_oficiales_pendientes(entry): resolved["datos_oficiales_pendientes"]=True
        return resolved
    except SystemExit as exc:
        if not (str(exc).startswith("No existe elección resoluble") or str(exc).startswith("Elección vigente incompleta")): raise
    eid=str(entry.get("election_id") or ""); edate=str(entry.get("election_date") or "")
    if not eid or not edate: raise SystemExit(f"Elección registrada incompleta: {tid}")
    date.fromisoformat(edate)
    row={"territory_id":tid,"name":name,"codauto":codauto,"territorial_edition":selected,"election_id":eid,"election_date":edate,"declaration":"","resolution_mode":"registered_identity_pending_source"}
    if datos_oficiales_pendientes(entry): row["datos_oficiales_pendientes"]=True
    return row


def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--territory",required=True); ap.add_argument("--edition"); ap.add_argument("--catalog",type=Path,default=DEFAULT); ap.add_argument("--root-dir",type=Path,default=Path(".")); ap.add_argument("--for-preparation",action="store_true"); a=ap.parse_args()
    fn=resolve_for_preparation if a.for_preparation else resolve; print(json.dumps(fn(a.territory,a.catalog,a.root_dir,a.edition),ensure_ascii=False))
if __name__=="__main__": main()
