#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: Deslinde — validación de las entradas de la formación (códigos ENTRADA_*)
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Entradas con código · Deslinde 1.5
FECHA: 2026-12-02
ESTADO: candidato (Deslinde 1.5, T-666b)
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: T-666b (D-266 punto 1, D-268): cada defecto de datos tiene un código; o se repara con una regla declarada una
  sola vez, o se para con ese código. Hasta ahora la formación rellenaba en silencio (población 0 de un nodo sin
  `pop`, sección de la geometría sin nodo descartada) o fallaba a mitad con un mensaje genérico, y los huecos del
  seccionado se tapaban con un enlace escrito en cada contrato (P31).
ANTERIOR: ninguna (fichero nuevo)
QUÉ HACE (funciones puras, sin geometría ni E/S salvo `cargar_tabla_equivalencias`):
  - validar(secciones, nodos, aristas): ENTRADA_POBLACION_FALTA (sección sin nodo en el grafo o nodo sin población
    entera ≥ 0), ENTRADA_SIN_GEOMETRIA (nodo sin sección o sección con geometría nula o vacía) y
    ENTRADA_MUNICIPIO_NO_CONEXO (las secciones de un municipio en más de un componente del grafo, que ya lleva los
    enlaces declarados: si con ellos sigue partido, para). Nunca repara: devuelve el informe o lanza ErrorEntrada.
  - reconciliar_codigos(ids_poblacion, ids_geometria, tabla): ENTRADA_CODIGO_CAMBIADO. Una sección de la población
    sin geometría se renombra solo con una fila 1:1 de la tabla oficial de equivalencias (con su sha256 comprobado);
    si no está, o el destino ya tiene población, para.
  - enlaces_hueco(componentes, candidatos, tolerancia_m) y normalizar_huecos(geometrías, provincia, aristas,
    tolerancia_m): ENTRADA_HUECO (P31). Normalización geométrica con una tolerancia única: une los componentes de una
    provincia por los huecos más cortos ≤ tolerancia (bosque mínimo, desempate por ids). Una provincia conexa no
    recibe ninguna arista. TOLERANCIA_HUECO_M sin activar; la llamada desde M02 va con su activación (T-666c).
  - reconciliar_codigos: la llamada desde M01 va también aparte (cambiar M01 o M02 invalida la evidencia pre-M04 de
    todos los territorios, `_pre_m04_implementation_binding`): hoy ningún contrato declara tabla de equivalencias.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Mapping

VERSION = "1.0.0"
POBLACION_FALTA = "ENTRADA_POBLACION_FALTA"
SIN_GEOMETRIA = "ENTRADA_SIN_GEOMETRIA"
MUNICIPIO_NO_CONEXO = "ENTRADA_MUNICIPIO_NO_CONEXO"
CODIGO_CAMBIADO = "ENTRADA_CODIGO_CAMBIADO"
HUECO = "ENTRADA_HUECO"
CODIGOS = (POBLACION_FALTA, SIN_GEOMETRIA, MUNICIPIO_NO_CONEXO, CODIGO_CAMBIADO, HUECO)
# Qué se hace con cada código (D-266 punto 1): «para» o la única regla declarada que lo repara.
TRATAMIENTO = {
    POBLACION_FALTA: "para: no se inventa población",
    SIN_GEOMETRIA: "para",
    MUNICIPIO_NO_CONEXO: "se repara solo con los enlaces declarados (P30, clase b); si no los hay, para",
    CODIGO_CAMBIADO: "se repara con las filas 1:1 de la tabla oficial de equivalencias (fuente y sha256); si no, para",
    HUECO: "se repara en la normalización geométrica con una única tolerancia en metros (P31)",
}
EJEMPLOS = 10
# P31: tolerancia ÚNICA (metros) de la normalización de huecos cartográficos en M02. None = sin activar. Se activa solo
# si, medida en las 52 provincias y las 19 comunidades, las adyacencias nuevas que crea son exactamente los huecos
# declarados hoy (criterio del planificador, D-268). Nunca por contrato ni por territorio.
TOLERANCIA_HUECO_M: float | None = None


