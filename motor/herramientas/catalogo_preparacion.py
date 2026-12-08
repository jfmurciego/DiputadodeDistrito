#!/usr/bin/env python3
"""Catálogo de preparación territorial.

CAMBIOS 2026-10-30: la validación cruza también con pilot_territories del catálogo maestro.
CAMBIOS 2026-12-05 (T-599 PR 1, diseño T-393 §2-§5): las filas del histórico por época (`nacNN_hAAAA_MM`, clave de edición `AAAA-MM`,
campo `historico_epoca`) se validan contra su contrato por elección (`motor/configuracion/historico_epoca/contrato_AAAA_MM.json`: sha256,
provincia, K y estado) en lugar de exigir el YAML materializado ni la declaración territorial de las ediciones vigentes; el nombre
del catálogo maestro es el de la provincia más « (AAAA-MM)». Las filas vigentes se validan igual que antes.
ANTERIOR: archivo/legacy/herramientas/catalogo_preparacion_pre_t599_20261205.py (y antes: catalogo_preparacion_pre_pilotos_20261030.py)
"""
from __future__ import annotations
import argparse, hashlib, json, re
from pathlib import Path
import yaml
import sys as _sys
_RAIZ=str(Path(__file__).resolve().parents[1])
if _RAIZ not in _sys.path: _sys.path.insert(0,_RAIZ)
from ddd_core.territorio_ids import mismo_territorio, ruta_existente, variantes, misma_ruta, base_y_eleccion, es_historico  # noqa: E402  (T-220: evidencia con id viejo o nuevo; T-599: histórico)
from herramientas.rutas_logicas import raiz_motor  # T-754: los datos guardan rutas relativas a motor/


def _mismo(a,b)->bool:
    return mismo_territorio(str(a or ""),str(b or ""))

try:
    from herramientas.catalogo_territorios import normalize_territory_input
except ModuleNotFoundError:  # ejecución directa como script
    from catalogo_territorios import normalize_territory_input

CATALOG=Path("motor/configuracion/catalogo_preparacion.yaml")
CATALOG_HISTORICO=Path("motor/configuracion/catalogo_preparacion_historico.yaml")  # T-599: filas `nacNN_hAAAA_MM`, generadas; fuera del universo del catálogo vivo
MASTER=Path("configuracion/catalogo_territorios_espana_2025.yaml")
REQUIRED=(
 "territory_declared","preparation_status","contract_path","territorial_source_declaration",
 "electoral_source_declaration","territorial_sources_prepared","territorial_contract_complete",
 "territorial_product_available","electoral_source_prepared","electoral_product_available",
 "territorial_certification","production_authorization","last_valid_checkpoint",
)
PREPARABLE={"READY","READY_INITIAL"}

def _sha256(path:Path)->str:
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def _yaml(path:Path)->dict:
    data=yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data,dict): raise ValueError(f"YAML inválido: {path}")
    return data

def load_catalog(path:Path=CATALOG)->dict:
    data=_yaml(path)
    if data.get("schema")!="ddd-preparation-catalog/1.1":
        raise ValueError("Esquema de catálogo de preparación no reconocido")
    rows=data.get("territories")
    if not isinstance(rows,list) or not rows: raise ValueError("Catálogo vacío")
    seen=set()
    for row in rows:
        tid=str(row.get("territory_id") or ""); name=str(row.get("name") or "")
        if not tid or not name or tid in seen: raise ValueError(f"Territorio inválido o duplicado: {tid!r}")
        seen.add(tid)
        editions=row.get("editions") or {}
        if not isinstance(editions,dict) or not editions: raise ValueError(f"{tid}: sin ediciones")
        for edition,state in editions.items():
            if not isinstance(state,dict): raise ValueError(f"{tid}/{edition}: estado inválido")
            missing=[k for k in REQUIRED if k not in state]
            if missing: raise ValueError(f"{tid}/{edition}: faltan {', '.join(missing)}")
            if state["preparation_status"] not in PREPARABLE|{"PENDING_INCORPORATION"}:
                raise ValueError(f"{tid}/{edition}: preparation_status inválido")
            cp=state.get("last_valid_checkpoint")
            if cp is not None and (not isinstance(cp,dict) or not isinstance(cp.get("run_id"),int) or not re.fullmatch(r"M0[1-8]",str(cp.get("stage") or ""))):
                raise ValueError(f"{tid}/{edition}: checkpoint inválido")
    return data

