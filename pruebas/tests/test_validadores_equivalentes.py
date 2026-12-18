#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
TEST: equivalencia entre los cinco validadores de «plan válido» (suelo, techo, K, universo de secciones, contigüidad, provincia)
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Tabla de discrepancias entre validadores, con lista cerrada de divergencias declaradas
FECHA: 2026-12-18
ESTADO: vigente
CAMBIOS: fichero nuevo (auditoría 18-12, M-A3-03).
MOTIVO: la auditoría (H-A3-01) midió que los validadores duplicados de «plan válido» (núcleo Deslinde `evaluar`, `validar_ejecucion`,
  `m05_gerrychain_engine.hard_constraint_violations`, `m05_population_repair.verify_partition_constraints`, `m04_partition_contract`) no
  tienen ninguna prueba que los compare y que los mutantes de igualdad exacta (población == suelo/techo) sobreviven. Esta prueba genera
  planes pequeños con una semilla fija y valores EN LA FRONTERA, pregunta a los cinco, publica la tabla de discrepancias
  (`fixtures/validadores_discrepancias.json`) y falla ante cualquier discrepancia que no esté en la lista cerrada `DECLARADAS`.
ANTERIOR: ninguna (fichero nuevo)
QUÉ HACE: (1) un generador propio (sin `random`, estable entre intérpretes) construye planes de 1 a 4 distritos sobre una línea de
  secciones, con límites enteros (población objetivo múltiplo de 100 y razones suelo/techo de los contratos reales) para que la
  población pueda caer EXACTAMENTE en suelo, techo, suelo−1 y techo+1; además plan vacío, distrito sin secciones, sección ausente,
  ajena y duplicada, distritos no contiguos y un distrito interprovincial. (2) El ORÁCULO por construcción decide qué clases de
  violación tiene cada plan con aritmética entera (p·K·100 < suelo%·T), sin Fracciones ni flotantes ni ninguno de los cinco validadores.
  (3) Cada validador se invoca por su interfaz pública y su veredicto se traduce a las mismas siete clases. (4) Toda diferencia entre un
  validador y el oráculo es una discrepancia; solo valen las de la lista cerrada, cada una con motivo, fichero:línea (de la base
  9fb2ffbf) y un ANCLA de texto que debe seguir existiendo en el fichero citado (si el código cambia, la divergencia hay que revisarla).
  Una divergencia declarada que ya no se observa también falla (hay que borrarla de la lista).
  Regenerar la tabla publicada tras revisar un cambio: `DDD_REGENERAR_DISCREPANCIAS=1`.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
for _p in (ROOT / "motor", ROOT):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import pandas as pd  # noqa: E402

from ddd_core import m04_partition_contract as M04  # noqa: E402
from ddd_core import m05_gerrychain_engine as GCE  # noqa: E402
from ddd_core import m05_population_repair as REP  # noqa: E402
from ddd_core.config import hard_limits  # noqa: E402
from ddd_motor2.reglas import Problema, Reglas, Unidad, evaluar  # noqa: E402
from herramientas import validar_ejecucion as VAL  # noqa: E402

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "validadores_discrepancias.json"
SEMILLA = 20261218
N_PLANES = 1014  # 78 por familia: >= 1.000 planes y la prueba por debajo de ~15 s

K, SUELO, TECHO, UNIVERSO, DUPLICADA, CONTIGUIDAD, PROVINCIA = (
    "K", "SUELO", "TECHO", "UNIVERSO", "DUPLICADA", "CONTIGUIDAD", "PROVINCIA")
CLASES = (K, SUELO, TECHO, UNIVERSO, DUPLICADA, CONTIGUIDAD, PROVINCIA)
ESTRUCTURALES = frozenset({K, UNIVERSO, DUPLICADA, CONTIGUIDAD, PROVINCIA})

EVALUAR = "evaluar (Deslinde, núcleo de reglas)"
VALIDAR = "validar_ejecucion (producción)"
GERRYCHAIN = "m05_gerrychain_engine.hard_constraint_violations"
REPARACION = "m05_population_repair.verify_partition_constraints"
CONTRATO_M04 = "m04_partition_contract.validate_and_annotate_partition"
VALIDADORES = (EVALUAR, VALIDAR, GERRYCHAIN, REPARACION, CONTRATO_M04)

# (suelo %, techo %) de los contratos reales (motor/configuracion, motor/territorios): 0,85/1,15 (Congreso), 0,80/1,75 (autonómicas),
# 0,85/1,16 y 0,85/1,28 (nac11 y nac07 congelados).
RAZONES = ((85, 115), (80, 175), (85, 116), (85, 128))
OBJETIVOS = (1, 2, 3, 5, 8)  # población objetivo = 100·m: así suelo = suelo%·m y techo = techo%·m son ENTEROS exactos

FAMILIAS = ("valido", "suelo_exacto", "suelo_menos_1", "techo_exacto", "techo_mas_1", "distrito_sin_secciones", "plan_vacio",
            "seccion_ausente", "seccion_ajena", "seccion_duplicada", "no_contiguo", "interprovincial", "aleatorio")
FRONTERA = {"suelo_exacto": "suelo", "suelo_menos_1": "suelo-1", "techo_exacto": "techo", "techo_mas_1": "techo+1"}


