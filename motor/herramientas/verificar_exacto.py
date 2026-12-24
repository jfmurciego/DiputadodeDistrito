#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verificador independiente del resultado del «exacto» de Deslinde (M-A3-15).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.0
NOMBRE DE VERSIÓN: Verificador del exacto · SIN_CIERRE no es SIN_SOLUCION
FECHA: 2026-12-20
ESTADO: candidato
CAMBIOS: 1.1.0 — (M-A3-04) reconoce el estado SIN_CIERRE del exacto 1.3.0 (sin plan y sin prueba de imposibilidad: la etapa terminó UNKNOWN, o el plan del modelo no lo acepta el núcleo): nunca da 0
  (no afirma nada que reproducir) y, con ≤ MAX_ATOMOS átomos, deja en el veredicto la evidencia que el solver no dio (hay reparto(s) válido(s), o
  no hay ninguno); un SIN_CIERRE cuya última etapa figura INFEASIBLE es incoherente (DIFIERE). SIN_SOLUCION, OPTIMO y MEJOR_VALIDO: sin cambios.
  1.0.0 — fichero nuevo.
MOTIVO: 1.1.0 — H-A3-04 de la auditoría del 17-12-2026: el exacto devolvía SIN_SOLUCION también cuando solo «no había encontrado» plan; el verificador
  tenía que tratar ese estado como una imposibilidad por declarar y no tenía dónde decir «no cerró».
  1.0.0 — la auditoría A3 (H-A3-05, M-A3-15) vio que el estado `OPTIMO` o `SIN_SOLUCION` del exacto solo se puede «verificar» volviendo a
  ejecutar CP-SAT (el mismo solver y el mismo modelo), que `SIN_SOLUCION` también significa «no encontrado» y que ni el modelo ni las cotas por
  etapa salen de la máquina que resolvió. Un tercero necesita comprobar el resultado sin confiar en el solver ni en el repositorio.
ANTERIOR: archivo/legacy/herramientas/verificar_exacto_v1.0.0_20261220.py
QUÉ HACE: solo biblioteca estándar (no importa OR-Tools ni Deslinde al cargarse). Dado el bloque del exacto y la instancia a nivel de átomo,
  comprueba por su cuenta (predicados y clave D8 propios, sin CP-SAT):
    · el plan declarado: cumple suelo, techo, tolerancia dura (si el criterio la pide), agrupación de átomos, núcleos cerrados,
      contigüidad y disciplina municipal; y sus cinco términos D8 recalculados igualan los `valor` de las etapas cerradas
      (OPTIMAL/CONSTANTE) y no superan el de las abiertas (FEASIBLE: el objetivo del solver lleva variables de holgura y es una
      cota superior del término real);
    · `OPTIMO`: ningún plan válido tiene una clave D8 menor (enumeración exhaustiva con ≤ MAX_ATOMOS átomos); con más átomos o sin
      presupuesto, solo se acepta si cada etapa iguala una cota inferior demostrable aquí (0 en los recuentos, 2·objetivo en el exceso,
      el resto de la división en el desvío) y, si no, se declara indecidible;
    · `SIN_SOLUCION`: ningún reparto cumple las reglas (enumeración); si el solver la dio como UNKNOWN y la enumeración la confirma, lo dice;
    · `SIN_CIERRE` (exacto ≥ 1.3.0): sin plan y sin prueba (etapa UNKNOWN, o plan del modelo rechazado por el núcleo); no hay nada que reproducir, así que siempre sale 2, con la evidencia de
      la enumeración cuando cabe (reparto(s) válido(s) hallados: el exacto no cerró un caso con solución; ninguno: la imposibilidad es cierta y la
      prueba es de la enumeración, no del solver); si la última etapa declarada es INFEASIBLE, el estado es incoherente y sale 1;
    · `MEJOR_VALIDO`: el plan es válido, sus valores cuadran y las etapas que el solver dio por cerradas son de verdad el óptimo del prefijo;
    · las cotas (`cota` de cada etapa) no superan el óptimo real de la etapa (una cota falsa deja de pasar), también cuando no hay
      enumeración (entonces se comparan con el valor demostrado de la etapa cerrada o, en la abierta, con el del plan).
  Código de salida: 0 solo si el estado declarado se reproduce; 1 si difiere (o el plan/las cotas son falsos); 2 si no puede decidir
  (sin plan, estado NO_APLICA, entrada mal formada, más átomos o nodos que el límite): nunca 0 por no haber comprobado nada.
USO: python motor/herramientas/verificar_exacto.py --instancia I.json[.gz] --resultado COMPETICION.json [--plan PLAN.json]
     [--sha256-instancia HEX] [--max-atomos 20] [--max-nodos 1000000] [--json]
ENTRADAS (formatos reales, no inventados):
  --resultado  `p30_motor2/COMPETICION.json` que escribe `deslinde/informe.py:escribir` (clave `exacto` = el `info` que devuelve
               `deslinde/exacto.py:resolver`: version, version_fichero, aplicable, estado, motivo, atomos, tamano, ortools y
               `etapas` = [[nombre, estado CP-SAT, valor, cota], ...] con nombre en ETAPAS) o el bloque suelto. `P30.json` hoy no lo
               lleva (ver propuesta de M-A3-15 en el registro): si algún día trae `exacto`, vale igual.
  --plan       JSON {unidad: distrito}: el plan del exacto, el que arma `exacto.a_plan` (las unidades son las `secs` de los átomos de la
               instancia). OJO: `p30_motor2/PLAN_GANADOR.json` solo existe cuando el ganador de la competición NO es el plan canónico
               (`ddd_motor2/produccion.py`, rama «P30_GANA_OTRO_PLAN»); si el ganador es el canónico no se escribe y hay que sacar el plan
               del exacto de otro sitio (propuesta (f) del registro: `PLAN_EXACTO.json`). Un plan ganador de otro candidato NO sirve.
  --instancia  esquema `ddd.exacto.instancia/1` (abajo), el modelo del exacto sin CP-SAT. Lo escribe `instancia_desde_modelo` +
               `escribir_instancia` (importan Deslinde solo cuando se llaman) o se redacta a mano.
