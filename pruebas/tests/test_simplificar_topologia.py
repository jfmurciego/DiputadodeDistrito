#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: simplificación de los distritos de un territorio por arcos compartidos (`simplificar_topologia`, M-A6-08)
VERSIÓN: 1.0.0 · FECHA: 2026-12-19 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: comprobadores propios con aritmética ENTERA (sin shapely ni skips): un grafo plano (dos segmentos distintos solo se tocan en un extremo común), anillos sin
  vértices repetidos y la posición de un punto respecto a un anillo. Casos que el Douglas-Peucker anillo a anillo rompía: frontera compartida distinta en cada vecino,
  nodo que desaparece donde cambia el vecino, enclave y su hueco, anillo menor que la tolerancia, atajos que cruzan (ríos de 1,8 tolerancias de ancho; se comprueba que el
  DP a secas SÍ los rompe), hueco que se queda fuera de su cáscara, islote que cae dentro de la muesca de otro distrito. Más: DP iterativo (sin recursión), determinismo,
  estructura de salida, redondeo, tipos no soportados y su uso desde `publicar_doble_vuelta.procesar_geometria`. Las cifras de la geometría real (52 territorios, 407
  distritos) se miden con `generar_datos_abiertos.py --materializar` y van en la PR: necesitan red y no valen para una prueba unitaria.
