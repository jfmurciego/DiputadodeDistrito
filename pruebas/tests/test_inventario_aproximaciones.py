#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba del inventario de aproximaciones por elección y provincia (M-A5-14)
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
FUNCIÓN: la suma de votos reubicados del inventario es la suma de lo que declaran las evidencias (M07 por mayoría y época por donante), con valores escritos a mano;
  la evidencia de mayoría sale de la función real de M07 (`apply_section_equivalence`), no de un JSON inventado; lo no declarado no se supone cero (tampoco en los totales de una elección: si ninguna de sus provincias lo declara el total es `null`, y con una mezcla suma solo las que
  declaran); una evidencia cuyo
  total no cuadra con sus filas falla cerrado; con las 18 evidencias versionadas (3 provincias × 6 elecciones) el inventario sale en un directorio temporal y cuadra
  con lo que ellas declaran; INDEX.json lleva el resumen solo si existe `aproximaciones.json`.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import inventario_aproximaciones as ia  # noqa: E402
from tests.test_datos_abiertos import Base  # noqa: E402

spec = importlib.util.spec_from_file_location("m07_aprox", ROOT / "motor/modulos/07_agregar_resultados_electorales.py")
m07 = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(m07)

ALAVA, BADAJOZ, HUESCA = "congreso_alava", "congreso_badajoz", "congreso_huesca"  # t220: no es id (carpetas del histórico versionado)

# Misma tabla literal que `test_t291_equivalencia_m07`: A es «partida» (T1 0,75 / T2 0,25) y va ENTERA al distrito D1; B contenida; U 1:1; S sin vigente.
TABLA = ("seccion_2026,seccion_2023,tipo,peso_area,peso_poblacion\n"
         "A,T1,partida,0.700000,0.750000\nA,T2,partida,0.300000,0.250000\nB,T1,contenida,1.000000,1.000000\nU,T3,1:1,1.000000,1.000000\nS,,sin_vigente,,\n")


def evidencia_m07(tmp: Path) -> dict:
    """El bloque `section_equivalence` que escribe M07 de verdad, con votos a mano: A = 10 + 3 = 13 votos reubicados por mayoría."""
    p = tmp / "eq.csv"
    p.write_text(TABLA, encoding="utf-8")
    tabla, _ = m07.load_section_equivalence({"path": str(p), "sha256": hashlib.sha256(TABLA.encode()).hexdigest(),
                                             "source_column": "seccion_2026", "target_column": "seccion_2023"}, project_root=tmp)
    mapa = pd.DataFrame({"section": ["T1", "T2", "T3", "C"], "district": ["D1", "D2", "D2", "D1"]})
    votos = pd.DataFrame({"section": ["A", "A", "B", "U", "C", "S"], "party": ["P", "Q", "P", "P", "P", "P"], "votes": [10, 3, 5, 4, 6, 2]})
    return m07.apply_section_equivalence(votos, mapa, section_field="section", district_field="district", table=tabla)[1]


def fila_donante(seccion: str, votos: int) -> dict:
    return {"seccion": seccion, "votos": votos, "donante_anio": 2021, "donante_sha256": "d" * 64, "sucesora": "0101001002", "motivo": "su centroide cae en la sucesora"}


def escribir(raiz: Path, carpeta: str, territorio: str, rec: dict) -> None:
    d = raiz / "datos/resultados/historico" / carpeta / territorio
    d.mkdir(parents=True, exist_ok=True)
    (d / "reconciliacion.json").write_text(json.dumps({"status": "PASS", "source_votes": 1000, **rec}), encoding="utf-8")