ESQUEMA ddd.exacto.instancia/1 (JSON): esquema; k (≥2); objetivo, suelo, techo, tolerancia (enteros o cadenas «a/b»: son los exactos
  de `Reglas.limites`); tolerancia_dura, contiguidad, disciplina_municipal (bool); max_mixtos (int); atomos [{secs [ids de unidad],
  pob, grupo (átomos con el mismo grupo van al mismo distrito), nucleos [id|null] (def. [null]), claves [[clave|null, pob]] (def. [])}];
  aristas [[i, j]] entre átomos; demarcaciones [[i, ...]] (partidos y comarcas con ≥ 2 átomos, uno por cada demarcación: partir
  una suma 1 a «partidas»); fronteras_mm [[i, j, mm]] (suma de mm entre pares de átomos con distinto distrito).
LÍMITES DECLARADOS: no re-resuelve con otro solver (HiGHS/scipy): con más de MAX_ATOMOS átomos solo certifica lo que iguala una cota trivial;
  la instancia exportada comparte con el exacto la construcción de los átomos y los límites (`atomos`, `Reglas.limites`): lo que se
  verifica es el solver y su modelo sobre ESA instancia, no la fidelidad del exportador (la fija el sha256 que pide `--sha256-instancia`).
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import math
import re
import sys
import zlib
from fractions import Fraction
from pathlib import Path

VERSION = "1.1.0"
ESQUEMA = "ddd.exacto.instancia/1"
ETAPAS = ("fuera", "exceso_8", "partidas", "frontera_mm", "desvio")  # el orden de deslinde/exacto.py (ETAPAS)
TOPE_D8 = Fraction(2, 25)  # 8 %, como deslinde/exacto.py (TOPE_D8)
CERRADAS = ("OPTIMAL", "CONSTANTE")
MAX_ATOMOS = 20
MAX_NODOS = 1_000_000
OK, DIFIERE, INDECISO = 0, 1, 2


class ErrorEntrada(ValueError):
    """La instancia, el resultado o el plan no son lo que el esquema documenta (la herramienta sale con 2)."""


class PlanIncompatible(ValueError):
    """El plan declarado no es un reparto de esta instancia (otras unidades o un átomo partido): el resultado es falso (sale con 1)."""


class _Presupuesto(Exception):
    pass


# --------------------------------------------------------------------------- instancia
def _entero(x, nombre, minimo=None):
    if isinstance(x, bool) or not isinstance(x, int):
        raise ErrorEntrada(f"{nombre}: debe ser un entero (recibido {x!r})")
    if minimo is not None and x < minimo:
        raise ErrorEntrada(f"{nombre}: debe ser >= {minimo} (recibido {x})")
    return x


_FRACCION = re.compile(r"-?[0-9]{1,30}(?:/[0-9]{1,30})?")  # lo que escribe `str(Fraction)`; sin exponentes ni decimales (1e999999 no es un número de aquí)


def _fraccion(x, nombre):
    if isinstance(x, bool) or not isinstance(x, (int, str)):
        raise ErrorEntrada(f"{nombre}: debe ser un entero o una cadena «a/b» (recibido {x!r})")
    if isinstance(x, str) and not _FRACCION.fullmatch(x):
        raise ErrorEntrada(f"{nombre}: debe ser un entero o una cadena «a/b» de hasta 30 cifras (recibido {x[:40]!r})")
    if isinstance(x, int) and abs(x).bit_length() > 100:
        raise ErrorEntrada(f"{nombre}: entero desmesurado (más de 100 bits)")
    try:
        return Fraction(x)
    except (ValueError, ZeroDivisionError) as exc:
        raise ErrorEntrada(f"{nombre}: fracción no válida ({x!r})") from exc


def _lista(x, nombre):
    if not isinstance(x, list):
        raise ErrorEntrada(f"{nombre}: debe ser una lista (recibido {type(x).__name__})")
    return x


def _booleano(x, nombre):
    if not isinstance(x, bool):
        raise ErrorEntrada(f"{nombre}: debe ser true/false (recibido {x!r})")
    return x