def _errores_historico(root:Path,tid:str,edition:str,hist:dict,base_tid:str)->list[str]:
    """Una fila `_hAAAA_MM` contra el contrato de su elección: existe, sha256, provincia, K y estado (T-393 §4)."""
    errs=[]
    eleccion=base_y_eleccion(tid)[1]
    if str(edition)!=str(eleccion) or str(hist.get("eleccion"))!=str(eleccion):
        errs.append(f"{tid}/{edition}: la elección de la fila, la de su id y la de `historico_epoca` no coinciden")
    rel=str(hist.get("contrato") or "")
    if rel!=f"configuracion/historico_epoca/contrato_{str(eleccion).replace('-','_')}.json":
        errs.append(f"{tid}/{edition}: `historico_epoca.contrato` no es el contrato de la elección: {rel!r}")
        return errs
    f=raiz_motor(root)/rel
    if not f.is_file():
        errs.append(f"{tid}/{edition}: contrato por elección inexistente: {rel}"); return errs
    if _sha256(f)!=str(hist.get("contrato_sha256")):
        errs.append(f"{tid}/{edition}: sha256 del contrato por elección no coincide con el del catálogo")
    try:
        prov=next((p for p in (json.loads(f.read_text(encoding="utf-8")).get("provincias") or {}).values() if p.get("territorio")==base_tid),None)
    except Exception as exc:
        errs.append(f"{tid}/{edition}: contrato por elección ilegible: {exc}"); return errs
    if prov is None: errs.append(f"{tid}/{edition}: la provincia no figura en el contrato de {eleccion}")
    else:
        if prov.get("K")!=hist.get("K"): errs.append(f"{tid}/{edition}: K del catálogo ({hist.get('K')}) ≠ K del contrato ({prov.get('K')})")
        if prov.get("estado")!=hist.get("estado"): errs.append(f"{tid}/{edition}: estado del catálogo ≠ estado del contrato")
    return errs

def _lateral(path:Path)->Path|None:
    """Fichero lateral del histórico que acompaña al catálogo vivo (solo si `path` es el catálogo vivo y existe)."""
    p=path.with_name(CATALOG_HISTORICO.name)
    return p if path.name==CATALOG.name and p.is_file() else None

def _filas(path:Path,historico:bool)->list[dict]:
    rows=list(load_catalog(path)["territories"])
    lat=_lateral(path) if historico else None
    return rows+(load_catalog(lat)["territories"] if lat else [])