class ErrorEntrada(ValueError):
    """Defecto de entrada con su código. Nunca se rellena en silencio."""

    def __init__(self, codigo: str, detalle: str, ejemplos: Iterable = ()):
        if codigo not in CODIGOS:
            raise ValueError(f"código de entrada desconocido: {codigo}")
        self.codigo, self.detalle = codigo, detalle
        self.ejemplos = list(ejemplos)[:EJEMPLOS]
        super().__init__(str(self))

    def __str__(self) -> str:
        cola = f"; ejemplos={self.ejemplos}" if self.ejemplos else ""
        return f"{self.codigo}: {self.detalle}{cola}"


@dataclass(frozen=True)
class SeccionEntrada:
    id: str
    municipio: str
    geometria: bool  # True si la sección tiene geometría no nula y no vacía


def _poblacion_valida(v) -> bool:
    if v is None or isinstance(v, bool):
        return False
    if isinstance(v, float):
        return math.isfinite(v) and v >= 0 and v == int(v)
    return isinstance(v, int) and v >= 0


def componentes(nodos: Iterable[str], adj: Mapping[str, set]) -> list[list[str]]:
    """Componentes conexos de `nodos` con las aristas `adj`, ordenados (mayor primero; desempate por id)."""
    return _componentes(set(nodos), adj)


def _componentes(nodos: set, adj: Mapping[str, set]) -> list[list[str]]:
    vistos, out = set(), []
    for n in sorted(nodos):
        if n in vistos:
            continue
        pila, comp = [n], []
        vistos.add(n)
        while pila:
            x = pila.pop()
            comp.append(x)
            for y in adj.get(x, ()):
                if y in nodos and y not in vistos:
                    vistos.add(y)
                    pila.append(y)
        out.append(sorted(comp))
    return sorted(out, key=lambda c: (-len(c), c[0]))


def validar(secciones: Iterable[SeccionEntrada], nodos: Mapping[str, object],
            aristas: Iterable[tuple[str, str]]) -> dict:
    """Valida lo que recibe la formación: secciones de la geometría, nodos del grafo (id -> población) y aristas
    (con los enlaces declarados). Devuelve el informe o lanza ErrorEntrada con el primer código, en el orden de
    CODIGOS (sin población antes que sin geometría antes que municipio no conexo)."""
    secs = list(secciones)
    ids = {s.id for s in secs}
    sin_nodo = sorted(i for i in ids if i not in nodos)
    sin_pob = sorted(i for i in ids if i in nodos and not _poblacion_valida(nodos[i]))
    if sin_nodo or sin_pob:
        raise ErrorEntrada(POBLACION_FALTA, f"{len(sin_nodo)} secciones sin nodo en el grafo y {len(sin_pob)} con "
                                            f"población ausente o no entera", sin_nodo + sin_pob)
    sin_sec = sorted(str(i) for i in nodos if str(i) not in ids)
    vacias = sorted(s.id for s in secs if not s.geometria)
    if sin_sec or vacias:
        raise ErrorEntrada(SIN_GEOMETRIA, f"{len(sin_sec)} nodos del grafo sin sección y {len(vacias)} secciones con "
                                          f"geometría nula o vacía", sin_sec + vacias)
    adj = defaultdict(set)
    for u, v in aristas:
        u, v = str(u), str(v)
        if u in ids and v in ids and u != v:
            adj[u].add(v)
            adj[v].add(u)
    mun = defaultdict(set)
    for s in secs:
        mun[s.municipio].add(s.id)
    partidos = {}
    for m in sorted(mun):
        cs = _componentes(mun[m], adj)
        if len(cs) > 1:
            partidos[m] = [len(c) for c in cs]
    if partidos:
        ej = [f"{m}:{v}" for m, v in partidos.items()]
        raise ErrorEntrada(MUNICIPIO_NO_CONEXO, f"{len(partidos)} municipios con trozos separados que ningún enlace "
                                                f"declarado une (secciones por trozo)", ej)
    return {"version": VERSION, "secciones": len(ids), "municipios": len(mun), "codigos": [],
            "tratamiento": dict(TRATAMIENTO)}


