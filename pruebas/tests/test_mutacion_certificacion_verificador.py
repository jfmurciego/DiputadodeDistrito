#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
TEST: mutación de la certificación (complemento de `test_mutacion_certificacion`) — bordes exactos, distrito vacío, techo puro y código del verificador independiente
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Bordes de suelo y techo, planes que faltaban y mutantes del verificador independiente
FECHA: 2026-12-18
ESTADO: vigente
CAMBIOS: fichero nuevo (auditoría 18-12, M-A4CERT-03).
MOTIVO: `test_mutacion_certificacion` (diez planes mutados y doce mutantes del validador) y `test_validar_ejecucion_cobertura_mutacion`
  (un mutante por punto de fallo) dejaban cuatro huecos de los que pedía M-A4CERT-03: (1) ningún plan con un distrito vacío ni con
  un distrito sobre el techo SIN otra falta a la vez (la prueba del techo usaba «K-1»); (2) el verificador independiente
  (`verificar_independiente_m03_m06.py`, la segunda opinión) no tenía ningún mutante de su propio código: medido el 18-12, a 5 de 21
  mutantes (techo desactivado o exclusivo, suelo exclusivo, todo distrito exento de techo, distritos por provincia) ninguna prueba los
  notaba; (3) nadie fijaba que validador y verificador coinciden en los bordes (suelo = población = techo se acepta; una unidad más
  allá se rechaza); los bordes del validador ya los fijaba `test_validadores_equivalentes`, los del verificador no; (4) los mutantes
  del validador solo existían por sustitución de texto, que se rompe con cualquier reformateo (H-A4CERT-15): aquí tres se expresan
  con `unittest.mock` sobre funciones públicas.
ANTERIOR: ninguna (fichero nuevo)
CRITERIOS: (1) los bordes exactos (suelo = población = techo) los aceptan el validador y el verificador, y una unidad más allá
  (suelo 1.001, techo 999) los rechazan; (2) el distrito vacío y el techo puro los rechaza el validador por su razón, y el techo
  puro también el verificador; (3) cada mutante del verificador (una comprobación desactivada, relajada o movida un borde) hace
  que la copia mutada YA NO dé la marca que da el verificador real para un plan (o dé la que el real no da); (4) registro
  a prueba de omisión: se leen con `ast` TODAS las escrituras en `technical_failures` y `verification_errors` y las decisiones que puede
  dar; cada nombre literal tiene su mutante y cualquier forma de escribir que el extractor no entiende (`+= ["x"]`, `.extend`,
  `.append(f"…")`, `.append(variable)`, un alias, un índice, pasarla a una función, `lista = lista + …`) hace fallar el módulo. No
  vigila otras salidas del informe que esas dos listas y `decision`. Sin datos reales, sin red, sin reloj. No cambia ningún criterio: solo se prueba lo que validador y verificador ya hacen.
  Los planes y las mutaciones salen de `test_mutacion_certificacion` (se importan, no se copian). Límite conocido (no es un
  criterio de este módulo): el verificador no lee el resumen M06, así que un distrito vacío en el resumen solo lo para el validador.