class Instancia:
    """El modelo del exacto a nivel de átomo, validado. Todo en enteros y fracciones exactas (nada de flotantes)."""

    def __init__(self, datos):
        if not isinstance(datos, dict) or datos.get("esquema") != ESQUEMA:
            raise ErrorEntrada(f"la instancia no declara esquema {ESQUEMA}")
        self.k = _entero(datos.get("k"), "k", 2)
        self.objetivo = _fraccion(datos.get("objetivo"), "objetivo")
        self.suelo = _fraccion(datos.get("suelo"), "suelo")
        self.techo = _fraccion(datos.get("techo"), "techo")
        self.tolerancia = _fraccion(datos.get("tolerancia"), "tolerancia")
        self.tolerancia_dura = _booleano(datos.get("tolerancia_dura"), "tolerancia_dura")
        self.contiguidad = _booleano(datos.get("contiguidad"), "contiguidad")
        self.disciplina = _booleano(datos.get("disciplina_municipal"), "disciplina_municipal")
        self.max_mixtos = _entero(datos.get("max_mixtos", 1), "max_mixtos", 1)
        crudos = datos.get("atomos")
        if not isinstance(crudos, list) or not crudos:
            raise ErrorEntrada("atomos: lista no vacía")
        self.n = len(crudos)
        self.secs, self.pob, self.grupo, self.nucleos, self.claves = [], [], [], [], []
        vistas: set = set()
        for i, a in enumerate(crudos):
            if not isinstance(a, dict):
                raise ErrorEntrada(f"atomos[{i}]: debe ser un objeto")
            secs = a.get("secs")
            if not isinstance(secs, list) or not secs or not all(isinstance(s, str) for s in secs):
                raise ErrorEntrada(f"atomos[{i}].secs: lista no vacía de cadenas")
            if vistas & set(secs) or len(set(secs)) != len(secs):
                raise ErrorEntrada(f"atomos[{i}].secs: unidades repetidas")
            vistas |= set(secs)
            self.secs.append(list(secs))
            self.pob.append(_entero(a.get("pob"), f"atomos[{i}].pob", 0))
            self.grupo.append(_entero(a.get("grupo", i), f"atomos[{i}].grupo"))
            nu = a.get("nucleos", [None])
            if not isinstance(nu, list) or not all(x is None or isinstance(x, str) for x in nu):
                raise ErrorEntrada(f"atomos[{i}].nucleos: lista de cadenas o null")
            self.nucleos.append(frozenset(nu))
            cl: dict = {}
            for par in _lista(a.get("claves", []), f"atomos[{i}].claves"):
                if not (isinstance(par, list) and len(par) == 2 and (par[0] is None or isinstance(par[0], str))):
                    raise ErrorEntrada(f"atomos[{i}].claves: pares [clave|null, población]")
                cl[par[0]] = cl.get(par[0], 0) + _entero(par[1], f"atomos[{i}].claves", 0)
            self.claves.append(cl)
        self.total = sum(self.pob)
        if self.objetivo != Fraction(self.total, self.k):
            raise ErrorEntrada(f"objetivo {self.objetivo} distinto de población/K = {Fraction(self.total, self.k)}")
        if not (0 <= self.suelo <= self.objetivo <= self.techo) or self.tolerancia < 0:
            raise ErrorEntrada("límites incoherentes: se exige 0 <= suelo <= objetivo <= techo y tolerancia >= 0")
        self.aristas = []
        for par in _lista(datos.get("aristas", []), "aristas"):
            if not (isinstance(par, list) and len(par) == 2):
                raise ErrorEntrada("aristas: pares [i, j]")
            i, j = (_entero(x, "aristas", 0) for x in par)
            if i == j or i >= self.n or j >= self.n:
                raise ErrorEntrada(f"aristas: par no válido {par}")
            self.aristas.append((min(i, j), max(i, j)))
        self.vecinos = [set() for _ in range(self.n)]
        for i, j in self.aristas:
            self.vecinos[i].add(j)
            self.vecinos[j].add(i)
        self.demarcaciones = []
        for g in _lista(datos.get("demarcaciones", []), "demarcaciones"):
            if not isinstance(g, list):
                raise ErrorEntrada("demarcaciones: lista de listas de índices de átomo")
            idx = [_entero(x, "demarcaciones", 0) for x in g]
            if any(x >= self.n for x in idx):
                raise ErrorEntrada("demarcaciones: índice de átomo fuera de rango")
            self.demarcaciones.append(sorted(set(idx)))
        self.fronteras = []
        for t in _lista(datos.get("fronteras_mm", []), "fronteras_mm"):
            if not (isinstance(t, list) and len(t) == 3):
                raise ErrorEntrada("fronteras_mm: ternas [i, j, mm]")
            i, j, mm = (_entero(x, "fronteras_mm", 0) for x in t)
            if i >= self.n or j >= self.n:
                raise ErrorEntrada("fronteras_mm: índice de átomo fuera de rango")
            self.fronteras.append((i, j, mm))
        self._derivar()

    def _derivar(self):
        """Lo que el modelo del exacto calcula una vez: números, cotas de población, grupos, núcleos y disciplina municipal."""
        self.num, self.den = self.objetivo.numerator, self.objetivo.denominator
        self.pob_min = math.ceil(self.suelo)
        self.pob_max = math.floor(self.techo)
        if self.tolerancia_dura:
            self.pob_max = min(self.pob_max, math.floor(self.objetivo + self.tolerancia))
            self.pob_min = max(self.pob_min, math.ceil(self.objetivo - self.tolerancia))
        self.tol_den = math.floor(self.tolerancia * self.den)  # den·|p − objetivo| <= tol_den  ⇔  dentro de tolerancia
        por_grupo: dict = {}
        for i, g in enumerate(self.grupo):
            por_grupo.setdefault(g, []).append(i)
        self.grupos = [idx for idx in por_grupo.values() if len(idx) > 1]
        self.nucleo_ancla = []  # (ancla, átomos que no pueden compartir distrito con ella)
        for nu in sorted({x for s in self.nucleos for x in s if x is not None}):
            ancla = min(i for i, s in enumerate(self.nucleos) if nu in s)
            self.nucleo_ancla.append((ancla, [j for j, s in enumerate(self.nucleos) if s != {nu}]))
        self.por_clave: dict = {}
        self.pob_clave: dict = {}
        for i, cl in enumerate(self.claves):
            for c, p in cl.items():
                self.por_clave.setdefault(c, []).append(i)
                self.pob_clave[c] = self.pob_clave.get(c, 0) + p
        self.rango_clave = {}
        for c, pc in self.pob_clave.items():
            self.rango_clave[c] = (max(1, math.ceil(Fraction(pc) / self.techo)) if pc > 0 else 1,
                                   max(1, math.ceil(Fraction(pc) / self.objetivo)) if pc > 0 else 1)

    # ---- los predicados (independientes de CP-SAT)
    def violaciones(self, etiq) -> list[str]:
        """Reglas del modelo del exacto sobre un reparto (etiqueta de distrito por átomo): lista vacía si se cumplen todas."""
        v: list[str] = []
        etiquetas = sorted(set(etiq), key=str)
        if len(etiquetas) != self.k:
            v.append(f"hay {len(etiquetas)} distritos y K={self.k}")
        pobd: dict = {}
        for i, e in enumerate(etiq):
            pobd[e] = pobd.get(e, 0) + self.pob[i]
        for e in etiquetas:
            if pobd[e] < self.pob_min:
                v.append(f"distrito {e}: población {pobd[e]} bajo el suelo {self.pob_min}")
            if pobd[e] > self.pob_max:
                v.append(f"distrito {e}: población {pobd[e]} sobre el techo {self.pob_max}")
        for idx in self.grupos:
            if len({etiq[i] for i in idx}) > 1:
                v.append(f"los átomos {idx} deben ir juntos")
        for ancla, fuera in self.nucleo_ancla:
            if any(etiq[j] == etiq[ancla] for j in fuera):
                v.append(f"núcleo cerrado del átomo {ancla} compartido con otro átomo")
        if self.contiguidad:
            for e in etiquetas:
                miembros = {i for i, x in enumerate(etiq) if x == e}
                visto, pila = set(), [min(miembros)]
                while pila:
                    a = pila.pop()
                    if a not in visto:
                        visto.add(a)
                        pila.extend(b for b in self.vecinos[a] if b in miembros and b not in visto)
                if visto != miembros:
                    v.append(f"distrito {e} no es contiguo")
        if self.disciplina:
            claves_de = {e: set() for e in etiquetas}
            for i, e in enumerate(etiq):
                claves_de[e].update(self.claves[i])
            for c, idx in self.por_clave.items():
                ds = {etiq[i] for i in idx}
                lo, hi = self.rango_clave[c]
                if not lo <= len(ds) <= hi:
                    v.append(f"clave {c!r} en {len(ds)} distritos (permitido {lo}..{hi})")
                elif hi > 1 and len(ds) >= 2 and sum(1 for e in ds if len(claves_de[e]) >= 2) > self.max_mixtos:
                    v.append(f"clave {c!r} partida con más de {self.max_mixtos} distritos mixtos")
        return v

    def clave(self, etiq) -> tuple[int, int, int, int, int]:
        """Los cinco términos D8 (los de ETAPAS) de un reparto, en las unidades enteras del modelo del exacto."""
        pobd: dict = {}
        for i, e in enumerate(etiq):
            pobd[e] = pobd.get(e, 0) + self.pob[i]
        dev = [abs(self.den * p - self.num) for p in pobd.values()]
        dentro = [d for d in dev if d <= self.tol_den]
        exceso = max([TOPE_D8.numerator * self.num] + [TOPE_D8.denominator * d for d in dentro])
        partidas = sum(1 for g in self.demarcaciones if len({etiq[i] for i in g}) > 1)
        corte = sum(mm for i, j, mm in self.fronteras if etiq[i] != etiq[j])
        return (len(dev) - len(dentro), exceso, partidas, corte, max(dev))

    def cotas_triviales(self) -> tuple[int, int, int, int, int]:
        """Cota inferior demostrable de cada término sobre cualquier reparto: recuentos y frontera >= 0; el exceso >= 2·objetivo
        (suelo de su dominio); den·|p − objetivo| es congruente con −num módulo den, así que el desvío >= la distancia al múltiplo."""
        resto = (-self.num) % self.den
        return (0, TOPE_D8.numerator * self.num, 0, 0, min(resto, self.den - resto))

    def etiquetas_de_plan(self, plan) -> list[str]:
        if not isinstance(plan, dict):
            raise ErrorEntrada("el plan debe ser un objeto {unidad: distrito}")
        unidades = {s for secs in self.secs for s in secs}
        if set(plan) != unidades:
            raise PlanIncompatible(f"el plan no cubre las unidades de la instancia: {len(unidades - set(plan))} sin distrito y "
                                   f"{len(set(plan) - unidades)} de más")
        etiq = []
        for i, secs in enumerate(self.secs):
            ls = {str(plan[s]) for s in secs}
            if len(ls) != 1:
                raise PlanIncompatible(f"el plan parte el átomo {i} (unidades que van juntas) entre {sorted(ls)}")
            etiq.append(ls.pop())
        return etiq

    def plan_de_etiquetas(self, etiq) -> dict[str, str]:
        return {s: f"X{etiq[i]}" for i, secs in enumerate(self.secs) for s in secs}


