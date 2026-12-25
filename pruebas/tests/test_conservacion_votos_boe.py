#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: conservación de votos frente al BOE en las seis elecciones generales reagregadas (M-A5-02, auditoría 18-12-2026)
VERSIÓN: 1.1.0 · FECHA: 2026-12-20 · ESTADO: candidato
CAMBIOS: 1.1.0 (M-A5-08): PPSO deja de sumarse al PP (alias propio, reglas_generales.json 1.2.0): la lista de excepciones conocidas queda vacía y su tope
  baja a 0; el control con datos reales pasa a reintroducir el alias PPSO → PP y comprobar que el PP de Soria vuelve a superar al BOE. 1.0.0: fichero nuevo.
ANTERIOR: archivo/legacy/tests/test_conservacion_votos_boe_v1.0.0_20261220.py
ANTERIOR (1.0.0): ninguna (fichero nuevo)
FUNCIÓN: por provincia y partido, lo reagregado a distritos no puede superar al total oficial del BOE (el espejo suma secciones y no
  incluye el voto CERA), y su déficit queda bajo un tope por elección. Lee solo ficheros versionados:
  `motor/configuracion/resultados_oficiales_congreso_<AAAA_MM>.csv` (+ su `.json` con BOE y sha256),
  `motor/configuracion/alias_partidos_generales.csv` y `datos/resultados/historico/<AAAAMM>/<territorio>_partidos.csv`
  (territorio y provincia, por `datos/resultados/historico/MANIFEST.json`). Los alias se aplican a los dos lados.
TOPES: máximo del déficit medido por la auditoría a5 sobre 1.487 pares partido×provincia, redondeado al alza al 0,5 %:
  2011-11 2,42 % (Lugo, PSOE) → 2,5 %; 2015-12 1,29 % (Guipúzcoa, Cs) → 1,5 %; 2016-06 1,69 % (Salamanca, Podemos–Sumar) → 2,0 %;
  2019-04 2,45 % (Orense, VOX) → 2,5 %; 2019-11 3,08 % (Orense, Cs) → 3,5 %; 2023 7,37 % (Orense, VOX) → 7,5 %.
  Es el voto CERA que el espejo no incluye; Orense tiene el mayor peso. Son un orden de magnitud más estrictos que la tolerancia
  del 10 % de `cuadre_historico_espana.py`. Solo pueden bajar: subir uno exige decisión del propietario.
TRINQUETE: las excepciones conocidas pueden reducirse, nunca crecer: una excepción arreglada obliga a quitarla de la lista y su exceso no
  puede aumentar. Desde M-A5-08 no queda ninguna (Soria, PPSO sumado al PP en 2019-04 y 2019-11, H-A5-05, ya no se suma). Lo mismo para
  los partidos oficiales sin par.
CONTROL NEGATIVO: el comparador se prueba con datos sintéticos y con los reales más un alias inflante inyectado.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import unittest
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "motor/configuracion"
HISTORICO = ROOT / "datos/resultados/historico"

# clave de la reagregación (datos/resultados/historico/<clave>) → sufijo del CSV oficial del BOE
ELECCIONES = {"201111": "2011_11", "201512": "2015_12", "201606": "2016_06",
              "201904": "2019_04", "201911": "2019_11", "202307": "2023"}

# Déficit máximo admitido por elección = (oficial − reagregado) / oficial. Medición a5 (ver TOPES arriba), redondeada al alza al 0,5 %.
TOPE_DEFICIT = {"201111": 0.025, "201512": 0.015, "201606": 0.020, "201904": 0.025, "201911": 0.035, "202307": 0.075}
HOLGURA_MAXIMA_DEL_TOPE = 0.01  # si el máximo real queda más de 1 punto bajo el tope, hay que bajarlo (el tope solo baja)

# (elección, provincia INE, partido homologado) → exceso máximo de votos del reagregado sobre el BOE. Solo puede encoger.
# Vacía desde M-A5-08: Soria sumaba PPSO al PP y el PP del BOE no lo incluye (H-A5-05; PP 13.887 en el BOE frente a 13.833 + 2.659 = 16.492
# en 2019-04, y 15.247 frente a 15.172 + 1.451 = 16.623 en 2019-11). PPSO es ahora un partido propio.
EXCEPCIONES_SUPERA: dict[tuple[str, str, str], int] = {}
MAX_EXCEPCIONES = 0  # tope de la lista: subirlo exige decisión del propietario

