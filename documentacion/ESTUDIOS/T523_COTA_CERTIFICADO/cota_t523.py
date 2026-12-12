#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: T-523 — cota combinatoria inferior de las demarcaciones partidas (E3 de la clave D8)
VERSIÓN: 1.0.0
FECHA: 2026-12-11
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: una demarcación (partido judicial o comarca agraria) cuya población supera el techo de un distrito no puede quedar
  entera: está partida en todo plan válido. El número de ellas es una cota inferior del término E3, que no usa resolutor.
USO: PYTHONPATH=motor:motor/herramientas python cota_t523.py --out <batería> --salida <carpeta> nac41 ...
"""
import argparse, importlib.util, json, math
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("optimo_d8", REPO / "archivo/docs/ESTUDIOS/T296_OPTIMO_D8/optimo_d8.py")
od = importlib.util.module_from_spec(spec); spec.loader.exec_module(od)

ap = argparse.ArgumentParser(); ap.add_argument("territorios", nargs="+")
ap.add_argument("--out", type=Path, required=True); ap.add_argument("--salida", type=Path, required=True)
a = ap.parse_args(); a.salida.mkdir(parents=True, exist_ok=True)
for t in a.territorios:
    comp, reglas, esp = od.cargar(t, a.out)
    prob, nat = esp["canonico"]["problema"], esp["canonico"]["nat"]
    _, suelo, techo, _ = reglas.limites(prob.poblacion_total)
    mod = od.Modelo(prob, reglas, nat)
    de = {s: i for i, at in enumerate(mod.atomos) for s in at["secs"]}
    forzadas = 0; total = 0
    for dem in (nat.pj, nat.ca):
        gr = defaultdict(set)
        for u, g in dem.items():
            if g is not None: gr[g].add(de[u])
        for g, idx in gr.items():
            if len(idx) < 2: continue
            total += 1
            if sum(mod.atomos[i]["pop"] for i in idx) > math.floor(techo): forzadas += 1
    r = {"territorio": t, "demarcaciones_con_2_o_mas_atomos": total, "cota_comb_partidas": forzadas, "techo": str(techo)}
    (a.salida / f"{t}_cota.json").write_text(json.dumps(r, indent=1) + "\n"); print(json.dumps(r))
