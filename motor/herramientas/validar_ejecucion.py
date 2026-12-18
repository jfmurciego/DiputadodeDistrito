#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
HERRAMIENTA: Validación de ejecución
VERSIÓN: 1.4.0
NOMBRE DE VERSIÓN: Universo y población contra el grafo y el contrato; falla cerrado
FECHA: 2026-12-18
QUÉ HACE: valida cardinalidad, unicidad, universo de secciones y población contra el grafo M03 y `validation.source_baseline`,
  identidad de la asignación M06 con la de M05, población, contigüidad, integridad provincial y disciplina de división municipal.
ESTADO: vigente — R015 de gobernanza.
CAMBIOS: 1.4.0 (auditoría 18-12, M-A4CERT-02 y -04): (1) cierra dos escapes demostrados: el universo de secciones del plan son los
  nodos del grafo M03 (ni una menos ni una más), la población de cada sección es la `pop` de su nodo y el total y el nº de secciones
  son `validation.source_baseline.{population_total,target_section_count}`; con `require_m06_assignment_identity_with_m05` y la salida
  M05 en disco, la asignación M06 es la de M05. (2) falla cerrado: una clave `require_*` o de `source_baseline` ausente del contrato
  es FAIL `CLAVE_CONTRATO_AUSENTE` (antes se omitía la comprobación); el `[OK]` lista las comprobaciones realmente ejecutadas y las
  no ejecutadas; `max_mixed_districts_per_split_municipality` se lee del contrato (1 si no lo declara, como M05) en vez de un 1 fijo.
  Ningún criterio cambia (suelo, techo, K, atomicidad, tolerancia, exenciones): solo se comprueba lo que el contrato ya declara.
MOTIVO: la auditoría demostró que un plan con una sección menos o con la población de una sección alterada pasaba el validador, y que
  un contrato sin `require_*` se validaba en silencio con menos reglas (y se imprimía «disciplina municipal PASS» sin ejecutarla).
ANTERIOR: archivo/legacy/herramientas/validar_ejecucion_v1.3.8_20261218.py
CAMBIO 1.3.8 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico (sin copia legacy: excepción D-295).
CAMBIO 1.3.7 (T-687, D-268): acepta las relajaciones de la escalera de Deslinde solo con el certificado que M04 deja
  junto a su salida (ddd_core.escalera_d268) y solo en sus municipios: ② sin techo en el distrito del municipio y sin
  R-MUN-MIN; ③ el municipio se puede partir (máx.); ④ dos distritos mixtos. Sin certificado, nada cambia (rojo); un
  certificado mal formado o ligado a otra salida M04 es un fallo. El informe lleva `escalera_d268` si lo hay.
ANTERIOR 1.3.6: archivo/legacy/herramientas/validar_ejecucion_v1.3.6_20261203.py
CAMBIO 1.3.6 (T-235, D-83): techo por distrito con ddd_core.population_cap_exemptions, recalculado sobre las secciones:
  solo el distrito de una partición exenta con K=1 queda sin techo; sin la clave nada cambia.
