#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
HERRAMIENTA: Medición de secciones multiparte
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Secciones con MultiPolygon por provincia (solo medición)
FECHA: 2026-12-18
ESTADO: candidato — auditoría P33 (M-A2-13).
QUÉ HACE: lee un seccionado (zip con shapefile o GeoJSON, shapefile, GeoJSON o GeoPackage) y, por provincia, cuenta las secciones, las que son
  `MultiPolygon`, el total de partes y, de cada sección con varias partes, el nº de partes y la distancia máxima entre ellas. Escribe un JSON
  determinista (claves y secciones ordenadas, distancias a 3 decimales, sin fechas ni rutas absolutas) en la salida estándar o en `--salida`.
POR QUÉ EXISTE: una sección con partes disjuntas es UN nodo del grafo (M03): «grafo conexo» no implica contigüidad geométrica. La auditoría del
  18-12 midió 9 de 218 secciones en Soria, 46 de 674 en Baleares y 15 de 4.518 en Madrid; esta herramienta lo hace repetible.
NO HACE: no cambia ninguna regla de contigüidad ni de adyacencia, no escribe en el motor ni en los contratos y no lee ningún contrato:
  esa regla es del propietario. Solo mide.
DEFINICIONES: `multipolygon` = secciones cuya geometría es de tipo MultiPolygon; `partes` = polígonos en total (un Polygon cuenta 1);
  `distancia_max_entre_partes_m` de una sección = el mayor, entre todos los pares de sus partes, de la distancia mínima entre las dos partes
  (0 si se tocan), en metros y en el CRS de la fuente, que debe ser proyectado y en metros.
USO: python motor/herramientas/auditar_secciones_multiparte.py --seccionado SECC.zip [--miembro SECC_CE_20250101.shp] [--provincias 42,07,28]
  [--campo-provincia CPRO] [--campo-seccion CUSEC] [--salida medida.json]
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: M-A2-13 de la auditoría del 18-12.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import os
import re
import sys
import zipfile
from pathlib import Path

ESQUEMA = "ddd.secciones-multiparte/1.0"
EXTENSIONES = (".shp", ".geojson", ".json", ".gpkg")
DEFINICIONES = {
    "multipolygon": "secciones cuya geometría es de tipo MultiPolygon",
    "partes": "polígonos en total (un Polygon cuenta 1, un MultiPolygon cuenta sus polígonos)",
    "distancia_max_entre_partes_m": "mayor, entre todos los pares de partes de la sección, de la distancia mínima entre las dos partes (m)",
}


