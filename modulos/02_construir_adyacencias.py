#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
Módulo 02 — Construir adyacencias
VERSIÓN: 7.5.0
NOMBRE DE VERSIÓN: Aristas con longitud de frontera compartida · normalización de huecos (P31)
FECHA: 2026-12-02
ESTADO: candidato
QUÉ HACE: calcula adyacencias geométricas con umbral métrico explícito y aplica, opcionalmente, pasarelas topológicas declarativas auditables.
POR QUÉ ES SEPARADO: M02 define la relación territorial elemental; M03 solo audita el grafo resultante y los módulos posteriores no deben compensar una adyacencia mal construida.
CAMBIOS: 7.5.0 (T-666b) — normalización de huecos cartográficos (P31, ENTRADA_HUECO): si tras las aristas
  geométricas y las pasarelas declaradas una provincia de un territorio continental sigue partida, se une por los
  huecos más cortos ≤ la tolerancia ÚNICA de Deslinde (`deslinde.entradas.TOLERANCIA_HUECO_M`), con arista
  `cartographic_gap` y su distancia. Nunca en territorios con particiones físicas (islas: el mar no es un hueco).
  Con la tolerancia sin activar (None, hoy), la salida es la de 7.4.0 byte a byte.
  7.4.0 (T-297, Deslinde 1.1) — cada arista geométrica lleva `shared_border_m`: la longitud (m, 3 decimales) de
  la intersección de los contornos en el CRS métrico de trabajo, la misma que ya decidía la adyacencia
  (`min_shared_border_m`); las pasarelas no la llevan. Qué aristas salen no cambia. Antes la clave D8 leía 0 en todas.
  7.3.3 — conserva todos los hits del índice espacial y los recorre en orden estable; max_candidates ya no elimina candidatos geométricos válidos.
MOTIVO: 7.5.0 — T-666b (D-266 punto 1, P31): un hueco del seccionado es un defecto de datos y se corrige en la
  normalización geométrica, no con un enlace escrito en cada contrato.
  7.4.0 — la frontera cortada de D8 (DESLINDE_1_0.md) y el recargo de frontera corta del ponderado necesitan la
  longitud por arista; M02 la calculaba y la descartaba (T-296).
  7.3.3 — el truncamiento por distancia entre centroides omitía fronteras reales fuera de los N candidatos más cercanos.
