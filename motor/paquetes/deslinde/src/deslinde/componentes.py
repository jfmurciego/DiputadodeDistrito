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
      en el orden de D-268, el primer peldaño que resuelve (planificador; D-268 deroga la elección de D-83):
      «isla indivisible mayor que el techo» (P > techo y un solo municipio indivisible: ① no puede partirla) →
      peldaño ②, 1 distrito exento de techo; si suelo ≤ P y ⌈P/techo⌉ = n > ⌊P/suelo⌋ y la isla es divisible →
      «isla entre suelo y techo», peldaño ①, n distritos exentos de suelo. El certificado lleva las dos opciones con
      su desviación y la elección.
  - repartir(componentes, K, …, declarado): reparto exacto de K entre componentes que suma K, por orden
    lexicográfico: desviación máxima |P/k − objetivo|/objetivo, después la suma de desviaciones y, como desempate,
    la distancia a Hamilton (cuota K·P/Ptotal). Si no existe: certificado «reparto de K imposible». Un reparto
    declarado por el propietario (P09, clase b) se respeta si suma K y cada componente está en sus distritos
    permitidos; si no, FALLA CERRADO con RepartoDeclaradoError y su código (COMPONENTES_DECLARADO_SUMA_K o
    COMPONENTES_DECLARADO_FUERA). El informe dice si coincide con el exacto.
  - comprobar_declarado(componentes por partición, declarado por partición, …): lo mismo para lo que declara un
    contrato (province_districts por provincia o partición, que puede tener varios componentes físicos): K de la
    partición alcanzable sumando los distritos permitidos de sus componentes, con las exenciones declaradas.
  Distritos permitidos de un componente: el intervalo [⌈P/techo⌉, ⌊P/suelo⌋]; si está vacío, solo el valor de su
  clase (la relajación que justifica su certificado). Una exención declarada de suelo (de la partición o de un
  municipio del componente) quita el límite superior; una de techo (D-83) admite 1 distrito. Cálculo exacto por
  programación dinámica sobre la suma (no CP-SAT: el problema es una suma de enteros con pocos valores por componente).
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
DECLARADO_SUMA = "COMPONENTES_DECLARADO_SUMA_K"
DECLARADO_FUERA = "COMPONENTES_DECLARADO_FUERA"
CLASES = {MENOR: "isla menor que un distrito", INDIVISIBLE: "isla indivisible mayor que el techo",
          ENTRE: "isla entre suelo y techo", IMPOSIBLE: "reparto de K imposible"}


class RepartoDeclaradoError(ValueError):
    """Reparto declarado imposible (falla cerrado): `codigo` y `detalle`."""

    def __init__(self, codigo: str, lectura: str, detalle: dict):
        super().__init__(f"{codigo}: {lectura}")
        self.codigo, self.lectura, self.detalle = codigo, lectura, detalle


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
    if p > techo and len(c.municipios) == 1 and c.municipios[0][1] <= limite_atomico:
        # ① no resuelve: la isla es un solo municipio indivisible y no se puede partir → ② (D-268, en orden)
        d2 = desviacion(p, 1, objetivo)
        prueba = {"tipo": "aritmetica", "regla": "R-POB-TECHO+R-ATOM",
                  "desigualdad": f"{techo} < {p} ≤ límite atómico {limite_atomico}",
                  "opciones": {"peldaño_1": {"resuelve": False, "motivo": "un solo municipio indivisible"},
                               "peldaño_2": {"distritos": 1, "exencion": "techo", "desviacion_maxima": str(d2)}},
                  "eleccion": "peldaño_2", "criterio": "orden D-268: el primero que resuelve"}
        return {**base, "permitidos": [1], "exencion": {1: "techo"}, "clase": INDIVISIBLE, "certificado": _cert(
            c, INDIVISIBLE, base, prueba,
            f"{c.id} es un solo municipio indivisible de {_miles(p)} habitantes, por encima del techo "
            f"({_miles(math.floor(techo))}): forma 1 distrito exento de techo.")}
    if lo <= hi:
        return {**base, "permitidos": list(range(lo, hi + 1)), "exencion": {}, "clase": None, "certificado": None}
    # intervalo vacío y divisible: ① resuelve (n = ⌈P/techo⌉ distritos, cada uno ≤ techo, exentos de suelo) y es el
    # primero en el orden de D-268 (que deroga la elección por territorio de D-83). La desviación de ② se informa.
    n = lo
    d1 = desviacion(p, n, objetivo)
    d2 = desviacion(p, n - 1, objetivo)
    prueba = {"tipo": "aritmetica", "regla": "R-POB-SUELO+R-POB-TECHO",
              "desigualdad": f"⌈{p}/{techo}⌉ = {n} > ⌊{p}/{suelo}⌋ = {hi}",
              "opciones": {"peldaño_1": {"distritos": n, "exencion": "suelo", "desviacion_maxima": str(d1)},
                           "peldaño_2": {"distritos": n - 1, "exencion": "techo", "desviacion_maxima": str(d2),
                                         **({} if n == 2 else {"admisible": False,
                                                               "motivo": "techo exento solo con un distrito"})}},
              "eleccion": "peldaño_1", "criterio": "orden D-268: el primero que resuelve (deroga D-83)"}
    lectura = (f"{c.id} tiene {_miles(p)} habitantes: con {n} distritos quedan bajo el suelo y con {n - 1} sobre el "
               f"techo; forma {n} distritos exentos de suelo (peldaño ①, desviación máxima {float(d1):.3f}; ② daría "
               f"{float(d2):.3f}).")
    return {**base, "permitidos": [n], "exencion": {n: "suelo"}, "clase": ENTRE,
            "certificado": _cert(c, ENTRE, base, prueba, lectura)}


