#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Simplificación de los distritos de un territorio que conserva las fronteras que comparten (M-A6-08).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-19 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: auditoría del 17-12-2026 (H-A6-04, M-A6-08). `publicar_doble_vuelta.py` simplificaba cada anillo por separado con Douglas-Peucker y redondeaba a 5 decimales
  (≈ 1 m): la frontera que comparten dos distritos vecinos se recortaba de dos maneras y la versión simplificada salía con 84 de 407 distritos inválidos y 674 pares
  de vecinos solapados (14,5 km²) frente a 79 pares y ≈ 27 m² en el original. Medido aparte, el redondeo a 5 decimales por sí solo ya deja inválidos 13 distritos de
  Barcelona y 15 de Madrid (cuellos de menos de 1 m que se tocan) aunque no se simplifique nada. Esta herramienta simplifica TODOS los distritos del territorio a la vez,
  por arcos, y sin redondear de más.
QUÉ HACE: `simplificar_cobertura(geometrias, tolerancia, decimales)` recibe las geometrías GeoJSON (Polygon o MultiPolygon, grados) de todos los distritos de un
  territorio, indexadas por id de distrito, y devuelve las simplificadas con la misma estructura (mismos polígonos y anillos, en el mismo orden).
  (1) Redondea cada coordenada a `decimales` y trabaja con ENTEROS (iguales de verdad o distintos de verdad: sin tolerancias de coma flotante).
  (2) Busca qué aristas comparte cada anillo con los de otros distritos y marca como NODO cada vértice donde cambia quién comparte la arista (tres distritos que se
  juntan, un vecino que empieza o acaba, un enclave) o donde otro distrito tiene ese vértice.
  (3) Corta cada anillo en ARCOS entre nodos. Un arco compartido por dos distritos es el mismo arco recorrido en sentidos opuestos: se pone en forma canónica (el sentido
  que ordena menor), se simplifica UNA vez con Douglas-Peucker con los dos extremos fijos y cada distrito usa el resultado en su sentido. Un anillo sin nodos (una isla
  suelta o un enclave que llena todo el hueco de otro) es un arco cerrado que empieza en su vértice menor.
  (4) Si un anillo se queda sin los 4 puntos mínimos, sus arcos se conservan enteros (y los de sus vecinos, que son los mismos): nunca se pierde un distrito.
  (5) Ningún arco simplificado puede cruzar, tocar ni solapar otro arco ni a sí mismo, salvo en los nodos donde se unen: se comprueba con aritmética entera (rejilla
  de celdas) y cada segmento que choca se divide en su vértice más alejado, aunque esté dentro de la tolerancia (Saalfeld), hasta que no choque o ya sea un segmento del
  original. Los choques que ya trae el original (los solapes mínimos de la línea base medida) quedan como están: solo se evita crear los nuevos.
  (6) Un atajo tampoco puede dejar fuera de su distrito (o dentro de otro) un anillo entero que antes estaba en el otro lado, sin tocar ningún segmento: un
  hueco que se queda fuera de su cáscara, un islote que cae dentro de una bahía. Para cada segmento que sustituye a un tramo se mira si algún vértice de muestra
  de otro arco queda ESTRICTAMENTE dentro de la región entre el tramo y el atajo, y si es así se divide igual que un choque.
  Determinista: mismo resultado en cualquier entorno y orden, sin shapely.
LÍMITES: no repara lo que ya venga roto en la entrada (anillos que se cruzan a sí mismos, solapes del original). La puerta geométrica `validar_geojson_publico.py`
  sigue siendo la que lo mide con shapely.
USO: from simplificar_topologia import simplificar_cobertura
     simplificar_cobertura({1: geometria_1, 2: geometria_2}, tolerancia=0.0005, decimales=8)  →  {1: ..., 2: ...}
