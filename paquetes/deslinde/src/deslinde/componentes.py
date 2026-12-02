#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: Deslinde — componentes físicos y reparto exacto de K por componente, con certificado aritmético por clase
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Componentes · Deslinde 1.6
FECHA: 2026-12-02
ESTADO: candidato (Deslinde 1.6, T-666b)
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: T-666b (D-266 punto 2, D-268): las islas se trataban con exenciones escritas a mano por territorio (P11-P20)
  y la formación global no las cubría (FORMACION_GLOBAL_NO_APLICA). Aquí cada componente físico (grafo terrestre más
  enlaces declarados) recibe su intervalo de distritos y, si está vacío, una clase con su certificado aritmético.
ANTERIOR: ninguna (fichero nuevo)
QUÉ HACE (funciones puras, aritmética exacta con fracciones):
  - componentes_fisicos(secciones, aristas): componentes conexos del grafo (con los enlaces declarados) por provincia.
  - clasificar(componente, objetivo, suelo, techo, limite_atomico): distritos posibles entre ⌈P/techo⌉ y ⌊P/suelo⌋.
    Si el intervalo está vacío (o la isla es una sola unidad indivisible sobre el techo), una clase:
      «isla menor que un distrito» (P < suelo): 1 distrito exento de suelo;
      si suelo ≤ P y ⌈P/techo⌉ = n > ⌊P/suelo⌋, peldaño ① (n distritos exentos de suelo: «isla entre suelo y techo»)
      o ② (1 distrito exento de techo: «isla indivisible mayor que el techo», la isla no admite dos distritos sobre
      el suelo), el de menor desviación máxima; empate → ① (planificador, D-268). ② solo si n = 2: la exención de
      techo solo vale para un distrito (D-83). Las dos opciones y la elección quedan escritas en el certificado.
  - repartir(componentes, K, …, declarado): reparto exacto de K entre componentes que suma K, por orden
    lexicográfico: desviación máxima |P/k − objetivo|/objetivo, después la suma de desviaciones y, como desempate,
    la distancia a Hamilton (cuota K·P/Ptotal). Si no existe: certificado «reparto de K imposible». Un reparto
    declarado por el propietario (P09, clase b) se comprueba contra los distritos permitidos y se respeta; el informe
    dice si coincide con el exacto.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction
from typing import Iterable, Mapping

VERSION = "1.0.0"
ESQUEMA = "deslinde-certificado-componente/1"
MENOR = "isla_menor_que_distrito"
INDIVISIBLE = "isla_indivisible_sobre_techo"
ENTRE = "isla_entre_suelo_y_techo"
IMPOSIBLE = "reparto_k_imposible"
CLASES = {MENOR: "isla menor que un distrito", INDIVISIBLE: "isla indivisible mayor que el techo",
          ENTRE: "isla entre suelo y techo", IMPOSIBLE: "reparto de K imposible"}


@dataclass(frozen=True)
class Componente:
    id: str
    municipios: tuple[tuple[str, int], ...]  # (municipio, población), ordenados

    @property
    def poblacion(self) -> int:
        return sum(p for _, p in self.municipios)


def _miles(x) -> str:
    return f"{int(x):,}".replace(",", ".")


def componentes_fisicos(secciones: Iterable[tuple[str, int, str, str]], aristas: Iterable[tuple]
                        ) -> dict[str, list[Componente]]:
    """secciones: (id, población, provincia, municipio). Componentes conexos por provincia con las aristas dadas
    (terrestres más enlaces declarados); id = <provincia>#<n> por orden (mayor población primero, desempate por id)."""
    secs = {str(s[0]): (int(s[1]), str(s[2]), str(s[3])) for s in secciones}
    adj = defaultdict(set)
    for a in aristas:
        u, v = str(a[0]), str(a[1])
        if u in secs and v in secs and u != v and secs[u][1] == secs[v][1]:
            adj[u].add(v)
            adj[v].add(u)
    out: dict[str, list[Componente]] = {}
    por_prov = defaultdict(list)
    for sid in sorted(secs):
        por_prov[secs[sid][1]].append(sid)
    for prov, ids in sorted(por_prov.items()):
        vistos, comps = set(), []
        for n in ids:
            if n in vistos:
                continue
            pila, comp = [n], []
            vistos.add(n)
            while pila:
                x = pila.pop()
                comp.append(x)
                for y in adj[x]:
                    if y not in vistos:
                        vistos.add(y)
                        pila.append(y)
            mun = defaultdict(int)
            for s in comp:
                mun[secs[s][2]] += secs[s][0]
            comps.append((min(comp), tuple(sorted(mun.items()))))
        comps.sort(key=lambda c: (-sum(p for _, p in c[1]), c[0]))
        out[prov] = [Componente(f"{prov}#{i}", m) for i, (_, m) in enumerate(comps, 1)]
    return out


