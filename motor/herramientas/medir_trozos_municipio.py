#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mide las secciones de un municipio en un seccionado del INE (solo lectura, T-784).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.1
NOMBRE DE VERSIÓN: Medida de trozos de un municipio
FECHA: 2026-12-10
ESTADO: candidato
MOTIVO: T-784 (D-299): confirmar qué sección de Alicante (03014) queda suelta en el seccionado 2012 (¿Tabarca?) y a qué sección costera
  del mismo municipio está más cerca, para declararla como topology_bridge con evidencia (como T-400).
ANTERIOR: archivo/legacy/herramientas/medir_trozos_municipio_v1.1.0_20261210.py
CAMBIOS: 1.1.1 — con `--provincia` imprime además UNA línea `MEDIDA_TROZOS {json}` por stderr: el paso de P00 vuelca la salida estándar al resumen del job (que la API no devuelve) y el stderr llega al log. Arregla el `\n` literal de estas notas.
  1.1.0 — `--provincia CPRO` (en lugar del municipio): mide todos los municipios de la provincia e imprime solo los que tienen trozos sueltos o CUSEC duplicados.
  1.0.1 — mide por polígono (una sección multipolígono cuenta por partes), une por borde compartido y avisa de CUSEC duplicados.
  1.0.0 — fichero nuevo. No escribe nada salvo la salida estándar; no cambia M01-M05.
USO: python motor/herramientas/medir_trozos_municipio.py SECCIONADO.zip (MUNICIPIO_5_CIFRAS | --provincia CPRO) [--sha256 HUELLA]
SALIDA: CUSEC duplicados, secciones (área, polígonos), componentes conexos del municipio y, de cada trozo suelto, su centroide,
  la sección más cercana (metros, EPSG:25830), los dos puntos y si comparte sección con el resto (parte de una multipolígono).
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
    """Mide POLÍGONO a polígono (una sección multipolígono cuenta por partes): une los que comparten borde y devuelve
    los componentes del municipio; de cada componente que no es el mayor, el polígono y la sección más cercanos del resto."""
    g = gdf[gdf[campo].astype(str).str[:5] == municipio].copy()
    if g.empty:
        raise SystemExit(f"MUNICIPIO_SIN_SECCIONES: {municipio}")
    ids = [str(x) for x in g[campo]]
    duplicados = sorted({i for i in ids if ids.count(i) > 1})
    g = g.to_crs(25830) if g.crs is not None else g
    wgs = g.to_crs(4326)
    partes = []  # (cusec, polígono 25830, polígono 4326)
    for k, i in enumerate(ids):
        for pa, pw in zip(getattr(g.geometry.iloc[k], "geoms", [g.geometry.iloc[k]]), getattr(wgs.geometry.iloc[k], "geoms", [wgs.geometry.iloc[k]])):
            partes.append((i, pa, pw))
    n = len(partes)
    raiz = list(range(n))

    def f(x):
        while raiz[x] != x:
            raiz[x] = raiz[raiz[x]]; x = raiz[x]
        return x
    for a in range(n):
        for b in range(a + 1, n):
            if partes[a][1].intersects(partes[b][1]) and partes[a][1].intersection(partes[b][1]).length > 0:
                raiz[f(a)] = f(b)
    comps: dict[int, list[int]] = {}
    for x in range(n):
        comps.setdefault(f(x), []).append(x)
    lista = sorted(comps.values(), key=lambda c: -sum(partes[x][1].area for x in c))
    por_seccion = {}
    for i, pa, pw in partes:
        d = por_seccion.setdefault(i, {"seccion": i, "area_km2": 0.0, "poligonos": 0})
        d["area_km2"] += pa.area / 1e6; d["poligonos"] += 1
    secciones = [{**d, "area_km2": round(d["area_km2"], 4)} for d in por_seccion.values()]
    componentes = []
    for c in lista:
        componentes.append({"secciones": sorted({partes[x][0] for x in c}), "poligonos": len(c), "area_km2": round(sum(partes[x][1].area for x in c) / 1e6, 4)})
    sueltos = []
    from shapely.ops import nearest_points
    resto = set(lista[0]) if lista else set()
    for c in lista[1:]:
        mejor = min((partes[x][1].distance(partes[y][1]), x, y) for x in c for y in resto)
        p, q = nearest_points(partes[mejor[1]][1], partes[mejor[2]][1])
        cen = partes[mejor[1]][2].centroid
        sueltos.append({"secciones": sorted({partes[x][0] for x in c}), "poligonos": len(c), "area_km2": componentes[lista.index(c)]["area_km2"],
                        "centroide_lon_lat": [round(cen.x, 6), round(cen.y, 6)], "mas_cercana": partes[mejor[2]][0], "distancia_m": round(mejor[0], 1),
                        "punto_trozo": [round(p.x, 1), round(p.y, 1)], "punto_cercana": [round(q.x, 1), round(q.y, 1)], "crs": "EPSG:25830",
                        "comparte_seccion_con_el_resto": sorted({partes[x][0] for x in c} & {partes[y][0] for y in resto})})
    return {"municipio": municipio, "cusec_duplicados": duplicados, "secciones": secciones, "componentes": componentes, "trozos_sueltos": sueltos}


def medir_provincia(gdf, cpro: str, campo: str = "CUSEC") -> dict:
    """Mide cada municipio de la provincia y devuelve solo los que tienen trozos sueltos o CUSEC duplicados."""
    munis = sorted({str(x)[:5] for x in gdf[campo] if str(x)[:2] == cpro})
    res = [r for r in (medir(gdf, m, campo) for m in munis) if r["trozos_sueltos"] or r["cusec_duplicados"]]
    return {"provincia": cpro, "municipios_medidos": len(munis), "con_trozos_sueltos_o_duplicados": res}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("zip"); ap.add_argument("municipio", nargs="?"); ap.add_argument("--provincia"); ap.add_argument("--sha256")
    a = ap.parse_args(argv)
    if bool(a.municipio) == bool(a.provincia):
        print("ERROR: indica un municipio o --provincia", file=sys.stderr); return 2
    if a.sha256 and sha256_de(a.zip) != a.sha256:
        print("ERROR sha256 del seccionado distinto del esperado", file=sys.stderr); return 1
    import json
    import geopandas as gpd
    g = gpd.read_file(f"zip://{a.zip}")
    r = medir_provincia(g, a.provincia) if a.provincia else medir(g, a.municipio)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    if a.provincia:
        print("MEDIDA_TROZOS " + json.dumps(r, ensure_ascii=False, separators=(",", ":")), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
