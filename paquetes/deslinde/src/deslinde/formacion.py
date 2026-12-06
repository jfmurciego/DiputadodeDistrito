#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: Deslinde — formación global exacta (OR-Tools CP-SAT): reparto de los municipios partidos y agrupación de
  sus vecinos a la vez, o certificado de infactibilidad
VERSIÓN: 1.2.0
NOMBRE DE VERSIÓN: Formación global con escalera D-268 y modelo 2.0 · Deslinde 1.7
FECHA: 2026-12-02
ESTADO: candidato (Deslinde 1.4, T-666)
CAMBIOS: 1.2.0 (T-666b, D-268) — modelo 2.0: hasta dos trozos mixtos por municipio partido (contrato con
  max_mixed_districts_per_split_municipality = 2, o peldaño ④): un nodo gemelo «m#2» opcional en el nivel 1 (otro
  distrito, disciplina j + trozos, cota de tránsito propia) y trozos disjuntos en el nivel 2 (el segundo es «:R2»);
  sin gemelos el modelo es el 1.0 tal cual. Escalera (formar(..., escalera=True)): ① enclave bajo el suelo → su
  distrito exento de suelo; ② indivisible sobre el techo → su distrito exento de techo; ante «reparto global», ①
  y ② según lo que contiene el núcleo (T-666d, criterio del planificador: ① si contiene un enclave bajo el suelo, ②
  si contiene una unidad indivisible sobre el techo; prueba local de hojas de un mismo indivisible que con él pasan
  del techo), y si no se aplican o no resuelven, con esa evidencia, ③ partir el indivisible más pequeño junto a la zona del certificado que hace factible el nivel 1 (o que lo hace con
  su segundo mixto) y ④ segundo mixto en el partido de la zona. Un peldaño solo con el certificado del anterior y
  solo en su unidad; cada uso queda en el informe (`escalera`) y en el certificado. `validar` acepta esas
  relajaciones, y solo esas. Sin escalera (por defecto), nada cambia.
  1.1.0 (T-666b, D-266 punto 2) — islas: admite las exenciones por partición (suelo: todos los distritos de la
  partición; techo: solo con un distrito, D-83) en lugar de dar FormacionError; un componente de un distrito se
  resuelve sin modelo (el distrito es el componente entero) o da el certificado aritmético de su clase
  (deslinde.componentes); las exenciones municipales se comparan por el código INE de 5 cifras también cuando el
  municipio lleva la partición («35012:35-C01»). Las instancias sin exenciones por partición no cambian.
  1.0.0 — fichero nuevo.
MOTIVO: T-666 (D-265, D-266, D-267): la formación por etapas fija los núcleos de cada municipio partido sin mirar a
  los vecinos y se atasca (Madrid 2025: resto de Leganés encerrado; Málaga 2025: Fuengirola con Benalmádena sobre el
  techo). Cada atasco se resolvía con un parche por territorio; esta versión los sustituye por un modelo exacto.
ANTERIOR: legacy/paquetes/deslinde/formacion_v1.1.0_20261202.py
QUÉ HACE: formar(secciones, aristas, reglas) -> Resultado, por provincia y con las reglas de hoy, sin relajar nada:
  K y cuota de la provincia, suelo y techo, exenciones de suelo declaradas, atomicidad (municipio entero hasta el
  límite de atomicidad), disciplina municipal (entre ⌈P/techo⌉ y ⌈P/media⌉ distritos, máximo de mixtos del contrato),
  contigüidad (grafo de secciones con los enlaces declarados) y provincia única.
  Paso 0 (prueba local): un municipio indivisible bajo el suelo que no completa distrito con ningún conjunto conexo de
    vecinos indivisibles sin pasar del techo, y sin municipio partido al alcance → certificado «enclave bajo el suelo».
    Un municipio indivisible sobre el techo → certificado «indivisible sobre el techo».
  Nivel 1 (municipios): cada municipio indivisible va a un distrito abierto; cada municipio partido recibe cuántos
    distritos propios tiene (j), si tiene trozo mixto, en qué distrito y con cuánta población. Contigüidad por árbol
    padre/nivel (como deslinde.exacto). Es una RELAJACIÓN EXACTA del problema por secciones: todo plan válido por
    secciones da una solución del nivel 1; si el nivel 1 es infactible (sin cortes heurísticos), el problema también
    → certificado «global». Para construir se resuelve antes sobre bloques de municipios pequeños contiguos (grano
    0,5 y 0,25 de la media; una RESTRICCIÓN: sus soluciones son válidas con municipios) y después sin agrupar.
  Nivel 2 (secciones): por cada distrito abierto con trozos, un CP-SAT elige las secciones del trozo de cada municipio
    partido (conexo con el distrito, población en banda, resto del municipio entre j·suelo y j·techo). El resto se
    reparte en sus j distritos propios con `particionar` (el particionador de quien llama; por defecto, CP-SAT). Si el
    resto no se puede repartir, se prohíbe ese trozo; si el distrito no se realiza, se añade un corte al nivel 1
    (heurístico: desde ese momento una infactibilidad ya no es certificado) y se repite.
  El plan final se comprueba con el núcleo de reglas (deslinde.reglas.evaluar) antes de devolverlo.
  DETERMINISTA: 1 hilo, interleave_search, random_seed 0 y tope en tiempo DETERMINISTA de CP-SAT (nunca de reloj):
  misma entrada, mismo resultado. Presupuesto: tope por resolución (nivel 1, nivel 2, restos), iteraciones por grano y
  PRESUPUESTO determinista total por provincia y TOPE_RELOJ de seguridad (incluye el reparto de restos y el núcleo
  mínimo del certificado); agotar cualquiera da SIN_SOLUCION (nunca certificado ni otro plan). TOPE_RELOJ depende de
  la máquina (runner lento → SIN_SOLUCION donde otro da plan); el plan, cuando sale, no depende de ella.
  ALCANCE: disciplina municipal activa y uno o dos mixtos por municipio partido; si no, FormacionError
  («modelo no aplicable»): fuera de ellas un INFEASIBLE no sería un certificado válido.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Callable, Iterable, Mapping

VERSION = "1.2.0"
MODELO = "2.0.0"  # entra en el informe y en el certificado; sube si cambia la solución de una instancia
GRANOS = (Fraction(1, 2), Fraction(1, 4), Fraction(0))  # bloques de municipios pequeños (fracción de la media)
TIEMPO_NIVEL1 = 120.0  # tiempo determinista por resolución del nivel 1
TIEMPO_NIVEL2 = 30.0  # por distrito abierto con trozos
TIEMPO_RESTO = 60.0  # reparto por defecto del resto de un municipio partido
MAX_ITERACIONES = 12  # por grano
PRESUPUESTO = 3600.0  # tiempo determinista total de CP-SAT por provincia; agotarlo da SIN_SOLUCION (no certificado)
TOPE_RELOJ = 5400.0  # segundos de reloj por llamada a formar (seguridad: corta y da SIN_SOLUCION, nunca otro plan)
# TOPE_RELOJ (y TOPE_SONDA del adaptador de la formación) dependen de la MÁQUINA, no de la entrada: en un runner lento
# pueden dar SIN_SOLUCION (o conservar la formación rápida) donde otro da plan; nunca un certificado ni otro plan.
TOPE_ENUMERACION = 20000  # conjuntos explorados por municipio en la prueba local
HILOS = 1

ESQUEMA_CERTIFICADO = "deslinde-certificado-infactibilidad/1"
CLASES = {
    "enclave_bajo_suelo": "enclave bajo el suelo",
    "indivisible_sobre_techo": "unidad indivisible sobre el techo",
    "enclave_conjunto": "enclave conjunto bajo el suelo",  # T-666d: solo dentro de la escalera
    "global": "reparto global",
    # 1.1.0: clases aritméticas de un componente de un distrito (deslinde.componentes)
    "isla_menor_que_distrito": "isla menor que un distrito",
    "isla_indivisible_sobre_techo": "isla indivisible mayor que el techo",
    "isla_entre_suelo_y_techo": "isla entre suelo y techo",
}


class FormacionError(ValueError):
    """Entrada que la formación global no admite (fail-closed: nunca se rellena en silencio)."""


@dataclass(frozen=True)
class Seccion:
    id: str
    poblacion: int
    provincia: str
    municipio: str