def intervalo(p: int, suelo: Fraction, techo: Fraction) -> tuple[int, int]:
    """Distritos posibles de un componente de población p: de ⌈p/techo⌉ a ⌊p/suelo⌋ (vacío si lo > hi)."""
    return max(1, math.ceil(Fraction(p) / techo)), math.floor(Fraction(p) / suelo) if suelo > 0 else 10 ** 9


def desviacion(p: int, k: int, objetivo: Fraction) -> Fraction:
    return abs(Fraction(p, k) - objetivo) / objetivo


def clasificar(c: Componente, objetivo: Fraction, suelo: Fraction, techo: Fraction,
               limite_atomico: Fraction) -> dict:
    """Distritos permitidos del componente y, si hace falta, su clase con certificado aritmético."""
    p = c.poblacion
    lo, hi = intervalo(p, suelo, techo)
    base = {"componente": c.id, "poblacion": p, "intervalo": [lo, hi], "suelo": str(suelo), "techo": str(techo),
            "objetivo": str(objetivo)}
    if p < suelo:
        return {**base, "permitidos": [1], "exencion": {1: "suelo"}, "clase": MENOR, "certificado": _cert(
            c, MENOR, base, {"tipo": "aritmetica", "regla": "R-POB-SUELO", "desigualdad": f"{p} < {suelo}"},
            f"{c.id} tiene {_miles(p)} habitantes, menos que el suelo ({_miles(math.ceil(suelo))}): forma 1 distrito "
            f"exento de suelo.")}
    if lo <= hi:
        return {**base, "permitidos": list(range(lo, hi + 1)), "exencion": {}, "clase": None, "certificado": None}
    n = lo
    d1 = desviacion(p, n, objetivo)
    d2 = desviacion(p, n - 1, objetivo) if n == 2 else None  # ② solo con un distrito: techo exento solo si K=1 (D-83)
    elige = 2 if d2 is not None and d2 < d1 else 1
    k, exc, clase = (n, "suelo", ENTRE) if elige == 1 else (1, "techo", INDIVISIBLE)
    prueba = {"tipo": "aritmetica", "regla": "R-POB-SUELO+R-POB-TECHO",
              "desigualdad": f"⌈{p}/{techo}⌉ = {n} > ⌊{p}/{suelo}⌋ = {hi}",
              "opciones": {"peldaño_1": {"distritos": n, "exencion": "suelo", "desviacion_maxima": str(d1)},
                           **({"peldaño_2": {"distritos": 1, "exencion": "techo", "desviacion_maxima": str(d2)}}
                              if d2 is not None else {})},
              "eleccion": f"peldaño_{elige}",
              "criterio": "menor desviación máxima; empate → peldaño 1 (D-268); el 2 solo con un distrito (D-83)"}
    if clase == INDIVISIBLE:
        lectura = (f"{c.id} tiene {_miles(p)} habitantes: no admite dos distritos sobre el suelo "
                   f"({_miles(math.ceil(suelo))}) y uno solo supera el techo ({_miles(math.floor(techo))}); forma 1 "
                   f"distrito exento de techo (desviación {float(d2):.3f} frente a {float(d1):.3f} con {n}).")
    else:
        lectura = (f"{c.id} tiene {_miles(p)} habitantes: con {n} distritos quedan bajo el suelo y con {n - 1} sobre "
                   f"el techo; forma {n} distritos exentos de suelo (desviación máxima {float(d1):.3f}).")
    return {**base, "permitidos": [k], "exencion": {k: exc}, "clase": clase,
            "certificado": _cert(c, clase, base, prueba, lectura)}


