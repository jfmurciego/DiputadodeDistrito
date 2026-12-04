#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
Módulo 06 — Consolidar y describir distritos
VERSIÓN: 7.2.5
NOMBRE DE VERSIÓN: Exportación GeoJSON con precisión geométrica conservada · escalera D-268 con certificado
FECHA: 2026-12-03
QUÉ HACE: transforma la asignación M05 en productos territoriales finales de sección y distrito, catálogo distrital auditable y composición exacta por sección.
POR QUÉ ES SEPARADO: M05 optimiza la partición; M06 no puede cambiarla. Su responsabilidad es materializar, medir, describir y validar la solución antes de incorporar datos electorales u otros atributos posteriores.
ESTADO: candidato multi-territorio — CYL-05.
CAMBIOS: evita la pérdida de vértices al exportar geometrías GeoJSON usando 17 cifras significativas; mantiene la consolidación y composición territorial de v7.2.1.
MOTIVO: impedir que el redondeo de coordenadas genere anillos inválidos durante la serialización, sin alterar asignaciones, geometrías internas ni población.
ANTERIOR: legacy/modulo06/06_consolidar_distritos_v7.2.4_20261203.py
CAMBIO 7.2.3: suelo 0 para el distrito que contiene un municipio de validation.population_floor_exempt_municipalities.
CAMBIO 7.2.4 (T-235, D-83): techo por distrito con ddd_core.population_cap_exemptions: el distrito de una partición exenta
con K=1 queda dentro de límites duros (population_cap_exempt=True); sin la clave nada cambia.
CAMBIO 7.2.5 (T-687, D-268): peldaño ② de la escalera solo con el certificado que M04 deja junto a su salida
(ddd_core.escalera_d268): el distrito que contiene el municipio certificado queda sin techo (population_cap_exempt=True).
Sin certificado nada cambia; un certificado mal formado o ligado a otra salida M04 para M06.
"""
from __future__ import annotations

import argparse
import io
import json
import math
import sys
import zipfile
from pathlib import Path

import geopandas as gpd
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ddd_core.config import load_params_yaml, module_cfg, require, hard_limits
from ddd_core.population_floor_exemptions import exempt_municipalities, municipalities_touch_exempt
from ddd_core.population_cap_exemptions import CapExemptionError, cap_exempt_partitions, district_cap
from ddd_core import escalera_d268
from ddd_core.territorial_validation import strict_population_series, validate_geodataframe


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
    if p.suffix.lower() == ".zip" and p.name.lower().endswith(".geojson.zip"):
        with zipfile.ZipFile(p, "r") as z:
            members = [n for n in z.namelist() if n.lower().endswith((".geojson", ".json")) and not n.endswith("/")]
            if not members:
                raise SystemExit(f"[Módulo 6] ZIP sin GeoJSON: {p}")
            return _gpd_read_file(io.BytesIO(z.read(members[0])))
    return _gpd_read_file(str(p))


def ensure_geojson_zip(gdf, out_zip):
    outp = Path(out_zip)
    outp.parent.mkdir(parents=True, exist_ok=True)
    tmp = outp.parent / (outp.stem.replace(".geojson", "") + ".geojson")
    # Conservar 17 dígitos significativos al serializar coordenadas double.
    # La precisión por defecto puede colapsar vértices de anillos estrechos.
    gdf.to_file(tmp, driver="GeoJSON", SIGNIFICANT_FIGURES=17)
    with zipfile.ZipFile(outp, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.write(tmp, arcname=tmp.name)
    tmp.unlink(missing_ok=True)


def joined_unique(series):
    vals = []
    seen = set()
    for x in series.dropna().astype(str):
        x = x.strip()
        if x and x not in seen:
            seen.add(x)
            vals.append(x)
    return " | ".join(sorted(vals))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--params", required=True)
    args = ap.parse_args()

    cfg = load_params_yaml(args.params)
    s6 = module_cfg(cfg, "modulo_06_consolidar_distritos", legacy_step_key="step6_export_final")
    val = cfg.get("validation", {}) or {}

    in_geo = require(s6.get("in_geojson"), "Falta M06 entrada")
    id_field = require(s6.get("id_field"), "Falta M06 id")
    district_field = require(s6.get("district_field"), "Falta M06 distrito")
    pop_field = require(s6.get("pop_field"), "Falta M06 población")
    out_summary = require(s6.get("out_summary_csv"), "Falta M06 resumen")
    out_geo = s6.get("out_geojson", "")
    out_district_geo = s6.get("out_district_geojson", "")
    out_catalog = s6.get("out_catalog_csv", "")
    out_composition = s6.get("out_composition_csv", "")
    out_diagnostic = s6.get(
        "out_diagnostic_json",
        str(Path(out_summary).with_name(Path(out_summary).stem + "_diagnostico.json")),
    )

    province_field = s6.get("province_field", val.get("province_field", "CPRO"))
    province_name_field = s6.get("province_name_field", "NPRO")
    municipality_field = s6.get("municipality_field", val.get("municipality_field", "CUMUN"))
    municipality_name_field = s6.get("municipality_name_field", val.get("municipality_name_field", "NMUN"))
    cudis_field = s6.get("cudis_field", "CUDIS")
    community_code_field = s6.get("community_code_field", "COMARCA_CODIGO")
    community_name_field = s6.get("community_name_field", "COMARCA_NOMBRE")
    metric_crs = s6.get("metric_crs", "EPSG:3035")

    gdf = load_geojson_any(in_geo)
    validate_geodataframe(gdf, label="M06 secciones de entrada")
    for col in (id_field, district_field, pop_field):
        if col not in gdf.columns:
            raise SystemExit(f"[Módulo 6] Entrada sin columna '{col}'")
    df = gdf.copy()
    df[id_field] = df[id_field].astype(str)
    df[district_field] = pd.to_numeric(df[district_field], errors="raise").astype(int)
    df[pop_field] = strict_population_series(df[pop_field], section_ids=df[id_field], label="población M06", require_non_null=True).astype("int64")
    if province_field in df.columns:
        df[province_field] = df[province_field].astype(str).str.zfill(2)
    if municipality_field in df.columns:
        df[municipality_field] = df[municipality_field].astype(str)

    expected_k = int(s6.get("expected_districts", val.get("expected_districts", 0)) or 0)
    strict_k = bool(s6.get("strict_expected_k", True))
    n_rows = len(df)
    total_pop = int(df[pop_field].sum())

    if df[id_field].duplicated().any():
        dup = df.loc[df[id_field].duplicated(), id_field].iloc[0]
        raise SystemExit(f"[Módulo 6] ID de sección duplicado: {dup}")

    summary = (
        df.groupby(district_field, as_index=False)[pop_field]
        .sum()
        .rename(columns={pop_field: "district_pop", district_field: "district_id"})
        .sort_values("district_id")
        .reset_index(drop=True)
    )
    k = len(summary)
    if expected_k and strict_k and k != expected_k:
        raise SystemExit(f"[Módulo 6] ERROR: distritos={k} esperados={expected_k}")

    target, floor, cap, tol = hard_limits(cfg, k=k, total_pop=total_pop)
    tol_ratio = tol / target

    summary["target"] = target
    summary["difference"] = summary["district_pop"] - target
    summary["abs_difference"] = summary["difference"].abs()
    summary["relative_deviation"] = summary["difference"] / target
    summary["population_target_ratio"] = summary["district_pop"] / target
    floor_exempt = {str(x) for x in (val.get("population_floor_exempt_partitions") or [])}
    if province_field in df.columns:
        district_partition = (
            df.groupby(district_field)[province_field]
            .agg(lambda values: sorted({str(v).zfill(2) for v in values})[0])
            .to_dict()
        )
    else:
        district_partition = {}
    summary["hard_partition"] = summary["district_id"].map(lambda d: district_partition.get(int(d), ""))
    exempt_muns = exempt_municipalities(cfg)
    exempt_districts = set()
    if exempt_muns and municipality_field in df.columns:
        exempt_districts = {
            int(d) for d, values in df.groupby(district_field)[municipality_field]
            if municipalities_touch_exempt(values, exempt_muns)
        }
    summary["population_floor"] = [
        0.0 if str(p) in floor_exempt or int(d) in exempt_districts else floor
        for p, d in zip(summary["hard_partition"], summary["district_id"])
    ]
    summary["population_cap"] = cap
    try:
        cap_exempt = cap_exempt_partitions(cfg)
    except CapExemptionError as exc:
        raise SystemExit(f"[Módulo 6] ERROR: {exc}") from exc
    effective_cap = summary["hard_partition"].map(lambda p: district_cap(cap, [p], cap_exempt) if p else cap)
    try:
        relaj = escalera_d268.cargar(cfg)
    except escalera_d268.EscaleraError as exc:
        raise SystemExit(f"[Módulo 6] ERROR: escalera D-268: {exc}") from exc
    if relaj.techo and municipality_field in df.columns:  # 7.2.5: peldaño ② certificado
        sin_techo = {int(d) for d, values in df.groupby(district_field)[municipality_field]
                     if relaj.distrito_sin_techo(values)}
        effective_cap = effective_cap.where(~summary["district_id"].astype(int).isin(sin_techo), math.inf)
    if cap_exempt or not relaj.vacia:
        summary["population_cap_exempt"] = effective_cap != cap
    summary["within_hard_bounds"] = (summary["district_pop"] >= summary["population_floor"]) & (summary["district_pop"] <= effective_cap)
    summary["within_target_tolerance"] = summary["relative_deviation"].abs() <= tol_ratio + 1e-12

    summary["population_status"] = "PASS"
    summary.loc[summary["district_pop"] < summary["population_floor"], "population_status"] = "BELOW_FLOOR"
    summary.loc[summary["district_pop"] > effective_cap, "population_status"] = "ABOVE_CEILING"
    hard_rows = summary.loc[
        ~summary["within_hard_bounds"],
        ["district_id", "district_pop", "population_floor", "population_cap", "population_status"],
    ].to_dict("records")
    hard_count = len(hard_rows)

    # La consolidación materializa siempre una asignación estructuralmente íntegra.
    # La conformidad poblacional se registra como diagnóstico; no se convierte aquí
    # en éxito técnico ni se oculta eliminando el producto.
    dist = df[[district_field, pop_field, "geometry"]].copy().dissolve(
        by=district_field, aggfunc={pop_field: "sum"}, as_index=False
    ).rename(columns={district_field: "district_id", pop_field: "district_pop"})
    dist["district_id"] = dist["district_id"].astype(int)

    metric = dist.to_crs(metric_crs)
    area_m2 = metric.geometry.area
    perimeter_m = metric.geometry.length
    compactness = []
    for a, p in zip(area_m2, perimeter_m):
        compactness.append((4.0 * math.pi * a / (p * p)) if p > 0 else 0.0)
    cent = metric.geometry.centroid
    bounds = metric.geometry.bounds

    geom_metrics = pd.DataFrame({
        "district_id": metric["district_id"].astype(int),
        "area_km2": area_m2 / 1_000_000.0,
        "perimeter_km": perimeter_m / 1000.0,
        "polsby_popper": compactness,
        "centroid_x": cent.x,
        "centroid_y": cent.y,
        "bbox_minx": bounds.minx,
        "bbox_miny": bounds.miny,
        "bbox_maxx": bounds.maxx,
        "bbox_maxy": bounds.maxy,
        "metric_crs": metric_crs,
    })

    rows = []
    for d, x in df.groupby(district_field):
        row = {
            "district_id": int(d),
            "section_count": int(len(x)),
        }
        if municipality_field in x.columns:
            row["municipality_count"] = int(x[municipality_field].nunique())
            row["municipality_codes"] = joined_unique(x[municipality_field])
        if municipality_name_field in x.columns:
            row["municipality_names"] = joined_unique(x[municipality_name_field])
        if province_field in x.columns:
            row["province_count"] = int(x[province_field].nunique())
            row["province_codes"] = joined_unique(x[province_field])
            if bool(val.get("require_single_province_per_district", False)) and row["province_count"] != 1:
                raise SystemExit(f"[Módulo 6] Distrito {d} cruza provincias")
        if province_name_field in x.columns:
            row["province_names"] = joined_unique(x[province_name_field])
        if community_code_field in x.columns:
            row["community_count"] = int(x[community_code_field].dropna().astype(str).str.strip().replace("", pd.NA).dropna().nunique())
            row["community_codes"] = joined_unique(x[community_code_field])
        if community_name_field in x.columns:
            row["community_names"] = joined_unique(x[community_name_field])
        rows.append(row)
    territorial = pd.DataFrame(rows)

    catalog = summary.merge(territorial, on="district_id", how="left").merge(geom_metrics, on="district_id", how="left")
    catalog = catalog.sort_values("district_id").reset_index(drop=True)

    # Composición exacta y reconstruible, sin depender de GIS.
    comp_cols = [id_field, district_field, pop_field]
    for col in (province_field, province_name_field, municipality_field, municipality_name_field, community_code_field, community_name_field, cudis_field, "ddd_unit_id", "ddd_closed_urban"):
        if col in df.columns and col not in comp_cols:
            comp_cols.append(col)
    composition = df[comp_cols].copy().rename(columns={district_field: "district_id", pop_field: "section_pop"})
    composition = composition.sort_values(["district_id", id_field]).reset_index(drop=True)

    if len(composition) != n_rows or int(composition["section_pop"].sum()) != total_pop:
        raise SystemExit("[Módulo 6] La composición no conserva filas o población")
    if int(catalog["district_pop"].sum()) != total_pop or len(catalog) != k:
        raise SystemExit("[Módulo 6] El catálogo no conserva población o K")

    outp = Path(out_summary)
    outp.parent.mkdir(parents=True, exist_ok=True)
    summary.to_csv(outp, index=False)
    if out_catalog:
        p = Path(out_catalog); p.parent.mkdir(parents=True, exist_ok=True); catalog.to_csv(p, index=False)
    if out_composition:
        p = Path(out_composition); p.parent.mkdir(parents=True, exist_ok=True); composition.to_csv(p, index=False)
    if out_geo:
        ensure_geojson_zip(df, out_geo)
    if out_district_geo:
        dist_out = dist.merge(catalog.drop(columns=["district_pop"], errors="ignore"), on="district_id", how="left")
        ensure_geojson_zip(dist_out, out_district_geo)

    outside = int((~summary["within_target_tolerance"]).sum())
    diagnostic = {
        "schema": "ddd.m06-population-diagnostic/1.0",
        "module": "06",
        "version": "7.2.5",
        "structural_status": "PASS",
        "population_conformance": "PASS" if hard_count == 0 else "NON_CONFORMING",
        "hard_population_violations": hard_count,
        "districts_below_floor": int((summary["population_status"] == "BELOW_FLOOR").sum()),
        "districts_above_ceiling": int((summary["population_status"] == "ABOVE_CEILING").sum()),
        "districts_outside_target_tolerance": outside,
        "expected_districts": expected_k or k,
        "observed_districts": k,
        "total_population": total_pop,
        "population_floor": float(floor),
        "population_cap": float(cap),
        "violations": hard_rows,
        "product_written": True,
        "conformance_declared": hard_count == 0,
        **({"escalera_d268": relaj.resumen()} if not relaj.vacia else {}),
    }
    diagnostic_path = Path(out_diagnostic)
    diagnostic_path.parent.mkdir(parents=True, exist_ok=True)
    diagnostic_path.write_text(json.dumps(diagnostic, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"[Módulo 6] OK v7.2.3 K={k} rows={n_rows} pop={total_pop} hard={hard_count} fuera_12={outside} "
        f"catalog={out_catalog or '-'} composition={out_composition or '-'} districts={out_district_geo or '-'}"
    )


if __name__ == "__main__":
    main()
