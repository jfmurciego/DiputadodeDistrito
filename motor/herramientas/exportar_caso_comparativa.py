#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: exportador del caso de la comparativa canónico, GerryChain y redist (T-777)
VERSIÓN: 1.1.0
NOMBRE DE VERSIÓN: Exportador de caso de comparativa
FECHA: 2026-12-12
ESTADO: candidato (solo lectura; lee un estado M06 ya extraído de un run y no escribe en R2 ni en main)
CAMBIOS: 1.1.0 — el estado de una campaña trae el grafo P23 en `cache/` y puede repetirlo bajo `run/`: varias copias con el mismo sha256 valen como una; con contenido distinto sigue siendo un error. 1.0.0 — fichero nuevo.
MOTIVO: T-777: la comparativa (`comparativa_smc_gerrychain.py`) trabaja sobre un caso JSON; este paso lo saca del estado de un run.
ANTERIOR: archivo/legacy/herramientas/exportar_caso_comparativa_v1.0.0_20261211.py
USO: python motor/herramientas/exportar_caso_comparativa.py --territorio aut02 --estado DIR --salida caso.json
       [--candidato canonico] [--tolerancia 0.05]
QUÉ HACE: del estado M06 extraído (`producto_r2.py bajar`) toma el grafo P23 (`*_m03_grafo.json`: nodos con `pop`, aristas
  `u`, `v`), la composición del candidato pedido de la competición del P30 (por defecto el canónico) y la tolerancia del
  contrato del territorio (`validation.target_tolerance_ratio`; `--tolerancia` la sustituye). Cada sección es un nodo y su
  municipio son los cinco primeros dígitos de la clave de sección (CUSEC). K es el número de distritos de la composición.
  Falla cerrado si falta el grafo, si hay más de uno, o si la composición no cubre exactamente los nodos del grafo.
LÍMITE: los nodos son secciones y no las unidades indivisibles `ddd_unit_id` de M04: la comparativa mide cuántos municipios
  parte cada método, pero GerryChain y redist no parten de la disciplina municipal.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import comparar_particion_p30 as cp


class ErrorExportacion(Exception):
    pass


def _unico(estado: Path, patron: str) -> Path:
    hallados = sorted(Path(estado).rglob(patron))
    if len({hashlib.sha256(h.read_bytes()).hexdigest() for h in hallados}) == 1:
        return hallados[0]
    if len(hallados) != 1:
        raise ErrorExportacion(f"COMPARATIVA_ESTADO_INCOMPLETO: {len(hallados)} ficheros «{patron}» bajo {estado} (se espera uno)")
    return hallados[0]


def leer_grafo(ruta: Path) -> tuple[dict[str, int], list[list[str]]]:
    g = json.loads(Path(ruta).read_text(encoding="utf-8"))
    pob = {cp.clave_seccion(n["id"]): int(n["pop"]) for n in g["nodes"]}
    aristas = []
    for e in g["edges"]:
        u, v = cp.clave_seccion(e["u"]), cp.clave_seccion(e["v"])
        if u in pob and v in pob and u != v:
            aristas.append(sorted([u, v]))
    return pob, sorted(map(list, {tuple(a) for a in aristas}))


def tolerancia_del_contrato(territorio: str, raiz: Path = cp.ROOT) -> float:
    import yaml  # noqa: PLC0415

    ruta = cp.raiz_motor(Path(raiz)) / "territorios" / territorio / "config" / f"{territorio}_2025.yaml"
    if not ruta.is_file():
        raise ErrorExportacion(f"COMPARATIVA_SIN_CONTRATO: {ruta}")
    val = (yaml.safe_load(ruta.read_text(encoding="utf-8")) or {}).get("validation") or {}
    if "target_tolerance_ratio" not in val:
        raise ErrorExportacion(f"COMPARATIVA_SIN_TOLERANCIA: {ruta} no declara validation.target_tolerance_ratio")
    return float(val["target_tolerance_ratio"])


def exportar(territorio: str, estado: Path, candidato: str = "canonico", tolerancia: float | None = None,
             raiz: Path = cp.ROOT) -> dict:
    pob, aristas = leer_grafo(_unico(estado, "*_m03_grafo.json"))
    json_comp, comp = cp.localizar_competicion(estado)
    elegido = cp.elegir(comp, [candidato])
    if len(elegido) != 1:
        raise ErrorExportacion(f"COMPARATIVA_CANDIDATO_AMBIGUO: «{candidato}» da {len(elegido)} candidatos")
    asig, _ = cp.leer_composicion(cp.composicion_candidato(json_comp, elegido[0]))
    if set(asig) != set(pob):
        raise ErrorExportacion(f"COMPARATIVA_COMPOSICION_NO_CUBRE_EL_GRAFO: {len(set(asig) ^ set(pob))} secciones difieren")
    return {
        "id": f"{territorio}-{candidato}",
        "k": len(set(asig.values())),
        "tolerancia": tolerancia if tolerancia is not None else tolerancia_del_contrato(territorio, raiz),
        "nodos": [{"id": s, "poblacion": pob[s], "municipio": s[:5]} for s in sorted(pob)],
        "aristas": aristas,
        "canonico": {s: asig[s] for s in sorted(asig)},
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("USO:")[0])
    ap.add_argument("--territorio", required=True)
    ap.add_argument("--estado", type=Path, required=True)
    ap.add_argument("--salida", type=Path, required=True)
    ap.add_argument("--candidato", default="canonico")
    ap.add_argument("--tolerancia", type=float)
    a = ap.parse_args(argv)
    try:
        caso = exportar(a.territorio, a.estado, a.candidato, a.tolerancia)
    except (ErrorExportacion, cp.ErrorComparacion) as exc:
        print(f"::error::{exc}")
        return 2
    a.salida.parent.mkdir(parents=True, exist_ok=True)
    a.salida.write_text(json.dumps(caso, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    print(f"CASO {caso['id']} k={caso['k']} nodos={len(caso['nodos'])} aristas={len(caso['aristas'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
