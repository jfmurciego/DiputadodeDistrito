#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
Módulo 04 — Generar distritos iniciales
VERSIÓN: 7.8.0
NOMBRE DE VERSIÓN: Entradas con código (Deslinde 1.5)
FECHA: 2026-12-02
ESTADO: activo; default nacional y regresiones certificadas sobre Aragón y Castilla y León.
FUNCIÓN: ejecutar el motor M04 canónico con preflight atómico, política de puertas dependientes y closed target cores conformes antes de exponer una unidad residual flexible para M05.
ENTRADAS: grafo M03, geometría M01 y configuración territorial.
SALIDAS: K distritos iniciales, unidades DDD y diagnóstico M04.
REGLAS DURAS: provincia, K, cuotas, población y contigüidad invariantes; no se crean pasarelas; la política de componentes conserva el mínimo de puertas que mantiene conectada cada componente provincial exterior; la unidad :F no cambia asignación M04.
COMPATIBILIDAD: sin `gateway_policy`, el motor preserva puertas sólo para componentes exteriores realmente dependientes; `preserve_component_gateways` y `legacy` siguen disponibles si se declaran explícitamente. Si existe una sección fronteriza individual que cubre el déficit, el resultado es idéntico a 7.5.9.
CAMBIOS: 7.8.0 (T-666b): antes de la formación rápida, la geometría M01 y el grafo M03 se validan con los códigos de
  Deslinde (ENTRADA_POBLACION_FALTA, ENTRADA_SIN_GEOMETRIA, ENTRADA_MUNICIPIO_NO_CONEXO; ddd_core/m04_formacion_global.
  validar_entradas): un defecto para con su código. Lo que hoy pasa no cambia.
  7.7.0 (T-666): si la formación rápida se para, o su salida no cumple el núcleo de Deslinde y la optimización canónica (sondeada en copia temporal) tampoco lo repara, entra la formación global exacta de Deslinde 1.4 (ddd_core/m04_formacion_global.py): plan con el formato de hoy o certificado de infactibilidad. Lo que hoy pasa no cambia.
  7.6.0: cuando ninguna sección fronteriza individual cubre el déficit del residual, la unidad :F puede ser un conjunto conexo de secciones fronterizas del residual, adyacente al receptor, que cubra el déficit sin desconectar al donante ni superar el slack del donante ni el techo del receptor.
MOTIVO: 7.8.0 — T-666b (D-266 punto 1): ningún defecto de entrada se rellena en silencio ni falla sin código.
  7.7.0 — T-666 (D-265, D-267): Madrid y Málaga 2025 se atascaban y se resolvían con parches por territorio.
  7.6.0 — Congreso Álava (T-02): el residual de Vitoria (01059:R) debía ceder 14.402 habitantes y ninguna sección individual llega a esa población, por lo que M04 abortaba antes de M05.