def validate_repository(path:Path=CATALOG,root_dir:Path=Path("."))->list[str]:
    root=root_dir.resolve(); path_abs=path if path.is_absolute() else root/path; data=load_catalog(path_abs)
    data={**data,"territories":_filas(path_abs,True)}  # catálogo vivo + fichero lateral del histórico (T-599)
    master=_yaml(raiz_motor(root) / MASTER)
    errors=[]
    master_rows={}
    # Los pilotos pueden ampliarse, pero nunca ocultar duplicados de identidad.
    # Un dict comprehension permitiría que la última identidad sobrescribiera
    # silenciosamente a la anterior y validara un catálogo corrupto.
    for section in ("territories", "pilot_territories"):
        rows=master.get(section, [])
        if not isinstance(rows, list):
            errors.append(f"CATALOG_MASTER_INVALID: {section} no es una lista")
            continue
        for row in rows:
            if not isinstance(row, dict):
                errors.append(f"CATALOG_MASTER_INVALID: {section} contiene un registro no estructurado")
                continue
            tid=str(row.get("territory_id") or "").strip()
            name=str(row.get("name") or "").strip()
            if not tid or not name:
                errors.append(f"CATALOG_MASTER_INVALID: {section} tiene identidad o nombre vacío")
                continue
            if section == "pilot_territories":
                # Mismo contrato de identidad que load_pilot_territories:
                # sin CODAUTO y con pilot_code [A-Z][0-9][0-9].
                if row.get("autonomous_community_code_ine") not in (None, ""):
                    errors.append(f"CATALOG_MASTER_INVALID: {tid}: un territorio piloto no lleva CODAUTO")
                if not re.fullmatch(r"[A-Z]\d{2}", str(row.get("pilot_code") or "")):
                    errors.append(f"CATALOG_MASTER_INVALID: {tid}: pilot_code inválido")
            if tid in master_rows:
                errors.append(f"CATALOG_MASTER_DUPLICATE: {tid} repetido entre territorios y pilotos")
                continue
            master_rows[tid]=row
    for row in data["territories"]:
        tid=row["territory_id"]; name=row["name"]
        historico=es_historico(tid)  # T-599: `nacNN_hAAAA_MM` (el contrato materializado lleva el id de la provincia y el año)
        base_tid,eleccion_tid=base_y_eleccion(tid)
        m=master_rows.get(base_tid)
        esperado=f"{m.get('name')} ({eleccion_tid})" if (m and historico) else (m or {}).get("name")
        if not m: errors.append(f"{tid}: ausente del catálogo territorial maestro")
        elif str(esperado)!=name: errors.append(f"{tid}: nombre no coincide con catálogo maestro")
        if historico and list(row["editions"])!=[eleccion_tid]:
            errors.append(f"{tid}: una fila del histórico lleva solo la edición {eleccion_tid!r}, no {list(row['editions'])}")
        for edition,state in row["editions"].items():
            hist=state.get("historico_epoca")
            if historico!=isinstance(hist,dict):
                errors.append(f"{tid}/{edition}: `historico_epoca` solo en las filas `_hAAAA_MM` y obligatorio en ellas")
            if isinstance(hist,dict): errors.extend(_errores_historico(root,tid,edition,hist,base_tid))
            contract_raw=state.get("contract_path")
            contract=ruta_existente(raiz_motor(root),contract_raw) if contract_raw else None
            cfg=None
            if contract_raw:
                if not contract.is_file():
                    if not isinstance(hist,dict): errors.append(f"{tid}/{edition}: contract_path inexistente: {contract_raw}")  # histórico: se materializa en el runner (T-393 §4)
                else:
                    try: cfg=_yaml(contract)
                    except Exception as exc: errors.append(f"{tid}/{edition}: contrato ilegible: {exc}")
            if cfg is not None:
                meta=cfg.get("meta") or {}
                if not mismo_territorio(str(meta.get("territory_id") or ""), str(base_tid)): errors.append(f"{tid}/{edition}: meta.territory_id no coincide")
                if str(meta.get("year") or "")!=(str(edition)[:4] if historico else str(edition)): errors.append(f"{tid}/{edition}: meta.year no coincide")
                actual_auth=str(meta.get("production_authorization") or "NONE")
                if actual_auth!=str(state.get("production_authorization")):
                    errors.append(f"{tid}/{edition}: production_authorization catálogo={state.get('production_authorization')} contrato={actual_auth}")
                if state.get("territorial_contract_complete") and str(meta.get("contract_level"))!="production_m01_m06":
                    errors.append(f"{tid}/{edition}: contrato marcado completo pero contract_level={meta.get('contract_level')}")
            elif state.get("territorial_contract_complete") and not isinstance(hist,dict):
                errors.append(f"{tid}/{edition}: contrato completo sin fichero materializado")
            src_raw=state.get("territorial_source_declaration")
            if src_raw and isinstance(hist,dict):  # la declaración del histórico es el contrato por elección (T-393 §5)
                if str(src_raw)!=str(hist.get("contrato")):
                    errors.append(f"{tid}/{edition}: la declaración territorial del histórico no es su contrato por elección")
            elif src_raw:
                src=ruta_existente(raiz_motor(root),src_raw)
                if not src.is_file(): errors.append(f"{tid}/{edition}: declaración territorial inexistente: {src_raw}")
                else:
                    d=_yaml(src); tr=d.get("territory") or {}
                    if not mismo_territorio(str(tr.get("id") or ""), str(tid)) or str(tr.get("edition") or "")!=str(edition):
                        errors.append(f"{tid}/{edition}: declaración territorial no corresponde al catálogo")
            if state.get("preparation_status") in PREPARABLE and not src_raw:
                errors.append(f"{tid}/{edition}: preparable sin declaración territorial inicial")
            if state.get("preparation_status")=="PENDING_INCORPORATION" and src_raw:
                errors.append(f"{tid}/{edition}: pendiente pese a tener declaración territorial")
            if state.get("territorial_sources_prepared") and not src_raw:
                errors.append(f"{tid}/{edition}: fuentes preparadas sin declaración")
            ed_raw=state.get("electoral_source_declaration")
            if ed_raw and not ruta_existente(raiz_motor(root),ed_raw).is_file():
                errors.append(f"{tid}/{edition}: declaración electoral inexistente: {ed_raw}")

            prep=state.get("preparation_evidence") or {}
            if state.get("territorial_sources_prepared") and isinstance(prep,dict):
                receipt_raw=str(prep.get("receipt_path") or "")
                if receipt_raw:
                    receipt_path=ruta_existente(raiz_motor(root),receipt_raw)
                    if not receipt_path.is_file():
                        errors.append(f"{tid}/{edition}: receipt territorial versionado inexistente: {receipt_raw}")
                    else:
                        try:
                            receipt=json.loads(receipt_path.read_text(encoding="utf-8"))
                            if receipt.get("schema")!="ddd.territorial-source-receipt/1.0":
                                errors.append(f"{tid}/{edition}: schema de receipt territorial inválido")
                            if not _mismo(receipt.get("territory_id"),tid) or str(receipt.get("edition") or "")!=str(edition):
                                errors.append(f"{tid}/{edition}: receipt territorial pertenece a otra identidad")
                            for key in ("run_id","artifact_name","artifact_sha256","package_sha256","territorial_identity_sha256"):
                                expected=prep.get(key)
                                actual=receipt.get(key)
                                if expected not in (None,"") and str(actual)!=str(expected):
                                    errors.append(f"{tid}/{edition}: receipt territorial contradice preparation_evidence.{key}")
                        except Exception as exc:
                            errors.append(f"{tid}/{edition}: receipt territorial inválido: {exc}")

            evidence=state.get("evidence") or {}
            generation_raw=str(evidence.get("generation_preflight") or "")
            generation_status=""
            if generation_raw:
                generation_path=ruta_existente(raiz_motor(root),generation_raw)
                if not generation_path.is_file():
                    errors.append(f"{tid}/{edition}: evidencia pre-generación inexistente: {generation_raw}")
                else:
                    try:
                        generation=json.loads(generation_path.read_text(encoding="utf-8"))
                        if generation.get("schema")!="ddd.catalog-evidence/1.0" or generation.get("kind")!="generation_preflight":
                            errors.append(f"{tid}/{edition}: schema/tipo de evaluación pre-generación inválido")
                        if not _mismo(generation.get("territory_id"),tid) or str(generation.get("edition") or "")!=str(edition):
                            errors.append(f"{tid}/{edition}: evaluación pre-generación pertenece a otra identidad")
                        explicit_generation_status=generation.get("evaluation_status")
                        if explicit_generation_status not in (None,""):
                            generation_status=str(explicit_generation_status).upper()
                            if generation_status not in {"ENABLED","BLOCKED","PENDING","ERROR_TECHNICAL"}:
                                errors.append(f"{tid}/{edition}: estado de evaluación pre-generación inválido: {generation_status!r}")
                        elif state.get("generation_enabled") is True and generation.get("decision")=="READY_FOR_FIRST_GENERATION":
                            # Compatibilidad: la evidencia histórica sólo se interpreta como
                            # habilitante cuando el estado durable antiguo también lo estaba.
                            generation_status="ENABLED"
                        source=generation.get("source") or {}
                        for key in ("artifact_sha256","package_sha256","compatibility_identity_sha256"):
                            expected=str(prep.get(key) or "").removeprefix("sha256:")
                            actual=str(source.get(key) or "").removeprefix("sha256:")
                            if expected and actual!=expected:
                                errors.append(f"{tid}/{edition}: evaluación pre-generación contradice preparation_evidence.{key}")
                    except Exception as exc:
                        errors.append(f"{tid}/{edition}: evaluación pre-generación inválida: {exc}")
            if state.get("generation_enabled") is True:
                if not generation_raw:
                    errors.append(f"{tid}/{edition}: generation_enabled=true sin evidence.generation_preflight")
                elif generation_status and generation_status!="ENABLED":
                    errors.append(f"{tid}/{edition}: generation_enabled=true con evaluación {generation_status}")
                if cfg is None:
                    errors.append(f"{tid}/{edition}: generation_enabled=true sin contrato legible")
                else:
                    generation_state=cfg.get("generation_state") or {}
                    if generation_state.get("generation_enabled") is not True:
                        errors.append(f"{tid}/{edition}: catálogo habilita generación pero contrato no")
            elif generation_status=="ENABLED":
                errors.append(f"{tid}/{edition}: evaluación ENABLED registrada pero generation_enabled=false")
            if state.get("generation_enabled") is False and cfg is not None:
                generation_state=cfg.get("generation_state") or {}
                residual_pre_m04=[
                    key for key in (
                        "pre_m04_run_id",
                        "pre_m04_source_commit",
                        "pre_m04_artifact_sha256",
                    )
                    if generation_state.get(key) not in (None,"")
                ]
                if residual_pre_m04:
                    errors.append(
                        f"{tid}/{edition}: generation_enabled=false conserva fingerprints pre-M04 residuales: "
                        + ", ".join(residual_pre_m04)
                    )
            pair_raw=str(evidence.get("prepared_source_pair") or "")
            if pair_raw:
                pair_path=ruta_existente(raiz_motor(root),pair_raw)
                if not pair_path.is_file():
                    errors.append(f"{tid}/{edition}: par preparado durable inexistente: {pair_raw}")
                else:
                    try:
                        pair=json.loads(pair_path.read_text(encoding="utf-8"))
                        if pair.get("schema")!="ddd.prepared-source-pair/1.0":
                            errors.append(f"{tid}/{edition}: schema de par preparado inválido")
                        if not _mismo(pair.get("territory_id"),tid) or str(pair.get("edition") or "")!=str(edition):
                            errors.append(f"{tid}/{edition}: par preparado pertenece a otra identidad")
                        if str(pair.get("geometric_compatibility_key") or "")!=str((pair.get("territorial_source") or {}).get("territorial_identity_sha256") or ""):
                            errors.append(f"{tid}/{edition}: clave geométrica no coincide con identidad territorial del par")
                        for side in ("territorial_source","electoral_source"):
                            receipt_rel=str((pair.get(side) or {}).get("receipt_path") or "")
                            if not receipt_rel or not ruta_existente(raiz_motor(root),receipt_rel).is_file():
                                errors.append(f"{tid}/{edition}: par preparado sin receipt durable de {side}")
                    except Exception as exc:
                        errors.append(f"{tid}/{edition}: par preparado inválido: {exc}")

            lineage_raw=str(evidence.get("territorial_product_source_lineage") or "")
            if lineage_raw:
                lineage_path=ruta_existente(raiz_motor(root),lineage_raw)
                if not lineage_path.is_file():
                    errors.append(f"{tid}/{edition}: linaje producto→fuente inexistente: {lineage_raw}")
                else:
                    try:
                        lineage=json.loads(lineage_path.read_text(encoding="utf-8"))
                        if lineage.get("schema")!="ddd.territorial-product-source-lineage/1.0":
                            errors.append(f"{tid}/{edition}: schema de linaje producto→fuente inválido")
                        if not mismo_territorio(str(lineage.get("territory_id") or ""), str(tid)):
                            errors.append(f"{tid}/{edition}: linaje producto→fuente pertenece a otro territorio")
                    except Exception as exc:
                        errors.append(f"{tid}/{edition}: linaje producto→fuente inválido: {exc}")

            def require_evidence(kind:str,flag:str)->Path|None:
                if not state.get(flag): return None
                raw=evidence.get(kind)
                if not raw:
                    errors.append(f"{tid}/{edition}: {flag}=true sin evidence.{kind}")
                    return None
                p=ruta_existente(raiz_motor(root),str(raw))
                if not p.is_file() or p.stat().st_size<=0:
                    errors.append(f"{tid}/{edition}: evidencia inexistente o vacía: {raw}")
                    return None
                return p

            require_evidence("territorial_product","territorial_product_available")
            require_evidence("electoral_product","electoral_product_available")
            electoral_evidence=require_evidence("electoral_source","electoral_source_prepared")
            if state.get("electoral_source_prepared") and electoral_evidence is not None:
                receipt=None
                try:
                    receipt=json.loads(electoral_evidence.read_text(encoding="utf-8"))
                except Exception:
                    receipt=None
                if isinstance(receipt,dict) and receipt.get("schema")=="ddd.catalog-evidence/1.0":
                    if receipt.get("kind")!="electoral_source":
                        errors.append(f"{tid}/{edition}: evidencia electoral con tipo inválido")
                    if not _mismo(receipt.get("territory_id"),tid) or str(receipt.get("edition") or "")!=str(edition):
                        errors.append(f"{tid}/{edition}: evidencia electoral no corresponde al territorio/edición")
                    if not isinstance(receipt.get("run_id"),int) or not str(receipt.get("artifact_name") or "").startswith(tuple(f"ddd-electoral-package-{v}-{edition}-" for v in variantes(tid))):
                        errors.append(f"{tid}/{edition}: evidencia electoral sin run/artefacto durable")
                    if not re.fullmatch(r"[0-9a-f]{64}",str(receipt.get("artifact_sha256") or "")):
                        errors.append(f"{tid}/{edition}: evidencia electoral sin SHA-256 de artefacto")
                    if not misma_ruta(str(receipt.get("declaration") or ""),str(ed_raw or "")):
                        errors.append(f"{tid}/{edition}: evidencia electoral y declaración no coinciden")
                    if not ed_raw:
                        registry_raw=str(receipt.get("election_registry") or "")
                        if registry_raw:
                            if registry_raw!="configuracion/registro_electoral.yaml":
                                errors.append(f"{tid}/{edition}: registro electoral de evidencia no autorizado: {registry_raw}")
                            else:
                                registry_path=ruta_existente(raiz_motor(root),registry_raw)
                                if not registry_path.is_file():
                                    errors.append(f"{tid}/{edition}: registro electoral común inexistente")
                                else:
                                    try:
                                        registry=_yaml(registry_path)
                                        if registry.get("schema")!="ddd-election-registry/1.0":
                                            errors.append(f"{tid}/{edition}: schema de registro electoral común inválido")
                                        if str(registry.get("edition") or "")!=str(edition):
                                            errors.append(f"{tid}/{edition}: edición de registro electoral común no coincide")
                                        registry_row=(registry.get("territories") or {}).get(tid)
                                        if not isinstance(registry_row,dict):
                                            errors.append(f"{tid}/{edition}: territorio ausente del registro electoral común")
                                        else:
                                            if str(registry_row.get("election_id") or "")!=str(receipt.get("election_id") or ""):
                                                errors.append(f"{tid}/{edition}: election_id de evidencia no coincide con registro electoral común")
                                            receipt_date=str(receipt.get("election_date") or "")
                                            if receipt_date and str(registry_row.get("election_date") or "")!=receipt_date:
                                                errors.append(f"{tid}/{edition}: election_date de evidencia no coincide con registro electoral común")
                                    except Exception as exc:
                                        errors.append(f"{tid}/{edition}: registro electoral común inválido: {exc}")
                        else:
                            election_contract_raw=str(receipt.get("election_contract") or "")
                            election_contract_hash=str(receipt.get("election_contract_sha256") or "").lower()
                            if not election_contract_raw or not re.fullmatch(r"[0-9a-f]{64}",election_contract_hash):
                                errors.append(f"{tid}/{edition}: evidencia electoral sin contrato materializado ni registro común verificable")
                            else:
                                election_contract_path=ruta_existente(raiz_motor(root),election_contract_raw)
                                if not election_contract_path.is_file():
                                    errors.append(f"{tid}/{edition}: contrato electoral de evidencia inexistente: {election_contract_raw}")
                                elif _sha256(election_contract_path).lower()!=election_contract_hash:
                                    errors.append(f"{tid}/{edition}: SHA-256 del contrato electoral de evidencia no coincide")
                                else:
                                    try:
                                        election_contract=json.loads(election_contract_path.read_text(encoding="utf-8"))
                                        if not mismo_territorio(str(election_contract.get("territory_id") or ""), str(tid)):
                                            errors.append(f"{tid}/{edition}: contrato electoral de evidencia pertenece a otro territorio")
                                        if str(election_contract.get("election_id") or "")!=str(receipt.get("election_id") or ""):
                                            errors.append(f"{tid}/{edition}: election_id de evidencia no coincide con contrato electoral")
                                    except Exception as exc:
                                        errors.append(f"{tid}/{edition}: contrato electoral de evidencia inválido: {exc}")
                else:
                    # Compatibilidad con evidencias históricas ya certificadas de Aragón/Castilla y León.
                    if cfg is None:
                        errors.append(f"{tid}/{edition}: fuente electoral preparada sin contrato territorial legible")
                    else:
                        m07=(cfg.get("modulos") or {}).get("modulo_07_agregar_resultados_electorales") or {}
                        contract_raw=m07.get("election_contract")
                        contract_path=ruta_existente(raiz_motor(root),str(contract_raw)) if contract_raw else None
                        if contract_path is None or not contract_path.is_file():
                            errors.append(f"{tid}/{edition}: fuente electoral preparada sin election_contract real")
                        else:
                            try:
                                contract=json.loads(contract_path.read_text(encoding="utf-8"))
                                sources=contract.get("sources") or []
                                if not sources:
                                    errors.append(f"{tid}/{edition}: election_contract sin fuentes")
                                for source in sources:
                                    src_raw=source.get("path"); expected=str(source.get("sha256") or "").lower()
                                    src=ruta_existente(raiz_motor(root),str(src_raw)) if src_raw else None
                                    if not src_raw or not expected:
                                        errors.append(f"{tid}/{edition}: fuente electoral sin path/sha256 contractual")
                                    elif src is not None and src.is_file() and _sha256(src).lower()!=expected:
                                        errors.append(f"{tid}/{edition}: SHA-256 electoral no coincide: {src_raw}")
                            except Exception as exc:
                                errors.append(f"{tid}/{edition}: election_contract inválido: {exc}")
    if errors: raise ValueError("\n".join(errors))
    return []

