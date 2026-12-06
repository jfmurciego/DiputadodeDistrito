#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: Deslinde — candidato «pulido»: mejora local exacta del mejor candidato (D8)
VERSIÓN: 1.0.0
FECHA: 2026-11-29
ESTADO: candidato (motor 2; producción no lo importa)
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — (T-562, diseño T-559 aprobado en D-221) el submodelo del laboratorio L1 (T-509,
  docs/ESTUDIOS/T509_LAB_MEJORA_LOCAL/mejora_local.py) dentro del motor, sin reloj: un hilo, random_seed 0, tope
  determinista por etapa (60 unidades, D-227), presupuesto de subproblemas (30·K) y de unidades deterministas
  acumuladas (1.200), y freno de desvío máximo (ningún distrito por encima del desvío máximo de la semilla).
  Calibrado en Zaragoza (nac50, 1 hilo): con 12 o 30 unidades por etapa, 8 demarcaciones partidas; con 60, las 3 de L1
  (546 unidades acumuladas).
MOTIVO: tras el exacto no había mejora local; L1 mejoró la clave D8 en 6 de 6 territorios (Zaragoza de 8 a 3
  demarcaciones partidas), pero con reloj y 4 hilos no se repetía (T-559, §2).
QUÉ HACE: pulir(problema, reglas, natural, plan, funcion=, info_exacto=) parte de un plan válido y reoptimiza de forma
  exacta con CP-SAT grupos de 2 y de 3 distritos vecinos, con el resto fijo (el modelo de exacto.py restringido a los
  átomos del grupo; lo fijo entra como constante). Orden fijo: todos los pares ordenados; sin pares pendientes, los
  tríos; tras una mejora se vuelve a los pares. Un cambio se acepta solo si la clave D8 oficial (Natural.clave) baja
  estrictamente, Natural.valido es cierto y el desvío máximo no supera el de la semilla. Para solo por contadores
  (grupos agotados o presupuesto), nunca por el reloj: misma entrada ⇒ misma secuencia, mismo estado y mismo plan.
  info: version (MODELO; la del fichero va en version_fichero), aplicable, estado (OPTIMO_LOCAL | PRESUPUESTO | NO_APLICA), motivo (si no aplica), resueltos,
  sin_cerrar, mejoras, presupuesto (lista de constantes) y, aparte (fuera de la huella), el detalle de cada mejora.
  OPTIMO_LOCAL = ningún grupo pendiente (demostrado si además sin_cerrar = 0); PRESUPUESTO = se agotó un tope.
  Devuelve el plan solo si hubo al menos una mejora; si no, None.