# --------------------------------------------------------------------------- enumeración exhaustiva
def enumerar(inst: Instancia, max_nodos: int = MAX_NODOS) -> dict:
    """Todos los repartos en K distritos conexos (si hay contigüidad) con la población en [suelo, techo], cada uno una vez (distritos
    ordenados por su átomo menor), filtrados por TODOS los predicados de `Instancia.violaciones`. La poda solo descarta lo que no
    puede ser válido (distrito disconexo, sobre el techo, resto fuera de [(K−d)·suelo, (K−d)·techo]). Devuelve completo (¿terminó
    sin agotar nodos?), factibles, la mejor clave D8, un testigo (etiquetas), cuántos repartos la igualan y los nodos usados."""
    n, k = inst.n, inst.k
    res = {"completo": False, "factibles": 0, "mejor": None, "testigo": None, "iguales": 0, "nodos": 0}
    if n < k:  # no caben K distritos no vacíos
        res["completo"] = True
        return res
    todo = (1 << n) - 1
    adj = [sum(1 << j for j in inst.vecinos[i]) for i in range(n)] if inst.contiguidad else [todo & ~(1 << i) for i in range(n)]
    pob, lo, hi = inst.pob, inst.pob_min, inst.pob_max
    nodos = [0]

    def gasto():
        nodos[0] += 1
        if nodos[0] > max_nodos:
            raise _Presupuesto()

    def conexos(semilla, resto):
        def rec(S, ps, vec, excl):
            gasto()
            yield S, ps
            cand, ex = vec & ~S & ~excl & resto, excl
            while cand:
                b = cand & -cand
                cand ^= b
                v = b.bit_length() - 1
                if ps + pob[v] <= hi:
                    yield from rec(S | b, ps + pob[v], vec | adj[v], ex)
                ex |= b

        if pob[semilla] <= hi:
            yield from rec(1 << semilla, pob[semilla], adj[semilla], 0)

    def partir(resto, pres, quedan, acum):
        if quedan == 1:
            gasto()
            yield acum + [resto]
            return
        for S, ps in conexos((resto & -resto).bit_length() - 1, resto):
            r2, p2 = resto & ~S, pres - ps
            if ps >= lo and r2 and (quedan - 1) * lo <= p2 <= (quedan - 1) * hi:
                yield from partir(r2, p2, quedan - 1, acum + [S])

    try:
        for masks in partir(todo, inst.total, k, []):
            etiq = [0] * n
            for d, m in enumerate(masks):
                while m:
                    b = m & -m
                    etiq[b.bit_length() - 1] = d
                    m ^= b
            if inst.violaciones(etiq):
                continue
            c = inst.clave(etiq)
            res["factibles"] += 1
            if res["mejor"] is None or c < res["mejor"]:
                res["mejor"], res["testigo"], res["iguales"] = c, etiq, 1
            elif c == res["mejor"]:
                res["iguales"] += 1
        res["completo"] = True
    except (_Presupuesto, RecursionError):  # sin decidir: nunca un resultado a medias como completo
        pass
    res["nodos"] = nodos[0]
    return res


