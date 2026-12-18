#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
Módulo 03 — Construir grafo territorial
VERSIÓN: 7.7.1
NOMBRE DE VERSIÓN: Lector de geodatos único con registro del lector usado
FECHA: 2026-12-18
QUÉ HACE: construye el grafo canónico, preserva atributos comunitarios opcionales y audita conectividad global, provincial y municipal.
POR QUÉ ES SEPARADO: M03 es la frontera entre GIS y optimización; una discontinuidad administrativa debe detectarse aquí, no durante M04/M05, para impedir que el algoritmo trabaje sobre unidades atómicas topológicamente inválidas.
ESTADO: vigente — integración local-first.
CAMBIOS: 7.7.1 (auditoría; M-A8-18) — la lectura del GeoJSON de M01 pasa de la copia local `_gpd_read_file` (pyogrio → geopandas con
  pyogrio → geopandas, con `except Exception:pass`) a `ddd_core.lector_geodatos.leer_geodatos`: mismo lector (pyogrio) y mismos argumentos,
  pero cada lectura deja una línea en el registro con el lector usado y, si pyogrio cayó, el motivo. El grafo y el informe son los mismos
  bytes que con 7.7.0 salvo `version`.
  7.7.0 (auditoría P33; M-A2-08) — las comprobaciones que paran M03 (acreditación topológica obsoleta, componentes acreditados
  inválidos, provincias o municipios desconectados con su `require_*` activo) se evalúan ANTES de escribir nada: si alguna falla no se
  escribe el grafo ni el informe, se borran los de una ejecución anterior en el mismo destino y solo se escribe
  `<informe>_fallido.json` (el mismo informe más `status`, `failure` y `graph_written`; `<grafo>_informe_fallido.json` si el contrato no
  declara `out_report`). El grafo y el informe se escriben a `<salida>.tmp` y se mueven con `os.replace`
  (`ddd_core.escritura_atomica`). Con entradas válidas el grafo y el informe son los mismos bytes que con 7.6.0 salvo `version`.
  7.6.0 (T-297, Deslinde 1.1) — conserva en cada arista `shared_border_m` de M02 7.4.0 (número; si falta, no
  se inventa). La conectividad y las auditorías no cambian.
  7.5.0 — conserva COMARCA_CODIGO y COMARCA_NOMBRE en nodos y preserva en cada arista la semántica declarada por M02 (edge_type, admin_scope, reason y source); la conectividad no cambia.
MOTIVO: 7.7.1 — la auditoría del 18-12 (H-A8-11) halló la misma función de lectura copiada en M02, M03 y M06 con un `except Exception:pass`
  que dejaba caer el lector sin rastro: una divergencia de lector (tipo de columna, CRS) no constaba en ningún sitio.
  7.7.0 — la auditoría del 18-12 (H-A2-05) midió que M03 escribía el grafo y el informe antes de poder fallar: tras parar por una
  provincia desconectada con `require_one_graph_component_per_province` quedaba en disco un grafo con pinta válida.
  7.6.0 — transportar comunidades de interés como evidencia sin alterar el optimizador ni la topología certificada.
