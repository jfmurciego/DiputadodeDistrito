#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: comparativa del plan canónico con GerryChain (ReCom) y redist (SMC) sobre el mismo caso (T-777)
VERSIÓN: 1.1.0
NOMBRE DE VERSIÓN: Comparativa SMC y GerryChain
FECHA: 2026-12-12
ESTADO: candidato (banco de comparación para el artículo, D-73 y D-86; no es ruta de producción y no escribe en main ni en R2)
CAMBIOS: 1.1.0 — el plan de ReCom se leía mal (se iteraba sobre los distritos y no sobre los nodos, y salía «no es partición válida»); si GerryChain no puede arrancar (K=1, canónico fuera de tolerancia) o no avanza, la fila sale NO_DISPONIBLE con el motivo en vez de abortar. 1.0.0 — fichero nuevo.
MOTIVO: T-777: comparar, con las mismas unidades, el mismo K y la misma tolerancia, el plan canónico con una cadena ReCom de
  GerryChain y con SMC de redist (R), y juzgar los tres con el mismo medidor.
ANTERIOR: ninguna (fichero nuevo)
USO: python motor/herramientas/comparativa_smc_gerrychain.py caso.json --salida DIR [--pasos 2000] [--simulaciones 100]
       [--semilla 1] [--sin-redist] [--rscript Rscript]
CASO (JSON): {"id", "k", "tolerancia" (fracción, p. ej. 0.05), "nodos": [{"id", "poblacion", "municipio"}],
  "aristas": [[u, v], ...], "canonico": {id_nodo: distrito}}. Un nodo es una unidad indivisible (`ddd_unit_id`); el
  municipio sirve solo para contar municipios partidos.
MEDIDAS (las mismas para los tres planes): distritos, contigüidad de cada distrito, desvío máximo respecto al objetivo
  (población total / K), distritos fuera de tolerancia y municipios partidos. No se mide naturalidad ni compacidad.
SALIDA: `COMPARATIVA.json` y `COMPARATIVA.md`. Si redist no está disponible (sin R) la fila sale «NO_DISPONIBLE» con el
  motivo; no es un fallo. Sale con 1 si un método que sí se ejecutó devuelve un plan que no es una partición de K distritos.