ANTERIOR: legacy/modulo02/02_construir_adyacencias_v7.4.0.py
"""
from __future__ import annotations

import argparse
import io
import json
import sys
import zipfile
from pathlib import Path
from typing import Iterable, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import geopandas as gpd

from ddd_core.config import load_params_yaml, module_cfg, require
from ddd_core.topology_preflight import validate_topology_accreditation_binding, validate_topology_bridges

_DESLINDE = PROJECT_ROOT / "paquetes" / "deslinde" / "src"
if str(_DESLINDE) not in sys.path:
    sys.path.insert(0, str(_DESLINDE))
from deslinde import entradas as entradas_deslinde  # noqa: E402


def _gpd_read_file(path_or_buf, layer=None):
    try:
        import pyogrio
        return pyogrio.read_dataframe(path_or_buf, layer=layer)
    except Exception:
        pass
    try:
        return gpd.read_file(path_or_buf, layer=layer, engine="pyogrio")
    except Exception:
        return gpd.read_file(path_or_buf, layer=layer)


def load_geojson_any(path_str):
    p = Path(path_str).expanduser().resolve()
    if not p.exists():
        raise FileNotFoundError(f"GeoJSON no encontrado: {p}")
    if p.suffix.lower() == ".zip" and p.name.lower().endswith(".geojson.zip"):
        with zipfile.ZipFile(p, "r") as z:
            members = [n for n in z.namelist() if n.lower().endswith((".geojson", ".json")) and not n.endswith("/")]
            if not members:
                raise ValueError(f"ZIP GeoJSON sin .geojson/.json: {p}")
            return _gpd_read_file(io.BytesIO(z.read(members[0])))
    return _gpd_read_file(str(p))


def _shared_if_ok(gi, gj, predicate, min_shared_border_m, max_precision_overlap_area_m2):
    """Longitud de frontera compartida (m) si el par es adyacente según el predicado; None si no lo es."""
    if predicate in ("touches", "intersects"):
        if not (gi.touches(gj) if predicate == "touches" else gi.intersects(gj)):
            return None
        shared = float(gi.boundary.intersection(gj.boundary).length)
        return shared if shared >= min_shared_border_m else None

    if predicate == "contact":
        if not gi.intersects(gj):
            return None
        shared = float(gi.boundary.intersection(gj.boundary).length)
        if shared < min_shared_border_m:
            return None
        overlap_area = float(gi.intersection(gj).area)
        return shared if (gi.touches(gj) or overlap_area <= max_precision_overlap_area_m2) else None

    raise SystemExit(f"M02: predicate no soportado: {predicate}")


def _relation_ok(gi, gj, predicate, min_shared_border_m, max_precision_overlap_area_m2):
    return _shared_if_ok(gi, gj, predicate, min_shared_border_m, max_precision_overlap_area_m2) is not None


def iter_edges(
    gdf,
    id_field,
    predicate,
    min_shared_border_m,
    max_precision_overlap_area_m2,
    buffer_m,
    simplify_m,
    max_candidates,
    log_every,
    working_crs,
    longitudes: dict | None = None,
) -> Iterable[Tuple[str, str]]:
    """Pares adyacentes (a, b) con a < b; si se pasa `longitudes`, guarda en ella la frontera compartida de cada par."""
    if id_field not in gdf.columns:
        raise SystemExit(f"id_field '{id_field}' no existe")

    gdf = gdf.copy().reset_index(drop=True)
    gdf[id_field] = gdf[id_field].astype(str)
    if gdf.crs is None:
        raise SystemExit("M02: geometría sin CRS; no se puede construir una adyacencia métrica reproducible")
    try:
        gdf = gdf.to_crs(working_crs)
    except Exception as exc:
        raise SystemExit(f"M02: no se puede reproyectar a {working_crs}: {exc}") from exc

    geom = gdf.geometry
    if simplify_m and simplify_m > 0:
        geom = geom.simplify(simplify_m, preserve_topology=True)
    if buffer_m and buffer_m != 0:
        geom = geom.buffer(buffer_m)
    gdf["_geom_work"] = geom

    work = gdf.set_geometry("_geom_work")
    sindex = work.sindex
    seen = set()

    for i in range(len(work)):
        row = work.iloc[i]
        gi = row["_geom_work"]
        if gi is None or gi.is_empty:
            continue
        # max_candidates se conserva por compatibilidad de configuración, pero no
        # puede limitar un superset geométrico: una frontera válida puede estar
        # entre los hits más lejanos por centroide. Orden estable para reproducir
        # la enumeración sin perder contactos.
        cand_pos = sorted(sindex.intersection(gi.bounds))

        u = str(row[id_field])
        for j in cand_pos:
            if j == i:
                continue
            other = work.iloc[j]
            v = str(other[id_field])
            a, b = (u, v) if u < v else (v, u)
            key = (a, b)
            if key in seen:
                continue
            gj = other["_geom_work"]
            if gj is None or gj.is_empty:
                continue
            shared = _shared_if_ok(gi, gj, predicate, min_shared_border_m, max_precision_overlap_area_m2)
            if shared is None:
                continue
            seen.add(key)
            if longitudes is not None:
                longitudes[key] = round(shared, 3)
            if log_every and len(seen) % log_every == 0:
                print(f"[Módulo 2] edges={len(seen)}")
            yield key


def write_edges_jsonl(geometric_edges, bridges, out_path, longitudes: dict | None = None):
    outp = Path(out_path)
    outp.parent.mkdir(parents=True, exist_ok=True)
    geom = {tuple(sorted((str(u), str(v)))) for u, v in geometric_edges if str(u) != str(v)}
    bridge_map = {(b["u"], b["v"]): b for b in bridges if (b["u"], b["v"]) not in geom}
    with outp.open("w", encoding="utf-8") as f:
        for u, v in sorted(geom):
            edge = {"u": u, "v": v, "edge_type": "geometric"}
            if longitudes is not None:
                edge["shared_border_m"] = longitudes[(u, v)]
            f.write(json.dumps(edge, ensure_ascii=False) + "\n")
        for key in sorted(bridge_map):
            f.write(json.dumps(bridge_map[key], ensure_ascii=False) + "\n")
    return len(geom) + len(bridge_map), len(geom), len(bridge_map)


def normalizar_huecos(gdf, id_field: str, units: dict, edges: Iterable[tuple[str, str]], working_crs: str,
                      tolerancia_m: float) -> list[dict]:
    """7.5.0 (P31): por provincia, une los componentes del grafo (geométricas + pasarelas aceptadas) por los huecos
    más cortos ≤ tolerancia_m (deslinde.entradas.enlaces_hueco). Una provincia conexa no recibe ninguna arista."""
    from collections import defaultdict  # noqa: PLC0415
    from shapely import STRtree  # noqa: PLC0415

    adj = defaultdict(set)
    for u, v in edges:
        adj[str(u)].add(str(v))
        adj[str(v)].add(str(u))
    por_prov = defaultdict(set)
    for uid, unit in units.items():
        por_prov[unit["province"]].add(uid)
    g = None
    out: list[dict] = []
    for prov in sorted(por_prov):
        comps = entradas_deslinde.componentes(por_prov[prov], adj)
        if len(comps) < 2:
            continue
        if g is None:
            g = gdf if str(gdf.crs) == working_crs else gdf.to_crs(working_crs)
            geom = dict(zip(g[id_field].astype(str), g.geometry))
        ids = sorted(por_prov[prov])
        comp_de = {n: i for i, c in enumerate(comps) for n in c}
        arbol = STRtree([geom[i] for i in ids])
        candidatos = []
        for a in ids:
            for j in arbol.query(geom[a], predicate="dwithin", distance=float(tolerancia_m)):
                b = ids[int(j)]
                if a < b and comp_de[a] != comp_de[b]:
                    candidatos.append((a, b, float(geom[a].distance(geom[b]))))
        for e in entradas_deslinde.enlaces_hueco(comps, candidatos, float(tolerancia_m)):
            out.append({**e, "admin_scope": f"province:{prov}"})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--params", required=True)
    args = ap.parse_args()
    cfg = load_params_yaml(args.params)
    s2 = module_cfg(cfg, "modulo_02_construir_adyacencias", legacy_step_key="step2_export_edges")
    s4 = module_cfg(cfg, "modulo_04_generar_semillas", legacy_step_key="step4_generate_seeds")
    in_geo = require(s2.get("in_geojson"), "Falta M02 entrada")
    id_field = require(s2.get("id_field"), "Falta M02 id")
    out_edges = require(s2.get("out_edges_jsonl"), "Falta M02 salida")
    gdf = load_geojson_any(in_geo)
    gdf[id_field] = gdf[id_field].astype(str)

    if "min_shared_border_m" not in s2:
        raise SystemExit("M02: min_shared_border_m debe declararse explícitamente; no existe fallback")
    min_shared = float(s2["min_shared_border_m"])
    contract = cfg.get("territory_contract") or {}
    productive_continental = (
        (cfg.get("meta") or {}).get("contract_level") == "production_m01_m06"
        and str(contract.get("topology_mode", "land")) == "land"
    )
    if productive_continental and min_shared <= 0:
        raise SystemExit("M02: territorio continental productivo exige min_shared_border_m > 0")

    predicate = str(s2.get("predicate", "touches"))
    max_overlap = float(s2.get("max_precision_overlap_area_m2", 1.0))
    working_crs = str(s2.get("working_crs", "EPSG:25830"))
    longitudes: dict = {}
    geometric = list(
        iter_edges(
            gdf,
            id_field,
            predicate,
            min_shared,
            max_overlap,
            float(s2.get("buffer_m", 0)),
            float(s2.get("simplify_m", 0)),
            int(s2.get("max_candidates", 50)),
            int(s2.get("log_every", 10000)),
            working_crs,
            longitudes,
        )
    )

    validation = cfg.get("validation") or {}
    # M02 opera sobre la base censal previa a cualquier partición interna de M04.
    # Las pasarelas deben validarse con los campos administrativos originales,
    # nunca con un identificador derivado que aún no existe en esta fase.
    province_field = str(s2.get("bridge_admin_level_1_field", validation.get("province_field", s4.get("province_field", "CPRO"))))
    municipality_field = str(s2.get("bridge_admin_level_2_field", validation.get("municipality_field", "CUMUN")))
    for field in (province_field, municipality_field):
        if field not in gdf.columns:
            raise SystemExit(f"M02: campo administrativo para pasarelas ausente: {field}")

    units = {
        str(row[id_field]): {
            "province": str(row[province_field]).zfill(2),
            "municipality": str(row[municipality_field]),
        }
        for _, row in gdf.iterrows()
    }
    accreditation = validate_topology_accreditation_binding(cfg)
    if accreditation.get("present") and not accreditation.get("valid"):
        raise SystemExit(f"M02 acreditación topológica obsoleta: {accreditation.get('reason')}")

    bridges, rejected, _ = validate_topology_bridges(
        units=units,
        bridges=s2.get("topology_bridges", []) or [],
        base_edges=geometric,
    )
    if rejected:
        first = rejected[0]
        raise SystemExit(f"M02 pasarela inválida: {first.get('rejection_reason', 'error de política')}")

    tolerancia = entradas_deslinde.TOLERANCIA_HUECO_M
    islas = (str(validation.get("hard_partition_mode") or "") == "physical_components"
             or bool(s4.get("hard_partition_lookup")))
    if tolerancia is not None and productive_continental and not islas:
        huecos = normalizar_huecos(gdf, id_field, units,
                                   list(geometric) + [(b["u"], b["v"]) for b in bridges], working_crs, tolerancia)
        if huecos:
            print(f"[Módulo 2] {entradas_deslinde.HUECO}: {len(huecos)} huecos unidos con tolerancia {tolerancia:g} m: "
                  + ", ".join(f"{e['u']}-{e['v']} ({e['gap_m']:.0f} m)" for e in huecos))
        bridges = list(bridges) + huecos

    n, ng, nb = write_edges_jsonl(geometric, bridges, out_edges, longitudes)
    print(
        f"[Módulo 2] OK v7.5.0 edges={n} geometric={ng} bridges={nb} "
        f"predicate={predicate} min_shared_border_m={min_shared} crs={working_crs} out={out_edges}"
    )


if __name__ == "__main__":
    main()