@dataclass(frozen=True)
class ReglasFormacion:
    """Reglas de la formación, exactas (fracciones). `cuotas`: distritos por provincia (provincia única)."""
    objetivo: Fraction
    suelo: Fraction
    techo: Fraction
    limite_atomico: Fraction
    cuotas: tuple[tuple[str, int], ...]
    exentos_suelo: frozenset[str] = frozenset()
    max_mixtos: int = 1
    disciplina: bool = True
    exentas_suelo_particion: frozenset[str] = frozenset()  # 1.1.0: todos los distritos de la partición
    exentas_techo_particion: frozenset[str] = frozenset()  # 1.1.0: solo con un distrito (D-83)
    # 1.2.0 (escalera D-268): relajaciones con certificado, solo en las unidades del núcleo
    exentos_techo_mun: frozenset[str] = frozenset()  # peldaño ②: el distrito del municipio, sin techo
    divisibles: frozenset[str] = frozenset()  # peldaño ③: municipio indivisible que se permite partir
    mixtos_municipio: frozenset[str] = frozenset()  # peldaño ④: segundo distrito mixto en el municipio

    def mixtos_de(self, m: str) -> int:
        """Trozos mixtos que admite el municipio m (máximo del contrato o peldaño ④)."""
        return 2 if (self.max_mixtos >= 2 or m in self.mixtos_municipio) else 1

    def de_provincia(self, prov: str, municipios: Iterable[str]) -> "ReglasFormacion":
        """Reglas de una provincia (o partición): exentos de suelo los municipios declarados (por código INE de 5
        cifras, también con sufijo de partición) y todos si la partición está exenta; sin techo si lo está."""
        from dataclasses import replace  # noqa: PLC0415

        muns = set(municipios)
        ex = {m for m in muns if m in self.exentos_suelo or m.split(":")[0] in self.exentos_suelo}
        if prov in self.exentas_suelo_particion:
            ex = muns
        cambios = {"exentos_suelo": frozenset(ex)}
        return replace(self, **cambios)

    def rango(self, p: int) -> tuple[int, int]:
        """Distritos que puede tocar un municipio partido de población p (R012)."""
        if not self.disciplina or self.max_mixtos not in (1, 2):
            raise FormacionError("modelo no aplicable: solo con disciplina municipal y uno o dos mixtos por municipio")
        return max(1, math.ceil(Fraction(p) / self.techo)), max(1, math.ceil(Fraction(p) / self.objetivo))


@dataclass
class Resultado:
    estado: str  # PLAN | CERTIFICADO | SIN_SOLUCION | NO_APLICA
    plan: dict[str, int] = field(default_factory=dict)  # sección -> distrito (0..K-1, ordenado por provincia)
    unidad: dict[str, str] = field(default_factory=dict)  # sección -> <prov>:<mun>:M | :U<i> | :R
    cerrada: dict[str, bool] = field(default_factory=dict)  # sección -> distrito propio de un municipio partido
    informe: dict = field(default_factory=dict)
    certificado: dict | None = None
    motivo: str = ""


def reglas_desde_contrato(cfg: Mapping, poblacion_total: int, limite_atomico_ratio) -> ReglasFormacion:
    """Reglas de formación con la misma precedencia que el núcleo (Reglas.desde_contrato); falla si no aplica."""
    from .reglas import Criterio, Reglas  # noqa: PLC0415

    r = Reglas.desde_contrato(cfg, Criterio())
    if not r.provincia_unica or not r.cuotas:
        raise FormacionError("sin provincia única con cuotas por provincia")
    if r.campo_r012 != "municipio":
        raise FormacionError("unidades internas de partición (connected_internal_units)")
    # El modelo da a cada municipio partido UNA etiqueta (a lo sumo un trozo mixto) y acota sus distritos con la
    # disciplina municipal: fuera de esas reglas un INFEASIBLE no sería un certificado válido (fail-closed).
    if int(r.max_mixtos) not in (1, 2):  # 1.2.0: el modelo 2.0 admite dos trozos mixtos por municipio partido
        raise FormacionError(f"modelo no aplicable: max_mixed_districts_per_split_municipality={r.max_mixtos} > 2")
    if not r.disciplina_municipal:
        raise FormacionError("modelo no aplicable: require_municipality_discipline desactivada")
    objetivo, suelo, techo, _tol = r.limites(poblacion_total)
    return ReglasFormacion(objetivo=objetivo, suelo=suelo, techo=techo,
                           limite_atomico=objetivo * Fraction(str(limite_atomico_ratio)),
                           cuotas=tuple(r.cuotas), exentos_suelo=frozenset(r.exentos_municipio),
                           max_mixtos=int(r.max_mixtos), disciplina=bool(r.disciplina_municipal),
                           exentas_suelo_particion=frozenset(r.exentas_particion),
                           exentas_techo_particion=frozenset(r.exentas_techo))


# --------------------------------------------------------------------------- utilidades de grafo
def _componentes(nodos: Iterable, adj: Mapping) -> list[set]:
    resto, out = set(nodos), []
    for s in sorted(resto):
        if s not in resto:
            continue
        comp, pila = {s}, [s]
        resto.discard(s)
        while pila:
            u = pila.pop()
            for v in sorted(adj.get(u, ())):
                if v in resto:
                    resto.discard(v)
                    comp.add(v)
                    pila.append(v)
        out.append(comp)
    return out


def _conexo(nodos: Iterable, adj: Mapping) -> bool:
    nodos = set(nodos)
    return len(nodos) <= 1 or len(_componentes(nodos, {u: [v for v in adj.get(u, ()) if v in nodos] for u in nodos})) == 1


_CONSUMO = {"det": 0.0, "limite_reloj": None}  # tiempo determinista de la provincia y hora límite de reloj


class _TopeReloj(Exception):
    """Se agotó el tope de reloj: SIN_SOLUCION, nunca certificado."""


def _comprobar_reloj() -> None:
    import time  # noqa: PLC0415

    if _CONSUMO["limite_reloj"] is not None and time.monotonic() > _CONSUMO["limite_reloj"]:
        raise _TopeReloj()


def _resolver(modelo, tiempo: float):
    """Resuelve con la configuración reproducible y suma su tiempo determinista al consumo de la provincia."""
    _comprobar_reloj()
    s = _resolutor(tiempo)
    st = s.StatusName(s.Solve(modelo))
    _CONSUMO["det"] += float(s.ResponseProto().deterministic_time)
    return s, st


def _resolutor(tiempo: float):
    from ortools.sat.python import cp_model  # noqa: PLC0415

    s = cp_model.CpSolver()
    s.parameters.num_workers = HILOS
    s.parameters.interleave_search = True
    s.parameters.random_seed = 0
    s.parameters.max_deterministic_time = float(tiempo)
    return s