# (elección, partido oficial) → votos oficiales máximos sin ningún partido homólogo en lo reagregado (alias pendiente, H-A5-11).
# 2011-11: «LA IZQUIERDA PLURAL» (conflicto CHA-IU|IU sin resolver en alias_partidos_generales_pendientes.csv), 51 provincias.
SIN_PAR_CONOCIDOS = {("201111", "LA IZQUIERDA PLURAL"): 1685991}

# Pares partido×provincia comparados en la medición a5 (1.487 en total): pueden crecer con nuevos alias, no bajar.
MIN_COMPARADOS = {"201111": 183, "201512": 269, "201606": 225, "201904": 280, "201911": 301, "202307": 229}


def sumar(tuplas, alias: dict[str, str]) -> dict[str, dict[str, int]]:
    """(provincia, partido, votos) → {provincia: {partido homologado: votos}}; los que dan el mismo partido suman."""
    out: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for prov, partido, votos in tuplas:
        out[prov][alias.get(partido, partido)] += int(votos)
    return out


def contrastar(oficial: dict, reagregado: dict) -> dict:
    """Compara partido a partido. `supera`: reagregado > oficial; `deficits`: (déficit relativo, provincia, partido);
    `sin_par`: el partido oficial no existe en lo reagregado de esa provincia (no se compara)."""
    supera, deficits, sin_par, comparados = [], [], [], 0
    for prov, partidos in sorted(oficial.items()):
        for partido, ofi in sorted(partidos.items()):
            if partido not in reagregado.get(prov, {}):
                sin_par.append((prov, partido, ofi))
                continue
            rea = reagregado[prov][partido]
            comparados += 1
            if rea > ofi:
                supera.append((prov, partido, ofi, rea))
            deficits.append(((ofi - rea) / ofi if ofi else 0.0, prov, partido))
    deficits.sort(reverse=True)
    return {"supera": supera, "deficits": deficits, "sin_par": sin_par, "comparados": comparados}


