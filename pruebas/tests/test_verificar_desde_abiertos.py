#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba del verificador independiente desde `datos/abiertos` (M-A5-11, auditoría 18-12-2026, H-A5-09)
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: `motor/herramientas/verificar_desde_abiertos.py` recalcula ganador y doble vuelta solo con la biblioteca estándar. Se prueba con (a) un territorio sintético de 6 distritos cuyas
  cuentas están hechas a mano (ganador claro, empate técnico, partido sin bloque, distrito sin votos, alias) y sus fallos cerrados; (b) los datos REALES versionados (Huesca con los valores de la
  hoja de M08 `datos/resultados/nac22.csv`, atada por su sha256; y las 52 provincias, con la brecha de votos medida de forma independiente por la auditoría); (c) mutantes: un voto alterado en una
  copia temporal hace fallar el verificador; (d) una comparación con el resolvedor del motor en casos aleatorios (dos implementaciones escritas por separado) y la prueba de que el verificador solo
  importa la biblioteca estándar. Sin red, sin reloj y rápido.
"""
from __future__ import annotations

import ast
import contextlib
import csv
import hashlib
import io
import json
import random
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import verificar_desde_abiertos as V  # noqa: E402

NAC = "nac98"  # territorio sintético
# Votos por partido y distrito (público 1..6). D1 ganador claro; D2 segunda vuelta con transferencia; D3 empate técnico; D4 partido sin bloque (XX); D5 sin votos; D6 con alias (P.P. → PP).
VOTOS = """territorio,eleccion,distrito,partido,votos
nac98,202307,1,PP,600
nac98,202307,1,PSOE,300
nac98,202307,1,VOX,100
nac98,202307,2,PSOE,450
nac98,202307,2,PP,350
nac98,202307,2,VOX,200
nac98,202307,3,PP,500
nac98,202307,3,PSOE,500
nac98,202307,4,PP,400
nac98,202307,4,XX,350
nac98,202307,4,PSOE,250
nac98,202307,6,P.P.,400
nac98,202307,6,PP,200
nac98,202307,6,PSOE,300
nac98,202307,6,VOX,100
nac98,201911,1,PP,1
"""  # la última fila es de otra elección: se ignora
RESULTADOS = """distrito,poblacion,votos_totales,ganador,votos_ganador,porcentaje_ganador
1,1000,1000,PP,600,60.0000
2,1100,1000,PSOE,450,45.0000
3,1200,1000,PP,500,50.0000
4,1300,1000,PP,400,40.0000
5,1400,0,,0,0.0000
6,1500,1000,P.P.,400,40.0000
"""
BLOQUES = """eleccion,siglas,denominacion,bloque_propuesto,motivo
2023-07,PP,PP,Derecha nacional,x
2023-07,VOX,VOX,Derecha nacional,x
2023-07,PSOE,PSOE,Izquierdas,x
2023-07,XX,XX,,sin bloque
"""
ALIAS = """eleccion,id_fuente,partido_homologado,origen,fuente
202307,P.P.,PP,HOMOLOGACION,x
202307,PP,PP,HOMOLOGACION,x
"""
# Doble vuelta calculada a mano con el texto público (>50 % gana en primera; si no, los dos más votados y cada eliminado vota al finalista de su bloque o se abstiene; empate: orden alfabético).
# columnas: distrito,escenario,vuelta,ganadora,bloque,votos_1v,finalista_a,finalista_b,votos_a_2v,votos_b_2v,abstención,empate
DV_A_MANO = """1,dv_base,1,PP,Derecha nacional,600,,,,,0,false
1,dv_A,1,bloque:Derecha nacional,Derecha nacional,700,,,,,0,false
1,dv_B,1,bloque:Derecha nacional,Derecha nacional,700,,,,,0,false
2,dv_base,2,PP,Derecha nacional,450,PSOE,PP,450,550,0,false
2,dv_A,1,bloque:Derecha nacional,Derecha nacional,550,,,,,0,false
2,dv_B,1,bloque:Derecha nacional,Derecha nacional,550,,,,,0,false
3,dv_base,2,PP,Derecha nacional,500,PP,PSOE,500,500,0,true
3,dv_A,2,bloque:Derecha nacional,Derecha nacional,500,bloque:Derecha nacional,bloque:Izquierdas,500,500,0,true
3,dv_B,2,bloque:Derecha nacional,Derecha nacional,500,bloque:Derecha nacional,bloque:Izquierdas,500,500,0,true
4,dv_base,2,PP,Derecha nacional,400,PP,XX,400,350,250,false
4,dv_A,2,bloque:Derecha nacional,Derecha nacional,400,bloque:Derecha nacional,XX,400,350,250,false
4,dv_B,2,bloque:Derecha nacional,Derecha nacional,400,bloque:Derecha nacional,XX,400,350,250,false
5,dv_base,,,,0,,,,,0,false
5,dv_A,,,,0,,,,,0,false
5,dv_B,,,,0,,,,,0,false
6,dv_base,1,PP,Derecha nacional,600,,,,,0,false
6,dv_A,1,bloque:Derecha nacional,Derecha nacional,700,,,,,0,false
6,dv_B,1,bloque:Derecha nacional,Derecha nacional,700,,,,,0,false
"""
COLS_DV = ["territorio", "eleccion", "district_id", "escenario", "vuelta_decisiva", "candidatura_ganadora", "bloque_ganador", "votos_1v", "finalista_a", "finalista_b",
           "votos_a_2v", "votos_b_2v", "votos_abstencion", "empate"]
DV_REF = "\n".join([",".join(COLS_DV)] + [",".join([NAC, "202307", f[0], f[1], *f[2:]]) for f in (l.split(",") for l in DV_A_MANO.strip().splitlines())]) + "\n"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def escribir(p: Path, texto: str) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(texto, encoding="utf-8", newline="")
    return p


def desplazar(texto: str, delta: int) -> str:
    """Mismo CSV con la columna `distrito` movida `delta` (el id interno de M08 es el público − 1)."""
    filas = list(csv.reader(io.StringIO(texto)))
    for f in filas[1:]:
        f[0] = str(int(f[0]) + delta)
    s = io.StringIO()
    csv.writer(s, lineterminator="\n").writerows(filas)
    return s.getvalue()


def crear(raiz: Path, resultados: str = RESULTADOS, votos: str = VOTOS, conservacion: dict | None = None, ganadores_indice: dict | None = None,
          m08_hoja: str | None = None, m08_partidos: str | None = None, bloques: str = BLOQUES, dv_ref: str | None = DV_REF) -> dict:
    """Un árbol sintético completo (datos/abiertos, votos, M08, tablas y referencia de doble vuelta) y los argumentos de `verificar`."""
    filas = list(csv.DictReader(io.StringIO(resultados)))
    hoja = m08_hoja if m08_hoja is not None else desplazar(resultados, -1)
    partidos = m08_partidos if m08_partidos is not None else "distrito,partido,votos,porcentaje,blancos,nulos,censo\n" + "".join(
        f"{int(r['distrito']) - 1},{r['partido']},{r['votos']},0,0,0,0\n" for r in csv.DictReader(io.StringIO(votos)) if r["eleccion"] == "202307")
    escribir(raiz / "datos/resultados" / f"{NAC}.csv", hoja)
    escribir(raiz / "datos/resultados" / f"{NAC}_partidos.csv", partidos)
    indice = {"schema": "ddd.datos-abiertos/1.1", "territorios": {NAC: {
        "provincia": "Sintética", "n_distritos": len(filas),
        "resultados": {"ruta": f"{NAC}/resultados.csv", "sha256": sha(resultados.encode("utf-8")), "fuente_sha256": sha(hoja.encode("utf-8"))},
        "distritos": [{"distrito": int(r["distrito"]), "poblacion": int(r["poblacion"]), "ganador": (ganadores_indice or {}).get(int(r["distrito"]), r["ganador"])} for r in filas]}}}
    if conservacion is not None:
        indice["territorios"][NAC]["conservacion"] = conservacion
    escribir(raiz / "datos/abiertos" / NAC / "resultados.csv", resultados)
    escribir(raiz / "datos/abiertos/INDEX.json", json.dumps(indice, ensure_ascii=False))
    escribir(raiz / "paquete/votos_partido_distrito.csv", votos)
    if dv_ref is not None:
        escribir(raiz / "paquete/doble_vuelta.csv", dv_ref)
    return {"abiertos": raiz / "datos/abiertos", "votos_dir": raiz / "paquete", "m08": raiz / "datos/resultados",
            "bloques": escribir(raiz / "t/bloques.csv", bloques), "alias": escribir(raiz / "t/alias.csv", ALIAS)}


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.raiz = Path(self._tmp.name)

    def correr(self, **kw) -> dict:
        args = crear(self.raiz, **{k: kw.pop(k) for k in list(kw) if k in ("resultados", "votos", "conservacion", "ganadores_indice", "m08_hoja", "m08_partidos", "bloques", "dv_ref")})
        args.update(kw)
        return V.verificar(**args)

    def codigos(self, inf: dict) -> set:
        return {p["codigo"] for p in inf["discrepancias"] + inf["faltan"]}


class Sintetico(Base):
    def test_el_arbol_a_mano_coincide(self):
        inf = self.correr()
        self.assertEqual((inf["discrepancias"], inf["faltan"]), ([], []))
        self.assertEqual(V.codigo_de_salida(inf), 0)
        c = inf["cobertura"]
        self.assertEqual((c["territorios"], c["distritos"], c["ganador"], c["votos"], c["m08"], c["dv"]), (1, 6, 6, 6, 6, 6))
        self.assertEqual((c["ganador_comprobados"], c["dv_comprobados"], c["empates"], c["brecha_distritos"]), (6, 6, 1, 0))
        self.assertEqual(dict(inf["escanos"]["mayoria_simple"]), {"PP": 3, "PSOE": 1, "P.P.": 1})  # el distrito sin votos no da escaño
        self.assertEqual(dict(inf["escanos"]["dv_A"]), {"Derecha nacional": 5, "sin votos": 1})
        self.assertEqual(inf["sin_casar"], 0)
        self.assertEqual(inf["ignoradas"], 1)  # la fila de 2019-11

    def test_ganador_claro_y_distinto(self):
        self.assertEqual(V.lideres({"PP": 600, "PSOE": 300, "VOX": 100}), (["PP"], 600, 1000))
        res = RESULTADOS.replace("2,1100,1000,PSOE,450,45.0000", "2,1100,1000,PP,450,45.0000")  # mismo número de votos, otro nombre
        inf = self.correr(resultados=res)
        self.assertEqual(self.codigos(inf), {"GANADOR_DISTINTO"})
        self.assertEqual((V.codigo_de_salida(inf), inf["cobertura"]["ganador"]), (1, 5))
        con_votos_de_otro = RESULTADOS.replace("2,1100,1000,PSOE,450,45.0000", "2,1100,1000,PP,350,35.0000")
        self.assertEqual(self.codigos(self.correr(resultados=con_votos_de_otro)), {"GANADOR_DISTINTO", "VOTOS_GANADOR_DISTINTO"})

    def test_empate_tecnico_acepta_a_uno_de_los_empatados_y_solo_a_ellos(self):
        self.assertEqual(V.lideres({"PP": 500, "PSOE": 500, "VOX": 0}), (["PP", "PSOE"], 500, 1000))
        con_psoe = RESULTADOS.replace("3,1200,1000,PP,500,50.0000", "3,1200,1000,PSOE,500,50.0000")
        self.assertEqual(V.codigo_de_salida(self.correr(resultados=con_psoe)), 0)
        con_vox = RESULTADOS.replace("3,1200,1000,PP,500,50.0000", "3,1200,1000,VOX,500,50.0000")
        self.assertEqual(self.codigos(self.correr(resultados=con_vox)), {"GANADOR_DISTINTO"})

    def test_distrito_sin_votos_no_tiene_ganador(self):
        self.assertEqual(V.lideres({}), ([], 0, 0))
        self.assertEqual(V.lideres({"PP": 0, "PSOE": 0}), ([], 0, 0))
        inventado = RESULTADOS.replace("5,1400,0,,0,0.0000", "5,1400,50,PP,50,100.0000")
        inf = self.correr(resultados=inventado)
        self.assertEqual(V.codigo_de_salida(inf), 1)
        self.assertIn("GANADOR_DISTINTO", self.codigos(inf))

    def test_votos_de_mas_de_menos_y_porcentaje(self):
        for texto, esperado in (("1,1000,990,PP,600,60.6061", "BRECHA_NO_DECLARADA"),  # menos votos en total que los partidos: brecha sin declarar
                                ("1,1000,1010,PP,600,59.4059", "EXCESO_VOTOS"),  # más votos que los partidos
                                ("1,1000,1000,PP,590,59.0000", "VOTOS_GANADOR_DISTINTO"),  # el total cuadra y los votos del ganador no
                                ("1,1000,1000,PP,610,61.0000", "EXCESO_VOTOS"),  # el ganador publicado tiene más votos que los que suman los partidos para él
                                ("1,1000,1000,PP,600,61.0000", "PORCENTAJE_DISTINTO"),  # el porcentaje no es 100 · votos_ganador / votos_totales
                                ("1,1000,1000,PP,600,", "PORCENTAJE_DISTINTO")):  # o falta
            with self.subTest(esperado):
                inf = self.correr(resultados=RESULTADOS.replace("1,1000,1000,PP,600,60.0000", texto))
                self.assertEqual(self.codigos(inf), {esperado})
                self.assertEqual(V.codigo_de_salida(inf), 1)

    def test_la_brecha_solo_pasa_si_el_indice_la_declara_y_cuadra(self):
        menos = RESULTADOS.replace("1,1000,1000,PP,600,60.0000", "1,1000,990,PP,590,59.5960")  # faltan 10 votos del PP en el distrito 1
        inf = self.correr(resultados=menos)
        self.assertEqual(self.codigos(inf), {"BRECHA_NO_DECLARADA"})
        self.assertEqual((inf["cobertura"]["brecha_distritos"], inf["cobertura"]["brecha_votos"]), (1, 10))
        declarada = {"votos_fuente": 5000, "votos_incorporados": 4990, "votos_no_asignados": 10, "ratio": 0.002}  # Σ votos por partido = 5.000 a mano
        inf = self.correr(resultados=menos, conservacion=declarada)
        self.assertEqual(V.codigo_de_salida(inf), 0)
        self.assertEqual(inf["cobertura"]["brecha_declarada_distritos"], 1)
        mal = self.correr(resultados=menos, conservacion={**declarada, "votos_no_asignados": 11})
        self.assertEqual(self.codigos(mal), {"CONSERVACION_DISTINTA"})
        self.assertEqual((V.codigo_de_salida(mal), mal["cobertura"]["brecha_declarada_distritos"]), (1, 0))  # una declaración que no cuadra no cuenta como declarada

    def test_indice_y_sha_deben_decir_lo_mismo_que_el_csv(self):
        inf = self.correr(ganadores_indice={1: "PSOE"})
        self.assertEqual(self.codigos(inf), {"INDEX_CSV_DISTINTO"})
        args = crear(self.raiz)
        (args["abiertos"] / NAC / "resultados.csv").write_text(RESULTADOS.replace("60.0000", "60.0001"), encoding="utf-8")
        self.assertIn("SHA_RESULTADOS", self.codigos(V.verificar(**args)))

    def test_m08_debe_coincidir_con_la_hoja_y_con_los_votos(self):
        inf = self.correr(m08_hoja=desplazar(RESULTADOS, -1).replace("PSOE", "PP"))
        self.assertEqual((self.codigos(inf), V.codigo_de_salida(inf)), ({"M08_DISTINTO"}, 1))
        partidos = "distrito,partido,votos,porcentaje,blancos,nulos,censo\n0,PP,601,0,0,0,0\n"
        self.assertIn("M08_PARTIDOS_DISTINTO", self.codigos(self.correr(m08_partidos=partidos)))
        args = crear(self.raiz)
        hoja = args["m08"] / f"{NAC}.csv"
        hoja.write_text(hoja.read_text(encoding="utf-8").replace("60.0000", "60.0001"), encoding="utf-8")  # la hoja ya no es la que acredita `fuente_sha256`
        self.assertEqual(self.codigos(V.verificar(**args)), {"M08_SHA", "M08_DISTINTO"})

    def test_doble_vuelta_a_mano(self):
        b = {"PP": "Derecha nacional", "VOX": "Derecha nacional", "PSOE": "Izquierdas", "XX": ""}
        f = V.doble_vuelta({"PSOE": 450, "PP": 350, "VOX": 200}, b, V.ESCENARIOS["dv_base"])
        self.assertEqual((f["vuelta_decisiva"], f["candidatura_ganadora"], f["votos_a_2v"], f["votos_b_2v"]), ("2", "PP", "450", "550"))
        f = V.doble_vuelta({"PSOE": 450, "PP": 350, "VOX": 200}, b, V.ESCENARIOS["dv_A"])
        self.assertEqual((f["vuelta_decisiva"], f["candidatura_ganadora"], f["votos_1v"]), ("1", "bloque:Derecha nacional", "550"))
        f = V.doble_vuelta({"PP": 500, "PSOE": 500}, b, V.ESCENARIOS["dv_base"])  # la mitad exacta no basta; empate: orden alfabético
        self.assertEqual((f["vuelta_decisiva"], f["candidatura_ganadora"], f["empate"]), ("2", "PP", "true"))
        f = V.doble_vuelta({"PP": 400, "XX": 350, "PSOE": 250}, b, V.ESCENARIOS["dv_base"])  # el voto sin finalista de su bloque se abstiene
        self.assertEqual((f["candidatura_ganadora"], f["votos_abstencion"]), ("PP", "250"))
        f = V.doble_vuelta({"PP": 0, "PSOE": 0}, b, V.ESCENARIOS["dv_base"])
        self.assertEqual((f["vuelta_decisiva"], f["candidatura_ganadora"], f["votos_1v"], f["empate"]), ("", "", "0", "false"))

    def test_una_doble_vuelta_de_referencia_distinta_falla(self):
        mala = DV_REF.replace("nac98,202307,2,dv_base,2,PP", "nac98,202307,2,dv_base,2,PSOE")
        inf = self.correr(dv_ref=mala)
        self.assertEqual(self.codigos(inf), {"DV_DISTINTA"})
        self.assertEqual((V.codigo_de_salida(inf), inf["cobertura"]["dv"]), (1, 5))
        sin_fila = DV_REF.replace("nac98,202307,5,dv_B,,,,0,,,,,0,false\n", "")
        self.assertEqual(self.codigos(self.correr(dv_ref=sin_fila)), {"DV_DISTINTA"})

    def test_partido_sin_casar_por_encima_del_tope_falla(self):
        extra = VOTOS + "nac98,202307,1,ZZ,60\n"  # 60 de 1.060 votos del distrito 1: 1,2 % de los votos de la doble vuelta
        inf = V.verificar(**crear(self.raiz, resultados=RESULTADOS.replace("1,1000,1000,PP,600,60.0000", "1,1000,1060,PP,600,56.6038"), votos=extra, dv_ref=None))
        self.assertIn("SIN_CASAR_EXCEDIDO", self.codigos(inf))

    def test_falla_cerrado_si_falta_algo_necesario(self):
        args = crear(self.raiz)
        sin_votos = V.verificar(args["abiertos"], None, args["m08"], args["bloques"], args["alias"], None, None, True)
        self.assertIn("VOTOS_FALTAN", self.codigos(sin_votos))
        self.assertEqual((V.codigo_de_salida(sin_votos), sin_votos["cobertura"]["ganador_comprobados"]), (2, 0))  # 0 comprobados no es «todo bien»
        sin_m08 = V.verificar(args["abiertos"], args["votos_dir"], self.raiz / "no_existe", args["bloques"], args["alias"], None, None, True)
        self.assertEqual((V.codigo_de_salida(sin_m08), "M08_FALTA" in self.codigos(sin_m08)), (2, True))
        solo_abiertos = V.verificar(args["abiertos"], args["votos_dir"], self.raiz / "no_existe", args["bloques"], args["alias"], args["votos_dir"] / "doble_vuelta.csv", None, False)
        self.assertEqual(V.codigo_de_salida(solo_abiertos), 0)  # `con_referencias=False`: omitir M08 y la doble vuelta es una decisión explícita
        self.assertEqual(solo_abiertos["cobertura"]["m08_comprobados"], 0)
        (args["votos_dir"] / "doble_vuelta.csv").unlink()
        self.assertEqual(self.codigos(V.verificar(**args)), {"DV_SIN_REFERENCIA"})
        otro = V.verificar(args["abiertos"], args["votos_dir"], args["m08"], args["bloques"], args["alias"], None, ["nac97"], False)
        self.assertEqual((V.codigo_de_salida(otro), "TERRITORIO_DESCONOCIDO" in self.codigos(otro)), (2, True))
        (args["abiertos"] / "INDEX.json").unlink()
        self.assertEqual(V.codigo_de_salida(V.verificar(**args)), 2)

    def test_el_paquete_de_la_p40_lleva_los_votos_dentro_y_su_sha256_en_el_indice(self):
        args = crear(self.raiz)
        paquete = args["abiertos"]
        shutil.copytree(args["votos_dir"], paquete / "votos")  # como el paquete de la P40: <abiertos>/votos/votos_partido_distrito.csv y doble_vuelta.csv
        sin_dir = {k: v for k, v in args.items() if k != "votos_dir"}
        self.assertEqual(V.codigo_de_salida(V.verificar(**sin_dir)), 0)  # sin --votos usa <abiertos>/votos/
        indice = json.loads((paquete / "INDEX.json").read_text(encoding="utf-8"))
        indice["votos"] = {"ficheros": {V.F_VOTOS: {"sha256": sha(VOTOS.encode("utf-8"))}}}
        (paquete / "INDEX.json").write_text(json.dumps(indice), encoding="utf-8")
        self.assertEqual(V.codigo_de_salida(V.verificar(**sin_dir)), 0)
        indice["votos"]["ficheros"][V.F_VOTOS]["sha256"] = "0" * 64
        (paquete / "INDEX.json").write_text(json.dumps(indice), encoding="utf-8")
        inf = V.verificar(**sin_dir)
        self.assertEqual((self.codigos(inf), V.codigo_de_salida(inf)), ({"VOTOS_SHA"}, 1))

    def test_territorio_sin_filas_de_votos_no_es_cero_votos(self):
        inf = self.correr(votos=VOTOS.replace("nac98,", "nac97,"))
        self.assertEqual((V.codigo_de_salida(inf), "VOTOS_SIN_TERRITORIO" in self.codigos(inf), inf["cobertura"]["ganador_comprobados"]), (2, True, 0))

    def test_entradas_invalidas_se_rechazan(self):
        sin_partidos = "distrito,partido,votos\n"
        for malo in ("nac98,202307,1,PP,-5\n", "nac98,202307,1,PP,6x\n", "nac98,202307,x,PP,5\n"):
            with self.subTest(malo):
                with self.assertRaises(V.EntradaInvalida):
                    V.verificar(**crear(self.raiz, votos=VOTOS + malo, m08_partidos=sin_partidos))
        duplicada = V.verificar(**crear(self.raiz, votos=VOTOS + "nac98,202307,1,PP,1\n", dv_ref=None))
        self.assertIn("FILA_DUPLICADA", self.codigos(duplicada))
        crear(self.raiz)  # el árbol bueno otra vez: la línea de órdenes sale con 0 y, con una entrada inválida, con 2
        orden = ["--abiertos", str(self.raiz / "datos/abiertos"), "--votos", str(self.raiz / "paquete"), "--m08", str(self.raiz / "datos/resultados"),
                 "--bloques", str(self.raiz / "t/bloques.csv"), "--alias", str(self.raiz / "t/alias.csv")]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(V.main(orden + ["--doble-vuelta", str(self.raiz / "paquete/doble_vuelta.csv")]), 0)
            (self.raiz / "paquete/votos_partido_distrito.csv").write_text(VOTOS + "nac98,202307,1,PP,-5\n", encoding="utf-8")
            self.assertEqual(V.main(orden + ["--sin-referencias"]), 2)

    def test_la_salida_dice_que_cubre_y_que_no(self):
        inf = self.correr()
        s = io.StringIO()
        V.imprimir(inf, salida=s)
        texto = s.getvalue()
        self.assertIn("COBERTURA: 1 de 1 territorios y 6 de 6 distritos de INDEX.json", texto)
        self.assertIn("ganador reproducido desde los votos por partido: 6 de 6", texto)
        self.assertIn("NO SE PUEDE COMPROBAR", texto)
        self.assertIn("RESULTADO: COINCIDE", texto)


class Independencia(unittest.TestCase):
    def test_solo_importa_la_biblioteca_estandar(self):
        arbol = ast.parse((ROOT / "motor/herramientas/verificar_desde_abiertos.py").read_text(encoding="utf-8"))
        importados = {a.name.split(".")[0] for n in ast.walk(arbol) if isinstance(n, ast.Import) for a in n.names}
        importados |= {n.module.split(".")[0] for n in ast.walk(arbol) if isinstance(n, ast.ImportFrom) and n.module}
        self.assertEqual(importados, {"__future__", "argparse", "csv", "hashlib", "json", "re", "sys", "collections", "pathlib"})

    def test_misma_cuenta_que_el_resolvedor_del_motor_en_casos_aleatorios(self):
        """Dos implementaciones escritas por separado (el verificador y `doble_vuelta.resolver`) dan lo mismo en 4.500 resoluciones con semilla fija."""
        import doble_vuelta as motor  # noqa: E402  (solo en la prueba: el verificador no lo importa)
        rng = random.Random(20261218)
        partidos, bloques = ["AA", "BB", "CC", "DD", "EE", "FF"], ["Izquierdas", "Nacionalistas", "Derecha nacional", ""]
        n = 0
        for _ in range(1500):
            votos = {p: rng.choice([0, 1, 5, 10, 10, 20, 33, 50, rng.randint(0, 200)]) for p in rng.sample(partidos, rng.randint(0, len(partidos)))}
            bloque_de = {p: b for p in partidos if (b := rng.choice(bloques))}
            for esc, unidos in V.ESCENARIOS.items():
                mio, suyo = V.doble_vuelta(votos, bloque_de, unidos), motor.resolver(votos, bloque_de, esc)
                for campo in V.CAMPOS_DV:
                    self.assertEqual(mio[campo], str(suyo[campo]), f"{esc} {votos} {bloque_de} {campo}")
                n += 1
        self.assertEqual(n, 4500)


# foto: 2026-12-18 hoja de M08 versionada `datos/resultados/nac22.csv` (sha256 atado) y votos de 2023 del paquete T-476 archivado; las 52 provincias y las brechas de votos son las medidas ese día
class DatosReales(unittest.TestCase):
    ABIERTOS = ROOT / "datos/abiertos"
    M08 = ROOT / "datos/resultados"
    PAQUETE = ROOT / "archivo/docs/ESTUDIOS/T476/votos"  # los votos por partido del paquete de la P40 generados en 2026 (sha256 en su MANIFEST.json)
    SHA_HOJA_HUESCA = "ed37d7a7205fc160a41e3faed228ef6cc7cc67fbfb1a83280bda101a72110669"  # `fuente_sha256` de nac22 en INDEX.json y sha256_csv en datos/resultados/MANIFEST.json
    # nacNN → votos que los partidos suman de más que `votos_totales` de resultados.csv. Medida independiente de la auditoría (fuente − Σ votos_totales; Badajoz 3.368, Valencia 10.859, Barcelona 6.289).
    BRECHAS = {"nac02": 1387, "nac03": 1717, "nac04": 1637, "nac06": 3368, "nac08": 6289, "nac10": 751, "nac15": 3118, "nac26": 579, "nac27": 401, "nac28": 1023,
               "nac29": 497, "nac36": 654, "nac41": 657, "nac45": 806, "nac46": 10859, "nac50": 767}

    def test_los_ficheros_reales_son_los_registrados(self):
        # foto: 2026-12-18 sha256 de los CSV del paquete T-476 (MANIFEST.json de esa carpeta) y de la hoja de Huesca
        man = json.loads((self.PAQUETE / "MANIFEST.json").read_text(encoding="utf-8"))["salidas"]
        for nombre in ("votos_partido_distrito.csv", "doble_vuelta.csv"):
            self.assertEqual(sha((self.PAQUETE / nombre).read_bytes()), man[nombre], nombre)
        self.assertEqual(sha((self.M08 / "nac22.csv").read_bytes()), self.SHA_HOJA_HUESCA)

    def test_huesca_con_los_valores_de_la_hoja_de_m08(self):
        # foto: 2026-12-18 hoja de M08 de Huesca (nac22, ids internos 0 y 1): PP 21.296 de 56.996 (37,3640 %) y PP 24.266 de 60.739 (39,9513 %)
        esperado = {1: ("PP", 21296, 56996, "37.3640"), 2: ("PP", 24266, 60739, "39.9513")}
        votos, malas, _ = V.votos_del_paquete(self.PAQUETE / "votos_partido_distrito.csv")
        self.assertEqual(malas, [])
        for d, (partido, votos_ganador, total, pct) in esperado.items():
            empatados, top, suma = V.lideres(votos["nac22"][d])
            self.assertEqual(([partido], votos_ganador, total), (empatados, top, suma), f"Huesca distrito {d}")
            self.assertEqual(f"{100 * top / suma:.4f}", pct)
        inf = V.verificar(self.ABIERTOS, self.PAQUETE, self.M08, territorios=["nac22"])
        self.assertEqual((inf["discrepancias"], inf["faltan"]), ([], []))
        t = inf["territorios"]["nac22"]
        self.assertEqual((t["distritos"], t["ok"]), (2, {"ganador": 2, "votos": 2, "m08": 2, "dv": 2}))
        self.assertEqual(V.codigo_de_salida(inf), 0)

    def test_las_52_provincias_ganador_y_doble_vuelta_coinciden_y_la_brecha_se_ve(self):
        # foto: 2026-12-18 407 distritos; 27 con brecha de votos (34.510 en total) frente a la suma de los partidos: aún no declarada en INDEX.json (M-A5-05)
        inf = V.verificar(self.ABIERTOS, self.PAQUETE, self.M08)
        c = inf["cobertura"]
        self.assertEqual((c["territorios"], c["territorios_indice"], c["distritos"], c["distritos_indice"]), (52, 52, 407, 407))
        self.assertEqual((c["ganador"], c["m08"], c["dv"]), (407, 407, 407))  # ganador, M08 y doble vuelta: 407 de 407
        self.assertEqual((c["brecha_distritos"], c["brecha_votos"], c["votos"]), (27, 34510, 380))
        self.assertEqual({n: t["brecha"] for n, t in inf["territorios"].items() if t["brecha"]}, self.BRECHAS)
        self.assertEqual({p["codigo"] for p in inf["discrepancias"]}, {"BRECHA_NO_DECLARADA"})
        self.assertEqual(V.codigo_de_salida(inf), 1)  # no coincide del todo: el producto no declara los votos que no asignó

    def test_con_la_brecha_declarada_en_el_indice_todo_coincide(self):
        with tempfile.TemporaryDirectory() as t:
            copia = Path(t) / "abiertos"
            shutil.copytree(self.ABIERTOS, copia, ignore=shutil.ignore_patterns("*.html", "cobertura_epoca.json"))
            indice = json.loads((copia / "INDEX.json").read_text(encoding="utf-8"))
            for nac, e in indice["territorios"].items():
                with open(copia / e["resultados"]["ruta"], encoding="utf-8", newline="") as f:
                    incorporados = sum(int(r["votos_totales"]) for r in csv.DictReader(f))
                perdidos = self.BRECHAS.get(nac, 0)
                e["conservacion"] = {"votos_fuente": incorporados + perdidos, "votos_incorporados": incorporados, "votos_no_asignados": perdidos, "ratio": perdidos / (incorporados + perdidos)}
            (copia / "INDEX.json").write_text(json.dumps(indice, ensure_ascii=False), encoding="utf-8")
            inf = V.verificar(copia, self.PAQUETE, self.M08)
            self.assertEqual((inf["discrepancias"], inf["faltan"]), ([], []))
            self.assertEqual((V.codigo_de_salida(inf), inf["cobertura"]["brecha_declarada_distritos"]), (0, 27))

    def test_sin_el_paquete_de_votos_no_hay_nada_que_reproducir_y_sale_con_2(self):
        # `datos/abiertos/votos/` no está en el árbol (el paquete solo se genera en la P40): se dice y no se da por bueno.
        self.assertFalse((self.ABIERTOS / "votos").exists())
        inf = V.verificar(self.ABIERTOS, None, self.M08)
        self.assertIn("VOTOS_FALTAN", {p["codigo"] for p in inf["faltan"]})
        self.assertEqual((V.codigo_de_salida(inf), inf["cobertura"]["ganador_comprobados"]), (2, 0))

    def test_un_voto_alterado_en_una_copia_hace_fallar_el_verificador(self):
        # Mutantes sobre Huesca (distrito 1: PP 21.296, PSOE 19.460): la copia sin tocar pasa; cada alteración falla con su causa.
        casos = (("PP,21296", "PP,21297", "BRECHA_NO_DECLARADA"), ("PP,21296", "PP,21295", "EXCESO_VOTOS"), ("PSOE,19460", "PSOE,30000", "GANADOR_DISTINTO"))
        with tempfile.TemporaryDirectory() as t:
            copia = Path(t) / "votos"
            copia.mkdir()
            shutil.copy(self.PAQUETE / "doble_vuelta.csv", copia / "doble_vuelta.csv")
            original = (self.PAQUETE / "votos_partido_distrito.csv").read_text(encoding="utf-8")
            (copia / "votos_partido_distrito.csv").write_text(original, encoding="utf-8", newline="")
            self.assertEqual(V.codigo_de_salida(V.verificar(self.ABIERTOS, copia, self.M08, territorios=["nac22"])), 0)
            for antes, despues, codigo in casos:
                with self.subTest(despues):
                    linea = f"nac22,202307,1,{antes}"
                    self.assertEqual(original.count(linea), 1)
                    (copia / "votos_partido_distrito.csv").write_text(original.replace(linea, f"nac22,202307,1,{despues}"), encoding="utf-8", newline="")
                    inf = V.verificar(self.ABIERTOS, copia, self.M08, territorios=["nac22"])
                    codigos = {p["codigo"] for p in inf["discrepancias"]}
                    self.assertIn(codigo, codigos)
                    self.assertIn("M08_PARTIDOS_DISTINTO", codigos)  # también los votos de M08 (`nac22_partidos.csv`) lo delatan
                    self.assertEqual(V.codigo_de_salida(inf), 1)


if __name__ == "__main__":
    unittest.main()
