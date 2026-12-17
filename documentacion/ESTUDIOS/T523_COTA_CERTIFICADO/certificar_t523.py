#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: T-523 — segundo resolutor (HiGHS) y cota independiente para las etapas E1-E3 de la clave D8
VERSIÓN: 1.0.0
FECHA: 2026-12-11
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: certificar con otro resolutor y otra formulación (flujo de contigüidad, sin árbol padre/nivel) el óptimo que da
  CP-SAT (T-296) y comprobar que la relajación lineal es una cota ≤ óptimo. Estudio interno (D-92): no toca el motor.
USO: PYTHONPATH=motor:motor/herramientas python certificar_t523.py --out <batería> --tiempo 600 nac41 nac09 nac47
  (la batería: bateria_motor.py entradas + ddd_motor2.competir; el modelo CP-SAT, de T296_OPTIMO_D8/optimo_d8.py)
"""
from __future__ import annotations
import argparse, importlib.util, json, math, sys, time
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

import highspy
import numpy as np

REPO = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("optimo_d8", REPO / "archivo/docs/ESTUDIOS/T296_OPTIMO_D8/optimo_d8.py")
od = importlib.util.module_from_spec(spec); spec.loader.exec_module(od)


class HModel:
    """MIP mínimo sobre highspy: variables con límites, filas lineales, objetivo lineal."""
    def __init__(self):
        self.h = highspy.Highs(); self.h.setOptionValue("output_flag", False)
        self.n = 0
    def var(self, lo=0.0, hi=1.0, integer=True, cost=0.0):
        self.h.addVar(lo, hi); i = self.n; self.n += 1
        if integer: self.h.changeColIntegrality(i, highspy.HighsVarType.kInteger)
        if cost: self.h.changeColCost(i, cost)
        return i
    def row(self, idx, coef, lo=-highspy.kHighsInf, hi=highspy.kHighsInf):
        self.h.addRow(lo, hi, len(idx), np.array(idx, dtype=np.int32), np.array(coef, dtype=np.float64))


def construir(mod, reglas, tiempo, hilos, contiguidad=True):
    atomos, aristas, n, K = mod.atomos, mod.aristas, mod.n, mod.K
    M = HModel(); h = M.h
    obj, suelo, techo, tol = mod.obj, None, None, mod.tol
    obj_, suelo, techo, tol = reglas.limites(mod.problema.poblacion_total)
    o = float(obj_); lo_p, hi_p = float(math.ceil(suelo)), float(math.floor(techo))
    x = [[M.var() for k in range(K)] for i in range(n)]
    for i in range(n): M.row(x[i], [1] * K, 1, 1)
    grupos = defaultdict(list)
    for i, a in enumerate(atomos): grupos[a["grupo"]].append(i)
    for idx in grupos.values():
        for j in idx[1:]:
            for k in range(K): M.row([x[j][k], x[idx[0]][k]], [1, -1], 0, 0)
    for nu in sorted({nu for a in atomos for nu in a["nucleos"] if nu is not None}):
        anc = min(i for i, a in enumerate(atomos) if nu in a["nucleos"])
        for j, a in enumerate(atomos):
            if a["nucleos"] != {nu}:
                for k in range(K): M.row([x[anc][k], x[j][k]], [1, 1], -highspy.kHighsInf, 1)
    pops = [a["pop"] for a in atomos]
    dev = []
    for k in range(K):
        M.row([x[i][k] for i in range(n)], pops, lo_p, hi_p)
        d = M.var(0, 1e9, False); dev.append(d)
        M.row([d] + [x[i][k] for i in range(n)], [1] + [-p for p in pops], -o, highspy.kHighsInf)   # d >= p-o ... (con signo)
        M.row([d] + [x[i][k] for i in range(n)], [1] + [p for p in pops], o, highspy.kHighsInf)      # d >= o-p
    # E1: fuera = 0 (el óptimo CP-SAT es 0: se comprueba la factibilidad con dev <= tol)
    for k in range(K): h.changeColBounds(dev[k], 0, float(tol))
    # contigüidad por flujo de un solo producto, raíz r[i,k] (una por distrito, orden creciente: rompe simetría)
    r = [[M.var() for k in range(K)] for i in range(n)]
    for k in range(K):
        M.row([r[i][k] for i in range(n)], [1] * n, 1, 1)
        for i in range(n): M.row([r[i][k], x[i][k]], [1, -1], -highspy.kHighsInf, 0)
        if k < K - 1:  # posición de la raíz estrictamente creciente
            M.row([r[i][k] for i in range(n)] + [r[i][k + 1] for i in range(n)],
                  list(range(n)) + [-i for i in range(n)], -highspy.kHighsInf, -1)
    vec = defaultdict(list)
    for a, b in aristas: vec[a].append(b); vec[b].append(a)
    for k in range(K if contiguidad else 0):
        fl = {}
        for a, b in aristas:
            fl[a, b] = M.var(0, n, False); fl[b, a] = M.var(0, n, False)
            M.row([fl[a, b], x[a][k]], [1, -n], -highspy.kHighsInf, 0)
            M.row([fl[b, a], x[b][k]], [1, -n], -highspy.kHighsInf, 0)
        # raíz emite: salida - entrada = (tamaño-1) si raíz; cada otro nodo del distrito consume 1:
        #   entrada - salida = x - r  (para todo i)
        for i in range(n):
            sup = M.var(0, n, False)
            M.row([sup, r[i][k]], [1, -n], -highspy.kHighsInf, 0)   # solo la raíz emite
            idx = [fl[j, i] for j in vec[i]] + [fl[i, j] for j in vec[i]] + [x[i][k], sup]
            co = [1] * len(vec[i]) + [-1] * len(vec[i]) + [-1, 1]    # entrada - salida = x - emisión
            M.row(idx, co, 0, 0)
    # R012 (disciplina municipal) con el mismo enunciado que el modelo CP-SAT
    if reglas.disciplina_municipal:
        por_clave, pob_clave = defaultdict(list), defaultdict(int)
        for i, a in enumerate(atomos):
            for c, pc in a["claves"].items(): por_clave[c].append(i); pob_clave[c] += pc
        y = {}
        for c, idx in por_clave.items():
            for k in range(K):
                y[c, k] = M.var()
                for i in idx: M.row([y[c, k], x[i][k]], [1, -1], 0, highspy.kHighsInf)
                M.row([y[c, k]] + [x[i][k] for i in idx], [1] + [-1] * len(idx), -highspy.kHighsInf, 0)
        nc = len(por_clave)
        mixto = []
        for k in range(K):
            mk = M.var(); mixto.append(mk)
            M.row([mk] + [y[c, k] for c in por_clave], [-nc] + [1] * nc, -highspy.kHighsInf, 1)  # sum<=1 si no mixto
            M.row([mk] + [y[c, k] for c in por_clave], [-nc] + [1] * nc, -highspy.kHighsInf, 1)
        for c in por_clave:
            pc = Fraction(pob_clave[c])
            lo = max(1, math.ceil(pc / techo)) if pc > 0 else 1
            hi = max(1, math.ceil(pc / obj_)) if pc > 0 else 1
            ys = [y[c, k] for k in range(K)]
            M.row(ys, [1] * K, lo, hi)
            if hi > 1:
                parte = M.var()
                M.row(ys + [parte], [1] * K + [-K], -highspy.kHighsInf, 1)   # parte=1 si sum>=2
                zs = []
                for k in range(K):
                    z = M.var(); zs.append(z)
                    M.row([z, y[c, k], mixto[k]], [1, -1, -1], -1, highspy.kHighsInf)  # z >= y + mk - 1
                M.row(zs + [parte], [1] * K + [K], -highspy.kHighsInf, reglas.max_mixtos + K)
    # E3: demarcaciones partidas
    atomo_de = {s: i for i, at in enumerate(atomos) for s in at["secs"]}
    partidas = []
    for dem in (mod.nat.pj, mod.nat.ca):
        gr = defaultdict(set)
        for u, g in dem.items():
            if g is not None: gr[g].add(atomo_de[u])
        for g, idx in sorted(gr.items()):
            if len(idx) < 2: continue
            ys = []
            for k in range(K):
                yk = M.var()
                for i in idx: M.row([yk, x[i][k]], [1, -1], 0, highspy.kHighsInf)
                ys.append(yk)
            s = M.var(cost=1.0); partidas.append(s)
            M.row(ys + [s], [1] * K + [-K], -highspy.kHighsInf, 1)
    h.setOptionValue("time_limit", float(tiempo)); h.setOptionValue("threads", int(hilos))
    h.setOptionValue("mip_rel_gap", 0.0); h.setOptionValue("mip_abs_gap", 0.0)
    return M, partidas, dev, x


def resolver(mod, reglas, tiempo, hilos, e2_opt, contiguidad=True):
    M, partidas, dev, x = construir(mod, reglas, tiempo, hilos, contiguidad)
    h = M.h
    # E2: el óptimo de CP-SAT de «exceso sobre el 8 %» es 0 en estos territorios o se fija como tope de desvío
    obj_, *_ = reglas.limites(mod.problema.poblacion_total)
    if e2_opt is not None:
        for d in dev: h.changeColBounds(d, 0, min(float(mod.tol), e2_opt))
    # MIP primero; la relajación lineal (cota) se calcula después sobre una copia del modelo
    t0 = time.time(); h.run()
    info = h.getInfo(); st = h.modelStatusToString(h.getModelStatus())
    valor, cota_mip, gap, t_mip = info.objective_function_value, info.mip_dual_bound, info.mip_gap, round(time.time() - t0, 1)
    t0 = time.time()
    lp = h.getLp(); lp.integrality_ = []
    rel = highspy.Highs(); rel.setOptionValue("output_flag", False); rel.passModel(lp); rel.run()
    cota_lp = rel.getInfo().objective_function_value
    t_lp = time.time() - t0
    return {"estado": st, "valor": valor, "cota_mip": cota_mip, "gap": gap, "cota_lp": cota_lp,
            "t_lp_s": round(t_lp, 1), "t_mip_s": t_mip}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("territorios", nargs="+"); ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--tiempo", type=float, default=600); ap.add_argument("--hilos", type=int, default=4)
    ap.add_argument("--salida", type=Path, required=True); ap.add_argument("--cpsat", type=Path, required=True,
                    help="carpeta con <t>.json de optimo_d8 (óptimos CP-SAT)")
    ap.add_argument("--sin-contiguidad", action="store_true", help="relajación: sin R-contigüidad (cota)")
    a = ap.parse_args(); a.salida.mkdir(parents=True, exist_ok=True)
    for t in a.territorios:
        comp, reglas, esp = od.cargar(t, a.out)
        mod = od.Modelo(esp["canonico"]["problema"], reglas, esp["canonico"]["nat"])
        ref = json.loads((a.cpsat / f"{t}.json").read_text())["espacios"]["canonico"]["etapas"]
        e = {s["etapa"]: s for s in ref}
        # tope de desvío: el exceso de CP-SAT (cero ⇒ basta la tolerancia), en unidades de población
        den = reglas.limites(mod.problema.poblacion_total)[0].denominator
        r = resolver(mod, reglas, a.tiempo, a.hilos, e['exceso_8']['valor'] / 25 / den, not a.sin_contiguidad)
        r.update({"territorio": t, "atomos": mod.n, "aristas": len(mod.aristas), "k": mod.K,
                  "cpsat_partidas": e["partidas"]["valor"], "cpsat_partidas_estado": e["partidas"]["estado"],
                  "cpsat_exceso_8": e["exceso_8"]["valor"]})
        (a.salida / f"{t}_highs{'_relajado' if a.sin_contiguidad else ''}.json").write_text(json.dumps(r, indent=1, ensure_ascii=False) + "\n")
        print(json.dumps(r, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