No aplica (motivo literal): función ≠ D8, K = 1, exacto con todas sus etapas en óptimo demostrado, semilla no válida
o que parte un átomo. Necesita ortools si aplica (como exacto.py).
"""
from __future__ import annotations

import math
from collections import defaultdict
from fractions import Fraction
from typing import Mapping

from .exacto import ETAPAS, TOPE_D8, atomos
from .reglas import Problema, Reglas
from .reglas.evaluar import valido

VERSION = "1.0.0"  # versión del fichero (no entra en la huella)
MODELO = "1.0.0"  # versión del modelo (entra en la huella); sube si cambia el plan de una instancia aplicable:
# HILOS, TIEMPO_DETERMINISTA, SUBPROBLEMAS_POR_DISTRITO y DETERMINISTA_TOTAL la fijan (tests/test_t562_pulido.py)
HILOS = 1  # fijo: con 1 hilo la búsqueda se repite (T-558, T-559 §2)
TIEMPO_DETERMINISTA = 60.0  # por etapa (5 etapas), unidades deterministas de CP-SAT (D-227: con 12, Zaragoza no llega a L1)
SUBPROBLEMAS_POR_DISTRITO = 30  # presupuesto de subproblemas resueltos: 30·K (T-559 §4)
DETERMINISTA_TOTAL = 1200.0  # tope de unidades deterministas acumuladas por territorio (calibración T-562)


def presupuesto(k: int) -> list:
    return [SUBPROBLEMAS_POR_DISTRITO * k, DETERMINISTA_TOTAL, TIEMPO_DETERMINISTA, HILOS]


def aplicable(reglas: Reglas, funcion: str, info_exacto: Mapping | None) -> str | None:
    """None si aplica; si no, el motivo literal (entra en la huella)."""
    if funcion != "D8":
        return f"función {funcion} (solo D8)"
    if reglas.k < 2:
        return "K = 1: no hay pares de distritos"
    if info_exacto and info_exacto.get("estado") == "OPTIMO":
        return "el exacto demostró el óptimo"
    return None


class _Instancia:
    def __init__(self, problema: Problema, reglas: Reglas, nat, plan: Mapping[str, str]):
        self.problema, self.reglas, self.nat = problema, reglas, nat
        self.at, aristas, self.atomo_de = atomos(problema, reglas)
        self.obj, self.suelo, self.techo, self.tol = reglas.limites(problema.poblacion_total)
        self.num, self.den = self.obj.numerator, self.obj.denominator
        self.total = problema.poblacion_total
        self.big = self.den * self.total + self.num
        self.vecinos = defaultdict(list)
        for a, b in aristas:
            self.vecinos[a].append(b)
            self.vecinos[b].append(a)
        self.pob_clave, self.atomos_clave = defaultdict(int), defaultdict(list)
        for i, a in enumerate(self.at):
            for c, pc in a["claves"].items():
                self.pob_clave[c] += pc
                self.atomos_clave[c].append(i)
        self.dems = []
        for dem in (nat.pj, nat.ca):
            grupos = defaultdict(set)
            for u, gr in dem.items():
                if gr is not None:
                    grupos[gr].add(self.atomo_de[u])
            self.dems += [sorted(idx) for _, idx in sorted(grupos.items()) if len(idx) >= 2]
        self.w = defaultdict(int)
        for (ua, ub), metros in nat.largo.items():
            i, j = self.atomo_de[ua], self.atomo_de[ub]
            if i != j:
                self.w[tuple(sorted((i, j)))] += int(round(metros * 1000))
        self.plan = {str(u): str(d) for u, d in plan.items()}
        self.lab: list[str] | None = []
        for a in self.at:
            ds = {self.plan[s] for s in a["secs"]}
            if len(ds) != 1:
                self.lab = None  # la semilla parte un átomo: no aplica
                return
            self.lab.append(ds.pop())
        self.dmax0 = self.desvio_max(self.lab)  # freno (T-559 §3): el desvío máximo de la semilla

    def desvio_max(self, lab) -> int:
        pob = defaultdict(int)
        for i, a in enumerate(self.at):
            pob[lab[i]] += a["pop"]
        return max((abs(self.den * p - self.num) for p in pob.values()), default=0)

    def clave(self, plan=None) -> tuple:
        return tuple(self.nat.clave(plan or self.plan, "D8")[:5])

    def grupos(self, tam: int) -> list[tuple[str, ...]]:
        v = defaultdict(set)
        for i, js in self.vecinos.items():
            for j in js:
                if self.lab[i] != self.lab[j]:
                    v[self.lab[i]].add(self.lab[j])
        if tam == 2:
            return sorted({tuple(sorted((a, b))) for a, bs in v.items() for b in bs})
        return sorted({tuple(sorted((d, a, b))) for d, bs in v.items() for a in bs for b in bs if a < b})


def _resolver_grupo(I: _Instancia, G: tuple[str, ...]):
    """Óptimo D8 de los distritos de G con el resto fijo y el freno de desvío.
    Devuelve (átomos libres, etiquetas | None, cerrado, unidades deterministas gastadas)."""
    from ortools.sat.python import cp_model
    at, reglas, Gs, K = I.at, I.reglas, set(G), len(G)
    F = [i for i in range(len(at)) if I.lab[i] in Gs]
    n, loc = len(F), {i: j for j, i in enumerate(F)}
    num, den, big = I.num, I.den, I.big
    m = cp_model.CpModel()
    x = {(j, k): m.NewBoolVar(f"x{j}_{k}") for j in range(n) for k in range(K)}
    for j in range(n):
        m.AddExactlyOne([x[j, k] for k in range(K)])
    por_grupo = defaultdict(list)
    for j, i in enumerate(F):
        por_grupo[at[i]["grupo"]].append(j)
    for idx in por_grupo.values():
        for j in idx[1:]:
            for k in range(K):
                m.Add(x[j, k] == x[idx[0], k])
    for nu in sorted({nu for i in F for nu in at[i]["nucleos"] if nu is not None}):
        ancla = min(j for j, i in enumerate(F) if nu in at[i]["nucleos"])
        fuera = [j for j, i in enumerate(F) if at[i]["nucleos"] != {nu}]
        for k in range(K):
            if fuera:
                m.Add(sum(x[j, k] for j in fuera) == 0).OnlyEnforceIf(x[ancla, k])
    dev = []
    for k in range(K):
        v = m.NewIntVar(0, I.total, f"p{k}")
        m.Add(v == sum(at[i]["pop"] * x[j, k] for j, i in enumerate(F)))
        m.Add(v <= math.floor(I.techo))
        m.Add(v >= math.ceil(I.suelo))
        if reglas.criterio.tolerancia == "dura":
            m.Add(v <= math.floor(I.obj + I.tol))
            m.Add(v >= math.ceil(I.obj - I.tol))
        d = m.NewIntVar(0, I.dmax0, f"dev{k}")  # freno: ningún distrito por encima del desvío máximo de la semilla
        m.AddAbsEquality(d, den * v - num)
        dev.append(d)
    r = {(j, k): m.NewBoolVar(f"r{j}_{k}") for j in range(n) for k in range(K)}
    pos = []
    for k in range(K):
        m.AddExactlyOne([r[j, k] for j in range(n)])
        pv = m.NewIntVar(0, max(0, n - 1), f"pos{k}")
        m.Add(pv == sum(j * r[j, k] for j in range(n)))
        for j in range(n):
            m.AddImplication(r[j, k], x[j, k])
            m.Add(pv <= j).OnlyEnforceIf(x[j, k])
        pos.append(pv)
    for k in range(K - 1):
        m.Add(pos[k] < pos[k + 1])
    dd = [m.NewIntVar(0, K - 1, f"d{j}") for j in range(n)]
    for j in range(n):
        m.Add(dd[j] == sum(k * x[j, k] for k in range(K)))
    if reglas.contiguidad:
        nivel = [m.NewIntVar(0, max(0, n - 1), f"h{j}") for j in range(n)]
        for j, i in enumerate(F):
            es_raiz = [r[j, k] for k in range(K)]
            padres = []
            for b in I.vecinos[i]:
                if b not in loc:
                    continue
                pa = m.NewBoolVar("")
                m.Add(dd[j] == dd[loc[b]]).OnlyEnforceIf(pa)
                m.Add(nivel[j] >= nivel[loc[b]] + 1).OnlyEnforceIf(pa)
                padres.append(pa)
            m.AddExactlyOne(padres + es_raiz)
            ri = m.NewBoolVar("")
            m.Add(sum(es_raiz) == ri)
            m.Add(nivel[j] == 0).OnlyEnforceIf(ri)
    pob_fijo, claves_fijo = defaultdict(int), defaultdict(set)
    for i, a in enumerate(at):
        if I.lab[i] not in Gs:
            pob_fijo[I.lab[i]] += a["pop"]
            claves_fijo[I.lab[i]].update(a["claves"])
    if reglas.disciplina_municipal:
        por_clave = defaultdict(list)
        for j, i in enumerate(F):
            for c in at[i]["claves"]:
                por_clave[c].append(j)
        y = {}
        for c, idx in por_clave.items():
            for k in range(K):
                y[c, k] = m.NewBoolVar("")
                m.AddMaxEquality(y[c, k], [x[j, k] for j in idx])
        mixto = []
        for k in range(K):
            mk = m.NewBoolVar(f"mix{k}")
            ys = [y[c, k] for c in por_clave]
            m.Add(sum(ys) >= 2).OnlyEnforceIf(mk)
            m.Add(sum(ys) <= 1).OnlyEnforceIf(mk.Not())
            mixto.append(mk)
        for c in por_clave:
            fijos = {I.lab[i] for i in I.atomos_clave[c]} - Gs  # distritos fijos que ya tienen parte de la clave
            nf, mf = len(fijos), sum(1 for d in fijos if len(claves_fijo[d]) > 1)
            pc = Fraction(I.pob_clave[c])
            lo = max(1, math.ceil(pc / I.techo)) if pc > 0 else 1
            hi = max(1, math.ceil(pc / I.obj)) if pc > 0 else 1
            ys = [y[c, k] for k in range(K)]
            m.Add(sum(ys) + nf >= lo)
            m.Add(sum(ys) + nf <= hi)
            if hi > 1:
                parte = m.NewBoolVar("")
                m.Add(sum(ys) + nf >= 2).OnlyEnforceIf(parte)
                m.Add(sum(ys) + nf <= 1).OnlyEnforceIf(parte.Not())
                zs = []
                for k in range(K):
                    z = m.NewBoolVar("")
                    m.AddMultiplicationEquality(z, [y[c, k], mixto[k]])
                    zs.append(z)
                m.Add(sum(zs) + mf <= reglas.max_mixtos).OnlyEnforceIf(parte)
    # clave D8: lo fijo marca el suelo del exceso y del desvío máximo
    tol_den = math.floor(I.tol * den)
    dev_fijo = [abs(den * p - num) for p in pob_fijo.values()]
    f = [m.NewBoolVar(f"fuera{k}") for k in range(K)]
    for k in range(K):
        m.Add(dev[k] <= tol_den).OnlyEnforceIf(f[k].Not())
    z = m.NewIntVar(max([TOPE_D8.numerator * num] + [TOPE_D8.denominator * v for v in dev_fijo if v <= tol_den]),
                    TOPE_D8.denominator * big, "exceso")
    for k in range(K):
        m.Add(z >= TOPE_D8.denominator * dev[k]).OnlyEnforceIf(f[k].Not())
    partidas = []
    for idx in I.dems:
        if not all(i in loc for i in idx):
            continue  # toca un distrito fijo: partida (o no) pase lo que pase en el grupo
        ys = []
        for k in range(K):
            yk = m.NewBoolVar("")
            m.AddMaxEquality(yk, [x[loc[i], k] for i in idx])
            ys.append(yk)
        s = m.NewBoolVar("")
        m.Add(sum(ys) <= 1).OnlyEnforceIf(s.Not())
        partidas.append(s)
    cortes = []
    for (a, b), mm in sorted(I.w.items()):
        if mm > 0 and a in loc and b in loc:
            c = m.NewBoolVar("")
            m.Add(dd[loc[a]] == dd[loc[b]]).OnlyEnforceIf(c.Not())
            cortes.append(mm * c)
    dmax = m.NewIntVar(max(dev_fijo, default=0), max(I.dmax0, max(dev_fijo, default=0)), "dmax")
    for k in range(K):
        m.Add(dmax >= dev[k])
    terminos = dict(zip(ETAPAS, (sum(f), z, sum(partidas) if partidas else 0, sum(cortes) if cortes else 0, dmax)))
    orden: dict = {}
    for i in F:
        orden.setdefault(I.lab[i], len(orden))
    for j, i in enumerate(F):
        for k in range(K):
            m.AddHint(x[j, k], orden[I.lab[i]] == k)
    etapas, mejor, det = [], None, 0.0
    for nombre in ETAPAS:
        t = terminos[nombre]
        if isinstance(t, int):
            etapas.append("CONSTANTE")
            continue
        m.Minimize(t)
        s = cp_model.CpSolver()
        s.parameters.num_workers = HILOS
        s.parameters.random_seed = 0
        s.parameters.max_deterministic_time = TIEMPO_DETERMINISTA
        est = s.StatusName(s.Solve(m))
        det += s.ResponseProto().deterministic_time
        etapas.append(est)
        if est in ("OPTIMAL", "FEASIBLE"):
            valor = int(round(s.ObjectiveValue()))
            mejor = [next(k for k in range(K) if s.Value(x[j, k])) for j in range(n)]
            m.ClearHints()
            for j in range(n):
                for k in range(K):
                    m.AddHint(x[j, k], mejor[j] == k)
        if est != "OPTIMAL":
            break
        m.Add(t == valor)
    cerrado = len(etapas) == len(ETAPAS) and all(e in ("OPTIMAL", "CONSTANTE") for e in etapas)
    return F, mejor, cerrado, det


def _clave_json(c) -> list:
    return [int(c[0]), float(c[1]), int(c[2]), float(c[3]), float(c[4])]


def pulir(problema: Problema, reglas: Reglas, natural, plan: Mapping[str, str], *, funcion: str = "D8",
          info_exacto: Mapping | None = None) -> tuple[dict | None, dict]:
    info: dict = {"version": MODELO, "version_fichero": VERSION, "presupuesto": presupuesto(reglas.k)}
    motivo = aplicable(reglas, funcion, info_exacto)
    if motivo is None and not valido(problema, reglas, dict(plan)):
        motivo = "la semilla no cumple el núcleo"
    I = None
    if motivo is None:
        I = _Instancia(problema, reglas, natural, plan)
        if I.lab is None:
            motivo = "la semilla parte un átomo"
    if motivo is not None:
        return None, {**info, "aplicable": False, "estado": "NO_APLICA", "motivo": motivo}
    try:
        import ortools  # noqa: PLC0415
    except ImportError as exc:  # nunca se salta en silencio (como exacto.py)
        raise RuntimeError("PULIDO_SIN_ORTOOLS: el pulido aplica (D8, K ≥ 2) y ortools no está instalado; "
                           "instala operacion/requirements-exacto.lock (--no-deps --require-hashes)") from exc
    tope_sub = SUBPROBLEMAS_POR_DISTRITO * reglas.k
    actual = I.clave()
    version: dict = defaultdict(int)
    vistos: set = set()
    resueltos = sin_cerrar = 0
    det_total = 0.0
    detalle: list = []
    estado = "OPTIMO_LOCAL"
    while True:
        pendiente = None
        for tam in (2, 3):
            for G in I.grupos(tam):
                if tuple((d, version[d]) for d in G) not in vistos:
                    pendiente = G
                    break
            if pendiente:
                break
        if pendiente is None:
            break
        if resueltos >= tope_sub or det_total >= DETERMINISTA_TOTAL:
            estado = "PRESUPUESTO"
            break
        G = pendiente
        vistos.add(tuple((d, version[d]) for d in G))
        F, lab, cerrado, det = _resolver_grupo(I, G)
        resueltos += 1
        det_total += det
        sin_cerrar += 0 if cerrado else 1
        if lab is None:
            continue
        plan2 = dict(I.plan)
        lab2 = list(I.lab)
        for j, i in enumerate(F):
            lab2[i] = G[lab[j]]
            for s in I.at[i]["secs"]:
                plan2[s] = G[lab[j]]
        if plan2 == I.plan:
            continue
        c2 = I.clave(plan2)
        if not c2 < actual or I.desvio_max(lab2) > I.dmax0 or not I.nat.valido(plan2):
            continue
        I.plan, I.lab, actual = plan2, lab2, c2
        for d in G:
            version[d] += 1
        detalle.append({"grupo": list(G), "clave": _clave_json(c2), "cerrado": cerrado, "subproblema": resueltos})
    info.update({"aplicable": True, "estado": estado, "resueltos": resueltos, "sin_cerrar": sin_cerrar,
                 "mejoras": len(detalle), "ortools": ortools.__version__, "atomos": len(I.at),
                 "determinista_s": round(det_total, 3), "detalle": detalle})
    if not detalle:
        return None, info
    if not valido(problema, reglas, I.plan):  # el modelo respeta el núcleo; si no, consta y no compite
        info["motivo"] = "el plan pulido no cumple el núcleo"
        return None, info
    return I.plan, info
