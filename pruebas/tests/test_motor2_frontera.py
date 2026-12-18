#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fronteras exactas del motor 2 (auditoría 18-12-2026, M-A3-01): una población que cae EXACTAMENTE en el suelo, en el techo
o en la tolerancia, y una unidad por debajo y otra por encima, en el evaluador, la poda, la enumeración, la clave D8 y el
modelo CP-SAT del exacto.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)

Cada caso lleva el valor esperado escrito a mano (aritmética de cabeza sobre poblaciones pequeñas), no recalculado con el
código que se prueba. Los límites son enteros a propósito (objetivo 100, suelo 80, techo 120, tolerancia 10), así que «en el
límite» es una igualdad exacta entre enteros. Un cambio de `>` por `>=` (o de `<` por `<=`), un +1 en el modelo o un tope del
8 % distinto hacen fallar al menos un caso. Solo los casos del modelo CP-SAT necesitan OR-Tools; el resto corre con el entorno base.
"""
from __future__ import annotations

import importlib.util
import itertools
import sys
import unittest
from fractions import Fraction
from functools import cmp_to_key
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ddd_motor2.competicion import Candidato  # noqa: E402
from ddd_motor2.naturalidad_clave import TOPES, Natural, clave  # noqa: E402
from ddd_motor2.reglas import Criterio, Problema, Reglas, Unidad, enumerar, evaluar, podar  # noqa: E402

TIENE_ORTOOLS = importlib.util.find_spec("ortools") is not None


def contrato(k=2, suelo="0.80", techo="1.20", tol="0.10"):
    return {"validation": {"expected_districts": k, "population_floor_ratio": suelo, "population_cap_ratio": techo,
                           "target_tolerance_ratio": tol, "require_single_province_per_district": True,
                           "require_municipality_discipline": False, "province_districts": {}}}


def cadena(*poblaciones):
    """u0 - u1 - u2 - ...: una unidad por población, en fila, todas de la provincia 30."""
    us = tuple(Unidad(f"u{i}", p, municipio=f"30{i:03d}", provincia="30") for i, p in enumerate(poblaciones))
    return Problema(us, tuple((f"u{i}", f"u{i + 1}") for i in range(len(poblaciones) - 1)))


def corte(n, tras):
    """Plan de n unidades en fila partido tras la unidad `tras` (u0..u_tras en «A», el resto en «B»)."""
    return {f"u{i}": ("A" if i <= tras else "B") for i in range(n)}


def codigos(problema, reglas, plan):
    return sorted(v.regla for v in evaluar(problema, reglas, plan).violaciones)


class SueloYTechoDelEvaluador(unittest.TestCase):
    """Objetivo 100 (200 habitantes, K=2), suelo 80 y techo 120. Fila 79-1-1-119: los tres cortes dan 79/121, 80/120 y 81/119."""

    def setUp(self):
        self.p = cadena(79, 1, 1, 119)
        self.r = Reglas.desde_contrato(contrato(), Criterio())
        self.assertEqual(self.r.limites(200), (100, 80, 120, 10))  # los límites enteros que dan sentido a «exacto»

    def test_un_habitante_por_debajo_del_suelo_y_por_encima_del_techo(self):
        # 79 < 80 y 121 > 120: una violación de cada
        self.assertEqual(codigos(self.p, self.r, corte(4, 0)), ["R-POB-SUELO", "R-POB-TECHO"])

    def test_exactamente_en_el_suelo_y_en_el_techo_es_valido(self):
        # 80 no es menor que 80 y 120 no es mayor que 120
        self.assertEqual(codigos(self.p, self.r, corte(4, 1)), [])
        self.assertTrue(evaluar(self.p, self.r, corte(4, 1)).valido)

    def test_un_habitante_dentro_del_rango_es_valido(self):
        self.assertEqual(codigos(self.p, self.r, corte(4, 2)), [])  # 81/119

    def test_el_suelo_y_el_techo_se_distinguen_entre_si(self):
        # techo 120 con suelo holgado (50): solo 121 sobra; suelo 80 con techo holgado (150): solo 79 falta
        solo_techo = Reglas.desde_contrato(contrato(suelo="0.50"), Criterio())
        solo_suelo = Reglas.desde_contrato(contrato(techo="1.50"), Criterio())
        self.assertEqual(codigos(self.p, solo_techo, corte(4, 0)), ["R-POB-TECHO"])
        self.assertEqual(codigos(self.p, solo_suelo, corte(4, 0)), ["R-POB-SUELO"])
        self.assertEqual(codigos(self.p, solo_techo, corte(4, 1)), [])
        self.assertEqual(codigos(self.p, solo_suelo, corte(4, 1)), [])


class ToleranciaDelEvaluador(unittest.TestCase):
    """Tolerancia 10 sobre objetivo 100: |p − 100| > 10 queda fuera; 90 y 110 están EN el límite y dentro. Fila 89-1-1-109."""

    def setUp(self):
        self.p = cadena(89, 1, 1, 109)
        self.r_dura = Reglas.desde_contrato(contrato(suelo="0.50", techo="1.50"), Criterio(tolerancia="dura"))
        self.r_metrica = Reglas.desde_contrato(contrato(suelo="0.50", techo="1.50"), Criterio())

    def test_tolerancia_dura_un_habitante_fuera_da_r_tol_en_los_dos_distritos(self):
        self.assertEqual(codigos(self.p, self.r_dura, corte(4, 0)), ["R-TOL", "R-TOL"])  # 89/111: desvíos 11 y 11

    def test_tolerancia_dura_exactamente_en_el_limite_es_valida(self):
        self.assertEqual(codigos(self.p, self.r_dura, corte(4, 1)), [])  # 90/110: desvíos 10 y 10
        self.assertEqual(codigos(self.p, self.r_dura, corte(4, 2)), [])  # 91/109

    def test_con_tolerancia_metrica_nunca_hay_r_tol(self):
        self.assertEqual(codigos(self.p, self.r_metrica, corte(4, 0)), [])

    def test_metrica_fuera_tolerancia_cuenta_solo_lo_que_pasa_del_limite(self):
        def fuera(tras):
            return evaluar(self.p, self.r_metrica, corte(4, tras)).metricas["fuera_tolerancia"]
        self.assertEqual(fuera(0), ["A", "B"])  # 89/111
        self.assertEqual(fuera(1), [])           # 90/110: en el límite
        self.assertEqual(fuera(2), [])           # 91/109


class PodaEnElLimite(unittest.TestCase):
    """La poda es monótona: solo corta lo que ninguna extensión puede arreglar. Un distrito parcial EN el techo (o en
    objetivo + tolerancia con tolerancia dura) todavía puede ser válido; con un habitante más, ya no."""

    def test_techo_exacto_no_se_poda_y_techo_mas_uno_si(self):
        p, r = cadena(79, 1, 1, 119), Reglas.desde_contrato(contrato(), Criterio())
        self.assertEqual(podar(p, r, {"u2": "D1", "u3": "D1"}), [])  # 1 + 119 = 120 = techo
        self.assertEqual([(v.regla, v.ambito) for v in podar(p, r, {"u1": "D1", "u2": "D1", "u3": "D1"})],
                         [("R-POB-TECHO", "D1")])  # 121 > 120

    def test_objetivo_mas_tolerancia_exacto_no_se_poda_con_tolerancia_dura(self):
        p = cadena(89, 1, 1, 109)
        r = Reglas.desde_contrato(contrato(suelo="0.50", techo="1.50"), Criterio(tolerancia="dura"))
        self.assertEqual(podar(p, r, {"u2": "D1", "u3": "D1"}), [])  # 110 = 100 + 10
        self.assertEqual([(v.regla, v.ambito) for v in podar(p, r, {"u1": "D1", "u2": "D1", "u3": "D1"})],
                         [("R-TOL", "D1")])  # 111

    def test_la_enumeracion_cuenta_los_planes_que_tocan_el_techo(self):
        # 79-1-1-119, suelo 80, techo 120: de los tres cortes de la fila solo valen 80/120 y 81/119 (79/121 no)
        res = enumerar(cadena(79, 1, 1, 119), Reglas.desde_contrato(contrato(), Criterio()))
        self.assertTrue(res["completo"])
        self.assertEqual(res["validos"], 2)

    def test_la_enumeracion_cuenta_los_planes_que_tocan_la_tolerancia_dura(self):
        # 89-1-1-109 con tolerancia dura 10: valen 90/110 y 91/109, no 89/111
        r = Reglas.desde_contrato(contrato(suelo="0.50", techo="1.50"), Criterio(tolerancia="dura"))
        res = enumerar(cadena(89, 1, 1, 109), r)
        self.assertTrue(res["completo"])
        self.assertEqual(res["validos"], 2)


class ClaveD8EnElLimite(unittest.TestCase):
    """clave(funcion, [(población, objetivo)], tol_ratio, huella, natural): el primer término cuenta `rel > tol`, nunca `>=`,
    y el segundo es el exceso del peor distrito DENTRO de tolerancia sobre el tope (8 % en D8, 5 % en D5)."""

    TOL = Fraction(1, 10)

    def clave(self, funcion, pobs, objetivo=100, **kw):
        return clave(funcion, [(p, Fraction(objetivo)) for p in pobs], self.TOL, "h", lambda: (0, 0.0), **kw)

    def test_fuera_de_tolerancia_es_estricto(self):
        self.assertEqual(self.clave("D8", [89, 111])[0], 2)  # desvío 11 % > 10 %
        self.assertEqual(self.clave("D8", [90, 110])[0], 0)  # 10 % no es mayor que 10 %
        self.assertEqual(self.clave("D8", [91, 109])[0], 0)
        self.assertEqual(self.clave("D8", [90, 111])[0], 1)  # uno en el límite y otro por encima
        self.assertEqual(self.clave("A", [90, 110])[0], 0)
        self.assertEqual(self.clave("A", [89, 111])[0], 2)
        self.assertEqual(self.clave("C", [89, 111])[0], 2)

    def test_el_exceso_solo_mira_los_distritos_dentro_de_tolerancia(self):
        # nada dentro (89/111) → exceso 0; 90/110 dentro con desvío 10 % → 10 % − 8 % = 2 %; 91/109 → 1 %
        self.assertEqual(self.clave("D8", [89, 111])[1], 0.0)
        self.assertAlmostEqual(self.clave("D8", [90, 110])[1], 0.02, places=12)
        self.assertAlmostEqual(self.clave("D8", [91, 109])[1], 0.01, places=12)
        self.assertAlmostEqual(self.clave("D8", [89, 109])[1], 0.01, places=12)  # el de 89 está fuera: solo cuenta 109

    def test_el_tope_del_8_por_ciento_es_exacto(self):
        # objetivo 1000: 1080 es el 8,0 % (sin exceso) y 1081 el 8,1 % (exceso 0,1 %)
        self.assertEqual(self.clave("D8", [1080, 920], 1000)[1], 0.0)
        self.assertAlmostEqual(self.clave("D8", [1081, 919], 1000)[1], 0.001, places=12)
        self.assertAlmostEqual(self.clave("D8", [1090, 910], 1000)[1], 0.01, places=12)  # y con el 9 % se ve el 8, no el 9
        self.assertEqual(TOPES, {"D5": 0.05, "D8": 0.08})

    def test_el_tope_del_5_por_ciento_es_exacto(self):
        self.assertEqual(self.clave("D5", [1050, 950], 1000)[1], 0.0)
        self.assertAlmostEqual(self.clave("D5", [1051, 949], 1000)[1], 0.001, places=12)

    def test_el_primer_termino_puede_venir_impuesto_por_quien_llama(self):
        self.assertEqual(self.clave("D8", [89, 111], fuera=0)[0], 0)
        self.assertEqual(self.clave("D8", [90, 110], fuera=5)[0], 5)

    def test_funcion_desconocida_se_rechaza(self):
        with self.assertRaises(ValueError):
            self.clave("D9", [100, 100])


class NaturalEnElLimite(unittest.TestCase):
    """Natural.fuera_regional y Natural.clave: el recuento del contrato mide contra el objetivo REGIONAL (D-68)."""

    def natural(self, pobs, objetivo=100, tol=10):
        n = Natural()
        n.pob_u = {f"u{i}": p for i, p in enumerate(pobs)}
        n.objetivo, n.tol = Fraction(objetivo), Fraction(tol)
        n.pj = n.ca = n.area = {u: None for u in n.pob_u}
        n.largo = {}
        return n

    @staticmethod
    def un_distrito_por_unidad(n):
        return {u: f"D{i}" for i, u in enumerate(n.pob_u)}

    def test_fuera_regional_es_estricto(self):
        for pobs, esperado in (([89, 111], 2), ([90, 110], 0), ([91, 109], 0), ([90, 111], 1)):
            n = self.natural(pobs)
            self.assertEqual(n.fuera_regional(self.un_distrito_por_unidad(n)), esperado, pobs)

    def test_la_clave_de_natural_en_el_limite(self):
        n = self.natural([90, 110])
        k = n.clave(self.un_distrito_por_unidad(n), "D8", "h")
        self.assertEqual((k[0], k[2], k[3], k[4], k[5]), (0, 0, 0.0, Fraction(1, 10), "h"))
        self.assertAlmostEqual(k[1], 0.02, places=12)

    def test_el_primer_termino_del_contrato_usa_el_objetivo_regional(self):
        # dos circunscripciones: la X tiene objetivo propio 120 y un distrito de 111. Contra el suyo (120) está al 7,5 %
        # (dentro); contra el regional (100, tolerancia 10) se pasa en 1 habitante. Con fuera_contrato manda el regional.
        n = self.natural([111, 100])
        n.obj_circ = {"X": Fraction(120), "Y": Fraction(100)}
        n.circ_u = {"u0": "X", "u1": "Y"}
        plan = self.un_distrito_por_unidad(n)
        self.assertEqual(n.clave(plan, "D8", "h")[0], 0)
        n.fuera_contrato = True
        self.assertEqual(n.clave(plan, "D8", "h")[0], 1)


def _cand(orden, duras=0, fuera=0, exceso=0.0, partidas=0, km=0.0, desvio=Fraction(1, 20), huella="m", estado="VALIDO"):
    """Candidato con clave natural (fuera, exceso, partidas, km, desvío, huella), como los de la competición D8."""
    return Candidato(id=f"c{orden}", generador="g", semilla=None, orden=orden, estado=estado, duras=duras,
                     natural=(fuera, exceso, partidas, km, desvio, huella))


class ClaveD8OrdenTotal(unittest.TestCase):
    """Propiedades de `Candidato.clave()` con la clave natural: es un orden total (no hay dos candidatos distintos que
    comparen igual), lexicográfico en el orden documentado y el mínimo no depende del orden de la lista."""

    # ORDEN_NATURAL de deslinde.competicion: evaluable, duras, fuera, exceso, partidas, km, desvío, huella, orden
    DOMINIOS = (("duras", (0, 1)), ("fuera", (0, 1)), ("exceso", (0.0, 0.01)), ("partidas", (0, 1)),
                ("km", (0.0, 1.5)), ("desvio", (Fraction(1, 20), Fraction(1, 10))), ("huella", ("a", "b")))

    def todos(self):
        cands = []
        for orden, valores in enumerate(itertools.product(*(v for _, v in self.DOMINIOS))):
            cands.append(_cand(orden, **{n: v for (n, _), v in zip(self.DOMINIOS, valores)}))
        return cands

    @staticmethod
    def referencia(a, b):
        """Comparador escrito aparte, campo a campo, en el orden documentado; el último desempate es `orden`."""
        for x, y in zip(_campos(a), _campos(b)):
            if x != y:
                return -1 if x < y else 1
        return 0

    def test_nunca_hay_dos_candidatos_con_la_misma_clave(self):
        cands = self.todos()
        self.assertEqual(len(cands), 128)
        self.assertEqual(len({c.clave() for c in cands}), 128)

    def test_el_orden_es_el_lexicografico_documentado(self):
        cands = self.todos()
        esperado = sorted(cands, key=cmp_to_key(self.referencia))
        self.assertEqual([c.orden for c in sorted(cands, key=Candidato.clave)], [c.orden for c in esperado])

    def test_cada_termino_manda_sobre_todos_los_siguientes(self):
        # para cada par de términos i < j: ganar en i y perder en j gana a perder en i y ganar en j (resto igual)
        nombres = [n for n, _ in self.DOMINIOS]
        mejor = {"duras": 0, "fuera": 0, "exceso": 0.0, "partidas": 0, "km": 0.0, "desvio": Fraction(1, 20), "huella": "a"}
        peor = {"duras": 1, "fuera": 1, "exceso": 0.01, "partidas": 1, "km": 1.5, "desvio": Fraction(1, 10), "huella": "b"}
        for i, j in itertools.combinations(range(len(nombres)), 2):
            ni, nj = nombres[i], nombres[j]
            gana_antes = _cand(9, **{**mejor, nj: peor[nj]})
            gana_despues = _cand(0, **{**mejor, ni: peor[ni]})  # orden menor, para que el orden no decida
            self.assertLess(gana_antes.clave(), gana_despues.clave(), (ni, nj))

    def test_con_todo_igual_manda_la_huella_del_plan_y_luego_el_orden(self):
        a, b = _cand(7, huella="a"), _cand(3, huella="b")
        self.assertLess(a.clave(), b.clave())  # la huella (sha256 del plan) va antes que el orden: «a» gana aunque su orden sea 7
        c, d = _cand(3, huella="a"), _cand(7, huella="a")
        self.assertLess(c.clave(), d.clave())  # misma huella (el mismo plan de dos generadores): gana el de menor orden

    def test_el_minimo_no_depende_del_orden_de_la_lista(self):
        cands = [_cand(0, huella="b"), _cand(1, huella="a"), _cand(2, huella="a"), _cand(3, km=0.5),
                 _cand(4, desvio=Fraction(1, 10)), _cand(5, partidas=1)]
        ganadores = {min(p, key=Candidato.clave).id for p in itertools.permutations(cands)}
        self.assertEqual(ganadores, {"c1"})  # igual que el 2 en todo salvo el orden (1 < 2)

    def test_los_no_evaluables_van_siempre_detras_y_se_ordenan_por_orden(self):
        malo = _cand(0, estado="FALLO_GENERADOR")
        peor_evaluable = _cand(9, duras=99, fuera=99, exceso=9.0, partidas=99, km=99.0, desvio=Fraction(9), huella="z")
        self.assertFalse(malo.evaluable)
        self.assertEqual(malo.clave()[0], 1)
        self.assertLess(peor_evaluable.clave(), malo.clave())
        self.assertLess(_cand(1, estado="ERROR_DATOS").clave(), _cand(2, estado="ERROR_CONTRATO").clave())
        self.assertEqual(min([_cand(2, estado="ERROR_DATOS"), peor_evaluable, _cand(1, estado="ERROR_DATOS")],
                             key=Candidato.clave).id, "c9")


def _campos(c):
    """(evaluable, duras, fuera, exceso, partidas, km, desvío, huella, orden): el ORDEN_NATURAL escrito a mano."""
    return (0 if c.evaluable else 1, c.duras, *c.natural, c.orden)


class _Nat:
    """Lo que usa exacto.py de naturalidad_clave.Natural: partidos judiciales, comarcas y frontera en metros."""

    def __init__(self, n, pj=None, ca=None, largo=None):
        self.pj = pj or {f"u{i}": None for i in range(n)}
        self.ca = ca or {f"u{i}": None for i in range(n)}
        self.largo = largo or {}


@unittest.skipUnless(TIENE_ORTOOLS, "sin ortools (entorno mínimo)")
class ModeloCpSatEnElLimite(unittest.TestCase):
    """El modelo del exacto con DOS unidades (un plan posible) pega el límite: si el plan cae exactamente en el suelo, en
    el techo o en objetivo ± tolerancia (dura) hay solución y es ese plan; con un habitante más allá, el modelo es
    INFACTIBLE ya en la primera etapa (no basta con que el núcleo rechace después el plan que el modelo dio por bueno)."""

    INFACTIBLE = [["fuera", "INFEASIBLE", None, None]]

    def resolver(self, pobs, **ratios):
        from deslinde.exacto import resolver
        criterio = ratios.pop("criterio", Criterio())
        p = cadena(*pobs)
        r = Reglas.desde_contrato(contrato(k=len(pobs), **ratios), criterio)  # un distrito por unidad
        plan, info = resolver(p, r, _Nat(len(pobs)), None)
        return p, r, plan, info

    def assertSolucion(self, pobs, **ratios):
        p, r, plan, info = self.resolver(pobs, **ratios)
        self.assertEqual(info["estado"], "OPTIMO", info)
        self.assertEqual(sorted(sum(pobs[i] for i in range(len(pobs)) if plan[f"u{i}"] == d) for d in set(plan.values())),
                         sorted(pobs))
        self.assertTrue(evaluar(p, r, plan).valido)

    def assertInfactible(self, pobs, **ratios):
        _, _, plan, info = self.resolver(pobs, **ratios)
        self.assertIsNone(plan)
        self.assertEqual(info["estado"], "SIN_SOLUCION")
        self.assertEqual(info["etapas"], self.INFACTIBLE)
        self.assertNotIn("motivo", info)  # el modelo dijo «no» por sí mismo: no hizo falta que el núcleo rechazase el plan

    def test_techo_exacto_tiene_solucion_y_techo_mas_uno_no(self):
        self.assertSolucion([80, 120], suelo="0.50", tol="0.25")      # 120 = techo
        self.assertInfactible([79, 121], suelo="0.50", tol="0.25")    # 121 = techo + 1 (el suelo 50 no interviene)

    def test_suelo_exacto_tiene_solucion_y_suelo_menos_uno_no(self):
        self.assertSolucion([80, 120], techo="1.50", tol="0.25")      # 80 = suelo
        self.assertInfactible([79, 121], techo="1.50", tol="0.25")    # 79 = suelo − 1 (el techo 150 no interviene)

    def test_tolerancia_dura_exacta_tiene_solucion_y_un_habitante_mas_no(self):
        dura = dict(suelo="0.50", techo="1.50", criterio=Criterio(tolerancia="dura"))
        self.assertSolucion([90, 110], **dura)      # 110 = 100 + 10
        self.assertInfactible([89, 111], **dura)    # 111 = 100 + 10 + 1
        self.assertInfactible([111, 89], **dura)

    def test_tolerancia_dura_cada_lado_por_separado(self):
        # tres distritos (objetivo 100, tolerancia 10): con K=2 pasarse por un lado obliga a quedarse corto por el otro; con
        # K=3 un solo distrito se sale. 110 y 90 están en el límite; 111 y 89, un habitante fuera.
        dura = dict(suelo="0.50", techo="1.50", criterio=Criterio(tolerancia="dura"))
        self.assertSolucion([110, 95, 95], **dura)
        self.assertSolucion([90, 105, 105], **dura)
        self.assertInfactible([111, 95, 94], **dura)
        self.assertInfactible([89, 105, 106], **dura)

    def test_con_tolerancia_metrica_el_mismo_plan_si_es_solucion(self):
        # sin tolerancia dura, 89/111 solo cuenta como «fuera de tolerancia»: el modelo no lo prohíbe
        _, _, plan, info = self.resolver([89, 111], suelo="0.50", techo="1.50")
        self.assertIsNotNone(plan)
        self.assertEqual(info["etapas"][0][:3], ["fuera", "OPTIMAL", 2])

    def test_el_tope_del_8_por_ciento_del_modelo_es_el_de_la_clave(self):
        # 92/108 (8 % exacto, sin exceso) y 91/109 (9 %): el término «exceso_8» vale 25·|p − objetivo| con base 2·objetivo
        base = dict(suelo="0.50", techo="1.50", tol="0.20")
        _, _, _, info = self.resolver([92, 108], **base)
        self.assertEqual([e[:3] for e in info["etapas"][:2]], [["fuera", "OPTIMAL", 0], ["exceso_8", "OPTIMAL", 200]])
        _, _, _, info = self.resolver([91, 109], **base)
        self.assertEqual([e[:3] for e in info["etapas"][:2]], [["fuera", "OPTIMAL", 0], ["exceso_8", "OPTIMAL", 225]])

    def test_la_tolerancia_de_la_etapa_fuera_es_estricta(self):
        # tolerancia 10: 90/110 no está fuera de ninguna; 89/111 sí (2 distritos)
        base = dict(suelo="0.50", techo="1.50")
        self.assertEqual(self.resolver([90, 110], **base)[3]["etapas"][0][:3], ["fuera", "OPTIMAL", 0])
        self.assertEqual(self.resolver([89, 111], **base)[3]["etapas"][0][:3], ["fuera", "OPTIMAL", 2])


if __name__ == "__main__":
    unittest.main()
