#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
Módulo 02 — Construir adyacencias
VERSIÓN: 7.5.3
NOMBRE DE VERSIÓN: Lector de geodatos único con registro del lector usado
FECHA: 2026-12-18
ESTADO: candidato
QUÉ HACE: calcula adyacencias geométricas con umbral métrico explícito y aplica, opcionalmente, pasarelas topológicas declarativas auditables.
POR QUÉ ES SEPARADO: M02 define la relación territorial elemental; M03 solo audita el grafo resultante y los módulos posteriores no deben compensar una adyacencia mal construida.
CAMBIOS: 7.5.3 (auditoría; M-A8-18) — la lectura del GeoJSON de M01 pasa de la copia local `_gpd_read_file` (pyogrio → geopandas con
  pyogrio → geopandas, con `except Exception: pass`) a `ddd_core.lector_geodatos.leer_geodatos`: mismo lector (pyogrio) y mismos argumentos,
  pero cada lectura deja una línea en el registro con el lector usado y, si pyogrio cayó, el motivo. El GeoDataFrame leído, las aristas, su
  orden y los bytes del JSONL son los de 7.5.2; solo cambia la versión de la línea de log.
  7.5.2 (auditoría, comprobación de equivalencia del 18-12) — los textos de cada pasarela (`source`, `reason`…) se escriben
  en el JSONL tal como los declara el contrato: `load_params_yaml` resuelve como ruta cualquier cadena con «/» y M02 la copiaba con la ruta
  absoluta del checkout delante (19 contratos: la huella del JSONL y la del grafo de M03 dependían del directorio de ejecución). Las
  aristas, su orden y su número no cambian; solo cambia el texto de `source` (y de cualquier otro campo de texto de una pasarela que
  llevara «/»). Sin pasarelas, o con textos sin «/», los bytes del JSONL son los de 7.5.1.
  7.5.1 (auditoría P33; M-A2-08) — el JSONL de aristas se escribe a `<salida>.tmp` y se mueve con `os.replace`
  (`ddd_core.escritura_atomica`): una excepción a mitad de la escritura ya no deja un fichero parcial ni pisa el anterior. Las aristas, su
  orden y los bytes del JSONL son los de 7.5.0; solo cambia la versión de la línea de log.
  7.5.0 (T-666c) — M02 llama a `deslinde.entradas.normalizar_huecos` (ENTRADA_HUECO, P31) en los territorios
  continentales sin particiones físicas: une los componentes de cada provincia por los huecos más cortos ≤
  `TOLERANCIA_HUECO_M` (única, en Deslinde) y los escribe como `cartographic_gap`; uno ya declarado en el contrato no
  se duplica. Con la tolerancia sin activar (None, D-275: hasta medirla en los 71 territorios con su edición real)
  no se añade nada y la salida no cambia.
  7.4.0 (T-297, Deslinde 1.1) — cada arista geométrica lleva `shared_border_m`: la longitud (m, 3 decimales) de
  la intersección de los contornos en el CRS métrico de trabajo, la misma que ya decidía la adyacencia
  (`min_shared_border_m`); las pasarelas no la llevan. Qué aristas salen no cambia. Antes la clave D8 leía 0 en todas.
  7.3.3 — conserva todos los hits del índice espacial y los recorre en orden estable; max_candidates ya no elimina candidatos geométricos válidos.
MOTIVO: 7.5.3 — la auditoría del 18-12 (H-A8-11) halló la misma función de lectura copiada en M02, M03 y M06 con un `except Exception: pass`
  que dejaba caer el lector sin rastro: una divergencia de lector (tipo de columna, CRS) no constaba en ningún sitio.
  7.5.2 — un tercero que reproduce el motor en otra ruta debe obtener los mismos bytes en M02 y M03 (la comprobación de
  equivalencia del 18-12 encontró la ruta del checkout dentro de los datos de 19 territorios).
  7.5.1 — la auditoría del 18-12 (M-A2-08) pidió que ninguna salida de M01-M03 pueda quedar a medias.
  7.5.0 — D-266 punto 1 y D-275: un hueco del seccionado se repara con una sola regla declarada (P31), no con un
  enlace escrito en cada contrato; T-666b dejó la función sin conectar para invalidar la preparación una sola vez.
  7.4.0 — la frontera cortada de D8 (DESLINDE_1_0.md) y el recargo de frontera corta del ponderado necesitan la
  longitud por arista; M02 la calculaba y la descartaba (T-296).
  7.3.3 — el truncamiento por distancia entre centroides omitía fronteras reales fuera de los N candidatos más cercanos.
ANTERIOR: archivo/legacy/modulo02/02_construir_adyacencias_v7.5.2_20261218.py
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys
import zipfile
from pathlib import Path
from typing import Iterable, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import geopandas as gpd  # noqa: F401  (M02.gpd lo usan las pruebas; la lectura vive en ddd_core.lector_geodatos)

_DESLINDE = PROJECT_ROOT / "paquetes" / "deslinde" / "src"
if str(_DESLINDE) not in sys.path:
    sys.path.insert(0, str(_DESLINDE))