"""
from __future__ import annotations

from bisect import insort

__all__ = ["simplificar_cobertura", "douglas_peucker_entero", "RONDAS_MAXIMAS"]

RONDAS_MAXIMAS = 80  # rondas de división de segmentos que chocan; el DP baja ~17 niveles, así que sobra. Si se agotan, los arcos que sigan chocando se dejan enteros


def _mas_lejano(pts, i: int, j: int) -> tuple:
    """(distancia², índice) del punto entre i y j más alejado del segmento pts[i]-pts[j]; a igual distancia gana el primero. (-1.0, -1) si no hay puntos entre medias."""
    ax, ay = pts[i]
    bx, by = pts[j]
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    mejor, k = -1.0, -1
    if l2 == 0:
        for m in range(i + 1, j):
            px, py = pts[m]
            d = (px - ax) * (px - ax) + (py - ay) * (py - ay)
            if d > mejor:
                mejor, k = d, m
    else:
        for m in range(i + 1, j):
            px, py = pts[m]
            t = ((px - ax) * dx + (py - ay) * dy) / l2
            if t <= 0.0:
                ex, ey = ax, ay
            elif t >= 1.0:
                ex, ey = bx, by
            else:
                ex, ey = ax + t * dx, ay + t * dy
            d = (px - ex) * (px - ex) + (py - ey) * (py - ey)
            if d > mejor:
                mejor, k = d, m
    return mejor, k


def _dp_indices(pts, tol2: float) -> list:
    """Índices que conserva Douglas-Peucker (iterativo) con `tol2` = tolerancia² en las unidades de `pts`. Conserva siempre el primero y el último; con `tol2 <= 0`, todos."""
    n = len(pts)
    if n < 3 or tol2 <= 0:
        return list(range(n))
    mantener = bytearray(n)
    mantener[0] = mantener[-1] = 1
    pila = [(0, n - 1)]
    while pila:
        i, j = pila.pop()
        if j - i < 2:
            continue
        d, k = _mas_lejano(pts, i, j)
        if k != -1 and d > tol2:
            mantener[k] = 1
            pila.append((i, k))
            pila.append((k, j))
    return [i for i in range(n) if mantener[i]]


def douglas_peucker_entero(pts: list, tol2: float) -> list:
    """Douglas-Peucker sobre puntos enteros `(x, y)`; `tol2` es la tolerancia AL CUADRADO en las mismas unidades. Conserva el primero y el último."""
    return [pts[i] for i in _dp_indices(pts, tol2)]


def _anillo_entero(anillo: list, esc: int, decimales: int):
    """Anillo GeoJSON → puntos enteros `(x·10^dec, y·10^dec)` sin repetidos seguidos. None si no queda un anillo cerrado de al menos 4 puntos."""
    pts: list = []
    for c in anillo:
        q = (round(round(c[0], decimales) * esc), round(round(c[1], decimales) * esc))
        if not pts or pts[-1] != q:
            pts.append(q)
    return pts if len(pts) >= 4 and pts[0] == pts[-1] else None


def _arco_canonico(ruta: list) -> tuple:
    """(forma canónica, invertido): el sentido cuya tupla ordena menor. `invertido` = el anillo recorre el arco al revés que la forma canónica."""
    f = tuple(ruta)
    b = f[::-1]
    return (f, False) if f <= b else (b, True)


def _plan_anillo(pts: list, aristas: dict, vertices: dict) -> tuple:
    """Cómo se corta un anillo cerrado: ('c', canónico, invertido) si no tiene nodos, o ('a', [(canónico, invertido), ...]) con sus arcos en orden."""
    n = len(pts) - 1
    firmas = []
    for i in range(n):
        p, q = pts[i], pts[i + 1]
        firmas.append(aristas[(p, q) if p < q else (q, p)])
    nodos = [i for i in range(n) if firmas[i - 1] != firmas[i] or vertices[pts[i]] != firmas[i]]
    if not nodos:
        base = pts[:n]
        i0 = base.index(min(base))
        c, inv = _arco_canonico(base[i0:] + base[:i0] + [base[i0]])
        return ("c", c, inv)
    arcos = []
    for a, b in zip(nodos, nodos[1:] + [nodos[0] + n]):
        arcos.append(_arco_canonico([pts[m % n] for m in range(a, b + 1)]))  # de nodo a nodo; el último da la vuelta y cierra en el primer nodo
    return ("a", arcos)


# ---- choques entre segmentos (aritmética entera exacta) ----

def _orient(ax, ay, bx, by, cx, cy) -> int:
    v = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    return 1 if v > 0 else (-1 if v < 0 else 0)


def _dentro(px, py, ax, ay, bx, by) -> bool:
    """P, ya colineal con AB, cae dentro de la caja de AB (por tanto en el segmento)."""
    return min(ax, bx) <= px <= max(ax, bx) and min(ay, by) <= py <= max(ay, by)


def _choque(su: tuple, sv: tuple, ext: list, cerrado: list) -> bool:
    """¿Chocan dos segmentos? Choque = cruce, solape en un tramo o contacto en cualquier sitio que no sea el vértice que se espera
    (el que une dos segmentos seguidos de un arco, o el nodo donde se juntan dos arcos distintos)."""
    ax, ay, bx, by = su[4], su[5], su[6], su[7]
    cx, cy, dx, dy = sv[4], sv[5], sv[6], sv[7]
    o1 = _orient(ax, ay, bx, by, cx, cy)
    o2 = _orient(ax, ay, bx, by, dx, dy)
    o3 = _orient(cx, cy, dx, dy, ax, ay)
    o4 = _orient(cx, cy, dx, dy, bx, by)
    if o1 * o2 < 0 and o3 * o4 < 0:
        return True
    cont = set()
    if o1 == 0 and _dentro(cx, cy, ax, ay, bx, by):
        cont.add((cx, cy))
    if o2 == 0 and _dentro(dx, dy, ax, ay, bx, by):
        cont.add((dx, dy))
    if o3 == 0 and _dentro(ax, ay, cx, cy, dx, dy):
        cont.add((ax, ay))
    if o4 == 0 and _dentro(bx, by, cx, cy, dx, dy):
        cont.add((bx, by))
    if not cont:
        return False
    if len(cont) > 1:
        return True  # solape en un tramo
    p = next(iter(cont))
    au, av = su[8], sv[8]
    if au == av:
        pu, pv = su[9], sv[9]
        if abs(pu - pv) == 1:
            return False  # segmentos seguidos del mismo arco: comparten su vértice
        return not (cerrado[au] and p in ext[au] and {pu, pv} == {0, su[10]})  # primero y último de un arco cerrado: comparten el punto de cierre
    return not (p in ext[au] and p in ext[av] and p in ((ax, ay), (bx, by)) and p in ((cx, cy), (dx, dy)))


def _conflictos(arcos_pts: list, arcos_keep: list, ext: list, cerrado: list, celda: int) -> set:
    """Segmentos simplificados (arco, i, j) que chocan con otro o consigo mismos. Solo cuentan los que aún se pueden dividir (j - i > 1)."""
    segs = []
    for a, (pts, keep) in enumerate(zip(arcos_pts, arcos_keep)):
        ns = len(keep) - 1
        for pos in range(ns):
            i, j = keep[pos], keep[pos + 1]
            ax, ay = pts[i]
            bx, by = pts[j]
            if ax == bx and ay == by:
                continue  # segmento de longitud 0 (anillo del original que se toca a sí mismo): no choca con nada que no choque ya
            segs.append((min(ax, bx), min(ay, by), max(ax, bx), max(ay, by), ax, ay, bx, by, a, pos, ns - 1, i, j))
    rejilla: dict = {}
    for n, s in enumerate(segs):
        for cx in range(s[0] // celda, s[2] // celda + 1):
            for cy in range(s[1] // celda, s[3] // celda + 1):
                rejilla.setdefault((cx, cy), []).append(n)
    malos: set = set()
    for (cx, cy), lista in rejilla.items():
        m = len(lista)
        if m < 2:
            continue
        for u in range(m):
            su = segs[lista[u]]
            for v in range(u + 1, m):
                sv = segs[lista[v]]
                if su[0] > sv[2] or sv[0] > su[2] or su[1] > sv[3] or sv[1] > su[3]:
                    continue
                if max(su[0], sv[0]) // celda != cx or max(su[1], sv[1]) // celda != cy:
                    continue  # la pareja se comprueba solo en la celda de la esquina de su caja común
                if _choque(su, sv, ext, cerrado):
                    for s in (su, sv):
                        if s[12] - s[11] > 1:
                            malos.add((s[8], s[11], s[12]))
    return malos


def _en_borde_o_dentro(px, py, pts, i: int, j: int) -> int:
    """Posición de P respecto al polígono pts[i..j] (cerrado por el segmento pts[j]→pts[i]): 1 estrictamente dentro, 0 en el borde o fuera."""
    dentro = False
    x1, y1 = pts[j]
    for m in range(i, j + 1):
        x2, y2 = pts[m]
        if (y1 > py) != (y2 > py):
            dy = y2 - y1
            izq, der = (px - x1) * dy, (py - y1) * (x2 - x1)
            if (izq < der) if dy > 0 else (izq > der):
                dentro = not dentro
        if _orient(x1, y1, x2, y2, px, py) == 0 and _dentro(px, py, x1, y1, x2, y2):
            return 0
        x1, y1 = x2, y2
    return 1 if dentro else 0


def _tragados(arcos_pts: list, arcos_keep: list, muestras: dict, celda: int, cajas: dict) -> set:
    """Segmentos simplificados (arco, i, j) cuya región entre el tramo original y el atajo deja estrictamente dentro un vértice de muestra de OTRO arco."""
    malos: set = set()
    for a, (pts, keep) in enumerate(zip(arcos_pts, arcos_keep)):
        for pos in range(len(keep) - 1):
            i, j = keep[pos], keep[pos + 1]
            if j - i < 2:
                continue
            caja = cajas.get((a, i, j))
            if caja is None:
                xs = [p[0] for p in pts[i:j + 1]]
                ys = [p[1] for p in pts[i:j + 1]]
                caja = cajas[(a, i, j)] = (min(xs), min(ys), max(xs), max(ys))
            for cx in range(caja[0] // celda, caja[2] // celda + 1):
                for cy in range(caja[1] // celda, caja[3] // celda + 1):
                    for x, y, b in muestras.get((cx, cy), ()):
                        if b != a and caja[0] < x < caja[2] and caja[1] < y < caja[3] and _en_borde_o_dentro(x, y, pts, i, j):
                            malos.add((a, i, j))
    return malos


def simplificar_cobertura(geometrias: dict, tolerancia: float, decimales: int = 8) -> dict:
    """Simplifica a la vez todos los distritos de un territorio sin romper las fronteras que comparten. Ver la cabecera del fichero.

    `geometrias`: {id de distrito: geometría GeoJSON Polygon|MultiPolygon}; `tolerancia`: grados; `decimales`: redondeo de las coordenadas.
    Devuelve {id: geometría simplificada} con la misma estructura. Lanza ValueError ante otro tipo de geometría.
    """
    esc = 10 ** decimales
    tol2 = (tolerancia * esc) ** 2
    ids = sorted(geometrias)
    pos = {d: i for i, d in enumerate(ids)}

    anillos: list = []  # (distrito, puntos enteros o None, anillo original)
    forma: dict = {}
    for d in ids:
        g = geometrias[d]
        tipo = g.get("type")
        if tipo == "Polygon":
            polis = [g["coordinates"]]
        elif tipo == "MultiPolygon":
            polis = g["coordinates"]
        else:
            raise ValueError(f"geometría no soportada: {tipo}")
        estructura = []
        for poli in polis:
            indices = []
            for anillo in poli:
                indices.append(len(anillos))
                anillos.append((d, _anillo_entero(anillo, esc, decimales), anillo))
            estructura.append(indices)
        forma[d] = (tipo, estructura)

    aristas: dict = {}  # arista sin sentido → máscara de los distritos que la tienen
    vertices: dict = {}  # vértice → máscara de los distritos que lo tienen
    for d, pts, _ in anillos:
        if pts is None:
            continue
        bit = 1 << pos[d]
        for i in range(len(pts) - 1):
            p, q = pts[i], pts[i + 1]
            k = (p, q) if p < q else (q, p)
            aristas[k] = aristas.get(k, 0) | bit
            vertices[p] = vertices.get(p, 0) | bit

    arcos_pts: list = []  # cada arco, una sola vez, en su forma canónica
    id_arco: dict = {}

    def arco(canon: tuple) -> int:
        a = id_arco.get(canon)
        if a is None:
            a = id_arco[canon] = len(arcos_pts)
            arcos_pts.append(canon)
        return a

    planes: dict = {}
    for i, (_, pts, _o) in enumerate(anillos):
        if pts is None:
            continue
        plan = _plan_anillo(pts, aristas, vertices)
        planes[i] = ("c", arco(plan[1]), plan[2]) if plan[0] == "c" else ("a", [(arco(c), inv) for c, inv in plan[1]])
    ext = [{p[0], p[-1]} for p in arcos_pts]
    cerrado = [p[0] == p[-1] for p in arcos_pts]
    arcos_keep = [_dp_indices(p, tol2) for p in arcos_pts]

    def de_arcos(plan: tuple) -> list:
        return [plan[1]] if plan[0] == "c" else [a for a, _ in plan[1]]

    def puntos_anillo(plan: tuple) -> int:
        if plan[0] == "c":
            return len(arcos_keep[plan[1]])
        return 1 + sum(len(arcos_keep[a]) - 1 for a, _ in plan[1])

    for _ in range(4):  # un anillo que pierde su forma conserva todos sus arcos (y con ellos los de sus vecinos)
        malos = [plan for plan in planes.values() if puntos_anillo(plan) < 4]
        if not malos:
            break
        for plan in malos:
            for a in de_arcos(plan):
                arcos_keep[a] = list(range(len(arcos_pts[a])))

    celda = max(int(tolerancia * esc) * 10, 1000)
    muestras: dict = {}  # celda → vértices de muestra (el primero y el central de cada arco) para ver si un atajo se traga un anillo
    for b, p in enumerate(arcos_pts):
        for q in {p[0], p[len(p) // 2]}:
            muestras.setdefault((q[0] // celda, q[1] // celda), []).append((q[0], q[1], b))
    cajas: dict = {}

    def malos_ahora() -> set:
        return _conflictos(arcos_pts, arcos_keep, ext, cerrado, celda) | _tragados(arcos_pts, arcos_keep, muestras, celda, cajas)

    for _ in range(RONDAS_MAXIMAS):
        malos = malos_ahora()
        if not malos:
            break
        for a, i, j in sorted(malos):
            _, k = _mas_lejano(arcos_pts[a], i, j)
            if k != -1:
                insort(arcos_keep[a], k)
    else:
        for a, i, j in sorted(malos_ahora()):
            arcos_keep[a] = list(range(len(arcos_pts[a])))

    simpl = [[p[i] for i in keep] for p, keep in zip(arcos_pts, arcos_keep)]

    def montar(plan: tuple, primero: tuple) -> list:
        if plan[0] == "c":
            r = simpl[plan[1]]
            anillo = r[::-1] if plan[2] else list(r)
        else:
            anillo = []
            for a, invertido in plan[1]:
                parte = simpl[a][::-1] if invertido else simpl[a]
                anillo.extend(parte if not anillo else parte[1:])
        if anillo[0] != primero and primero in anillo[:-1]:  # el anillo empieza donde empezaba el original, si ese vértice sobrevive (salida estable y fácil de comparar)
            k = anillo.index(primero)
            anillo = anillo[k:-1] + anillo[:k] + [primero]
        return anillo

    salida: dict = {}
    for d in ids:
        tipo, estructura = forma[d]
        polis = []
        for indices in estructura:
            rings = []
            for i in indices:
                _, pts, original = anillos[i]
                rings.append(original if pts is None else [[x / esc, y / esc] for x, y in montar(planes[i], pts[0])])
            polis.append(rings)
        salida[d] = {"type": tipo, "coordinates": polis[0] if tipo == "Polygon" else polis}
    return salida