# ---------------------------------------------------------------------------------------------------- generador
class Azar:
    """Generador propio (splitmix64): la tabla publicada no depende de la versión de `random` del intérprete."""

    def __init__(self, semilla: int):
        self.s = semilla & 0xFFFFFFFFFFFFFFFF

    def siguiente(self) -> int:
        self.s = (self.s + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
        z = self.s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
        return z ^ (z >> 31)

    def entero(self, a: int, b: int) -> int:  # a..b incluidos
        return a + self.siguiente() % (b - a + 1)

    def elegir(self, opciones):
        return opciones[self.entero(0, len(opciones) - 1)]

    def barajar(self, lista: list) -> list:
        for i in range(len(lista) - 1, 0, -1):
            j = self.entero(0, i)
            lista[i], lista[j] = lista[j], lista[i]
        return lista


def componer(az: Azar, total: int, partes: int, minimo: int = 1) -> list[int]:
    """`partes` enteros >= minimo que suman `total` (estrellas y barras)."""
    extra = total - partes * minimo
    assert extra >= 0, (total, partes, minimo)
    cortes = sorted(az.entero(0, extra) for _ in range(partes - 1))
    limites = [0] + cortes + [extra]
    return [limites[i + 1] - limites[i] + minimo for i in range(partes)]


class Caso:
    """Un plan: universo (población y provincia por sección, línea s00-s01-…) y filas (sección, distrito); admite duplicados."""

    def __init__(self, familia, k, suelo_pct, techo_pct, m, pops, provincias, filas, detalle=""):
        self.familia, self.k, self.suelo_pct, self.techo_pct, self.m = familia, k, suelo_pct, techo_pct, m
        self.pops, self.provincias, self.filas, self.detalle = pops, provincias, filas, detalle
        self.n = len(pops)
        self.ids = [f"s{i:02d}" for i in range(self.n)]
        self.total = sum(pops)
        self.aristas = [(self.ids[i], self.ids[i + 1]) for i in range(self.n - 1)]

    def poblaciones_distrito(self) -> list[int]:
        idx = {s: i for i, s in enumerate(self.ids)}
        acum = defaultdict(int)
        for s, d in self.filas:
            acum[d] += self.pops[idx[s]] if s in idx else 0
        return [acum[d] for d in sorted(acum)]

    def resumen(self) -> dict:
        por_distrito = defaultdict(int)
        idx = {s: i for i, s in enumerate(self.ids)}
        for s, d in self.filas:
            por_distrito[d] += self.pops[idx[s]] if s in idx else 0
        return {"familia": self.familia, "k": self.k, "suelo_ratio": self.suelo_pct / 100, "techo_ratio": self.techo_pct / 100,
                "poblacion_total": self.total, "secciones": self.n, "poblacion_por_seccion": self.pops,
                "plan": [[s, d] for s, d in self.filas], "poblacion_por_distrito": [por_distrito[d] for d in sorted(por_distrito)],
                "suelo": self.suelo_pct * self.m, "techo": self.techo_pct * self.m, "detalle": self.detalle}


def distritos_validos(az, k, piso, techo, total):
    """k poblaciones en [piso, techo] que suman total, o None (muestreo con rechazo)."""
    for _ in range(60):
        c = componer(az, total, k, piso)
        if max(c) <= techo:
            return c
    return None


def construir(az: Azar, familia: str, k: int) -> Caso:
    a, c = az.elegir(RAZONES)
    m = az.elegir(OBJETIVOS)
    t = 100 * m
    total = k * t
    piso, techo = a * m, c * m
    detalle = ""
    k_plan = k
    if familia in FRONTERA:
        v = {"suelo_exacto": piso, "suelo_menos_1": piso - 1, "techo_exacto": techo, "techo_mas_1": techo + 1}[familia]
        resto = total - v
        otros = distritos_validos(az, k - 1, piso, techo, resto) if resto >= (k - 1) * piso else None
        otros = otros or componer(az, resto, k - 1, 1)
        pd_ = otros[:]
        pd_.insert(az.entero(0, k - 1), v)
        detalle = f"un distrito con {v}"
    elif familia == "aleatorio":
        pd_ = componer(az, total, k, 8)
    elif familia == "distrito_sin_secciones":
        k_plan = k - 1
        pd_ = componer(az, total, k_plan, 8) if k_plan else []
    elif familia == "plan_vacio":
        k_plan, pd_ = 0, []
    else:
        pd_ = distritos_validos(az, k, piso, techo, total) or [t] * k
    minimo_sec = 2 if familia in ("seccion_ausente", "seccion_duplicada", "no_contiguo", "interprovincial") else 1
    if familia == "plan_vacio":  # universo de 3 secciones con la población de un plan válido
        pops, filas = componer(az, total, 3, 1), []
        return Caso(familia, k, a, c, m, pops, ["01"] * 3, filas, "plan sin ninguna sección")
    pops, filas, n = [], [], 0
    for d, p in enumerate(pd_):
        s = az.entero(minimo_sec, max(minimo_sec, min(3, p)))
        for q in componer(az, p, s, 1):
            pops.append(q)
            filas.append((f"s{n:02d}", d))
            n += 1
    if familia == "distrito_sin_secciones":  # las secciones del universo son las del plan; el contrato sigue pidiendo K
        detalle = f"{k_plan} distritos con secciones frente a K={k}"
    provincias = ["01"] * n
    if familia == "interprovincial":
        provincias[-1] = "02"
        detalle = "la última sección es de otra provincia y comparte distrito con otras"
    if familia == "no_contiguo" and k >= 2:
        i = az.entero(0, n - 1)
        j = az.entero(0, n - 1)
        while filas[j][1] == filas[i][1]:
            j = az.entero(0, n - 1)
        filas[i], filas[j] = (filas[i][0], filas[j][1]), (filas[j][0], filas[i][1])
        detalle = f"se intercambian los distritos de {filas[i][0]} y {filas[j][0]}"
    if familia == "aleatorio" and az.entero(0, 1):
        etiquetas = az.barajar([d for _, d in filas])
        filas = [(s, etiquetas[i]) for i, (s, _) in enumerate(filas)]
        detalle = "secciones repartidas al azar entre los distritos"
    if familia == "seccion_ausente":
        grandes = [i for i, (s, d) in enumerate(filas) if sum(1 for _, e in filas if e == d) >= 2]
        i = az.elegir(grandes)
        detalle = f"se omite {filas[i][0]}"
        del filas[i]
    if familia == "seccion_ajena":
        filas.append(("x99", az.elegir([d for _, d in filas])))
        detalle = "se asigna x99, que no está en el universo"
    if familia == "seccion_duplicada":
        i = az.entero(0, len(filas) - 1)
        otro = az.elegir([d for d in range(k) if d != filas[i][1]] or [filas[i][1]])
        filas.append((filas[i][0], otro))
        detalle = f"{filas[i][0]} aparece en dos distritos"
    return Caso(familia, k, a, c, m, pops, provincias, filas, detalle)


def generar(n: int = N_PLANES, semilla: int = SEMILLA) -> list[Caso]:
    az, casos = Azar(semilla), []
    for i in range(n):
        familia = FAMILIAS[i % len(FAMILIAS)]
        ronda = i // len(FAMILIAS)
        k = 2 + ronda % 3 if familia in FRONTERA else 1 + ronda % 4  # la frontera necesita al menos un distrito más para repartir el resto
        if familia in ("no_contiguo", "seccion_duplicada", "interprovincial") and k == 1:
            k = 2 if familia != "interprovincial" else 1
        if familia == "distrito_sin_secciones" and k == 1:
            k = 2
        casos.append(construir(az, familia, k))
    return casos


# ---------------------------------------------------------------------------------------------------- oráculo
def oraculo(caso: Caso):
    """(clases esperadas, clases comparables). Aritmética entera y estructura de la línea; no usa ningún validador."""
    idx = {s: i for i, s in enumerate(caso.ids)}
    ids = [s for s, _ in caso.filas]
    esperadas = set()
    universo_ok = set(ids) == set(caso.ids)
    sin_duplicados = len(ids) == len(set(ids))
    if not universo_ok:
        esperadas.add(UNIVERSO)
    if not sin_duplicados:
        esperadas.add(DUPLICADA)
    miembros = defaultdict(list)
    for s, d in caso.filas:
        miembros[d].append(s)
    if len(miembros) != caso.k:
        esperadas.add(K)
    comparables = {K, UNIVERSO, DUPLICADA}
    if universo_ok and sin_duplicados:
        comparables |= {SUELO, TECHO, CONTIGUIDAD, PROVINCIA}
        for d, ss in miembros.items():
            p = sum(caso.pops[idx[s]] for s in ss)
            if p * caso.k * 100 < caso.suelo_pct * caso.total:
                esperadas.add(SUELO)
            if p * caso.k * 100 > caso.techo_pct * caso.total:
                esperadas.add(TECHO)
            pos = sorted(idx[s] for s in ss)
            if pos[-1] - pos[0] + 1 != len(pos):  # en una línea, conexo == tramo sin huecos
                esperadas.add(CONTIGUIDAD)
            if len({caso.provincias[i] for i in pos}) > 1:
                esperadas.add(PROVINCIA)
    return frozenset(esperadas), frozenset(comparables)


# ---------------------------------------------------------------------------------------------------- veredictos
class Veredicto:
    def __init__(self, clases=(), *, completo=True, pob_evaluada=True, excepcion=None, no_representable=False):
        self.clases, self.completo, self.pob_evaluada = frozenset(clases), completo, pob_evaluada
        self.excepcion, self.no_representable = excepcion, no_representable

    @property
    def rechaza(self) -> bool:
        return bool(self.clases) or self.excepcion is not None


def _contrato(caso: Caso, k: int | None = None) -> dict:
    return {"validation": {
        "expected_districts": caso.k if k is None else k, "population_floor_ratio": caso.suelo_pct / 100,
        "population_cap_ratio": caso.techo_pct / 100, "target_tolerance_ratio": 1.0,  # tolerancia neutra: aquí solo suelo y techo
        "require_single_province_per_district": True, "require_municipality_discipline": False, "require_graph_contiguity": True,
        "require_m06_population_conservation": True, "require_m06_assignment_identity_with_m05": False}}


def v_evaluar(caso: Caso) -> Veredicto:
    unidades = tuple(Unidad(s, p, provincia=pv) for s, p, pv in zip(caso.ids, caso.pops, caso.provincias))
    problema = Problema(unidades, tuple(caso.aristas))
    reglas = Reglas.desde_contrato(_contrato(caso))
    if len({s for s, _ in caso.filas}) != len(caso.filas):
        return Veredicto(no_representable=True)
    cod = evaluar(problema, reglas, dict(caso.filas)).codigos()
    mapa = {"R-K": K, "R-POB-SUELO": SUELO, "R-POB-TECHO": TECHO, "R-ATOM": UNIVERSO, "R-CONTIG": CONTIGUIDAD, "R-PROV": PROVINCIA}
    desconocidos = cod - set(mapa)
    if desconocidos:
        raise AssertionError(f"código de evaluar sin traducción: {desconocidos}")
    return Veredicto({mapa[c] for c in cod})


def v_gerrychain(caso: Caso) -> Veredicto:
    if len({s for s, _ in caso.filas}) != len(caso.filas):
        return Veredicto(no_representable=True)
    nodos = {s: {"population": p, "province": pv, "atomic_unit": s, "municipality": s, "closed_urban": False}
             for s, p, pv in zip(caso.ids, caso.pops, caso.provincias)}
    datos = GCE.AdaptedInputs(nodes=nodos, edges=list(caso.aristas), initial_assignment={}, geojson={},
                              section_field="CUSEC", district_field="district_id")
    contrato = GCE.Contract(k=caso.k, target_tolerance_ratio=1.0, population_floor_ratio=caso.suelo_pct / 100,
                            population_cap_ratio=caso.techo_pct / 100, municipality_atomicity_limit_ratio=caso.techo_pct / 100,
                            require_municipality_discipline=False, preserve_closed_urban=False)
    viol = GCE.hard_constraint_violations(datos, dict(caso.filas), contrato)
    if viol == ["unit_universe"]:
        return Veredicto({UNIVERSO}, completo=False, pob_evaluada=False)
    clases = set()
    for v in viol:
        base = v.split(":", 1)[0]
        # con tolerancia 1,0 solo puede saltar `population_tolerance` por arriba (p > 2·objetivo), que además es techo
        clases.add({"k": K, "population_floor": SUELO, "population_cap": TECHO, "population_tolerance": TECHO,
                    "province": PROVINCIA, "contiguity": CONTIGUIDAD}[base])
    return Veredicto(clases)


def _limites(caso: Caso):
    _, piso, techo, _ = hard_limits(_contrato(caso), k=caso.k, total_pop=caso.total)
    return piso, techo


def v_reparacion(caso: Caso) -> Veredicto:
    if len({s for s, _ in caso.filas}) != len(caso.filas):
        return Veredicto(no_representable=True)
    unidades = {s: {"population": p, "province": pv} for s, p, pv in zip(caso.ids, caso.pops, caso.provincias)}
    ady = {s: set() for s in caso.ids}
    for u, v in caso.aristas:
        ady[u].add(v)
        ady[v].add(u)
    estado = dict(caso.filas)
    piso, techo = _limites(caso)
    res = REP.verify_partition_constraints(estado, unidades, ady, floor=piso, cap=techo)
    if not res["valid"]:
        clase = {"UNIT_COVERAGE": UNIVERSO, "DISTRICT_CONTIGUITY": CONTIGUIDAD, "CROSS_PROVINCE": PROVINCIA}[res["reason"]]
        return Veredicto({clase}, completo=False, pob_evaluada=False)
    clases = set()
    # el resultado agrega suelo y techo en un solo contador: se separan llamando con un solo límite cada vez
    if REP.verify_partition_constraints(estado, unidades, ady, floor=piso, cap=float("inf"))["hard_population_violations"]:
        clases.add(SUELO)
    if REP.verify_partition_constraints(estado, unidades, ady, floor=0, cap=techo)["hard_population_violations"]:
        clases.add(TECHO)
    if bool(clases) != (res["hard_population_violations"] > 0) or res["hard_limits_met"] == bool(clases):
        raise AssertionError("verify_partition_constraints: el contador agregado no coincide con la suma de sus dos mitades")
    return Veredicto(clases, completo=False)


def v_contrato_m04(caso: Caso) -> Veredicto:
    idx = {s: i for i, s in enumerate(caso.ids)}
    poblacion = {s: p for s, p in zip(caso.ids, caso.pops)}
    filas = [{"CUSEC": s, "district_id": d, "CPRO": caso.provincias[idx[s]] if s in idx else "01",
              "district_pop_section": poblacion.get(s, 0)} for s, d in caso.filas]
    gdf = pd.DataFrame(filas, columns=["CUSEC", "district_id", "CPRO", "district_pop_section"])
    ady = {s: set() for s in caso.ids}
    for u, v in caso.aristas:
        ady[u].add(v)
        ady[v].add(u)
    piso, techo = _limites(caso)
    try:
        res = M04.validate_and_annotate_partition(
            gdf, id_field="CUSEC", district_field="district_id", province_field="CPRO", expected_k=caso.k,
            province_quota={"01": caso.k}, adjacency=ady, floor=piso, cap=techo)
    except SystemExit as exc:
        msg = str(exc)
        for trozo, clase in (("generados", K), ("cruza provincia", PROVINCIA), ("desconectado", CONTIGUIDAD)):
            if trozo in msg:
                return Veredicto({clase}, completo=False, pob_evaluada=False)
        raise AssertionError(f"mensaje de M04 sin traducción: {msg}")
    clases = set()
    if res["districts_below_floor"]:
        clases.add(SUELO)
    if res["districts_above_ceiling"]:
        clases.add(TECHO)
    return Veredicto(clases, completo=False)


class EjecucionDeProduccion:
    """`validar_ejecucion.main()` en proceso sobre un plan en memoria: el grafo y el resumen se escriben de verdad; se sustituyen la
    lectura del contrato YAML (se entrega el dict ya cargado), la de los dos GeoJSON (se entregan DataFrames sin geometría) y la
    comprobación de geometría válida (`validate_geodataframe`, ajena a lo que se compara): el coste de GDAL, YAML y GeoDataFrame por plan
    haría la prueba inviable. El resumen M06 se emula como suma por distrito (igual que
    `_territorio_validacion.Escenario._emular_m06`). Lo que se compara es el criterio de población, K, universo, contigüidad y provincia."""

    TRADUCCION = (("distritos=", K), ("geometrías distritales", K), ("distritos bajo límite", SUELO), ("distritos sobre límite", TECHO),
                  ("secciones del grafo sin asignar", UNIVERSO), ("secciones del plan ausentes del grafo", UNIVERSO),
                  ("identificadores de sección duplicados", DUPLICADA), ("distritos desconectados", CONTIGUIDAD),
                  ("distritos interprovinciales", PROVINCIA))
    # consecuencias de los mismos hechos que ya cubre otra clase (no son una violación nueva): se ignoran
    DERIVADAS = ("población no conservada", "población de secciones no conservada", "población total no conservada",
                 "secciones del plan=", "nodos del grafo sin población")

    def __init__(self, raiz: Path):
        self.raiz = raiz
        self.rutas = {n: raiz / n for n in ("secciones.geojson", "distritos.geojson", "resumen.csv", "grafo.json")}
        for n in ("secciones.geojson", "distritos.geojson"):
            self.rutas[n].write_text("{}", encoding="utf-8")
        self.marcos: dict[str, object] = {}
        self.cfg: dict = {}
        self.pila = contextlib.ExitStack()

    def __enter__(self):
        """Parches activos durante toda la ejecución (activarlos por plan costaba más que el propio validador)."""
        self.entorno_previo = os.environ.get("DDD_RUN_ID")
        self.pila.enter_context(mock.patch.object(VAL, "ROOT", self.raiz))
        self.pila.enter_context(mock.patch.object(VAL, "read_geo", lambda ruta: self.marcos[Path(str(ruta)).name]))
        self.pila.enter_context(mock.patch.object(VAL, "load_params_yaml", lambda _ruta: self.cfg))
        # la validez de la GEOMETRÍA (CRS, nulas, vacías, inválidas) no entra en lo que se compara y GeoDataFrame por plan sale caro
        self.pila.enter_context(mock.patch.object(VAL, "validate_geodataframe", lambda *_a, **_k: None))
        self.pila.enter_context(mock.patch.object(sys, "argv", ["validar_ejecucion.py", "--params", "contrato-en-memoria", "--run-id", "eq"]))
        return self

    def __exit__(self, *exc):
        self.pila.close()
        if self.entorno_previo is None:
            os.environ.pop("DDD_RUN_ID", None)  # main() lo escribe
        else:
            os.environ["DDD_RUN_ID"] = self.entorno_previo

    def __call__(self, caso: Caso) -> Veredicto:
        idx = {s: i for i, s in enumerate(caso.ids)}
        pob = [caso.pops[idx[s]] if s in idx else 0 for s, _ in caso.filas]
        sec = pd.DataFrame({"CUSEC": [s for s, _ in caso.filas], "district_id": [d for _, d in caso.filas], "POP": pob,
                            "CPRO": [caso.provincias[idx[s]] if s in idx else "01" for s, _ in caso.filas],
                            "CUMUN": [s for s, _ in caso.filas]})
        dist = pd.DataFrame({"district_id": sorted(set(sec["district_id"]))})
        marcos = {"secciones.geojson": sec, "distritos.geojson": dist}
        resumen = sec.groupby("district_id", as_index=False)["POP"].sum().rename(columns={"POP": "district_pop"})
        if sec.empty:
            resumen = pd.DataFrame({"district_id": pd.Series(dtype=int), "district_pop": pd.Series(dtype=int)})
        resumen.to_csv(self.rutas["resumen.csv"], index=False)
        self.rutas["grafo.json"].write_text(json.dumps({"nodes": [{"id": s, "pop": p} for s, p in zip(caso.ids, caso.pops)],
                                                       "edges": [{"u": u, "v": v} for u, v in caso.aristas]}), encoding="utf-8")
        cfg = _contrato(caso)
        cfg["validation"].update({"expected_districts": caso.k, "province_field": "CPRO", "municipality_field": "CUMUN",
                                  "source_baseline": {"population_total": caso.total, "target_section_count": caso.n}})
        cfg["meta"] = {"run_name": "equivalencia"}
        cfg["modulos"] = {
            "modulo_03_construir_grafo": {"out_graph_json": str(self.rutas["grafo.json"])},
            "modulo_06_consolidar_distritos": {
                "id_field": "CUSEC", "district_field": "district_id", "pop_field": "POP", "province_field": "CPRO",
                "municipality_field": "CUMUN", "expected_districts": caso.k, "out_geojson": str(self.rutas["secciones.geojson"]),
                "out_district_geojson": str(self.rutas["distritos.geojson"]), "out_summary_csv": str(self.rutas["resumen.csv"])}}
        self.marcos, self.cfg = marcos, cfg
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                VAL.main()
            except SystemExit:
                pass
            except Exception as exc:  # noqa: BLE001 — una excepción no controlada también es un veredicto («rechaza por caída»)
                return Veredicto(excepcion=type(exc).__name__)
        informe = json.loads((self.raiz / "ejecuciones" / "eq" / "VALIDACION.json").read_text(encoding="utf-8"))
        clases = set()
        for f in informe["failures"]:
            if f.startswith(self.DERIVADAS):
                continue
            for trozo, clase in self.TRADUCCION:
                if f.startswith(trozo):
                    clases.add(clase)
                    break
            else:
                raise AssertionError(f"fallo de validar_ejecucion sin traducción: {f}")
        return Veredicto(clases)


# ---------------------------------------------------------------------------------------------------- comparación
def discrepancias(caso: Caso, ver: Veredicto, esperadas, comparables):
    """[(clase, 'FALTA'|'SOBRA')]: FALTA = el oráculo ve la clase y el validador no; SOBRA = al revés."""
    if ver.no_representable:
        return []
    out = []
    for cl in CLASES:
        if cl not in comparables:
            continue
        if cl in (SUELO, TECHO):
            if not ver.pob_evaluada:
                continue
        elif not ver.completo:
            continue
        if cl in esperadas and cl not in ver.clases:
            out.append((cl, "FALTA"))
        elif cl in ver.clases and cl not in esperadas:
            out.append((cl, "SOBRA"))
    if not ver.completo:  # validador que se detiene en el primer fallo estructural: solo cabe exigir veredicto y ausencia de falsas clases
        esp_s, obs_s = esperadas & comparables & ESTRUCTURALES, ver.clases & ESTRUCTURALES
        if esp_s and not obs_s and ver.pob_evaluada:
            out += [(cl, "FALTA") for cl in sorted(esp_s)]
        out += [(cl, "SOBRA") for cl in sorted(obs_s - esperadas) if cl in comparables]
    if ver.excepcion is not None and not esperadas:
        out.append(("EXCEPCION:" + ver.excepcion, "SOBRA"))
    return out


# ---------------------------------------------------------------------------------------------------- lista cerrada
# Cada entrada (validador, clase, tipo) lleva: motivo; anclas = [(fichero, línea en la base 9fb2ffbf, texto que debe seguir en el fichero)];
# familias = familias de plan en las que se permite; explica = predicado que identifica la CAUSA (si no se cumple, la discrepancia de ese
# plan no está declarada); criterio = True si es una DIVERGENCIA DE CRITERIO (decide el propietario) y no solo de cobertura.
CRITERIO = "DIVERGENCIA DE CRITERIO — decide el propietario"


def _techo_en_flotante_queda_por_debajo(caso: Caso) -> bool:
    """Un distrito tiene EXACTAMENTE el techo entero y `target*float(ratio)` (ddd_core.config.hard_limits) redondea por debajo."""
    exacto = caso.techo_pct * caso.m
    flotante = (float(caso.total) / int(caso.k)) * float(caso.techo_pct / 100)
    return flotante < exacto and exacto in caso.poblaciones_distrito()


_HARD_LIMITS = ("motor/ddd_core/config.py", 83, 'target*float(val["population_cap_ratio"]),')
_MOTIVO_FLOTANTE = (
    CRITERIO + ". Techo en coma flotante sin holgura: `hard_limits` calcula `target*float(ratio)` y el validador compara con `>`; un "
    "distrito con población EXACTAMENTE igual al techo entero se rechaza aquí si el producto redondea por debajo (mínimo: K=2, total 200, "
    "techo 1,15 → 100.0*1.15 = 114.99999999999999, plan 115+85), mientras `evaluar` (Fracciones exactas) y GerryChain (holgura 1e-9) lo "
    "aceptan. Solo ocurre con población igual al límite entero; con datos reales es improbable, pero los validadores no dicen lo mismo.")

DECLARADAS: dict = {
    (VALIDAR, TECHO, "SOBRA"): {
        "motivo": _MOTIVO_FLOTANTE, "criterio": True, "familias": None, "explica": _techo_en_flotante_queda_por_debajo,
        "anclas": [("motor/herramientas/validar_ejecucion.py", 182, "over=summ.loc[pops>cap,['district_id',pop_col]]"), _HARD_LIMITS]},
    (CONTRATO_M04, TECHO, "SOBRA"): {
        "motivo": _MOTIVO_FLOTANTE, "criterio": True, "familias": None, "explica": _techo_en_flotante_queda_por_debajo,
        "anclas": [("motor/ddd_core/m04_partition_contract.py", 83, "if population > cap:"), _HARD_LIMITS]},
    (REPARACION, TECHO, "SOBRA"): {
        "motivo": _MOTIVO_FLOTANTE, "criterio": True, "familias": None, "explica": _techo_en_flotante_queda_por_debajo,
        "anclas": [("motor/ddd_core/m05_population_repair.py", 250, "elif population > cap:"), _HARD_LIMITS]},
    (REPARACION, K, "FALTA"): {
        "motivo": "COBERTURA: `verify_partition_constraints` no recibe K; toma como esperados los distritos que trae `state` "
                  "(expected_districts=set(state.values())) y M05 deriva K del propio plan (`hard_limits(k=len(set(assignments.values())))`). "
                  "K lo exigen M04 (`generados … distritos, esperado …`) y la validación final; aquí un distrito sin secciones pasa.",
        "criterio": False, "familias": {"distrito_sin_secciones"}, "explica": None,
        "anclas": [("motor/ddd_core/m05_population_repair.py", 318, "expected_districts=set(state.values()),"),
                   ("motor/modulos/05_optimizar_distritos.py", 313, "k=len(set(assignments.values()))")]},
    (CONTRATO_M04, UNIVERSO, "FALTA"): {
        "motivo": "COBERTURA: el contrato M04 solo ve el GeoDataFrame que le llega: no recibe el universo de secciones del grafo, así que una "
                  "sección ausente (o ajena) no es un fallo suyo. La cobertura la comprueba M04 aguas arriba (`asignadas N secciones de M`) "
                  "y validar_ejecucion contra el grafo M03.",
        "criterio": False, "familias": {"seccion_ausente", "seccion_ajena"}, "explica": None,
        "anclas": [("motor/ddd_core/m04_partition_contract.py", 39, "Population floor/cap violations are diagnostic only. Structural failures"),
                   ("motor/ddd_core/m04_seed_engine_v7410.py", 482, "if len(assign)!=len(pop):raise SystemExit(f'M04: asignadas")]},
    (CONTRATO_M04, DUPLICADA, "FALTA"): {
        "motivo": "COBERTURA: el contrato M04 no comprueba la unicidad del identificador de sección (agrupa por distrito sin contar filas "
                  "repetidas); validar_ejecucion sí (`identificadores de sección duplicados`). En M04 la asignación sale de un diccionario "
                  "sección→distrito, que no puede repetir claves.",
        "criterio": False, "familias": {"seccion_duplicada"}, "explica": None,
        "anclas": [("motor/ddd_core/m04_partition_contract.py", 41, "cross-province districts, or disconnected districts."),
                   ("motor/ddd_core/m04_seed_engine_v7410.py", 482, "if len(assign)!=len(pop):raise SystemExit(f'M04: asignadas")]},
}


def permitida(clave, caso: Caso) -> bool:
    d = DECLARADAS.get(clave)
    return bool(d) and (d["familias"] is None or caso.familia in d["familias"]) and (d["explica"] is None or d["explica"](caso))


def resultado_completo():
    casos = generar()
    with tempfile.TemporaryDirectory() as td, EjecucionDeProduccion(Path(td)) as produccion:
        adaptadores = {EVALUAR: v_evaluar, VALIDAR: produccion, GERRYCHAIN: v_gerrychain, REPARACION: v_reparacion,
                       CONTRATO_M04: v_contrato_m04}
        tabla = {f: {"planes": 0, "oraculo": Counter(), "validadores": {v: Counter() for v in VALIDADORES}} for f in FAMILIAS}
        disc = defaultdict(lambda: {"casos": 0, "fuera": 0, "familias": Counter(), "ejemplo": None})
        for caso in casos:
            esperadas, comparables = oraculo(caso)
            fila = tabla[caso.familia]
            fila["planes"] += 1
            fila["oraculo"]["rechaza" if esperadas else "acepta"] += 1
            for nombre, fn in adaptadores.items():
                ver = fn(caso)
                celda = fila["validadores"][nombre]
                celda["no_representable" if ver.no_representable else ("excepcion" if ver.excepcion else
                                                                       ("rechaza" if ver.rechaza else "acepta"))] += 1
                for clase, tipo in discrepancias(caso, ver, esperadas, comparables):
                    d = disc[(nombre, clase, tipo)]
                    d["casos"] += 1
                    d["fuera"] += 0 if permitida((nombre, clase, tipo), caso) else 1
                    d["familias"][caso.familia] += 1
                    ejemplo = caso.resumen()
                    ejemplo["oraculo"] = sorted(esperadas)
                    ejemplo["validador_dice"] = sorted(ver.clases)
                    if d["ejemplo"] is None or (len(ejemplo["plan"]), ejemplo["poblacion_total"]) < (
                            len(d["ejemplo"]["plan"]), d["ejemplo"]["poblacion_total"]):
                        d["ejemplo"] = ejemplo
    return casos, tabla, disc


def a_json(tabla, disc) -> dict:
    return {
        "semilla": SEMILLA, "planes": N_PLANES,
        "nota": "Generado por pruebas/tests/test_validadores_equivalentes.py (DDD_REGENERAR_DISCREPANCIAS=1). Cada celda cuenta planes por "
                "veredicto del validador; «oraculo» es la clase esperada por construcción con aritmética entera.",
        "tabla": {f: {"planes": t["planes"], "oraculo": dict(sorted(t["oraculo"].items())),
                      "validadores": {v: dict(sorted(c.items())) for v, c in t["validadores"].items()}} for f, t in tabla.items()},
        "discrepancias": [
            {"validador": v, "clase": c, "tipo": t, "planes": d["casos"], "planes_fuera_de_lo_declarado": d["fuera"],
             "familias": dict(sorted(d["familias"].items())), "declarada": bool((v, c, t) in DECLARADAS),
             "criterio": bool(DECLARADAS.get((v, c, t), {}).get("criterio")),
             "motivo": DECLARADAS.get((v, c, t), {}).get("motivo", "NO DECLARADA"),
             "anclas": [f"{f}:{ln}" for f, ln, _ in DECLARADAS.get((v, c, t), {}).get("anclas", [])], "ejemplo_minimo": d["ejemplo"]}
            for (v, c, t), d in sorted(disc.items())]}


def tabla_texto(tabla, disc) -> str:
    lineas = ["", "TABLA DE VEREDICTOS (planes: acepta/rechaza; oráculo por construcción)"]
    cab = f"{'familia':24s}{'planes':>7s}{'oráculo':>10s}  " + "  ".join(f"{v.split('(')[0].split('.')[0][:14]:>14s}" for v in VALIDADORES)
    lineas.append(cab)
    for f in FAMILIAS:
        t = tabla[f]
        celdas = []
        for v in VALIDADORES:
            c = t["validadores"][v]
            celdas.append(f"{c['acepta']}/{c['rechaza'] + c['excepcion']}" + ("*" if c["no_representable"] else ""))
        lineas.append(f"{f:24s}{t['planes']:7d}{t['oraculo']['acepta']:>5d}/{t['oraculo']['rechaza']:<4d} " +
                      "  ".join(f"{x:>14s}" for x in celdas))
    lineas.append("(* = el plan no es representable en la interfaz de ese validador: sección duplicada en un diccionario)")
    lineas.append("DISCREPANCIAS (validador, clase, tipo): planes · declarada")
    for (v, c, t), d in sorted(disc.items()):
        decl = DECLARADAS.get((v, c, t))
        estado = ("declarada" + (" (CRITERIO)" if decl["criterio"] else " (cobertura)")) if decl and not d["fuera"] else "NO DECLARADA"
        lineas.append(f"  {v} · {c} · {t}: {d['casos']} planes · {estado}")
    return "\n".join(lineas)


_CACHE: dict = {}


def resultado():
    if not _CACHE:
        _CACHE["r"] = resultado_completo()
    return _CACHE["r"]


class EquivalenciaDeValidadores(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.casos, cls.tabla, cls.disc = resultado()
        print(tabla_texto(cls.tabla, cls.disc))

    def test_hay_al_menos_mil_planes_con_todas_las_familias_y_las_fronteras(self):
        self.assertGreaterEqual(len(self.casos), 1000)
        self.assertEqual({c.familia for c in self.casos}, set(FAMILIAS))
        self.assertEqual({c.k for c in self.casos}, {1, 2, 3, 4})
        for familia in FRONTERA:
            self.assertGreaterEqual(self.tabla[familia]["planes"], 78, familia)

    def test_las_fronteras_caen_exactamente_en_el_limite_entero(self):
        """El generador pone un distrito en suelo, techo, suelo−1 y techo+1 EXACTOS (Fracciones, ajenas al oráculo entero)."""
        for caso in (c for c in self.casos if c.familia in FRONTERA):
            objetivo = Fraction(caso.total, caso.k)
            suelo, techo = objetivo * Fraction(caso.suelo_pct, 100), objetivo * Fraction(caso.techo_pct, 100)
            buscado = {"suelo_exacto": suelo, "suelo_menos_1": suelo - 1, "techo_exacto": techo, "techo_mas_1": techo + 1}[caso.familia]
            self.assertIn(buscado, caso.poblaciones_distrito(), caso.resumen())

    def test_el_oraculo_da_los_veredictos_de_estos_planes_literales(self):
        def clases(k, suelo, techo, pops, distritos, provincias=None):
            ids = [f"s{i:02d}" for i in range(len(pops))]
            return oraculo(Caso("literal", k, suelo, techo, 1, pops, provincias or ["01"] * len(pops), list(zip(ids, distritos))))[0]
        self.assertEqual(clases(2, 85, 115, [115, 85], [0, 1]), frozenset())              # techo y suelo exactos: válido
        self.assertEqual(clases(2, 85, 115, [116, 84], [0, 1]), frozenset({SUELO, TECHO}))  # uno más y uno menos
        self.assertEqual(clases(2, 80, 175, [120, 80], [0, 1]), frozenset())              # suelo exacto 80 de 0,80·100
        self.assertEqual(clases(2, 80, 175, [121, 79], [0, 1]), frozenset({SUELO}))
        self.assertEqual(clases(3, 85, 115, [100, 100, 100], [0, 1, 1]), frozenset({K, TECHO}))  # solo 2 distritos y 200 > 1,15·100
        self.assertEqual(clases(2, 85, 115, [100, 100, 0], [0, 1, 0]), frozenset({CONTIGUIDAD}))  # s00 y s02 no son contiguas
        self.assertEqual(clases(2, 85, 115, [100, 100], [0, 0], ["01", "02"]), frozenset({K, TECHO, PROVINCIA}))

    def test_no_hay_discrepancias_sin_declarar(self):
        sin_declarar = {k: v for k, v in self.disc.items() if k not in DECLARADAS or v["fuera"]}
        self.assertEqual({}, {k: (v["casos"], v["fuera"], dict(v["familias"])) for k, v in sin_declarar.items()},
                         "discrepancias NO declaradas entre validadores (ejemplo mínimo): "
                         + "; ".join(f"{k[0]} {k[1]} {k[2]}: {json.dumps(v['ejemplo'], ensure_ascii=False)}"
                                     for k, v in sin_declarar.items()))

    def test_las_divergencias_declaradas_siguen_observandose(self):
        obsoletas = sorted(k for k in DECLARADAS if k not in self.disc)
        self.assertEqual([], obsoletas, "divergencia declarada que ya no se observa: bórrala de DECLARADAS (¿se corrigió el validador?)")

    def test_las_anclas_de_las_divergencias_declaradas_siguen_en_el_codigo(self):
        for clave, d in DECLARADAS.items():
            self.assertTrue(d["motivo"].strip() and d["anclas"], clave)
            for fichero, linea, ancla in d["anclas"]:
                texto = (ROOT / fichero).read_text(encoding="utf-8")
                self.assertGreater(linea, 0)
                self.assertIn(ancla, texto, f"{clave}: el ancla ya no está en {fichero} (línea {linea} en la base): revisa la divergencia declarada")

    def test_ejemplo_minimo_del_techo_exacto_cinco_validadores_no_dicen_lo_mismo(self):
        """K=2, total 200, suelo 0,85, techo 1,15; distritos de 115 (techo exacto) y 85 (suelo exacto). Valores literales."""
        caso = Caso("minimo", 2, 85, 115, 1, [115, 85], ["01", "01"], [("s00", 0), ("s01", 1)])
        self.assertEqual(oraculo(caso)[0], frozenset())
        self.assertEqual(100.0 * 1.15, 114.99999999999999)  # el origen de la divergencia: el techo en flotante
        with tempfile.TemporaryDirectory() as td, EjecucionDeProduccion(Path(td)) as produccion:
            clases = {EVALUAR: v_evaluar(caso).clases, GERRYCHAIN: v_gerrychain(caso).clases, VALIDAR: produccion(caso).clases,
                      REPARACION: v_reparacion(caso).clases, CONTRATO_M04: v_contrato_m04(caso).clases}
        self.assertEqual(clases, {EVALUAR: frozenset(), GERRYCHAIN: frozenset(), VALIDAR: frozenset({TECHO}),
                                  REPARACION: frozenset({TECHO}), CONTRATO_M04: frozenset({TECHO})})

    def test_la_tabla_publicada_coincide_con_la_generada(self):
        generado = a_json(self.tabla, self.disc)
        if os.environ.get("DDD_REGENERAR_DISCREPANCIAS") == "1":
            FIXTURE.parent.mkdir(parents=True, exist_ok=True)
            FIXTURE.write_text(json.dumps(generado, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        publicado = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(json.loads(json.dumps(generado, sort_keys=True)), publicado,
                         "la tabla de discrepancias cambió: revísala y, si es intencionado, regenérala con DDD_REGENERAR_DISCREPANCIAS=1")


if __name__ == "__main__":
    unittest.main()