# --- ENTRADA_CODIGO_CAMBIADO ---------------------------------------------------------------------------------------

@dataclass(frozen=True)
class TablaEquivalencias:
    """Filas 1:1 (código de la edición de la población -> código de la edición del seccionado) de una tabla oficial
    con fuente y sha256 comprobado. Solo las filas 1:1 renombran: una sección contenida o partida no es un cambio de
    código sino de límite, y para."""
    ruta: str
    sha256: str
    uno_a_uno: tuple[tuple[str, str], ...]


def cargar_tabla_equivalencias(ruta_json: str | Path, raiz: str | Path = ".", *, columna_origen: str,
                               columna_destino: str, columna_tipo: str = "tipo", tipo_1a1: str = "1:1"
                               ) -> TablaEquivalencias:
    """Lee el JSON de la tabla (`csv.ruta`, `csv.sha256`, `fuentes`) y su CSV; falla si el sha256 no coincide o si
    no declara fuentes. Devuelve solo las filas 1:1."""
    raiz = Path(raiz)
    meta = json.loads((raiz / ruta_json).read_text(encoding="utf-8"))
    c = meta.get("csv") or {}
    if not c.get("ruta") or not c.get("sha256") or not meta.get("fuentes"):
        raise ErrorEntrada(CODIGO_CAMBIADO, f"tabla de equivalencias sin csv.ruta, csv.sha256 o fuentes: {ruta_json}")
    datos = (raiz / c["ruta"]).read_bytes()
    real = hashlib.sha256(datos).hexdigest()
    if real != c["sha256"]:
        raise ErrorEntrada(CODIGO_CAMBIADO, f"sha256 de {c['ruta']} = {real[:12]}…, la tabla declara "
                                            f"{str(c['sha256'])[:12]}…")
    filas = csv.DictReader(io.StringIO(datos.decode("utf-8-sig")))
    pares = sorted({(str(r[columna_origen]), str(r[columna_destino])) for r in filas
                    if str(r.get(columna_tipo, "")).strip() == tipo_1a1})
    return TablaEquivalencias(ruta=str(c["ruta"]), sha256=real, uno_a_uno=tuple(pares))


def reconciliar_codigos(ids_poblacion: Iterable[str], ids_geometria: Iterable[str],
                        tabla: TablaEquivalencias | None) -> dict[str, str]:
    """Renombra las secciones de la población sin geometría con la tabla. Devuelve {código viejo: código nuevo}
    (vacío si no hay ninguna). Para con ENTRADA_CODIGO_CAMBIADO si alguna no está en la tabla 1:1, si su destino no
    tiene geometría o si dos orígenes (o un origen y una sección que ya tiene población) acaban en el mismo destino."""
    pob, geo = {str(i) for i in ids_poblacion}, {str(i) for i in ids_geometria}
    huerfanas = sorted(pob - geo)
    if not huerfanas:
        return {}
    mapa = {}
    if tabla is not None:
        destinos = defaultdict(set)
        for a, b in tabla.uno_a_uno:
            destinos[a].add(b)
        mapa = {a: next(iter(destinos[a])) for a in huerfanas if len(destinos.get(a, ())) == 1}
    sin = [a for a in huerfanas if a not in mapa]
    if sin:
        fuente = f"la tabla {tabla.ruta} (sha256 {tabla.sha256[:12]}…)" if tabla else "ninguna tabla declarada"
        raise ErrorEntrada(CODIGO_CAMBIADO, f"{len(sin)} secciones de la población sin geometría y sin fila 1:1 en "
                                            f"{fuente}", sin)
    fuera = sorted(a for a, b in mapa.items() if b not in geo)
    if fuera:
        raise ErrorEntrada(CODIGO_CAMBIADO, f"{len(fuera)} equivalencias 1:1 apuntan a secciones sin geometría",
                           [f"{a}->{mapa[a]}" for a in fuera])
    cuenta = defaultdict(list)
    for a, b in mapa.items():
        cuenta[b].append(a)
    choques = sorted(b for b, orig in cuenta.items() if len(orig) > 1 or b in pob)
    if choques:
        raise ErrorEntrada(CODIGO_CAMBIADO, f"{len(choques)} secciones recibirían dos poblaciones",
                           [f"{cuenta[b]}->{b}" for b in choques])
    return dict(sorted(mapa.items()))


