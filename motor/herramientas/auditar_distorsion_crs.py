#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
HERRAMIENTA: Medición de la distorsión del CRS de trabajo de M02
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: CRS de trabajo frente a la UTM local (solo medición)
FECHA: 2026-12-18
ESTADO: candidato — auditoría P40 (M-A2-19).
QUÉ HACE: por provincia, construye las aristas de M02 (la misma `iter_edges` y el mismo predicado `contact`) dos veces, en el `working_crs` del
  contrato (EPSG:3035 en los contratos de Congreso) y en una proyección local de referencia (UTM de la zona del centro del rectángulo
  envolvente: ETRS89 EPSG:25828-25838 en las zonas 28-38 norte, WGS84 EPSG:326xx/327xx fuera de ellas; o la que se indique) y compara:
  nº de aristas con `shared_border_m` >= umbral, aristas que cambian de CRS a CRS (con su longitud en los dos), aristas cuya frontera queda a
  menos de `--margen` (5 % por defecto) del umbral en cualquiera de los dos CRS, y la razón de longitudes en las aristas comunes. Añade los
  componentes del grafo geométrico (sin puentes) y la distancia mínima entre cada par de componentes (huecos cartográficos reales: la base de
  la activación de P31). JSON determinista (claves ordenadas, 3 decimales, sin fechas ni rutas absolutas) en la salida estándar o en `--salida`.
POR QUÉ EXISTE: la auditoría del 18-12 (H-A2-18) midió que en Canarias el CRS de trabajo deforma los bordes hasta +3,7 % y que Santa Cruz de
  Tenerife da 1.789 aristas con EPSG:3035 y 1.791 con UTM 28 (Las Palmas 1.895 en ambas; Madrid tiene 3 aristas con borde entre 0,9 y 1,1 m con un
  umbral de 1,0 m). Esta herramienta lo hace repetible para cualquier territorio.
NO HACE: no cambia el `working_crs` ni el umbral de 1 m (decisión del propietario), no escribe en el motor ni en los contratos y no sustituye a
  M02: solo mide. Los componentes son los del grafo geométrico, sin los puentes del contrato ni las aristas de P31.
USO: python motor/herramientas/auditar_distorsion_crs.py --seccionado SECC.zip [--miembro SECC_CE_20250101.shp] --provincias 35,38,28
  [--contrato motor/territorios/nac38/config/nac38_2025.yaml | --crs-trabajo EPSG:3035 --umbral-m 1.0] [--crs-referencia EPSG:25828]
  [--margen 0.05] [--campo-provincia CPRO] [--campo-seccion CUSEC] [--salida medida.json]
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: M-A2-19 de la auditoría del 18-12.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import argparse
import importlib.util
import itertools
import json
import os
import sys
from pathlib import Path

RAIZ_MOTOR = Path(__file__).resolve().parents[1]
if str(RAIZ_MOTOR) not in sys.path:
    sys.path.insert(0, str(RAIZ_MOTOR))

from herramientas.auditar_secciones_multiparte import leer_secciones, sha256_fichero  # noqa: E402

ESQUEMA = "ddd.distorsion-crs/1.0"
MAX_COMPONENTES_CON_DISTANCIA = 40
DEFINICIONES = {
    "aristas": "pares de secciones con `shared_border_m` >= umbral según M02 (predicado, solape máximo, buffer y simplify del contrato)",
    "cambian": "aristas presentes en un CRS y ausentes en el otro, con la frontera compartida que tienen en cada uno (null si ni siquiera hay contacto)",
    "cerca_umbral": "pares en contacto cuya frontera compartida está a menos de `margen` x umbral del umbral en cualquiera de los dos CRS",
    "razon_longitud": "frontera en el CRS de trabajo / frontera en el CRS de referencia - 1, en las aristas comunes",
    "componentes": "componentes conexas del grafo geométrico (aristas con frontera >= umbral, sin puentes ni P31) en el CRS de referencia",
}