"""
from __future__ import annotations

import ast
import csv
import json
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import pandas as pd

import _territorio_validacion as T
import test_mutacion_certificacion as P
from herramientas import validar_ejecucion as V
from herramientas import verificar_independiente_m03_m06 as VI

RUTA_VERIFICADOR = T.ROOT / "motor/herramientas/verificar_independiente_m03_m06.py"
RUTA_VALIDADOR = T.ROOT / "motor/herramientas/validar_ejecucion.py"
S6 = "modulo_06_consolidar_distritos"


# ---------------------------------------------------------------- planes de este módulo (sobre `T.filas_base()`)
def _techo_puro(f):
    """Con techo 1,3 (1.300): el distrito 1 recibe una sección de cada vecino y pasa a 1.320; los vecinos quedan en 830 y 850 (> suelo 800)."""
    T.seccion(f, 2, 1)["district_id"] = 1
    T.seccion(f, 2, 4)["district_id"] = 1


# nombre: (mutación del plan o None, claves de `validation` del contrato, cambios en la configuración del verificador)
CASOS = {
    "BORDE_SUELO_EXACTO": (None, {"population_floor_ratio": 1.0}, {"floor_ratio": 1.0}),
    "BORDE_SUELO_MAS_UNO": (None, {"population_floor_ratio": 1.001}, {"floor_ratio": 1.001}),
    "BORDE_TECHO_EXACTO": (None, {"population_cap_ratio": 1.0}, {"cap_ratio": 1.0}),
    "BORDE_TECHO_MENOS_UNO": (None, {"population_cap_ratio": 0.999}, {"cap_ratio": 0.999}),
    "TECHO_PURO": (_techo_puro, {"population_cap_ratio": 1.3}, {"cap_ratio": 1.3}),
    "TECHO_PURO_CONTROL": (_techo_puro, {}, {}),  # el mismo plan con el techo 1,75 del contrato: es válido
    # contrato del verificador que el plan no cumple (el validador tiene sus equivalentes: S11, S18 y el nº de secciones del contrato)
    "PROVINCIAS_DEL_CONTRATO": (None, {}, {"expected_province_districts": {"01": 4, "02": 2}}),
    "SECCIONES_DEL_CONTRATO": (None, {}, {"expected_sections": 35}),
    "M2A_CON_EXENCION_DE_SUELO": (P._m2a, {}, {"floor_exempt_partitions": ["01"]}),
    "M2B_FUERA_DE_TOLERANCIA": (P._m2b, {}, {}),
}


def _filas(nombre):
    """(filas del plan, claves de `validation`, cambios del verificador) de un caso de este módulo o de la tabla de `test_mutacion_certificacion`."""
    f = T.filas_base()
    if nombre in P.MUTANTES:
        P.MUTANTES[nombre][0](f)
        return f, {}, {}
    mutar, contrato, cambios = CASOS[nombre]
    if mutar:
        mutar(f)
    return f, contrato, cambios


def _escenario_distrito_vacio(td):
    """Plan válido y un séptimo distrito SIN secciones en el resumen M06 (población 0): M06 no lo puede producir, el resumen sí se puede alterar."""
    esc = T.Escenario(Path(td), T.filas_base())
    ruta = Path(esc.cfg["modulos"][S6]["out_summary_csv"])
    pd.concat([pd.read_csv(ruta), pd.DataFrame([{"district_id": 6, "district_pop": 0}])], ignore_index=True).to_csv(ruta, index=False)
    return esc


def _escenario_seccion_de_mas(td):
    """Plan válido con 36 secciones frente a un grafo M03 de 35 nodos (la sección del plan que el grafo no conoce): (escenario, id de la sección)."""
    filas = T.filas_base()
    intrusa = T.seccion(filas, 5, 3)["CUSEC_KEY"]
    grafo = T.grafo_de(filas)
    grafo["nodes"] = [n for n in grafo["nodes"] if n["id"] != intrusa]
    grafo["edges"] = [e for e in grafo["edges"] if intrusa not in (e["u"], e["v"])]
    return T.Escenario(Path(td), filas, grafo=grafo), intrusa


def _escenario(td, nombre):
    if nombre == "M8_distrito_vacio":
        return _escenario_distrito_vacio(td)
    f, contrato, _ = _filas(nombre)
    return T.Escenario(Path(td), f, validation=contrato)


def _spec(**cambios):
    """Configuración del verificador igual que `Escenario.verificar_independiente`, con cambios (suelo/techo/contrato)."""
    spec = {"territory_id": "sintetico", "graph": "grafo.json", "composition": "composicion.csv", "population_field": "POP_2025",
            "expected_k": T.K, "expected_population": T.K * T.POBLACION_DISTRITO, "floor_ratio": 0.8, "cap_ratio": 1.75,
            "tolerance_ratio": 0.12, "atomicity_ratio": 1.75, "expected_decision": "PASS"}
    spec.update(cambios)
    return spec


def _verificar(modulo, nombre):
    """El verificador (el real o una copia mutada) sobre la composición y el grafo de un caso; sin M06 ni geopandas."""
    filas, _, cambios = _filas(nombre)
    with tempfile.TemporaryDirectory() as td:
        raiz = Path(td)
        (raiz / "grafo.json").write_text(json.dumps(T.grafo_de(T.filas_base())), encoding="utf-8")
        with (raiz / "composicion.csv").open("w", encoding="utf-8", newline="") as h:
            w = csv.DictWriter(h, fieldnames=T.CAMPOS)
            w.writeheader()
            w.writerows({k: f[k] for k in T.CAMPOS} for f in filas)
        return modulo.verify(raiz, _spec(**cambios))


def _marcas(resultado: dict) -> set:
    """Lo observable del verificador: fallos técnicos, decisión y errores de verificación (cada uno con su prefijo)."""
    return set(resultado["technical_failures"]) | {f"decision={resultado['decision']}"} | {f"error={e}" for e in resultado["verification_errors"]}


def _mutado(ruta: Path, parche: tuple[str, str]):
    """Copia en memoria del módulo con UNA sustitución de texto; falla si el patrón ya no aparece exactamente una vez."""
    antiguo, nuevo = parche
    fuente = ruta.read_text(encoding="utf-8")
    if fuente.count(antiguo) != 1:
        raise AssertionError(f"la mutación ya no aplica ({fuente.count(antiguo)} apariciones): {antiguo!r}")
    mod = types.ModuleType("modulo_mutado")
    mod.__file__ = str(ruta)
    exec(compile(fuente.replace(antiguo, nuevo), str(ruta), "exec"), mod.__dict__)
    return mod


def _texto(informe) -> str:
    return "\n".join((informe or {}).get("failures") or [])


# ---------------------------------------------------------------- bordes, distrito vacío, techo puro y sección de más
class PlanesQueFaltaban(unittest.TestCase):
    def test_suelo_y_techo_son_inclusivos_y_una_unidad_mas_alla_se_rechaza(self):
        # distritos de exactamente 1.000 hab.: con suelo (o techo) 1,0 están en el borde; con suelo 1.001 (techo 0,999) una unidad fuera
        casos = {"BORDE_SUELO_EXACTO": (0, [], "population_floor", 1000.0), "BORDE_TECHO_EXACTO": (0, [], "population_cap", 1000.0),
                 "BORDE_SUELO_MAS_UNO": (3, ["distritos bajo límite poblacional=6"], "population_floor", 1001.0),
                 "BORDE_TECHO_MENOS_UNO": (3, ["distritos sobre límite poblacional=6"], "population_cap", 999.0)}
        for nombre, (rc_esperado, fallos, clave, limite) in casos.items():
            with self.subTest(nombre), tempfile.TemporaryDirectory() as td:
                esc = _escenario(td, nombre)
                rc, informe, salida = esc.validar()
                self.assertEqual((rc, informe["failures"]), (rc_esperado, fallos), salida)
                self.assertAlmostEqual(informe[clave], limite, places=6)
                tecnico = _verificar(VI, nombre)
                if rc_esperado == 0:
                    self.assertEqual((tecnico["decision"], tecnico["technical_failures"]), ("PASS", []))
                else:
                    self.assertEqual(tecnico["technical_failures"], ["hard_population_violations"])
                    self.assertEqual(tecnico["hard_population_violations"], [0, 1, 2, 3, 4, 5])

    def test_techo_puro_un_distrito_sobre_el_techo_sin_otra_falta(self):
        with tempfile.TemporaryDirectory() as td:
            rc, informe, salida = _escenario(td, "TECHO_PURO").validar()
            self.assertEqual(rc, 3, salida)
            self.assertEqual(informe["failures"], ["distritos sobre límite poblacional=1"])  # ninguna otra: ni suelo, ni K, ni contigüidad
            self.assertEqual([(d["district_id"], d["district_pop"]) for d in informe["above_cap"]], [(1, 1320)])
            self.assertEqual(informe["below_floor"], [])
        tecnico = _verificar(VI, "TECHO_PURO")
        self.assertEqual((tecnico["decision"], tecnico["technical_failures"]), ("BLOCKED_INDEPENDENT_VALIDATION", ["hard_population_violations"]))
        self.assertEqual(tecnico["hard_population_violations"], [1])

    def test_techo_puro_control_el_mismo_plan_con_el_techo_del_contrato_es_valido(self):
        with tempfile.TemporaryDirectory() as td:
            rc, informe, salida = _escenario(td, "TECHO_PURO_CONTROL").validar()
            self.assertEqual((rc, informe["failures"]), (0, []), salida)
        # (tolerancia: 1.320 está fuera del 12 %; el verificador lo mide y lo dice, el validador no la usa como puerta)
        self.assertEqual(_verificar(VI, "TECHO_PURO_CONTROL")["technical_failures"], [])

    def test_distrito_vacio_en_el_resumen_m06_lo_rechaza_el_validador(self):
        with tempfile.TemporaryDirectory() as td:
            rc, informe, salida = _escenario_distrito_vacio(td).validar()
            self.assertEqual(rc, 3, salida)
            self.assertEqual(informe["failures"], ["distritos bajo límite poblacional=1"])  # solo ese: K, población y secciones no cambian
            self.assertEqual([(d["district_id"], d["district_pop"]) for d in informe["below_floor"]], [(6, 0)])

    def test_seccion_de_mas_en_el_plan_ausente_del_grafo_no_la_acepta_ninguno(self):
        with tempfile.TemporaryDirectory() as td:
            esc, intrusa = _escenario_seccion_de_mas(td)
            self.assertEqual(esc.m06_rc, 0, esc.m06_salida)
            rc, informe, salida = esc.validar()
            self.assertEqual(rc, 3, salida)
            self.assertIn(f"secciones del plan ausentes del grafo=1 ({intrusa})", _texto(informe))
            try:
                tecnico = esc.verificar_independiente()
            except KeyError as exc:
                # `connected()` lee `adjacency[sección]`: según el orden del conjunto (PYTHONHASHSEED) cae con KeyError; sigue siendo un rechazo
                # (ruidoso, sin informe), pero solo por LA sección que el grafo no conoce: otro KeyError sería un fallo distinto.
                self.assertEqual(exc.args[0], intrusa)
            else:
                self.assertEqual(tecnico["decision"], "BLOCKED_INDEPENDENT_VALIDATION")
                self.assertIn("section_universe_mismatch", tecnico["technical_failures"])


# ---------------------------------------------------------------- mutantes del código del validador que matan estos planes
# (nombre, (texto, sustituto), caso, fragmento, ¿lo da el validador real? Si no, lo da la copia mutada)
VALIDADOR = [
    # Los de borde (`<` ↔ `<=`, límite relajado una unidad) ya los matan `test_validadores_equivalentes` y otros; este es el que ninguna prueba mataba.
    ("el distrito vacío se ignora", ("pops<district_floor", "(pops<district_floor)&(pops>0)"), "M8_distrito_vacio", "bajo límite", True),
]


class MutantesDelValidadorQueEstosPlanesMatan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fuente = RUTA_VALIDADOR.read_text(encoding="utf-8")

    def test_cada_mutante_cambia_el_veredicto_de_su_plan(self):
        for nombre, parche, caso, fragmento, real_lo_da in VALIDADOR:
            with self.subTest(nombre), tempfile.TemporaryDirectory() as td:
                esc = _escenario(td, caso)
                _, real, salida_real = esc.validar()
                _, mutado, salida_mutada = esc.validar(T.validador_mutado(self.fuente, parche))
                dado = {True: (real, mutado), False: (mutado, real)}[real_lo_da]
                self.assertIn(fragmento, _texto(dado[0]), f"«{fragmento}» debería salir en {'el real' if real_lo_da else 'la copia mutada'}:\n{salida_real}\n{salida_mutada}")
                self.assertNotIn(fragmento, _texto(dado[1]), f"«{fragmento}» no debería salir en {'la copia mutada' if real_lo_da else 'el real'}")

    def test_mutantes_con_mock_sobre_funciones_publicas_del_validador(self):
        """Tres comprobaciones desactivadas SIN tocar el texto: sobreviven a un reformateo del módulo (H-A4CERT-15). El techo tiene plan propio (puro)."""
        casos = [("contigüidad: `components` siempre 1", "components", 1, "M1_distrito_no_contiguo", "desconectados"),
                 ("suelo: `districts_below_floor` vacío", "districts_below_floor", [], "M2a_poblacion_bajo_suelo_duro", "bajo límite"),
                 ("techo: `districts_above_cap` vacío", "districts_above_cap", [], "TECHO_PURO", "sobre límite")]
        for nombre, funcion, valor, plan, fragmento in casos:
            with self.subTest(nombre), tempfile.TemporaryDirectory() as td:
                esc = _escenario(td, plan)
                _, real, salida = esc.validar()
                self.assertIn(fragmento, _texto(real), salida)
                with mock.patch.object(V, funcion, return_value=valor):
                    _, mutado, _ = esc.validar()
                self.assertNotIn(fragmento, _texto(mutado), f"«{nombre}» no se nota")

    def test_cada_mutante_es_una_sustitucion_distinta_sobre_un_texto_presente(self):
        self.assertEqual(len({(a, b) for _, (a, b), *_ in VALIDADOR}), len(VALIDADOR))
        for _, (antiguo, _), *_ in VALIDADOR:
            self.assertEqual(self.fuente.count(antiguo), 1, antiguo)


# ---------------------------------------------------------------- mutantes del código del verificador independiente
# (nombre, (texto, sustituto), caso, marca, sentido): `real` = el verificador real da la marca y la copia mutada no; `mutante` = al revés.
# Marca = fallo técnico, «decision=…» o «error=…». El caso es un plan de `test_mutacion_certificacion.MUTANTES` o de `CASOS`.
VERIFICADOR = [
    ("duplicados desactivado", ('if len(section_ids) != len(set(section_ids)):', 'if False:'), "M3_seccion_repetida", "duplicate_sections", "real"),
    ("universo frente al grafo desactivado", ('if set(section_ids) != set(nodes):', 'if False:'), "M4_seccion_sin_asignar", "section_universe_mismatch", "real"),
    ("población por sección desactivada", ('if csv_population != nodes:', 'if False:'), "M9_poblacion_de_seccion_alterada", "section_population_mismatch", "real"),
    ("nº de secciones del contrato desactivado", ('if len(set(section_ids)) != int(spec["expected_sections"]):', 'if False:'),
     "SECCIONES_DEL_CONTRATO", "section_count_mismatch", "real"),
    ("K desactivado", ('if len(districts) != int(spec["expected_k"]):', 'if False:'), "M5a_K_menos_1", "k_mismatch", "real"),
    ("población total desactivada", ('if total != int(spec["expected_population"]):', 'if False:'), "M9_poblacion_de_seccion_alterada",
     "total_population_mismatch", "real"),
    ("contigüidad desactivada", ('if adjacency is not None and not connected(ids, adjacency):', 'if False:'), "M1_distrito_no_contiguo",
     "disconnected_districts", "real"),
    ("provincia única desactivada", ('if len(partitions) != 1:', 'if False:'), "M6_distrito_cruza_provincia", "province_crossings", "real"),
    ("distritos por provincia desactivado", ('province_count_mismatch = sorted(p for p, k in expected_by_province.items() if partition_count.get(p, 0) != k)',
                                             'province_count_mismatch = []'), "PROVINCIAS_DEL_CONTRATO", "province_district_count_mismatch", "real"),
    ("suelo desactivado", ('floor, cap = target * spec["floor_ratio"], target * spec["cap_ratio"]', 'floor, cap = 0.0, target * spec["cap_ratio"]'),
     "M2a_poblacion_bajo_suelo_duro", "hard_population_violations", "real"),
    ("techo desactivado", ('floor, cap = target * spec["floor_ratio"], target * spec["cap_ratio"]', 'floor, cap = target * spec["floor_ratio"], float("inf")'),
     "TECHO_PURO", "hard_population_violations", "real"),
    ("suelo exclusivo", ('if not floor_here <= population <= cap_here:', 'if not floor_here < population <= cap_here:'),
     "BORDE_SUELO_EXACTO", "hard_population_violations", "mutante"),
    ("techo exclusivo", ('if not floor_here <= population <= cap_here:', 'if not floor_here <= population < cap_here:'),
     "BORDE_TECHO_EXACTO", "hard_population_violations", "mutante"),
    ("todo distrito exento de suelo", ('if any(code.split(":", 1)[0] in floor_exempt_municipalities', 'if True or any(code.split(":", 1)[0] in floor_exempt_municipalities'),
     "M2a_poblacion_bajo_suelo_duro", "hard_population_violations", "real"),
    ("exención de suelo declarada ignorada", ('floor_here = 0.0', 'floor_here = floor'),
     "M2A_CON_EXENCION_DE_SUELO", "hard_population_violations", "mutante"),
    ("todo distrito exento de techo", ('if len(partitions) == 1 and next(iter(partitions)) in cap_exempt_partitions:', 'if True:'),
     "TECHO_PURO", "hard_population_violations", "real"),
    ("atomicidad municipal desactivada", ('if population <= atomicity_limit + 1e-9 and len(ids) > 1:', 'if False:'),
     "M7_municipio_partido_sin_permiso", "municipality_atomicity_violations", "real"),
    ("mixtos por municipio desactivado", ('if len(ids) > 1 and mixed > max_mixed:', 'if False:'),
     "M7_municipio_partido_sin_permiso", "municipality_mixed_district_violations", "real"),
    ("tolerancia sobre el objetivo desactivada (se mide, no bloquea)", ('if abs(population - target) > tolerance + 1e-9:', 'if False:'),
     "M2B_FUERA_DE_TOLERANCIA", "decision=BLOCKED_TARGET_TOLERANCE", "real"),
    ("la decisión ignora los fallos técnicos", ('"BLOCKED_INDEPENDENT_VALIDATION" if technical_failures else', '"BLOCKED_INDEPENDENT_VALIDATION" if False else'),
     "M3_seccion_repetida", "decision=BLOCKED_INDEPENDENT_VALIDATION", "real"),
    ("una decisión inesperada no se señala", ('verification_errors = [] if decision in accepted else ["unexpected_decision"]', 'verification_errors = []'),
     "M4_seccion_sin_asignar", "error=unexpected_decision", "real"),
]


LISTAS_DE_FALLOS = ("technical_failures", "verification_errors")


def _literal(nodo) -> bool:
    return isinstance(nodo, ast.Constant) and isinstance(nodo.value, str)


def _nombres_de_comprension(valor):
    """`[nombre for nombre, valores in (("a", x), ("b", y)) if valores]` -> {"a", "b"}; cualquier otra forma -> None."""
    if not (isinstance(valor, ast.ListComp) and len(valor.generators) == 1):
        return None
    g = valor.generators[0]
    if not (isinstance(g.target, ast.Tuple) and len(g.target.elts) == 2 and all(isinstance(e, ast.Name) for e in g.target.elts)
            and isinstance(valor.elt, ast.Name) and valor.elt.id == g.target.elts[0].id and not g.is_async
            and isinstance(g.iter, ast.Tuple) and len(g.ifs) == 1 and isinstance(g.ifs[0], ast.Name) and g.ifs[0].id == g.target.elts[1].id):
        return None
    nombres = set()
    for par in g.iter.elts:
        if not (isinstance(par, ast.Tuple) and len(par.elts) == 2 and _literal(par.elts[0])):
            return None
        nombres.add(par.elts[0].value)
    return nombres


def _escrituras_del_codigo(fuente: str):
    """Todo lo que el código escribe en `technical_failures` y `verification_errors`: ({lista: nombres}, formas que no se reconocen).

    Reconoce cuatro formas y NINGUNA más: `lista = []`; `lista.append("literal")`; `lista += [n for n, valores in (("literal", x), …) if valores]`
    y `lista = [] if condición else ["literal", …]`. Cualquier otra manera de tocar la lista (`+= ["x"]`, `.extend`, `.append(f"…")`,
    `.append(variable)`, `lista = lista + …`, otra asignación, un alias, un índice, pasarla a una función) se devuelve como «no reconocida»:
    el módulo falla en vez de callar ante una comprobación nueva escrita de otra manera. Las lecturas (`if lista`, la clave del informe) valen."""
    nombres = {lista: set() for lista in LISTAS_DE_FALLOS}
    raras = []

    def es_lista(n):
        return isinstance(n, ast.Name) and n.id in LISTAS_DE_FALLOS

    arbol = ast.parse(fuente)
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Assign) and any(es_lista(t) for t in nodo.targets):
            v = nodo.value
            if len(nodo.targets) == 1 and isinstance(v, ast.List) and not v.elts:
                continue
            if (len(nodo.targets) == 1 and isinstance(v, ast.IfExp) and isinstance(v.body, ast.List) and not v.body.elts
                    and isinstance(v.orelse, ast.List) and v.orelse.elts and all(_literal(e) for e in v.orelse.elts)):
                nombres[nodo.targets[0].id].update(e.value for e in v.orelse.elts)
                continue
            raras.append((nodo.lineno, ast.unparse(nodo)))
        elif isinstance(nodo, ast.AugAssign) and es_lista(nodo.target):
            hallados = _nombres_de_comprension(nodo.value) if isinstance(nodo.op, ast.Add) else None
            if hallados is None:
                raras.append((nodo.lineno, ast.unparse(nodo)))
            else:
                nombres[nodo.target.id].update(hallados)
        elif isinstance(nodo, ast.AnnAssign) and es_lista(nodo.target):
            raras.append((nodo.lineno, ast.unparse(nodo)))
        elif isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Attribute) and es_lista(nodo.func.value):
            if nodo.func.attr == "append" and len(nodo.args) == 1 and not nodo.keywords and _literal(nodo.args[0]):
                nombres[nodo.func.value.id].add(nodo.args[0].value)
            else:
                raras.append((nodo.lineno, ast.unparse(nodo)))
        elif isinstance(nodo, ast.Call) and any(es_lista(a) for a in [*nodo.args, *(k.value for k in nodo.keywords)]):
            raras.append((nodo.lineno, ast.unparse(nodo)))  # pasada a una función: puede escribir en ella
        elif isinstance(nodo, ast.Subscript) and es_lista(nodo.value) and not isinstance(nodo.ctx, ast.Load):
            raras.append((nodo.lineno, ast.unparse(nodo)))
        elif isinstance(nodo, (ast.Assign, ast.NamedExpr)) and es_lista(nodo.value):
            raras.append((nodo.lineno, ast.unparse(nodo)))  # alias: `otra = technical_failures`
    return nombres, sorted(set(raras))


def _decisiones_del_codigo(fuente: str) -> set:
    """Los literales de las asignaciones a `decision` (las decisiones que el verificador puede dar)."""
    out = set()
    for nodo in ast.walk(ast.parse(fuente)):
        if isinstance(nodo, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "decision" for t in nodo.targets):
            out |= {n.value for n in ast.walk(nodo.value) if _literal(n)}
    return out


class MutantesDelCodigoDelVerificador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fuente = RUTA_VERIFICADOR.read_text(encoding="utf-8")

    def test_el_verificador_real_da_cada_marca_y_su_copia_mutada_no(self):
        for nombre, parche, caso, marca, sentido in VERIFICADOR:
            with self.subTest(nombre):
                real = _marcas(_verificar(VI, caso))
                copia = _mutado(RUTA_VERIFICADOR, parche)  # fuera del try: si la mutación ya no aplica, el fallo se ve
                try:
                    mutada = _marcas(_verificar(copia, caso))
                except Exception as exc:  # una copia mutada puede romperse en vez de fallar limpiamente: tampoco da la marca
                    mutada = {f"EXCEPCION {type(exc).__name__}: {exc}"}
                quien = (real, mutada) if sentido == "real" else (mutada, real)
                self.assertIn(marca, quien[0], f"{nombre}: «{marca}» debería darla {'el verificador real' if sentido == 'real' else 'la copia mutada'} en {caso}: {sorted(quien[0])}")
                self.assertNotIn(marca, quien[1], f"{nombre}: «{marca}» no se nota: la comprobación mutada da lo mismo que la real en {caso}")

    def test_cada_mutante_es_una_sustitucion_sobre_un_texto_presente_y_los_casos_existen(self):
        for nombre, (antiguo, nuevo), caso, _, sentido in VERIFICADOR:
            self.assertEqual(self.fuente.count(antiguo), 1, f"{nombre}: {antiguo!r}")
            self.assertNotEqual(antiguo, nuevo, nombre)
            self.assertTrue(caso in P.MUTANTES or caso in CASOS, f"{nombre}: caso {caso} desconocido")
            self.assertIn(sentido, ("real", "mutante"), nombre)
        self.assertEqual(len({nombre for nombre, *_ in VERIFICADOR}), len(VERIFICADOR))

    def test_todo_fallo_del_verificador_tiene_su_mutante(self):
        """Registro a prueba de omisión: una comprobación nueva (o una decisión nueva) sin mutante, o escrita de una forma que el extractor no
        entiende, hace fallar este módulo; un mutante de algo que el verificador ya no emite también."""
        nombres, raras = _escrituras_del_codigo(self.fuente)
        self.assertEqual(raras, [], "forma de escribir en technical_failures o verification_errors que este módulo no entiende: amplía "
                                    "`_escrituras_del_codigo` (y su prueba) y añade el mutante a VERIFICADOR")
        en_el_codigo = nombres["technical_failures"]
        self.assertGreaterEqual(len(en_el_codigo), 12, f"el verificador emite menos fallos de los registrados: {sorted(en_el_codigo)}")
        con_mutante = {marca for _, _, _, marca, _ in VERIFICADOR if not marca.startswith(("decision=", "error="))}
        self.assertEqual(sorted(en_el_codigo - con_mutante), [], "fallo técnico del verificador sin mutante: añádelo a VERIFICADOR")
        self.assertEqual(sorted(con_mutante - en_el_codigo), [], "mutante de un fallo que el verificador ya no emite")
        errores = {marca[len("error="):] for _, _, _, marca, _ in VERIFICADOR if marca.startswith("error=")}
        self.assertEqual(nombres["verification_errors"], errores, "error de verificación sin mutante (o mutante de uno que ya no se emite)")
        decisiones = {marca[len("decision="):] for _, _, _, marca, _ in VERIFICADOR if marca.startswith("decision=")}
        self.assertEqual(_decisiones_del_codigo(self.fuente) - {"PASS"}, decisiones, "decisión del verificador sin mutante (PASS es el control)")
        self.assertIn("PASS", _decisiones_del_codigo(self.fuente))

    def test_el_extractor_no_calla_ante_una_forma_nueva(self):
        """El registro de arriba solo vale si el extractor se queja de lo que no entiende: cada forma nueva de escribir en las listas, a mano."""
        conocidas = (
            "technical_failures = []\ntechnical_failures.append('a')\n",
            "verification_errors = [] if ok else ['b']\n",
            "technical_failures += [n for n, v in (('c', x), ('d', y)) if v]\n",
        )
        nombres, raras = _escrituras_del_codigo("".join(conocidas))
        self.assertEqual((nombres["technical_failures"], nombres["verification_errors"], raras), ({"a", "c", "d"}, {"b"}, []))
        nuevas = {
            "+= literal": "technical_failures += ['x']\n",
            ".extend": "technical_failures.extend(['x'])\n",
            ".append(f-string)": "technical_failures.append(f'x{n}')\n",
            ".append(variable)": "technical_failures.append(nombre)\n",
            "lista = lista + …": "technical_failures = technical_failures + ['x']\n",
            "otra asignación": "technical_failures = ['x']\n",
            "alias": "otra = technical_failures\notra.append('x')\n",
            "índice": "technical_failures[0] = 'x'\n",
            "del índice": "del technical_failures[0]\n",
            "función": "ayuda(technical_failures)\n",
            "insert": "verification_errors.insert(0, 'x')\n",
            "+= comprensión distinta": "technical_failures += [n for n, v in (('c', x),) if v > 1]\n",
            "+= comprensión con nombre no literal": "technical_failures += [n for n, v in ((m, x),) if v]\n",
            "verification_errors += literal": "verification_errors += ['x']\n",
        }
        for nombre, fuente in nuevas.items():
            with self.subTest(nombre):
                _, raras = _escrituras_del_codigo(fuente)
                self.assertTrue(raras, f"«{nombre}» pasaría sin que el registro lo note")
        # y una escritura reconocida pero nueva SÍ aparece como nombre sin mutante
        nombres, raras = _escrituras_del_codigo("verification_errors.append('nuevo')\n")
        self.assertEqual((nombres["verification_errors"], raras), ({"nuevo"}, []))
        self.assertEqual(_decisiones_del_codigo("decision = 'A' if f else 'B' if g else 'PASS'\n"), {"A", "B", "PASS"})


if __name__ == "__main__":
    unittest.main()