@lru_cache(maxsize=1)
def leer_alias() -> dict[str, dict[str, str]]:
    alias: dict[str, dict[str, str]] = defaultdict(dict)
    with open(CONFIG / "alias_partidos_generales.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            alias[r["eleccion"]][r["id_fuente"]] = r["partido_homologado"]
    return dict(alias)


def filas_oficiales(sufijo: str) -> list[dict]:
    with open(CONFIG / f"resultados_oficiales_congreso_{sufijo}.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@lru_cache(maxsize=1)
def territorios() -> dict[str, dict]:
    return json.loads((HISTORICO / "MANIFEST.json").read_text(encoding="utf-8"))["territorios"]


@lru_cache(maxsize=None)
def filas_reagregadas(eleccion: str) -> tuple:
    """(provincia INE, partido sin homologar, votos) de todos los distritos reagregados de la elección."""
    out = []
    for territorio, datos in sorted(territorios().items()):
        with open(HISTORICO / eleccion / f"{territorio}_partidos.csv", encoding="utf-8", newline="") as f:
            out += [(datos["provincia"], r["partido"], int(r["votos"])) for r in csv.DictReader(f)]
    return tuple(out)


def medir(eleccion: str, alias: dict[str, str] | None = None) -> dict:
    alias = leer_alias()[eleccion] if alias is None else alias
    oficial = sumar(((r["codigo"], r["partido"], r["votos"]) for r in filas_oficiales(ELECCIONES[eleccion])), alias)
    return contrastar(oficial, sumar(filas_reagregadas(eleccion), alias))


def excesos_sobre_el_tope(resultado: dict, tope: float) -> list:
    return [d for d in resultado["deficits"] if d[0] > tope]


class FuentesOficiales(unittest.TestCase):
    def test_cada_csv_oficial_lleva_su_boe_y_su_sha256(self):
        for eleccion, sufijo in ELECCIONES.items():
            ruta = CONFIG / f"resultados_oficiales_congreso_{sufijo}.csv"
            meta = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
            self.assertEqual(hashlib.sha256(ruta.read_bytes()).hexdigest(), meta["sha256_csv"], eleccion)
            self.assertRegex(meta["boe"], r"^BOE-A-\d{4}-\d+$", eleccion)
            self.assertRegex(meta["sha256_xml"], r"^[0-9a-f]{64}$", eleccion)

    def test_cincuenta_y_dos_provincias_en_cada_lado(self):
        provincias = {d["provincia"] for d in territorios().values()}
        self.assertEqual(len(provincias), 52)
        for eleccion, sufijo in ELECCIONES.items():
            self.assertEqual({r["codigo"] for r in filas_oficiales(sufijo)}, provincias, eleccion)

    def test_el_reagregado_leido_suma_lo_que_anota_el_manifiesto(self):
        """Control de la propia lectura: el total de cada provincia y elección coincide con `votos_distritos` del MANIFEST."""
        for eleccion in ELECCIONES:
            leido: dict[str, int] = defaultdict(int)
            for prov, _, votos in filas_reagregadas(eleccion):
                leido[prov] += votos
            anotado = {d["provincia"]: d["cuadre"][eleccion]["votos_distritos"] for d in territorios().values()}
            self.assertEqual(dict(leido), anotado, eleccion)

    def test_valores_del_boe_leidos_a_mano(self):
        """Dos cifras de Soria (BOE, CSV con sha256): PP 13.887 en 2019-04 y 15.247 en 2019-11."""
        for eleccion, esperado in (("201904", 13887), ("201911", 15247)):
            filas = [r for r in filas_oficiales(ELECCIONES[eleccion]) if r["codigo"] == "42" and r["partido"] == "PP"]
            self.assertEqual([(r["provincia"], int(r["votos"])) for r in filas], [("Soria", esperado)], eleccion)


class Conservacion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.medidas = {e: medir(e) for e in ELECCIONES}

    def test_ningun_partido_supera_al_boe_salvo_las_excepciones_conocidas(self):
        supera = {(e, prov, partido): rea - ofi for e, m in self.medidas.items() for prov, partido, ofi, rea in m["supera"]}
        nuevas = {k: v for k, v in supera.items() if k not in EXCEPCIONES_SUPERA}
        self.assertEqual(nuevas, {}, "el reagregado supera al BOE (¿un alias que suma votos de más?): {(elección, provincia, partido): exceso}")

    def test_las_excepciones_conocidas_no_crecen_y_se_quitan_al_arreglarlas(self):
        supera = {(e, prov, partido): rea - ofi for e, m in self.medidas.items() for prov, partido, ofi, rea in m["supera"]}
        self.assertLessEqual(len(EXCEPCIONES_SUPERA), MAX_EXCEPCIONES)
        peores = {k: (supera[k], tope) for k, tope in EXCEPCIONES_SUPERA.items() if supera.get(k, 0) > tope}
        self.assertEqual(peores, {}, "el exceso de una excepción conocida ha aumentado")
        resueltas = sorted(set(EXCEPCIONES_SUPERA) - set(supera))
        self.assertEqual(resueltas, [], "excepción ya arreglada: quítala de EXCEPCIONES_SUPERA (la lista solo encoge)")

    def test_el_deficit_queda_bajo_el_tope_de_cada_eleccion(self):
        for eleccion, medida in self.medidas.items():
            self.assertEqual(excesos_sobre_el_tope(medida, TOPE_DEFICIT[eleccion])[:3], [], eleccion)

    def test_el_tope_no_queda_holgado(self):
        for eleccion, medida in self.medidas.items():
            maximo = medida["deficits"][0][0]
            self.assertLessEqual(TOPE_DEFICIT[eleccion] - maximo, HOLGURA_MAXIMA_DEL_TOPE,
                                 f"{eleccion}: el déficit máximo real es {maximo:.2%}; baja el tope")

    def test_los_pares_comparados_no_bajan(self):
        for eleccion, medida in self.medidas.items():
            self.assertGreaterEqual(medida["comparados"], MIN_COMPARADOS[eleccion], eleccion)

    def test_los_partidos_oficiales_sin_par_son_los_conocidos(self):
        sin_par: dict[tuple, int] = defaultdict(int)
        for eleccion, medida in self.medidas.items():
            for _, partido, votos in medida["sin_par"]:
                sin_par[(eleccion, partido)] += votos
        nuevos = {k: v for k, v in sin_par.items() if k not in SIN_PAR_CONOCIDOS or v > SIN_PAR_CONOCIDOS[k]}
        self.assertEqual(nuevos, {}, "partido oficial sin homólogo en lo reagregado (¿un alias que lo renombra o lo pierde?)")
        self.assertEqual(sorted(set(SIN_PAR_CONOCIDOS) - set(sin_par)), [], "alias ya resuelto: quita la entrada de SIN_PAR_CONOCIDOS")


class DetectaErrores(unittest.TestCase):
    """El comparador no pasa vacío: falla ante un alias que infla un partido y ante una pérdida de votos."""
    OFICIAL = [("01", "A", 1000), ("01", "B", 800), ("02", "A", 500)]
    REAGREGADO = [("01", "A", 990), ("01", "B", 790), ("01", "C", 50), ("02", "A", 495), ("02", "C", 30)]  # C no tiene escaño: no está en el BOE

    def medir(self, alias):
        return contrastar(sumar(self.OFICIAL, alias), sumar(self.REAGREGADO, alias))

    def test_sin_alias_inflante_cuadra(self):
        m = self.medir({})
        self.assertEqual(m["supera"], [])
        self.assertEqual(sorted((p, q, round(d, 4)) for d, p, q in m["deficits"]), [("01", "A", 0.01), ("01", "B", 0.0125), ("02", "A", 0.01)])

    def test_un_alias_que_suma_un_partido_menor_a_uno_grande_se_detecta(self):
        m = self.medir({"C": "A"})  # C → A: A pasa a 1040 (provincia 01) y 525 (02) frente a 1000 y 500
        self.assertEqual(m["supera"], [("01", "A", 1000, 1040), ("02", "A", 500, 525)])

    def test_un_alias_entre_dos_partidos_del_boe_no_infla_porque_se_aplica_a_los_dos_lados(self):
        self.assertEqual(self.medir({"B": "A"})["supera"], [])

    def test_un_alias_que_renombra_un_partido_deja_al_oficial_sin_par(self):
        m = contrastar(sumar(self.OFICIAL, {}), sumar(self.REAGREGADO, {"B": "BX"}))  # solo en lo reagregado
        self.assertEqual(m["sin_par"], [("01", "B", 800)])

    def test_una_perdida_de_votos_sobre_el_tope_se_detecta(self):
        m = contrastar(sumar([("01", "A", 1000)], {}), sumar([("01", "A", 900)], {}))
        self.assertEqual(excesos_sobre_el_tope(m, TOPE_DEFICIT["202307"]), [(0.1, "01", "A")])
        self.assertEqual(excesos_sobre_el_tope(m, 0.10), [])

    def test_un_alias_inflante_sobre_los_datos_reales_se_detecta(self):
        """Mismos datos de 2023 con la fila de alias «PACMA → PP» añadida: el PP reagregado supera al BOE en varias provincias."""
        alias = dict(leer_alias()["202307"])
        self.assertEqual(alias["PACMA"], "PACMA")  # hoy es identidad: el alias inyectado es el único cambio
        self.assertTrue(any(p == "PACMA" for _, p, _ in filas_reagregadas("202307")))
        self.assertEqual(medir("202307")["supera"], [])
        mutado = medir("202307", {**alias, "PACMA": "PP"})
        self.assertGreaterEqual(len(mutado["supera"]), 5)
        self.assertTrue(all(q == "PP" for _, q, _, _ in mutado["supera"]))

    # foto: 2026-12-20 control con las cifras de Soria del BOE (CSV con sha256 en su ficha) y del espejo reagregado
    def test_reintroducir_el_alias_de_ppso_en_el_pp_vuelve_a_superar_al_boe(self):
        """Control con datos reales (M-A5-08): PPSO es partido propio; con la fila de alias «PPSO → PP» inyectada, el PP de Soria supera al BOE."""
        esperado = {"201904": [("42", "PP", 13887, 16492)], "201911": [("42", "PP", 15247, 16623)]}
        for eleccion, supera in esperado.items():
            alias = dict(leer_alias()[eleccion])
            self.assertEqual(alias["PPSO"], "PPSO", eleccion)  # hoy es identidad: el alias inyectado es el único cambio
            self.assertEqual(medir(eleccion)["supera"], [], eleccion)
            self.assertEqual(medir(eleccion, {**alias, "PPSO": "PP"})["supera"], supera, eleccion)


if __name__ == "__main__":
    unittest.main()
