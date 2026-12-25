#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
Módulo 05 — Optimizar distritos
VERSIÓN: 7.4.8
NOMBRE DE VERSIÓN: Refinamiento canónico con baseline poblacional imperfecto · escalera D-268 con certificado · exentos equilibrados entre sí
FECHA: 2026-12-21
FUNCIÓN: optimizar población sin cruzar provincias ni romper las unidades municipales/urbanas construidas por M04.
ENTRADAS: grafo M03 y solución M04 v7.3.1 con ddd_unit_id y ddd_closed_urban.
SALIDAS: asignación optimizada y reporte.
REGLAS DURAS: provincia única por distrito; movimientos de unidad completa; distritos urbanos cerrados no reciben ni ceden unidades; contigüidad estricta; suelo/techo poblacional.
OBJETIVO CANÓNICO: primero eliminar violaciones duras; después minimizar distritos NO exentos fuera de ±12% (desde 7.4.7 los de una
partición exenta de suelo con K>1 no cuentan aquí); después máximo desvío y error cuadrático de todos, exentos incluidos (frente a la
media de su partición).
ESTADO: candidato R016 — pendiente de ejecución territorial GitHub.
CAMBIOS: continúa la búsqueda después de la primera solución con fuera_12=0; conserva como ámbito las provincias que eran problemáticas al inicio y registra primera factibilidad frente al óptimo final encontrado.
MOTIVO: el código v7.3.x interrumpía el recocido al primer fuera_12=0 aunque el objetivo canónico todavía ordena minimizar máximo desvío y error cuadrático.
ANTERIOR: legacy/ddd_core/m05_opt_engine_v7.4.7_20261204.py
CAMBIO 7.4.8 (retirada de P38 y P39): la medición con el parche apagado (P00 «Solo el mapa», huella frente al control de cada
territorio) dio el mismo mapa en los 52 nac y en 13-15 aut. P38: un distrito ya fuera de límites deja de admitir movimientos que
reduzcan su violación (como en 7.4.3: solo se acepta quedar dentro). P39: voraz y recocido ya no aplican la disciplina municipal
movimiento a movimiento (la regla sigue en el validador). Ver documentacion/diagnostico/RESULTADOS_MEDICION_PARCHES.md.
ANTERIOR 7.4.7: legacy/ddd_core/m05_opt_engine_v7.4.6_20261204.py
CAMBIO 7.4.7 (T-710): los distritos de una partición exenta de suelo (validation.population_floor_exempt_partitions)
también se equilibran, entre sí: su objetivo es la media de su partición (población de la partición / distritos de
la partición; solo si la partición tiene más de un distrito). Fuera de tolerancia cuenta solo los distritos NO exentos (la
regla dura va primero); los exentos entran en el equilibrio: máximo desvío y error cuadrático frente a ese objetivo
local (con la misma tolerancia relativa solo se decide si su partición entra en el ámbito del recocido). Antes se medían frente al objetivo general: el recuento «fuera de tolerancia» premiaba dejar
un distrito cerca de la media general y el otro muy bajo (Las Palmas, 35-G01: 0,953 y 0,471). Sin particiones exentas
de suelo, el objetivo local es el general y nada cambia. La exención municipal (Beniel) no cambia. El informe añade
floor_exempt_partition_balance con el objetivo local y el desvío declarado de cada partición exenta.
MOTIVO 7.4.7: decisión del propietario («los distritos exentos también se equilibran entre sí»).
ANTERIOR 7.4.6: legacy/ddd_core/m05_opt_engine_v7.4.5_20261203.py
CAMBIO 7.4.6 (T-687, D-268): relajaciones de la escalera de Deslinde solo con el certificado que M04 deja junto a su
salida (ddd_core.escalera_d268) y solo en sus municipios: ② el distrito que contiene el municipio no tiene techo;
④ el municipio admite dos distritos mixtos en la disciplina municipal. Sin certificado nada cambia.
ANTERIOR 7.4.5: legacy/ddd_core/m05_opt_engine_v7.4.4_20261112.py
CAMBIO 7.4.5 (T-235, D-83): techo por distrito con ddd_core.population_cap_exemptions (la misma regla que M04, M06,
el validador y motor2). Sin validation.population_cap_exempt_partitions el techo es el general y nada cambia; el
distrito de una partición exenta con K=1 no cuenta como violación de techo («cap_exempt» en su estado).
ANTERIOR 7.4.4: legacy/ddd_core/m05_opt_engine_v7.4.3_20261108.py
CAMBIO 7.4.4 (T-115): voraz y recocido aceptan el movimiento que reduce la violación dura de un distrito que ya
está fuera de [suelo, techo] (antes se exigía que donante y receptor quedaran dentro en un solo paso, y un distrito
sobre el techo no podía ceder unidades). Un distrito dentro de límites sigue sin poder salir de ellos.
MOTIVO 7.4.4: congreso350_madrid K=37, run 42522378370: el distrito 33 (Móstoles + Boadilla del Monte + Villaviciosa
de Odón, 303.941 hab.) quedó bloqueado sobre el techo 213.586 aunque existe solución factible (Móstoles solo).
ANTERIOR 7.4.3: legacy/ddd_core/m05_opt_engine_v7.4.2_20261108.py
CAMBIO 7.4.3 (T-107): con require_municipality_discipline, voraz y recocido rechazan el movimiento que aumenta los
municipios partidos con más de max_mixed_districts_per_split_municipality distritos mixtos (R012 de validar_ejecucion),
como ya hacen GerryChain y la reparación privada.
MOTIVO 7.4.3: Castilla y León, run 42497104110 (Canónico): M05 llevó la unidad :F de Ávila (05019) a un distrito
rural; Ávila quedó en 3 distritos con 2 mixtos y la 04 falló en la validación.
ANTERIOR 7.4.2: legacy/ddd_core/m05_opt_engine_v7.4.1_pre_exencion_municipal.py
CAMBIO 7.4.2: suelo 0 para el distrito que contiene un municipio de population_floor_exempt_municipalities.
"""
from __future__ import annotations

import argparse
import collections
import io
import json
import math
import random
import sys
import zipfile
from pathlib import Path

import geopandas as gpd
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ddd_core.config import load_params_yaml, module_cfg, require, hard_limits
from ddd_core.population_floor_exemptions import exempt_municipalities, units_touch_exempt
from ddd_core.population_cap_exemptions import CapExemptionError, cap_exempt_partitions, district_cap
from ddd_core import escalera_d268


def load_geo(path):
    p = Path(path)
    if p.suffix.lower() == ".zip":
        with zipfile.ZipFile(p) as z:
            m = next(
                n
                for n in z.namelist()
                if n.lower().endswith((".geojson", ".json")) and not n.endswith("/")
            )
            return gpd.read_file(io.BytesIO(z.read(m)))
    return gpd.read_file(p)


def write_geo(gdf, path):
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.parent / (out.stem.replace(".geojson", "") + ".geojson")
    gdf.to_file(tmp, driver="GeoJSON")
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.write(tmp, arcname=tmp.name)
    tmp.unlink(missing_ok=True)


def connected(nodes, adj):
    nodes = set(nodes)
    if not nodes:
        return False
    seen = {next(iter(nodes))}
    q = collections.deque(seen)
    while q:
        u = q.popleft()
        for v in adj.get(u, set()):
            if v in nodes and v not in seen:
                seen.add(v)
                q.append(v)
    return len(seen) == len(nodes)


def bounds_move_ok(old, new, floor, cap):
    """7.4.4: un distrito dentro de [suelo, techo] no puede salir; uno que ya está fuera solo admite
    movimientos que reduzcan estrictamente su violación (en 7.4.3 un distrito sobre el techo no podía ceder)."""
    viol_new = max(0.0, floor - new, new - cap)
    return viol_new == 0  # 7.4.8: P38 retirado (neutro en la medición)


def municipality_discipline_field(cfg, s5, columns, id_field):
    """Campo municipal de R012 igual que validar_ejecucion; None si no se exige disciplina."""
    val = cfg.get("validation", {}) or {}
    if not bool(val.get("require_municipality_discipline", False)):
        return None
    field = str(val.get("municipality_field") or s5.get("municipality_field") or "CUMUN")
    partitioning = cfg.get("partitioning") or {}
    if bool(partitioning.get("enabled")) and str(partitioning.get("strategy") or "") == "connected_internal_units":
        field = str(partitioning.get("partition_unit_field") or field)
    return field if field in columns else id_field


class MunicipalDiscipline:
    """Cuenta municipios partidos con más de max_mixed distritos mixtos (R012) y evalúa movimientos de unidad."""

    def __init__(self, unit_muns, unit_dist, max_mixed=1, max_mixed_by_mun=None):
        self.unit_muns = unit_muns
        self.max_mixed = int(max_mixed)
        self.max_by_mun = dict(max_mixed_by_mun or {})  # 7.4.6: peldaño ④ certificado
        self.d_mun = collections.defaultdict(collections.Counter)
        for u, d in unit_dist.items():
            self.d_mun[d].update(unit_muns[u])
        self.mun_d = collections.defaultdict(collections.Counter)
        for d, c in self.d_mun.items():
            for m, n in c.items():
                self.mun_d[m][d] += n

    def _bad(self, muns, d_mun, mun_d):
        bad = 0
        for m in muns:
            ds = [d for d, n in mun_d[m].items() if n > 0]
            lim = self.max_by_mun.get(m, self.max_mixed)
            if len(ds) > 1 and sum(1 for d in ds if sum(1 for x in d_mun[d].values() if x > 0) > 1) > lim:
                bad += 1
        return bad

    def worsens(self, u, d0, d1):
        affected = set(self.d_mun[d0]) | set(self.d_mun[d1])
        before = self._bad(affected, self.d_mun, self.mun_d)
        self.apply(u, d0, d1)
        after = self._bad(affected, self.d_mun, self.mun_d)
        self.apply(u, d1, d0)
        return after > before

    def apply(self, u, d0, d1):
        for m, n in self.unit_muns[u].items():
            self.d_mun[d0][m] -= n
            if self.d_mun[d0][m] <= 0:
                del self.d_mun[d0][m]
            self.d_mun[d1][m] += n
            self.mun_d[m][d0] -= n
            if self.mun_d[m][d0] <= 0:
                del self.mun_d[m][d0]
            self.mun_d[m][d1] += n

    def violations(self):
        return self._bad(set(self.mun_d), self.d_mun, self.mun_d)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--params", required=True)
    a = ap.parse_args()

    cfg = load_params_yaml(a.params)
    s5 = module_cfg(cfg, "modulo_05_optimizar_distritos", "step5_optimize_swaps")
    val = cfg.get("validation", {}) or {}

    ing = require(s5.get("in_graph_json"), "Falta M05 grafo")
    ingeo = require(s5.get("in_geojson"), "Falta M05 geojson")
    idf = require(s5.get("id_field"), "Falta id")
    popf = require(s5.get("pop_field"), "Falta población")
    did = s5.get("district_field", "district_id")
    provf = s5.get("province_field", "CPRO")
    out = require(s5.get("out_geojson"), "Falta salida")
    report_path = s5.get("out_report", "")

    greedy_moves_limit = int(s5.get("greedy_moves_limit", 1000))
    anneal_iters = int(s5.get("anneal_iters", s5.get("iters", 20000)))
    seed = int(s5.get("seed", 12345))
    anneal_seed_offset = int(s5.get("anneal_seed_offset", 0))
    outside_penalty = float(s5.get("anneal_outside_penalty", 0.01))
    maxdev_weight = float(s5.get("anneal_maxdev_weight", 0.05))
    churn_weight = float(s5.get("anneal_churn_weight", 0.0016))
    temp_start = float(s5.get("anneal_temp_start", 0.02))
    temp_end = float(s5.get("anneal_temp_end", 0.0005))
    if anneal_iters < 0 or greedy_moves_limit < 0:
        raise SystemExit("M05: iteraciones/límite de movimientos no pueden ser negativos")
    if temp_start <= 0 or temp_end <= 0:
        raise SystemExit("M05: temperaturas de recocido deben ser positivas")

    G = json.loads(Path(ing).read_text(encoding="utf-8"))
    pop = {str(n["id"]): int(n.get("pop", 0)) for n in G["nodes"]}
    adj = {n: set() for n in pop}
    for e in G["edges"]:
        u, v = str(e["u"]), str(e["v"])
        if u in adj and v in adj:
            adj[u].add(v)
            adj[v].add(u)

    g = load_geo(ingeo)
    g[idf] = g[idf].astype(str)
    for c in (did, provf, "ddd_unit_id", "ddd_closed_urban"):
        if c not in g.columns:
            raise SystemExit(f"M05 requiere {c}; ejecutar M04 v7.3.0")
    g[provf] = g[provf].astype(str).str.zfill(2)
    g[did] = pd.to_numeric(g[did], errors="raise").astype(int)
    g["ddd_unit_id"] = g["ddd_unit_id"].astype(str)

    section_to_unit = dict(zip(g[idf], g["ddd_unit_id"]))
    unit_nodes = {u: set(x[idf].astype(str)) for u, x in g.groupby("ddd_unit_id")}
    unit_pop = {u: sum(pop.get(n, 0) for n in ns) for u, ns in unit_nodes.items()}
    unit_prov = {
        u: str(x[provf].iloc[0]).zfill(2) for u, x in g.groupby("ddd_unit_id")
    }
    unit_dist = {u: int(x[did].iloc[0]) for u, x in g.groupby("ddd_unit_id")}
    if any(x[did].nunique() != 1 for _, x in g.groupby("ddd_unit_id")):
        raise SystemExit("M05: una unidad territorial llega partida entre distritos")
    try:
        relaj = escalera_d268.cargar(cfg)
    except escalera_d268.EscaleraError as exc:
        raise SystemExit(f"M05: escalera D-268: {exc}") from exc
    mun_field = None  # 7.4.8: P39 retirado (neutro en la medición); la disciplina municipal la exige el validador
    discipline = None
    if mun_field is not None:
        mun_values = g[mun_field].astype(str) if mun_field != idf else g[idf].astype(str).str[:5]
        unit_muns = {u: collections.Counter(mun_values[x.index]) for u, x in g.groupby("ddd_unit_id")}
        base_mixed = int(val.get("max_mixed_districts_per_split_municipality", 1) or 1)
        discipline = MunicipalDiscipline(
            unit_muns, unit_dist, base_mixed,
            {m: relaj.max_mixtos(m, base_mixed) for m in set(mun_values) if relaj.max_mixtos(m, base_mixed) != base_mixed}
        )
    ladder_units = set()
    if relaj.techo:  # 7.4.6: peldaño ② certificado: la unidad del municipio deja su distrito sin techo
        munf_cap = str(s5.get("municipality_field") or val.get("municipality_field") or "CUMUN")
        cap_muns = g[munf_cap].astype(str) if munf_cap in g.columns else g[idf].astype(str).str[:5]
        ladder_units = {u for u, x in g.groupby("ddd_unit_id") if relaj.distrito_sin_techo(cap_muns[x.index])}
    discipline_start = discipline.violations() if discipline else None
    discipline_rejected = 0

    K = int(g[did].nunique())
    total = sum(pop.values())
    target, floor, cap, tol = hard_limits(cfg, k=K, total_pop=total)
    floor_exempt = {str(x) for x in ((cfg.get("validation") or {}).get("population_floor_exempt_partitions") or [])}
    try:
        cap_exempt = cap_exempt_partitions(cfg)
    except CapExemptionError as exc:
        raise SystemExit(f"M05: {exc}") from exc

    d_units = {d: set() for d in sorted(g[did].unique())}
    d_nodes = {d: set() for d in d_units}
    d_pop = {d: 0 for d in d_units}
    d_prov = {}
    d_closed = {}
    for u, d in unit_dist.items():
        d_units[d].add(u)
        d_nodes[d] |= unit_nodes[u]
        d_pop[d] += unit_pop[u]
        d_prov.setdefault(d, unit_prov[u])
    for d, x in g.groupby(did):
        ps = set(x[provf].astype(str).str.zfill(2))
        if len(ps) != 1:
            raise SystemExit(f"M05 entrada inválida: distrito {d} cruza provincias {sorted(ps)}")
        d_closed[int(d)] = bool(x["ddd_closed_urban"].all())

    # T-710: objetivo local de los distritos de una partición exenta de suelo (la media de su partición). El resto
    # conserva el objetivo general. El número de distritos por partición no cambia en M05 (no cruza particiones).
    exempt_part_pop = collections.Counter()
    exempt_part_k = collections.Counter()
    for d in d_pop:
        if str(d_prov.get(d, "")) in floor_exempt:
            exempt_part_pop[str(d_prov[d])] += d_pop[d]
            exempt_part_k[str(d_prov[d])] += 1
    # Con K=1 no hay nada que equilibrar entre sí: conserva el objetivo general (también el ámbito del recocido).
    exempt_part_target = {q: exempt_part_pop[q] / exempt_part_k[q] for q in exempt_part_k if exempt_part_k[q] > 1}
    d_target = {d: exempt_part_target.get(str(d_prov.get(d, "")), target) for d in d_pop}
    d_tol = {d: (tol * d_target[d] / target if d_target[d] != target else tol) for d in d_pop}

    def rel_dev(d, p):
        return abs(p - d_target[d]) / d_target[d]

    # Regla del objetivo (Planificador, T-710): el primer nivel cuenta solo los distritos NO exentos fuera de
    # tolerancia (la regla dura); los de una partición exenta con objetivo local entran solo en el equilibrio
    # (máximo desvío y error cuadrático, frente a la media de su partición).
    local_exempt = {d for d in d_pop if str(d_prov.get(d, "")) in exempt_part_target}

    def counts_outside(d, p):
        return d not in local_exempt and is_outside(d, p)

    def is_outside(d, p):
        return abs(p - d_target[d]) > d_tol[d]

    # Adyacencia entre unidades, derivada exclusivamente del grafo M03.
    uadj = {u: set() for u in unit_nodes}
    for n in pop:
        u = section_to_unit.get(n)
        if u is None:
            continue
        for nb in adj.get(n, set()):
            v = section_to_unit.get(nb)
            if v is not None and v != u:
                uadj[u].add(v)
    uadj_list = {u: sorted(vs) for u, vs in uadj.items()}

    exempt_muns = exempt_municipalities(cfg)

    def district_floor(d):
        if str(d_prov.get(d, "")) in floor_exempt or units_touch_exempt(d_units.get(d, ()), exempt_muns):
            return 0.0
        return floor

    def district_ceiling(d):
        if ladder_units and ladder_units & d_units.get(d, set()):
            return math.inf
        return district_cap(cap, [d_prov.get(d, "")], cap_exempt)

    def bounds_ok(d, old, new):
        return bounds_move_ok(old, new, district_floor(d), district_ceiling(d))

    def obj(values):
        items = list(values.items())
        hard = sum(p < district_floor(d) or p > district_ceiling(d) for d, p in items)
        hard_mag = sum(max(0, district_floor(d) - p, p - district_ceiling(d)) for d, p in items)
        outside = sum(counts_outside(d, p) for d, p in items)
        maxdev = max(rel_dev(d, p) for d, p in items)
        sq = sum(rel_dev(d, p) ** 2 for d, p in items)
        return (
            hard,
            round(hard_mag / target, 12),
            outside,
            round(maxdev, 12),
            round(sq, 12),
        )

    def unique_candidates():
        result = set()
        for u, d0 in unit_dist.items():
            if d_closed[d0]:
                continue
            for v in uadj[u]:
                d1 = unit_dist[v]
                if d1 == d0 or d_closed[d1] or d_prov[d1] != unit_prov[u]:
                    continue
                result.add((u, d0, d1))
        return sorted(result, key=lambda x: (str(x[0]), x[1], x[2]))

    baseline_unit_dist = dict(unit_dist)
    start = obj(d_pop)
    initial_candidate_relations = len(unique_candidates())
    # Ámbito de búsqueda, no objetivo: con is_outside (exentos incluidos, frente a su media local) entran en el ámbito
    # del recocido las particiones exentas desequilibradas aunque no cuenten en el primer nivel del objetivo.
    initial_outlier_provinces = sorted(
        {d_prov[d] for d, p in d_pop.items() if is_outside(d, p)}
    )

    # Fase A: mejor movimiento individual, determinista y estrictamente monótono.
    greedy_accepted = 0
    for _ in range(greedy_moves_limit):
        cur = obj(d_pop)
        best = None
        for u, d0, d1 in unique_candidates():
            if len(d_units[d0]) <= 1:
                continue
            new0 = d_pop[d0] - unit_pop[u]
            new1 = d_pop[d1] + unit_pop[u]
            if not bounds_ok(d0, d_pop[d0], new0) or not bounds_ok(d1, d_pop[d1], new1):
                continue
            remaining = d_nodes[d0] - unit_nodes[u]
            newrecv = d_nodes[d1] | unit_nodes[u]
            if not connected(remaining, adj) or not connected(newrecv, adj):
                continue
            trial = dict(d_pop)
            trial[d0] = new0
            trial[d1] = new1
            trial_obj = obj(trial)
            if trial_obj >= cur:
                continue
            if discipline is not None and discipline.worsens(u, d0, d1):
                discipline_rejected += 1
                continue
            candidate = (trial_obj, str(u), d0, d1, u, remaining, newrecv, trial)
            if best is None or candidate[:4] < best[:4]:
                best = candidate
        if best is None:
            break
        _, _, d0, d1, u, remaining, newrecv, trial = best
        if discipline is not None:
            discipline.apply(u, d0, d1)
        d_units[d0].remove(u)
        d_units[d1].add(u)
        d_nodes[d0] = remaining
        d_nodes[d1] = newrecv
        d_pop = trial
        unit_dist[u] = d1
        greedy_accepted += 1

    greedy_final = obj(d_pop)

    # Fase B: escape determinista del mínimo local y refinamiento posterior.
    # Se limita a las provincias que eran problemáticas al inicio de M05.
    # Aunque greedy alcance ±12 %, esas provincias siguen activas para poder
    # mejorar max_rel_dev y error cuadrático según el objetivo canónico.
    active_provinces = list(initial_outlier_provinces)
    active_province_set = set(active_provinces)
    active_districts = sorted(d for d in d_pop if d_prov[d] in active_province_set)
    active_units = sorted(u for u in unit_nodes if unit_prov[u] in active_province_set)

    best_obj = obj(d_pop)
    best_unit_dist = dict(unit_dist)
    best_d_units = {d: set(us) for d, us in d_units.items()}
    best_d_nodes = {d: set(ns) for d, ns in d_nodes.items()}
    best_d_pop = dict(d_pop)

    def changed_active_count(assignments):
        return sum(assignments[u] != baseline_unit_dist[u] for u in active_units)

    def search_energy(values, changed_count):
        if not active_districts:
            return 0.0
        outside = sum(counts_outside(d, values[d]) for d in active_districts)
        maxdev = max(rel_dev(d, values[d]) for d in active_districts)
        sq = sum(rel_dev(d, values[d]) ** 2 for d in active_districts)
        return (
            sq
            + outside_penalty * outside
            + maxdev_weight * maxdev
            + churn_weight * changed_count
        )

    anneal_accepted = 0
    anneal_iterations_executed = 0
    anneal_start_obj = obj(d_pop)
    anneal_start_energy = None
    anneal_best_energy = None
    first_feasible_iteration = 0 if best_obj[0] == 0 and best_obj[2] == 0 else None
    objective_first_feasible = list(best_obj) if first_feasible_iteration == 0 else None

    if active_units and anneal_iters > 0:
        rng = random.Random(seed + anneal_seed_offset)
        changed_count = changed_active_count(unit_dist)
        energy = search_energy(d_pop, changed_count)
        anneal_start_energy = energy
        anneal_best_energy = energy

        for i in range(anneal_iters):
            anneal_iterations_executed = i + 1
            u = rng.choice(active_units)
            d0 = unit_dist[u]
            if d_closed[d0] or len(d_units[d0]) <= 1:
                continue
            neigh_units = uadj_list.get(u, [])
            if not neigh_units:
                continue
            v = rng.choice(neigh_units)
            d1 = unit_dist[v]
            if (
                d1 == d0
                or d_closed[d1]
                or d_prov[d1] != unit_prov[u]
                or d_prov[d0] not in active_province_set
            ):
                continue

            new0 = d_pop[d0] - unit_pop[u]
            new1 = d_pop[d1] + unit_pop[u]
            if not bounds_ok(d0, d_pop[d0], new0) or not bounds_ok(d1, d_pop[d1], new1):
                continue

            remaining = d_nodes[d0] - unit_nodes[u]
            newrecv = d_nodes[d1] | unit_nodes[u]
            if not connected(remaining, adj) or not connected(newrecv, adj):
                continue
            if discipline is not None and discipline.worsens(u, d0, d1):
                discipline_rejected += 1
                continue

            trial = dict(d_pop)
            trial[d0] = new0
            trial[d1] = new1
            was_changed = unit_dist[u] != baseline_unit_dist[u]
            will_be_changed = d1 != baseline_unit_dist[u]
            trial_changed_count = changed_count - int(was_changed) + int(will_be_changed)
            trial_energy = search_energy(trial, trial_changed_count)
            delta = trial_energy - energy
            frac = i / max(1, anneal_iters - 1)
            temp = temp_start * ((temp_end / temp_start) ** frac)
            accept = delta <= 0 or rng.random() < math.exp(-delta / max(temp, 1e-12))
            if not accept:
                continue

            if discipline is not None:
                discipline.apply(u, d0, d1)
            d_units[d0].remove(u)
            d_units[d1].add(u)
            d_nodes[d0] = remaining
            d_nodes[d1] = newrecv
            d_pop = trial
            unit_dist[u] = d1
            changed_count = trial_changed_count
            energy = trial_energy
            anneal_accepted += 1
            anneal_best_energy = min(anneal_best_energy, energy)

            current_obj = obj(d_pop)
            if current_obj < best_obj:
                best_obj = current_obj
                best_unit_dist = dict(unit_dist)
                best_d_units = {d: set(us) for d, us in d_units.items()}
                best_d_nodes = {d: set(ns) for d, ns in d_nodes.items()}
                best_d_pop = dict(d_pop)
                if first_feasible_iteration is None and best_obj[0] == 0 and best_obj[2] == 0:
                    first_feasible_iteration = i + 1
                    objective_first_feasible = list(best_obj)

        # La exploración puede terminar en un estado peor. Se restaura siempre
        # la mejor solución según la función canónica, no el último estado SA.
        unit_dist = best_unit_dist
        d_units = best_d_units
        d_nodes = best_d_nodes
        d_pop = best_d_pop

    # Reconstrucción sección->distrito y guardas duras finales.
    sec_assign = {n: unit_dist[u] for u, ns in unit_nodes.items() for n in ns}
    g[did] = g[idf].map(sec_assign).astype(int)
    province_viol = []
    for d, x in g.groupby(did):
        ps = sorted(set(x[provf].astype(str).str.zfill(2)))
        if len(ps) != 1:
            province_viol.append({"district_id": int(d), "provinces": ps})
        if not connected(set(x[idf].astype(str)), adj):
            raise SystemExit(f"M05 produjo distrito desconectado {d}")
    if province_viol:
        raise SystemExit(f"M05 produjo cruces provinciales: {province_viol}")

    final = obj(d_pop)
    population_status_by_district = {}
    for d, p in sorted(d_pop.items()):
        if p > district_ceiling(d):
            status = "ABOVE_CEILING"
        elif p < district_floor(d):
            status = "BELOW_FLOOR"
        else:
            status = "PASS"
        population_status_by_district[str(d)] = {
            "population": int(p),
            "floor": float(district_floor(d)),
            "cap": float(cap),
            "population_status": status,
        }
        if district_ceiling(d) != cap:
            population_status_by_district[str(d)]["cap_exempt"] = True
    g["ddd_population_status"] = g[did].map(
        {int(d): row["population_status"] for d, row in population_status_by_district.items()}
    )

    write_geo(g, out)
    final_changed_units = sum(unit_dist[u] != baseline_unit_dist[u] for u in unit_dist)
    rep = {
        "module": "05",
        "version": "7.4.1",
        "K": K,
        "total_pop": int(total),
        "target": target,
        "population_floor": floor,
        "population_cap": cap,
        "tolerance_absolute": tol,
        "objective_start": list(start),
        "objective_after_greedy": list(greedy_final),
        "objective_final": list(final),
        "population_baseline_status": "PASS" if final[0] == 0 else "PASS_WITH_EXCEPTIONS",
        "population_status_by_district": population_status_by_district,
        "districts_below_floor": sum(p < district_floor(d) for d, p in d_pop.items()),
        "population_floor_exempt_partitions": sorted(floor_exempt),
        "floor_exempt_partition_balance": {
            q: {
                "target_local": exempt_part_target[q],
                "target_local_ratio": round(exempt_part_target[q] / target, 6),
                "districts": {
                    str(d): {"population": int(d_pop[d]), "ratio_general": round(d_pop[d] / target, 6),
                             "rel_dev_local": round(rel_dev(d, d_pop[d]), 6)}
                    for d in sorted(d_pop) if str(d_prov.get(d, "")) == q
                },
                "max_rel_dev_local": round(max(rel_dev(d, d_pop[d]) for d in d_pop if str(d_prov.get(d, "")) == q), 6),
            }
            for q in sorted(exempt_part_target)
        },
        "districts_above_cap": sum(p > district_ceiling(d) for d, p in d_pop.items()),
        "districts_outside_tolerance": sum(abs(p - target) > tol for p in d_pop.values()),
        "best_max_rel_dev": final[3],
        "accepted_unit_moves": greedy_accepted + anneal_accepted,
        "accepted_greedy_moves": greedy_accepted,
        "accepted_annealing_moves": anneal_accepted,
        "final_changed_units": final_changed_units,
        "atomic_units": len(unit_nodes),
        "initial_candidate_relations": initial_candidate_relations,
        "active_provinces": active_provinces,
        "anneal_iterations_executed": anneal_iterations_executed,
        "municipal_discipline": {
            "enforced": discipline is not None,
            "field": mun_field,
            "violations_start": discipline_start,
            "violations_final": discipline.violations() if discipline else None,
            "rejected_moves": discipline_rejected,
        },
        "first_feasible_iteration": first_feasible_iteration,
        "objective_first_feasible": objective_first_feasible,
        "post_feasible_iterations": (
            max(0, anneal_iterations_executed - first_feasible_iteration)
            if first_feasible_iteration is not None
            else 0
        ),
        **({"escalera_d268": relaj.resumen()} if not relaj.vacia else {}),
        "anneal_start_objective": list(anneal_start_obj),
        "anneal_start_energy": anneal_start_energy,
        "anneal_best_energy": anneal_best_energy,
        "anneal_parameters": {
            "outside_penalty": outside_penalty,
            "maxdev_weight": maxdev_weight,
            "churn_weight": churn_weight,
            "temp_start": temp_start,
            "temp_end": temp_end,
            "seed": seed + anneal_seed_offset,
            "iters": anneal_iters,
        },
        "province_violations": province_viol,
        "seed": seed,
    }
    if report_path:
        Path(report_path).write_text(
            json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    print(
        f"[Módulo 5] OK v7.4.1 hard={final[0]} fuera_12={final[2]} "
        f"max_rel_dev={final[3]:.4f} greedy={greedy_accepted} "
        f"anneal={anneal_accepted} changed_units={final_changed_units} out={out}"
    )


if __name__ == "__main__":
    main()
