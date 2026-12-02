# VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · T-652 (estudio, no es código de producción) · ANTERIOR: ninguna (fichero nuevo)
"""Comprobación exacta (CP-SAT) de la zona abierta de Madrid 2025 con dos restos (D-261).
Uso: python modelo.py RAIZ_REPO SEGUNDOS SALIDA.json"""
import sys, json, collections, time
sys.path.insert(0, sys.argv[1])
from ddd_core.m04_seed_engine_v7411 import load_geo
from ortools.sat.python import cp_model
R = sys.argv[1]; T = float(sys.argv[2]); OUT = sys.argv[3]
C = R + '/territorios/nac28/.cache/ddd/preparacion/nac28_2025/'
G = json.load(open(C + 'nac28_2025_m03_grafo.json'))
rep = json.load(open(C + 'nac28_2025_m05_informe.json'))
floor, cap = rep['population_floor'], rep['population_cap']
g = load_geo(C + 'nac28_2025_m04_semillas.geojson.zip')
g05 = load_geo(C + 'nac28_2025_m05_distritos_optimizados.geojson.zip')
sec_unit = dict(zip(g['CUSEC'].astype(str), g['ddd_unit_id'].astype(str)))
unit_d = dict(zip(g['ddd_unit_id'].astype(str), g['district_id'].astype(int)))
unit_d05 = dict(zip(g05['ddd_unit_id'].astype(str), g05['district_id'].astype(int)))
pop = collections.Counter()
for u, p in zip(g['ddd_unit_id'].astype(str), g['POP_2025']): pop[u] += int(p)
dclosed = {int(d): bool(x['ddd_closed_urban'].all()) for d, x in g.groupby('district_id')}
open_units = sorted(u for u in pop if not dclosed[unit_d[u]])
open_d = sorted({unit_d[u] for u in open_units})
K = len(open_d)
idx = {u: i for i, u in enumerate(open_units)}
E = set()
for e in G['edges']:
    a, b = sec_unit.get(str(e['u'])), sec_unit.get(str(e['v']))
    if a in idx and b in idx and a != b:
        E.add((min(idx[a], idx[b]), max(idx[a], idx[b])))
E = sorted(E); n = len(open_units)
print(f'unidades abiertas={n} distritos abiertos={K} aristas={len(E)} pob={sum(pop[u] for u in open_units)} suelo={floor:.0f} techo={cap:.0f}', flush=True)
m = cp_model.CpModel()
x = {(i, k): m.NewBoolVar(f'x{i}_{k}') for i in range(n) for k in range(K) if k <= i}
r = {(i, k): m.NewBoolVar(f'r{i}_{k}') for (i, k) in x}
for i in range(n): m.AddExactlyOne(x[i, k] for k in range(K) if (i, k) in x)
for k in range(K):
    xs = [(i, x[i, k]) for i in range(n) if (i, k) in x]
    s = sum(pop[open_units[i]] * v for i, v in xs)
    m.Add(s >= int(-(-floor // 1))); m.Add(s <= int(cap))
    m.AddExactlyOne(r[i, k] for i, _ in xs)
    for i, _ in xs: m.AddImplication(r[i, k], x[i, k])
    # Ruptura de simetría: la raíz es la unidad de menor índice del distrito.
    for i, v in xs:
        for j in range(k, i):
            if (j, k) in x: m.AddImplication(r[i, k], x[j, k].Not())
# Conexidad: flujo de una mercancía por distrito desde su raíz.
adj = collections.defaultdict(list)
for a, b in E: adj[a].append(b); adj[b].append(a)
for k in range(K):
    f = {}
    for a, b in E:
        for (p, q) in ((a, b), (b, a)):
            if (p, k) in x and (q, k) in x:
                f[p, q] = m.NewIntVar(0, n, '')
                m.Add(f[p, q] <= n * x[p, k]); m.Add(f[p, q] <= n * x[q, k])
    for i in range(n):
        if (i, k) not in x: continue
        inflow = sum(f[j, i] for j in adj[i] if (j, i) in f)
        outflow = sum(f[i, j] for j in adj[i] if (i, j) in f)
        sup = m.NewIntVar(0, n, '')
        m.Add(sup <= n * r[i, k])
        m.Add(inflow + sup - outflow == x[i, k])
# Pista: la solución de M05 (4 distritos fuera de límites), reetiquetada por raíz mínima.
d05 = collections.defaultdict(list)
for u in open_units: d05[unit_d05[u]].append(idx[u])
order = sorted(d05.values(), key=min)
if len(order) == K:
    for k, members in enumerate(order):
        for i in members:
            if (i, k) in x: m.AddHint(x[i, k], 1)
s = cp_model.CpSolver(); s.parameters.max_time_in_seconds = T; s.parameters.num_workers = 4
s.parameters.log_search_progress = False
t0 = time.time(); st = s.Solve(m); dt = time.time() - t0
name = s.StatusName(st)
print('estado', name, f'{dt:.0f}s', flush=True)
out = {'status': name, 'seconds': round(dt), 'open_units': n, 'open_districts': K, 'floor': floor, 'cap': cap}
if st in (cp_model.OPTIMAL, cp_model.FEASIBLE):
    sol = collections.defaultdict(list)
    for (i, k), v in x.items():
        if s.Value(v): sol[k].append(open_units[i])
    out['solution'] = {str(k): {'population': sum(pop[u] for u in us), 'units': sorted(us)} for k, us in sol.items()}
json.dump(out, open(OUT, 'w'), ensure_ascii=False, indent=1)