ANTERIOR: archivo/legacy/modulo03/03_construir_grafo_v7.7.0_20261218.py
"""
from __future__ import annotations
import sys,argparse,io,json,zipfile,collections
from pathlib import Path
from typing import Any,List,Tuple
PROJECT_ROOT=Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:sys.path.insert(0,str(PROJECT_ROOT))
import geopandas as gpd
import pandas as pd
from ddd_core.config import load_params_yaml,module_cfg,require
from ddd_core.territorial_validation import strict_population_series, validate_geodataframe
from ddd_core.escritura_atomica import escribir_texto_atomico,quitar
from ddd_core.lector_geodatos import leer_geodatos
from ddd_core.topology_preflight import validate_administrative_components, validate_topology_accreditation_binding

def load_geojson_any(path_str:str)->gpd.GeoDataFrame:
    p=Path(path_str).expanduser().resolve()
    if not p.exists():raise FileNotFoundError(f"GeoJSON no encontrado: {p}")
    if p.suffix.lower()==".zip" and p.name.lower().endswith(".geojson.zip"):
        with zipfile.ZipFile(p,"r") as z:
            members=[n for n in z.namelist() if n.lower().endswith((".geojson",".json")) and not n.endswith("/")]
            if not members:raise ValueError(f"ZIP GeoJSON sin .geojson/.json: {p}")
            data=z.read(members[0])
        return leer_geodatos(io.BytesIO(data),etiqueta=f"{p.name}!{members[0]}")
    return leer_geodatos(str(p))

def load_edges_jsonl(path_str:str)->List[dict]:
    p=Path(path_str).expanduser().resolve()
    if not p.exists():raise FileNotFoundError(f"Edges JSONL no encontrado: {p}")
    edges=[]
    with p.open("r",encoding="utf-8") as f:
        for line in f:
            line=line.strip()
            if not line:continue
            o=json.loads(line);u=str(o.get("u"));v=str(o.get("v"))
            if not u or not v or u==v:continue
            edge={"u":u,"v":v,"edge_type":str(o.get("edge_type") or "geometric")}
            for key in ("admin_scope","reason","source"):
                value=o.get(key)
                if value not in (None,""):edge[key]=str(value)
            if isinstance(o.get("shared_border_m"),(int,float)) and not isinstance(o.get("shared_border_m"),bool):
                edge["shared_border_m"]=float(o["shared_border_m"])
            edges.append(edge)
    return edges

def validate_minimum_graph(nodes,edges):
    """Impide que una preparación topológicamente vacía avance a optimización."""
    if not nodes:raise SystemExit("M03: grafo sin nodos; no existe universo territorial")
    if len(nodes)>1 and not edges:raise SystemExit(f"M03: grafo degenerado: {len(nodes)} nodos y cero aristas")

def build_nodes(df,id_field,pop_field,optional_fields=()):
    nodes=[]
    for record in df.to_dict("records"):
        node={"id":str(record[id_field]),"pop":int(record[pop_field])}
        for field in optional_fields:
            value=record.get(field)
            if value is not None and not pd.isna(value) and str(value).strip():node[field]=str(value).strip()
        nodes.append(node)
    return nodes

def write_json(obj:Any,out_path:str):
    """Escribe `obj` en `out_path` a `<salida>.tmp` y `os.replace`: un fallo a mitad no deja un fichero parcial."""
    escribir_texto_atomico(Path(out_path).expanduser().resolve(),json.dumps(obj,ensure_ascii=False,indent=2))

def failed_report_path(out_report:str,out_graph:str)->Path:
    """Dónde se escribe el informe de un M03 que para: `<informe>_fallido.json` (o `<grafo>_informe_fallido.json` sin `out_report`)."""
    if out_report:base=Path(out_report).expanduser().resolve();return base.with_name(base.stem+"_fallido.json")
    base=Path(out_graph).expanduser().resolve();return base.with_name(base.stem+"_informe_fallido.json")

def blocking_failure(val,accreditation,component_rejected,province_unresolved,municipality_unresolved):
    """Mensaje del primer motivo que impide cerrar M03 (None si ninguno). Se evalúa antes de escribir el grafo."""
    if accreditation.get("present") and not accreditation.get("valid"):return f"M03: acreditación topológica obsoleta: {accreditation.get('reason')}"
    if component_rejected:return f"M03: componentes administrativos acreditados inválidos: {component_rejected}"
    if province_unresolved and bool(val.get("require_one_graph_component_per_province",False)):return f"M03: provincias desconectadas tras M02 sin acreditación vigente: {province_unresolved}"
    if municipality_unresolved and bool(val.get("require_connected_municipalities",False)):return f"M03: municipios desconectados tras M02 sin acreditación vigente: {municipality_unresolved}"
    return None

def component_sets(nodes,adj):
    unseen=set(nodes);comps=[]
    while unseen:
        s=next(iter(unseen));unseen.remove(s);seen={s};q=[s]
        while q:
            u=q.pop()
            for v in adj.get(u,set()):
                if v in unseen:
                    unseen.remove(v);seen.add(v);q.append(v)
        comps.append(seen)
    return sorted(comps,key=lambda c:(-len(c),sorted(c)[0] if c else ""))

def graph_admin_fields(validation):
    """Use source administrative fields before physical M04 partitions exist."""
    if validation.get("hard_partition_mode") == "physical_components":
        return (
            str(validation.get("source_province_field") or "CPRO"),
            str(validation.get("source_municipality_field") or "CUMUN"),
            str(validation.get("source_municipality_name_field") or "NMUN"),
        )
    return (
        str(validation.get("province_field", "CPRO")),
        str(validation.get("municipality_field", "CUMUN")),
        str(validation.get("municipality_name_field", "NMUN")),
    )


def audit_group_components(gdf,id_field,group_fields,adj,name_field=None):
    cols=list(group_fields)+[id_field]+([name_field] if name_field and name_field in gdf.columns else [])
    x=gdf[cols].copy();x[id_field]=x[id_field].astype(str)
    out={};bad=[]
    grouper=group_fields[0] if len(group_fields)==1 else list(group_fields)
    for key,grp in x.groupby(grouper,dropna=False):
        if not isinstance(key,tuple):key=(key,)
        k="/".join(str(v) for v in key);nodes=set(grp[id_field]);comps=component_sets(nodes,adj)
        rec={"nodes":len(nodes),"components":len(comps),"component_sizes":[len(c) for c in comps]}
        if name_field and name_field in grp.columns:rec["name"]=str(grp[name_field].iloc[0])
        if len(comps)>1:
            rec["component_samples"]=[sorted(c)[:12] for c in comps]
            bad.append({"key":k,**rec})
        out[k]=rec
    return out,bad

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--params",required=True);args=ap.parse_args();cfg=load_params_yaml(args.params);s3=module_cfg(cfg,"modulo_03_construir_grafo",legacy_step_key="step3_build_graph");val=cfg.get("validation",{}) or {}
    in_geo=require(s3.get("in_geojson",""),"Falta módulo 03 in_geojson");in_edges=require(s3.get("in_edges_jsonl",""),"Falta módulo 03 in_edges_jsonl");id_field=require(s3.get("id_field",""),"Falta módulo 03 id_field");pop_field=require(s3.get("pop_field",""),"Falta módulo 03 pop_field");out_graph=require(s3.get("out_graph_json",""),"Falta módulo 03 out_graph_json");out_report=s3.get("out_report","") or ""
    gdf=load_geojson_any(in_geo)
    validate_geodataframe(gdf,label="M03 secciones de entrada")
    if id_field not in gdf.columns:raise SystemExit(f"M03: GeoJSON sin id_field '{id_field}'.")
    if pop_field not in gdf.columns:raise SystemExit(f"M03: GeoJSON sin pop_field '{pop_field}'.")
    optional_fields=[c for c in ("COMARCA_CODIGO","COMARCA_NOMBRE") if c in gdf.columns]
    df=gdf[[id_field,pop_field,*optional_fields]].copy();df[id_field]=df[id_field].astype(str);df[pop_field]=strict_population_series(df[pop_field],section_ids=df[id_field],label="población M03",require_non_null=True).astype("int64")
    nodes=build_nodes(df,id_field,pop_field,optional_fields);pop_map={n["id"]:n["pop"] for n in nodes};edges=load_edges_jsonl(in_edges);edges_f=[dict(e) for e in edges if e["u"] in pop_map and e["v"] in pop_map]
    validate_minimum_graph(nodes,edges_f)
    adj={n:set() for n in pop_map}
    for e in edges_f:
        adj[e["u"]].add(e["v"]);adj[e["v"]].add(e["u"])
    isolated=sum(1 for n in pop_map if not adj[n]);total_pop=int(sum(pop_map.values()))
    province_field,municipality_field,municipality_name_field=graph_admin_fields(val)
    audit_global=bool(val.get("audit_graph_components",True))
    audit_province=bool(val.get("audit_admin_level_1_components",val.get("require_one_graph_component_per_province",False)))
    audit_municipality=bool(val.get("audit_admin_level_2_components",val.get("require_connected_municipalities",False)))
    global_components=component_sets(set(pop_map),adj) if audit_global else []
    global_audit={"enabled":audit_global,"components":len(global_components),"component_sizes":[len(c) for c in global_components],"component_samples":[sorted(c)[:12] for c in global_components]}
    province_audit={};province_bad=[];municipality_audit={};municipality_bad=[]
    if audit_province:
        if province_field not in gdf.columns:raise SystemExit(f"M03: falta province_field '{province_field}' requerido por validación")
        gx=gdf.copy();gx[province_field]=gx[province_field].astype(str).str.zfill(2)
        province_audit,province_bad=audit_group_components(gx,id_field,[province_field],adj)
    if audit_municipality:
        for c in (province_field,municipality_field):
            if c not in gdf.columns:raise SystemExit(f"M03: falta campo administrativo '{c}' requerido por validación municipal")
        gx=gdf.copy();gx[province_field]=gx[province_field].astype(str).str.zfill(2);gx[municipality_field]=gx[municipality_field].astype(str).str.zfill(5)
        municipality_audit,municipality_bad=audit_group_components(gx,id_field,[province_field,municipality_field],adj,municipality_name_field)

    accreditation=validate_topology_accreditation_binding(cfg)
    accreditation_cfg=val.get("topology_accreditation") or {}
    component_accepted=[];component_rejected=[]
    if accreditation.get("valid"):
        if accreditation_cfg.get("administrative_components"):
            ax=gdf.copy()
            for c in (province_field,municipality_field):
                if c not in ax.columns:raise SystemExit(f"M03: falta campo administrativo '{c}' requerido por acreditación")
            ax[province_field]=ax[province_field].astype(str).str.zfill(2);ax[municipality_field]=ax[municipality_field].astype(str).str.zfill(5)
            admin_units={
                str(row[id_field]):{"province":str(row[province_field]),"municipality":str(row[municipality_field])}
                for _,row in ax.iterrows()
            }
            component_accepted,component_rejected=validate_administrative_components(
                units=admin_units,
                declarations=accreditation_cfg.get("administrative_components") or [],
                operational_edges=[(edge["u"],edge["v"]) for edge in edges_f],
            )
    admitted_scopes={str(item.get("admin_scope")) for item in component_accepted}
    province_unresolved=[
        item for item in province_bad
        if f"province:{str(item.get('key','')).split('/')[0].zfill(2)}" not in admitted_scopes
    ]
    municipality_unresolved=[
        item for item in municipality_bad
        if f"municipality:{str(item.get('key','')).split('/')[-1].zfill(5)}" not in admitted_scopes
    ]
    report={"module":"03","version":"7.7.1","nodes":len(nodes),"edges":len(edges_f),"isolated":isolated,"total_pop":total_pop,"id_field":id_field,"pop_field":pop_field,"optional_node_fields":optional_fields,"out_graph_json":out_graph,"global_component_audit":global_audit,"topology_accreditation":{**accreditation,"administrative_components":{"accepted":component_accepted,"rejected":component_rejected}},"province_component_audit":{"enabled":audit_province,"enforced":bool(val.get("require_one_graph_component_per_province",False)),"groups":len(province_audit),"disconnected":len(province_bad),"admitted_disconnected":len([x for x in component_accepted if str(x.get("admin_scope","")).startswith("province:")]),"unresolved":len(province_unresolved),"details":province_audit,"violations":province_bad,"unresolved_violations":province_unresolved},"municipality_component_audit":{"enabled":audit_municipality,"enforced":bool(val.get("require_connected_municipalities",False)),"groups":len(municipality_audit),"disconnected":len(municipality_bad),"admitted_disconnected":len([x for x in component_accepted if str(x.get("admin_scope","")).startswith("municipality:")]),"unresolved":len(municipality_unresolved),"details":municipality_audit,"violations":municipality_bad,"unresolved_violations":municipality_unresolved}}
    failed_path=failed_report_path(out_report,out_graph)
    failure=blocking_failure(val,accreditation,component_rejected,province_unresolved,municipality_unresolved)
    if failure:
        # M-A2-08: nada de grafo ni de informe de una ejecución que para; tampoco se deja el de una anterior en el mismo destino.
        quitar(Path(out_graph).expanduser().resolve())
        if out_report:quitar(Path(out_report).expanduser().resolve())
        write_json({**report,"status":"FAILED","failure":failure,"graph_written":False},failed_path)
        raise SystemExit(failure)
    write_json({"nodes":nodes,"edges":edges_f},out_graph)
    if out_report:write_json(report,out_report)
    quitar(failed_path)
    print(f"[Módulo 3] OK v7.7.1 nodes={len(nodes)} edges={len(edges_f)} isolated={isolated} provincias_bad={len(province_bad)} provincias_sin_acreditar={len(province_unresolved)} municipios_bad={len(municipality_bad)} municipios_sin_acreditar={len(municipality_unresolved)} out={out_graph}")
if __name__=="__main__":main()
