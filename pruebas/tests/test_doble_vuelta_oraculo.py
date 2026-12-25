#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: oráculo independiente de la doble vuelta con coaliciones (M-A5-03, auditoría 18-12-2026)
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: `motor/herramientas/doble_vuelta.py` se contrasta con un oráculo escrito aparte, solo a partir de la definición pública
  (README «Doble vuelta» y `metodo.md`) y de `archivo/docs/ESTUDIOS/T409_DOBLE_VUELTA/DISENO.md` §2-§3 (empates, mismo bloque, sin bloque).
  El oráculo no importa nada del código bajo prueba y las coaliciones de cada escenario están escritas aquí, no leídas de `dv.ESCENARIOS`.
  Casos: (1) 20.000 distritos aleatorios con semilla fija × 3 escenarios = 60.000 resoluciones; (2) bordes escritos a mano;
  (3) las filas reales de 2023 del estudio T-476 (votos por partido y distrito + alias + bloques), contra el oráculo y contra
  el CSV de doble vuelta archivado; (4) mutantes del propio resolver (umbral, transferencia, desempate) que el oráculo debe detectar.
"""
from __future__ import annotations

import csv
import hashlib
import inspect
import json
import random
import sys
import types
import unittest
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import doble_vuelta as dv  # noqa: E402

# Definición pública: «Tres bloques» = dv_A, «Dos bloques» = dv_B, «Sin coaliciones» = dv_base.
COALICIONES = {
    "dv_base": frozenset(),
    "dv_A": frozenset({"Izquierdas", "Nacionalistas", "Derecha nacional"}),
    "dv_B": frozenset({"Izquierdas", "Derecha nacional"}),
}
PARTIDOS = ["AA", "BB", "CC", "DD", "EE", "FF", "GG"]
BLOQUES = ["Izquierdas", "Nacionalistas", "Derecha nacional", ""]
DISTRITOS_ALEATORIOS = 20000  # × 3 escenarios = 60.000 casos (≈1 s en local); semilla fija
SEMILLA = 20261218


def oraculo(votos: dict[str, int], bloque_de: dict[str, str], escenario: str) -> dict:
    """Doble vuelta tal como la define el texto público, escrita sin mirar `doble_vuelta.py`.

    Devuelve vuelta (1, 2 o None sin votos), candidatura ganadora, votos de primera vuelta de la primera candidatura
    y, en segunda vuelta, finalistas, votos de cada uno, abstención y empate."""
    unidos = COALICIONES[escenario]
    cands: dict[str, int] = defaultdict(int)  # candidatura → votos de primera vuelta
    bloque_cand: dict[str, str] = {}
    for partido, v in votos.items():
        if v <= 0:
            continue  # un partido sin votos no es candidatura
        b = bloque_de.get(partido, "")
        clave = "bloque:" + b if b and b in unidos else partido
        cands[clave] += v
        bloque_cand[clave] = b
    total = sum(cands.values())
    if total == 0:
        return {"vuelta": None, "ganadora": ""}
    # primera vuelta: más votos primero; empate → orden alfabético de la clave
    ranking = sorted(cands, key=lambda c: (-cands[c], c))
    primera = ranking[0]
    if 2 * cands[primera] > total:  # «supera la mitad»: la mitad exacta NO basta
        return {"vuelta": 1, "ganadora": primera, "votos_1v": cands[primera], "bloque_ganador": bloque_cand[primera]}
    fa, fb = ranking[0], ranking[1]
    finales = {fa: cands[fa], fb: cands[fb]}
    abstencion = 0
    for c in ranking[2:]:
        b = bloque_cand[c]
        hermanos = [f for f in (fa, fb) if b and bloque_cand[f] == b]  # finalistas de su mismo bloque
        if not hermanos:
            abstencion += cands[c]  # sin bloque o su bloque no tiene finalista: no cuenta en la segunda vuelta
        elif len(hermanos) == 1:
            finales[hermanos[0]] += cands[c]
        else:  # dos finalistas del mismo bloque: al más votado en primera vuelta (empate: alfabético)
            destino = min(hermanos, key=lambda f: (-cands[f], f))
            finales[destino] += cands[c]
    ganadora, perdedora = sorted(finales, key=lambda c: (-finales[c], c))
    empate_segundo = len(ranking) > 2 and cands[ranking[1]] == cands[ranking[2]]
    return {
        "vuelta": 2, "ganadora": ganadora, "votos_1v": cands[primera], "bloque_ganador": bloque_cand[ganadora],
        "fa": fa, "fb": fb, "va": finales[fa], "vb": finales[fb], "abstencion": abstencion,
        "empate": empate_segundo or finales[ganadora] == finales[perdedora],
        "cuota_2v": finales[ganadora] / (finales[fa] + finales[fb]),
        "total": total,
    }


def diferencias(fila: dict, esperado: dict) -> list[str]:
    """Campos en los que la fila del código y el oráculo no coinciden (vacío = coinciden)."""
    mal = []
    if esperado["vuelta"] is None:
        if fila["vuelta_decisiva"] != "" or fila["candidatura_ganadora"] != "":
            mal.append("sin votos: debía quedar vacío")
        return mal
    if str(fila["vuelta_decisiva"]) != str(esperado["vuelta"]):
        return [f"vuelta {fila['vuelta_decisiva']!r} ≠ {esperado['vuelta']}"]  # lo demás no es comparable
    if fila["candidatura_ganadora"] != esperado["ganadora"]:
        mal.append(f"ganadora {fila['candidatura_ganadora']} ≠ {esperado['ganadora']}")
    if fila["bloque_ganador"] != esperado["bloque_ganador"]:
        mal.append(f"bloque {fila['bloque_ganador']} ≠ {esperado['bloque_ganador']}")
    if int(fila["votos_1v"]) != esperado["votos_1v"]:
        mal.append(f"votos_1v {fila['votos_1v']} ≠ {esperado['votos_1v']}")
    if esperado["vuelta"] == 1:
        if int(fila["votos_abstencion"]) != 0 or fila["empate"] != "false":
            mal.append("primera vuelta: sin abstención ni empate")
        return mal
    for campo, clave in (("finalista_a", "fa"), ("finalista_b", "fb")):
        if fila[campo] != esperado[clave]:
            mal.append(f"{campo} {fila[campo]} ≠ {esperado[clave]}")
    for campo, clave in (("votos_a_2v", "va"), ("votos_b_2v", "vb"), ("votos_abstencion", "abstencion")):
        if int(fila[campo]) != esperado[clave]:
            mal.append(f"{campo} {fila[campo]} ≠ {esperado[clave]}")
    if fila["empate"] != ("true" if esperado["empate"] else "false"):
        mal.append(f"empate {fila['empate']} ≠ {esperado['empate']}")
    if abs(float(fila["cuota_ganador_2v"]) - esperado["cuota_2v"]) > 1e-6:
        mal.append(f"cuota_2v {fila['cuota_ganador_2v']} ≠ {esperado['cuota_2v']:.6f}")
    # conservación: lo de la primera vuelta = lo de la segunda + la abstención (DISENO.md §5)
    if int(fila["votos_a_2v"]) + int(fila["votos_b_2v"]) + int(fila["votos_abstencion"]) != esperado["total"]:
        mal.append("no se conservan los votos entre vueltas")
    return mal


def casos_aleatorios(n: int, semilla: int):
    """(votos, bloques, escenario) de n distritos aleatorios y reproducibles; cada uno se resuelve en los 3 escenarios."""
    rng = random.Random(semilla)
    for _ in range(n):
        siglas = rng.sample(PARTIDOS, rng.randint(0, len(PARTIDOS)))
        votos = {p: rng.choice([0, 1, 5, 10, 10, 20, 33, 50, 100, rng.randint(0, 200)]) for p in siglas}
        bloque_de = {p: b for p in PARTIDOS if (b := rng.choice(BLOQUES))}
        for escenario in COALICIONES:
            yield votos, bloque_de, escenario


def contar_discrepancias(resolver, casos) -> tuple[int, list]:
    n, mal = 0, []
    for votos, bloque_de, escenario in casos:
        n += 1
        malos = diferencias(resolver(votos, bloque_de, escenario), oraculo(votos, bloque_de, escenario))
        if malos:
            mal.append((escenario, votos, bloque_de, malos))
    return n, mal


def mutante(origen: str, nuevo: str):
    """Copia del módulo `doble_vuelta` con UNA línea cambiada (el control negativo del oráculo)."""
    fuente = inspect.getsource(dv)
    assert fuente.count(origen) == 1, f"la línea a mutar ya no existe una sola vez: {origen}"
    mod = types.ModuleType("doble_vuelta_mutante")
    exec(compile(fuente.replace(origen, nuevo), "doble_vuelta_mutante.py", "exec"), mod.__dict__)
    return mod


class Aleatorios(unittest.TestCase):
    def test_60000_casos_sin_discrepancias(self):
        n, mal = contar_discrepancias(dv.resolver, casos_aleatorios(DISTRITOS_ALEATORIOS, SEMILLA))
        self.assertEqual(n, 3 * DISTRITOS_ALEATORIOS)
        self.assertEqual(mal[:3], [], f"{len(mal)} discrepancias entre doble_vuelta.resolver y el oráculo")

    def test_la_muestra_cubre_las_dos_vueltas_y_todas_las_ramas(self):
        """Control de cobertura: sin esto, un generador que solo diera primeras vueltas pasaría vacío."""
        vistas = defaultdict(int)
        for votos, bloque_de, escenario in casos_aleatorios(2000, SEMILLA):
            o = oraculo(votos, bloque_de, escenario)
            vistas["sin_votos" if o["vuelta"] is None else f"vuelta{o['vuelta']}"] += 1
            if o["vuelta"] == 2:
                vistas["con_abstencion"] += o["abstencion"] > 0
                vistas["empate"] += o["empate"]
                vistas["finalista_bloque"] += o["fa"].startswith("bloque:") or o["fb"].startswith("bloque:")
        self.assertGreater(vistas["sin_votos"], 0)
        for rama in ("vuelta1", "vuelta2", "con_abstencion", "empate", "finalista_bloque"):
            self.assertGreater(vistas[rama], 20, f"rama poco cubierta: {rama}")


class Bordes(unittest.TestCase):
    """Casos límite con el resultado calculado a mano a partir de la definición pública."""
    B = {"PSOE": "Izquierdas", "SUMAR": "Izquierdas", "PP": "Derecha nacional", "VOX": "Derecha nacional",
         "ERC": "Nacionalistas", "PNV": "Nacionalistas"}

    def resolver(self, votos, escenario):
        return dv.resolver(votos, self.B, escenario)

    def test_la_mitad_exacta_no_basta(self):
        f = self.resolver({"PP": 50, "PSOE": 50}, "dv_base")
        self.assertEqual((f["vuelta_decisiva"], f["empate"]), (2, "true"))
        f = self.resolver({"PP": 51, "PSOE": 49}, "dv_base")
        self.assertEqual((f["vuelta_decisiva"], f["candidatura_ganadora"]), (1, "PP"))
        f = self.resolver({"PP": 50, "PSOE": 30, "ERC": 20}, "dv_base")
        self.assertEqual((f["vuelta_decisiva"], f["candidatura_ganadora"], f["votos_abstencion"]), (2, "PP", 20))

    def test_un_solo_candidato_gana_en_primera(self):
        f = self.resolver({"PP": 3, "PSOE": 0}, "dv_base")
        self.assertEqual((f["vuelta_decisiva"], f["candidatura_ganadora"]), (1, "PP"))

    def test_distrito_sin_votos_queda_vacio(self):
        for votos in ({}, {"PP": 0, "PSOE": 0}):
            f = self.resolver(votos, "dv_A")
            self.assertEqual((f["vuelta_decisiva"], f["candidatura_ganadora"], f["votos_1v"]), ("", "", 0))

    def test_tres_bloques_transfieren_al_finalista_de_su_bloque(self):
        # PP+VOX 50 (Derecha nacional), PSOE+SUMAR 35 (Izquierdas), ERC+PNV 15 (Nacionalistas): nadie supera la mitad
        v = {"PP": 30, "VOX": 20, "PSOE": 25, "SUMAR": 10, "ERC": 9, "PNV": 6}
        f = self.resolver(v, "dv_A")
        self.assertEqual((f["finalista_a"], f["finalista_b"]), ("bloque:Derecha nacional", "bloque:Izquierdas"))
        self.assertEqual((f["votos_a_2v"], f["votos_b_2v"], f["votos_abstencion"]), (50, 35, 15))
        self.assertEqual(f["candidatura_ganadora"], "bloque:Derecha nacional")
        # sin coaliciones, PP (30) y PSOE (25) pasan; VOX va con PP, SUMAR con PSOE; ERC y PNV no tienen finalista nacionalista
        f = self.resolver(v, "dv_base")
        self.assertEqual((f["finalista_a"], f["finalista_b"], f["votos_a_2v"], f["votos_b_2v"], f["votos_abstencion"]),
                         ("PP", "PSOE", 50, 35, 15))
        # dos bloques: los nacionalistas siguen por su cuenta (ERC 9, PNV 6) y se abstienen
        f = self.resolver(v, "dv_B")
        self.assertEqual((f["votos_a_2v"], f["votos_b_2v"], f["votos_abstencion"]), (50, 35, 15))

    def test_dos_finalistas_del_mismo_bloque_reciben_al_mas_votado_en_primera(self):
        # ERC 30 y PNV 25 son finalistas y del mismo bloque; BNG (10, Nacionalistas) va a ERC, el más votado; PP 20 y PSOE 15 se abstienen
        bloques = {**self.B, "BNG": "Nacionalistas"}
        f = dv.resolver({"ERC": 30, "PNV": 25, "BNG": 10, "PP": 20, "PSOE": 15}, bloques, "dv_base")
        self.assertEqual((f["finalista_a"], f["finalista_b"], f["votos_a_2v"], f["votos_b_2v"], f["votos_abstencion"]),
                         ("ERC", "PNV", 40, 25, 35))
        # sin finalista de su bloque, el voto no cuenta: ERC 26 y PNV 14 se abstienen ante PP 30 y PSOE 30 (empate: alfabético)
        f = self.resolver({"ERC": 26, "PNV": 14, "PP": 30, "PSOE": 30}, "dv_base")
        self.assertEqual((f["finalista_a"], f["finalista_b"], f["votos_abstencion"]), ("PP", "PSOE", 40))
        # dv_B no coaliga a los nacionalistas: ERC 40 y PNV 30 pasan solos y los bloques coaligados, sin finalista, se abstienen
        f = self.resolver({"ERC": 40, "PNV": 30, "PP": 20, "PSOE": 10}, "dv_B")
        self.assertEqual((f["finalista_a"], f["finalista_b"], f["votos_abstencion"]), ("ERC", "PNV", 30))

    def test_empates_por_orden_alfabetico_con_marca(self):
        f = self.resolver({"PSOE": 40, "PP": 40, "ERC": 20}, "dv_base")  # finalistas PP y PSOE: 40-40 tras abstenerse ERC
        self.assertEqual((f["candidatura_ganadora"], f["votos_a_2v"], f["votos_b_2v"], f["empate"]), ("PP", 40, 40, "true"))
        f = dv.resolver({"A": 40, "B": 20, "C": 20, "D": 20}, {}, "dv_base")  # empate por el segundo puesto: finalistas A y B
        self.assertEqual((f["finalista_a"], f["finalista_b"], f["empate"]), ("A", "B", "true"))

    def test_las_coaliciones_de_cada_escenario(self):
        """El clave `bloque:` solo aparece en los bloques coaligados del escenario."""
        v = {"PP": 30, "VOX": 20, "PSOE": 25, "SUMAR": 10, "ERC": 9, "PNV": 6}
        claves = {e: {self.resolver(v, e)["finalista_a"], self.resolver(v, e)["finalista_b"]} for e in COALICIONES}
        self.assertEqual(claves["dv_base"], {"PP", "PSOE"})
        self.assertEqual(claves["dv_A"], {"bloque:Derecha nacional", "bloque:Izquierdas"})
        self.assertEqual(claves["dv_B"], {"bloque:Derecha nacional", "bloque:Izquierdas"})
        self.assertEqual(set(dv.ESCENARIOS), set(COALICIONES))


class Mutantes(unittest.TestCase):
    """El oráculo no pasa vacío: cada cambio de regla en una copia del resolver produce discrepancias."""
    MUTANTES = {
        "umbral: la mitad exacta ya gana en primera": ("if cand[top] * 2 > total or len(orden) == 1:",
                                                      "if cand[top] * 2 >= total or len(orden) == 1:"),
        "umbral: gana con un tercio": ("if cand[top] * 2 > total or len(orden) == 1:",
                                      "if cand[top] * 3 > total or len(orden) == 1:"),
        "transferencia: sin bloque se suma al primer finalista": ("            abst += cand[k]\n", "            fin[a] += cand[k]\n"),
        "transferencia: nadie se abstiene (todo al segundo finalista)": ("            abst += cand[k]\n", "            fin[b] += cand[k]\n"),
        "transferencia: con dos finalistas del bloque, al menos votado": (
            "fin[sorted(mismos, key=lambda f: (-cand[f], f))[0]] += cand[k]",
            "fin[sorted(mismos, key=lambda f: (-cand[f], f))[-1]] += cand[k]"),
        "desempate: orden alfabético inverso": ("gana, pierde = sorted(fin, key=lambda k: (-fin[k], k))",
                                               "gana, pierde = sorted(fin, key=lambda k: (-fin[k], [-ord(c) for c in k]))"),
        "coalición: dv_B incluye también a los nacionalistas": (
            '"dv_B": frozenset({"Izquierdas", "Derecha nacional"}),', '"dv_B": frozenset(BLOQUES),'),
    }

    def test_cada_mutante_es_detectado(self):
        casos = list(casos_aleatorios(1500, SEMILLA))
        for nombre, (origen, nuevo) in self.MUTANTES.items():
            with self.subTest(nombre):
                _, mal = contar_discrepancias(mutante(origen, nuevo).resolver, casos)
                self.assertGreater(len(mal), 0, f"el oráculo no detecta el mutante «{nombre}»")

    def test_el_resolver_sin_mutar_pasa_la_misma_muestra(self):
        _, mal = contar_discrepancias(dv.resolver, list(casos_aleatorios(1500, SEMILLA)))
        self.assertEqual(mal, [])


class FilasReales2023(unittest.TestCase):
    """Votos reales de 2023 del estudio T-476 (archivo de estudio, sin publicar): el oráculo y el código coinciden fila a fila
    y con el CSV de doble vuelta archivado, que se generó con una versión anterior del código."""
    CARPETA = ROOT / "archivo/docs/ESTUDIOS/T476/votos"

    @classmethod
    def setUpClass(cls):
        alias = dv.cargar_alias(ROOT / "motor/configuracion/alias_partidos_generales.csv", "2023-07")
        tabla = dv.cargar_tabla(ROOT / "motor/configuracion/bloques_partidos_2026-11-25.csv", "2023-07")
        cls.bloque_de = {k: v for k, v in tabla.items() if v}
        votos = defaultdict(lambda: defaultdict(int))
        with open(cls.CARPETA / "votos_partido_distrito.csv", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if r["eleccion"] == "202307":
                    votos[(r["territorio"], r["distrito"])][alias.get(r["partido"], r["partido"])] += int(r["votos"])
        cls.votos = {k: dict(v) for k, v in votos.items()}
        with open(cls.CARPETA / "doble_vuelta.csv", encoding="utf-8", newline="") as f:
            cls.archivadas = [r for r in csv.DictReader(f) if r["eleccion"] == "202307"]

    def test_el_paquete_archivado_es_el_del_manifiesto(self):
        """Los dos CSV que se usan como dato real llevan el sha256 que anota el MANIFEST del estudio (nadie los ha retocado)."""
        man = json.loads((self.CARPETA / "MANIFEST.json").read_text(encoding="utf-8"))["salidas"]
        for nombre in ("votos_partido_distrito.csv", "doble_vuelta.csv"):
            self.assertEqual(hashlib.sha256((self.CARPETA / nombre).read_bytes()).hexdigest(), man[nombre], nombre)

    def test_codigo_y_oraculo_coinciden_en_los_distritos_reales(self):
        # foto: 2026-12-18 paquete T-476 (estudio archivado): 407 distritos de 2023 × 3 escenarios
        self.assertEqual(len(self.votos), 407)
        casos = [(v, self.bloque_de, e) for v in self.votos.values() for e in COALICIONES]
        n, mal = contar_discrepancias(dv.resolver, casos)
        self.assertEqual(n, 1221)
        self.assertEqual(mal[:3], [])

    def test_el_csv_archivado_coincide_con_el_oraculo(self):
        # foto: 2026-12-18 paquete T-476 (estudio archivado): 1.221 filas de 2023
        self.assertEqual(len(self.archivadas), 1221)
        mal = []
        for fila in self.archivadas:
            esperado = oraculo(self.votos[(fila["territorio"], fila["district_id"])], self.bloque_de, fila["escenario"])
            if (str(esperado["vuelta"] or ""), esperado["ganadora"]) != (fila["vuelta_decisiva"], fila["candidatura_ganadora"]):
                mal.append((fila["territorio"], fila["district_id"], fila["escenario"]))
        self.assertEqual(mal[:5], [], "si cambió un alias de 2023 o la tabla de bloques, regenera el paquete T-476")


if __name__ == "__main__":
    unittest.main()