# --------------------------------------------------------------------------- lo declarado
def leer_etapas(declarado: dict) -> list[tuple]:
    """`etapas` del bloque del exacto: [[nombre, estado CP-SAT, valor, cota], ...] con los nombres de ETAPAS en orden."""
    crudas = declarado.get("etapas") or []
    if not isinstance(crudas, list) or len(crudas) > len(ETAPAS):
        raise ErrorEntrada("etapas: lista de a lo sumo cinco etapas")
    out = []
    for i, e in enumerate(crudas):
        if not (isinstance(e, (list, tuple)) and len(e) == 4 and e[0] == ETAPAS[i] and isinstance(e[1], str)):
            raise ErrorEntrada(f"etapas[{i}]: se esperaba [{ETAPAS[i]!r}, estado, valor, cota]")
        for x in e[2:]:
            if x is not None and (isinstance(x, bool) or not isinstance(x, int)):
                raise ErrorEntrada(f"etapas[{i}]: valor y cota deben ser enteros o null")
        out.append(tuple(e))
    return out


def bloque_exacto(obj) -> dict:
    """El `info` del exacto dentro de COMPETICION.json (clave `exacto`), de un P30.json que lo lleve o suelto."""
    if isinstance(obj, dict) and isinstance(obj.get("exacto"), dict):
        return obj["exacto"]
    if isinstance(obj, dict) and isinstance(obj.get("estado"), str):
        return obj
    raise ErrorEntrada("el resultado no trae un bloque «exacto» ni un «estado»")


def _veredicto(declarado):
    return {"estado_declarado": declarado.get("estado"), "motivo_declarado": declarado.get("motivo"), "estado_verificado": None, "codigo": INDECISO, "motivo": "",
            "discrepancias": [], "notas": [], "enumeracion": None, "testigo": None}


def _fin(v, codigo, verificado, motivo):
    v.update(codigo=codigo, estado_verificado=verificado, motivo=motivo)
    return v


def _comprobar_plan(inst, plan, etapas, v):
    """Plan declarado: ¿es un reparto válido de la instancia y cuadran sus términos con los `valor` de las etapas?
    Devuelve (etiquetas, clave) o (None, None) si hay discrepancias (ya anotadas en v)."""
    try:
        etiq = inst.etiquetas_de_plan(plan)
    except PlanIncompatible as exc:
        v["discrepancias"].append(str(exc))
        return None, None
    malas = inst.violaciones(etiq)
    clave = inst.clave(etiq)
    if malas:
        v["discrepancias"].append("el plan declarado no es válido: " + "; ".join(malas[:5]))
    for (nombre, estado, valor, _), calculado in zip(etapas, clave):
        if valor is None:
            continue
        if estado in CERRADAS:
            if valor != calculado:
                v["discrepancias"].append(f"etapa {nombre}: declara {valor} (cerrada) y el plan da {calculado}")
        elif calculado > valor:  # abierta (FEASIBLE): el objetivo del solver lleva holguras y es una cota superior del término real
            v["discrepancias"].append(f"etapa {nombre}: declara {valor} (abierta) y el plan da {calculado}, que es más")
    return (None, None) if v["discrepancias"] else (etiq, clave)