class InventarioSintetico(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.raiz = Path(self._t.name)
        (self.raiz / "datos/abiertos").mkdir(parents=True)
        (self.raiz / "datos/abiertos/INDEX.json").write_text(json.dumps({"territorios": {"nac01": {}, "nac06": {}, "nac22": {}, "nac02": {}}}), encoding="utf-8")
        self.m07 = evidencia_m07(self.raiz)
        # 2011-11: nac01 declara las dos clases (13 por mayoría + 120 + 80 por donante; 7 no resueltos NO cuentan); nac06 solo «sin tabla»; nac22 nada.
        escribir(self.raiz, "201111", ALAVA, {"section_equivalence": self.m07, "votos_sin_geometria": {
            "reasignados": [fila_donante("0101001001", 120), fila_donante("0101001003", 80)], "no_resueltos": [fila_donante("0101001004", 7)],
            "votos_reasignados": 200, "votos_no_resueltos": 7}})
        escribir(self.raiz, "201111", BADAJOZ, {"section_equivalence": {"status": "NOT_DECLARED"}})
        escribir(self.raiz, "201111", HUESCA, {})
        # 2023-07: solo donante, 50 votos.
        escribir(self.raiz, "2023-07", ALAVA, {"votos_sin_geometria": {"reasignados": [fila_donante("0101001001", 50)], "no_resueltos": [],
                                                                                   "votos_reasignados": 50, "votos_no_resueltos": 0}})
        self.inv = ia.construir(self.raiz)

    def tearDown(self):
        self._t.cleanup()

    def test_la_evidencia_de_m07_es_la_real_y_da_13(self):
        self.assertEqual(self.m07["votes_assigned_by_majority_across_districts"], 13)  # 10 + 3 de la sección A, a mano
        self.assertEqual(self.m07["sections_assigned_by_majority_across_districts"], 1)

    def test_suma_reubicada_igual_a_la_suma_de_las_evidencias(self):
        e = self.inv["elecciones"]
        self.assertEqual(e["2011-11"]["votos_reubicados"], 13 + 120 + 80)  # 213 a mano; los 7 no resueltos no son votos reubicados
        self.assertEqual((e["2011-11"]["por_mayoria"], e["2011-11"]["por_donante"]), (13, 200))
        self.assertEqual(e["2023-07"]["votos_reubicados"], 50)
        self.assertEqual(sum(r["votos_reubicados"] for r in e.values()), 263)
        # independiente del código: lo que declaran los JSON de evidencia, leído en bruto
        crudo = 0
        for f in self.raiz.glob("datos/resultados/historico/*/*/reconciliacion.json"):
            d = json.loads(f.read_text(encoding="utf-8"))
            crudo += (d.get("section_equivalence") or {}).get("votes_assigned_by_majority_across_districts", 0)
            crudo += (d.get("votos_sin_geometria") or {}).get("votos_reasignados", 0)
        self.assertEqual(crudo, 263)

    def test_por_provincia_lo_no_declarado_no_es_cero(self):
        p = self.inv["provincias"]
        self.assertEqual(p["nac01"]["2011-11"]["votos_reubicados"], 213)
        self.assertEqual(p["nac01"]["2011-11"]["mayoria"], {"votos": 13, "secciones": 1, "max_cuota_segundo": 0.25})
        self.assertEqual(p["nac01"]["2011-11"]["donante"]["no_resueltos_votos"], 7)
        self.assertEqual(p["nac01"]["2011-11"]["pct_reubicado"], 21.3)  # 213 de 1000
        self.assertEqual(p["nac06"]["2011-11"]["mayoria"]["votos"], 0)  # NOT_DECLARED: declarado, sin reubicación por mayoría
        self.assertIsNone(p["nac06"]["2011-11"]["donante"])
        self.assertEqual(p["nac06"]["2011-11"]["votos_reubicados"], 0)
        self.assertIsNone(p["nac22"]["2011-11"]["votos_reubicados"])  # ni mayoría ni donante declarados: sin cifra
        self.assertIsNone(p["nac22"]["2011-11"]["pct_reubicado"])

    def test_recuentos_por_eleccion_y_sin_evidencia(self):
        e = self.inv["elecciones"]["2011-11"]
        self.assertEqual((e["provincias_con_evidencia"], e["provincias_que_declaran"]), (3, 2))
        self.assertEqual(e["sin_evidencia"], ["nac02"])
        self.assertEqual(self.inv["elecciones"]["2023-07"]["sin_evidencia"], ["nac02", "nac06", "nac22"])

    def test_cada_evidencia_lleva_su_sha256(self):
        f = self.raiz / "datos/resultados/historico/201111/congreso_alava/reconciliacion.json"
        self.assertEqual(self.inv["provincias"]["nac01"]["2011-11"]["evidencia"],
                         {"ruta": "datos/resultados/historico/201111/congreso_alava/reconciliacion.json", "sha256": hashlib.sha256(f.read_bytes()).hexdigest()})

    def test_total_declarado_que_no_cuadra_con_sus_filas_falla_cerrado(self):
        mala = json.loads(json.dumps(self.m07))
        mala["votes_assigned_by_majority_across_districts"] = 14
        escribir(self.raiz, "201512", ALAVA, {"section_equivalence": mala})
        with self.assertRaisesRegex(ia.ErrorInventario, "APROX_MAYORIA_INCOHERENTE"):
            ia.construir(self.raiz)
        (self.raiz / "datos/resultados/historico/201512/congreso_alava/reconciliacion.json").unlink()
        escribir(self.raiz, "201512", ALAVA, {"votos_sin_geometria": {"reasignados": [fila_donante("0101001001", 10)], "no_resueltos": [],
                                                                                  "votos_reasignados": 11, "votos_no_resueltos": 0}})
        with self.assertRaisesRegex(ia.ErrorInventario, "APROX_DONANTE_INCOHERENTE"):
            ia.construir(self.raiz)

    def test_estado_de_m07_desconocido_o_votos_no_enteros_fallan(self):
        escribir(self.raiz, "201512", ALAVA, {"section_equivalence": {"status": "OTRO"}})
        with self.assertRaisesRegex(ia.ErrorInventario, "APROX_ESTADO_M07_DESCONOCIDO"):
            ia.construir(self.raiz)
        escribir(self.raiz, "201512", ALAVA, {"votos_sin_geometria": {"reasignados": [fila_donante("0101001001", -3)], "no_resueltos": [],
                                                                                  "votos_reasignados": -3, "votos_no_resueltos": 0}})
        with self.assertRaisesRegex(ia.ErrorInventario, "APROX_VOTOS_NO_VALIDOS"):
            ia.construir(self.raiz)

    def test_generar_es_determinista_y_comprobar_detecta_cambios(self):
        self.assertEqual(ia.main(["generar", "--raiz", str(self.raiz)]), 0)
        antes = (self.raiz / "datos/abiertos/aproximaciones.json").read_bytes()
        self.assertEqual(ia.main(["generar", "--raiz", str(self.raiz)]), 0)
        self.assertEqual((self.raiz / "datos/abiertos/aproximaciones.json").read_bytes(), antes)
        self.assertEqual(ia.comprobar(self.raiz), ["INDEX.json: el bloque `aproximaciones` falta o no coincide con aproximaciones.json; regenera datos/abiertos/"])
        idx = self.raiz / "datos/abiertos/INDEX.json"
        d = json.loads(idx.read_text(encoding="utf-8"))
        d["aproximaciones"] = ia.resumen_indice(self.raiz / "datos/abiertos/aproximaciones.json")
        idx.write_text(json.dumps(d), encoding="utf-8")
        self.assertEqual(ia.comprobar(self.raiz), [])
        escribir(self.raiz, "201111", HUESCA, {"votos_sin_geometria": {"reasignados": [fila_donante("2201001001", 9)], "no_resueltos": [],
                                                                                   "votos_reasignados": 9, "votos_no_resueltos": 0}})
        self.assertTrue(any("no es el que salen de las evidencias" in x for x in ia.comprobar(self.raiz)))

    def test_el_resumen_del_indice_lleva_ruta_sha256_y_totales(self):
        ia.main(["generar", "--raiz", str(self.raiz)])
        f = self.raiz / "datos/abiertos/aproximaciones.json"
        r = ia.resumen_indice(f)
        self.assertEqual((r["ruta"], r["sha256"], r["esquema"]), ("aproximaciones.json", hashlib.sha256(f.read_bytes()).hexdigest(), "ddd.aproximaciones/1.0"))
        self.assertEqual(r["elecciones"]["2011-11"], {"provincias_con_evidencia": 3, "provincias_que_declaran": 2, "votos_reubicados": 213, "por_mayoria": 13, "por_donante": 200})


class TotalesSinDeclarar(unittest.TestCase):
    """R7 (M-A5-14): «sin declarar» no es 0 tampoco en los totales de la elección ni en el resumen de INDEX.json."""

    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.raiz = Path(self._t.name)
        (self.raiz / "datos/abiertos").mkdir(parents=True)
        (self.raiz / "datos/abiertos/INDEX.json").write_text(json.dumps({"territorios": {"nac01": {}, "nac06": {}, "nac22": {}}}), encoding="utf-8")

    def tearDown(self):
        self._t.cleanup()

    def test_si_ninguna_provincia_de_la_eleccion_declara_los_totales_son_null(self):
        for carpeta in ("201904", "202307"):  # las evidencias reales de hoy: ni `section_equivalence` ni `votos_sin_geometria`
            for t in (ALAVA, BADAJOZ, HUESCA):
                escribir(self.raiz, carpeta, t, {})
        inv = ia.construir(self.raiz)
        for e in ("2019-04", "2023-07"):
            r = inv["elecciones"][e]
            self.assertEqual((r["provincias_con_evidencia"], r["provincias_que_declaran"]), (3, 0))  # el 0 se midió: hay 3 evidencias y ninguna declara
            self.assertEqual((r["votos_reubicados"], r["por_mayoria"], r["por_donante"]), (None, None, None))
            self.assertEqual(r["votos_fuente"], 3000)  # `source_votes` sí lo declara cada evidencia (1000 + 1000 + 1000)
        # el resumen de INDEX.json lleva los mismos null (con el JSON escrito, no solo en memoria)
        ia.main(["generar", "--raiz", str(self.raiz)])
        f = self.raiz / "datos/abiertos/aproximaciones.json"
        self.assertIn('"votos_reubicados": null', f.read_text(encoding="utf-8"))
        self.assertEqual(ia.resumen_indice(f)["elecciones"]["2019-04"], {"provincias_con_evidencia": 3, "provincias_que_declaran": 0, "votos_reubicados": None,
                                                                         "por_mayoria": None, "por_donante": None})

    def test_con_una_mezcla_suma_solo_lo_que_declaran_y_lo_demas_sigue_siendo_null(self):
        escribir(self.raiz, "201904", ALAVA, {"section_equivalence": evidencia_m07(self.raiz)})  # declara 13 por mayoría y nada por donante
        escribir(self.raiz, "201904", BADAJOZ, {})  # no declara
        escribir(self.raiz, "201904", HUESCA, {"section_equivalence": {"status": "NOT_DECLARED"}})  # declara «sin tabla»: 0 declarado, no null
        r = ia.construir(self.raiz)["elecciones"]["2019-04"]
        self.assertEqual((r["provincias_con_evidencia"], r["provincias_que_declaran"]), (3, 2))
        self.assertEqual((r["votos_reubicados"], r["por_mayoria"]), (13, 13))  # 13 + 0, a mano; la que no declara no suma ni cuenta
        self.assertIsNone(r["por_donante"])  # nadie declara `votos_sin_geometria`: sigue sin declarar, no 0

    def test_una_clase_declarada_en_cero_no_es_null(self):
        escribir(self.raiz, "201904", ALAVA, {"votos_sin_geometria": {"reasignados": [], "no_resueltos": [], "votos_reasignados": 0, "votos_no_resueltos": 0}})
        r = ia.construir(self.raiz)["elecciones"]["2019-04"]
        self.assertEqual((r["votos_reubicados"], r["por_donante"], r["provincias_que_declaran"]), (0, 0, 1))
        self.assertIsNone(r["por_mayoria"])


class GeneradorDeIndex(Base):
    """`generar_datos_abiertos.generar` pone el resumen en INDEX.json solo si junto a él está `aproximaciones.json` (sin él, INDEX.json no cambia)."""

    def test_sin_inventario_el_indice_no_cambia_y_con_inventario_lleva_el_resumen(self):
        import generar_datos_abiertos as da
        sin = self.gen()
        self.assertNotIn("aproximaciones", sin)
        base = (self.out / "INDEX.json").read_bytes()
        (self.out / "aproximaciones.json").write_text(ia.texto({"schema": ia.SCHEMA, "descripcion": "x", "provincias": {}, "elecciones": {
            "2011-11": {"provincias_con_evidencia": 1, "provincias_que_declaran": 1, "votos_reubicados": 5, "por_mayoria": 5, "por_donante": 0, "votos_fuente": 9, "sin_evidencia": []}}}),
            encoding="utf-8")
        con = self.gen()
        self.assertEqual(con["aproximaciones"]["elecciones"], {"2011-11": {"provincias_con_evidencia": 1, "provincias_que_declaran": 1, "votos_reubicados": 5,
                                                                          "por_mayoria": 5, "por_donante": 0}})
        self.assertEqual(con["aproximaciones"]["sha256"], hashlib.sha256((self.out / "aproximaciones.json").read_bytes()).hexdigest())
        self.assertEqual({k: v for k, v in json.loads((self.out / "INDEX.json").read_text(encoding="utf-8")).items() if k != "aproximaciones"},
                         json.loads(base.decode("utf-8")))
        self.assertTrue(da.comprobar(self.out, self.reg) == [])


class DatosVersionados(unittest.TestCase):
    def test_con_las_evidencias_reales_el_inventario_cuadra_con_lo_que_declaran(self):
        ficheros = sorted((ROOT / "datos/resultados/historico").glob("*/*/reconciliacion.json"))
        self.assertTrue(ficheros, "sin evidencias versionadas")
        with tempfile.TemporaryDirectory() as t:
            salida = Path(t)
            self.assertEqual(ia.main(["generar", "--salida", str(salida)]), 0)
            inv = json.loads((salida / "aproximaciones.json").read_text(encoding="utf-8"))
            self.assertEqual(ia.main(["comprobar", "--salida", str(salida)]), 0)  # el fichero generado es el que salen de las evidencias (sin INDEX.json aquí: nada que cruzar)
        n = sum(len(por) for por in inv["provincias"].values())
        self.assertEqual(n, len(ficheros))  # una fila por evidencia, ninguna inventada ni perdida
        declarado: dict[str, int | None] = {}  # por elección: None si ninguna evidencia declara una clase (R7: sin declarar no es 0)
        fuente: dict[str, int] = {}
        for f in ficheros:  # lectura en bruto, sin el código del inventario
            d = json.loads(f.read_text(encoding="utf-8"))
            e = "-".join(re.fullmatch(r"(\d{4})-?(\d{2})", f.parent.parent.name).groups())
            declarado.setdefault(e, None)
            for bloque, clave in (("section_equivalence", "votes_assigned_by_majority_across_districts"), ("votos_sin_geometria", "votos_reasignados")):
                if isinstance(d.get(bloque), dict):
                    declarado[e] = (declarado[e] or 0) + (d[bloque].get(clave) or 0)
            fuente[e] = fuente.get(e, 0) + d["source_votes"]
        self.assertEqual({e: r["votos_reubicados"] for e, r in inv["elecciones"].items()}, declarado)
        self.assertEqual({e: r["votos_fuente"] for e, r in inv["elecciones"].items()}, fuente)
        universo = len(json.loads((ROOT / "datos/abiertos/INDEX.json").read_text(encoding="utf-8"))["territorios"])
        for e, r in inv["elecciones"].items():  # las provincias sin evidencia versionada se listan, no se rellenan con ceros
            self.assertEqual(r["provincias_con_evidencia"] + len(r["sin_evidencia"]), universo, e)


if __name__ == "__main__":
    unittest.main()