def _huella(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def _miles(n) -> str:
    return f"{int(n):,}".replace(",", ".")


# --------------------------------------------------------------------------- instancia de una provincia
class _Provincia:
    def __init__(self, prov: str, cuota: int, secciones: list[Seccion], adj_sec: Mapping[str, set],
                 metros: Mapping[tuple[str, str], float], reglas: ReglasFormacion, nombres: Mapping[str, str]):
        self.prov, self.cuota = prov, cuota
        self.reglas = reglas = reglas.de_provincia(prov, {s.municipio for s in secciones})
        self.secs = {s.id: s for s in secciones}
        self.adj_sec = {s: {v for v in adj_sec.get(s, ()) if v in self.secs} for s in self.secs}
        self.metros = metros
        self.nombres = nombres
        self.sec_mun: dict[str, set] = defaultdict(set)
        for s in secciones:
            self.sec_mun[s.municipio].add(s.id)
        self.P = {m: sum(self.secs[s].poblacion for s in ss) for m, ss in self.sec_mun.items()}
        self.mun = sorted(self.P)
        self.adj: dict[str, set] = defaultdict(set)
        self.borde: dict[tuple[str, str], float] = defaultdict(float)
        for u, vs in self.adj_sec.items():
            mu = self.secs[u].municipio
            for v in vs:
                mv = self.secs[v].municipio
                if mu != mv:
                    self.adj[mu].add(mv)
                    if u < v:
                        self.borde[tuple(sorted((mu, mv)))] += float(metros.get((u, v), metros.get((v, u), 1.0)) or 1.0)
        for m in self.mun:
            if not _conexo(self.sec_mun[m], self.adj_sec):
                raise FormacionError(f"municipio {m} no conexo en el grafo de la provincia {prov}")
        self.D = [m for m in self.mun if self.P[m] > reglas.limite_atomico or m in reglas.divisibles]
        self.A = [m for m in self.mun if m not in set(self.D)]
        self.rng = {m: reglas.rango(self.P[m]) for m in self.D}
        for m in reglas.divisibles & set(self.D):  # peldaño ③: al menos dos distritos posibles
            if self.P[m] <= reglas.limite_atomico:
                self.rng[m] = (self.rng[m][0], max(2, self.rng[m][1]))

    def nombre(self, m: str) -> str:
        return f"{self.nombres.get(m) or m} ({_miles(self.P[m])})" if m in self.P else str(m)

    # ------------------------------------------------------------------- paso 0: pruebas locales
    def prueba_local(self) -> dict | None:
        r = self.reglas
        for m in self.A:
            if self.P[m] > r.techo and m not in r.exentos_techo_mun:  # solo si el límite atómico supera el techo
                return {"clase": "indivisible_sobre_techo", "regla": "R-POB-TECHO", "zona": [m],
                        "prueba": {"tipo": "aritmetica", "poblacion": self.P[m], "techo": str(r.techo)},
                        "lectura": f"{self.nombre(m)} es indivisible y supera el techo de {_miles(math.floor(r.techo))}."}
        for m in self.A:
            if m in r.exentos_suelo or self.P[m] >= r.suelo:
                continue
            res = self._enclave(m)
            if res is not None:
                return res
        return None

    def _enclave(self, m: str) -> dict | None:
        """Busca un conjunto conexo de indivisibles con m de población en [suelo, techo] o que toque un municipio
        partido (que podría completar el distrito). Si la búsqueda termina sin hallarlo: certificado."""
        r, D = self.reglas, set(self.D)
        techo = r.techo
        vistos, pila, explorados = set(), [frozenset([m])], 0
        while pila:
            S = pila.pop()
            if S in vistos:
                continue
            vistos.add(S)
            explorados += 1
            if explorados > TOPE_ENUMERACION:
                return None
            p = sum(self.P[a] for a in S)
            vec = {b for a in S for b in self.adj[a]} - S
            if (r.suelo <= p) or any(a in r.exentos_suelo for a in S) or (vec & D):
                return None
            for b in sorted(vec):
                if p + self.P[b] <= techo:
                    pila.append(S | {b})
        vecinos = sorted(self.adj[m])
        detalle = ", ".join(self.nombre(b) for b in vecinos)
        return {"clase": "enclave_bajo_suelo", "regla": "R-POB-SUELO", "zona": [m] + vecinos,
                "prueba": {"tipo": "enumeracion_local", "conjuntos": len(vistos), "suelo": str(r.suelo),
                           "techo": str(techo)},
                "lectura": (f"{self.nombre(m)} está bajo el suelo ({_miles(math.ceil(r.suelo))}) y solo linda con "
                            f"{detalle}, indivisibles; ningún conjunto conexo con ellos llega al suelo sin pasar del "
                            f"techo ({_miles(math.floor(techo))}).")}

    def enclaves_conjuntos(self) -> list[dict]:
        """T-666d (D-268, criterio del planificador). Unidades del núcleo de un «reparto global» que dan ① o ②, con
        prueba aritmética local. Las «hojas» de un indivisible h (indivisibles bajo el suelo, no exentos, cuyo único
        vecino es h) no llegan al suelo solas: todas van en el distrito de h (un trozo de un partido en ese distrito
        solo suma). Si las hojas con h pasan del techo (ninguna exenta de techo), cada hoja es un enclave bajo el suelo
        (①) y {h + hojas} una unidad indivisible sobre el techo (②, en el distrito de h). Caso: Águilas y Puerto
        Lumbreras, que solo lindan con Lorca. Hojas por población descendente (la primera, la más poblada: su distrito
        exento es el que menos se aparta del suelo)."""
        r, D = self.reglas, set(self.D)
        hojas: dict[str, list[str]] = defaultdict(list)
        for m in self.A:
            if self.P[m] < r.suelo and m not in r.exentos_suelo and len(self.adj[m]) == 1:
                hojas[next(iter(self.adj[m]))].append(m)
        grupos = []
        for h in sorted(hojas):
            hs = sorted(hojas[h], key=lambda z: (-self.P[z], z))
            if h in D or len(hs) < 2 or ({h, *hs} & r.exentos_techo_mun):
                continue
            p = self.P[h] + sum(self.P[a] for a in hs)
            if p <= r.techo:
                continue
            grupos.append({"clase": "enclave_conjunto", "regla": "R-POB-SUELO+R-POB-TECHO", "zona": hs + [h],
                           "hojas": hs, "comun": h,
                           "prueba": {"tipo": "aritmetica_local", "comun": h, "poblacion": p, "suelo": str(r.suelo),
                                      "techo": str(r.techo)},
                           "lectura": (f"{', '.join(self.nombre(a) for a in hs)} están bajo el suelo "
                                       f"({_miles(math.ceil(r.suelo))}) y solo lindan con {self.nombre(h)}, "
                                       f"indivisible: irían todos en su distrito ({_miles(p)}), que pasaría del techo "
                                       f"({_miles(math.floor(r.techo))}).")})
        return grupos

    # ------------------------------------------------------------------- bloques (restricción para construir)
    def bloques(self, grano: Fraction) -> tuple[dict[str, str], dict[str, list[str]]]:
        """Agrupa municipios indivisibles pequeños contiguos en bloques de población ≤ grano·media (determinista)."""
        grupo = {m: m for m in self.mun}
        miembros = {m: [m] for m in self.mun}
        if grano <= 0:
            return grupo, miembros
        tope = grano * self.reglas.objetivo
        pg = dict(self.P)
        D, EX = set(self.D), self.reglas.exentos_suelo
        cambio = True
        while cambio:
            cambio = False
            for m in sorted(miembros, key=lambda z: (pg[z], z)):
                if m not in miembros or m in D or pg[m] >= tope or m in EX:
                    continue
                vec = sorted({grupo[b] for a in miembros[m] for b in self.adj[a]} - {m}, key=lambda z: (pg[z], z))
                vec = [v for v in vec if v not in D and v not in EX and pg[v] + pg[m] <= tope]
                if not vec:
                    continue
                v = vec[0]
                for a in miembros[m]:
                    grupo[a] = v
                miembros[v] += miembros.pop(m)
                pg[v] += pg.pop(m)
                cambio = True
        return grupo, {g: sorted(ms) for g, ms in miembros.items()}


# --------------------------------------------------------------------------- nivel 1
class _Nivel1:
    """Modelo por municipios (o bloques). Variables: etiqueta de distrito abierto por nodo (los partidos pueden no
    tener trozo: etiqueta L), j por municipio partido y población del trozo."""

    def __init__(self, pv: _Provincia, grano: Fraction, familias: bool = False):
        from ortools.sat.python import cp_model  # noqa: PLC0415

        self.cp, self.pv = cp_model, pv
        r = pv.reglas
        self.grupo, self.miembros = pv.bloques(grano)
        nodos = sorted(self.miembros)
        self.nodos, self.idx = nodos, {a: i for i, a in enumerate(nodos)}
        P = {g: sum(pv.P[a] for a in ms) for g, ms in self.miembros.items()}
        self.Pn = P
        adj = defaultdict(set)
        for a in pv.mun:
            for b in pv.adj[a]:
                ga, gb = self.grupo[a], self.grupo[b]
                if ga != gb:
                    adj[ga].add(gb)
        D = [g for g in nodos if g in pv.rng]
        self.D, self.A = D, [g for g in nodos if g not in pv.rng]
        EX = {g for g in nodos if set(self.miembros[g]) & r.exentos_suelo}
        EXT = {g for g in nodos if set(self.miembros[g]) & r.exentos_techo_mun}  # peldaño ②
        # modelo 2.0: gemelo «m#2» de cada partido que admite un segundo trozo mixto (solo si lo admite: sin gemelos,
        # el modelo es el 1.0 tal cual)
        self.gemelo = {f"{m}#2": m for m in D if r.mixtos_de(m) >= 2}
        T = sorted(self.gemelo)
        self.T = T
        base_adj = {a: set(v) for a, v in adj.items()}
        gem_de = {m: t for t, m in self.gemelo.items()}
        for t in T:
            m = self.gemelo[t]
            nodos.append(t)
            P[t] = P[m]
            self.miembros[t] = []
            self.grupo[t] = t
            if m in EX:
                EX.add(t)
        for t in T:  # adyacencia simétrica: el gemelo linda con los vecinos de m y con sus gemelos
            for b in base_adj.get(self.gemelo[t], ()):
                for v in ([b, gem_de[b]] if b in gem_de else [b]):
                    adj[t].add(v)
                    adj[v].add(t)
        if T:
            self.nodos, self.idx = nodos, {a: i for i, a in enumerate(nodos)}
        OPT = set(pv.rng) | set(T)  # nodos que pueden no tener trozo (etiqueta L)
        L = max(1, pv.cuota - sum(lo - 1 for lo, _ in (pv.rng[m] for m in D)))
        L = min(L, len(nodos))
        self.L = L
        N = len(nodos)
        fl, cp_ = math.ceil(r.suelo), math.floor(r.techo)
        M = self.m = cp_model.CpModel()
        self.fam = {}
        if familias:  # interruptores por familia de reglas, para el núcleo del certificado
            for f in ("cuota", "suelo", "techo", "disciplina", "contiguidad", "mixtos"):
                self.fam[f] = M.NewBoolVar(f"fam_{f}")

        def si(f):
            return [self.fam[f]] if f in self.fam else []

        x = self.x = {}
        lab = self.lab = {}
        NONE = L
        for a in nodos:
            ks = range(L + 1) if a in OPT else range(L)
            for k in ks:
                x[a, k] = M.NewBoolVar("")
            M.AddExactlyOne([x[a, k] for k in ks])
            lab[a] = M.NewIntVar(0, NONE if a in OPT else L - 1, "")
            M.Add(lab[a] == sum(k * x[a, k] for k in ks))
        rr = self.r = {(m, k): M.NewIntVar(0, P[m], "") for m in D + T for k in range(L)}
        gem = {m: t for t, m in self.gemelo.items()}
        j = self.j = {m: M.NewIntVar(max(0, pv.rng[m][0] - 1), pv.rng[m][1], "") for m in D}
        used = self.used = [M.NewBoolVar("") for _ in range(L)]
        for m in D:
            for k in range(L):
                M.Add(rr[m, k] <= P[m] * x[m, k])
                M.Add(rr[m, k] >= x[m, k])
            rest = P[m] - sum(rr[m, k] for k in range(L))
            if m in gem:
                rest = rest - sum(rr[gem[m], k] for k in range(L))
            M.Add(rest >= (0 if m in EX else fl) * j[m]).OnlyEnforceIf(si("suelo"))
            M.Add(rest <= cp_ * j[m]).OnlyEnforceIf(si("techo"))
            dm = j[m] + (1 - x[m, NONE])
            if m in gem:
                dm = dm + (1 - x[gem[m], NONE])
            M.Add(dm >= pv.rng[m][0]).OnlyEnforceIf(si("disciplina"))
            M.Add(dm <= pv.rng[m][1]).OnlyEnforceIf(si("disciplina"))
            M.Add(sum(x[m, k] for k in range(L)) <= r.max_mixtos).OnlyEnforceIf(si("mixtos"))
        for t in T:  # el gemelo: trozo propio, solo si m tiene trozo, en un distrito posterior al de m
            m = self.gemelo[t]
            for k in range(L):
                M.Add(rr[t, k] <= P[t] * x[t, k])
                M.Add(rr[t, k] >= x[t, k])
            M.AddImplication(x[t, NONE].Not(), x[m, NONE].Not())
            M.Add(lab[m] < lab[t]).OnlyEnforceIf(x[t, NONE].Not())
        M.Add(sum(j.values()) + sum(used) == pv.cuota).OnlyEnforceIf(si("cuota"))
        root, pos = {}, []
        self.pob = []
        for k in range(L):
            pk = sum(P[a] * x[a, k] for a in self.A) + sum(rr[m, k] for m in D)
            if T:
                pk = pk + sum(rr[t, k] for t in T)
            self.pob.append(pk)
            ex = [x[a, k] for a in nodos if a in EX]
            if ex:
                e_ = M.NewBoolVar("")
                M.AddMaxEquality(e_, ex)
                M.Add(pk >= fl).OnlyEnforceIf([used[k], e_.Not()] + si("suelo"))
            else:
                M.Add(pk >= fl).OnlyEnforceIf([used[k]] + si("suelo"))
            ext = [x[a, k] for a in nodos if a in EXT]
            if ext:  # peldaño ②: el distrito del municipio exento no tiene techo
                t_ = M.NewBoolVar("")
                M.AddMaxEquality(t_, ext)
                M.Add(pk <= cp_).OnlyEnforceIf([t_.Not()] + si("techo"))
            else:
                M.Add(pk <= cp_).OnlyEnforceIf(si("techo"))
            for a in nodos:
                M.AddImplication(x[a, k], used[k])
                root[a, k] = M.NewBoolVar("")
                M.AddImplication(root[a, k], x[a, k])
            M.Add(sum(root[a, k] for a in nodos) == used[k])
            pvk = M.NewIntVar(0, N, "")
            M.Add(pvk == sum(self.idx[a] * root[a, k] for a in nodos) + N * (1 - used[k]))
            for a in nodos:
                M.Add(pvk <= self.idx[a]).OnlyEnforceIf(x[a, k])
            pos.append(pvk)
        for k in range(L - 1):
            M.Add(pos[k] < pos[k + 1]).OnlyEnforceIf(used[k + 1])
            M.AddImplication(used[k + 1], used[k])
        nivel = {a: M.NewIntVar(0, N - 1, "") for a in nodos}
        self.pa = {}
        for a in nodos:
            padres = []
            for b in sorted(adj[a]):
                pa = self.pa[a, b] = M.NewBoolVar("")
                M.Add(lab[a] == lab[b]).OnlyEnforceIf(pa)
                M.Add(nivel[a] >= nivel[b] + 1).OnlyEnforceIf(pa)
                if a in OPT:
                    M.AddImplication(pa, x[a, NONE].Not())
                padres.append(pa)
            fuera = [x[a, NONE]] if a in OPT else []
            if "contiguidad" in self.fam:
                # sin la familia, cada nodo puede ser «raíz libre» (relaja la contigüidad)
                libre = M.NewBoolVar("")
                M.AddImplication(self.fam["contiguidad"], libre.Not())
                M.AddExactlyOne(padres + [root[a, k] for k in range(L)] + fuera + [libre])
            else:
                M.AddExactlyOne(padres + [root[a, k] for k in range(L)] + fuera)
        # tránsito (válido): si el árbol enlaza el trozo de m con los vecinos a y b, el trozo contiene un camino de
        # secciones de m entre ambos contactos: su población es al menos la del camino más ligero
        for m in D + T:
            base = self.gemelo.get(m, m)
            vec = sorted(adj[m])
            if not vec:
                continue
            arista = {}
            for a in vec:
                e = M.NewBoolVar("")
                M.AddMaxEquality(e, [self.pa[m, a], self.pa[a, m]])
                arista[a] = e
            c = self._caminos(base, [self.gemelo.get(a, a) for a in vec]) if T else self._caminos(m, vec)
            if T:
                c = {(a, b): c[self.gemelo.get(a, a), self.gemelo.get(b, b)] for a in vec for b in vec}
            rm = sum(rr[m, k] for k in range(L))
            for a in vec:
                M.Add(rm >= c[a, a]).OnlyEnforceIf([arista[a]] + si("contiguidad"))
            for i, a in enumerate(vec):
                for b in vec[i + 1:]:
                    if c[a, b] > c[a, a] and c[a, b] > c[b, b]:
                        M.Add(rm >= c[a, b]).OnlyEnforceIf([arista[a], arista[b]] + si("contiguidad"))
        self.cortes = 0

    def _caminos(self, m: str, vec: list[str]) -> dict:
        """c[a, b]: población mínima de un camino de secciones de m entre su contacto con a y su contacto con b
        (c[a, a]: la sección de contacto más ligera). Dijkstra con peso en el nodo."""
        import heapq  # noqa: PLC0415

        pv = self.pv
        secs = pv.sec_mun[m]
        contacto = {a: sorted(s for s in secs for v in pv.adj_sec[s] if self.grupo.get(pv.secs[v].municipio) == a)
                    for a in vec}
        c = {}
        for a in vec:
            dist = {s: pv.secs[s].poblacion for s in contacto[a]}
            cola = [(d, s) for s, d in sorted(dist.items())]
            heapq.heapify(cola)
            while cola:
                d, s = heapq.heappop(cola)
                if d > dist[s]:
                    continue
                for v in pv.adj_sec[s]:
                    if v in secs:
                        nd = d + pv.secs[v].poblacion
                        if nd < dist.get(v, 1 << 62):
                            dist[v] = nd
                            heapq.heappush(cola, (nd, v))
            for b in vec:
                c[a, b] = min((dist[s] for s in contacto[b] if s in dist), default=pv.P[m])
        return c

    def prohibir(self, m: str, k: int, miembros: list[str], jv: int) -> None:
        """Corte heurístico: el trozo de m no puede volver a ir con exactamente estos nodos y este j."""
        x, M = self.x, self.m
        jb = M.NewBoolVar("")
        jm = self.j[self.gemelo.get(m, m)]
        M.Add(jm == jv).OnlyEnforceIf(jb)
        M.Add(jm != jv).OnlyEnforceIf(jb.Not())
        mset = set(miembros)
        for kk in range(self.L):
            lits = [x[m, kk].Not(), jb.Not()]
            lits += [x[a, kk].Not() if a in mset else x[a, kk] for a in self.nodos if a != m]
            M.AddBoolOr(lits)
        self.cortes += 1

    def resolver(self, tiempo: float):
        return _resolver(self.m, tiempo)

    def solucion(self, s) -> dict:
        """Distritos abiertos: {k: {"atomicos": [municipios], "trozos": {m: r}}}; j por municipio partido."""
        L, pv = self.L, self.pv
        abiertos = {}
        for k in range(L):
            if not s.Value(self.used[k]):
                continue
            at = sorted(a for g in self.A if s.Value(self.x[g, k]) for a in self.miembros[g])
            tr = {m: int(s.Value(self.r[m, k])) for m in self.D if s.Value(self.x[m, k])}
            nodo = {m: m for m in tr}
            for t in self.T:  # segundo trozo (modelo 2.0): mismo municipio, otro distrito
                if s.Value(self.x[t, k]):
                    tr[self.gemelo[t]] = int(s.Value(self.r[t, k]))
                    nodo[self.gemelo[t]] = t
            abiertos[k] = {"atomicos": at, "trozos": tr, "nodo": nodo}
        return {"abiertos": abiertos, "j": {m: int(s.Value(self.j[m])) for m in self.D}}


# --------------------------------------------------------------------------- nivel 2
def _particionar_cpsat(nodos: set, j: int, adj: Mapping, pesos: Mapping, suelo: Fraction, techo: Fraction,
                       suelo_exento: bool = False) -> list[set] | None:
    """Reparto por defecto del resto de un municipio partido en j distritos conexos en banda (CP-SAT, árbol)."""
    from ortools.sat.python import cp_model  # noqa: PLC0415

    nodos = sorted(nodos)
    if j == 0:
        return [] if not nodos else None
    if j == 1:
        p = sum(pesos[n] for n in nodos)
        ok = (suelo_exento or p >= suelo) and p <= techo and _conexo(nodos, adj)
        return [set(nodos)] if ok else None
    idx = {n: i for i, n in enumerate(nodos)}
    M = cp_model.CpModel()
    x = {(n, k): M.NewBoolVar("") for n in nodos for k in range(j)}
    lab = {n: M.NewIntVar(0, j - 1, "") for n in nodos}
    for n in nodos:
        M.AddExactlyOne([x[n, k] for k in range(j)])
        M.Add(lab[n] == sum(k * x[n, k] for k in range(j)))
    root = {(n, k): M.NewBoolVar("") for n in nodos for k in range(j)}
    pos = []
    for k in range(j):
        pk = sum(pesos[n] * x[n, k] for n in nodos)
        if not suelo_exento:
            M.Add(pk >= math.ceil(suelo))
        M.Add(pk <= math.floor(techo))
        M.AddExactlyOne([root[n, k] for n in nodos])
        pv = M.NewIntVar(0, len(nodos), "")
        M.Add(pv == sum(idx[n] * root[n, k] for n in nodos))
        for n in nodos:
            M.AddImplication(root[n, k], x[n, k])
            M.Add(pv <= idx[n]).OnlyEnforceIf(x[n, k])
        pos.append(pv)
    for k in range(j - 1):
        M.Add(pos[k] < pos[k + 1])
    nivel = {n: M.NewIntVar(0, len(nodos) - 1, "") for n in nodos}
    for n in nodos:
        padres = []
        for v in sorted(adj.get(n, ())):
            if v not in idx:
                continue
            pa = M.NewBoolVar("")
            M.Add(lab[n] == lab[v]).OnlyEnforceIf(pa)
            M.Add(nivel[n] >= nivel[v] + 1).OnlyEnforceIf(pa)
            padres.append(pa)
        M.AddExactlyOne(padres + [root[n, k] for k in range(j)])
    s, st = _resolver(M, TIEMPO_RESTO)
    if st not in ("OPTIMAL", "FEASIBLE"):
        return None
    return [{n for n in nodos if s.Value(x[n, k])} for k in range(j)]


class _Nivel2:
    """Trozos de los municipios partidos de un distrito abierto, por secciones."""

    def __init__(self, pv: _Provincia, atomicos: list[str], trozos: Mapping[str, int], j: Mapping[str, int],
                 excluir: Mapping[str, set] | None = None, pendiente: Mapping[str, int] | None = None):
        """`excluir`: secciones de cada partido ya usadas por otro trozo suyo (modelo 2.0); `pendiente`: población
        de los trozos suyos que faltan por realizar (cuenta fuera del resto)."""
        from ortools.sat.python import cp_model  # noqa: PLC0415

        r = pv.reglas
        excluir, pendiente = excluir or {}, pendiente or {}
        self.pv, self.atomicos, self.D = pv, list(atomicos), sorted(trozos)
        exento = bool((set(atomicos) | set(trozos)) & r.exentos_suelo)
        fl = 0 if exento else math.ceil(r.suelo)
        cp_ = math.floor(r.techo)
        if (set(atomicos) | set(trozos)) & r.exentos_techo_mun:  # peldaño ②
            cp_ = sum(pv.P.values())
        p_at = sum(pv.P[a] for a in atomicos)
        holgura = cp_ - p_at
        # candidatas: secciones de cada partido a distancia-población ≤ holgura de la frontera con el distrito
        presentes = set(atomicos) | set(trozos)
        cand = {}
        for m in self.D:
            secs = pv.sec_mun[m] - set(excluir.get(m, ()))
            frontera = sorted(s for s in secs for v in pv.adj_sec[s] if pv.secs[v].municipio in presentes - {m})
            dist = {s: pv.secs[s].poblacion for s in frontera}
            orden = sorted(frontera, key=lambda s: (dist[s], s))
            import heapq  # noqa: PLC0415
            cola = [(dist[s], s) for s in orden]
            heapq.heapify(cola)
            while cola:
                d, s = heapq.heappop(cola)
                if d > dist.get(s, 1 << 62) or d > holgura:
                    continue
                for v in sorted(pv.adj_sec[s]):
                    if v in secs:
                        nd = d + pv.secs[v].poblacion
                        if nd <= holgura and nd < dist.get(v, 1 << 62):
                            dist[v] = nd
                            heapq.heappush(cola, (nd, v))
            cand[m] = sorted(s for s, d in dist.items() if d <= holgura)
        self.cand = cand
        # nodos: un nodo por municipio entero del distrito y uno por sección candidata
        nodos = [("M", a) for a in sorted(atomicos)] + [("S", s) for m in self.D for s in cand[m]]
        self.nodos = nodos
        idx = {n: i for i, n in enumerate(nodos)}
        de_sec = {s: ("S", s) for m in self.D for s in cand[m]}
        adj = defaultdict(set)
        for (t, v) in nodos:
            secs = pv.sec_mun[v] if t == "M" else [v]
            for s in secs:
                for w in pv.adj_sec[s]:
                    mw = pv.secs[w].municipio
                    other = ("M", mw) if mw in atomicos else de_sec.get(w)
                    if other is not None and other != (t, v):
                        adj[(t, v)].add(other)
        M = self.m = cp_model.CpModel()
        y = self.y = {n: (M.NewConstant(1) if n[0] == "M" else M.NewBoolVar("")) for n in nodos}
        pob = sum(pv.P[a] for a in atomicos) + sum(pv.secs[s].poblacion * y[("S", s)] for m in self.D for s in cand[m])
        M.Add(pob >= fl)
        M.Add(pob <= cp_)
        for m in self.D:
            pm = sum(pv.secs[s].poblacion * y[("S", s)] for s in cand[m])
            M.Add(pm >= 1)
            exm = m in r.exentos_suelo
            usado = sum(pv.secs[x].poblacion for x in excluir.get(m, ())) + int(pendiente.get(m, 0))
            resto = pv.P[m] - pm - usado if usado else pv.P[m] - pm
            M.Add(resto >= (0 if exm else math.ceil(r.suelo)) * j[m])
            M.Add(resto <= cp_ * j[m])
        # contigüidad: árbol con una raíz (el primer municipio entero o una sección elegida)
        nivel = {n: M.NewIntVar(0, len(nodos), "") for n in nodos}
        raiz = {n: M.NewBoolVar("") for n in nodos}
        M.AddExactlyOne(list(raiz.values()))
        if atomicos:
            M.Add(raiz[nodos[0]] == 1)
        for n in nodos:
            M.AddImplication(raiz[n], y[n]) if n[0] == "S" else None
            padres = []
            for v in sorted(adj[n], key=lambda z: idx[z]):
                pa = M.NewBoolVar("")
                M.AddImplication(pa, y[v]) if v[0] == "S" else None
                M.Add(nivel[n] >= nivel[v] + 1).OnlyEnforceIf(pa)
                padres.append(pa)
            if n[0] == "S":
                fuera = M.NewBoolVar("")
                M.Add(y[n] == 0).OnlyEnforceIf(fuera)
                M.Add(y[n] == 1).OnlyEnforceIf(fuera.Not())
                M.AddExactlyOne(padres + [raiz[n], fuera])
            else:
                M.AddExactlyOne(padres + [raiz[n]])
        # guía de compacidad: frontera entre el trozo y el resto de su municipio
        corte = []
        for m in self.D:
            cs = set(cand[m])
            for s in cand[m]:
                for w in sorted(pv.adj_sec[s]):
                    if pv.secs[w].municipio != m:
                        continue
                    if w in cs and s < w:
                        c = M.NewBoolVar("")
                        M.Add(y[("S", s)] == y[("S", w)]).OnlyEnforceIf(c.Not())
                        corte.append(c)
                    elif w not in cs:
                        corte.append(y[("S", s)])
        self.corte = corte
        self.prohibidos = 0

    def prohibir(self, trozos: Mapping[str, set]) -> None:
        lits = []
        for m in self.D:
            for s in self.cand[m]:
                v = self.y[("S", s)]
                lits.append(v.Not() if s in trozos[m] else v)
        self.m.AddBoolOr(lits)
        self.prohibidos += 1

    def resolver(self, tiempo: float) -> dict[str, set] | None:
        s, st = _resolver(self.m, tiempo)
        if st not in ("OPTIMAL", "FEASIBLE"):
            return None
        sol = {m: {x for x in self.cand[m] if s.Value(self.y[("S", x)])} for m in self.D}
        if self.corte:  # segunda pasada: compacidad, sembrada con la factible
            self.m.ClearHints()
            for n, v in self.y.items():
                if n[0] == "S":
                    self.m.AddHint(v, int(s.Value(v)))
            self.m.Minimize(sum(self.corte))
            s2, st2 = _resolver(self.m, tiempo)
            self.m.ClearObjective()
            self.m.ClearHints()
            if st2 in ("OPTIMAL", "FEASIBLE"):
                sol = {m: {x for x in self.cand[m] if s2.Value(self.y[("S", x)])} for m in self.D}
        return sol


def _repartir_resto(pv: _Provincia, m: str, resto: set, j: int, particionar) -> list[set] | None:
    """Reparte el resto de m en j distritos: por componentes conexas, con recuentos enteros factibles."""
    r = pv.reglas
    exento = m in r.exentos_suelo
    if j == 0:
        return [] if not resto else None
    comps = _componentes(resto, {s: [v for v in pv.adj_sec[s] if v in resto] for s in resto})
    pops = [sum(pv.secs[s].poblacion for s in c) for c in comps]
    # recuentos por componente (programación dinámica determinista)
    opciones = []
    for p in pops:
        lo = max(1, math.ceil(Fraction(p) / r.techo))
        hi = j if exento else int(Fraction(p) / r.suelo)
        opciones.append([c for c in range(lo, hi + 1)])
    estados = {0: []}
    for ops in opciones:
        nuevo = {}
        for usado, sel in sorted(estados.items()):
            for c in ops:
                if usado + c <= j and usado + c not in nuevo:
                    nuevo[usado + c] = sel + [c]
        estados = nuevo
    if j not in estados:
        return None
    partes = []
    adj = pv.adj_sec
    pesos = {s: pv.secs[s].poblacion for s in resto}
    for comp, c in zip(comps, estados[j]):
        _comprobar_reloj()
        out = particionar(set(comp), c, adj, pesos, r.suelo, r.techo, exento)
        if out is None or len(out) != c:
            return None
        partes.extend(out)
    return partes


# --------------------------------------------------------------------------- orquestación
def _formar_provincia(pv: _Provincia, particionar, tiempos: Mapping, log=None) -> tuple[str, dict, dict]:
    """(estado, asignación {sección: (k_local, unidad, cerrada)}, informe)."""
    _CONSUMO["det"] = 0.0
    inf = {"provincia": pv.prov, "cuota": pv.cuota, "municipios": len(pv.mun),
           "partidos": {m: {"poblacion": pv.P[m], "rango": list(pv.rng[m])} for m in pv.D}, "pasos": []}
    if pv.cuota == 1:
        return _un_distrito(pv, inf)
    cert = pv.prueba_local()
    if cert is not None:
        inf["pasos"].append({"paso": "prueba_local", "estado": "CERTIFICADO"})
        return "CERTIFICADO", {}, {**inf, "certificado": cert}
    inf["pasos"].append({"paso": "prueba_local", "estado": "SIN_CONFLICTO"})
    return _formar_niveles(pv, particionar, tiempos, inf, log)


def _un_distrito(pv: _Provincia, inf: dict) -> tuple[str, dict, dict]:
    """1.1.0: una provincia o partición de un distrito es el componente entero; si no cabe, certificado aritmético
    de su clase (deslinde.componentes)."""
    from .componentes import Componente, clasificar  # noqa: PLC0415

    r = pv.reglas
    p = sum(pv.P.values())
    if not _conexo(set(pv.secs), pv.adj_sec):
        raise FormacionError(f"{pv.prov}: un distrito y el grafo no es conexo (componentes sin enlace declarado)")
    exs = bool(set(pv.mun) & r.exentos_suelo)
    ext = pv.prov in r.exentas_techo_particion
    if (exs or p >= r.suelo) and (ext or p <= r.techo):
        asig = {s: (0, f"{pv.prov}:{pv.secs[s].municipio}:M", False) for s in pv.secs}
        inf["pasos"].append({"paso": "un_distrito", "estado": "PLAN", "exento_suelo": exs, "exento_techo": ext})
        return "PLAN", asig, inf
    c = clasificar(Componente(pv.prov, tuple(sorted(pv.P.items()))), r.objetivo, r.suelo, r.techo, r.limite_atomico)
    cert = c["certificado"]
    inf["pasos"].append({"paso": "un_distrito", "estado": "CERTIFICADO"})
    if cert is None:  # cabe en el intervalo pero la cuota es 1 sin exención: el reparto de K no lo permite
        lo, hi = c["intervalo"]
        cert = {"clase": "global", "lectura": f"{pv.prov}: {_miles(p)} habitantes admiten de {lo} a {hi} distritos y "
                                              f"la cuota es 1 sin exención.", "prueba": c}
        return "CERTIFICADO", {}, {**inf, "certificado": {**cert, "regla": "R-CUOTA+R-POB", "zona": sorted(pv.mun)}}
    regla = cert["prueba"].get("regla", "R-POB")
    return "CERTIFICADO", {}, {**inf, "certificado": {"clase": cert["clase"], "regla": regla, "zona": sorted(pv.mun),
                                                      "prueba": cert, "lectura": cert["lectura"]}}


def _formar_niveles(pv: _Provincia, particionar, tiempos: Mapping, inf: dict, log=None) -> tuple[str, dict, dict]:
    for grano in GRANOS:
        n1 = _Nivel1(pv, grano)
        paso = {"paso": "nivel1", "grano": str(grano), "nodos": len(n1.nodos), "etiquetas": n1.L, "iteraciones": []}
        inf["pasos"].append(paso)
        for it in range(MAX_ITERACIONES):
            if _CONSUMO["det"] > tiempos["presupuesto"]:
                inf["presupuesto_agotado"] = True
                break
            s, st = n1.resolver(tiempos["nivel1"])
            paso["iteraciones"].append({"estado": st, "cortes": n1.cortes})
            if log:
                log(f"[Deslinde formación] provincia {pv.prov} grano {grano} nodos {len(n1.nodos)} "
                    f"iteración {it + 1}: nivel 1 {st} (cortes {n1.cortes})")
            if st == "INFEASIBLE" and grano == 0 and n1.cortes == 0:
                return "CERTIFICADO", {}, {**inf, "certificado": _certificado_global(pv, tiempos)}
            if st not in ("OPTIMAL", "FEASIBLE"):
                break
            sol = n1.solucion(s)
            asig, fallo = _realizar(pv, sol, particionar, tiempos)
            if log:
                log(f"[Deslinde formación] provincia {pv.prov}: nivel 2 {'PLAN' if asig is not None else f'falla en {fallo[0]}'}")
            if asig is not None:
                paso["estado"] = "PLAN"
                inf["solucion_nivel1"] = {"j": sol["j"], "abiertos": {str(k): v for k, v in sol["abiertos"].items()}}
                inf["tiempo_determinista"] = round(_CONSUMO["det"], 3)
                return "PLAN", asig, inf
            m, k, jv = fallo
            miembros = sorted({n1.grupo[a] for a in sol["abiertos"][k]["atomicos"]} | set(sol["abiertos"][k]["trozos"]))
            n1.prohibir(m, k, miembros, jv)
    inf["tiempo_determinista"] = round(_CONSUMO["det"], 3)
    return "SIN_SOLUCION", {}, inf


def _realizar(pv: _Provincia, sol: dict, particionar, tiempos) -> tuple[dict | None, tuple | None]:
    """Nivel 2 + reparto de los restos. Devuelve la asignación o (municipio, distrito, j) del primer fallo."""
    asig: dict[str, tuple] = {}
    trozo_de: dict[str, set] = defaultdict(set)  # secciones de los trozos ya realizados de cada partido
    n_trozos: dict[str, int] = defaultdict(int)
    partes_de: dict[str, list] = {}
    # modelo 2.0: trozos de cada partido por distrito, en orden; el resto se reparte cuando están todos elegidos
    orden = defaultdict(list)
    for k, d in sorted(sol["abiertos"].items()):
        for m, r_ in d["trozos"].items():
            orden[m].append((k, r_))
    k_local = 0
    for k, d in sorted(sol["abiertos"].items()):
        trozos = d["trozos"]
        nodo = d.get("nodo") or {m: m for m in trozos}
        elegido = {}
        if trozos:
            pend = {m: sum(r_ for kk, r_ in orden[m] if kk > k) for m in trozos}
            excl = {m: set(trozo_de[m]) for m in trozos}
            n2 = _Nivel2(pv, d["atomicos"], trozos, sol["j"], excluir=excl, pendiente=pend)
            for _ in range(4):
                cand = n2.resolver(tiempos["nivel2"])
                if cand is None:
                    break
                finales = sorted(m for m in trozos if pend[m] == 0)
                partes = {m: _repartir_resto(pv, m, pv.sec_mun[m] - trozo_de[m] - cand[m], sol["j"][m], particionar)
                          for m in finales}
                if all(v is not None for v in partes.values()):
                    elegido = cand
                    partes_de.update(partes)
                    break
                n2.prohibir(cand)
            if not elegido:
                m = sorted(trozos)[0]
                return None, (nodo[m], k, sol["j"][m])
        for a in d["atomicos"]:
            for s in pv.sec_mun[a]:
                asig[s] = (k_local, f"{pv.prov}:{a}:M", False)
        for m, secs in sorted(elegido.items()):
            n_trozos[m] += 1
            sufijo = "R" if n_trozos[m] == 1 else f"R{n_trozos[m]}"  # segundo trozo mixto: «:R2»
            trozo_de[m] |= secs
            for s in secs:
                asig[s] = (k_local, f"{pv.prov}:{m}:{sufijo}", False)
        k_local += 1
    for m in pv.D:
        resto = pv.sec_mun[m] - trozo_de.get(m, set())
        partes = partes_de[m] if m in partes_de else _repartir_resto(pv, m, resto, sol["j"][m], particionar)
        if partes is None:
            ks = [k for k, d in sol["abiertos"].items() if m in d["trozos"]]
            return None, (m, ks[0] if ks else 0, sol["j"][m])
        for i, p in enumerate(sorted(partes, key=lambda q: min(q)), 1):
            for s in p:
                asig[s] = (k_local, f"{pv.prov}:{m}:U{i}", True)
            k_local += 1
    if len(asig) != len(pv.secs) or k_local != pv.cuota:
        return None, (pv.D[0] if pv.D else "", 0, 0)
    return asig, None


FAMILIAS = ("cuota", "suelo", "techo", "disciplina", "mixtos", "contiguidad")
REGLA_FAMILIA = {"cuota": "R-CUOTA", "suelo": "R-POB-SUELO", "techo": "R-POB-TECHO", "disciplina": "R-MUN-MIN/MAX",
                 "mixtos": "R-MUN-MIXTOS", "contiguidad": "R-CONTIG"}


def _certificado_global(pv: _Provincia, tiempos) -> dict:
    """Infactibilidad del nivel 1 sin agrupar ni cortes. Núcleo mínimo por familias de reglas, por eliminación
    determinista: se quita cada familia y, si el modelo sigue siendo infactible sin ella, queda fuera del núcleo."""
    nucleo, pruebas = list(FAMILIAS), []
    for f in FAMILIAS:
        prueba = [g for g in nucleo if g != f]
        n1 = _Nivel1(pv, Fraction(0), familias=True)
        for g, v in n1.fam.items():
            n1.m.Add(v == (1 if g in prueba else 0))
        _, st = n1.resolver(tiempos["nivel1"])
        pruebas.append([f, st])
        if st == "INFEASIBLE":
            nucleo = prueba
    texto = ", ".join(REGLA_FAMILIA[f] for f in nucleo) if nucleo else "las reglas de hoy"
    return {"clase": "global", "regla": "+".join(REGLA_FAMILIA[f] for f in nucleo) or "nivel1", "zona": sorted(pv.D),
            "prueba": {"tipo": "cpsat_infactible", "nivel": 1, "familias": nucleo, "eliminacion": pruebas,
                       "estructura": "un solo trozo mixto por municipio partido (máximo de hoy, D-66)",
                       "nodos": len(n1.nodos), "etiquetas": n1.L},
            "lectura": (f"Provincia {pv.prov}: con sus {pv.cuota} distritos no hay reparto de municipios que cumpla "
                        f"a la vez {texto} (modelo por municipios infactible; es una relajación del problema por "
                        "secciones).")}


PELDANOS = {1: "enclave bajo el suelo: su distrito, exento de suelo",
            2: "unidad indivisible sobre el techo: su distrito, exento de techo",
            3: "atomicidad: se permite partir el municipio indivisible",
            4: "segundo distrito mixto en el municipio partido"}
MAX_PELDANOS = 8  # usos de la escalera por provincia
MAX_CANDIDATOS = 24  # unidades probadas por peldaño ③ o ④ (orden fijo); agotarlo = escalera agotada


def _aplicar(reglas: ReglasFormacion, peldano: int, m: str) -> ReglasFormacion:
    from dataclasses import replace  # noqa: PLC0415

    campo = {1: "exentos_suelo", 2: "exentos_techo_mun", 3: "divisibles", 4: "mixtos_municipio"}[peldano]
    return replace(reglas, **{campo: getattr(reglas, campo) | {m}})


def _nivel1_factible(pv: _Provincia, tiempos) -> bool:
    """Relajación exacta (sin bloques ni cortes): ¿hay reparto por municipios?"""
    _, st = _Nivel1(pv, Fraction(0)).resolver(tiempos["nivel1"])
    return st in ("OPTIMAL", "FEASIBLE")


def _siguiente_peldano(pv: _Provincia, cert: dict, usados: list[dict], tiempos, crear) -> dict | None:
    """Peldaño de la escalera D-268 que corresponde al certificado, en orden y solo en las unidades del núcleo:
    ① enclave bajo el suelo (su municipio); ② indivisible sobre el techo (su municipio); ante un certificado
    «reparto global»: según lo que contiene el núcleo (T-666d), ① en un enclave bajo el suelo y ② en una unidad
    indivisible sobre el techo (enclaves_conjuntos), el primero que resuelve; si no los hay o no resuelven, ③ (con la
    evidencia de que ① y ② no se aplican o no resuelven) el indivisible más pequeño (de los que lindan con la zona del certificado) cuya partición
    hace factible el nivel 1 (o, si ninguno, cuya partición con un segundo mixto lo hace) y, si ninguno, ④ el
    partido de la zona con más población cuyo segundo mixto lo hace.
    None si no queda peldaño (escalera agotada)."""
    r, clase = pv.reglas, cert.get("clase")
    hechos = {(u["peldaño"], u["unidad"]) for u in usados}
    if clase == "enclave_bajo_suelo":
        m = cert["zona"][0]
        return None if (1, m) in hechos else {"peldaño": 1, "unidad": m}
    if clase == "indivisible_sobre_techo":
        m = cert["zona"][0]
        return None if (2, m) in hechos else {"peldaño": 2, "unidad": m}
    if clase != "global":
        return None
    previo = usados[-1] if usados else None
    if previo and previo["peldaño"] == 3 and previo.get("anticipa_peldaño_4") and (4, previo["unidad"]) not in hechos:
        # ③ se eligió porque basta con el segundo mixto de esa misma unidad: ④ ahí, antes que partir otra
        m = previo["unidad"]
        _comprobar_reloj()
        if _nivel1_factible(crear(_aplicar(r, 4, m)), tiempos):
            return {"peldaño": 4, "unidad": m, "probados": 1}
    # T-666d (D-268, criterio del planificador): si ① y ② se aplican no depende de que el certificado sea local o
    # global, sino de lo que contiene el núcleo. ① si contiene un enclave bajo el suelo; ② si contiene una unidad
    # indivisible sobre el techo; se prueban en ese orden (el primero que resuelve) y, si no hay o no resuelven, el
    # paso a ③ lleva la evidencia (cuenta como certificado del anterior).
    grupos = pv.enclaves_conjuntos()
    evidencia = {}
    for g in grupos:
        for a in g["hojas"]:
            if (1, a) in hechos:
                continue
            _comprobar_reloj()
            if _nivel1_factible(crear(_aplicar(r, 1, a)), tiempos):
                return {"peldaño": 1, "unidad": a, "enclave_conjunto": g}
            evidencia.setdefault("①", []).append(f"probado en {pv.nombre(a)}: no resuelve")
    for g in grupos:
        h = g["comun"]
        if (2, h) in hechos:
            continue
        _comprobar_reloj()
        if _nivel1_factible(crear(_aplicar(r, 2, h)), tiempos):
            return {"peldaño": 2, "unidad": h, "unidad_sobre_techo": g, **({"no_resuelven": evidencia} if evidencia
                                                                            else {})}
        evidencia.setdefault("②", []).append(f"probado en {pv.nombre(h)} con sus hojas: no resuelve")
    bajo = sum(1 for m in pv.A if pv.P[m] < r.suelo and m not in r.exentos_suelo)
    if not grupos:
        evidencia["①"] = (f"no aplicable: no hay enclave bajo el suelo (paso 0 sin enclave local; {bajo} indivisibles "
                          "bajo el suelo, ninguno hoja de un indivisible con el que pase del techo)")
        evidencia["②"] = ("no aplicable: no hay unidad indivisible sobre el techo (paso 0: ningún indivisible pasa del "
                          "techo; ninguna unidad forzada, indivisible con sus hojas, lo pasa)")
    zona = set(cert.get("zona") or []) or set(pv.D)
    cerca = zona | {b for a in zona for b in pv.adj[a]}
    c3 = sorted((m for m in pv.A if m in cerca or not zona), key=lambda m: (pv.P[m], m))[:MAX_CANDIDATOS]
    c4 = sorted((m for m in pv.D if m in zona and r.mixtos_de(m) < 2), key=lambda m: (-pv.P[m], m))[:MAX_CANDIDATOS]
    # ③: primero el indivisible que basta por sí solo; si ninguno, el que basta con su segundo mixto (④ en el
    # siguiente certificado). Se aplica solo ③: ④ llega, en orden, con el certificado que deja ③.
    for anticipa in (False, True):
        for m in c3:
            if (3, m) in hechos:
                continue
            _comprobar_reloj()
            rg = _aplicar(r, 3, m)
            if _nivel1_factible(crear(_aplicar(rg, 4, m) if anticipa else rg), tiempos):
                return {"peldaño": 3, "unidad": m, "probados": c3.index(m) + 1, "anticipa_peldaño_4": anticipa,
                        "antes": evidencia}
    for m in c4:
        if (4, m) in hechos:
            continue
        _comprobar_reloj()
        if _nivel1_factible(crear(_aplicar(r, 4, m)), tiempos):
            return {"peldaño": 4, "unidad": m, "probados": c4.index(m) + 1, "antes": evidencia}
    return None


def formar(secciones: Iterable[Seccion], aristas: Iterable[tuple], reglas: ReglasFormacion, *,
           nombres: Mapping[str, str] | None = None, particionar: Callable | None = None,
           tiempos: Mapping[str, float] | None = None, territorio: str = "", log=None,
           escalera: bool = False) -> Resultado:
    """Formación global de todas las provincias. `aristas`: (u, v) o (u, v, metros) del grafo de secciones con los
    enlaces declarados. `particionar(nodos, j, adj, pesos, suelo, techo, suelo_exento) -> list[set] | None`."""
    try:
        import ortools  # noqa: PLC0415
    except ImportError as exc:
        raise RuntimeError("FORMACION_SIN_ORTOOLS: instala operacion/requirements-exacto.lock (--no-deps --require-hashes)") from exc
    tiempos = {"nivel1": TIEMPO_NIVEL1, "nivel2": TIEMPO_NIVEL2, "presupuesto": PRESUPUESTO, "reloj": TOPE_RELOJ,
               **(tiempos or {})}
    import time  # noqa: PLC0415
    _CONSUMO["limite_reloj"] = time.monotonic() + float(tiempos["reloj"])
    particionar = particionar or _particionar_cpsat
    secciones = sorted(secciones, key=lambda s: s.id)
    adj, metros = defaultdict(set), {}
    for a in aristas:
        u, v = str(a[0]), str(a[1])
        if u == v:
            continue
        adj[u].add(v)
        adj[v].add(u)
        if len(a) > 2 and a[2] is not None:
            metros[(min(u, v), max(u, v))] = metros.get((min(u, v), max(u, v)), 0.0) + float(a[2])
    entrada = {"secciones": [[s.id, s.poblacion, s.provincia, s.municipio] for s in secciones],
               "aristas": sorted([min(u, v), max(u, v)] for u, vs in adj.items() for v in vs if u < v)}
    base = {"version": VERSION, "modelo": MODELO, "ortools": ortools.__version__, "territorio": territorio,
            "huella_entrada": _huella(entrada), "tiempos": dict(tiempos),
            "reglas": {"objetivo": str(reglas.objetivo), "suelo": str(reglas.suelo), "techo": str(reglas.techo),
                       "limite_atomico": str(reglas.limite_atomico), "cuotas": [list(c) for c in reglas.cuotas],
                       "exentos_suelo": sorted(reglas.exentos_suelo), "max_mixtos": reglas.max_mixtos,
                       "disciplina": reglas.disciplina}}
    for clave, val in (("exentas_suelo_particion", reglas.exentas_suelo_particion),
                       ("exentas_techo_particion", reglas.exentas_techo_particion)):
        if val:  # 1.1.0: solo si las hay (la huella de las instancias sin islas no cambia)
            base["reglas"][clave] = sorted(val)
    base["huella_reglas"] = _huella(base["reglas"])
    por_prov = defaultdict(list)
    for s in secciones:
        por_prov[s.provincia].append(s)
    cuotas = dict(reglas.cuotas)
    if set(por_prov) != set(cuotas):
        raise FormacionError(f"provincias de las secciones {sorted(por_prov)} ≠ cuotas {sorted(cuotas)}")
    techo_k = sorted(p for p in reglas.exentas_techo_particion if cuotas.get(p) != 1)
    if techo_k:  # D-83: la exención de techo solo vale para una partición de un distrito
        raise FormacionError(f"exención de techo en particiones con más de un distrito: {techo_k}")
    res = Resultado(estado="PLAN", informe={**base, "provincias": []})
    offset = 0
    for prov in sorted(cuotas):
        crear = (lambda rg, prov=prov: _Provincia(prov, cuotas[prov], por_prov[prov], adj, metros, rg, nombres or {}))
        reglas_p, usados = reglas, []
        while True:
            pv = crear(reglas_p)
            try:
                estado, asig, inf = _formar_provincia(pv, particionar, tiempos, log)
            except _TopeReloj:
                estado, asig, inf = "SIN_SOLUCION", {}, {"provincia": prov, "tope_reloj": tiempos["reloj"]}
            if not escalera or estado != "CERTIFICADO" or len(usados) >= MAX_PELDANOS:
                break
            try:
                paso = _siguiente_peldano(pv, inf["certificado"], usados, tiempos, crear)
            except _TopeReloj:
                estado, asig, inf = "SIN_SOLUCION", {}, {"provincia": prov, "tope_reloj": tiempos["reloj"]}
                break
            if paso is None:
                inf["certificado"]["escalera_agotada"] = True
                break
            c = inf["certificado"]
            usados.append({**paso, "provincia": prov, "descripcion": PELDANOS[paso["peldaño"]],
                           "nombre": pv.nombre(paso["unidad"]),
                           "certificado_previo": {"clase": c["clase"], "regla": c.get("regla"),
                                                  "zona": c.get("zona"), "lectura": c.get("lectura")}})
            if log:
                log(f"[Deslinde formación] provincia {prov}: peldaño {paso['peldaño']} en {pv.nombre(paso['unidad'])} "
                    f"(certificado «{CLASES.get(c['clase'], c['clase'])}»)")
            reglas_p = _aplicar(reglas_p, paso["peldaño"], paso["unidad"])
        if usados:
            inf["escalera"] = usados
            res.informe.setdefault("escalera", []).extend(usados)
            if estado == "CERTIFICADO":
                inf["certificado"]["escalera"] = usados
        res.informe["provincias"].append(inf)
        if estado != "PLAN":
            res.estado = estado
            if estado == "CERTIFICADO":
                c = inf["certificado"]
                res.certificado = {"schema": ESQUEMA_CERTIFICADO, **{k: base[k] for k in (
                    "version", "modelo", "ortools", "territorio", "huella_entrada", "huella_reglas", "reglas")},
                    "provincia": prov, **c, "clase_legible": CLASES[c["clase"]],
                    **({"escalera_usada": res.informe["escalera"]} if res.informe.get("escalera") else {}),
                    "lectura": f"Clase «{CLASES[c['clase']]}» (regla {c['regla']}): {c['lectura']}"}
                res.motivo = res.certificado["lectura"]
            else:
                res.motivo = f"provincia {prov}: sin solución en el presupuesto (no es un certificado)"
            return res
        for s, (k, u, c) in asig.items():
            res.plan[s] = offset + k
            res.unidad[s] = u
            res.cerrada[s] = c
        offset += cuotas[prov]
    return res


def validar(res: Resultado, secciones: Iterable[Seccion], aristas: Iterable[tuple], cfg: Mapping) -> list[str]:
    """Comprueba el plan con el núcleo de reglas de Deslinde; devuelve las violaciones (vacía = válido)."""
    from .reglas import Criterio, Problema, Reglas, Unidad, evaluar  # noqa: PLC0415

    # 1.1.0: la provincia de la formación es la partición en los contratos con islas (exenciones por partición)
    us = tuple(Unidad(id=s.id, poblacion=s.poblacion, municipio=s.municipio, provincia=s.provincia,
                      particion=s.provincia) for s in secciones)
    pr = Problema(us, tuple((str(a[0]), str(a[1])) for a in aristas))
    reglas = Reglas.desde_contrato(cfg, Criterio())
    # 1.2.0: relajaciones de la escalera registradas en el informe, y solo esas (cada una con su certificado)
    usados = (res.informe or {}).get("escalera") or []
    por = {n: {u["unidad"] for u in usados if u["peldaño"] == n} for n in (1, 2, 3, 4)}
    if por[1]:
        from dataclasses import replace  # noqa: PLC0415
        reglas = replace(reglas, exentos_municipio=reglas.exentos_municipio | por[1] | {m.split(":")[0] for m in por[1]})
    asig = {s: str(d) for s, d in res.plan.items()}
    inf = evaluar(pr, reglas, asig)
    mun = {s.id: s.municipio for s in pr.unidades}
    sin_techo = {asig[s] for s, m in mun.items() if m in por[2] and s in asig}

    for n in (2, 3, 4):  # el núcleo nombra el municipio por su código INE, con o sin sufijo de partición
        por[n] = por[n] | {m.split(":")[0] for m in por[n]}

    def relajada(v) -> bool:
        return ((v.regla in ("R-POB-TECHO", "R-TOL") and v.ambito in sin_techo)
                or (v.regla == "R-MUN-MIN" and v.ambito in por[2])  # ②: indivisible, en un solo distrito
                or (v.regla == "R-MUN-MAX" and v.ambito in por[3])
                or (v.regla == "R-MUN-MIXTOS" and v.ambito in por[4]))

    return [f"{v.regla}:{v.ambito} {v.detalle}".strip() for v in inf.violaciones if not relajada(v)]
