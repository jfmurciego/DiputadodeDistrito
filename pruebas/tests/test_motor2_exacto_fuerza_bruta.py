#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""El candidato «exacto» (CP-SAT, deslinde.exacto) frente a la búsqueda exhaustiva (auditoría 18-12-2026, M-A3-02).

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)

Para 132 instancias pequeñas (6 a 9 unidades, K = 2 o 3, semilla fija) se enumeran TODAS las particiones en K bloques, se
queda con las válidas (suelo, techo, tolerancia dura si toca y contigüidad, con un predicado escrito aquí, no el del núcleo) y
se calcula en fracciones exactas la clave D8 de cada una: (distritos fuera de tolerancia, exceso sobre el 8 %, demarcaciones
partidas, frontera cortada, desvío máximo). El resultado de `exacto.resolver` debe coincidir: sin plan y sin que haga falta el
rechazo posterior del núcleo cuando no hay ningún plan válido, y con un plan válido, estado OPTIMO y la MISMA clave que el
mejor de la búsqueda exhaustiva cuando lo hay.

Las instancias no son solo aleatorias: según el modo, los límites se construyen para que un plan real caiga EXACTAMENTE en el
suelo, en el techo o en la tolerancia, o para que ningún plan cumpla por UN habitante (instancias infactibles). Así un +1 o un −1
en el suelo o el techo del modelo CP-SAT cambia la clave del óptimo o su factibilidad en alguna instancia. El generador es propio
(congruencial), de modo que las instancias no dependen de la versión de Python. Necesita OR-Tools.
"""
from __future__ import annotations

import importlib.util
import sys
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ddd_motor2.reglas import Criterio, Problema, Reglas, Unidad  # noqa: E402

TIENE_ORTOOLS = importlib.util.find_spec("ortools") is not None
SEMILLA = 20261218
N_INSTANCIAS = 132
CENSO = (74, 58, 19)  # (con plan válido, sin plan válido, con un distrito del óptimo exactamente en suelo o techo)
MODOS = ("estandar", "limites_en_un_plan", "solo_suelo_en_un_plan", "solo_techo_en_un_plan", "sin_plan_por_un_habitante_suelo",
         "sin_plan_por_un_habitante_techo", "tolerancia_dura_en_un_plan", "techo_un_habitante_bajo_el_optimo",
         "suelo_un_habitante_sobre_el_optimo", "limites_en_el_optimo", "tolerancia_dura_un_habitante_bajo_el_optimo")


class Azar:
    """Congruencial de Numerical Recipes: la misma sucesión en cualquier Python (random no la garantiza entre versiones)."""

    def __init__(self, semilla):
        self.estado = semilla & 0xFFFFFFFF

    def entero(self, n):
        self.estado = (1664525 * self.estado + 1013904223) & 0xFFFFFFFF
        return (self.estado >> 8) % n

    def elegir(self, opciones):
        return opciones[self.entero(len(opciones))]


class Instancia:
    def __init__(self, azar, numero):
        self.modo = MODOS[numero % len(MODOS)]
        self.n = azar.elegir((6, 7, 8, 9))
        self.k = azar.elegir((2, 3))
        n = self.n
        aristas = {(azar.entero(i), i) for i in range(1, n)}  # un árbol: el grafo es conexo
        for _ in range(azar.entero(n)):
            a, b = azar.entero(n), azar.entero(n)
            if a != b:
                aristas.add((min(a, b), max(a, b)))
        self.aristas = sorted(aristas)
        self.pob = [60 + azar.entero(200) for _ in range(n)]
        self.pj = [azar.elegir((None, "A", "B", "C")) for _ in range(n)]
        self.ca = [azar.elegir((None, "X", "Y")) for _ in range(n)]
        self.metros = {e: azar.entero(5000) for e in self.aristas}
        self.eleccion = azar.entero(1 << 20)  # qué plan conectado fija los límites en los modos «en un plan»
        self.vecinos = [0] * n
        for a, b in self.aristas:
            self.vecinos[a] |= 1 << b
            self.vecinos[b] |= 1 << a
        self.total = sum(self.pob)
        self.objetivo = Fraction(self.total, self.k)
        self._conexa = {}
        self.desplazado = False  # True si el límite se movió un habitante más allá de lo que alcanza cualquier plan

    def conexa(self, mascara):
        r = self._conexa.get(mascara)
        if r is None:
            visto = mascara & -mascara
            while True:
                nuevo, m = visto, visto
                while m:
                    bit = m & -m
                    nuevo |= self.vecinos[bit.bit_length() - 1] & mascara
                    m ^= bit
                if nuevo == visto:
                    break
                visto = nuevo
            r = self._conexa[mascara] = visto == mascara
        return r

    def particiones_conexas(self):
        """[(etiquetas, poblaciones por bloque)] de TODAS las particiones en k bloques conexos (etiquetas canónicas)."""
        n, k, salida, lab = self.n, self.k, [], [0] * self.n

        def rec(i, usados):
            if i == n:
                if usados == k:
                    masc = [0] * k
                    for u, b in enumerate(lab):
                        masc[b] |= 1 << u
                    if all(self.conexa(m) for m in masc):
                        salida.append((tuple(lab), tuple(sum(self.pob[u] for u in range(n) if lab[u] == b) for b in range(k))))
                return
            if k - usados > n - i:
                return
            for b in range(min(usados + 1, k)):
                lab[i] = b
                rec(i + 1, max(usados, b + 1))

        rec(0, 0)
        return salida

    def contrato(self, conexas):
        """(contrato, criterio, suelo, techo, tolerancia absoluta, dura) según el modo; límites exactos como fracciones."""
        obj = self.objetivo
        suelo, techo, tol, dura = obj * Fraction(85, 100), obj * Fraction(115, 100), obj / 10, False
        modo = self.modo
        elegida = conexas[self.eleccion % len(conexas)][1]
        # el mejor plan con límites holgados (obj/2 .. 3·obj/2): los modos «óptimo» aprietan el límite justo sobre él
        laxos = [(self.clave(lab, pops, obj / 10), pops) for lab, pops in conexas
                 if min(pops) >= obj / 2 and max(pops) <= obj * Fraction(3, 2)]
        optimo = min(laxos)[1] if laxos else elegida
        if modo == "limites_en_un_plan":
            suelo, techo = Fraction(min(elegida)), Fraction(max(elegida))
        elif modo == "solo_suelo_en_un_plan":
            suelo, techo = Fraction(min(elegida)), obj * Fraction(3, 2)
        elif modo == "solo_techo_en_un_plan":
            suelo, techo = obj / 2, Fraction(max(elegida))
        elif modo == "tolerancia_dura_en_un_plan":
            suelo, techo, tol, dura = obj / 2, obj * Fraction(3, 2), max(abs(p - obj) for p in elegida), True
        elif modo == "sin_plan_por_un_habitante_suelo":
            mejor_minimo = max(min(pops) for _, pops in conexas)  # nadie llega a mejor_minimo + 1
            if mejor_minimo + 1 <= obj:
                suelo, techo, self.desplazado = Fraction(mejor_minimo + 1), obj * Fraction(3, 2), True
        elif modo == "sin_plan_por_un_habitante_techo":
            mejor_maximo = min(max(pops) for _, pops in conexas)  # nadie baja de mejor_maximo − 1 en el mayor
            if mejor_maximo - 1 >= obj:
                suelo, techo, self.desplazado = obj / 2, Fraction(mejor_maximo - 1), True
        elif modo == "techo_un_habitante_bajo_el_optimo":
            if max(optimo) - 1 >= obj:  # el techo deja fuera al óptimo por un habitante
                suelo, techo = obj / 2, Fraction(max(optimo) - 1)
        elif modo == "suelo_un_habitante_sobre_el_optimo":
            if min(optimo) + 1 <= obj:  # el suelo deja fuera al óptimo por un habitante
                suelo, techo = Fraction(min(optimo) + 1), obj * Fraction(3, 2)
        elif modo == "limites_en_el_optimo":
            suelo, techo = Fraction(min(optimo)), Fraction(max(optimo))  # el óptimo cabe, justo
        elif modo == "tolerancia_dura_un_habitante_bajo_el_optimo":
            desvio = max(abs(p - obj) for p in optimo)
            if desvio >= 1:  # la tolerancia dura deja fuera al óptimo por un habitante
                suelo, techo, tol, dura = obj / 2, obj * Fraction(3, 2), desvio - 1, True

        def fr(x):
            return f"{x.numerator}/{x.denominator}"
        cfg = {"validation": {"expected_districts": self.k, "population_floor_ratio": fr(suelo / obj),
                              "population_cap_ratio": fr(techo / obj), "target_tolerance_ratio": fr(tol / obj),
                              "require_single_province_per_district": True, "require_municipality_discipline": False,
                              "province_districts": {}}}
        return cfg, Criterio(tolerancia="dura" if dura else "metrica"), suelo, techo, tol, dura

    def problema(self):
        us = tuple(Unidad(f"u{i}", p, municipio=f"30{i:03d}", provincia="30") for i, p in enumerate(self.pob))
        return Problema(us, tuple((f"u{a}", f"u{b}") for a, b in self.aristas))

    def clave(self, etiquetas, pops, tol):
        """Clave D8 de un plan, en fracciones exactas y escrita aparte de la del código: (fuera, exceso, partidas, corte, desvío máx.)."""
        obj = self.objetivo
        rel = [abs(Fraction(p) - obj) / obj for p in pops]
        fuera = sum(1 for p in pops if abs(p - obj) > tol)
        dentro = [r for r, p in zip(rel, pops) if abs(p - obj) <= tol]
        exceso = max(Fraction(0), (max(dentro) if dentro else Fraction(0)) - Fraction(2, 25))
        partidas = 0
        for tabla in (self.pj, self.ca):
            for grupo in {g for g in tabla if g is not None}:
                partidas += len({etiquetas[u] for u in range(self.n) if tabla[u] == grupo}) > 1
        corte = sum(m for (a, b), m in self.metros.items() if etiquetas[a] != etiquetas[b])
        return (fuera, exceso, partidas, corte, max(rel))

    def natural(self):
        class Natural:  # lo único que lee exacto.py de naturalidad_clave.Natural
            pass
        nat = Natural()
        nat.pj = {f"u{i}": g for i, g in enumerate(self.pj)}
        nat.ca = {f"u{i}": g for i, g in enumerate(self.ca)}
        nat.largo = {(f"u{a}", f"u{b}"): float(m) for (a, b), m in self.metros.items()}
        return nat


def etiquetas_de(plan, n):
    """Plan del exacto (unidad → distrito) a etiquetas canónicas (el primer distrito que aparece es el 0)."""
    orden = {}
    return tuple(orden.setdefault(plan[f"u{i}"], len(orden)) for i in range(n))


@unittest.skipUnless(TIENE_ORTOOLS, "sin ortools (entorno mínimo)")
class ExactoFrenteAFuerzaBruta(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from deslinde.exacto import resolver
        azar = Azar(SEMILLA)
        cls.filas = []
        for numero in range(N_INSTANCIAS):
            ins = Instancia(azar, numero)
            conexas = ins.particiones_conexas()
            cfg, criterio, suelo, techo, tol, dura = ins.contrato(conexas)
            validas = [(lab, pops) for lab, pops in conexas
                       if min(pops) >= suelo and max(pops) <= techo and (not dura or all(abs(p - ins.objetivo) <= tol for p in pops))]
            mejor = min(((ins.clave(lab, pops, tol), lab, pops) for lab, pops in validas), default=None)
            reglas = Reglas.desde_contrato(cfg, criterio)
            plan, info = resolver(ins.problema(), reglas, ins.natural(), None)
            cls.filas.append({"numero": numero, "ins": ins, "tol": tol, "suelo": suelo, "techo": techo, "validas": len(validas),
                              "mejor": mejor, "plan": plan, "info": info})

    def test_el_exacto_coincide_con_la_busqueda_exhaustiva_en_todas_las_instancias(self):
        fallos = []
        for f in self.filas:
            ins, mejor, plan, info = f["ins"], f["mejor"], f["plan"], f["info"]
            etiqueta = f"#{f['numero']} {ins.modo} n={ins.n} k={ins.k}"
            if mejor is None:
                if plan is not None or info["estado"] != "SIN_SOLUCION" or "motivo" in info:
                    fallos.append((etiqueta, "no hay plan válido y el exacto dijo", info["estado"], info.get("motivo")))
                continue
            if plan is None or info["estado"] != "OPTIMO":
                fallos.append((etiqueta, "hay plan válido y el exacto dijo", info["estado"], info.get("motivo")))
                continue
            lab = etiquetas_de(plan, ins.n)
            pops = tuple(sum(ins.pob[u] for u in range(ins.n) if lab[u] == b) for b in range(ins.k))
            clave_exacto = ins.clave(lab, pops, f["tol"])
            if not (min(pops) >= f["suelo"] and max(pops) <= f["techo"]) or clave_exacto != mejor[0]:
                fallos.append((etiqueta, "clave del exacto", [str(x) for x in clave_exacto], "óptimo", [str(x) for x in mejor[0]]))
        self.assertEqual(fallos, [])

    def test_la_familia_de_instancias_cubre_lo_que_dice(self):
        # Censo de la familia (lo cuenta la búsqueda exhaustiva, no el exacto): hay infactibles, factibles, óptimos que
        # tocan el suelo o el techo, y todos los modos están representados.
        con_plan = [f for f in self.filas if f["mejor"] is not None]
        sin_plan = [f for f in self.filas if f["mejor"] is None]
        tocan = [f for f in con_plan if min(f["mejor"][2]) == f["suelo"] or max(f["mejor"][2]) == f["techo"]]
        self.assertEqual(len(self.filas), N_INSTANCIAS)
        self.assertGreaterEqual(N_INSTANCIAS, 100)
        self.assertEqual({f["ins"].modo for f in self.filas}, set(MODOS))
        self.assertEqual((len(con_plan), len(sin_plan), len(tocan)), CENSO)
        self.assertEqual({f["ins"].k for f in self.filas}, {2, 3})
        self.assertLessEqual(max(f["ins"].n for f in self.filas), 9)

    def test_las_instancias_con_el_limite_desplazado_un_habitante_no_tienen_plan(self):
        # Por construcción (lo confirma la búsqueda exhaustiva): con el suelo un habitante por encima del mejor mínimo posible,
        # o el techo uno por debajo del mejor máximo posible, ningún plan cumple; el exacto debe decir SIN_SOLUCION por sí mismo.
        desplazadas = [f for f in self.filas if f["ins"].desplazado]
        self.assertGreaterEqual(len(desplazadas), 10)
        for f in desplazadas:
            self.assertIsNone(f["mejor"], f["numero"])
            self.assertEqual((f["plan"], f["info"]["estado"], "motivo" in f["info"]), (None, "SIN_SOLUCION", False), f["numero"])


if __name__ == "__main__":
    unittest.main()