def _comprobar_cotas(etapas, limites, hasta, v, que="el óptimo real"):
    """Una cota declarada no puede superar `limites[i]`: el óptimo real de su etapa (con el prefijo ya verificado) o, sin enumeración,
    el valor demostrado de la etapa cerrada y el que da el plan en la abierta (el óptimo de la abierta no puede ser mayor que el del plan)."""
    for (nombre, _, _, cota), real in list(zip(etapas, limites))[:hasta]:
        if cota is not None and cota > real:
            v["discrepancias"].append(f"etapa {nombre}: cota declarada {cota} mayor que {que} {real}")


RECHAZADO_POR_EL_NUCLEO = "el plan del modelo no cumple el núcleo"  # el motivo literal de exacto.py cuando CP-SAT halló plan y `valido` lo rechazó


def _sin_solucion(inst, etapas, v, max_atomos, max_nodos):
    if str(v.get("motivo_declarado") or "").startswith(RECHAZADO_POR_EL_NUCLEO):
        return _fin(v, INDECISO, None, "SIN_SOLUCION porque el núcleo rechazó el plan del modelo: es una divergencia entre el modelo y las "
                                       "reglas del núcleo, que este verificador (reglas del modelo) no puede juzgar")
    if inst.n > max_atomos:
        return _fin(v, INDECISO, None, f"{inst.n} átomos > {max_atomos}: la imposibilidad no se reproduce por enumeración "
                                       "(sin otro solver en esta versión)")
    en = enumerar(inst, max_nodos)
    v["enumeracion"] = {k: en[k] for k in ("completo", "factibles", "mejor", "iguales", "nodos")}
    if en["factibles"]:
        v["testigo"] = inst.plan_de_etiquetas(en["testigo"])
        return _fin(v, DIFIERE, "CON_SOLUCION", f"declara SIN_SOLUCION y hay {en['factibles']} reparto(s) válido(s) "
                                                f"(testigo con clave D8 {en['mejor']})")
    if not en["completo"]:
        return _fin(v, INDECISO, None, f"presupuesto de {max_nodos} nodos agotado sin hallar plan: no se puede afirmar la imposibilidad")
    if etapas and etapas[0][1] != "INFEASIBLE":
        v["notas"].append(f"el solver dio la etapa 1 como {etapas[0][1]}, no como INFEASIBLE: no la había probado; la enumeración sí")
    return _fin(v, OK, "SIN_SOLUCION", "imposibilidad reproducida: ningún reparto cumple las reglas")


def _sin_cierre(inst, etapas, v, max_atomos, max_nodos):
    """SIN_CIERRE (M-A3-04): el solver no halló plan ni probó la imposibilidad. No afirma nada que reproducir: nunca 0. Con ≤ max_atomos
    átomos, la enumeración aporta lo que el solver no dio (hay reparto válido, o no hay ninguno) sin cambiar el código de salida."""
    if etapas and etapas[-1][1] == "INFEASIBLE":
        v["discrepancias"].append(f"declara SIN_CIERRE y la etapa {etapas[-1][0]} figura INFEASIBLE: eso es una imposibilidad probada (SIN_SOLUCION)")
        return _fin(v, DIFIERE, "INCOHERENTE", v["discrepancias"][0])
    if max_atomos < inst.n:
        return _fin(v, INDECISO, None, f"SIN_CIERRE: el solver no cerró la etapa y {inst.n} átomos > {max_atomos}: sin enumeración que aporte evidencia "
                                       "(hace falta re-resolver con más tiempo o con otro solver)")
    declarado = str(v.get("motivo_declarado") or "")
    if declarado.startswith(RECHAZADO_POR_EL_NUCLEO):
        v["notas"].append("el solver halló un plan y el núcleo lo rechazó: el modelo y el núcleo discrepan; este verificador usa las reglas del modelo y no puede juzgar cuál acierta")
    en = enumerar(inst, max_nodos)
    v["enumeracion"] = {k: en[k] for k in ("completo", "factibles", "mejor", "iguales", "nodos")}
    hallados = en["factibles"]
    if hallados:
        v["testigo"] = inst.plan_de_etiquetas(en["testigo"])
        v["notas"].append(f"hay {hallados} reparto(s) válido(s) (mejor clave D8 {en['mejor']}): la instancia tiene solución y el exacto no la cerró")
        return _fin(v, INDECISO, None, "SIN_CIERRE: el solver no halló plan ni probó imposibilidad, y la enumeración sí halla reparto(s) válido(s); "
                                       "no hay un estado del exacto que reproducir")
    if en["completo"] is False:
        return _fin(v, INDECISO, None, f"SIN_CIERRE: presupuesto de {max_nodos} nodos agotado sin hallar plan: ni hay prueba de imposibilidad ni plan")
    v["notas"].append("la enumeración exhaustiva no halla ningún reparto válido: la imposibilidad es cierta, pero la prueba es de la enumeración, no del solver")
    return _fin(v, INDECISO, None, "SIN_CIERRE: el solver no probó la imposibilidad; la enumeración sí la confirma (sería SIN_SOLUCION si el solver la hubiera probado)")


