#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: tests T-562 — candidato «pulido» de Deslinde (diseño T-559, D-221)
VERSIÓN: 1.0.0
FECHA: 2026-11-29
ANTERIOR: ninguna (fichero nuevo)
QUÉ PRUEBA: (criterio 4) pulido.py no usa max_time_in_seconds ni lee el reloj; los topes están en la huella;
  (criterio 5) NO_APLICA con su motivo con K = 1, función ≠ D8 y exacto en óptimo demostrado; el pulido mejora una
  semilla mala, se repite, no sube el desvío máximo de la semilla y no empeora nunca.
Sin skip: ortools es dependencia de Deslinde (operacion/requirements-exacto.lock), como en test_t297.
"""
from __future__ import annotations

import ast
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import ddd_motor2  # noqa: E402,F401  (pone motor/paquetes/deslinde/src en el camino)
from ddd_motor2.reglas import Criterio, Problema, Reglas, Unidad  # noqa: E402
from tests.test_t297_deslinde_1_1 import _Natural, contrato  # noqa: E402

PULIDO = ROOT / "motor/paquetes" / "deslinde" / "src" / "deslinde" / "pulido.py"


class _NatD8(_Natural):
    """Lo que usa pulido.py de Natural: pj, ca, largo, clave(plan, "D8") y valido(plan). Clave de juguete con la forma
    D8 (fuera, exceso, partidas, frontera, desvío): aquí solo cuentan las demarcaciones partidas y el desvío."""

    def __init__(self, pj, pob):
        super().__init__(pj, {u: None for u in pj}, {})
        self.pob = pob

    def clave(self, plan, funcion, huella=""):
        grupos: dict = {}
        for u, g in self.pj.items():
            grupos.setdefault(g, set()).add(plan[u])
        partidas = sum(1 for ds in grupos.values() if len(ds) > 1)
        p: dict = {}
        for u, d in plan.items():
            p[d] = p.get(d, 0) + self.pob[u]
        obj = sum(self.pob.values()) / len(p)
        return (0, 0.0, partidas, 0.0, max(abs(v - obj) / obj for v in p.values()), huella)

    def valido(self, plan):
        return True


def rejilla(n=3):
    """2×n: fila de arriba u0..u{n-1} (partido A), fila de abajo (partido B); 100 habitantes cada una."""
    us = tuple(Unidad(f"u{i}", 100, municipio=f"30{i:03d}", provincia="30") for i in range(2 * n))
    ar = [(f"u{i}", f"u{i + 1}") for i in range(n - 1)] + [(f"u{n + i}", f"u{n + i + 1}") for i in range(n - 1)]
    ar += [(f"u{i}", f"u{n + i}") for i in range(n)]
    pj = {f"u{i}": ("A" if i < n else "B") for i in range(2 * n)}
    return Problema(us, tuple(ar)), _NatD8(pj, {u.id: 100 for u in us})


class SinReloj(unittest.TestCase):
    def test_no_usa_reloj_ni_max_time(self):
        texto = PULIDO.read_text(encoding="utf-8")
        self.assertNotIn("max_time_in_seconds", texto)
        arbol = ast.parse(texto)
        importados = {a.name.split(".")[0] for n in ast.walk(arbol) if isinstance(n, (ast.Import, ast.ImportFrom))
                      for a in n.names} | {(n.module or "").split(".")[0] for n in ast.walk(arbol)
                                           if isinstance(n, ast.ImportFrom)}
        self.assertFalse(importados & {"time", "datetime"}, importados)

    def test_topes_en_la_huella(self):
        from deslinde import competicion as C
        from deslinde import pulido
        info = {"version": pulido.VERSION, "aplicable": True, "estado": "OPTIMO_LOCAL", "resueltos": 3,
                "sin_cerrar": 0, "mejoras": 1, "presupuesto": pulido.presupuesto(2)}
        r = C.Resultado("x", [], C.Candidato("c", "c", None, 0), C.Candidato("c", "c", None, 0), "", {}, 0.0,
                        funcion="D8", pulido=info)
        h0 = r.huella()
        r.pulido = {**info, "presupuesto": [999, *info["presupuesto"][1:]]}
        self.assertNotEqual(h0, r.huella())
        r.pulido = {**info, "determinista_s": 12.5, "detalle": [1]}  # lo que no es entero ni literal no entra
        self.assertEqual(h0, r.huella())


class NoAplica(unittest.TestCase):
    def _pulir(self, k=2, funcion="D8", info_exacto=None):
        from deslinde.pulido import pulir
        p, nat = rejilla()
        r = Reglas.desde_contrato(contrato(k), Criterio())
        plan = {u.id: "D1" for u in p.unidades} if k == 1 else {"u0": "1", "u3": "1", "u1": "1", "u2": "2",
                                                                 "u4": "2", "u5": "2"}
        return pulir(p, r, nat, plan, funcion=funcion, info_exacto=info_exacto)

    def test_k1(self):
        plan, info = self._pulir(k=1)
        self.assertIsNone(plan)
        self.assertEqual((info["estado"], info["motivo"]), ("NO_APLICA", "K = 1: no hay pares de distritos"))

    def test_funciones_a_c_d5(self):
        for f in ("A", "C", "D5"):
            plan, info = self._pulir(funcion=f)
            self.assertIsNone(plan)
            self.assertEqual(info["estado"], "NO_APLICA", f)

    def test_exacto_optimo(self):
        plan, info = self._pulir(info_exacto={"estado": "OPTIMO"})
        self.assertIsNone(plan)
        self.assertEqual(info["motivo"], "el exacto demostró el óptimo")


class Mejora(unittest.TestCase):
    def test_mejora_repite_y_no_sube_el_desvio(self):
        from deslinde.pulido import pulir
        from ddd_motor2.reglas import evaluar
        p, nat = rejilla()
        r = Reglas.desde_contrato(contrato(2), Criterio())
        semilla = {"u0": "1", "u3": "1", "u1": "1", "u2": "2", "u4": "2", "u5": "2"}  # columnas: A y B partidos
        res = [pulir(p, r, nat, semilla, info_exacto={"estado": "MEJOR_VALIDO"}) for _ in range(2)]
        (plan, info), (plan2, info2) = res
        self.assertEqual(plan, plan2)
        self.assertEqual({k: info[k] for k in ("estado", "resueltos", "sin_cerrar", "mejoras")},
                         {k: info2[k] for k in ("estado", "resueltos", "sin_cerrar", "mejoras")})
        self.assertEqual(info["estado"], "OPTIMO_LOCAL")
        self.assertEqual(info["mejoras"], 1)
        self.assertTrue(evaluar(p, r, plan).valido)
        self.assertLess(nat.clave(plan, "D8")[:5], nat.clave(semilla, "D8")[:5])
        self.assertLessEqual(nat.clave(plan, "D8")[4], nat.clave(semilla, "D8")[4])
        self.assertEqual(len({plan["u0"], plan["u1"], plan["u2"]}), 1)  # filas: ningún partido partido

    def test_freno_de_desvio(self):
        # Tipo Asturias: la clave D8 mejoraría (0 partidas en vez de 1) subiendo el desvío máximo de 5 a 15 habitantes.
        # Línea u0..u6; partido A = u0..u3, B = u4..u6; población 100, 100, 100, 20, 100, 100, 90 (objetivo 305).
        # Semilla: corte tras u2 (300 | 310, A partido). Única mejora de la clave: corte tras u3 (320 | 290, desvío 15).
        from deslinde.pulido import pulir
        pobs = [100, 100, 100, 20, 100, 100, 90]
        us = tuple(Unidad(f"u{i}", p, municipio=f"30{i:03d}", provincia="30") for i, p in enumerate(pobs))
        p = Problema(us, tuple((f"u{i}", f"u{i + 1}") for i in range(6)))
        nat = _NatD8({f"u{i}": ("A" if i < 4 else "B") for i in range(7)}, {u.id: pb for u, pb in zip(us, pobs)})
        r = Reglas.desde_contrato(contrato(2), Criterio())
        semilla = {f"u{i}": ("1" if i < 3 else "2") for i in range(7)}
        mejor = {f"u{i}": ("1" if i < 4 else "2") for i in range(7)}
        self.assertLess(nat.clave(mejor, "D8")[:5], nat.clave(semilla, "D8")[:5])  # sin freno, ganaría
        self.assertGreater(nat.clave(mejor, "D8")[4], nat.clave(semilla, "D8")[4])  # pero sube el desvío máximo
        plan, info = pulir(p, r, nat, semilla, info_exacto={"estado": "MEJOR_VALIDO"})
        self.assertIsNone(plan, info)
        self.assertEqual(info["mejoras"], 0)


class ModeloFijaParametros(unittest.TestCase):
    """MODELO (lo que entra en la huella) → (HILOS, TIEMPO_DETERMINISTA, SUBPROBLEMAS_POR_DISTRITO, DETERMINISTA_TOTAL).
    Las filas no se borran: son la historia de la huella. Cambiar un parámetro sin subir MODELO hace fallar el test."""
    PARAMETROS = {"1.0.0": (1, 60.0, 30, 1200.0)}

    def test_el_motor_coincide_con_su_fila(self):
        from deslinde import pulido as P
        self.assertEqual(self.PARAMETROS.get(P.MODELO),
                         (P.HILOS, P.TIEMPO_DETERMINISTA, P.SUBPROBLEMAS_POR_DISTRITO, P.DETERMINISTA_TOTAL),
                         "cambió un parámetro del pulido: sube MODELO y añade su fila")

    def test_la_huella_lleva_el_modelo_y_no_la_version_del_fichero(self):
        from deslinde import competicion as C
        from deslinde import pulido as P
        self.assertIs(C.VERSION_PULIDO, P.MODELO)
        _, info = NoAplica()._pulir(k=1)
        self.assertEqual((info["version"], info["version_fichero"]), (P.MODELO, P.VERSION))


    def test_sin_mejora_no_hay_candidato(self):
        from deslinde.pulido import pulir
        p, nat = rejilla()
        r = Reglas.desde_contrato(contrato(2), Criterio())
        plan, info = pulir(p, r, nat, {f"u{i}": ("1" if i < 3 else "2") for i in range(6)},
                           info_exacto={"estado": "MEJOR_VALIDO"})
        self.assertIsNone(plan)
        self.assertEqual((info["estado"], info["mejoras"]), ("OPTIMO_LOCAL", 0))


if __name__ == "__main__":
    unittest.main()