# --- ENTRADA_HUECO (P31) -------------------------------------------------------------------------------------------

def enlaces_hueco(componentes: Iterable[Iterable[str]], candidatos: Iterable[tuple[str, str, float]],
                  tolerancia_m: float) -> list[dict]:
    """Bosque mínimo de huecos: une los componentes de un ámbito por los pares de secciones (u, v, distancia en m)
    más cortos con distancia ≤ tolerancia, en orden (distancia, u, v). Solo une componentes distintos: un ámbito ya
    conexo no recibe ninguna arista. Lo que siga partido se queda como está (lo juzga quien llama)."""
    if not (isinstance(tolerancia_m, (int, float)) and tolerancia_m > 0):
        raise ValueError("tolerancia_m debe ser > 0")
    comp = {}
    for i, c in enumerate(componentes):
        for n in c:
            comp[str(n)] = i
    padre = {i: i for i in set(comp.values())}

    def raiz(i):
        while padre[i] != i:
            padre[i] = padre[padre[i]]
            i = padre[i]
        return i

    out = []
    for u, v, d in sorted(((min(str(a), str(b)), max(str(a), str(b)), float(d)) for a, b, d in candidatos),
                          key=lambda t: (t[2], t[0], t[1])):
        if d > tolerancia_m or u not in comp or v not in comp:
            continue
        ru, rv = raiz(comp[u]), raiz(comp[v])
        if ru == rv:
            continue
        padre[max(ru, rv)] = min(ru, rv)
        out.append({"u": u, "v": v, "edge_type": "cartographic_gap", "gap_m": round(d, 3),
                    "reason": f"normalización geométrica: hueco de {d:.0f} m ≤ tolerancia {tolerancia_m:g} m",
                    "source": f"deslinde.entradas {VERSION} ({HUECO})"})
    return out


def normalizar_huecos(geometrias: Mapping[str, object], provincia: Mapping[str, str], aristas: Iterable[tuple],
                      tolerancia_m: float) -> list[dict]:
    """P31 (para M02, sin conectar todavía: T-666c). Por provincia, une los componentes del grafo (aristas
    geométricas + pasarelas aceptadas) por los huecos más cortos ≤ tolerancia_m entre geometrías en un CRS métrico
    (enlaces_hueco). Una provincia conexa no recibe ninguna arista. `geometrias`: id -> geometría shapely."""
    from shapely import STRtree  # noqa: PLC0415  (solo quien normaliza necesita shapely)

    adj = defaultdict(set)
    for a in aristas:
        u, v = str(a[0]), str(a[1])
        adj[u].add(v)
        adj[v].add(u)
    por_prov = defaultdict(set)
    for uid, pv in provincia.items():
        por_prov[str(pv)].add(str(uid))
    out: list[dict] = []
    for prov in sorted(por_prov):
        comps = componentes(por_prov[prov], adj)
        if len(comps) < 2:
            continue
        ids = sorted(por_prov[prov])
        comp_de = {n: i for i, c in enumerate(comps) for n in c}
        arbol = STRtree([geometrias[i] for i in ids])
        candidatos = []
        for a in ids:
            for j in arbol.query(geometrias[a], predicate="dwithin", distance=float(tolerancia_m)):
                b = ids[int(j)]
                if a < b and comp_de[a] != comp_de[b]:
                    candidatos.append((a, b, float(geometrias[a].distance(geometrias[b]))))
        for e in enlaces_hueco(comps, candidatos, float(tolerancia_m)):
            out.append({**e, "admin_scope": f"province:{prov}"})
    return out