def verificar(inst: Instancia, declarado: dict, plan=None, *, max_atomos: int = MAX_ATOMOS, max_nodos: int = MAX_NODOS) -> dict:
    """Veredicto: codigo 0 (se reproduce), 1 (difiere) o 2 (no puede decidir), con el motivo y las discrepancias."""
    v = _veredicto(declarado)
    estado = declarado.get("estado")
    if estado == "NO_APLICA":
        return _fin(v, INDECISO, None, "NO_APLICA: el exacto no resolvió nada, no hay resultado que verificar")
    if estado not in ("OPTIMO", "MEJOR_VALIDO", "SIN_SOLUCION", "SIN_CIERRE"):
        return _fin(v, INDECISO, None, f"estado {estado!r} no reconocido")
    etapas = leer_etapas(declarado)
    if estado == "SIN_SOLUCION":
        return _sin_solucion(inst, etapas, v, max_atomos, max_nodos)
    if estado == "SIN_CIERRE":
        return _sin_cierre(inst, etapas, v, max_atomos, max_nodos)

    # OPTIMO y MEJOR_VALIDO: hay un plan declarado que comprobar
    cerradas = 0
    for e in etapas:
        if e[1] not in CERRADAS or e[2] is None:
            break
        cerradas += 1
    if estado == "OPTIMO" and (len(etapas) != len(ETAPAS) or cerradas != len(ETAPAS)):
        v["discrepancias"].append("declara OPTIMO y no tiene las cinco etapas cerradas (OPTIMAL/CONSTANTE)")
        return _fin(v, DIFIERE, "INCOHERENTE", v["discrepancias"][0])
    if plan is None:
        return _fin(v, INDECISO, None, f"{estado}: falta el plan (--plan); sin él no hay nada que comprobar del resultado")
    etiq, clave = _comprobar_plan(inst, plan, etapas, v)
    if etiq is None:
        return _fin(v, DIFIERE, "PLAN_FALSO", v["discrepancias"][0])
    v["clave_plan"] = list(clave)
    prefijo = tuple(e[2] for e in etapas[:cerradas])  # lo que el solver dice haber demostrado óptimo
    if not prefijo:  # MEJOR_VALIDO sin etapa cerrada: solo afirma «plan válido», ya comprobado
        return _fin(v, OK, "MEJOR_VALIDO", "plan válido y sus términos cuadran; el solver no declaró ninguna etapa óptima")

    enumera = inst.n <= max_atomos
    en = enumerar(inst, max_nodos) if enumera else None
    if en is not None:
        v["enumeracion"] = {k: en[k] for k in ("completo", "factibles", "mejor", "iguales", "nodos")}
    if en is not None and en["completo"]:
        optimo = en["mejor"]
        if optimo is None:  # el plan declarado es válido y la enumeración no halla ninguno: no puede ser
            return _fin(v, INDECISO, None, "inconsistencia interna del verificador: el plan válido no está entre los enumerados")
        if optimo[:cerradas] != prefijo:
            v["testigo"] = inst.plan_de_etiquetas(en["testigo"])
            v["discrepancias"].append(f"el óptimo real del prefijo es {list(optimo[:cerradas])} y declara {list(prefijo)}")
            return _fin(v, DIFIERE, "OPTIMO_DISTINTO", v["discrepancias"][0])
        _comprobar_cotas(etapas, optimo, min(len(etapas), cerradas + 1), v)
        if v["discrepancias"]:
            return _fin(v, DIFIERE, "COTA_FALSA", v["discrepancias"][0])
        real = "OPTIMO" if tuple(clave) == tuple(optimo) else "MEJOR_VALIDO"
        if estado == "OPTIMO" and real != "OPTIMO":  # defensa: con el prefijo de cinco términos igual no ocurre
            return _fin(v, INDECISO, None, "inconsistencia interna del verificador: el plan válido no alcanza el óptimo enumerado")
        v["notas"].append(f"óptimo real {list(optimo)} (lo alcanzan {en['iguales']} reparto(s)); el plan declarado es {real}")
        return _fin(v, OK, estado, f"{estado} reproducido por enumeración exhaustiva de {en['factibles']} reparto(s) válido(s)")

    # sin enumeración completa: un reparto mejor ya hallado refuta; si no, solo valen las cotas triviales
    if en is not None and en["mejor"] is not None and en["mejor"][:cerradas] < prefijo:
        v["testigo"] = inst.plan_de_etiquetas(en["testigo"])
        v["discrepancias"].append(f"hay un reparto válido con prefijo {list(en['mejor'][:cerradas])} < declarado {list(prefijo)}")
        return _fin(v, DIFIERE, "OPTIMO_DISTINTO", v["discrepancias"][0])
    lb = inst.cotas_triviales()
    if prefijo == lb[:cerradas]:
        # el plan alcanza la cota inferior en cada etapa cerrada, así que ese valor ES el óptimo; en la abierta, el óptimo no pasa del plan
        _comprobar_cotas(etapas, list(prefijo) + list(clave[cerradas:]), min(len(etapas), cerradas + 1), v, "el valor demostrado")
        if v["discrepancias"]:
            return _fin(v, DIFIERE, "COTA_FALSA", v["discrepancias"][0])
        v["notas"].append(f"cada etapa cerrada iguala una cota inferior demostrable {list(lb[:cerradas])}")
        return _fin(v, OK, estado, f"{estado} certificado: plan válido con valores iguales a las cotas inferiores")
    motivo = f"{inst.n} átomos > {max_atomos}" if en is None else f"presupuesto de {max_nodos} nodos agotado"
    return _fin(v, INDECISO, None, f"{motivo} y las etapas {list(prefijo)} no igualan las cotas triviales {list(lb[:cerradas])}: "
                                   "hace falta re-resolver con otro solver (no incluido en 1.0.0)")


