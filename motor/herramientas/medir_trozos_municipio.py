#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mide las secciones de un municipio en un seccionado del INE (solo lectura, T-784).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Medida de trozos de un municipio
FECHA: 2026-12-10
ESTADO: candidato
MOTIVO: T-784 (D-299): confirmar qué sección de Alicante (03014) queda suelta en el seccionado 2012 (¿Tabarca?) y a qué sección costera
  del mismo municipio está más cerca, para declararla como topology_bridge con evidencia (como T-400).
CAMBIOS: 1.0.0 — fichero nuevo. No escribe nada salvo la salida estándar; no cambia M01-M05.
USO: python motor/herramientas/medir_trozos_municipio.py SECCIONADO.zip MUNICIPIO_5_CIFRAS [--sha256 HUELLA]
SALIDA: por sección del municipio: id, área (km²), centroide (lon, lat), nº de polígonos y si toca a otra sección del municipio;
  y, para cada trozo sin vecinas del municipio, la sección más cercana (distancia en metros, EPSG:25830 o 3035) y los dos puntos.
"""
from __future__ import annotations

import argparse
import hashlib
import sys


def sha256_de(ruta: str) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def medir(gdf, municipio: str, campo: str = "CUSEC") -> dict:
    """Devuelve filas por sección del municipio y, por cada sección sin vecina (borde compartido), la más cercana."""
    from shapely.ops import nearest_points
    g = gdf[gdf[campo].astype(str).str[:5] == municipio].copy()
    if g.empty:
        raise SystemExit(f"MUNICIPIO_SIN_SECCIONES: {municipio}")
    g = g.to_crs(25830) if g.crs is not None else g
    wgs = g.to_crs(4326)
    ids = list(g[campo].astype(str))
    geoms = list(g.geometry)
    vecinas = {i: [] for i in ids}
    for a in range(len(ids)):
        for b in range(a + 1, len(ids)):
            if geoms[a].intersects(geoms[b]) and geoms[a].intersection(geoms[b]).length > 0:
                vecinas[ids[a]].append(ids[b]); vecinas[ids[b]].append(ids[a])
    filas = []
    for k, i in enumerate(ids):
        c = wgs.geometry.iloc[k].centroid
        filas.append({"seccion": i, "area_km2": round(geoms[k].area / 1e6, 4), "centroide_lon": round(c.x, 6), "centroide_lat": round(c.y, 6),
                      "poligonos": len(getattr(geoms[k], "geoms", [geoms[k]])), "vecinas_del_municipio": len(vecinas[i])})
    sueltas = []
    for k, i in enumerate(ids):
        if vecinas[i]:
            continue
        mejor = min(((geoms[k].distance(geoms[j]), ids[j], j) for j in range(len(ids)) if j != k))
        p, q = nearest_points(geoms[k], geoms[mejor[2]])
        sueltas.append({"seccion": i, "mas_cercana": mejor[1], "distancia_m": round(mejor[0], 1),
                        "punto_seccion": [round(p.x, 1), round(p.y, 1)], "punto_cercana": [round(q.x, 1), round(q.y, 1)], "crs": "EPSG:25830"})
    return {"municipio": municipio, "secciones": filas, "sin_vecinas_en_el_municipio": sueltas}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("zip"); ap.add_argument("municipio"); ap.add_argument("--sha256")
    a = ap.parse_args(argv)
    if a.sha256 and sha256_de(a.zip) != a.sha256:
        print("ERROR sha256 del seccionado distinto del esperado", file=sys.stderr); return 1
    import json
    import geopandas as gpd
    r = medir(gpd.read_file(f"zip://{a.zip}"), a.municipio)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