ANTERIOR: legacy/modulo04/04_generar_semillas_v7.7.0.py
"""
from __future__ import annotations

import argparse
import io
import json
import sys
import zipfile
from pathlib import Path

import geopandas as gpd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from ddd_core.config import load_params_yaml, module_cfg, require, hard_limits
from ddd_core import m04_seed_engine
from ddd_core import m04_formacion_global

ENTRYPOINT_VERSION = "7.8.0"


def load_geo(path):
    p = Path(path)
    if p.suffix.lower() == ".zip":
        with zipfile.ZipFile(p) as z:
            name = next(n for n in z.namelist() if n.lower().endswith((".geojson", ".json")) and not n.endswith("/"))
            data = json.loads(z.read(name).decode("utf-8"))
            gdf = gpd.GeoDataFrame.from_features(data.get("features", []), crs=(data.get("crs") or {}).get("properties", {}).get("name"))
            if "ddd_unit_id" in gdf.columns:
                def scalar_unit(value):
                    if isinstance(value, str):
                        return value
                    if hasattr(value, "tolist"):
                        value = value.tolist()
                    if isinstance(value, (list, tuple)) and len(value) == 1:
                        return str(value[0])
                    raise SystemExit(f"M04 {ENTRYPOINT_VERSION}: ddd_unit_id no escalar: {value!r}")
                gdf["ddd_unit_id"] = gdf["ddd_unit_id"].map(scalar_unit).astype(str)
            return gdf
    return gpd.read_file(p)


def write_geo(gdf, path):
    out = Path(path)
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
    stack = list(seen)
    while stack:
        u = stack.pop()
        for v in adj.get(u, set()):
            if v in nodes and v not in seen:
                seen.add(v); stack.append(v)
    return len(seen) == len(nodes)


def _connected_frontier_block(donor_nodes, bridge_nodes, receivers, dnodes, dpop, pop, adj, deficit, donor_slack, hi):
    """Menor bloque conexo de secciones del donante, adyacente a un receptor, que cubre el déficit.

    Crecimiento determinista desde cada sección fronteriza: se añade primero la vecina
    que también toca al receptor y, a igualdad, la de menor población e identificador.
    Ninguna adición puede desconectar el resto del donante. Devuelve la candidata con
    menor exceso sobre el déficit (y menos secciones) o None.
    """
    best = None
    for q in receivers:
        recv_nodes = dnodes(q)
        room = min(donor_slack, hi - dpop(q))
        if room + 1e-9 < deficit:
            continue
        touches_q = {n for n in donor_nodes if any(nb in recv_nodes for nb in adj.get(n, set()))}
        for seed in sorted(touches_q - bridge_nodes):
            block = {seed}
            total = pop[seed]
            if total > room + 1e-9 or not connected(donor_nodes - block, adj):
                continue
            while total < deficit - 1e-9:
                frontier = sorted(
                    {nb for b in block for nb in adj.get(b, set())
                     if nb in donor_nodes and nb not in block and nb not in bridge_nodes},
                    key=lambda nb: (nb not in touches_q, pop[nb], str(nb)),
                )
                added = False
                for nb in frontier:
                    if total + pop[nb] > room + 1e-9:
                        continue
                    if not connected(donor_nodes - block - {nb}, adj):
                        continue
                    block.add(nb); total += pop[nb]; added = True
                    break
                if not added:
                    break
            if total + 1e-9 < deficit:
                continue
            score = (total - deficit, len(block), str(min(block)), int(q))
            if best is None or score < best[0]:
                best = (score, frozenset(block), q, total)
    return best


def expose_flexible_residual_units(params_path):
    from ddd_core.medicion_parches import apagado  # medición P36
    if apagado("P36"):
        return
    cfg = load_params_yaml(params_path)
    s4 = module_cfg(cfg, "modulo_04_generar_semillas", "step4_seed_districts")
    s2 = module_cfg(cfg, "modulo_02_construir_adyacencias", "step2_export_edges")
    val = cfg.get("validation", {}) or {}
    ing = require(s4.get("in_graph_json"), "Falta M04 grafo")
    out = require(s4.get("out_geojson"), "Falta salida M04")
    report_path = s4.get("out_report", "")
    idf = require(s4.get("id_field"), "Falta id")
    provf = s4.get("province_field", "CPRO")
    did = "district_id"

    G = json.loads(Path(ing).read_text(encoding="utf-8"))
    pop = {str(n["id"]): int(n.get("pop", 0)) for n in G["nodes"]}
    adj = {n: set() for n in pop}
    for e in G["edges"]:
        u, v = str(e["u"]), str(e["v"])
        if u in adj and v in adj:
            adj[u].add(v); adj[v].add(u)

    bridge_nodes = set()
    for b in s2.get("topology_bridges", []) or []:
        bridge_nodes |= {str(x) for x in (b.get("u"), b.get("v")) if x is not None}

    g = load_geo(out)
    g[idf] = g[idf].astype(str)
    g[provf] = g[provf].astype(str).str.zfill(2)
    g[did] = g[did].astype(int)
    g["ddd_unit_id"] = g["ddd_unit_id"].astype(str)
    total = sum(pop.values()); K = int(g[did].nunique()); target = total / K
    _, _, _, tol = hard_limits(cfg, k=K, total_pop=total); lo, hi = target - tol, target + tol

    def dnodes(d): return set(g.loc[g[did] == d, idf])
    def dpop(d): return int(g.loc[g[did] == d, "district_pop_section"].sum())

    created = []
    for prov in sorted(g[provf].unique()):
        pids = sorted(g.loc[g[provf] == prov, did].unique())
        closed = {d for d in pids if bool(g.loc[g[did] == d, "ddd_closed_urban"].all())}
        for d in pids:
            if d in closed:
                continue
            x = g[g[did] == d]
            units = sorted(set(x["ddd_unit_id"]))
            if len(units) != 1 or not units[0].endswith(":R"):
                continue
            rid = units[0]
            other = [q for q in pids if q not in closed and q != d]
            if not other:
                continue
            other_pop = sum(dpop(q) for q in other)
            deficit = len(other) * lo - other_pop
            if deficit <= 1e-9:
                continue
            donor_pop = dpop(d)
            donor_slack = donor_pop - lo
            if donor_slack + 1e-9 < deficit:
                raise SystemExit(
                    f"M04 {ENTRYPOINT_VERSION}: residual {rid} bloquea provincia {prov} y no tiene slack suficiente; "
                    f"deficit={deficit:.2f} slack={donor_slack:.2f}"
                )
            donor_nodes = dnodes(d)
            candidates = []
            for n in sorted(donor_nodes - bridge_nodes):
                pn = pop[n]
                if pn < deficit - 1e-9 or pn > donor_slack + 1e-9:
                    continue
                new_donor = donor_nodes - {n}
                if not connected(new_donor, adj):
                    continue
                for q in other:
                    recv_nodes = dnodes(q)
                    if not any(nb in recv_nodes for nb in adj.get(n, set())):
                        continue
                    if dpop(q) + pn > hi + 1e-9:
                        continue
                    score = (pn - deficit, pn, str(n), int(q))
                    candidates.append((score, n, q, pn))
            if not candidates:
                multi = _connected_frontier_block(
                    donor_nodes, bridge_nodes, other, dnodes, dpop, pop, adj, deficit, donor_slack, hi
                )
                if multi is not None:
                    candidates.append(multi)
            if not candidates:
                raise SystemExit(
                    f"M04 {ENTRYPOINT_VERSION}: residual {rid} bloquea provincia {prov}; deficit={deficit:.2f} "
                    f"pero no existe frontera conexa transferible"
                )
            _, n, q, pn = min(candidates, key=lambda z: z[0])
            block = sorted(n) if isinstance(n, frozenset) else [str(n)]
            base = rid[:-2] if rid.endswith(":R") else rid
            seq = 1
            fid = f"{base}:F{seq}"
            existing = set(g["ddd_unit_id"])
            while fid in existing:
                seq += 1; fid = f"{base}:F{seq}"
            g.loc[g[idf].isin(block), "ddd_unit_id"] = fid
            created.append({
                "province": prov, "source_district": int(d), "candidate_receiver": int(q),
                "residual_unit": rid, "flex_unit": fid, "sections": block,
                "population": int(pn), "locked_remainder_deficit": float(deficit),
                "donor_population_if_moved": int(donor_pop - pn),
                "receiver_population_if_moved": int(dpop(q) + pn)
            })

    for d, x in g.groupby(did):
        if not connected(set(x[idf]), adj):
            raise SystemExit(f"M04 {ENTRYPOINT_VERSION}: distrito {d} desconectado")

    write_geo(g, out)
    rep = json.loads(Path(report_path).read_text(encoding="utf-8")) if report_path and Path(report_path).exists() else {}
    rep["version"] = ENTRYPOINT_VERSION
    rep["engine_version"] = m04_seed_engine.ENGINE_VERSION
    rep["gateway_policy"] = str(s4.get("gateway_policy", "preserve_dependent_component_gateways"))
    rep["flexible_residual_units"] = created
    rep.setdefault("rules", {})["monolithic_residuals_may_expose_minimal_transferable_frontier_unit"] = True
    rep["rules"]["flex_units_do_not_change_m04_district_assignment"] = True
    rep["rules"]["dependent_component_gateway_policy_is_default"] = True
    if report_path:
        Path(report_path).write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[Módulo 4] OK entrypoint={ENTRYPOINT_VERSION} gateway_policy={rep['gateway_policy']} flex_units={len(created)} outside_tol={rep.get('outside_target_tolerance')} out={out}")


def normalize_unit_property_for_ogr(path):
    """Convierte listas unitarias ddd_unit_id en escalares sin pasar por OGR."""
    p = Path(path)
    if p.suffix.lower() != ".zip":
        return 0
    with zipfile.ZipFile(p) as z:
        name = next(n for n in z.namelist() if n.lower().endswith((".geojson", ".json")) and not n.endswith("/"))
        data = json.loads(z.read(name).decode("utf-8"))
    changed = 0
    for feature in data.get("features", []):
        props = feature.setdefault("properties", {})
        value = props.get("ddd_unit_id")
        if isinstance(value, list):
            if len(value) != 1:
                raise SystemExit(f"M04 {ENTRYPOINT_VERSION}: ddd_unit_id multivaluado no normalizable: {value!r}")
            props["ddd_unit_id"] = str(value[0])
            changed += 1
    if changed:
        with zipfile.ZipFile(p, "w", compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr(name, json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    return changed



def prepare_hard_partitions(params_path):
    cfg = load_params_yaml(params_path)
    s4 = module_cfg(cfg, "modulo_04_generar_semillas", "step4_seed_districts")
    lookup_raw = s4.get("hard_partition_lookup")
    if not lookup_raw:
        return
    lookup_path = Path(lookup_raw)
    if not lookup_path.is_file():
        raise SystemExit(f"M04: lookup de particiones inexistente: {lookup_path}")
    territory_id = str(s4.get("hard_partition_territory_id") or (cfg.get("meta") or {}).get("territory_id") or "")
    payload = json.loads(lookup_path.read_text(encoding="utf-8"))
    territory = (payload.get("territories") or {}).get(territory_id)
    if not territory:
        raise SystemExit(f"M04: particiones no declaradas para {territory_id}")
    source = Path(require(s4.get("source_geojson"), "M04: falta source_geojson para particiones"))
    target = Path(require(s4.get("in_geojson"), "M04: falta in_geojson de particiones"))
    id_field = require(s4.get("id_field"), "M04: falta id_field")
    municipality_source = str(s4.get("source_municipality_field", "CUMUN"))
    partition_field = str(s4.get("province_field", "DDD_PARTITION"))
    municipality_field = str(s4.get("municipality_field", "DDD_MUNICIPALITY_PARTITION"))
    mun_map = {str(k): str(v) for k, v in (territory.get("municipality_to_partition") or {}).items()}
    overrides = {str(k): str(v) for k, v in (territory.get("section_overrides") or {}).items()}
    g = load_geo(source)
    if id_field not in g.columns or municipality_source not in g.columns:
        raise SystemExit(f"M04: fuente sin {id_field}/{municipality_source} para particiones")
    g[id_field] = g[id_field].astype(str)
    g[municipality_source] = g[municipality_source].astype(str).str.zfill(5)
    g[partition_field] = [
        overrides.get(section) or mun_map.get(municipality)
        for section, municipality in zip(g[id_field], g[municipality_source])
    ]
    missing = sorted(g.loc[g[partition_field].isna(), id_field].astype(str).tolist())
    if missing:
        raise SystemExit(f"M04: lookup de particiones incompleto: {len(missing)} secciones; ejemplo={missing[:10]}")
    g[partition_field] = g[partition_field].astype(str)
    g[municipality_field] = g[municipality_source] + ":" + g[partition_field]
    target.parent.mkdir(parents=True, exist_ok=True)
    write_geo(g, target)
    print(f"[Módulo 4] particiones físicas materializadas territorio={territory_id} particiones={g[partition_field].nunique()} out={target}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--params", required=True)
    args = ap.parse_args()
    prepare_hard_partitions(args.params)
    cfg = load_params_yaml(args.params)
    # 7.8.0 (T-666b): entradas con código antes de cualquier formación.
    m04_formacion_global.validar_entradas(cfg, load_geo=load_geo)
    s4 = module_cfg(cfg, "modulo_04_generar_semillas", "step4_seed_districts")
    rapida_ok, error_rapida = True, None
    try:
        m04_seed_engine.main()
        changed = normalize_unit_property_for_ogr(require(s4.get("out_geojson"), "Falta salida M04"))
        if changed:
            print(f"[Módulo 4] normalizados ddd_unit_id OGR-safe={changed}")
        expose_flexible_residual_units(args.params)
    except SystemExit as exc:
        if exc.code in (0, None) or not m04_formacion_global.es_atasco(str(exc.code)):
            raise  # fallos de datos o de contrato: como hoy
        rapida_ok, error_rapida = False, str(exc.code)
        print(f"[Módulo 4] formación rápida atascada: {error_rapida}")
    # 7.7.0 (T-666): entrada condicional de la formación global de Deslinde; lo que hoy pasa no cambia.
    via = m04_formacion_global.decidir(args.params, rapida_ok, error_rapida, cfg=cfg, load_geo=load_geo)
    changed_after = normalize_unit_property_for_ogr(require(s4.get("out_geojson"), "Falta salida M04"))
    if changed_after:
        print(f"[Módulo 4] normalización final OGR-safe={changed_after}")
    if via == "global":
        print(f"[Módulo 4] OK entrypoint={ENTRYPOINT_VERSION} formación=deslinde_global")


if __name__ == "__main__":
    main()