# --------------------------------------------------------------------------- exportar / leer ficheros
def instancia_desde_modelo(problema, reglas, natural) -> dict:
    """Instancia (esquema ddd.exacto.instancia/1) de lo que `deslinde.exacto.resolver` resuelve con (problema, reglas, natural).
    Importa Deslinde solo aquí; no lo modifica. Usa SUS átomos y SUS límites: ver LÍMITES DECLARADOS."""
    from deslinde.exacto import atomos  # noqa: PLC0415
    at, aristas, atomo_de = atomos(problema, reglas)
    obj, suelo, techo, tol = reglas.limites(problema.poblacion_total)
    grupos: dict = {}
    demarcaciones = []
    for dem in (natural.pj, natural.ca):
        por_grupo: dict = {}
        for u, g in dem.items():
            if g is not None:
                por_grupo.setdefault(g, set()).add(atomo_de[u])
        for g, idx in sorted(por_grupo.items()):
            if len(idx) >= 2:
                demarcaciones.append(sorted(idx))
    frontera: dict = {}
    for (ua, ub), metros in natural.largo.items():
        i, j = atomo_de[ua], atomo_de[ub]
        if i != j:
            frontera[tuple(sorted((i, j)))] = frontera.get(tuple(sorted((i, j))), 0) + int(round(metros * 1000))
    return {
        "esquema": ESQUEMA, "k": reglas.k, "objetivo": str(obj), "suelo": str(suelo), "techo": str(techo), "tolerancia": str(tol),
        "tolerancia_dura": reglas.criterio.tolerancia == "dura", "contiguidad": bool(reglas.contiguidad),
        "disciplina_municipal": bool(reglas.disciplina_municipal), "max_mixtos": reglas.max_mixtos,
        "atomos": [{"secs": list(a["secs"]), "pob": a["pop"], "grupo": grupos.setdefault(a["grupo"], len(grupos)),
                    "nucleos": sorted(a["nucleos"], key=lambda x: (x is not None, x or "")),
                    "claves": [[c, p] for c, p in sorted(a["claves"].items(), key=lambda t: (t[0] is not None, t[0] or ""))]}
                   for a in at],
        "aristas": [list(x) for x in aristas], "demarcaciones": demarcaciones,
        "fronteras_mm": [[i, j, mm] for (i, j), mm in sorted(frontera.items()) if mm > 0],
    }


def escribir_instancia(datos: dict, ruta) -> str:
    """JSON canónico (claves ordenadas, sin espacios; gzip sin fecha si la ruta acaba en .gz): devuelve el sha256 del fichero escrito."""
    crudo = json.dumps(datos, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ruta = Path(ruta)
    if ruta.suffix == ".gz":
        buf = io.BytesIO()
        with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz:
            gz.write(crudo)
        crudo = buf.getvalue()
    ruta.write_bytes(crudo)
    return hashlib.sha256(crudo).hexdigest()


def _leer_json(ruta):
    ruta = Path(ruta)
    try:
        crudo = ruta.read_bytes()
        texto = gzip.decompress(crudo).decode("utf-8") if ruta.suffix == ".gz" else crudo.decode("utf-8")
        return json.loads(texto), hashlib.sha256(crudo).hexdigest()
    except (OSError, ValueError, EOFError, zlib.error) as exc:
        raise ErrorEntrada(f"no se puede leer {ruta}: {exc}") from exc


def _linea(v) -> str:
    cod = {OK: "OK", DIFIERE: "DIFIERE", INDECISO: "INDECISO"}[v["codigo"]]
    return f"{cod}: declarado {v['estado_declarado']}, verificado {v['estado_verificado']}. {v['motivo']}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--instancia", required=True)
    ap.add_argument("--resultado", required=True)
    ap.add_argument("--plan")
    ap.add_argument("--sha256-instancia", help="sha256 del fichero de la instancia que consta en el resultado; si difiere, sale con 1")
    ap.add_argument("--max-atomos", type=int, default=MAX_ATOMOS)
    ap.add_argument("--max-nodos", type=int, default=MAX_NODOS)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        datos, sha = _leer_json(a.instancia)
        if a.sha256_instancia and sha != a.sha256_instancia.lower():
            v = {"estado_declarado": None, "estado_verificado": "INSTANCIA_DISTINTA", "codigo": DIFIERE, "discrepancias": [],
                 "motivo": f"el sha256 de la instancia es {sha} y se esperaba {a.sha256_instancia}", "notas": []}
        else:
            inst = Instancia(datos)
            declarado = bloque_exacto(_leer_json(a.resultado)[0])
            plan = _leer_json(a.plan)[0] if a.plan else None
            v = verificar(inst, declarado, plan, max_atomos=a.max_atomos, max_nodos=a.max_nodos)
        v["sha256_instancia"] = sha
    except Exception as exc:  # noqa: BLE001  (entrada que no esperaba: «no puedo decidir» (2); un traceback saldría con 1 = «difiere»)
        v = {"estado_declarado": None, "estado_verificado": None, "codigo": INDECISO,
             "motivo": f"entrada no válida: {exc}" if isinstance(exc, ErrorEntrada) else f"entrada no válida ({type(exc).__name__}): {exc}",
             "discrepancias": [], "notas": []}
    print(json.dumps(v, ensure_ascii=False, sort_keys=True) if a.json else _linea(v) + "".join(f"\n  - {d}" for d in v["discrepancias"][:5])
          + "".join(f"\n  · {n}" for n in v["notas"]))
    return v["codigo"]


if __name__ == "__main__":
    sys.exit(main())