def rows_for(mode:str,path:Path=CATALOG,historico:bool=False)->list[dict]:
    out=[]
    for row in _filas(path,historico):
        for edition,state in (row.get("editions") or {}).items():
            if not state.get("territory_declared"): continue
            if mode=="preparation":
                eligible=state.get("preparation_status") in PREPARABLE
            elif mode in {"production","generation"}:
                eligible=bool(
                    state.get("territorial_sources_prepared")
                    and state.get("territorial_contract_complete")
                    and state.get("production_authorization")=="AUTHORIZED"
                    and (
                        state.get("generation_enabled") is True
                        or state.get("territorial_product_available") is True
                    )
                )
            elif mode=="electoral_application":
                eligible=bool(
                    state.get("territorial_product_available")
                    and state.get("electoral_source_prepared")
                    and state.get("territorial_contract_complete")
                    and state.get("production_authorization")=="AUTHORIZED"
                )
            else:
                raise ValueError(f"Modo de catálogo desconocido: {mode}")
            if eligible: out.append({"territory_id":row["territory_id"],"name":row["name"],"edition":str(edition),**state})
    return out

def resolve(mode:str,territory:str,edition:str,path:Path=CATALOG)->dict:
    territory=normalize_territory_input(territory)
    matches=[r for r in rows_for(mode,path,es_historico(territory.strip())) if r["edition"]==str(edition) and territory.strip() in {r["name"],r["territory_id"]}]
    if len(matches)!=1: raise SystemExit(f"No existe opción {mode} única para territorio={territory!r}, edición={edition!r}")
    return matches[0]