from deslinde import entradas as E  # noqa: E402  (ENTRADA_HUECO, P31; T-666c)
from ddd_core.config import load_params_yaml, module_cfg, require
from ddd_core.escritura_atomica import abrir_atomico
from ddd_core.lector_geodatos import leer_geodatos
from ddd_core.topology_preflight import validate_topology_accreditation_binding, validate_topology_bridges


def load_geojson_any(path_str):
    p = Path(path_str).expanduser().resolve()
    if not p.exists():
        raise FileNotFoundError(f"GeoJSON no encontrado: {p}")
    if p.suffix.lower() == ".zip" and p.name.lower().endswith(".geojson.zip"):
        with zipfile.ZipFile(p, "r") as z:
            members = [n for n in z.namelist() if n.lower().endswith((".geojson", ".json")) and not n.endswith("/")]
            if not members:
                raise ValueError(f"ZIP GeoJSON sin .geojson/.json: {p}")
            return leer_geodatos(io.BytesIO(z.read(members[0])), etiqueta=f"{p.name}!{members[0]}")
    return leer_geodatos(str(p))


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


def texto_declarado(valor, raiz: str):
    """Devuelve `valor` tal como lo declara el contrato. `ddd_core.config.load_params_yaml` resuelve como ruta contra la raíz del
    contrato cualquier cadena con «/» o con extensión conocida (también un texto libre como un `source`); aquí se quita la raíz
    de delante, de modo que lo escrito no dependa del directorio desde el que se ejecuta. Lo que no empieza por la raíz (una ruta
    absoluta declarada a propósito, un texto sin «/», un número) queda igual."""
    if not isinstance(valor, str) or not raiz:
        return valor
    prefijo = raiz.rstrip(os.sep) + os.sep
    if not valor.startswith(prefijo):
        return valor
    resto = valor[len(prefijo):]
    return resto.replace(os.sep, "/") if os.sep != "/" else resto


def pasarelas_declaradas(bridges, raiz: str) -> list[dict]:
    """Copia de las pasarelas aceptadas con todos sus textos tal como los declara el contrato (`texto_declarado`)."""
    return [{k: texto_declarado(v, raiz) for k, v in dict(b).items()} for b in bridges]


def write_edges_jsonl(geometric_edges, bridges, out_path, longitudes: dict | None = None):
    outp = Path(out_path)
    outp.parent.mkdir(parents=True, exist_ok=True)
    geom = {tuple(sorted((str(u), str(v)))) for u, v in geometric_edges if str(u) != str(v)}
    bridge_map = {(b["u"], b["v"]): b for b in bridges if (b["u"], b["v"]) not in geom}
    with abrir_atomico(outp, "w", encoding="utf-8") as f:
        for u, v in sorted(geom):
            edge = {"u": u, "v": v, "edge_type": "geometric"}
            if longitudes is not None:
                edge["shared_border_m"] = longitudes[(u, v)]
            f.write(json.dumps(edge, ensure_ascii=False) + "\n")
        for key in sorted(bridge_map):
            f.write(json.dumps(bridge_map[key], ensure_ascii=False) + "\n")
    return len(geom) + len(bridge_map), len(geom), len(bridge_map)


def huecos_normalizados(gdf, id_field, provincia: dict, geometric_edges, bridges, working_crs: str,
                        tolerancia_m) -> list[dict]:
    """P31 (ENTRADA_HUECO): aristas `cartographic_gap` que une la normalización de Deslinde con `tolerancia_m`, sobre
    el grafo de las aristas geométricas y las pasarelas aceptadas que no son huecos declarados. Una ya declarada como
    `cartographic_gap` no se repite. `tolerancia_m` None (sin activar) = ninguna."""
    if tolerancia_m is None:
        return []
    base = [(str(u), str(v)) for u, v in geometric_edges]
    base += [(str(b["u"]), str(b["v"])) for b in bridges if b.get("edge_type") != "cartographic_gap"]
    declarados = {tuple(sorted((str(b["u"]), str(b["v"])))) for b in bridges if b.get("edge_type") == "cartographic_gap"}
    g = gdf.to_crs(working_crs)
    nuevas = E.normalizar_huecos(dict(zip(g[id_field].astype(str), g.geometry)), provincia, base, float(tolerancia_m))
    return [e for e in nuevas if (e["u"], e["v"]) not in declarados]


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
    bridges = pasarelas_declaradas(bridges, str((cfg.get("_internal") or {}).get("root") or ""))

    fisicas = str(validation.get("hard_partition_mode") or "") == "physical_components" or bool(
        s4.get("hard_partition_lookup"))
    huecos = huecos_normalizados(
        gdf, id_field, {uid: u["province"] for uid, u in units.items()}, geometric, bridges, working_crs,
        E.TOLERANCIA_HUECO_M if (productive_continental and not fisicas) else None,
    )
    n, ng, nb = write_edges_jsonl(geometric, list(bridges) + huecos, out_edges, longitudes)
    print(
        f"[Módulo 2] OK v7.5.3 edges={n} geometric={ng} bridges={nb} gaps_p31={len(huecos)} "
        f"predicate={predicate} min_shared_border_m={min_shared} crs={working_crs} out={out_edges}"
    )


if __name__ == "__main__":
    main()