def _cert(c: Componente, clase: str, base: dict, prueba: dict, lectura: str) -> dict:
    return {"schema": ESQUEMA, "version": VERSION, "clase": clase, "clase_legible": CLASES[clase],
            "componente": c.id, "municipios": [list(m) for m in c.municipios], **{k: base[k] for k in (
                "poblacion", "intervalo", "suelo", "techo", "objetivo")}, "prueba": prueba,
            "lectura": f"Clase «{CLASES[clase]}»: {lectura}"}


def repartir(comps: list[Componente], k_total: int, objetivo: Fraction, suelo: Fraction, techo: Fraction,
             limite_atomico: Fraction, declarado: Mapping[str, int] | None = None,
             permitidos: Mapping[str, list[int]] | None = None) -> dict:
    """Reparto exacto de K entre componentes (ver cabecera). Devuelve el informe; `certificado` no nulo si es
    imposible repartir K con los distritos permitidos. `permitidos`: los de cada componente con las exenciones
    declaradas (permitidos_declarados), si se dan; si no, los de su clase."""
    cl = {c.id: clasificar(c, objetivo, suelo, techo, limite_atomico) for c in comps}
    for cid, ks in (permitidos or {}).items():
        if cid in cl:
            cl[cid] = {**cl[cid], "permitidos": sorted(ks)}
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
        _exigir_declarado(dec, k_total, {c.id: cl[c.id]["permitidos"] for c in comps})
        inf["declarado"] = {"reparto": dec, "coincide_con_exacto": dec == reparto}
    return inf


def _exigir_declarado(dec: Mapping[str, int], k_total: int, permitidos: Mapping[str, list[int]]) -> None:
    """Falla cerrado si el reparto declarado no suma K o deja una unidad fuera de sus distritos permitidos."""
    if set(dec) != set(permitidos):
        raise RepartoDeclaradoError(DECLARADO_FUERA, f"el reparto declarado nombra {sorted(dec)} y las unidades son "
                                                     f"{sorted(permitidos)}", {"declarado": dict(dec)})
    if sum(dec.values()) != k_total:
        raise RepartoDeclaradoError(DECLARADO_SUMA, f"el reparto declarado suma {sum(dec.values())} y K es {k_total}",
                                    {"declarado": dict(dec), "k": k_total})
    fuera = {u: {"declarado": dec[u], "permitidos": list(permitidos[u])} for u in sorted(dec)
             if dec[u] not in permitidos[u]}
    if fuera:
        raise RepartoDeclaradoError(DECLARADO_FUERA, "; ".join(
            f"{u} declara {v['declarado']} distritos y admite {v['permitidos'] or 'ninguno'}" for u, v in fuera.items()),
            {"declarado": dict(dec), "fuera": fuera})


def permitidos_declarados(c: Componente, objetivo: Fraction, suelo: Fraction, techo: Fraction,
                          limite_atomico: Fraction, *, exento_suelo: bool = False, exento_techo: bool = False,
                          tope: int = 0) -> list[int]:
    """Distritos que un componente admite con las exenciones DECLARADAS: el intervalo (o el valor de su clase si está
    vacío); sin límite superior (hasta `tope`) si está exento de suelo; 1 si está exento de techo (D-83)."""
    perm = set(clasificar(c, objetivo, suelo, techo, limite_atomico)["permitidos"])
    if exento_suelo:
        perm |= set(range(max(1, math.ceil(Fraction(c.poblacion) / techo)), tope + 1))
    if exento_techo:
        perm.add(1)
    return sorted(perm)


def comprobar_declarado(por_particion: Mapping[str, list[Componente]], declarado: Mapping[str, int], k_total: int,
                        objetivo: Fraction, suelo: Fraction, techo: Fraction, limite_atomico: Fraction, *,
                        exentas_suelo: Iterable[str] = (), exentas_techo: Iterable[str] = (),
                        municipios_exentos_suelo: Iterable[str] = ()) -> dict:
    """Comprueba lo que declara el contrato (K por provincia o partición) contra los componentes físicos de cada una.
    Falla cerrado (RepartoDeclaradoError) si no suma K o si el K de una partición no se alcanza sumando los distritos
    permitidos de sus componentes (con las exenciones declaradas). Devuelve, por partición, los permitidos de cada
    componente y los K alcanzables."""
    dec = {str(a): int(b) for a, b in declarado.items()}
    exs, ext = set(map(str, exentas_suelo)), set(map(str, exentas_techo))
    mex = {str(m)[:5] for m in municipios_exentos_suelo}
    alcanzables, detalle = {}, {}
    for p, cs in sorted(por_particion.items()):
        tope = max(dec.get(p, 0), 1)
        per = {c.id: permitidos_declarados(
            c, objetivo, suelo, techo, limite_atomico, tope=tope, exento_techo=p in ext,
            exento_suelo=p in exs or any(str(m)[:5] in mex for m, _ in c.municipios)) for c in cs}
        sumas = {0}
        for c in cs:
            sumas = {a + k for a in sumas for k in per[c.id] if a + k <= tope}
        alcanzables[p] = sorted(sumas - {0}) if cs else []
        detalle[p] = {"declarado": dec.get(p), "componentes": per, "alcanzables": alcanzables[p]}
    _exigir_declarado(dec, k_total, alcanzables)
    return {"particiones": detalle}
