# VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · T-652 (estudio, no es código de producción) · ANTERIOR: ninguna (fichero nuevo)
import sys, json, collections
sys.path.insert(0, sys.argv[1])
from ddd_core.m04_seed_engine_v7411 import load_geo
R=sys.argv[1]; C=R+'/territorios/nac28/.cache/ddd/preparacion/nac28_2025/'
G=json.load(open(C+'nac28_2025_m03_grafo.json')); rep=json.load(open(C+'nac28_2025_m05_informe.json'))
fl,cap=rep['population_floor'],rep['population_cap']
g=load_geo(C+'nac28_2025_m04_semillas.geojson.zip')
su=dict(zip(g['CUSEC'].astype(str),g['ddd_unit_id'].astype(str))); ud=dict(zip(g['ddd_unit_id'].astype(str),g['district_id'].astype(int)))
nm=dict(zip(g['ddd_unit_id'].astype(str),g['NMUN'].astype(str))) if 'NMUN' in g else {}
pop=collections.Counter()
for u,p in zip(g['ddd_unit_id'].astype(str),g['POP_2025']): pop[u]+=int(p)
dc={int(d):bool(x['ddd_closed_urban'].all()) for d,x in g.groupby('district_id')}
op={u for u in pop if not dc[ud[u]]}
adj=collections.defaultdict(set)
for e in G['edges']:
    a,b=su.get(str(e['u'])),su.get(str(e['v']))
    if a in op and b in op and a!=b: adj[a].add(b); adj[b].add(a)
def show(u): return f"{u}({nm.get(u,'')[:18]},{pop[u]})"
for u in ('28:28903:M','28:28045:M','28:28080:M'):
    print(show(u),'->',[show(v) for v in sorted(adj[u])])
# unidades cuya suma con cualquier vecino abierto supera el techo o sin vecinos que quepan, y unidades bajo suelo con 1 solo vecino abierto
for u in sorted(op):
    if pop[u]<fl:
        ok=[v for v in adj[u] if pop[u]+pop[v]<=cap]
        if len(adj[u])<=1 or len(ok)<=1: print('dependiente',show(u),'vecinos que caben:',[show(v) for v in ok])