def cargar_m02():
    """El propio módulo 02 del motor (sus `iter_edges` y `_shared_if_ok`), no una copia."""
    spec = importlib.util.spec_from_file_location("ddd_m02_distorsion", RAIZ_MOTOR / "modulos" / "02_construir_adyacencias.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def crs_utm_local(lon: float, lat: float) -> str:
    """UTM de la zona de (lon, lat): ETRS89 (EPSG:25828-25838) en las zonas 28-38 norte; WGS84 (EPSG:326xx / 327xx) en el resto."""
    zona = int((lon + 180.0) // 6.0) % 60 + 1
    if lat >= 0 and 28 <= zona <= 38:
        return f"EPSG:{25800 + zona}"
    return f"EPSG:{(32600 if lat >= 0 else 32700) + zona}"


def crs_referencia_local(gdf) -> str:
    """UTM local del centro del rectángulo envolvente del seccionado."""
    from pyproj import Transformer
    minx, miny, maxx, maxy = gdf.total_bounds
    lon, lat = Transformer.from_crs(gdf.crs, "EPSG:4326", always_xy=True).transform((minx + maxx) / 2.0, (miny + maxy) / 2.0)
    return crs_utm_local(lon, lat)


def _es_metrico(crs) -> bool:
    return crs is not None and crs.is_projected and all(str(a.unit_name).lower() in ("metre", "meter") for a in crs.axis_info)


def contactos(m02, gdf, campo, crs, *, predicado, umbral, max_solape, buffer_m, simplify_m):
    """(aristas, contactos) en `crs`: {par: frontera} con frontera >= umbral (como M02) y {par: frontera} de todo contacto (umbral 0)."""
    aristas, todos = {}, {}
    list(m02.iter_edges(gdf, campo, predicado, umbral, max_solape, buffer_m, simplify_m, 0, 0, crs, aristas))
    list(m02.iter_edges(gdf, campo, predicado, 0.0, max_solape, buffer_m, simplify_m, 0, 0, crs, todos))
    return aristas, todos


def componentes(ids, aristas):
    padre = {i: i for i in ids}

    def raiz(x):
        while padre[x] != x:
            padre[x] = padre[padre[x]]
            x = padre[x]
        return x

    for u, v in aristas:
        padre[raiz(u)] = raiz(v)
    grupos = {}
    for i in sorted(ids):
        grupos.setdefault(raiz(i), []).append(i)
    return sorted(grupos.values(), key=lambda g: (-len(g), g[0]))


def distancias_entre_componentes(gdf_ref, campo, grupos):
    """Distancia mínima (m) entre cada par de componentes, en el CRS métrico de `gdf_ref`; vacío con menos de dos o más de MAX."""
    if not 2 <= len(grupos) <= MAX_COMPONENTES_CON_DISTANCIA:
        return []
    import shapely
    geom = gdf_ref.assign(**{campo: gdf_ref[campo].astype(str)}).set_index(campo).geometry
    unidas = [shapely.union_all([geom[i] for i in g]) for g in grupos]
    filas = []
    for (a, ga), (b, gb) in itertools.combinations(enumerate(grupos), 2):
        filas.append({"a": ga[0], "b": gb[0], "secciones_a": len(ga), "secciones_b": len(gb),
                      "distancia_m": round(float(unidas[a].distance(unidas[b])), 3)})
    return sorted(filas, key=lambda f: (f["distancia_m"], f["a"], f["b"]))


def medir_provincia(m02, gdf, campo, crs_trabajo, crs_ref, *, predicado="contact", umbral=1.0, margen=0.05,
                    max_solape=1.0, buffer_m=0.0, simplify_m=0.0) -> dict:
    """Medida de un conjunto de secciones (una provincia) entre `crs_trabajo` y `crs_ref`. Determinista."""
    gdf = gdf.copy()
    gdf[campo] = gdf[campo].astype(str)
    opciones = dict(predicado=predicado, umbral=umbral, max_solape=max_solape, buffer_m=buffer_m, simplify_m=simplify_m)
    aristas_t, todos_t = contactos(m02, gdf, campo, crs_trabajo, **opciones)
    aristas_r, todos_r = contactos(m02, gdf, campo, crs_ref, **opciones)
    solo_t, solo_r = sorted(set(aristas_t) - set(aristas_r)), sorted(set(aristas_r) - set(aristas_t))
    comunes = sorted(set(aristas_t) & set(aristas_r))
    razones = [aristas_t[k] / aristas_r[k] - 1.0 for k in comunes if aristas_r[k] > 0]

    def fila(par, **extra):
        return {"u": par[0], "v": par[1], **extra}

    cambian = ([fila(k, solo_en="trabajo", frontera_trabajo_m=aristas_t[k], frontera_referencia_m=todos_r.get(k)) for k in solo_t]
               + [fila(k, solo_en="referencia", frontera_trabajo_m=todos_t.get(k), frontera_referencia_m=aristas_r[k]) for k in solo_r])
    cerca = []
    for k in sorted(set(todos_t) | set(todos_r)):
        t, r = todos_t.get(k), todos_r.get(k)
        if any(x is not None and abs(x - umbral) <= margen * umbral for x in (t, r)):
            cerca.append(fila(k, frontera_trabajo_m=t, frontera_referencia_m=r))
    grupos = componentes(list(gdf[campo]), aristas_r)
    gdf_ref = gdf.to_crs(crs_ref)
    return {
        "secciones": int(len(gdf)),
        "aristas": {"trabajo": len(aristas_t), "referencia": len(aristas_r), "comunes": len(comunes),
                    "solo_trabajo": len(solo_t), "solo_referencia": len(solo_r)},
        "cambian": cambian,
        "cerca_umbral": cerca,
        "razon_longitud": ({"media": round(sum(razones) / len(razones), 5), "maxima": round(max(razones), 5), "minima": round(min(razones), 5)}
                           if razones else None),
        "componentes": {"n": len(grupos), "tamanos": [len(g) for g in grupos],
                        "distancias_entre_componentes": distancias_entre_componentes(gdf_ref, campo, grupos)},
    }


def parametros_del_contrato(ruta) -> dict:
    """`working_crs`, `min_shared_border_m` y demás parámetros de M02 de un contrato (solo lectura)."""
    import yaml
    datos = yaml.safe_load(Path(ruta).read_text(encoding="utf-8")) or {}
    m02 = ((datos.get("modulos") or {}).get("modulo_02_construir_adyacencias") or {})
    return {"crs_trabajo": str(m02.get("working_crs") or ""), "umbral": float(m02.get("min_shared_border_m", 1.0)),
            "predicado": str(m02.get("predicate") or "contact"), "max_solape": float(m02.get("max_precision_overlap_area_m2", 1.0)),
            "buffer_m": float(m02.get("buffer_m", 0.0)), "simplify_m": float(m02.get("simplify_m", 0.0))}


def medir(gdf, *, campo_provincia="CPRO", campo_seccion="CUSEC", crs_trabajo="EPSG:3035", crs_referencia=None, **opciones) -> dict:
    """Medida por provincia de un GeoDataFrame de secciones en cualquier CRS con definición (se reproyecta en cada pasada)."""
    for campo in (campo_provincia, campo_seccion):
        if campo not in gdf.columns:
            raise SystemExit(f"auditar_distorsion_crs: la capa no tiene el campo {campo!r} (hay {sorted(map(str, gdf.columns))})")
    if gdf.crs is None:
        raise SystemExit("auditar_distorsion_crs: el seccionado no declara CRS")
    m02 = cargar_m02()
    resultado = {}
    for provincia in sorted({str(p).strip() for p in gdf[campo_provincia]}):
        parte = gdf[gdf[campo_provincia].astype(str).str.strip() == provincia]
        ref = crs_referencia or crs_referencia_local(parte)
        for nombre, crs in (("crs_trabajo", crs_trabajo), ("crs_referencia", ref)):
            from pyproj import CRS
            if not _es_metrico(CRS.from_user_input(crs)):
                raise SystemExit(f"auditar_distorsion_crs: {nombre} {crs} no es proyectado en metros (CRS_NO_METRICO)")
        medida = medir_provincia(m02, parte, campo_seccion, crs_trabajo, ref, **opciones)
        resultado[provincia] = {"crs_trabajo": crs_trabajo, "crs_referencia": ref, **medida}
    return resultado


def auditar(ruta, *, miembro=None, provincias=None, campo_provincia="CPRO", campo_seccion="CUSEC", contrato=None,
            crs_trabajo=None, crs_referencia=None, umbral=None, margen=0.05) -> dict:
    ruta = Path(ruta)
    gdf, miembro = leer_secciones(ruta, miembro=miembro, provincias=provincias, campo_provincia=campo_provincia)
    parametros = parametros_del_contrato(contrato) if contrato else {}
    if crs_trabajo:
        parametros["crs_trabajo"] = crs_trabajo
    if umbral is not None:
        parametros["umbral"] = float(umbral)
    parametros.setdefault("crs_trabajo", "EPSG:3035")
    parametros.setdefault("umbral", 1.0)
    if not parametros["crs_trabajo"]:
        raise SystemExit("auditar_distorsion_crs: el contrato no declara working_crs; indica --crs-trabajo")
    opciones = {k: v for k, v in parametros.items() if k in ("predicado", "max_solape", "buffer_m", "simplify_m")}
    por_provincia = medir(gdf, campo_provincia=campo_provincia, campo_seccion=campo_seccion, crs_trabajo=parametros["crs_trabajo"],
                          crs_referencia=crs_referencia, umbral=parametros["umbral"], margen=margen, **opciones)
    return {
        "esquema": ESQUEMA,
        "definiciones": DEFINICIONES,
        "fuente": {"fichero": ruta.name, "miembro": miembro, "sha256": sha256_fichero(ruta), "crs": gdf.crs.to_string()},
        "parametros": {"umbral_m": parametros["umbral"], "margen": margen, "crs_trabajo": parametros["crs_trabajo"],
                       "predicado": parametros.get("predicado", "contact"), "contrato": Path(contrato).name if contrato else None},
        "provincias": por_provincia,
    }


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
    ap = argparse.ArgumentParser(description="Mide la distorsión del CRS de trabajo de M02 frente a la UTM local (solo medición).")
    ap.add_argument("--seccionado", required=True, help="zip, shapefile, GeoJSON o GeoPackage del seccionado")
    ap.add_argument("--miembro", help="capa dentro del zip si hay más de una")
    ap.add_argument("--provincias", required=True, help="códigos separados por comas")
    ap.add_argument("--contrato", help="contrato del que leer working_crs, min_shared_border_m y el predicado de M02")
    ap.add_argument("--crs-trabajo", help="CRS de trabajo (por defecto el del contrato; si no hay contrato, EPSG:3035)")
    ap.add_argument("--crs-referencia", help="CRS local de referencia (por defecto, la UTM de la zona de cada provincia)")
    ap.add_argument("--umbral-m", type=float, help="umbral de frontera compartida en metros (por defecto el del contrato, o 1,0)")
    ap.add_argument("--margen", type=float, default=0.05, help="fracción del umbral que cuenta como «cerca» (0,05 = 5 %%)")
    ap.add_argument("--campo-provincia", default="CPRO")
    ap.add_argument("--campo-seccion", default="CUSEC")
    ap.add_argument("--salida", help="escribe el JSON aquí en vez de en la salida estándar")
    a = ap.parse_args(argv)
    provincias = [p.strip() for p in a.provincias.split(",") if p.strip()]
    texto = a_texto(auditar(a.seccionado, miembro=a.miembro, provincias=provincias, campo_provincia=a.campo_provincia,
                            campo_seccion=a.campo_seccion, contrato=a.contrato, crs_trabajo=a.crs_trabajo,
                            crs_referencia=a.crs_referencia, umbral=a.umbral_m, margen=a.margen))
    if a.salida:
        escribir_atomico(a.salida, texto)
    else:
        sys.stdout.write(texto)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