ANTERIOR 1.3.5: archivo/legacy/herramientas/validar_ejecucion_v1.3.5_20261112.py
CAMBIO 1.3.5 (T-24): districts_below_floor extrae la comprobación de suelo por distrito (sin cambiar el criterio) para probarla con exención y sin ella.
ANTERIOR 1.3.4: archivo/legacy/herramientas/validar_ejecucion_v1.3.4_20261102.py
CAMBIO 1.3.4 (T-13): si las secciones M06 no traen el campo municipal del contrato (Las Palmas: sin
DDD_MUNICIPALITY_PARTITION, run 41358199178), el municipio sale de CUMUN o de las 5 primeras cifras del CUSEC.
ANTERIOR 1.3.3: archivo/legacy/herramientas/validar_ejecucion_v1.3.3_20261102.py
CAMBIO 1.3.3 (T-13): el suelo por distrito aplica también las exenciones del contrato sobre las secciones
(municipio «35012» o «35012:35-C01» y partición), aunque el resumen M06 se generase sin reconocerlas.
ANTERIOR 1.3.2: archivo/legacy/herramientas/validar_ejecucion_v1.3.2_20261101.py
CAMBIO 1.3.2: el suelo por distrito sale de la columna population_floor del resumen M06 cuando existe (exenciones por partición o municipio).
CAMBIO 1.3.1 (R015): normaliza cabecera y predecesor legacy; no modifica algoritmo ni contrato funcional.
"""
from __future__ import annotations
import argparse,json,math,os,sys
from collections import defaultdict,deque
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
if str(ROOT / "motor") not in sys.path:sys.path.insert(0,str(ROOT / "motor"))
import geopandas as gpd
import pandas as pd
from ddd_core.config import load_params_yaml,module_cfg, hard_limits
from ddd_core.territorial_validation import strict_population_series, validate_geodataframe
from ddd_core.population_floor_exemptions import exempt_municipalities, municipalities_touch_exempt
from ddd_core.population_cap_exemptions import CapExemptionError, cap_exempt_partitions, district_cap
from ddd_core import escalera_d268

def read_geo(path:Path):
    return gpd.read_file(f"zip://{path}" if path.suffix==".zip" else path)

def components(nodes,adj):
    rem=set(nodes);n=0
    while rem:
        n+=1;q=deque([rem.pop()])
        while q:
            u=q.popleft()
            for v in adj.get(u,()):
                if v in rem:rem.remove(v);q.append(v)
    return n

CLAVE_AUSENTE='CLAVE_CONTRATO_AUSENTE'
CLAVE_INVALIDA='CLAVE_CONTRATO_INVALIDA'
# Las cinco que exige la puerta de admisión (ddd_core.territory_contract) en `validation`; el validador no se fía de que se haya pasado por ella.
REQUIRE_KEYS=('require_graph_contiguity','require_single_province_per_district','require_municipality_discipline','require_m06_population_conservation','require_m06_assignment_identity_with_m05')
BASELINE_KEYS=('population_total','target_section_count')

def contract_key_failures(val):
    """M-A4CERT-04: claves que el validador necesita del contrato y no están (o no valen): fallo cerrado, nunca se omite una comprobación en silencio."""
    out=[f'{CLAVE_AUSENTE}: validation.{k}' for k in REQUIRE_KEYS if val.get(k) is None]
    base=val.get('source_baseline')
    base=base if isinstance(base,dict) else {}
    for k in BASELINE_KEYS:
        v=base.get(k)
        if v is None or v=='':out.append(f'{CLAVE_AUSENTE}: validation.source_baseline.{k}');continue
        try:
            if isinstance(v,bool) or int(v)!=float(v) or int(v)<=0:raise ValueError
        except (TypeError,ValueError):out.append(f'{CLAVE_INVALIDA}: validation.source_baseline.{k}={v!r} (entero positivo)')
    return out

def max_mixed_base(val):
    """Máximo de distritos mixtos por municipio partido que declara el contrato; 1 si no lo declara (igual que M05 y la escalera D-268)."""
    return int(val.get('max_mixed_districts_per_split_municipality') or 1)

def graph_populations(graph):
    """sección -> `pop` del nodo del grafo M03 (None si el nodo no trae población)."""
    out={}
    for n in graph.get('nodes') or []:
        v=n.get('pop');out[str(n['id'])]=None if v is None else float(v)
    return out

def _ejemplos(items,limit=5):
    items=sorted(items);return ', '.join(map(str,items[:limit]))+(' …' if len(items)>limit else '')

def universe_failures(plan_ids,graph_ids):
    """M-A4CERT-02: el plan asigna exactamente las secciones del grafo M03: ni una menos ni una de más."""
    plan={str(x) for x in plan_ids};graph={str(x) for x in graph_ids};out=[]
    if graph-plan:out.append(f'secciones del grafo sin asignar en el plan={len(graph-plan)} ({_ejemplos(graph-plan)})')
    if plan-graph:out.append(f'secciones del plan ausentes del grafo={len(plan-graph)} ({_ejemplos(plan-graph)})')
    return out

def section_population_failures(plan_pop,graph_pop):
    """M-A4CERT-02: la población de cada sección del plan es la `pop` de su nodo del grafo M03 (las ausentes del grafo ya las da universe_failures)."""
    sin_pop=[s for s in plan_pop if s in graph_pop and graph_pop[s] is None];out=[]
    bad=[s for s,p in plan_pop.items() if graph_pop.get(s) is not None and not abs(float(p)-graph_pop[s])<=0.5]
    if sin_pop:out.append(f'nodos del grafo sin población={len(sin_pop)} ({_ejemplos(sin_pop)})')
    if bad:out.append(f'población de secciones no conservada frente al grafo={len(bad)} ({_ejemplos(bad)})')
    return out

def baseline_failures(total_population,n_sections,baseline):
    """M-A4CERT-02: el plan suma la población y el nº de secciones que declara `validation.source_baseline` del contrato."""
    out=[];pt=baseline.get('population_total');ts=baseline.get('target_section_count')
    if pt is not None and not abs(float(total_population)-float(pt))<=0.5:out.append(f'población total no conservada frente al contrato: plan={total_population:.0f}, source_baseline.population_total={float(pt):.0f}')
    if ts is not None and int(n_sections)!=int(ts):out.append(f'secciones del plan={int(n_sections)}, source_baseline.target_section_count={int(ts)}')
    return out

def assignment_identity_failures(m06,m05):
    """M-A4CERT-02: M06 no cambia la asignación sección -> distrito que le entrega M05."""
    out=[];a,b=set(m06),set(m05);cambian=[s for s in a&b if m06[s]!=m05[s]]
    if cambian:out.append(f'asignación M06 distinta de la de M05: {len(cambian)} secciones cambian de distrito ({_ejemplos(cambian)})')
    if b-a:out.append(f'secciones de M05 ausentes en M06={len(b-a)} ({_ejemplos(b-a)})')
    if a-b:out.append(f'secciones de M06 ausentes en M05={len(a-b)} ({_ejemplos(a-b)})')
    return out

def read_assignment(path,id_field,district_field):
    """Asignación sección -> distrito de una salida M05 (solo atributos, sin geometría)."""
    path=Path(path);df=gpd.read_file(f"zip://{path}" if path.suffix==".zip" else path,ignore_geometry=True)
    for c in (id_field,district_field):
        if c not in df.columns:raise ValueError(f'salida M05 sin la columna {c}')
    return {str(i):int(d) for i,d in zip(df[id_field].astype(str),pd.to_numeric(df[district_field],errors='raise'))}

def floor_exempt_districts(cfg,s6,val,sec,did):
    """Distritos exentos de suelo por el contrato, recalculados sobre las secciones (igual que M06)."""
    mun_field=s6.get('municipality_field',val.get('municipality_field','CUMUN'))
    id_field=s6.get('id_field','CUSEC')
    prov_field=s6.get('province_field',val.get('province_field','CPRO'))
    exempt_muns=exempt_municipalities(cfg)
    exempt_parts={str(x) for x in (val.get('population_floor_exempt_partitions') or [])}
    out=set()
    for district_id,g in sec.groupby(did):
        if mun_field in g.columns:muns=g[mun_field].astype(str)
        elif 'CUMUN' in g.columns:muns=g['CUMUN'].astype(str).str.zfill(5)
        elif id_field in g.columns:muns=g[id_field].astype(str).str[:5]
        else:muns=pd.Series(dtype=str)
        if exempt_muns and municipalities_touch_exempt(muns,exempt_muns):
            out.add(str(district_id))
        elif exempt_parts and prov_field in g.columns:
            parts=sorted({str(v).zfill(2) for v in g[prov_field].dropna()})
            if parts and parts[0] in exempt_parts:out.add(str(district_id))
    return out

def cap_exempt_districts(cfg,s6,val,sec,did):
    """Distritos sin techo por el contrato: todas sus secciones en una partición exenta (K=1), recalculado sobre las secciones."""
    exempt=cap_exempt_partitions(cfg)
    prov_field=s6.get('province_field',val.get('province_field','CPRO'))
    if not exempt or prov_field not in sec.columns:return set()
    return {str(d) for d,g in sec.groupby(did) if math.isinf(district_cap(0.0,g[prov_field].dropna().astype(str),exempt))}

def _district_municipalities(s6,val,g):
    mun_field=s6.get('municipality_field',val.get('municipality_field','CUMUN'))
    id_field=s6.get('id_field','CUSEC')
    if mun_field in g.columns:return g[mun_field].astype(str)
    if 'CUMUN' in g.columns:return g['CUMUN'].astype(str).str.zfill(5)
    if id_field in g.columns:return g[id_field].astype(str).str[:5]
    return pd.Series(dtype=str)

def ladder_cap_exempt_districts(relaj,s6,val,sec,did):
    """1.3.7 (T-687): distritos sin techo por el peldaño ② certificado (los que contienen su municipio)."""
    if not relaj.techo:return set()
    return {str(d) for d,g in sec.groupby(did) if relaj.distrito_sin_techo(_district_municipalities(s6,val,g))}

def districts_above_cap(summ,pop_col,cap,exempt_ids):
    """Distritos del resumen M06 sobre el techo, salvo los exentos del contrato."""
    pops=pd.to_numeric(summ[pop_col],errors='coerce')
    over=summ.loc[pops>cap,['district_id',pop_col]]
    if exempt_ids:over=over[~over['district_id'].astype(str).isin(exempt_ids)]
    return over.to_dict('records')

def districts_below_floor(summ,pop_col,floor,exempt_ids):
    """Distritos del resumen M06 bajo su suelo; los exentos (municipio o partición del contrato) tienen suelo 0."""
    pops=pd.to_numeric(summ[pop_col],errors='coerce')
    district_floor=pd.to_numeric(summ['population_floor'],errors='coerce').fillna(floor) if 'population_floor' in summ.columns else pd.Series(floor,index=summ.index)
    if exempt_ids:
        district_floor=district_floor.where(~summ['district_id'].astype(str).isin(exempt_ids),0.0)
    return summ.loc[pops<district_floor,['district_id',pop_col]].to_dict('records')

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--params',required=True);ap.add_argument('--run-id',default=os.getenv('DDD_RUN_ID'));a=ap.parse_args()
    if not a.run_id:raise SystemExit('Falta --run-id/DDD_RUN_ID')
    os.environ['DDD_RUN_ID']=a.run_id
    cfg=load_params_yaml(a.params)
    s6=module_cfg(cfg,'modulo_06_consolidar_distritos','step6_export_final')
    s3=module_cfg(cfg,'modulo_03_construir_grafo','step3_build_graph')
    paths={'secciones':Path(s6['out_geojson']),'distritos':Path(s6['out_district_geojson']),'resumen':Path(s6['out_summary_csv']),'grafo':Path(s3['out_graph_json'])}
    fails=[];report_path=ROOT/'ejecuciones'/a.run_id/'VALIDACION.json';report_path.parent.mkdir(parents=True,exist_ok=True)
    val=cfg.get('validation',{}) or {}
    ran=[];skipped={}  # comprobaciones realmente ejecutadas / no ejecutadas (con motivo): el [OK] solo cuenta las primeras
    fails+=contract_key_failures(val)
    if fails:  # M-A4CERT-04: sin las claves del contrato no hay veredicto honesto; nada se omite en silencio
        report_path.write_text(json.dumps({'run_id':a.run_id,'estado':'FAIL','failures':fails},ensure_ascii=False,indent=2),encoding='utf-8')
        print('\n'.join('[FAIL] '+x for x in fails));sys.exit(3)
    for k,p in paths.items():
        if not p.exists():fails.append(f'falta salida {k}: {p}')
    if fails:
        report_path.write_text(json.dumps({'estado':'FAIL','failures':fails},ensure_ascii=False,indent=2),encoding='utf-8')
        print('\n'.join('[FAIL] '+x for x in fails));sys.exit(2)

    sec=read_geo(paths['secciones']);dist=read_geo(paths['distritos']);summ=pd.read_csv(paths['resumen']);graph=json.loads(paths['grafo'].read_text(encoding='utf-8'))
    try:
        validate_geodataframe(sec,label='validación secciones M06')
        validate_geodataframe(dist,label='validación distritos M06')
    except ValueError as exc:
        fails.append(str(exc))
    expected=int(val.get('expected_districts',s6.get('expected_districts',67)))
    did=s6['district_field'];sid=s6['id_field'];pop=s6['pop_field']
    province_field=str(val.get('province_field','CPRO'))
    municipality_field=str(val.get('municipality_field','CUMUN'))

    if sec[did].isna().any():fails.append('district_id nulo')
    if sec[sid].isna().any():fails.append('identificador de sección nulo')
    if sec[sid].duplicated().any():fails.append('identificadores de sección duplicados')
    k=int(sec[did].nunique())
    if k!=expected:fails.append(f'distritos={k}, esperados={expected}')
    if len(dist)!=expected:fails.append(f'geometrías distritales={len(dist)}, esperadas={expected}')
    ran+=['K y geometrías distritales','unicidad y no nulos de sección y distrito']

    sec_pop_values=None
    try:
        sec_pop_values=strict_population_series(sec[pop],section_ids=sec[sid].astype(str),label='población validación',require_non_null=True)
        section_pop=float(sec_pop_values.sum())
    except ValueError as exc:
        fails.append(str(exc));section_pop=float('nan')
    pop_col='district_pop' if 'district_pop' in summ.columns else next((c for c in summ.columns if 'pop' in c.lower()),None)
    if pop_col:
        try:
            summary_values=strict_population_series(summ[pop_col],label='población resumen M06',require_non_null=True)
            summary_pop=float(summary_values.sum())
        except ValueError as exc:
            fails.append(str(exc));summary_pop=float('nan')
    else:summary_pop=0.0
    if not pop_col:fails.append('resumen sin columna de población')
    elif abs(section_pop-summary_pop)>0.5:fails.append(f'población no conservada: {section_pop} vs {summary_pop}')
    else:ran.append('población conservada entre secciones y resumen M06')

    # M-A4CERT-02: el plan contra el grafo M03 y contra el contrato (universo, población por sección, total y nº de secciones).
    gpop=graph_populations(graph)
    fails+=universe_failures(sec[sid].astype(str),gpop);ran.append('universo de secciones = nodos del grafo')
    if sec_pop_values is not None:
        fails+=section_population_failures(dict(zip(sec[sid].astype(str),sec_pop_values.astype(float))),gpop);ran.append('población por sección = grafo')
        fails+=baseline_failures(section_pop,sec[sid].nunique(),val['source_baseline']);ran+=['población total = contrato','nº de secciones = contrato']
    if not bool(val['require_m06_assignment_identity_with_m05']):skipped['identidad de la asignación M05→M06']='no exigida por el contrato (require_m06_assignment_identity_with_m05=false)'
    else:
        m5out=((cfg.get('modulos') or {}).get('modulo_05_optimizar_distritos') or {}).get('out_geojson')
        if not m5out or not Path(m5out).exists():skipped['identidad de la asignación M05→M06']='sin salida M05 en disco'
        else:
            try:
                fails+=assignment_identity_failures(dict(zip(sec[sid].astype(str),sec[did].astype(int))),read_assignment(m5out,sid,did));ran.append('identidad de la asignación M05→M06')
            except Exception as exc:fails.append(f'asignación M05 ilegible: {exc}')

    adj=defaultdict(set)
    for e in graph['edges']:
        u=str(e['u']);v=str(e['v']);adj[u].add(v);adj[v].add(u)
    disconnected=[]
    for district_id,g in sec.groupby(did):
        n=components(set(g[sid].astype(str)),adj)
        if n!=1:disconnected.append({'district_id':str(district_id),'components':n})
    if disconnected:fails.append(f'distritos desconectados en grafo={len(disconnected)}')
    ran.append('contigüidad (grafo M03)')

    target,floor,cap,_=hard_limits(cfg,k=expected,total_pop=section_pop)
    pops=pd.to_numeric(summ[pop_col],errors='coerce') if pop_col else pd.Series(dtype=float)
    exempt_ids=floor_exempt_districts(cfg,s6,val,sec,did)
    below=districts_below_floor(summ,pop_col,floor,exempt_ids) if pop_col else []
    try:cap_exempt_ids=cap_exempt_districts(cfg,s6,val,sec,did)
    except CapExemptionError as exc:fails.append(str(exc));cap_exempt_ids=set()
    try:relaj=escalera_d268.cargar(cfg)
    except escalera_d268.EscaleraError as exc:fails.append(f'escalera D-268: {exc}');relaj=escalera_d268.VACIA
    ladder_cap_ids=ladder_cap_exempt_districts(relaj,s6,val,sec,did)
    cap_exempt_ids=cap_exempt_ids|ladder_cap_ids
    above=districts_above_cap(summ,pop_col,cap,cap_exempt_ids) if pop_col else []
    if below:fails.append(f'distritos bajo límite poblacional={len(below)}')
    if above:fails.append(f'distritos sobre límite poblacional={len(above)}')
    ran.append('suelo y techo por distrito')

    # R012: provincia como frontera dura.
    province_crossings=[];province_counts={}
    if not bool(val['require_single_province_per_district']):skipped['provincia única por distrito']='no exigida por el contrato (require_single_province_per_district=false)'
    else:
        if province_field not in sec.columns:
            fails.append(f'falta campo provincial {province_field}')
        else:
            ran.append('provincia única por distrito')
            for district_id,g in sec.groupby(did):
                provs=sorted({str(x) for x in g[province_field].dropna().astype(str)})
                if len(provs)!=1:province_crossings.append({'district_id':str(district_id),'provinces':provs})
            if province_crossings:fails.append(f'distritos interprovinciales={len(province_crossings)}')
            clean=sec.groupby(did)[province_field].agg(lambda s: sorted({str(x) for x in s.dropna().astype(str)}))
            for prov in sorted({str(x) for x in sec[province_field].dropna().astype(str)}):
                province_counts[prov]=sum(1 for xs in clean if xs==[prov])
            expected_pc={str(k):int(v) for k,v in (val.get('province_districts') or {}).items()}
            for prov,exp in expected_pc.items():
                got=int(province_counts.get(prov,0))
                if got!=exp:fails.append(f'provincia {prov}: distritos={got}, esperados={exp}')

    # R012: disciplina municipal. Un municipio pequeño no se trocea; uno grande
    # puede ocupar como máximo ceil(P/target) distritos y solo uno de ellos puede
    # ser mixto con otros municipios.
    municipality_violations=[]
    municipality_discipline_field=municipality_field
    partitioning=cfg.get('partitioning') or {}
    if bool(partitioning.get('enabled')) and str(partitioning.get('strategy') or '')=='connected_internal_units':
        municipality_discipline_field=str(partitioning.get('partition_unit_field') or municipality_field)
    base_mixed=max_mixed_base(val)
    if not bool(val['require_municipality_discipline']):skipped['disciplina municipal']='no exigida por el contrato (require_municipality_discipline=false)'
    else:
        if municipality_discipline_field not in sec.columns:
            fails.append(f'falta campo de disciplina municipal {municipality_discipline_field}')
        else:
            ran.append(f'disciplina municipal (máx. {base_mixed} distrito(s) mixto(s) por municipio partido)')
            work=sec[[did,municipality_discipline_field,pop]].copy()
            work[municipality_discipline_field]=work[municipality_discipline_field].astype(str)
            work[did]=work[did].astype(str)
            try:
                work[pop]=strict_population_series(work[pop],section_ids=work[municipality_discipline_field],label='población disciplina municipal',require_non_null=True)
            except ValueError as exc:
                fails.append(str(exc));work[pop]=pd.Series([pd.NA]*len(work),index=work.index,dtype='Int64')
            municipality_pop=work.groupby(municipality_discipline_field)[pop].sum().to_dict()
            district_municipalities=work.groupby(did)[municipality_discipline_field].agg(lambda s:set(s)).to_dict()
            for mun,g in work.groupby(municipality_discipline_field):
                p=float(municipality_pop[mun]);dids=sorted(set(g[did]))
                min_allowed=max(1,int(math.ceil(p/cap))) if p>0 else 1
                max_allowed=max(1,int(math.ceil(p/target))) if p>0 else 1
                mixed=[d for d in dids if len(district_municipalities.get(d,set()))>1]
                reasons=[]
                max_mixed=relaj.max_mixtos(mun,base_mixed)
                if len(dids)<min_allowed and not relaj.sin_minimo(mun):reasons.append(f'min={min_allowed}')
                if len(dids)>max_allowed and not relaj.sin_maximo(mun):reasons.append(f'max={max_allowed}')
                if len(dids)>1 and len(mixed)>max_mixed:reasons.append(f'mixtos={len(mixed)}>{max_mixed}')
                if reasons:
                    municipality_violations.append({'municipality_id':mun,'population':p,'districts':dids,'mixed_districts':mixed,'allowed_min':min_allowed,'allowed_max':max_allowed,'reasons':reasons})
            if municipality_violations:fails.append(f'municipios con fragmentación inválida={len(municipality_violations)}')

    report={
        'run_id':a.run_id,'estado':'PASS' if not fails else 'FAIL','expected_districts':expected,'districts_found':k,
        'sections':len(sec),'total_population':section_pop,'target_population':target,'population_floor':floor,'population_cap':cap,
        'below_floor':below,'above_cap':above,**({'cap_exempt_districts':sorted(cap_exempt_ids)} if cap_exempt_ids else {}),'graph_disconnected':disconnected,
        'province_crossings':province_crossings,'province_district_counts':province_counts,
        'municipality_discipline_field':municipality_discipline_field,
        'municipality_discipline_strategy':str(partitioning.get('strategy') or 'municipality'),
        'municipality_violations':municipality_violations,'max_mixed_districts_per_split_municipality':base_mixed,
        'comprobaciones':{'ejecutadas':ran,'no_ejecutadas':skipped},'failures':fails,
        **({'escalera_d268':{**relaj.resumen(),'districts_without_cap':sorted(ladder_cap_ids)}} if not relaj.vacia else {})
    }
    report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    if fails:
        print('\n'.join('[FAIL] '+x for x in fails));sys.exit(3)
    print(f"[OK] {k} distritos; comprobaciones ejecutadas: {'; '.join(ran)}; no ejecutadas: {'; '.join(f'{n} ({m})' for n,m in skipped.items()) or 'ninguna'}; población en [{floor:.1f}, {cap:.1f}]")
if __name__=='__main__':main()