"""
import copy
import json
import math
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import publicar_doble_vuelta as pdv  # noqa: E402
import simplificar_topologia as st  # noqa: E402

TOL = 0.0005  # grados: la tolerancia de la doble vuelta publicada
ESC = 10 ** 8
X0, Y0 = 0.01, 40.0  # origen de los ejemplos; sus coordenadas se dan en TOLERANCIAS (1 unidad = TOL)


def en_grados(x: float, y: float) -> list:
    return [round(X0 + x * TOL, 8), round(Y0 + y * TOL, 8)]


def poligono(*anillos) -> dict:
    """Polygon GeoJSON con anillos dados en tolerancias."""
    return {"type": "Polygon", "coordinates": [[en_grados(x, y) for x, y in a] for a in anillos]}


def multipoligono(*poligonos) -> dict:
    return {"type": "MultiPolygon", "coordinates": [poligono(*p)["coordinates"] for p in poligonos]}


# ---- comprobadores exactos (enteros: x·10^8) ----

def enteros(anillo: list) -> list:
    return [(round(c[0] * ESC), round(c[1] * ESC)) for c in anillo]


def anillos_de(g: dict) -> list:
    polis = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
    return [a for p in polis for a in p]


def orient(a, b, c) -> int:
    v = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    return (v > 0) - (v < 0)


def en_caja(p, a, b) -> bool:
    return min(a[0], b[0]) <= p[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= p[1] <= max(a[1], b[1])


def se_tocan_mal(s, t) -> bool:
    """Dos segmentos distintos de un grafo plano solo pueden tocarse en un extremo que sea de los dos: ni cruce, ni T, ni solape."""
    a, b = s
    c, d = t
    o1, o2, o3, o4 = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
    if o1 * o2 < 0 and o3 * o4 < 0:
        return True
    for p, (u, v), o in ((c, (a, b), o1), (d, (a, b), o2), (a, (c, d), o3), (b, (c, d), o4)):
        if o == 0 and p != u and p != v and en_caja(p, u, v):
            return True
    return False


def problemas(geometrias: dict) -> list:
    """Defectos de una cobertura: anillos abiertos o de menos de 4 puntos, vértices repetidos, segmentos de longitud 0 y pares de segmentos que se tocan mal.
    Una arista que dos distritos comparten (el mismo segmento en sentidos opuestos) cuenta una sola vez."""
    malos, segs = [], set()
    for d, g in geometrias.items():
        for anillo in anillos_de(g):
            p = enteros(anillo)
            if len(p) < 4 or p[0] != p[-1]:
                malos.append((d, "anillo abierto o de menos de 4 puntos"))
            if len(set(p[:-1])) != len(p) - 1:
                malos.append((d, "vértice repetido"))
            for i in range(len(p) - 1):
                if p[i] == p[i + 1]:
                    malos.append((d, "segmento de longitud 0"))
                else:
                    segs.add(tuple(sorted((p[i], p[i + 1]))))
    segs = sorted(segs)
    cajas = [(min(s[0][0], s[1][0]), max(s[0][0], s[1][0]), min(s[0][1], s[1][1]), max(s[0][1], s[1][1])) for s in segs]
    orden = sorted(range(len(segs)), key=lambda i: cajas[i][0])
    for u, i in enumerate(orden):
        for j in orden[u + 1:]:
            if cajas[j][0] > cajas[i][1]:
                break
            if cajas[j][2] <= cajas[i][3] and cajas[i][2] <= cajas[j][3] and se_tocan_mal(segs[i], segs[j]):
                malos.append(("segmentos", segs[i], segs[j]))
    return malos


def posicion(p, anillo_ent: list) -> int:
    """1 estrictamente dentro, 0 en el borde, -1 fuera del anillo (exacto)."""
    dentro = False
    x1, y1 = anillo_ent[-1]
    for x2, y2 in anillo_ent:
        if orient((x1, y1), (x2, y2), p) == 0 and en_caja(p, (x1, y1), (x2, y2)):
            return 0
        if (y1 > p[1]) != (y2 > p[1]):
            dy = y2 - y1
            izq, der = (p[0] - x1) * dy, (p[1] - y1) * (x2 - x1)
            if (izq < der) if dy > 0 else (izq > der):
                dentro = not dentro
        x1, y1 = x2, y2
    return 1 if dentro else -1


def ciclo(anillo: list) -> tuple:
    """Forma canónica de un anillo: sin el punto de cierre, desde su vértice menor y en el sentido que ordena menor."""
    p = enteros(anillo)[:-1]
    i = p.index(min(p))
    r = p[::-1]
    j = r.index(min(r))
    return min(tuple(p[i:] + p[:i]), tuple(r[j:] + r[:j]))


def desvio_maximo(original: list, simple: list) -> float:
    """Mayor distancia (en grados) de un vértice del anillo original a la línea simplificada."""
    o, s = enteros(original), enteros(simple)
    peor = 0.0
    for px, py in o:
        mejor = None
        for (ax, ay), (bx, by) in zip(s, s[1:]):
            dx, dy = bx - ax, by - ay
            l2 = dx * dx + dy * dy
            t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
            d = math.hypot(px - ax - t * dx, py - ay - t * dy)
            mejor = d if mejor is None or d < mejor else mejor
        peor = max(peor, mejor)
    return peor / ESC


def vertices_en_banda(g: dict, x: float, ancho: float = 2.0) -> set:
    """Vértices del primer anillo de `g` a menos de `ancho` tolerancias de la vertical x (dada en tolerancias)."""
    cx = round((X0 + x * TOL) * ESC)
    return {p for p in enteros(anillos_de(g)[0]) if abs(p[0] - cx) < ancho * TOL * ESC}


class Lcg:
    """Generador congruencial fijo: los ejemplos «aleatorios» no dependen de la versión de Python."""

    def __init__(self, semilla: int):
        self.x = (semilla * 2862933555777941757 + 3037000493) & ((1 << 64) - 1)

    def entre(self, a: float, b: float) -> float:
        self.x = (self.x * 6364136223846793005 + 1442695040888963407) & ((1 << 64) - 1)
        return a + (b - a) * ((self.x >> 11) / float(1 << 53))


def rio(semilla: int, n: int = 40) -> list:
    """Anillo de un distrito alargado y quebrado (un río): n vértices por orilla, uno cada 6 tolerancias, 1,8 tolerancias de ancho y ruido de ±0,9 en cada orilla."""
    r = Lcg(semilla)
    y, arriba, abajo = 0.0, [], []
    for i in range(n):
        y += r.entre(-7.2, 7.2)
        arriba.append((6.0 * i, y + 0.9 + r.entre(-0.9, 0.9)))
        abajo.append((6.0 * i, y - 0.9 + r.entre(-0.9, 0.9)))
    return abajo + arriba[::-1] + abajo[:1]


def circulo(cx: float, cy: float, radio: float, n: int, onda: float = 0.2, sentido: int = 1) -> list:
    """n vértices sobre una circunferencia con una ondulación de ±`onda` tolerancias (todo en tolerancias); anillo cerrado."""
    pts = [(cx + (radio + onda * (1 if i % 2 else -1)) * math.cos(sentido * 2 * math.pi * i / n),
            cy + (radio + onda * (1 if i % 2 else -1)) * math.sin(sentido * 2 * math.pi * i / n)) for i in range(n)]
    return pts + pts[:1]


def borde_ruidoso(x: float, y0: float, y1: float, n: int, ruido: float = 0.3) -> list:
    """Frontera vertical de (x, y0) a (x, y1) con n puntos intermedios que oscilan ±ruido tolerancias."""
    return [(x, y0)] + [(x + (ruido if i % 2 else -ruido), y0 + (y1 - y0) * (i + 1) / (n + 1)) for i in range(n)] + [(x, y1)]


def dp_del_arco(anillo: list) -> list:
    """Lo que daría Douglas-Peucker a secas sobre un anillo aislado (arco cerrado desde su vértice menor, en forma canónica): el punto de partida que la herramienta repara."""
    p = enteros(anillo)[:-1]
    i = p.index(min(p))
    arco = p[i:] + p[:i] + [p[i]]
    arco = list(min(tuple(arco), tuple(arco[::-1])))
    return st.douglas_peucker_entero(arco, (TOL * ESC) ** 2)


def a_geometria(pts_enteros: list) -> dict:
    return {"type": "Polygon", "coordinates": [[[x / ESC, y / ESC] for x, y in pts_enteros]]}


class DouglasPeuckerEntero(unittest.TestCase):
    def test_quita_lo_que_cae_dentro_de_la_tolerancia(self):
        pts = [(0, 0), (5, 1), (10, 0), (10, 10)]
        self.assertEqual(st.douglas_peucker_entero(pts, 4), [(0, 0), (10, 0), (10, 10)])  # (5,1) está a 1 < 2
        self.assertEqual(st.douglas_peucker_entero(pts, 0.25), pts)  # a 1 > 0,5 se queda

    def test_tolerancia_cero_o_dos_puntos_no_toca_nada(self):
        pts = [(0, 0), (1, 1), (2, 0), (3, 1)]
        self.assertEqual(st.douglas_peucker_entero(pts, 0), pts)
        self.assertEqual(st.douglas_peucker_entero(pts[:2], 100), pts[:2])
        self.assertEqual(st.douglas_peucker_entero([], 100), [])

    def test_distancia_al_segmento_no_a_la_recta(self):
        # (15,0) está sobre la recta (0,0)-(10,0) pero a 5 del SEGMENTO: con tolerancia 1 se queda
        self.assertEqual(st.douglas_peucker_entero([(0, 0), (15, 0), (10, 0)], 1), [(0, 0), (15, 0), (10, 0)])

    def test_anillo_cerrado_con_cuerda_nula(self):
        # primero == último: la cuerda mide 0 y se usa la distancia al punto
        cuadrado = [(0, 0), (10, 0), (10, 10), (0, 10), (0, 0)]
        self.assertEqual(st.douglas_peucker_entero(cuadrado, 1), cuadrado)
        self.assertEqual(st.douglas_peucker_entero([(0, 0), (1, 0), (0, 1), (0, 0)], 4), [(0, 0), (0, 0)])  # menor que la tolerancia: quedan los dos extremos

    def test_no_es_recursivo(self):
        # zigzag donde cada paso separa un solo punto: una recursión de DP pasaría de los 1000 niveles
        pts = [(i, 0 if i % 2 == 0 else 1000) for i in range(1300)]
        self.assertEqual(st.douglas_peucker_entero(pts, 1.0), pts)  # todos a cientos de unidades de su cuerda: se quedan todos


class SimplificarCobertura(unittest.TestCase):
    def sin_problemas(self, salida: dict):
        self.assertEqual(problemas(salida), [])

    # ---- fronteras compartidas ----

    def test_la_frontera_compartida_sale_igual_en_los_dos_distritos(self):
        borde = borde_ruidoso(10, 0, 10, 80)
        a = poligono([(0, 0)] + borde + [(0, 10), (0, 0)])
        b = poligono([(10, 0), (20, 0), (20, 10)] + borde[::-1])
        salida = st.simplificar_cobertura({1: a, 2: b}, TOL)
        self.sin_problemas(salida)
        self.assertEqual(vertices_en_banda(salida[1], 10), vertices_en_banda(salida[2], 10))
        self.assertEqual(len(vertices_en_banda(salida[1], 10)), 2)  # el ruido de ±0,3 tolerancias desaparece: queda la recta entre los dos nodos
        self.assertEqual(len(vertices_en_banda(a, 10)), 82)
        for d, g in ((1, a), (2, b)):
            self.assertLess(len(anillos_de(salida[d])[0]), len(anillos_de(g)[0]) // 10)

    def test_el_resultado_solo_usa_vertices_del_original_y_respeta_la_tolerancia(self):
        borde = borde_ruidoso(10, 0, 10, 80, ruido=0.6)
        a = poligono([(0, 0)] + borde + [(0, 10), (0, 0)])
        b = poligono([(10, 0), (20, 0), (20, 10)] + borde[::-1])
        salida = st.simplificar_cobertura({1: a, 2: b}, TOL)
        for d, g in ((1, a), (2, b)):
            self.assertLessEqual(set(enteros(anillos_de(salida[d])[0])), set(enteros(anillos_de(g)[0])))  # no inventa vértices
            self.assertLessEqual(desvio_maximo(anillos_de(g)[0], anillos_de(salida[d])[0]), TOL * 1.0000001)

    def test_el_nodo_donde_cambia_el_vecino_se_conserva_aunque_este_alineado(self):
        # (10,10) está EXACTAMENTE sobre la recta (10,0)-(10,20) del lado derecho del distrito 1: Douglas-Peucker lo quitaría, pero es donde empieza el vecino
        izquierdo = poligono([(10, 0), (10, 10), (10, 20), (0, 20), (0, 0), (10, 0)])  # empieza en la esquina de abajo: el DP a secas vería los tres puntos de la derecha en línea
        abajo = poligono([(10, 0), (20, 0), (20, 10), (10, 10), (10, 0)])
        arriba = poligono([(10, 10), (20, 10), (20, 20), (10, 20), (10, 10)])
        nodo = enteros([en_grados(10, 10)])[0]
        for nombre, geos in (("tres distritos que se juntan", {1: izquierdo, 2: abajo, 3: arriba}), ("el vecino acaba a mitad de la arista", {1: izquierdo, 2: abajo})):
            with self.subTest(nombre):
                salida = st.simplificar_cobertura(geos, TOL)
                self.sin_problemas(salida)
                for d in geos:
                    self.assertIn(nodo, enteros(anillos_de(salida[d])[0]), f"distrito {d}")

    def test_el_vertice_donde_otro_distrito_toca_se_conserva(self):
        # el distrito 2 toca al 1 en un solo punto, (10,4;10), a 0,4 tolerancias de la recta (10,0)-(10,20): sin él, el 1 pasaría de largo y el 2 quedaría separado
        uno = poligono([(0, 0), (10, 0), (10.4, 10), (10, 20), (0, 20), (0, 0)])
        dos = poligono([(10.4, 10), (20, 5), (20, 15), (10.4, 10)])
        salida = st.simplificar_cobertura({1: uno, 2: dos}, TOL)
        self.sin_problemas(salida)
        contacto = enteros([en_grados(10.4, 10)])[0]
        for d in (1, 2):
            self.assertIn(contacto, enteros(anillos_de(salida[d])[0]), f"distrito {d}")

    def test_enclave_y_su_hueco_se_simplifican_igual(self):
        hueco = circulo(15, 15, 5, 48)
        fuera = poligono([(0, 0), (30, 0), (30, 30), (0, 30), (0, 0)], hueco)
        enclave = poligono(hueco[::-1])  # el enclave recorre el mismo anillo al revés
        salida = st.simplificar_cobertura({1: fuera, 2: enclave}, TOL)
        self.sin_problemas(salida)
        self.assertEqual(ciclo(anillos_de(salida[1])[1]), ciclo(anillos_de(salida[2])[0]))
        self.assertTrue(4 < len(anillos_de(salida[2])[0]) < 25)  # sigue siendo un anillo, con bastantes menos de los 48 vértices
        self.assertEqual(anillos_de(salida[1])[0], [en_grados(0, 0), en_grados(30, 0), en_grados(30, 30), en_grados(0, 30), en_grados(0, 0)])

    def test_isla_suelta_con_estructura_multipoligono(self):
        cuerpo = [(0, 0), (20, 0), (20, 20), (0, 20), (0, 0)]
        geos = {5: multipoligono([cuerpo], [circulo(40, 10, 6, 40)]), 2: poligono([(20, 0), (30, 0), (30, 20), (20, 20), (20, 0)])}
        salida = st.simplificar_cobertura(geos, TOL)
        self.sin_problemas(salida)
        self.assertEqual(salida[5]["type"], "MultiPolygon")
        self.assertEqual([len(p) for p in salida[5]["coordinates"]], [1, 1])  # mismos polígonos y anillos, en el mismo orden
        self.assertEqual(salida[5]["coordinates"][0][0][0], en_grados(0, 0))  # el anillo sigue empezando donde empezaba
        self.assertTrue(4 < len(salida[5]["coordinates"][1][0]) < 30)  # la isla (sin vecinos: un arco cerrado) también se simplifica
        self.assertEqual(salida[2]["type"], "Polygon")

    def test_un_anillo_menor_que_la_tolerancia_no_se_pierde(self):
        grande = poligono([(0, 0), (10, 0), (10, 4), (10, 4.2), (10, 10), (0, 10), (0, 0)])
        diminuto = poligono([(10, 4), (10.2, 4), (10.2, 4.2), (10, 4.2), (10, 4)])
        salida = st.simplificar_cobertura({1: grande, 2: diminuto}, TOL)
        self.sin_problemas(salida)
        self.assertEqual(salida[2], diminuto)  # 0,2 tolerancias de lado: el DP lo dejaría en 3 puntos; se queda con sus 4 esquinas
        self.assertIn(enteros([en_grados(10, 4.2)])[0], enteros(anillos_de(salida[1])[0]))  # y la frontera que comparte con el grande, igual

    def test_tolerancia_cero_devuelve_lo_mismo(self):
        geos = {1: poligono([(0, 0), (10, 0), (10, 10), (0, 10), (0, 0)]), 2: poligono([(10, 0), (20, 0), (20, 10), (10, 10), (10, 0)])}
        self.assertEqual(st.simplificar_cobertura(geos, 0.0), geos)

    # ---- choques y atajos que se tragan a otros ----

    def test_los_atajos_que_se_cruzan_se_reparan(self):
        cruzados = 0
        for semilla in range(1, 13):
            original = poligono(rio(semilla))
            self.assertEqual(problemas({1: original}), [], f"el río {semilla} de partida ya es inválido")
            cruzados += bool(problemas({1: a_geometria(dp_del_arco(original["coordinates"][0]))}))
            salida = st.simplificar_cobertura({1: original}, TOL)
            self.assertEqual(problemas(salida), [], f"río {semilla}")
            anillo = anillos_de(salida[1])[0]
            self.assertLess(len(anillo), len(original["coordinates"][0]), f"río {semilla}: no simplifica")
            self.assertLessEqual(desvio_maximo(original["coordinates"][0], anillo), TOL * 1.0000001, f"río {semilla}")
        self.assertGreaterEqual(cruzados, 5)  # el ejemplo vale: el DP a secas rompe más de la mitad de estos ríos (7 de 12)

    def test_el_hueco_no_queda_fuera_de_su_cascara(self):
        # un mordisco de 0,8 tolerancias en el borde de la cáscara guarda el hueco: sin él, el atajo recto deja el hueco FUERA sin llegar a cruzarlo
        cascara = [(0, 0), (4, 0), (5, -0.8), (6, 0), (10, 0), (10, 10), (0, 10), (0, 0)]
        hueco = [(4.9, -0.1), (5.1, -0.1), (5.0, -0.3), (4.9, -0.1)]
        g = poligono(cascara, hueco)
        self.assertEqual({posicion(p, dp_del_arco(g["coordinates"][0])) for p in enteros(g["coordinates"][1])[:-1]}, {-1})  # DP a secas: fuera
        salida = st.simplificar_cobertura({1: g}, TOL)
        self.sin_problemas(salida)
        cas = enteros(anillos_de(salida[1])[0])
        self.assertEqual({posicion(p, cas) for p in enteros(anillos_de(salida[1])[1])[:-1]}, {1})  # dentro, estrictamente
        self.assertEqual(anillos_de(salida[1])[1], g["coordinates"][1])  # el hueco, intacto
        self.assertLess(len(cas), len(cascara))  # y la cáscara sigue simplificándose

    def test_un_islote_no_cae_dentro_del_atajo_de_otro_distrito(self):
        # el distrito 1 tiene una muesca de 0,8 tolerancias; el 2 es un islote DENTRO de la muesca (fuera del 1): el atajo recto lo metería dentro del 1
        uno = poligono([(0, 0), (10, 0), (10, 10), (6, 10), (5, 9.2), (4, 10), (0, 10), (0, 0)])
        dos = poligono([(4.9, 9.9), (5.1, 9.9), (5.0, 9.7), (4.9, 9.9)])
        self.assertEqual({posicion(p, dp_del_arco(uno["coordinates"][0])) for p in enteros(dos["coordinates"][0])[:-1]}, {1})  # DP a secas: dentro
        salida = st.simplificar_cobertura({1: uno, 2: dos}, TOL)
        self.sin_problemas(salida)
        marco = enteros(anillos_de(salida[1])[0])
        self.assertEqual({posicion(p, marco) for p in enteros(anillos_de(salida[2])[0])[:-1]}, {-1})  # fuera, como en el original
        self.assertIn(enteros([en_grados(5, 9.2)])[0], marco)  # la muesca sigue

    def test_si_se_agotan_las_rondas_los_arcos_que_chocan_se_dejan_enteros(self):
        casos = {"río": {1: poligono(rio(1))},
                 "hueco": {1: poligono([(0, 0), (4, 0), (5, -0.8), (6, 0), (10, 0), (10, 10), (0, 10), (0, 0)], [(4.9, -0.1), (5.1, -0.1), (5.0, -0.3), (4.9, -0.1)])}}
        self.assertNotEqual(problemas({1: a_geometria(dp_del_arco(casos["río"][1]["coordinates"][0]))}), [])  # el río 1 es de los que el DP a secas rompe
        for caso, geos in casos.items():
            with self.subTest(caso), mock.patch.object(st, "RONDAS_MAXIMAS", 0):
                salida = st.simplificar_cobertura(geos, TOL)
                self.sin_problemas(salida)
                self.assertEqual(salida, geos)  # el único arco que choca se queda con todos sus puntos

    # ---- salida ----

    def test_estructura_y_orden_de_salida(self):
        geos = {7: poligono([(0, 0), (20, 0), (20, 20), (0, 20), (0, 0)], circulo(10, 10, 4, 20)),
                3: multipoligono([[(30, 0), (50, 0), (50, 20), (30, 20), (30, 0)]], [[(60, 0), (80, 0), (80, 20), (60, 20), (60, 0)], circulo(70, 10, 4, 20, sentido=-1)]),
                5: poligono([(20, 0), (30, 0), (30, 20), (20, 20), (20, 0)])}
        copia = copy.deepcopy(geos)
        salida = st.simplificar_cobertura(geos, TOL)
        self.assertEqual(geos, copia)  # la entrada no se toca
        self.assertEqual(sorted(salida), [3, 5, 7])
        forma = {d: (g["type"], [len(p) for p in (g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]])]) for d, g in salida.items()}
        self.assertEqual(forma, {7: ("Polygon", [2]), 3: ("MultiPolygon", [1, 2]), 5: ("Polygon", [1])})
        self.sin_problemas(salida)
        for g in salida.values():
            for anillo in anillos_de(g):
                self.assertEqual(anillo[0], anillo[-1])
                self.assertIsInstance(anillo[0][0], float)

    def test_el_orden_de_los_distritos_en_la_entrada_no_cambia_nada(self):
        borde = borde_ruidoso(10, 0, 20, 60)
        geos = {1: poligono([(0, 0)] + borde + [(0, 20), (0, 0)]),
                2: poligono([(10, 0), (20, 0), (20, 20)] + borde[::-1]),
                3: poligono([(20, 0), (30, 0), (30, 20), (20, 20), (20, 0)])}
        derecho = st.simplificar_cobertura(geos, TOL)
        al_reves = st.simplificar_cobertura({d: geos[d] for d in sorted(geos, reverse=True)}, TOL)
        self.assertEqual(json.dumps(derecho, sort_keys=True), json.dumps(al_reves, sort_keys=True))
        self.assertEqual(json.dumps(derecho, sort_keys=True), json.dumps(st.simplificar_cobertura(geos, TOL), sort_keys=True))

    def test_decimales_redondea_las_coordenadas(self):
        anillo = [[0.123456, 0.654321], [1.123456, 0.654321], [1.123456, 1.654321], [0.123456, 1.654321], [0.123456, 0.654321]]
        g = {"type": "Polygon", "coordinates": [anillo]}
        self.assertEqual(st.simplificar_cobertura({1: g}, 0.0, decimales=3)[1]["coordinates"][0],
                         [[0.123, 0.654], [1.123, 0.654], [1.123, 1.654], [0.123, 1.654], [0.123, 0.654]])
        self.assertEqual(st.simplificar_cobertura({1: g}, 0.0)[1], g)  # con los 8 decimales por defecto no cambia nada

    def test_un_anillo_que_se_colapsa_con_el_redondeo_se_devuelve_tal_cual(self):
        g = {"type": "Polygon", "coordinates": [[[0.1, 0.1], [0.1000001, 0.1], [0.1, 0.1000001], [0.1, 0.1]]]}
        self.assertEqual(st.simplificar_cobertura({1: g}, TOL, decimales=3), {1: g})

    def test_geometria_no_soportada(self):
        for g in ({"type": "Point", "coordinates": [0, 0]}, {"type": "GeometryCollection", "geometries": []}, {"coordinates": []}):
            with self.subTest(tipo=g.get("type")):
                with self.assertRaisesRegex(ValueError, "no soportada"):
                    st.simplificar_cobertura({1: g}, TOL)

    def test_sin_distritos(self):
        self.assertEqual(st.simplificar_cobertura({}, TOL), {})


class ConLaDobleVuelta(unittest.TestCase):
    def test_procesar_geometria_simplifica_con_las_fronteras_compartidas(self):
        borde = borde_ruidoso(10, 0, 10, 80)
        feats = [{"type": "Feature", "properties": {"distrito": n, "poblacion": 10}, "geometry": poligono(anillo)}
                 for n, anillo in ((1, [(0, 0)] + borde + [(0, 10), (0, 0)]), (2, [(10, 0), (20, 0), (20, 10)] + borde[::-1]))]
        entrada = json.dumps({"type": "FeatureCollection", "features": feats}).encode()
        salida = pdv.procesar_geometria("nac99", entrada, {1, 2})
        self.assertEqual(salida, pdv.procesar_geometria("nac99", entrada, {1, 2}))  # determinista
        gj = json.loads(salida)
        self.assertEqual([f["properties"] for f in gj["features"]], [{"district_id": 1}, {"district_id": 2}])
        geos = {f["properties"]["district_id"]: f["geometry"] for f in gj["features"]}
        self.assertEqual(problemas(geos), [])
        self.assertEqual(vertices_en_banda(geos[1], 10), vertices_en_banda(geos[2], 10))  # la frontera es la misma en los dos
        self.assertEqual(len(vertices_en_banda(geos[1], 10)), 2)
        self.assertEqual(pdv.DECIMALES, 8)  # redondear a 5 decimales ya rompía la geometría de las ciudades densas aunque no se simplificara nada


if __name__ == "__main__":
    unittest.main()