"""
from __future__ import annotations

import argparse
import csv
import functools
import json
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict, deque
from pathlib import Path

R_SCRIPT = Path(__file__).with_name("redist_smc.R")


def cargar_caso(ruta: Path) -> dict:
    caso = json.loads(Path(ruta).read_text(encoding="utf-8"))
    for clave in ("id", "k", "tolerancia", "nodos", "aristas", "canonico"):
        if clave not in caso:
            raise SystemExit(f"COMPARATIVA_CASO_INCOMPLETO: falta «{clave}»")
    ids = {n["id"] for n in caso["nodos"]}
    if set(caso["canonico"]) != ids:
        raise SystemExit("COMPARATIVA_CASO_INCOMPLETO: el plan canónico no cubre exactamente los nodos")
    for u, v in caso["aristas"]:
        if u not in ids or v not in ids:
            raise SystemExit(f"COMPARATIVA_CASO_INCOMPLETO: arista con nodo desconocido ({u}, {v})")
    return caso


def _vecinos(caso: dict) -> dict:
    vec = defaultdict(set)
    for u, v in caso["aristas"]:
        vec[u].add(v)
        vec[v].add(u)
    return vec


def _conexo(nodos: list, vec: dict) -> bool:
    if not nodos:
        return False
    dentro = set(nodos)
    visto = {nodos[0]}
    cola = deque([nodos[0]])
    while cola:
        for w in vec[cola.popleft()] & dentro:
            if w not in visto:
                visto.add(w)
                cola.append(w)
    return visto == dentro


def medir(caso: dict, plan: dict) -> dict:
    """Medidor común. `plan` asigna un distrito a cada nodo."""
    ids = {n["id"] for n in caso["nodos"]}
    if set(plan) != ids:
        return {"particion_valida": False, "motivo": "el plan no cubre exactamente los nodos"}
    pob = {n["id"]: float(n["poblacion"]) for n in caso["nodos"]}
    mun = {n["id"]: n.get("municipio") for n in caso["nodos"]}
    distritos = defaultdict(list)
    for nodo, d in plan.items():
        distritos[d].append(nodo)
    objetivo = sum(pob.values()) / caso["k"]
    vec = _vecinos(caso)
    desvios = {d: abs(sum(pob[n] for n in ns) / objetivo - 1) for d, ns in distritos.items()}
    por_municipio = defaultdict(set)
    for nodo, d in plan.items():
        if mun[nodo] is not None:
            por_municipio[mun[nodo]].add(d)
    return {
        "particion_valida": len(distritos) == caso["k"],
        "distritos": len(distritos),
        "contiguo": all(_conexo(ns, vec) for ns in distritos.values()),
        "desvio_maximo": round(max(desvios.values()), 6),
        "fuera_de_tolerancia": sum(1 for x in desvios.values() if x > caso["tolerancia"] + 1e-12),
        "municipios_partidos": sum(1 for s in por_municipio.values() if len(s) > 1),
    }


def ejecutar_gerrychain(caso: dict, pasos: int, semilla: int, cadena=None) -> dict:
    """Cadena ReCom desde el plan canónico. `cadena` (inyectable en pruebas) recibe (caso, pasos, semilla) y devuelve un plan."""
    if cadena is not None:
        return cadena(caso, pasos, semilla)
    try:
        import random
        import networkx as nx
        from gerrychain import MarkovChain, Partition, Graph
        from gerrychain.accept import always_accept
        from gerrychain.constraints import within_percent_of_ideal_population
        from gerrychain.proposals import recom
        from gerrychain.updaters import Tally
    except ImportError as exc:
        raise SystemExit(f"COMPARATIVA_SIN_GERRYCHAIN: {exc}")
    random.seed(semilla)
    g = nx.Graph()
    for n in caso["nodos"]:
        g.add_node(n["id"], pop=float(n["poblacion"]))
    g.add_edges_from(map(tuple, caso["aristas"]))
    graph = Graph.from_networkx(g)
    inicial = Partition(graph, caso["canonico"], {"pop": Tally("pop", alias="pop")})
    objetivo = sum(float(n["poblacion"]) for n in caso["nodos"]) / caso["k"]
    propuesta = functools.partial(recom, pop_col="pop", pop_target=objetivo, epsilon=caso["tolerancia"])
    if caso["k"] < 2:
        return {"no_disponible": "K=1: no hay nada que repartir"}
    try:
        cad = MarkovChain(propuesta, [within_percent_of_ideal_population(inicial, caso["tolerancia"], pop_key="pop")],
                          always_accept, inicial, total_steps=pasos)
    except ValueError as exc:
        return {"no_disponible": f"el plan canónico no cumple la tolerancia de GerryChain: {str(exc)[-160:]}"}
    try:
        ultimo = inicial
        for ultimo in cad:
            pass
    except Exception as exc:  # ReCom sin movimiento posible
        return {"no_disponible": f"ReCom no avanza: {type(exc).__name__}"}
    # GerryChain 1.x indexa la asignación por posición del nodo en el grafo, no por su identificador.
    return {nodo: ultimo.assignment.mapping[i] for i, nodo in enumerate(graph.nodes)}


def ejecutar_redist(caso: dict, simulaciones: int, semilla: int, rscript: str = "Rscript") -> dict:
    """SMC de redist por Rscript. Devuelve un plan, o {"no_disponible": motivo} si no hay R o el paquete."""
    exe = shutil.which(rscript)
    if exe is None:
        return {"no_disponible": f"sin {rscript} en el PATH"}
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        with open(d / "nodos.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["id", "poblacion"])
            w.writerows((n["id"], n["poblacion"]) for n in caso["nodos"])
        with open(d / "aristas.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["u", "v"])
            w.writerows(caso["aristas"])
        r = subprocess.run([exe, str(R_SCRIPT), str(d), str(caso["k"]), str(caso["tolerancia"]), str(simulaciones),
                            str(semilla)], capture_output=True, text=True)
        if r.returncode == 3:
            return {"no_disponible": "R sin el paquete redist"}
        if r.returncode != 0:
            return {"no_disponible": f"redist falló (código {r.returncode}): {r.stderr.strip()[-200:]}"}
        with open(d / "asignacion.csv", newline="", encoding="utf-8") as f:
            return {fila["id"]: fila["distrito"] for fila in csv.DictReader(f)}


def comparar(caso: dict, pasos: int, simulaciones: int, semilla: int, redist: bool = True, rscript: str = "Rscript",
             cadena=None) -> dict:
    plan_gc = ejecutar_gerrychain(caso, pasos, semilla, cadena)
    filas = {"canonico": medir(caso, caso["canonico"]),
             "gerrychain": ({"estado": "NO_DISPONIBLE", "motivo": plan_gc["no_disponible"]} if "no_disponible" in plan_gc
                            else medir(caso, plan_gc))}
    if redist:
        plan = ejecutar_redist(caso, simulaciones, semilla, rscript)
        filas["redist"] = ({"estado": "NO_DISPONIBLE", "motivo": plan["no_disponible"]} if "no_disponible" in plan
                           else medir(caso, plan))
    else:
        filas["redist"] = {"estado": "NO_DISPONIBLE", "motivo": "--sin-redist"}
    ejecutados = [f for f in filas.values() if f.get("estado") != "NO_DISPONIBLE"]
    return {"caso": caso["id"], "k": caso["k"], "tolerancia": caso["tolerancia"], "pasos": pasos,
            "simulaciones": simulaciones, "semilla": semilla, "metodos": filas,
            "ok": all(f["particion_valida"] for f in ejecutados)}


def a_markdown(inf: dict) -> str:
    l = [f"# Comparativa · {inf['caso']} (K={inf['k']}, tolerancia {inf['tolerancia']})", "",
         "| Método | Distritos | Contiguo | Desvío máx. | Fuera de tolerancia | Municipios partidos |", "|---|---|---|---|---|---|"]
    for nombre, f in inf["metodos"].items():
        if f.get("estado") == "NO_DISPONIBLE":
            l.append(f"| {nombre} | NO_DISPONIBLE: {f['motivo']} | | | | |")
        elif not f["particion_valida"]:
            l.append(f"| {nombre} | NO ES PARTICIÓN VÁLIDA: {f.get('motivo', '')} | | | | |")
        else:
            l.append(f"| {nombre} | {f['distritos']} | {f['contiguo']} | {f['desvio_maximo']} | "
                     f"{f['fuera_de_tolerancia']} | {f['municipios_partidos']} |")
    return "\n".join(l) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("USO:")[0])
    ap.add_argument("caso", type=Path)
    ap.add_argument("--salida", type=Path, required=True)
    ap.add_argument("--pasos", type=int, default=2000)
    ap.add_argument("--simulaciones", type=int, default=100)
    ap.add_argument("--semilla", type=int, default=1)
    ap.add_argument("--sin-redist", action="store_true")
    ap.add_argument("--rscript", default="Rscript")
    a = ap.parse_args(argv)
    inf = comparar(cargar_caso(a.caso), a.pasos, a.simulaciones, a.semilla, not a.sin_redist, a.rscript)
    a.salida.mkdir(parents=True, exist_ok=True)
    (a.salida / "COMPARATIVA.json").write_text(json.dumps(inf, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                                               encoding="utf-8")
    (a.salida / "COMPARATIVA.md").write_text(a_markdown(inf), encoding="utf-8")
    print(f"COMPARATIVA {inf['caso']} {'OK' if inf['ok'] else 'PLAN_NO_VALIDO'}")
    return 0 if inf["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
