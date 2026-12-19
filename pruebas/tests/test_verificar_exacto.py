# -*- coding: utf-8 -*-
"""Verificador independiente del resultado del exacto de Deslinde (M-A3-15): instancias a mano, mutantes y contraste con CP-SAT.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Pruebas del verificador del exacto
FECHA: 2026-12-18
ESTADO: candidato
CAMBIOS: fichero nuevo.
MOTIVO: H-A3-05 / M-A3-15. Cada valor esperado sale de un razonamiento escrito a mano en el comentario del caso (óptimo, imposibilidad,
  empate, solución mejor escondida, estado falsificado), no de recalcularlo con el código. Las comprobaciones del modelo y sus bordes (suelo, techo,
  tolerancia, poda, presupuesto, cotas, validación de la entrada) tienen un mutante en `MUTANTES` (el mismo código con una línea cambiada) que la
  batería debe distinguir del original; un barrido más amplio por operador (fuera del repositorio) deja solo mutantes equivalentes (ver el registro).
  La última clase contrasta el verificador con el exacto real (CP-SAT) en repartos pequeños y se salta sin OR-Tools.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import gzip
import hashlib
import importlib.util
import io
import json
import random
import subprocess
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor"))

from herramientas import verificar_exacto as ve  # noqa: E402

RUTA = ROOT / "motor" / "herramientas" / "verificar_exacto.py"
TIENE_ORTOOLS = importlib.util.find_spec("ortools") is not None
requiere_ortools = unittest.skipUnless(TIENE_ORTOOLS, "sin OR-Tools")


# --------------------------------------------------------------------------- constructores de instancias a mano
def inst(pobs, aristas, *, k=2, suelo, techo, tol, dura=False, contiguidad=True, disciplina=False, max_mixtos=1,
         demarcaciones=(), fronteras=(), grupos=None, nucleos=None, claves=None, secs=None):
    atomos = []
    for i, p in enumerate(pobs):
        a = {"secs": (secs or {}).get(i, [f"u{i}"]), "pob": p}
        if grupos:
            a["grupo"] = grupos[i]
        if nucleos and i in nucleos:
            a["nucleos"] = nucleos[i]
        if claves and i in claves:
            a["claves"] = claves[i]
        atomos.append(a)
    return {"esquema": ve.ESQUEMA, "k": k, "objetivo": str(Fraction(sum(pobs), k)), "suelo": str(suelo), "techo": str(techo),
            "tolerancia": str(tol), "tolerancia_dura": dura, "contiguidad": contiguidad, "disciplina_municipal": disciplina,
            "max_mixtos": max_mixtos, "atomos": atomos, "aristas": [list(a) for a in aristas],
            "demarcaciones": [list(d) for d in demarcaciones], "fronteras_mm": [list(f) for f in fronteras]}


def etapas(valores, constantes=(), abiertas=None):
    """Etapas declaradas: todas OPTIMAL (CONSTANTE en los índices dados); `abiertas` = (índice, valor, cota) pone FEASIBLE y corta."""
    out = []
    for i, (nombre, v) in enumerate(zip(ve.ETAPAS, valores)):
        if abiertas and i == abiertas[0]:
            out.append([nombre, "FEASIBLE", abiertas[1], abiertas[2]])
            break
        out.append([nombre, "CONSTANTE" if i in constantes else "OPTIMAL", v, v])
    return out


def bloque(estado, et):
    return {"version": "1.1.0", "aplicable": True, "estado": estado, "etapas": et}


def reparto(*distritos):
    return {s: f"X{d}" for d, secs in enumerate(distritos) for s in secs}


U = [f"u{i}" for i in range(6)]
REJILLA_ARISTAS = [(0, 1), (1, 2), (3, 4), (4, 5), (0, 3), (1, 4), (2, 5)]  # 2×3: u0 u1 u2 / u3 u4 u5
FILAS = reparto(U[:3], U[3:])
FALSA = reparto(["u0", "u1", "u3"], ["u2", "u4", "u5"])  # columnas torcidas: ambos distritos conexos


def rejilla(**kw):
    """6 átomos de 100 (objetivo 300, suelo 255, techo 345, tolerancia 30)."""
    return inst([100] * 6, REJILLA_ARISTAS, suelo=255, techo=345, tol=30, **kw)


def anillo(**kw):
    """4 átomos de 100 en ciclo 0-1-2-3-0 (objetivo 200, suelo 170, techo 230, tolerancia 20)."""
    return inst([100] * 4, [(0, 1), (1, 2), (2, 3), (0, 3)], suelo=170, techo=230, tol=20, **kw)


def camino(pobs, k=2, **kw):
    return inst(pobs, [(i, i + 1) for i in range(len(pobs) - 1)], k=k, **kw)


FRONTERA_REJILLA = [(0, 1, 100000), (1, 2, 100000), (3, 4, 100000), (4, 5, 100000), (0, 3, 1000), (1, 4, 1000), (2, 5, 1000)]


def casos():
    """(nombre, instancia, declarado, plan, opciones, (código esperado, estado verificado, repartos que igualan el óptimo o None))."""
    C = []
    # A. 2×3 con partido A = fila de arriba y B = fila de abajo. Solo valen los repartos 3+3 (2+4 da 200 y 400, fuera de [255, 345]). Cortar
    #    entre filas no parte ningún partido; cualquier otro 3+3 conexo parte los dos. Todo a 300: desvío 0; exceso = 2·300 = 600. Clave (0,600,0,0,0).
    dem = [[0, 1, 2], [3, 4, 5]]
    C.append(("A optimo por demarcaciones", rejilla(demarcaciones=dem),
              bloque("OPTIMO", etapas((0, 600, 0, 0, 0), constantes=(3,))), FILAS, {}, (0, "OPTIMO", 1)))
    # A2. la misma rejilla sin partidos ni fronteras: los 3+3 con los dos lados conexos son {0,1,2}|{3,4,5}, {0,1,3}|{2,4,5} y {0,3,4}|{1,2,5}
    #     ({0,1,4}|{2,3,5} deja u3 aislado): tres repartos con la misma clave (0,600,0,0,0).
    C.append(("A2 empate de tres repartos", rejilla(), bloque("OPTIMO", etapas((0, 600, 0, 0, 0), constantes=(2, 3))), FILAS, {}, (0, "OPTIMO", 3)))
    # B. estrella con centro en u0: un distrito sin el centro es una hoja sola (100 < 255): imposible.
    estrella = inst([100] * 6, [(0, i) for i in range(1, 6)], suelo=255, techo=345, tol=30)
    C.append(("B imposible demostrado", estrella, bloque("SIN_SOLUCION", [["fuera", "INFEASIBLE", None, None]]), None, {}, (0, "SIN_SOLUCION", None)))
    C.append(("B2 imposible que el solver no probó (UNKNOWN)", estrella, bloque("SIN_SOLUCION", [["fuera", "UNKNOWN", None, 0]]), None, {},
              (0, "SIN_SOLUCION", None)))
    # B3. la rejilla SÍ tiene reparto (filas): declarar SIN_SOLUCION es falso.
    C.append(("B3 SIN_SOLUCION falsificado", rejilla(), bloque("SIN_SOLUCION", [["fuera", "UNKNOWN", None, 0]]), None, {}, (1, "CON_SOLUCION", None)))
    # C. anillo de 4: {0,1}|{2,3} y {1,2}|{3,0} (los otros 2+2 no son conexos; los 1+3 dan 100 y 300): dos repartos empatados, clave (0,400,0,0,0).
    C.append(("C empate", anillo(), bloque("OPTIMO", etapas((0, 400, 0, 0, 0), constantes=(2, 3))), reparto(["u0", "u1"], ["u2", "u3"]), {},
              (0, "OPTIMO", 2)))
    # D. como A, pero el plan declarado parte los dos partidos (valores propios: 0,600,2,0,0) y se dice OPTIMO: hay uno mejor (filas).
    C.append(("D solucion mejor escondida", rejilla(demarcaciones=dem), bloque("OPTIMO", etapas((0, 600, 2, 0, 0), constantes=(3,))), FALSA, {},
              (1, "OPTIMO_DISTINTO", None)))
    # E. fronteras: las horizontales miden 100 m; las verticales, 1 m. Filas corta las 3 verticales = 3000 mm (el mínimo: cualquier otro 3+3
    #    corta alguna horizontal). El plan FALSA corta (1,2)+(3,4)+(1,4) = 100000+100000+1000 = 201000 mm.
    rej_f = rejilla(fronteras=FRONTERA_REJILLA)
    C.append(("E optimo con frontera", rej_f, bloque("OPTIMO", etapas((0, 600, 0, 3000, 0), constantes=(2,))), FILAS, {}, (0, "OPTIMO", 1)))
    C.append(("E2 MEJOR_VALIDO genuino", rej_f, bloque("MEJOR_VALIDO", etapas((0, 600, 0, 0, 0), constantes=(2,), abiertas=(3, 201000, 3000))),
              FALSA, {}, (0, "MEJOR_VALIDO", 1)))
    C.append(("E3 OPTIMO falsificado (etapa cerrada)", rej_f,
              bloque("OPTIMO", etapas((0, 600, 0, 201000, 0), constantes=(2,))), FALSA, {}, (1, "OPTIMO_DISTINTO", None)))
    C.append(("E4 OPTIMO falsificado (etapas abiertas)", rej_f,
              bloque("OPTIMO", etapas((0, 600, 0, 0, 0), constantes=(2,), abiertas=(3, 201000, 3000))), FALSA, {}, (1, "INCOHERENTE", None)))
    C.append(("E5 cota falsa", rej_f, bloque("MEJOR_VALIDO", etapas((0, 600, 0, 0, 0), constantes=(2,), abiertas=(3, 201000, 5000))), FALSA, {},
              (1, "COTA_FALSA", None)))
    C.append(("E6 valor que el plan no da", rej_f, bloque("MEJOR_VALIDO", etapas((0, 600, 0, 0, 0), constantes=(2,), abiertas=(3, 3000, 3000))),
              FALSA, {}, (1, "PLAN_FALSO", None)))
    # F/G. fronteras de población con suelo y techo asimétricos (objetivo 100). F1: 84 < suelo 85 y 116 <= techo 120: solo falla el suelo.
    #    F2: 85 y 115 valen; desvíos 15 <= 20; exceso = 25·15 = 375. G1: 121 > techo 120 y 79 >= suelo 70: solo falla el techo. G2: 120 y 80:
    #    desvíos 20 <= 20; exceso = 25·20 = 500.
    C.append(("F1 un punto bajo el suelo", camino([84, 116], suelo=85, techo=120, tol=20), bloque("SIN_SOLUCION", [["fuera", "INFEASIBLE", None, None]]),
              None, {}, (0, "SIN_SOLUCION", None)))
    C.append(("F2 justo en el suelo", camino([85, 115], suelo=85, techo=120, tol=20), bloque("OPTIMO", etapas((0, 375, 0, 0, 15), constantes=(2, 3))),
              reparto(["u0"], ["u1"]), {}, (0, "OPTIMO", 1)))
    C.append(("G1 un punto sobre el techo", camino([121, 79], suelo=70, techo=120, tol=20), bloque("SIN_SOLUCION", [["fuera", "INFEASIBLE", None, None]]),
              None, {}, (0, "SIN_SOLUCION", None)))
    C.append(("G2 justo en el techo", camino([120, 80], suelo=70, techo=120, tol=20), bloque("OPTIMO", etapas((0, 500, 0, 0, 20), constantes=(2, 3))),
              reparto(["u0"], ["u1"]), {}, (0, "OPTIMO", 1)))
    # H. tolerancia 10 sobre objetivo 100 con (88, 112): dura exige [90, 110] -> imposible; métrica: los dos fuera (12 > 10): clave (2,200,0,0,12).
    C.append(("H tolerancia dura", camino([88, 112], suelo=85, techo=115, tol=10, dura=True), bloque("SIN_SOLUCION", [["fuera", "INFEASIBLE", None, None]]),
              None, {}, (0, "SIN_SOLUCION", None)))
    C.append(("H2 dos distritos fuera de tolerancia", camino([88, 112], suelo=85, techo=115, tol=10),
              bloque("OPTIMO", etapas((2, 200, 0, 0, 12), constantes=(2, 3))), reparto(["u0"], ["u1"]), {}, (0, "OPTIMO", 1)))
    # O. (90, 110) con tolerancia 10: desvío 10 <= 10 (dentro); exceso 25·10 = 250 > 200. P. K=3 (90,100,110): desvíos 10, 0, 10: máximo 10.
    C.append(("O desvio justo en la tolerancia", camino([90, 110], suelo=85, techo=115, tol=10),
              bloque("OPTIMO", etapas((0, 250, 0, 0, 10), constantes=(2, 3))), reparto(["u0"], ["u1"]), {}, (0, "OPTIMO", 1)))
    C.append(("P desvio maximo con K=3", camino([90, 100, 110], k=3, suelo=85, techo=115, tol=10),
              bloque("OPTIMO", etapas((0, 250, 0, 0, 10), constantes=(2, 3))), reparto(["u0"], ["u1"], ["u2"]), {}, (0, "OPTIMO", 1)))
    # I. camino 0-1-2-3 de 100: el único reparto válido es {0,1}|{2,3}; {0,2}|{1,3} no es conexo.
    cam4 = camino([100] * 4, suelo=170, techo=230, tol=20)
    C.append(("I plan no contiguo", cam4, bloque("OPTIMO", etapas((0, 400, 0, 0, 0), constantes=(2, 3))), reparto(["u0", "u2"], ["u1", "u3"]), {},
              (1, "PLAN_FALSO", None)))
    C.append(("I2 plan contiguo", cam4, bloque("OPTIMO", etapas((0, 400, 0, 0, 0), constantes=(2, 3))), reparto(["u0", "u1"], ["u2", "u3"]), {},
              (0, "OPTIMO", 1)))
    # J. u0 y u2 (opuestos del anillo) deben ir juntos: el distrito necesita u1 o u3 y suma 300 > 230. K. u0 es núcleo cerrado N1: su distrito
    #    no admite a u1, u2 ni u3, así que queda solo (100 < 170).
    C.append(("J atomos que van juntos", anillo(grupos=[0, 1, 0, 3]), bloque("SIN_SOLUCION", [["fuera", "INFEASIBLE", None, None]]), None, {},
              (0, "SIN_SOLUCION", None)))
    C.append(("K nucleo cerrado", anillo(nucleos={0: ["N1"]}), bloque("SIN_SOLUCION", [["fuera", "INFEASIBLE", None, None]]), None, {},
              (0, "SIN_SOLUCION", None)))
    # L. disciplina municipal: A = {u0,u1} y B = {u2,u3} (200 cada una: caben exactamente en 1 distrito: ceil(200/230)=ceil(200/200)=1). Solo vale
    #    {0,1}|{2,3}, que corta (1,2)+(0,3) = 10000; sin disciplina ganaría {1,2}|{3,0}, que corta (0,1)+(2,3) = 2000.
    fr_l = [(1, 2, 5000), (0, 3, 5000), (0, 1, 1000), (2, 3, 1000)]
    cl = {0: [["A", 100]], 1: [["A", 100]], 2: [["B", 100]], 3: [["B", 100]]}
    C.append(("L disciplina municipal", anillo(disciplina=True, claves=cl, fronteras=fr_l),
              bloque("OPTIMO", etapas((0, 400, 0, 10000, 0), constantes=(2,))), reparto(["u0", "u1"], ["u2", "u3"]), {}, (0, "OPTIMO", 1)))
    # M. el único reparto válido parte el partido {0,1,2,3}: partidas = 1.
    C.append(("M partido forzado a partirse", cam4 | {"demarcaciones": [[0, 1, 2, 3]]}, bloque("OPTIMO", etapas((0, 400, 1, 0, 0), constantes=(3,))),
              reparto(["u0", "u1"], ["u2", "u3"]), {}, (0, "OPTIMO", 1)))
    # Z. átomos 150, 75, 75 y K=3: el plan {u0}|{u1,u2} da dos distritos de 150, dentro de [50, 160], pero no tiene K=3 distritos
    #    (con sus valores: desvíos 50 <= 60; exceso 25·50 = 1250; así solo falla el recuento de distritos).
    C.append(("Z numero de distritos", camino([150, 75, 75], k=3, suelo=50, techo=160, tol=60),
              bloque("OPTIMO", etapas((0, 1250, 0, 0, 50), constantes=(2, 3))), reparto(["u0"], ["u1", "u2"]), {}, (1, "PLAN_FALSO", None)))
    # S. plan que parte un átomo de dos unidades y plan con unidades de otra instancia.
    #    Triángulo de 100 (objetivo 150, suelo 90, techo 210, tolerancia 60) con el átomo 0 = {a1, a2}. El plan manda a1 con b y a2 con c:
    #    si el verificador eligiera una etiqueta cualquiera para el átomo partido saldría un reparto 200+100 válido y de clave (0,1250,0,0,50)
    #    (desvíos 50 <= 60; exceso 25·50 = 1250) con cualquiera de las dos.
    tri = inst([100, 100, 100], [(0, 1), (1, 2), (0, 2)], suelo=90, techo=210, tol=60, secs={0: ["a1", "a2"], 1: ["b"], 2: ["c"]})
    C.append(("S atomo partido", tri, bloque("OPTIMO", etapas((0, 1250, 0, 0, 50), constantes=(2, 3))), {"a1": "X0", "a2": "X1", "b": "X0", "c": "X1"},
              {}, (1, "PLAN_FALSO", None)))
    C.append(("S2 plan de otras unidades", tri, bloque("OPTIMO", etapas((0, 1250, 0, 0, 50), constantes=(2, 3))),
              {"a1": "X0", "a2": "X0", "b": "X0", "z": "X1"}, {}, (1, "PLAN_FALSO", None)))
    # B4. la rejilla tiene reparto (filas); si el solver dijo SIN_SOLUCION porque el núcleo rechazó su plan, no es una imposibilidad y el
    #     verificador, que solo conoce las reglas del modelo, no puede juzgarlo (2, y no un 1 ni un 0).
    C.append(("B4 el nucleo rechazo el plan del modelo", rejilla(),
              {**bloque("SIN_SOLUCION", etapas((0, 600, 0, 0, 0), constantes=(2, 3))), "motivo": "el plan del modelo no cumple el núcleo"}, None, {},
              (2, None, None)))
    # T/U. lo que no se puede decidir: NO_APLICA, falta el plan, demasiados átomos o nodos.
    C.append(("T NO_APLICA", rejilla(), {"estado": "NO_APLICA", "aplicable": False, "motivo": "K=1 fuera de 2..4"}, None, {}, (2, None, None)))
    C.append(("U sin plan", rejilla(demarcaciones=dem), bloque("OPTIMO", etapas((0, 600, 0, 0, 0), constantes=(3,))), None, {}, (2, None, None)))
    C.append(("Q presupuesto de nodos agotado", rej_f, bloque("OPTIMO", etapas((0, 600, 0, 3000, 0), constantes=(2,))), FILAS, {"max_nodos": 3},
              (2, None, None)))
    C.append(("Q2 mas atomos que el limite sin cota que lo cierre", rej_f, bloque("OPTIMO", etapas((0, 600, 0, 3000, 0), constantes=(2,))), FILAS,
              {"max_atomos": 3}, (2, None, None)))
    C.append(("R certificado por cotas triviales", rejilla(demarcaciones=dem), bloque("OPTIMO", etapas((0, 600, 0, 0, 0), constantes=(3,))), FILAS,
              {"max_atomos": 3}, (0, "OPTIMO", None)))
    C.append(("R2 sin enumerar no certifica un plan peor", rejilla(demarcaciones=dem),
              bloque("OPTIMO", etapas((0, 600, 2, 0, 0), constantes=(3,))), FALSA, {"max_atomos": 3}, (2, None, None)))
    C.append(("R3 sin enumerar no salva un plan invalido", cam4, bloque("OPTIMO", etapas((0, 400, 0, 0, 0), constantes=(2, 3))),
              reparto(["u0", "u2"], ["u1", "u3"]), {"max_atomos": 3}, (1, "PLAN_FALSO", None)))
    # R4/R5/R6. sin enumerar (max_atomos=3) solo quedan la igualdad de las etapas cerradas y las cotas. R4: la etapa cerrada «desvio» declara 1 y el
    #    plan filas da 0 (una cerrada declara el valor exacto, no «un valor mayor»): sin esa igualdad saldría 2 («no iguala la cota trivial»), no 1.
    #    R5: la cota del exceso (601) supera su valor demostrado (600). R6: MEJOR_VALIDO con la etapa 4 abierta (valor 201000 = lo que corta el plan
    #    FALSA, cota 202000 mayor que lo que corta el propio plan): una cota por encima del plan no puede ser la cota del óptimo.
    C.append(("R4 cerrada con valor mayor que el del plan, sin enumerar", rejilla(demarcaciones=dem),
              bloque("OPTIMO", etapas((0, 600, 0, 0, 1), constantes=(3,))), FILAS, {"max_atomos": 3}, (1, "PLAN_FALSO", None)))
    et_r5 = etapas((0, 600, 0, 0, 0), constantes=(3,))
    et_r5[1][3] = 601
    C.append(("R5 cota falsa sin enumerar (etapa cerrada)", rejilla(demarcaciones=dem), bloque("OPTIMO", et_r5), FILAS, {"max_atomos": 3},
              (1, "COTA_FALSA", None)))
    C.append(("R6 cota falsa sin enumerar (etapa abierta)", rej_f,
              bloque("MEJOR_VALIDO", etapas((0, 600, 0, 0, 0), constantes=(2,), abiertas=(3, 201000, 202000))), FALSA, {"max_atomos": 3},
              (1, "COTA_FALSA", None)))
    C.append(("R7 cota buena sin enumerar (etapa abierta)", rej_f,
              bloque("MEJOR_VALIDO", etapas((0, 600, 0, 0, 0), constantes=(2,), abiertas=(3, 201000, 3000))), FALSA, {"max_atomos": 3},
              (0, "MEJOR_VALIDO", None)))
    # E7. etapa abierta (FEASIBLE) con holgura: el objetivo del solver es una cota superior del término real (variables de holgura), así que declarar
    #     250000 cuando el plan corta 201000 es coherente (CP-SAT lo hace: 3 de 16 MEJOR_VALIDO forzados). Declarar menos de lo que corta el plan (E6) no.
    C.append(("E7 etapa abierta con holgura", rej_f, bloque("MEJOR_VALIDO", etapas((0, 600, 0, 0, 0), constantes=(2,), abiertas=(3, 250000, 3000))),
              FALSA, {}, (0, "MEJOR_VALIDO", 1)))
    # V. camino 60-140-100 (objetivo 150, suelo 100, techo 200, tolerancia 50): el único reparto válido es {u0,u1}|{u2} (200 y 100; {u0}|{u1,u2} deja
    #    60 < 100). El distrito de u0 llega al techo JUSTO (60+140 = 200): una poda «< techo» lo perdería y no enumeraría ninguno. Desvíos 50 y 50
    #    (<= 50: dentro); exceso 25·50 = 1250 (> 2·150); clave (0,1250,0,0,50).
    C.append(("V reparto que llega al techo justo", camino([60, 140, 100], suelo=100, techo=200, tol=50),
              bloque("OPTIMO", etapas((0, 1250, 0, 0, 50), constantes=(2, 3))), reparto(["u0", "u1"], ["u2"]), {}, (0, "OPTIMO", 1)))
    # W/X. el resto tras el primer distrito vale justo el suelo (150-100, suelo 100, techo 160: resto 100) o justo el techo (100-150, techo 150: resto 150).
    #    Objetivo 125; desvíos 25 y 25 <= 30; exceso 25·25 = 625; clave (0,625,0,0,25).
    C.append(("W resto justo en el suelo", camino([150, 100], suelo=100, techo=160, tol=30),
              bloque("OPTIMO", etapas((0, 625, 0, 0, 25), constantes=(2, 3))), reparto(["u0"], ["u1"]), {}, (0, "OPTIMO", 1)))
    C.append(("X resto justo en el techo", camino([100, 150], suelo=100, techo=150, tol=30),
              bloque("OPTIMO", etapas((0, 625, 0, 0, 25), constantes=(2, 3))), reparto(["u0"], ["u1"]), {}, (0, "OPTIMO", 1)))
    # Y. tolerancia fraccionaria 5/2 sobre objetivo 150 con (153, 147): desvíos 3 y 3, ambos > 2,5: los dos fuera (el modelo usa floor(tol·den) = 2, no 3).
    #    Fuera = 2; ninguno dentro: exceso = 2·150 = 300; desvío máximo 3. Clave (2,300,0,0,3).
    C.append(("Y tolerancia fraccionaria", camino([153, 147], suelo=100, techo=200, tol=Fraction(5, 2)),
              bloque("OPTIMO", etapas((2, 300, 0, 0, 3), constantes=(2, 3))), reparto(["u0"], ["u1"]), {}, (0, "OPTIMO", 1)))
    # B5-B7. la imposibilidad solo se afirma si se enumera de verdad: con más átomos que el límite (B5) o sin presupuesto (B6: la estrella SÍ es
    #    imposible; B7: la rejilla tiene reparto, que con 3 nodos aún no se ha hallado) sale 2, y nunca un 0 «imposibilidad reproducida».
    C.append(("B5 imposible con un atomo mas que el limite", estrella, bloque("SIN_SOLUCION", [["fuera", "INFEASIBLE", None, None]]), None,
              {"max_atomos": 5}, (2, None, None)))
    C.append(("B5b imposible con tantos atomos como el limite", estrella, bloque("SIN_SOLUCION", [["fuera", "INFEASIBLE", None, None]]), None,
              {"max_atomos": 6}, (0, "SIN_SOLUCION", None)))
    C.append(("B8 SIN_SOLUCION sin etapas declaradas", estrella, bloque("SIN_SOLUCION", []), None, {}, (0, "SIN_SOLUCION", None)))
    C.append(("B6 imposible con el presupuesto agotado", estrella, bloque("SIN_SOLUCION", [["fuera", "INFEASIBLE", None, None]]), None,
              {"max_nodos": 3}, (2, None, None)))
    C.append(("B7 SIN_SOLUCION falsa con el presupuesto agotado", rejilla(), bloque("SIN_SOLUCION", [["fuera", "UNKNOWN", None, 0]]), None,
              {"max_nodos": 3}, (2, None, None)))
    # R8. con tantos átomos como el límite SÍ se enumera (iguales = 1: solo las filas igualan el óptimo con los dos partidos).
    C.append(("R8 enumera con tantos atomos como el limite", rejilla(demarcaciones=dem), bloque("OPTIMO", etapas((0, 600, 0, 0, 0), constantes=(3,))),
              FILAS, {"max_atomos": 6}, (0, "OPTIMO", 1)))
    # D2/Q3. enumeración a medias (4 nodos: ya se halló el primer reparto, el de las filas, y se agotó el presupuesto). D2: el plan declarado es peor
    #    que el hallado: refutado sin haber terminado. Q3: el hallado IGUALA al declarado (clave (0,600,0,0,0)), que no refuta nada: se certifica por cotas.
    C.append(("D2 mejor escondida con el presupuesto agotado", rejilla(demarcaciones=dem),
              bloque("OPTIMO", etapas((0, 600, 2, 0, 0), constantes=(3,))), FALSA, {"max_nodos": 4}, (1, "OPTIMO_DISTINTO", None)))
    C.append(("Q3 el hallado a medias iguala al declarado", rejilla(), bloque("OPTIMO", etapas((0, 600, 0, 0, 0), constantes=(2, 3))), FILAS,
              {"max_nodos": 4}, (0, "OPTIMO", None)))
    # E8. cinco etapas declaradas, pero la tercera es FEASIBLE: no es un OPTIMO aunque las dos últimas digan OPTIMAL.
    et_e8 = etapas((0, 600, 0, 0, 0), constantes=(3,))
    et_e8[2][1] = "FEASIBLE"
    C.append(("E8 OPTIMO con una etapa intermedia abierta", rejilla(demarcaciones=dem), bloque("OPTIMO", et_e8), FILAS, {}, (1, "INCOHERENTE", None)))
    # A3. las etapas cerradas con cota null (CP-SAT no siempre la da) cuentan como cerradas.
    et_a3 = etapas((0, 600, 0, 0, 0), constantes=(3,))
    for e in et_a3:
        e[3] = None
    C.append(("A3 etapas cerradas sin cota", rejilla(demarcaciones=dem), bloque("OPTIMO", et_a3), FILAS, {}, (0, "OPTIMO", 1)))
    # E9/E10. la cota de una etapa POSTERIOR a la primera abierta (aquí «desvio», 99999 > 0) no se compara: el prefijo hasta ella no está verificado.
    et_e9 = etapas((0, 600, 0, 0, 0), constantes=(2,), abiertas=(3, 201000, 3000)) + [["desvio", "UNKNOWN", None, 99999]]
    C.append(("E9 cota de una etapa posterior a la abierta", rej_f, bloque("MEJOR_VALIDO", et_e9), FALSA, {}, (0, "MEJOR_VALIDO", 1)))
    C.append(("E10 lo mismo sin enumerar", rej_f, bloque("MEJOR_VALIDO", et_e9), FALSA, {"max_atomos": 3}, (0, "MEJOR_VALIDO", None)))
    # N. sin contigüidad (el contrato no la pide): los tres repartos 2+2 de cuatro átomos de 100 valen y empatan (clave (0,400,0,0,0)).
    C.append(("N sin contiguidad", camino([100] * 4, suelo=170, techo=230, tol=20, contiguidad=False),
              bloque("OPTIMO", etapas((0, 400, 0, 0, 0), constantes=(2, 3))), reparto(["u0", "u2"], ["u1", "u3"]), {}, (0, "OPTIMO", 3)))
    # L2/L3. disciplina municipal. L2: B = {u1,u2} (200: rango 1..1) obliga a {u1,u2}|{u3,u0}; la clave A, de población 0 (en u0), también cabe en
    #    un distrito (rango 1..1): un único reparto, clave (0,400,0,0,0). L3: A = {u0,u1} (200: rango 1..1) partida entre dos distritos es inválido
    #    AUNQUE max_mixtos = 2 dejara pasar los dos distritos mixtos.
    cl2 = {0: [["A", 0]], 1: [["B", 100]], 2: [["B", 100]], 3: [["C", 100]]}
    C.append(("L2 clave sin poblacion", anillo(disciplina=True, claves=cl2), bloque("OPTIMO", etapas((0, 400, 0, 0, 0), constantes=(2, 3))),
              reparto(["u1", "u2"], ["u3", "u0"]), {}, (0, "OPTIMO", 1)))
    #    L2b: la misma clave A de población 0 en u0 y u1, con los dos distritos mixtos y max_mixtos = 2: partirla en dos distritos tampoco vale (rango 1..1).
    cl2b = {0: [["A", 0]], 1: [["A", 0], ["B", 100]], 2: [["B", 100]], 3: [["C", 100]]}
    C.append(("L2b clave sin poblacion partida", anillo(disciplina=True, claves=cl2b, max_mixtos=2),
              bloque("OPTIMO", etapas((0, 400, 0, 0, 0), constantes=(2, 3))), reparto(["u1", "u2"], ["u3", "u0"]), {}, (1, "PLAN_FALSO", None)))
    C.append(("L3 clave partida que no cabe en dos distritos", anillo(disciplina=True, claves=cl, max_mixtos=2, fronteras=fr_l),
              bloque("OPTIMO", etapas((0, 400, 0, 2000, 0), constantes=(2,))), reparto(["u1", "u2"], ["u3", "u0"]), {}, (1, "PLAN_FALSO", None)))
    return C


def bateria(mod):
    """Resultado de cada caso con el módulo `mod` (original o mutado): (código, estado verificado, repartos que igualan el óptimo)."""
    out = []
    for nombre, datos, declarado, plan, opc, esperado in casos():
        try:
            v = mod.verificar(mod.Instancia(datos), declarado, plan, **opc)
            iguales = (v.get("enumeracion") or {}).get("iguales") if esperado[2] is not None else None
            out.append((v["codigo"], v["estado_verificado"], iguales))
        except mod.ErrorEntrada:
            out.append((2, None, None))
        except Exception as exc:  # un mutante que revienta no es el original  # noqa: BLE001
            out.append(("EXC", type(exc).__name__, None))
    return out


def modulo_mutado(origen: str, viejo: str, nuevo: str):
    if origen.count(viejo) != 1:
        raise AssertionError(f"el mutante no encuentra una sola vez: {viejo!r} ({origen.count(viejo)})")
    mod = types.ModuleType("verificar_exacto_mutado")
    mod.__file__ = str(RUTA)
    exec(compile(origen.replace(viejo, nuevo), str(RUTA), "exec"), mod.__dict__)  # noqa: S102
    return mod


MUTANTES = [  # (qué comprueba, línea original, línea cambiada)
    ("suelo una unidad más bajo", "self.pob_min = math.ceil(self.suelo)\n", "self.pob_min = math.ceil(self.suelo) - 1\n"),
    ("suelo una unidad más alto", "self.pob_min = math.ceil(self.suelo)\n", "self.pob_min = math.ceil(self.suelo) + 1\n"),
    ("techo una unidad más alto", "self.pob_max = math.floor(self.techo)\n", "self.pob_max = math.floor(self.techo) + 1\n"),
    ("techo una unidad más bajo", "self.pob_max = math.floor(self.techo)\n", "self.pob_max = math.floor(self.techo) - 1\n"),
    ("tolerancia dura ignorada", "if self.tolerancia_dura:\n            self.pob_max", "if False:\n            self.pob_max"),
    ("tolerancia: dentro con <", "dentro = [d for d in dev if d <= self.tol_den]", "dentro = [d for d in dev if d < self.tol_den]"),
    ("desvío máximo por mínimo", "corte, max(dev))", "corte, min(dev))"),
    ("exceso sin el suelo del dominio", "exceso = max([TOPE_D8.numerator * self.num] + [", "exceso = max([0] + ["),
    ("partidas no se cuentan", "partidas = sum(1 for g in self.demarcaciones if len({etiq[i] for i in g}) > 1)", "partidas = 0"),
    ("frontera no se cuenta", "corte = sum(mm for i, j, mm in self.fronteras if etiq[i] != etiq[j])", "corte = 0"),
    ("contigüidad no se exige", "if self.contiguidad:\n            for e in etiquetas:", "if False:\n            for e in etiquetas:"),
    ("átomos que van juntos no se exigen", "for idx in self.grupos:\n            if len(", "for idx in []:\n            if len("),
    ("núcleos cerrados no se exigen", "for ancla, fuera in self.nucleo_ancla:\n            if any(", "for ancla, fuera in []:\n            if any("),
    ("disciplina municipal no se exige", "if self.disciplina:\n            claves_de", "if False:\n            claves_de"),
    ("el número de distritos no se exige", "if len(etiquetas) != self.k:", "if False:"),
    ("plan de otras unidades aceptado", "if set(plan) != unidades:", "if False:"),
    ("átomo partido aceptado", "if len(ls) != 1:", "if False:"),
    ("OPTIMO con etapas abiertas aceptado", "if estado == \"OPTIMO\" and (len(etapas) != len(ETAPAS) or cerradas != len(ETAPAS)):",
     "if False:"),
    ("el óptimo real no se compara", "if optimo[:cerradas] != prefijo:", "if False:"),
    ("cota falsa aceptada", "if cota is not None and cota > real:", "if False:"),
    ("SIN_SOLUCION con reparto válido aceptado", "if en[\"factibles\"]:\n        v[\"testigo\"]", "if False:\n        v[\"testigo\"]"),
    ("SIN_SOLUCION por plan rechazado por el núcleo juzgado como imposibilidad", "if str(v.get(\"motivo_declarado\") or \"\").startswith(RECHAZADO_POR_EL_NUCLEO):",
     "if False:"),
    ("presupuesto de nodos ignorado", "if nodos[0] > max_nodos:", "if False:"),
    ("certifica siempre por cotas", "if prefijo == lb[:cerradas]:", "if True:"),
    ("NO_APLICA da 0", "return _fin(v, INDECISO, None, \"NO_APLICA", "return _fin(v, OK, None, \"NO_APLICA"),
    ("el reparto en el suelo se pierde", "if ps >= lo and r2", "if ps > lo and r2"),
    ("repartos duplicados al enumerar", "ex |= b\n\n        if pob[semilla]", "pass\n\n        if pob[semilla]"),
    ("el distrito no llega al techo justo", "if ps + pob[v] <= hi:", "if ps + pob[v] < hi:"),
    ("el resto justo en el suelo se pierde", "(quedan - 1) * lo <= p2 <=", "(quedan - 1) * lo < p2 <="),
    ("el resto justo en el techo se pierde", "p2 <= (quedan - 1) * hi:", "p2 < (quedan - 1) * hi:"),
    ("la tolerancia fraccionaria se redondea hacia arriba", "self.tol_den = math.floor(self.tolerancia * self.den)",
     "self.tol_den = math.ceil(self.tolerancia * self.den)"),
    ("SIN_SOLUCION sin presupuesto dada por reproducida", "if not en[\"completo\"]:", "if False:"),
    ("SIN_SOLUCION con más átomos que el límite se enumera", "if inst.n > max_atomos:", "if False:"),
    ("etapa cerrada que no iguala el plan aceptada", "if estado in CERRADAS:\n            if valor != calculado:", "if estado in CERRADAS:\n            if False:"),
    ("etapa abierta con más valor que el declarado aceptada", "elif calculado > valor:", "elif False:"),
    ("etapa abierta exige igualdad (como en 1.0.0 antes de corregirlo)", "if estado in CERRADAS:\n            if valor != calculado:",
     "if True:\n            if valor != calculado:"),
    ("cotas sin enumerar no se comprueban", "_comprobar_cotas(etapas, list(prefijo) + list(clave[cerradas:]), min(len(etapas), cerradas + 1), v, \"el valor demostrado\")",
     "pass"),
    ("cota de la etapa abierta sin enumerar no se comprueba", "min(len(etapas), cerradas + 1), v, \"el valor demostrado\"", "cerradas, v, \"el valor demostrado\""),
]


class Esperados(unittest.TestCase):
    def test_bateria_del_original(self):
        esperado = [c[5] for c in casos()]
        self.assertEqual(bateria(ve), esperado)

    def test_el_codigo_de_salida_es_el_documentado(self):
        self.assertEqual((ve.OK, ve.DIFIERE, ve.INDECISO), (0, 1, 2))

    def test_el_veredicto_dice_por_que_y_da_testigo(self):
        d = next(c for c in casos() if c[0].startswith("D "))
        v = ve.verificar(ve.Instancia(d[1]), d[2], d[3])
        self.assertIn("es [0, 600, 0, 0, 0] y declara [0, 600, 2, 0, 0]", v["discrepancias"][0])  # el óptimo real, no el declarado
        self.assertEqual(v["testigo"], {"u0": "X0", "u1": "X0", "u2": "X0", "u3": "X1", "u4": "X1", "u5": "X1"})  # las filas
        b2 = next(c for c in casos() if c[0].startswith("B2"))
        v = ve.verificar(ve.Instancia(b2[1]), b2[2])
        self.assertTrue(any("UNKNOWN" in n for n in v["notas"]))  # el solver no la había probado

    def test_el_motivo_y_las_notas_dicen_lo_que_paso(self):
        b = next(c for c in casos() if c[0].startswith("B "))
        v = ve.verificar(ve.Instancia(b[1]), b[2])
        self.assertEqual(v["notas"], [])  # INFEASIBLE es lo que dice el solver: nada que anotar
        q = next(c for c in casos() if c[0].startswith("Q "))
        self.assertIn("presupuesto de 3 nodos agotado", ve.verificar(ve.Instancia(q[1]), q[2], q[3], max_nodos=3)["motivo"])
        q2 = next(c for c in casos() if c[0].startswith("Q2"))
        self.assertIn("6 átomos > 3", ve.verificar(ve.Instancia(q2[1]), q2[2], q2[3], max_atomos=3)["motivo"])

    def test_los_limites_por_defecto_son_los_documentados(self):
        self.assertEqual((ve.MAX_ATOMOS, ve.MAX_NODOS), (20, 1_000_000))
        sin = rejilla()
        del sin["max_mixtos"]
        self.assertEqual(ve.Instancia(sin).max_mixtos, 1)  # sin `max_mixtos` en el fichero

    def test_el_presupuesto_de_nodos_es_exacto(self):
        """Con max_nodos igual a los nodos que hacen falta termina; con uno menos, no; y el primer nodo cuenta 1 (no 0 ni 2)."""
        i = ve.Instancia(rejilla())
        total = ve.enumerar(i)
        self.assertTrue(total["completo"])
        self.assertTrue(ve.enumerar(i, total["nodos"])["completo"])
        self.assertFalse(ve.enumerar(i, total["nodos"] - 1)["completo"])
        self.assertEqual(ve.enumerar(i, 0)["nodos"], 1)

    def test_menos_atomos_que_distritos_no_tiene_reparto(self):
        i = ve.Instancia(inst([10], [], k=2, suelo=0, techo=10, tol=5))
        self.assertEqual(ve.enumerar(i), {"completo": True, "factibles": 0, "mejor": None, "testigo": None, "iguales": 0, "nodos": 0})
        v = ve.verificar(i, bloque("SIN_SOLUCION", [["fuera", "INFEASIBLE", None, None]]))
        self.assertEqual((v["codigo"], v["enumeracion"]["nodos"], v["enumeracion"]["completo"]), (0, 0, True))

    def test_un_solo_cierre_falso_basta_en_cada_etapa(self):
        """El estado OPTIMO de E3 con cualquier etapa alterada en uno deja de reproducirse."""
        datos, plan = rejilla(fronteras=FRONTERA_REJILLA, demarcaciones=[[0, 1, 2], [3, 4, 5]]), FILAS
        bueno = etapas((0, 600, 0, 3000, 0), constantes=())
        self.assertEqual(ve.verificar(ve.Instancia(datos), bloque("OPTIMO", bueno), plan)["codigo"], 0)
        for i in range(5):
            malo = [list(e) for e in bueno]
            malo[i][2] += 1
            malo[i][3] += 1
            self.assertEqual(ve.verificar(ve.Instancia(datos), bloque("OPTIMO", malo), plan)["codigo"], 1, ve.ETAPAS[i])


class Mutantes(unittest.TestCase):
    def test_cada_comprobacion_tiene_un_mutante_que_la_bateria_distingue(self):
        origen = RUTA.read_text(encoding="utf-8")
        esperado = [c[5] for c in casos()]
        vivos = []
        for nombre, viejo, nuevo in MUTANTES:
            if bateria(modulo_mutado(origen, viejo, nuevo)) == esperado:
                vivos.append(nombre)
        self.assertEqual(vivos, [], f"mutantes que la batería no distingue del original: {vivos}")


class Entradas(unittest.TestCase):
    def test_instancia_mal_formada_es_error_de_entrada(self):
        base = rejilla()
        for cambio in ({"esquema": "otro"}, {"k": 1}, {"objetivo": "299"}, {"atomos": []}, {"aristas": [[0, 0]]}, {"suelo": 1.5},
                       {"tolerancia_dura": "si"}, {"demarcaciones": [[9]]}):
            with self.assertRaises(ve.ErrorEntrada, msg=str(cambio)):
                ve.Instancia({**base, **cambio})
        dup = json.loads(json.dumps(base))
        dup["atomos"][1]["secs"] = ["u0"]
        with self.assertRaises(ve.ErrorEntrada):
            ve.Instancia(dup)

    def test_cada_forma_mal_escrita_de_la_instancia_es_error_de_entrada(self):
        """Una a una (nada de «alguna de estas»): cada línea de validación de `Instancia.__init__` tiene su entrada mala y su par bueno."""
        def cambia(**kw):
            datos = json.loads(json.dumps(rejilla()))
            for k, v in kw.items():
                if k.startswith("atomo0_"):
                    datos["atomos"][0][k[7:]] = v
                else:
                    datos[k] = v
            return datos
        malas = [
            cambia(k=True), cambia(k="2"), cambia(k=2.0), cambia(max_mixtos=0), cambia(max_mixtos=1.5),
            cambia(atomos="x"), cambia(atomos={}), cambia(atomos=[], objetivo="0", suelo="0", techo="0", tolerancia="0", aristas=[], demarcaciones=[], fronteras_mm=[]),
            cambia(atomo0_secs=[]), cambia(atomo0_secs="u0"), cambia(atomo0_secs=[1]), cambia(atomo0_pob=-1), cambia(atomo0_pob="5"),
            cambia(atomo0_pob=True), cambia(atomo0_grupo="a"), cambia(atomo0_nucleos="N1"), cambia(atomo0_nucleos=[1]),
            cambia(atomo0_claves=7), cambia(atomo0_claves=[["A"]]), cambia(atomo0_claves=[[5, 1]]), cambia(atomo0_claves=[["A", -1]]),
            cambia(aristas="x"), cambia(aristas=7), cambia(aristas={}), cambia(aristas=[[0, 1, 2]]), cambia(aristas=[[0, 6]]), cambia(aristas=[[6, 0]]), cambia(aristas=[[0, 0]]),
            cambia(aristas=[["a", "b"]]),
            cambia(demarcaciones="x"), cambia(demarcaciones=7), cambia(demarcaciones=[["a"]]), cambia(demarcaciones=[[6]]), cambia(demarcaciones=[[-1]]),
            cambia(fronteras_mm="x"), cambia(fronteras_mm=7), cambia(fronteras_mm=[[0, 1]]), cambia(fronteras_mm=[[0, 6, 5]]), cambia(fronteras_mm=[[6, 0, 5]]),
            cambia(fronteras_mm=[[0, 1, -5]]),
            cambia(suelo="301"), cambia(techo="299"), cambia(suelo="-1"), cambia(tolerancia="-1"),
        ]
        for n, datos in enumerate(malas):
            with self.assertRaises(ve.ErrorEntrada, msg=f"la mala número {n} (cuenta desde 0 en la lista `malas`)"):
                ve.Instancia(datos)
        buenas = [  # el borde que NO es error
            cambia(suelo="300"), cambia(techo="300"), cambia(tolerancia="0"), cambia(atomo0_pob=0, objetivo="250", suelo="200"), cambia(atomo0_claves=[[None, 5]]),
            cambia(atomo0_claves=[["A", 0], ["A", 7]]), cambia(aristas=[[0, 5]]), cambia(demarcaciones=[[5]]), cambia(fronteras_mm=[[0, 5, 0]]),
            cambia(atomo0_nucleos=[None, "N1"]), cambia(max_mixtos=3),
        ]
        for datos in buenas:
            ve.Instancia(datos)
        c = ve.Instancia(cambia(atomo0_claves=[["A", 30], ["A", 70]]))
        self.assertEqual(c.claves[0], {"A": 100})  # las repetidas suman
        self.assertEqual(ve.Instancia(cambia(atomo0_pob=0, objetivo="250", suelo="200")).pob[0], 0)

    def test_etapas_de_mas_son_error_de_entrada(self):
        seis = [[n, "OPTIMAL", 0, 0] for n in ve.ETAPAS] + [["desvio", "OPTIMAL", 0, 0]]
        with self.assertRaises(ve.ErrorEntrada):
            ve.leer_etapas({"etapas": seis})
        self.assertEqual(len(ve.leer_etapas({"etapas": seis[:5]})), 5)

    def test_numeros_desmesurados_o_con_exponente_son_error_de_entrada(self):
        """«1e999999», decimales, 40 cifras, un entero de 133 bits o «1/0» no son números del esquema: error de entrada, no un traceback."""
        base = rejilla()
        for cambio in ({"tolerancia": "1e999999"}, {"suelo": "0.5"}, {"suelo": "9" * 40}, {"objetivo": 10 ** 40}, {"techo": "1/0"}, {"suelo": "x/2"}):
            with self.assertRaises(ve.ErrorEntrada, msg=str(cambio)):
                ve.Instancia({**base, **cambio})
        self.assertEqual(ve._fraccion(2 ** 99, "x"), 2 ** 99)  # 100 bits caben; 101 no
        with self.assertRaises(ve.ErrorEntrada):
            ve._fraccion(2 ** 100, "x")

    def test_etapas_mal_formadas(self):
        for et in ([["exceso_8", "OPTIMAL", 0, 0]], [["fuera", "OPTIMAL", 1.5, 0]], [["fuera", "OPTIMAL", 0]], "x"):
            with self.assertRaises(ve.ErrorEntrada):
                ve.leer_etapas({"etapas": et})

    def test_bloque_exacto_acepta_competicion_p30_y_bloque_suelto(self):
        b = bloque("OPTIMO", [])
        self.assertIs(ve.bloque_exacto({"ganador": "exacto", "exacto": b}), b)
        self.assertIs(ve.bloque_exacto(b), b)
        with self.assertRaises(ve.ErrorEntrada):
            ve.bloque_exacto({"ganador": "canonico"})


class Ficheros(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def _escribir(self, nombre, obj):
        ruta = self.dir / nombre
        ruta.write_text(json.dumps(obj), encoding="utf-8")
        return str(ruta)

    def _cli(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            cod = ve.main(list(args))
        return cod, buf.getvalue()

    def test_cli_con_competicion_json_y_plan(self):
        d = next(c for c in casos() if c[0].startswith("A "))
        i = self._escribir("instancia.json", d[1])
        r = self._escribir("COMPETICION.json", {"ganador": "exacto", "exacto": d[2], "candidatos": []})
        p = self._escribir("PLAN_GANADOR.json", d[3])
        cod, salida = self._cli("--instancia", i, "--resultado", r, "--plan", p)
        self.assertEqual(cod, 0)
        self.assertTrue(salida.startswith("OK: declarado OPTIMO, verificado OPTIMO"), salida)
        cod, salida = self._cli("--instancia", i, "--resultado", r, "--plan", p, "--json")
        self.assertEqual((cod, json.loads(salida)["codigo"]), (0, 0))

    def test_cli_sale_con_1_con_2_y_con_2_si_el_fichero_no_existe(self):
        d = next(c for c in casos() if c[0].startswith("D "))
        i = self._escribir("i.json", d[1])
        r = self._escribir("r.json", d[2])
        p = self._escribir("p.json", d[3])
        self.assertEqual(self._cli("--instancia", i, "--resultado", r, "--plan", p)[0], 1)
        self.assertEqual(self._cli("--instancia", i, "--resultado", r)[0], 2)  # sin plan
        self.assertEqual(self._cli("--instancia", str(self.dir / "no_existe.json"), "--resultado", r, "--plan", p)[0], 2)
        self.assertEqual(self._cli("--instancia", i, "--resultado", self._escribir("mal.json", {"x": 1}))[0], 2)

    def test_entradas_corruptas_salen_con_2_y_no_con_traceback(self):
        d = next(c for c in casos() if c[0].startswith("A "))
        r = self._escribir("r.json", d[2])
        mala_gz = self.dir / "mala.json.gz"
        mala_gz.write_bytes(b"\x1f\x8b\x08\x00no es gzip")
        self.assertEqual(self._cli("--instancia", str(mala_gz), "--resultado", r)[0], 2)
        raro = self._escribir("raro.json", {**d[1], "atomos": [{"secs": ["u0"], "pob": 1, "claves": 7}]})
        self.assertEqual(self._cli("--instancia", raro, "--resultado", r)[0], 2)
        self.assertEqual(self._cli("--instancia", self._escribir("lista.json", [1, 2]), "--resultado", r)[0], 2)
        i = self._escribir("i.json", d[1])
        self.assertEqual(self._cli("--instancia", i, "--resultado", r, "--plan", self._escribir("plan.json", [1]))[0], 2)

    def test_argumentos_obligatorios_y_salida_json_canonica(self):
        for args in ([], ["--instancia", "i.json"], ["--resultado", "r.json"]):
            with self.assertRaises(SystemExit) as cm, redirect_stderr(io.StringIO()):
                ve.main(args)
            self.assertEqual(cm.exception.code, 2, args)
        d = next(c for c in casos() if c[0].startswith("A "))
        i = self._escribir("i.json", d[1])
        r = self._escribir("r.json", d[2])
        p = self._escribir("p.json", d[3])
        cod, salida = self._cli("--instancia", i, "--resultado", r, "--plan", p, "--json")
        self.assertEqual(cod, 0)
        claves = list(json.loads(salida))
        self.assertEqual(claves, sorted(claves))  # sort_keys
        self.assertIn("enumeración exhaustiva", salida)  # ensure_ascii=False: los acentos van tal cual, no como \u00f3

    def test_la_instancia_escrita_es_canonica_utf8_y_sin_fecha(self):
        datos = {"esquema": ve.ESQUEMA, "a": "ñandú", "b": [1, 2]}
        plano, comprimido = self.dir / "i.json", self.dir / "i.json.gz"
        ve.escribir_instancia(datos, plano)
        self.assertEqual(plano.read_bytes(), '{"a":"ñandú","b":[1,2],"esquema":"ddd.exacto.instancia/1"}'.encode("utf-8"))
        ve.escribir_instancia(datos, comprimido)
        self.assertEqual(comprimido.read_bytes()[4:8], b"\0\0\0\0")  # mtime = 0 en la cabecera de gzip
        self.assertEqual(gzip.decompress(comprimido.read_bytes()), plano.read_bytes())

    def test_un_fallo_inesperado_sale_con_2_y_no_con_traceback(self):
        """Cualquier excepción que no sea ErrorEntrada (aquí un ValueError) es «no puedo decidir» (2), no el 1 de «difiere» que da un traceback."""
        d = next(c for c in casos() if c[0].startswith("A "))
        i = self._escribir("i.json", d[1])
        r = self._escribir("r.json", d[2])
        p = self._escribir("p.json", d[3])
        with mock.patch.object(ve, "verificar", side_effect=ValueError("Exceeds the limit (4300 digits)")):
            cod, salida = self._cli("--instancia", i, "--resultado", r, "--plan", p)
        self.assertEqual(cod, 2)
        self.assertIn("entrada no válida (ValueError)", salida)
        malo = self._escribir("exp.json", {**d[1], "tolerancia": "1e999999"})
        self.assertEqual(self._cli("--instancia", malo, "--resultado", r, "--plan", p)[0], 2)

    def test_sha256_de_la_instancia_fijada(self):
        d = next(c for c in casos() if c[0].startswith("A "))
        ruta = self.dir / "instancia.json.gz"
        sha = ve.escribir_instancia(d[1], ruta)
        self.assertEqual(sha, hashlib.sha256(ruta.read_bytes()).hexdigest())
        self.assertEqual(json.loads(gzip.decompress(ruta.read_bytes())), d[1])
        r = self._escribir("r.json", d[2])
        p = self._escribir("p.json", d[3])
        self.assertEqual(self._cli("--instancia", str(ruta), "--resultado", r, "--plan", p, "--sha256-instancia", sha)[0], 0)
        self.assertEqual(self._cli("--instancia", str(ruta), "--resultado", r, "--plan", p, "--sha256-instancia", "0" * 64)[0], 1)

    def test_escribir_instancia_es_determinista(self):
        d = next(c for c in casos() if c[0].startswith("A "))
        a, b = self.dir / "a.json.gz", self.dir / "b.json.gz"
        self.assertEqual(ve.escribir_instancia(d[1], a), ve.escribir_instancia(dict(reversed(list(d[1].items()))), b))
        self.assertEqual(a.read_bytes(), b.read_bytes())

    def test_solo_biblioteca_estandar_al_importarlo(self):
        codigo = ("import sys; sys.path.insert(0, sys.argv[1]); import herramientas.verificar_exacto; "
                  "assert not {'ortools', 'deslinde', 'ddd_motor2', 'numpy', 'scipy'} & set(sys.modules), sorted(sys.modules)")
        r = subprocess.run([sys.executable, "-I", "-c", codigo, str(ROOT / "motor")], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_ejecutable_como_script(self):
        d = next(c for c in casos() if c[0].startswith("B "))
        i = self._escribir("i.json", d[1])
        r = self._escribir("r.json", d[2])
        p = subprocess.run([sys.executable, "-I", str(RUTA), "--instancia", i, "--resultado", r], capture_output=True, text=True, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("imposibilidad reproducida", p.stdout)


@requiere_ortools
class ContraElExactoReal(unittest.TestCase):
    """El verificador y CP-SAT sobre los mismos repartos pequeños: instancias aleatorias con semilla fija (n 5-9, K 2-3, con y sin disciplina
    municipal y tolerancia dura). El verificador debe reproducir el estado que da el exacto real, sea OPTIMO o SIN_SOLUCION."""

    CASOS = [(seed, n, k, disc, dura) for seed in range(1, 5) for n in (6, 8) for k in (2, 3) for disc in (False, True) for dura in (False, True)]

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT))
        import ddd_motor2  # noqa: F401,PLC0415  (registra el paquete deslinde en sys.path)
        from ddd_motor2.reglas import Criterio, Problema, Reglas, Unidad  # noqa: PLC0415
        cls.Criterio, cls.Problema, cls.Reglas, cls.Unidad = Criterio, Problema, Reglas, Unidad

    def _montar(self, seed, n, k, disc, dura):
        rng = random.Random(f"{seed}-{n}-{k}-{disc}-{dura}")
        ids = [f"u{i}" for i in range(n)]
        aristas = {(ids[rng.randrange(i)], ids[i]) for i in range(1, n)}
        for _ in range(rng.randrange(0, n)):
            aristas.add(tuple(sorted(rng.sample(ids, 2))))
        aristas = tuple(sorted(tuple(sorted(e)) for e in aristas))
        us = tuple(self.Unidad(u, rng.randrange(80, 121), municipio=f"30{rng.randrange(4) if disc else i:03d}", provincia="30")
                   for i, u in enumerate(ids))
        pj = {u: rng.choice([None, "A", "B", "C"]) for u in ids}
        ca = {u: rng.choice([None, "X", "Y"]) for u in ids}
        largo = {e: float(rng.randrange(0, 5000)) for e in aristas}
        cfg = {"validation": {"expected_districts": k, "population_floor_ratio": 0.85, "population_cap_ratio": 1.15,
                              "target_tolerance_ratio": 0.10, "require_single_province_per_district": True,
                              "require_municipality_discipline": disc, "province_districts": {}}}
        crit = self.Criterio(tolerancia="dura") if dura else self.Criterio()
        nat = types.SimpleNamespace(pj=pj, ca=ca, largo=largo)
        return self.Problema(us, aristas), self.Reglas.desde_contrato(cfg, crit), nat

    def test_reproduce_el_estado_del_exacto_real(self):
        from deslinde.exacto import resolver  # noqa: PLC0415
        estados, falsificados = {}, 0
        for caso in self.CASOS:
            p, r, nat = self._montar(*caso)
            plan, info = resolver(p, r, nat, None)
            datos = ve.instancia_desde_modelo(p, r, nat)
            v = ve.verificar(ve.Instancia(datos), json.loads(json.dumps(info)), plan)
            self.assertEqual((v["codigo"], v["estado_verificado"]), (0, info["estado"]), (caso, info["estado"], v["motivo"]))
            estados[(info["estado"], caso[3], caso[4])] = estados.get((info["estado"], caso[3], caso[4]), 0) + 1
            if info["estado"] == "OPTIMO":  # y cualquier valor alterado en uno deja de reproducirse
                malo = json.loads(json.dumps(info))
                malo["etapas"][4][2] += 1
                self.assertEqual(ve.verificar(ve.Instancia(datos), malo, plan)["codigo"], 1, caso)
                falsificados += 1
        for combinacion in ((False, False), (True, False), (False, True), (True, True)):  # no es vacío en ningún modo del modelo
            self.assertTrue(estados.get(("OPTIMO",) + combinacion, 0) >= 1, (combinacion, estados))
        self.assertTrue(estados.get(("SIN_SOLUCION", False, False), 0) >= 1, estados)
        self.assertGreaterEqual(falsificados, 8)

    def test_nucleo_cerrado_con_el_exacto_real(self):
        """2×3 de 100 con u0,u1,u2 en el núcleo N1 (un átomo de 300): su distrito no admite a nadie más; el otro es u3,u4,u5."""
        from deslinde.exacto import resolver  # noqa: PLC0415
        us = tuple(self.Unidad(f"u{i}", 100, municipio=f"30{i:03d}", provincia="30", nucleo_cerrado="N1" if i < 3 else None) for i in range(6))
        p = self.Problema(us, tuple((f"u{a}", f"u{b}") for a, b in REJILLA_ARISTAS))
        cfg = {"validation": {"expected_districts": 2, "population_floor_ratio": 0.85, "population_cap_ratio": 1.15,
                              "target_tolerance_ratio": 0.10, "require_single_province_per_district": True,
                              "require_municipality_discipline": False, "province_districts": {}, "preserve_closed_urban": True}}
        r = self.Reglas.desde_contrato(cfg, self.Criterio())
        nat = types.SimpleNamespace(pj={u.id: None for u in us}, ca={u.id: None for u in us}, largo={})
        plan, info = resolver(p, r, nat, None)
        self.assertEqual(info["estado"], "OPTIMO")
        datos = ve.instancia_desde_modelo(p, r, nat)
        self.assertEqual(sorted(len(a["secs"]) for a in datos["atomos"]), [1, 1, 1, 3])
        self.assertEqual([a["nucleos"] for a in datos["atomos"] if len(a["secs"]) == 3], [["N1"]])
        v = ve.verificar(ve.Instancia(datos), json.loads(json.dumps(info)), plan)
        self.assertEqual((v["codigo"], v["estado_verificado"], v["enumeracion"]["factibles"]), (0, "OPTIMO", 1))
        # el mismo plan con el núcleo partido (u2 con el otro distrito) no es un reparto válido
        malo = dict(plan)
        malo["u2"] = plan["u3"]
        self.assertEqual(ve.verificar(ve.Instancia(datos), json.loads(json.dumps(info)), malo)["codigo"], 1)

    def test_las_fronteras_de_cero_mm_no_se_exportan(self):
        p, r, nat = self._montar(1, 6, 2, False, False)
        a, b = p.aristas[0]
        nat.largo[(a, b)] = 0.0004  # 0,4 mm: redondea a 0
        nat.largo[p.aristas[1]] = 1.0  # 1 m = 1000 mm
        nat.largo[p.aristas[2]] = 0.001  # 1 mm: el mínimo que se exporta
        datos = ve.instancia_desde_modelo(p, r, nat)
        self.assertTrue(all(mm > 0 for _, _, mm in datos["fronteras_mm"]))
        self.assertIn(1000, [mm for _, _, mm in datos["fronteras_mm"]])
        self.assertIn(1, [mm for _, _, mm in datos["fronteras_mm"]])

    def test_la_instancia_exportada_lleva_lo_que_usa_el_modelo(self):
        p, r, nat = self._montar(1, 6, 2, True, False)
        datos = ve.instancia_desde_modelo(p, r, nat)
        self.assertEqual(datos["esquema"], ve.ESQUEMA)
        self.assertEqual((datos["k"], datos["disciplina_municipal"], datos["tolerancia_dura"]), (2, True, False))
        self.assertEqual(sum(a["pob"] for a in datos["atomos"]), p.poblacion_total)
        self.assertEqual(sorted(s for a in datos["atomos"] for s in a["secs"]), sorted(u.id for u in p.unidades))
        self.assertEqual(Fraction(datos["objetivo"]), Fraction(p.poblacion_total, 2))


if __name__ == "__main__":
    unittest.main()