def _cert(c: Componente, clase: str, base: dict, prueba: dict, lectura: str) -> dict:
    return {"schema": ESQUEMA, "version": VERSION, "clase": clase, "clase_legible": CLASES[clase],
            "componente": c.id, "municipios": [list(m) for m in c.municipios], **{k: base[k] for k in (
                "poblacion", "intervalo", "suelo", "techo", "objetivo")}, "prueba": prueba,
            "lectura": f"Clase «{CLASES[clase]}»: {lectura}"}


def repartir(comps: list[Componente], k_total: int, objetivo: Fraction, suelo: Fraction, techo: Fraction,
             limite_atomico: Fraction, declarado: Mapping[str, int] | None = None) -> dict:
    """Reparto exacto de K entre componentes (ver cabecera). Devuelve el informe; `certificado` no nulo si es
    imposible repartir K con los distritos permitidos."""
    cl = {c.id: clasificar(c, objetivo, suelo, techo, limite_atomico) for c in comps}
    ptot = sum(c.poblacion for c in comps)
    ham = {c.id: Fraction(k_total * c.poblacion, ptot) for c in comps}
    dev = {(c.id, k): desviacion(c.poblacion, k, objetivo) for c in comps for k in cl[c.id]["permitidos"]}
    umbrales = sorted(set(dev.values()))
    mejor = None
    for t in umbrales:
        # programación dinámica exacta sobre la suma: (suma de desviaciones, distancia a Hamilton) lexicográfico
        estados = {0: (Fraction(0), Fraction(0), ())}
        for c in comps:
            nuevo = {}
            for usado, (sd, hd, sel) in estados.items():
                for k in cl[c.id]["permitidos"]:
                    if dev[c.id, k] > t or usado + k > k_total:
                        continue
                    cand = (sd + dev[c.id, k], hd + abs(k - ham[c.id]), sel + (k,))
                    if usado + k not in nuevo or cand[:2] < nuevo[usado + k][:2]:
                        nuevo[usado + k] = cand
            estados = nuevo
        if k_total in estados:
            mejor = (t, estados[k_total])
            break
    inf = {"version": VERSION, "k": k_total, "poblacion": ptot, "objetivo": str(objetivo),
           "componentes": [{k: v for k, v in cl[c.id].items() if k != "exencion"} for c in comps]}
    if mejor is None:
        cert = {"schema": ESQUEMA, "version": VERSION, "clase": IMPOSIBLE, "clase_legible": CLASES[IMPOSIBLE],
                "prueba": {"tipo": "aritmetica", "permitidos": {c.id: cl[c.id]["permitidos"] for c in comps},
                           "k": k_total},
                "lectura": f"Clase «{CLASES[IMPOSIBLE]}»: ninguna combinación de los distritos permitidos de cada "
                           f"componente suma K={k_total}."}
        return {**inf, "reparto": None, "certificado": cert}
    t, (sd, hd, sel) = mejor
    reparto = {c.id: k for c, k in zip(comps, sel)}
    exentos_suelo = sorted(c for c, k in reparto.items() if cl[c]["exencion"].get(k) == "suelo")
    exentos_techo = sorted(c for c, k in reparto.items() if cl[c]["exencion"].get(k) == "techo")
    inf.update(reparto=reparto, desviacion_maxima=str(t), suma_desviaciones=str(sd), distancia_hamilton=str(hd),
               exentos_suelo=exentos_suelo, exentos_techo=exentos_techo, certificado=None,
               certificados=[cl[c.id]["certificado"] for c in comps if cl[c.id]["certificado"]])
    if declarado:
        dec = {str(a): int(b) for a, b in declarado.items()}
        fuera = sorted(c for c in reparto if dec.get(c) not in cl[c]["permitidos"])
        inf["declarado"] = {"reparto": dec, "coincide_con_exacto": dec == reparto,
                            "suma_k": sum(dec.values()) == k_total, "fuera_de_lo_permitido": fuera}
    return inf