def lookup(territory:str,edition:str,path:Path=CATALOG)->dict:
    territory=normalize_territory_input(territory)
    matches=[]
    for row in _filas(path,es_historico(territory.strip())):
        if territory.strip()!=row["name"] and not _mismo(territory.strip(),row["territory_id"]): continue
        state=(row.get("editions") or {}).get(str(edition))
        if state is not None:
            matches.append({"territory_id":row["territory_id"],"name":row["name"],"edition":str(edition),**state})
    if len(matches)!=1:
        raise SystemExit(f"No existe territorio/edición único para territorio={territory!r}, edición={edition!r}")
    return matches[0]

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--catalog",type=Path,default=CATALOG); ap.add_argument("--root-dir",type=Path,default=Path("."))
    sub=ap.add_subparsers(dest="cmd",required=True)
    sub.add_parser("validate")
    modes=["preparation","production","generation","electoral_application"]
    op=sub.add_parser("options"); op.add_argument("--mode",choices=modes,required=True)
    rs=sub.add_parser("resolve"); rs.add_argument("--mode",choices=modes,required=True); rs.add_argument("--territory",required=True); rs.add_argument("--edition",required=True)
    lk=sub.add_parser("lookup"); lk.add_argument("--territory",required=True); lk.add_argument("--edition",required=True)
    a=ap.parse_args()
    path=a.catalog if a.catalog.is_absolute() else a.root_dir/a.catalog
    if a.cmd=="validate": validate_repository(path,a.root_dir); print("OK"); return
    if a.cmd=="options": print(json.dumps(rows_for(a.mode,path),ensure_ascii=False)); return
    if a.cmd=="lookup": print(json.dumps(lookup(a.territory,a.edition,path),ensure_ascii=False)); return
    print(json.dumps(resolve(a.mode,a.territory,a.edition,path),ensure_ascii=False))
if __name__=="__main__": main()
