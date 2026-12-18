#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: adaptadores de entrada que fallan cerrado: EleccionesDB, generales de Infoelectoral y doble vuelta (M-A1-01, M-A1-04, M-A5-07 de la auditoría del 18-12)
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: (1) `adaptador_eleccionesdb.build`: las cinco mutaciones del Anexo B de la auditoría (fila repetida, secciones sin votos, votos de un territorio ausente,
  provincia 99, sigla vacía) y los votos de un partido ausente fallan con su código EDB_* y la fila, sin escribir nada; las provincias salen del fichero INE con su
  sha256; la entrada válida da los mismos bytes que antes (sha256 literales medidos con el código anterior). (2) `adaptador_infoelectoral_generales`: sha256
  obligatorio y leído de SHA256SUMS, enteros estrictos con fichero:línea, negativo, provincia 99 fuera de CERA, candidatura repetida, línea ajena o truncada y
  codificación estricta, cada uno con su código GEN_*; el CERA con provincia 99 (como en 02202307_MESA.zip) sigue valiendo. (3) `doble_vuelta.cargar_votos`
  rechaza negativos y no enteros. Los valores esperados son literales o salen de ficheros con fuente y sha256, no del código bajo prueba.
"""
from __future__ import annotations

import contextlib
import csv
import hashlib
import html
import io
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "motor") not in sys.path:
    sys.path.insert(0, str(ROOT / "motor"))

from herramientas import adaptador_eleccionesdb as edb  # noqa: E402
from herramientas import adaptador_infoelectoral_generales as gen  # noqa: E402
from herramientas import doble_vuelta as dv  # noqa: E402

INE = ROOT / "datos/fuentes/ine_codigos_territoriales_2026-11-10"
# SHA256SUMS de esa carpeta (descarga del INE del 10-11): los literales son el valor esperado independiente del código.
SHA_INE = {"cod_ccaa_provincia.htm": "de7cdc23b28756ac65687019cbef20d97f068e71d1b1fe2d30ce2836c36e5249",
           "cod_provincia.htm": "5129d5ae9739a7822f3f8d421db2463d5c2fba9ff5e061ff1de16c046d999178"}
SHA_ZIP_2023 = "e78fc231326a03cf67bbec87b7100ea0c8c46859daa1b2a631c06daaaf1717f8"  # archivo/docs/ESTUDIOS/T306_HISTORICO/INVENTARIO.md (Interior, 4.578.794 B)
RET = "2026-09-28T12:34:56Z"


def _sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _filas_ine(nombre: str) -> list[list[str]]:
    p = INE / nombre
    assert _sha(p) == SHA_INE[nombre], f"{nombre} no es el fichero del INE con sha256 fijado"
    texto = p.read_bytes().decode("iso-8859-1")  # el HTML del INE no es UTF-8; solo se leen los códigos numéricos
    filas = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", texto, flags=re.S):
        celdas = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, flags=re.S)]
        if celdas and celdas[0].isdigit():
            filas.append(celdas)
    return filas


# ───────────────────────── M-A1-01: adaptador_eleccionesdb.build ─────────────────────────
SCHEMA = ("CREATE TABLE elecciones(id INTEGER,fecha TEXT); CREATE TABLE elecciones_fuentes(eleccion_id INTEGER,fuente TEXT,url_fuente TEXT,observaciones TEXT);"
          " CREATE TABLE territorios(id INTEGER,tipo TEXT,codigo_ccaa TEXT,codigo_provincia TEXT,codigo_municipio TEXT,codigo_distrito TEXT,codigo_seccion TEXT);"
          " CREATE TABLE resumen_territorial(eleccion_id INTEGER,territorio_id INTEGER); CREATE TABLE partidos(id INTEGER,siglas TEXT,denominacion TEXT);"
          " CREATE TABLE votos_territoriales(eleccion_id INTEGER,territorio_id INTEGER,partido_id INTEGER,votos INTEGER);")
# Cantabria (elección 237, comunidad 06, provincia 39): tres secciones en dos municipios; el resumen_territorial las declara todas.
TERR = [(1, "seccion", "06", "39", "075", "01", "1"), (2, "seccion", "06", "39", "075", "01", "2"), (3, "seccion", "06", "39", "080", "01", "1")]
VOTOS = [(1, 1, 100), (1, 2, 50), (2, 1, 90), (2, 2, 40), (3, 1, 70), (3, 2, 30)]
PARTIDOS = [(1, "PP", "Partido Popular"), (2, "PSOE", "Partido Socialista")]


class EleccionesDBFallaCerrado(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def _db(self, terr=TERR, votos=VOTOS, partidos=PARTIDOS, resumen=None):
        p = self.dir / "x.sqlite"
        p.unlink(missing_ok=True)
        c = sqlite3.connect(p)
        c.executescript(SCHEMA)
        c.execute("INSERT INTO elecciones VALUES(237,'2023-05-28')")
        c.execute("INSERT INTO elecciones_fuentes VALUES(237,'Gobierno','https://example.test','')")
        for t in terr:
            c.execute("INSERT INTO territorios VALUES(?,?,?,?,?,?,?)", t)
        for tid in (resumen if resumen is not None else [t[0] for t in terr]):
            c.execute("INSERT INTO resumen_territorial VALUES(237,?)", (tid,))
        c.executemany("INSERT INTO partidos VALUES(?,?,?)", partidos)
        c.executemany("INSERT INTO votos_territoriales VALUES(237,?,?,?)", votos)
        c.commit()
        c.close()
        return p

    def _rechaza(self, codigo, **kw):
        out = self.dir / "o"
        with self.assertRaises(edb.EleccionesDBError) as cm:
            edb.build(self._db(**kw), "cantabria_parlamento_2023", out, retrieved_at=RET)
        self.assertEqual(cm.exception.codigo, codigo)
        self.assertTrue(str(cm.exception).startswith(codigo + ": "), str(cm.exception))
        self.assertFalse((out / "data").exists(), "un rechazo no debe dejar el CSV escrito")
        return cm.exception

    def test_entrada_valida_da_los_mismos_bytes_que_antes(self):
        out = self.dir / "o"
        m = edb.build(self._db(), "cantabria_parlamento_2023", out, retrieved_at=RET)
        # CUSEC = provincia + municipio + distrito + sección a mano; el diccionario, sha256 medido con el adaptador anterior al parche (commit base) sobre esta entrada
        self.assertEqual((out / "data/resultados_electorales_normalizados.csv").read_bytes(),
                         b"CUSEC_KEY;party;votes\r\n3907501001;PP;100\r\n3907501001;PSOE;50\r\n3907501002;PP;90\r\n3907501002;PSOE;40\r\n3908001001;PP;70\r\n3908001001;PSOE;30\r\n")
        self.assertEqual(_sha(out / "contract/party_dictionary.json"), "99004fa0aad2400f382565eca5ecb323c76e4be6a46fa0030ea850a0144801a6")
        self.assertEqual((m["sections"], m["records"], m["candidate_votes"], m["parties"]), (3, 6, 380, 2))

    def test_01_fila_de_voto_duplicada(self):
        e = self._rechaza("EDB_VOTO_DUPLICADO", votos=VOTOS + [(1, 1, 100)])
        self.assertEqual(e.fila, {"territorio_id": 1, "partido_id": 1, "filas": [(1, 1)]})
        self.assertIn("1 filas repetidas", str(e))
        self.assertIn("territorio_id=1, partido_id=1, CUSEC=3907501001", str(e))

    def test_02_dos_de_tres_secciones_sin_votos(self):
        e = self._rechaza("EDB_SECCION_SIN_VOTOS", votos=VOTOS[:2])
        self.assertIn("2 de 3 secciones", str(e))
        self.assertEqual(e.fila, {"territorio_id": 2, "cusec": "3907501002", "cusecs": ["3907501002", "3908001001"]})  # lista todas, no solo la primera

    def test_03_votos_de_un_territorio_ausente_de_territorios(self):
        e = self._rechaza("EDB_VOTO_TERRITORIO_AUSENTE", terr=TERR[:2])
        self.assertEqual(e.fila, {"territorio_id": 3, "partido_id": 1, "filas": [(3, 1), (3, 2)]})
        self.assertIn("2 votos", str(e))

    def test_04_votos_de_un_partido_ausente_de_partidos(self):
        e = self._rechaza("EDB_VOTO_PARTIDO_AUSENTE", partidos=PARTIDOS[:1])
        self.assertEqual(e.fila, {"territorio_id": 1, "partido_id": 2, "filas": [(1, 2), (2, 2), (3, 2)]})
        self.assertIn("3 votos", str(e))

    def test_05_provincia_que_no_existe(self):
        e = self._rechaza("EDB_PROVINCIA_INVALIDA", terr=[(1, "seccion", "06", "99", "075", "01", "1")], votos=[(1, 1, 10)])
        self.assertIn("territorio_id=1", str(e))
        self.assertEqual(e.fila["codigo_provincia"], "99")

    def test_06_provincia_valida_pero_de_otra_comunidad(self):
        e = self._rechaza("EDB_PROVINCIA_FUERA_DE_CCAA", terr=[(1, "seccion", "06", "28", "079", "01", "1")], votos=[(1, 1, 10)])
        self.assertIn("comunidad 06", str(e))

    def test_07_partido_sin_siglas_ni_denominacion(self):
        e = self._rechaza("EDB_SIGLA_VACIA", partidos=[(1, "", ""), (2, "PSOE", "Partido Socialista")])
        self.assertEqual(e.fila["partido_id"], 1)
        self._rechaza("EDB_SIGLA_VACIA", partidos=[(1, None, None), (2, "PSOE", "x")])

    def test_08_sigla_vacia_con_denominacion_sigue_valiendo(self):
        out = self.dir / "o"
        edb.build(self._db(partidos=[(1, "", "Agrupación Independiente"), (2, "PSOE", "x")]), "cantabria_parlamento_2023", out, retrieved_at=RET)
        with (out / "data/resultados_electorales_normalizados.csv").open(encoding="utf-8", newline="") as f:
            partidos = {r["party"] for r in csv.DictReader(f, delimiter=";")}
        self.assertEqual(partidos, {"Agrupación Independiente", "PSOE"})

    def test_09_votos_de_otra_comunidad_de_la_misma_eleccion_no_son_huerfanos(self):
        # Ceuta y Melilla comparten la elección 247: los votos de la sección de la otra comunidad existen en `territorios` y se excluyen, no se rechazan.
        p = self.dir / "cm.sqlite"
        c = sqlite3.connect(p)
        c.executescript(SCHEMA)
        c.execute("INSERT INTO elecciones VALUES(247,'2023-05-28')")
        c.execute("INSERT INTO elecciones_fuentes VALUES(247,'Ministerio','https://example.test','')")
        c.executemany("INSERT INTO territorios VALUES(?,?,?,?,?,?,?)", [(18, "seccion", "18", "51", "001", "01", "1"), (19, "seccion", "19", "52", "001", "01", "1")])
        c.executemany("INSERT INTO resumen_territorial VALUES(247,?)", [(18,), (19,)])
        c.execute("INSERT INTO partidos VALUES(1,'P','Partido')")
        c.executemany("INSERT INTO votos_territoriales VALUES(247,?,?,?)", [(18, 1, 10), (19, 1, 20)])
        c.commit()
        c.close()
        self.assertEqual(edb.build(p, "ceuta_asamblea_local_2023", self.dir / "a", retrieved_at=RET)["candidate_votes"], 10)
        self.assertEqual(edb.build(p, "melilla_asamblea_local_2023", self.dir / "b", retrieved_at=RET)["candidate_votes"], 20)

    def test_10_provincias_por_comunidad_son_las_del_ine(self):
        filas = _filas_ine("cod_ccaa_provincia.htm")  # CODAUTO, Comunidad, CPRO, Provincia
        oficial: dict[str, set[str]] = {}
        for ca, _nombre, pro, _prov in filas:
            oficial.setdefault(ca, set()).add(pro)
        self.assertEqual((len(oficial), sum(len(v) for v in oficial.values())), (19, 52))
        self.assertEqual({k: set(v) for k, v in edb.PROVINCIAS_POR_CCAA.items()}, oficial)
        self.assertEqual(edb.PROVINCIAS_INE, {pro for ps in oficial.values() for pro in ps})
        self.assertLessEqual({v[1] for v in edb.ELECTIONS_SNAPSHOT.values()}, set(edb.PROVINCIAS_POR_CCAA))


# ───────────────────────── M-A1-04: adaptador_infoelectoral_generales ─────────────────────────
PRE = gen.prefijo(2008, "03")  # 02200803
N = gen.nombres_ficheros(2008, "03")  # 03020803.DAT, 09020803.DAT, 10020803.DAT


def r09(prov, mun, dis, sec, mesa, censo, blancos, nulos, cand, ccaa="01"):
    cabeza = f"{PRE}1{ccaa}{prov}{mun}{dis}{sec:<4}{mesa}"
    cuerpo = f"{censo:07d}{censo:07d}{0:07d}{0:07d}{0:07d}{0:07d}{blancos:07d}{nulos:07d}{cand:07d}"
    return (cabeza + cuerpo).ljust(100, "0") + "S"


def r10(prov, mun, dis, sec, mesa, partido, votos, ccaa="01"):
    return f"{PRE}1{ccaa}{prov}{mun}{dis}{sec:<4}{mesa}{partido}{votos:07d}"


def r03(partido, siglas):
    return f"{PRE}{partido}{siglas:<50}{siglas:<150}"


def base():
    r9 = [r09("22", "001", "01", "001", "A", 200, 3, 2, 100), r09("22", "001", "01", "001", "B", 150, 1, 1, 80),
          r09("44", "002", "01", "002", "U", 90, 0, 1, 50, ccaa="02"), r09("22", "999", "99", "001", "U", 10, 0, 0, 5)]
    r10_ = [r10("22", "001", "01", "001", "A", "000001", 60), r10("22", "001", "01", "001", "A", "000002", 40),
            r10("22", "001", "01", "001", "B", "000001", 80), r10("44", "002", "01", "002", "U", "000002", 50),
            r10("22", "999", "99", "001", "U", "000001", 5)]
    return r9, r10_, [r03("000001", "PSOE"), r03("000002", "ÑAÑA-PÚ")]


class GeneralesFallaCerrado(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def _zip(self, r9, r10_, r3, enc3="iso-8859-1", nombre="z.zip"):
        p = self.dir / nombre
        with zipfile.ZipFile(p, "w") as zf:  # fecha fija: el ZIP es reproducible
            for fich, datos in ((N["mesas"], "\r\n".join(r9).encode("iso-8859-1")), (N["votos"], "\r\n".join(r10_).encode("iso-8859-1")),
                                (N["candidaturas"], "\r\n".join(r3).encode(enc3))):
                zf.writestr(zipfile.ZipInfo(fich, date_time=(2026, 12, 18, 0, 0, 0)), datos)
        return p

    def _convertir(self, r9, r10_, r3, **kw):
        enc3 = kw.pop("enc3", "iso-8859-1")
        p = self._zip(r9, r10_, r3, enc3)
        return gen.convertir(p, 2008, "03", self.dir / "o", sha256_esperado=_sha(p), **kw)

    def _rechaza(self, codigo, donde=None, **kw):
        r9, r10_, r3 = kw.pop("lineas")
        with self.assertRaises(gen.GeneralesError) as cm:
            self._convertir(r9, r10_, r3, **kw)
        self.assertEqual(cm.exception.codigo, codigo, str(cm.exception))
        if donde:
            self.assertEqual(cm.exception.donde, donde)
            self.assertIn(donde, str(cm.exception))
        return cm.exception

    # --- huella obligatoria y versionada ---
    def test_01_sin_sha256_no_se_convierte(self):
        r9, r10_, r3 = base()
        p = self._zip(r9, r10_, r3)
        for malo in (None, ""):
            with self.assertRaises(gen.GeneralesError) as cm:
                gen.convertir(p, 2008, "03", self.dir / "o", sha256_esperado=malo)
            self.assertEqual(cm.exception.codigo, "GEN_SHA256_AUSENTE")
        self.assertFalse((self.dir / "o").exists())

    def test_02_sha256_distinto_o_mal_formado(self):
        r9, r10_, r3 = base()
        p = self._zip(r9, r10_, r3)
        with self.assertRaises(gen.GeneralesError) as cm:
            gen.convertir(p, 2008, "03", self.dir / "o", sha256_esperado="0" * 64)
        self.assertEqual(cm.exception.codigo, "GEN_SHA256_DISTINTO")
        with self.assertRaises(gen.GeneralesError) as cm:
            gen.convertir(p, 2008, "03", self.dir / "o", sha256_esperado="no-es-un-sha")
        self.assertEqual(cm.exception.codigo, "GEN_SHA256_INVALIDO")

    def test_03_el_sha256_sale_del_sha256sums_y_no_se_puede_contradecir(self):
        r9, r10_, r3 = base()
        p = self._zip(r9, r10_, r3)
        h = _sha(p)
        sumas = self.dir / "SHA256SUMS"
        sumas.write_text(f"{h}  z.zip\n", encoding="utf-8")
        self.assertEqual(gen.sha256_esperado_de(p, None, sumas), h)
        self.assertEqual(gen.sha256_esperado_de(p, h.upper(), sumas), h)
        with self.assertRaises(gen.GeneralesError) as cm:
            gen.sha256_esperado_de(p, "1" * 64, sumas)
        self.assertEqual(cm.exception.codigo, "GEN_SHA256_DISCREPANTE")
        with self.assertRaises(gen.GeneralesError) as cm:  # sin línea en SHA256SUMS ni --sha256
            gen.sha256_esperado_de(self.dir / "otro.zip", None, sumas)
        self.assertEqual(cm.exception.codigo, "GEN_SHA256_AUSENTE")
        self.assertEqual(gen.sha256_esperado_de(self.dir / "otro.zip", "2" * 64, sumas), "2" * 64)  # primera bajada: el sha256 se da y se versiona

    def test_04_sha256sums_mal_formado_o_con_nombres_repetidos(self):
        sumas = self.dir / "SHA256SUMS"
        sumas.write_text(f"{'a' * 64}  a.zip\nesto no es una suma\n", encoding="utf-8")
        with self.assertRaises(gen.GeneralesError) as cm:
            gen.leer_sumas(sumas)
        self.assertEqual((cm.exception.codigo, cm.exception.donde), ("GEN_SUMAS_INVALIDAS", "SHA256SUMS:2"))
        sumas.write_text(f"{'a' * 64}  a.zip\n{'b' * 64}  a.zip\n", encoding="utf-8")
        with self.assertRaises(gen.GeneralesError) as cm:
            gen.leer_sumas(sumas)
        self.assertEqual(cm.exception.codigo, "GEN_SUMAS_INVALIDAS")

    def test_05_el_sha256sums_versionado_trae_el_zip_de_2023_con_su_fuente(self):
        self.assertEqual(gen.leer_sumas(gen.SUMAS_VERSIONADAS), {"02202307_MESA.zip": SHA_ZIP_2023})
        contratos = (ROOT / "motor/configuracion/contratos_infoelectoral.yaml").read_text(encoding="utf-8")
        self.assertIn(f"source_sha256: {SHA_ZIP_2023}", contratos)  # la misma huella que fijan los contratos de 2023 (101 entradas `source_sha256`)

    # --- enteros estrictos con fichero:línea ---
    def test_06_voto_no_numerico_con_fichero_y_linea(self):
        r9, r10_, r3 = base()
        r10_[2] = r10_[2][:29] + "ABCDEFG"
        e = self._rechaza("GEN_ENTERO_INVALIDO", f"{N['votos']}:3", lineas=(r9, r10_, r3))
        self.assertIn("'ABCDEFG'", str(e))

    def test_07_campo_numerico_vacio_ya_no_vale_cero(self):
        r9, r10_, r3 = base()
        r10_[0] = r10_[0][:29] + " " * 7
        self._rechaza("GEN_ENTERO_INVALIDO", f"{N['votos']}:1", lineas=(r9, r10_, r3))

    def test_08_voto_negativo_compensado_en_el_09(self):
        r9, r10_, r3 = base()
        r10_[0] = r10("22", "001", "01", "001", "A", "000001", -5)  # -000005: cabe en los 7 caracteres del campo
        r9[0] = r09("22", "001", "01", "001", "A", 200, 3, 2, 35)  # 09 = -5 + 40: la suma cuadra y antes entraba
        e = self._rechaza("GEN_ENTERO_NEGATIVO", f"{N['votos']}:1", lineas=(r9, r10_, r3))
        self.assertIn("'-000005'", str(e))

    def test_09_entero_negativo_en_el_09(self):
        r9, r10_, r3 = base()
        r9[1] = r9[1][:72] + "-000001" + r9[1][79:]  # nulos (columnas 73-79): 7 caracteres
        self._rechaza("GEN_ENTERO_NEGATIVO", f"{N['mesas']}:2", lineas=(r9, r10_, r3))

    def test_10_lineas_truncadas(self):
        r9, r10_, r3 = base()
        r10_[0] = r10_[0][:29]  # sin el campo de votos
        self._rechaza("GEN_LINEA_CORTA", f"{N['votos']}:1", lineas=(r9, r10_, r3))
        r9, r10_, r3 = base()
        r9[0] = r9[0][:70]  # antes de los votos a candidaturas
        self._rechaza("GEN_LINEA_CORTA", f"{N['mesas']}:1", lineas=(r9, r10_, r3))

    # --- provincia, candidatura y líneas ajenas ---
    def test_11_provincia_99_fuera_de_cera_es_error(self):
        r9, r10_, r3 = base()
        r9.append(r09("99", "001", "01", "001", "A", 10, 0, 0, 5))
        r10_.append(r10("99", "001", "01", "001", "A", "000001", 5))
        self._rechaza("GEN_PROVINCIA_INVALIDA", f"{N['mesas']}:5", lineas=(r9, r10_, r3))

    def test_12_provincia_99_en_cera_sigue_valiendo(self):
        # 02202307_MESA.zip trae totales de CERA con provincia 99 (20 líneas del 09, 287 del 10, todas con municipio 999): se excluyen del CSV, no son un error.
        r9, r10_, r3 = base()
        r9.append(r09("99", "999", "90", "0", "U", 10, 0, 0, 5))
        r10_.append(r10("99", "999", "90", "0", "U", "000001", 5))
        m = self._convertir(r9, r10_, r3)
        self.assertEqual(sorted(m["provincias"]), ["22", "44"])

    def test_13_provincia_inexistente_en_el_filtro(self):
        r9, r10_, r3 = base()
        with self.assertRaises(gen.GeneralesError) as cm:
            self._convertir(r9, r10_, r3, provincias={"99"})
        self.assertEqual(cm.exception.codigo, "GEN_PROVINCIA_INVALIDA")

    def test_14_codigo_de_candidatura_repetido_en_el_03(self):
        r9, r10_, r3 = base()
        r3.append(r03("000001", "OTRO"))  # mismo código con otras siglas: antes ganaba el último
        e = self._rechaza("GEN_CANDIDATURA_REPETIDA", f"{N['candidaturas']}:3", lineas=(r9, r10_, r3))
        self.assertIn("línea 1", str(e))

    def test_15_linea_basura_en_cada_fichero(self):
        for fichero, i in (("mesas", 0), ("votos", 1), ("candidaturas", 2)):
            with self.subTest(fichero):
                lineas = [list(x) for x in base()]
                lineas[i].insert(1, "BASURA 0123")
                self._rechaza("GEN_LINEA_AJENA", f"{N[fichero]}:2", lineas=tuple(lineas))

    def test_16_lineas_vacias_al_final_siguen_valiendo(self):
        r9, r10_, r3 = base()
        self.assertEqual(sorted(self._convertir(r9 + [""], r10_ + [""], r3 + [""])["provincias"]), ["22", "44"])

    # --- decodificación ---
    def test_17_siglas_en_utf8_son_un_error_no_mojibake(self):
        r9, r10_, r3 = base()
        self._rechaza("GEN_CODIFICACION", f"{N['candidaturas']}:2", lineas=(r9, r10_, r3), enc3="utf-8")

    def test_18_siglas_en_iso_8859_1_siguen_valiendo(self):
        r9, r10_, r3 = base()
        self._convertir(r9, r10_, r3)
        with (self.dir / "o" / "generales_2008-03_44.csv").open(encoding="utf-8", newline="") as f:
            self.assertEqual({r["partido"] for r in csv.DictReader(f)}, {"ÑAÑA-PÚ"})

    # --- la entrada válida no cambia ---
    def test_19_entrada_valida_da_los_mismos_bytes_que_antes(self):
        r9, r10_, r3 = base()
        self._convertir(r9, r10_, r3)
        # sha256 medidos con el adaptador anterior al parche (commit base) sobre esta misma entrada
        self.assertEqual(_sha(self.dir / "o/generales_2008-03_22.csv"), "55d2d8d400986d48d38677016012a86b844025cd04a9abe269b1248f32503bc0")
        self.assertEqual(_sha(self.dir / "o/generales_2008-03_44.csv"), "1133e20ae00135831aa6d84d01085d6f3f4161300ea4918804ffdf5229619ee9")

    def test_20_provincias_ine_son_las_de_cod_provincia(self):
        oficial = {fila[0] for fila in _filas_ine("cod_provincia.htm")}
        self.assertEqual(len(oficial), 52)
        self.assertEqual(gen.PROVINCIAS_INE, oficial)

    # --- CLI y guion ---
    def _cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = gen.main(list(args))
        return rc, out.getvalue(), err.getvalue()

    def test_21_cli_exige_sha256_y_sale_con_2_y_un_mensaje(self):
        r9, r10_, r3 = base()
        p = self._zip(r9, r10_, r3)
        sin = self.dir / "no_existe_SHA256SUMS"
        base_args = ("--zip", str(p), "--anio", "2008", "--mes", "03", "--salida", str(self.dir / "cli"), "--sumas", str(sin))
        rc, _o, err = self._cli(*base_args)
        self.assertEqual(rc, 2)
        self.assertIn("GEN_SHA256_AUSENTE", err)
        rc, _o, err = self._cli(*base_args, "--sha256", "0" * 64)
        self.assertEqual(rc, 2)
        self.assertIn("GEN_SHA256_DISTINTO", err)
        rc, out, _e = self._cli(*base_args, "--sha256", _sha(p))
        self.assertEqual(rc, 0)
        self.assertIn("2008-03: 2 provincias", out)
        sumas = self.dir / "SHA256SUMS"
        sumas.write_text(f"{_sha(p)}  z.zip\n", encoding="utf-8")
        rc, _o, _e = self._cli("--zip", str(p), "--anio", "2008", "--mes", "03", "--salida", str(self.dir / "cli2"), "--sumas", str(sumas))
        self.assertEqual(rc, 0)

    def test_22_el_guion_de_subida_usa_el_sha256sums_versionado(self):
        guion = ROOT / "datos/fuentes/infoelectoral_generales_historico/SUBIR_RELEASES.sh"
        t = guion.read_text(encoding="utf-8")
        self.assertIn("infoelectoral_generales_historico/SHA256SUMS", t)
        self.assertIn("--sha256", t)
        self.assertNotIn("SHA256SUMS_generales_historico.txt", t)
        self.assertNotIn("pásalas al chat", t)
        if shutil.which("bash"):
            self.assertEqual(subprocess.run(["bash", "-n", str(guion)], capture_output=True).returncode, 0)


# ───────────────────────── M-A5-07: doble_vuelta.cargar_votos ─────────────────────────
class DobleVueltaCargarVotos(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def _csv(self, *filas):
        p = self.dir / "votos.csv"
        p.write_text("district_id,party,votes\n" + "".join(f"{d},{pa},{v}\n" for d, pa, v in filas), encoding="utf-8")
        return p

    def test_negativo_se_rechaza_con_fichero_linea_distrito_y_partido(self):
        with self.assertRaises(ValueError) as cm:
            dv.cargar_votos(self._csv(("1", "PP", "-5"), ("1", "PSOE", "10")))
        self.assertEqual(str(cm.exception), "DV_VOTO_NEGATIVO: votos.csv:2: votes='-5' (distrito 1, partido PP)")

    def test_no_enteros_se_rechazan(self):
        for malo in ("1.5", "12.0", "abc", "", "1e3", "+5", "1_0", "٣", "0x10", "1 000"):
            with self.subTest(malo):
                with self.assertRaises(ValueError) as cm:
                    dv.cargar_votos(self._csv(("1", "PP", "5"), ("1", "PSOE", malo)))
                self.assertTrue(str(cm.exception).startswith("DV_VOTO_NO_ENTERO: votos.csv:3: "), str(cm.exception))

    def test_celda_ausente_se_rechaza(self):
        p = self.dir / "corto.csv"
        p.write_text("district_id,party,votes\n1,PP\n", encoding="utf-8")
        with self.assertRaises(ValueError) as cm:
            dv.cargar_votos(p)
        self.assertTrue(str(cm.exception).startswith("DV_VOTO_NO_ENTERO: corto.csv:2: "))

    def test_la_doble_vuelta_no_se_calcula_con_votos_negativos(self):
        bloques = self.dir / "bloques.csv"
        bloques.write_text("eleccion,siglas,bloque_propuesto,motivo\n2023-07,PP,Derecha nacional,x\n2023-07,PSOE,Izquierdas,x\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            dv.generar(self._csv(("1", "PP", "-5"), ("1", "PSOE", "10")), bloques, "2023-07", self.dir / "salida.csv")
        self.assertFalse((self.dir / "salida.csv").exists())

    def test_votos_validos_no_cambian(self):
        self.assertEqual(dv.cargar_votos(self._csv(("1", "PP", "40"), ("1", "PP", "2"), ("1", "PSOE", "0"), ("02", "PSOE", "007"), ("1", "VOX", " 25 "))),
                         {"1": {"PP": 42, "PSOE": 0, "VOX": 25}, "02": {"PSOE": 7}})


if __name__ == "__main__":
    unittest.main()