def sha256_fichero(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as fh:
        for trozo in iter(lambda: fh.read(1 << 20), b""):
            h.update(trozo)
    return h.hexdigest()


def _fuente_ogr(ruta: Path, miembro: str | None) -> tuple[str, str | None]:
    """(cadena que entiende GDAL, miembro efectivo del zip): el fichero tal cual o `/vsizip/<zip>/<miembro>`."""
    if ruta.suffix.lower() != ".zip":
        return str(ruta), None
    with zipfile.ZipFile(ruta) as z:
        candidatos = sorted(n for n in z.namelist() if not n.endswith("/") and n.lower().endswith(EXTENSIONES))
    if miembro is None:
        if len(candidatos) != 1:
            raise SystemExit(f"auditar_secciones_multiparte: el zip tiene {len(candidatos)} capas posibles {candidatos}; indica --miembro")
        miembro = candidatos[0]
    elif miembro not in candidatos:
        raise SystemExit(f"auditar_secciones_multiparte: el zip no contiene {miembro!r} (hay {candidatos})")
    return f"/vsizip/{ruta.resolve()}/{miembro}", miembro


def leer_secciones(ruta, *, miembro=None, provincias=None, campo_provincia="CPRO"):
    """(GeoDataFrame del seccionado, miembro efectivo del zip); con `provincias` solo esas (filtro de atributo de GDAL, sin cargar el resto)."""
    import pyogrio
    ruta = Path(ruta)
    if not ruta.is_file():
        raise SystemExit(f"auditar_secciones_multiparte: no existe {ruta}")
    where = None
    if provincias:
        for p in provincias:
            if not re.fullmatch(r"[0-9A-Za-z]+", p):
                raise SystemExit(f"auditar_secciones_multiparte: código de provincia no válido: {p!r}")
        where = f"{campo_provincia} IN ({', '.join(repr(p) for p in provincias)})"
    fuente, miembro = _fuente_ogr(ruta, miembro)
    return pyogrio.read_dataframe(fuente, where=where), miembro


def _partes(geometria) -> list:
    import shapely
    return [] if geometria is None or geometria.is_empty else list(shapely.get_parts(geometria))


def distancia_maxima_entre_partes(partes) -> float:
    """El mayor, entre todos los pares de partes, de la distancia mínima entre las dos (0.0 si hay menos de dos)."""
    return max((a.distance(b) for a, b in itertools.combinations(partes, 2)), default=0.0)


def medir(gdf, *, campo_provincia="CPRO", campo_seccion="CUSEC") -> dict:
    """Medida por provincia de un GeoDataFrame de secciones (CRS proyectado en metros). Determinista."""
    for campo in (campo_provincia, campo_seccion):
        if campo not in gdf.columns:
            raise SystemExit(f"auditar_secciones_multiparte: la capa no tiene el campo {campo!r} (hay {sorted(map(str, gdf.columns))})")
    if gdf.crs is None or not gdf.crs.is_projected or any(str(a.unit_name).lower() not in ("metre", "meter") for a in gdf.crs.axis_info):
        raise SystemExit("auditar_secciones_multiparte: el seccionado debe estar en un CRS proyectado en metros "
                         f"(CRS_NO_METRICO: {gdf.crs}); las distancias en grados no valen")
    por_provincia: dict[str, dict] = {}
    for fila in sorted(gdf[[campo_provincia, campo_seccion, "geometry"]].itertuples(index=False), key=lambda f: (str(f[0]).strip(), str(f[1]).strip())):
        provincia, seccion, geometria = str(fila[0]).strip(), str(fila[1]).strip(), fila[2]
        medida = por_provincia.setdefault(provincia, {"secciones": 0, "multipolygon": 0, "partes": 0, "vacias": 0, "con_varias_partes": 0,
                                                       "distancia_max_entre_partes_m": 0.0, "secciones_multiparte": []})
        medida["secciones"] += 1
        partes = _partes(geometria)
        if not partes:
            medida["vacias"] += 1
            continue
        medida["partes"] += len(partes)
        medida["multipolygon"] += int(geometria.geom_type == "MultiPolygon")
        if len(partes) > 1:
            d = round(distancia_maxima_entre_partes(partes), 3)
            medida["con_varias_partes"] += 1
            medida["distancia_max_entre_partes_m"] = max(medida["distancia_max_entre_partes_m"], d)
            medida["secciones_multiparte"].append({"seccion": seccion, "partes": len(partes), "distancia_max_entre_partes_m": d})
    return {
        "provincias": {p: por_provincia[p] for p in sorted(por_provincia)},
        "total": {k: sum(m[k] for m in por_provincia.values()) for k in ("secciones", "multipolygon", "partes", "con_varias_partes")},
    }


def auditar(ruta, *, miembro=None, provincias=None, campo_provincia="CPRO", campo_seccion="CUSEC") -> dict:
    """Informe completo (esquema, fuente con su sha256, CRS, medida por provincia)."""
    ruta = Path(ruta)
    gdf, miembro = leer_secciones(ruta, miembro=miembro, provincias=provincias, campo_provincia=campo_provincia)
    informe = {
        "esquema": ESQUEMA,
        "definiciones": DEFINICIONES,
        "fuente": {"fichero": ruta.name, "miembro": miembro, "sha256": sha256_fichero(ruta)},
        "crs": gdf.crs.to_string() if gdf.crs is not None else None,
        "campo_provincia": campo_provincia,
        "campo_seccion": campo_seccion,
        "provincias_pedidas": sorted(provincias) if provincias else None,
    }
    informe.update(medir(gdf, campo_provincia=campo_provincia, campo_seccion=campo_seccion))
    return informe


def a_texto(informe: dict) -> str:
    return json.dumps(informe, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def escribir_atomico(destino, texto: str) -> None:
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_name(destino.name + ".tmp")
    try:
        parcial.write_text(texto, encoding="utf-8")
        os.replace(parcial, destino)
    finally:
        parcial.unlink(missing_ok=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Mide las secciones multiparte por provincia (solo medición).")
    ap.add_argument("--seccionado", required=True, help="zip, shapefile, GeoJSON o GeoPackage del seccionado")
    ap.add_argument("--miembro", help="capa dentro del zip si hay más de una")
    ap.add_argument("--provincias", help="códigos separados por comas (por defecto, todas)")
    ap.add_argument("--campo-provincia", default="CPRO")
    ap.add_argument("--campo-seccion", default="CUSEC")
    ap.add_argument("--salida", help="escribe el JSON aquí en vez de en la salida estándar")
    a = ap.parse_args(argv)
    provincias = [p.strip() for p in a.provincias.split(",") if p.strip()] if a.provincias else None
    texto = a_texto(auditar(a.seccionado, miembro=a.miembro, provincias=provincias,
                            campo_provincia=a.campo_provincia, campo_seccion=a.campo_seccion))
    if a.salida:
        escribir_atomico(a.salida, texto)
    else:
        sys.stdout.write(texto)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
