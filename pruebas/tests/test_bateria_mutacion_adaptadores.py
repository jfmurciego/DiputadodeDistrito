#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: batería de mutación parametrizada sobre el registro de adaptadores de entrada (M-A1-17 de la auditoría del 18-12)
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: (1) `motor/herramientas/registro_adaptadores.py` cuadra con el código: función de entrada, excepción y códigos estables (contrastados con los
  literales de cada módulo), y cada mutación genérica o aplica (con casos) o no aplica (con motivo). (2) Ningún módulo de `motor/herramientas/` que lea una
  fuente existe sin registro: el descubrimiento es por patrón de nombre, por una lista cerrada de lectores cuyo nombre no encaja y por contenido (una función
  lectora de nivel superior: `parse_votes`, `read_results`…); la lista de excepciones, y la de adaptadores aún sin batería, solo pueden encoger.
  (3) Para CADA adaptador registrado con batería se aplican sus mutaciones genéricas (vacío, truncado, no numérico, negativo, duplicado, huérfano,
  codificación, provincia inválida, sha256 ausente o incorrecto, y los rechazos propios) a su fixture y se exige el fallo: con su código `EDB_*`/`GEN_*`/`DV_*`
  donde el adaptador lo tiene y, donde todavía no, con la excepción y el mensaje que lo aíslan. Lo que un adaptador acepta hoy (hallazgos de la auditoría) queda
  fijado en un caso `acepta`: si un cambio lo cierra, la prueba lo avisa para que pase a exigir su fallo. Las fixtures son las de
  `pruebas/tests/test_adaptadores_fallo_cerrado.py`, `test_adaptador_minsait_csv.py` y `test_fuente_infoelectoral_mesas.py`, importadas (sin copiarlas); las
  mutaciones son expresiones sobre ellas y los valores esperados, literales de cada fixture. Sin red, sin reloj, sin datos de `motor/inputs/`.
"""
from __future__ import annotations

import csv
import importlib
import re
import sqlite3
import sys
import tempfile
import unittest
import zipfile
from dataclasses import dataclass
from unittest import mock
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[2]
for _p in (ROOT / "motor", ROOT / "pruebas" / "tests"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from herramientas import registro_adaptadores as reg  # noqa: E402
import test_adaptadores_fallo_cerrado as fc  # noqa: E402  (fixtures de EleccionesDB, generales y doble vuelta)
import test_adaptador_minsait_csv as t_minsait  # noqa: E402
import test_fuente_infoelectoral_mesas as t_mesas  # noqa: E402

# Techos que solo bajan: una PR que registre una batería o quite una excepción baja el techo en la misma PR (la prueba exige la igualdad).
TECHO_EXCEPCIONES = 2
TECHO_SIN_BATERIA = 14
# Lectores que la revisión R7 halló sin registro (el nombre no los encontraba): literal e independiente de `reg.LECTORES_FUERA_DE_PATRON`.
LECTORES_HALLADOS_EN_R7 = ("procesar_f10_resultados_aragon_cyl", "adquirir_siel_andalucia_2026", "materializar_fuentes_nacionales_ine")


@dataclass(frozen=True)
class Caso:
    """Una mutación aplicada a la fixture válida de un adaptador. `llamada` prepara la entrada mutada y llama a la función de entrada."""
    mutacion: str                                 # una de `reg.MUTACIONES`
    etiqueta: str                                 # variante, única dentro del adaptador
    llamada: Callable[[], object]
    codigo: str | None = None                     # código estable esperado (EDB_*, GEN_*, DV_*)
    texto: str = ""                               # sin código estable: expresión regular que aísla la causa en el mensaje
    excepcion: type | tuple | None = None         # por defecto, la del registro (con código) o ValueError (sin él)
    acepta: str = ""                              # hallazgo: hoy el adaptador lo acepta (fijado para que cerrarlo se note)
    salida: Path | None = None                    # tras el rechazo no debe existir (salvo `residuo`)
    residuo: str = ""                             # hallazgo: el rechazo deja salida a medias


def _con(clase, atributo: str | None, carpeta: Path):
    """Instancia una clase de pruebas existente solo para usar sus métodos de fixture (`_db`, `_zip`, `_csv`, `_source`...): sin duplicarlos.
    `atributo` es donde esa clase guarda su carpeta de trabajo (`dir`, `root`)."""
    carpeta.mkdir(parents=True, exist_ok=True)
    obj = clase()
    if atributo:
        setattr(obj, atributo, carpeta)
    return obj


def _modulo(a: reg.Adaptador):
    return importlib.import_module("herramientas." + a.modulo)


# ───────────────────────── EleccionesDB ─────────────────────────
ELECCION_EDB = "cantabria_parlamento_2023"


def casos_eleccionesdb(tmp: Path) -> list[Caso]:
    edb = importlib.import_module("herramientas.adaptador_eleccionesdb")

    def caso(mutacion, etiqueta, db_kw=None, preparar=None, build_kw=None, **kw):
        d = tmp / etiqueta
        f = _con(fc.EleccionesDBFallaCerrado, "dir", d)
        out = d / "o"

        def llamada():
            db = f._db(**(db_kw or {}))
            if preparar:
                db = preparar(db, d)
            return edb.build(db, ELECCION_EDB, out, **{"retrieved_at": fc.RET, **(build_kw or {})})
        if kw.get("codigo"):
            kw.setdefault("salida", out / "data")
        return Caso(mutacion, etiqueta, llamada, **kw)

    def a_la_mitad(db, d):
        crudo = db.read_bytes()
        cortado = d / "cortado.sqlite"
        cortado.write_bytes(crudo[:len(crudo) // 2])
        return cortado

    return [
        caso("vacio", "eleccion_sin_votos", db_kw=dict(votos=[]), texto="cero votos por sección"),
        caso("vacio", "sin_secciones", db_kw=dict(terr=[], votos=[]), texto="cero secciones"),
        caso("vacio", "partido_sin_siglas_ni_denominacion", db_kw=dict(partidos=[(1, "", ""), (2, "PSOE", "Partido Socialista")]), codigo="EDB_SIGLA_VACIA"),
        caso("truncado", "sqlite_a_la_mitad", preparar=a_la_mitad, texto="malformed", excepcion=sqlite3.DatabaseError),
        caso("no_numerico", "votos_abc", db_kw=dict(votos=[(1, 1, "abc")] + fc.VOTOS[1:]), texto="invalid literal for int",
             residuo="H-A1-05: el rechazo llega con el CSV ya abierto: queda `data/` a medias y el mensaje no dice fila"),
        caso("negativo", "votos_negativos", db_kw=dict(votos=[(1, 1, -5)] + fc.VOTOS[1:]), texto="Votos negativos",
             residuo="el rechazo llega con el CSV ya abierto: queda `data/` a medias y el mensaje no dice fila"),
        caso("duplicado", "voto_repetido", db_kw=dict(votos=fc.VOTOS + [(1, 1, 100)]), codigo="EDB_VOTO_DUPLICADO"),
        caso("huerfano", "territorio_ausente", db_kw=dict(terr=fc.TERR[:2]), codigo="EDB_VOTO_TERRITORIO_AUSENTE"),
        caso("huerfano", "partido_ausente", db_kw=dict(partidos=fc.PARTIDOS[:1]), codigo="EDB_VOTO_PARTIDO_AUSENTE"),
        caso("huerfano", "secciones_sin_votos", db_kw=dict(votos=fc.VOTOS[:2]), codigo="EDB_SECCION_SIN_VOTOS"),
        caso("provincia_invalida", "provincia_99", db_kw=dict(terr=[(1, "seccion", "06", "99", "075", "01", "1")], votos=[(1, 1, 10)]), codigo="EDB_PROVINCIA_INVALIDA"),
        caso("provincia_invalida", "provincia_de_otra_comunidad", db_kw=dict(terr=[(1, "seccion", "06", "28", "079", "01", "1")], votos=[(1, 1, 10)]),
             codigo="EDB_PROVINCIA_FUERA_DE_CCAA"),
        caso("sha_ausente", "sin_huella_del_snapshot", build_kw=dict(snapshot_sha256=None),
             acepta="`snapshot_sha256` es opcional en `build`: la P12 pasa el pin ELECCIONESDB_SNAPSHOT_SHA256 (H-A1-03), pero llamado sin él nada comprueba la huella"),
        caso("sha_incorrecto", "huella_distinta", build_kw=dict(snapshot_sha256="0" * 64), texto="Huella del snapshot EleccionesDB no coincide"),
    ]


# ───────────────────────── Infoelectoral generales (ZIP de ancho fijo) ─────────────────────────
def casos_generales(tmp: Path) -> list[Caso]:
    gen = importlib.import_module("herramientas.adaptador_infoelectoral_generales")

    def sobre_lineas(mutacion, etiqueta, mutar, kw=None, **resto):
        d = tmp / etiqueta
        f = _con(fc.GeneralesFallaCerrado, "dir", d)

        def llamada():
            r9, r10_, r3 = fc.base()
            mutar(r9, r10_, r3)
            return f._convertir(r9, r10_, r3, **(kw or {}))
        return Caso(mutacion, etiqueta, llamada, salida=d / "o", **resto)

    def sobre_zip(mutacion, etiqueta, preparar, **resto):
        """`preparar(f, d)` devuelve (ruta del ZIP, argumentos de `convertir`)."""
        d = tmp / etiqueta
        f = _con(fc.GeneralesFallaCerrado, "dir", d)

        def llamada():
            zip_path, kw = preparar(f, d)
            return gen.convertir(zip_path, 2008, "03", d / "o", **kw)
        return Caso(mutacion, etiqueta, llamada, salida=d / "o", **resto)

    def zip_valido(f, d):
        return f._zip(*fc.base())

    def zip_vacio(f, d):
        p = d / "vacio.zip"
        p.write_bytes(b"")
        return p, dict(sha256_esperado=fc._sha(p))

    def zip_cortado(f, d):
        p = f._zip(*fc.base())
        corto = d / "cortado.zip"
        corto.write_bytes(p.read_bytes()[:200])
        return corto, dict(sha256_esperado=fc._sha(corto))

    def zip_sin_candidaturas(f, d):
        r9, r10_, _r3 = fc.base()
        p = d / "sin03.zip"
        with zipfile.ZipFile(p, "w") as zf:
            for nombre, lineas in ((fc.N["mesas"], r9), (fc.N["votos"], r10_)):
                zf.writestr(zipfile.ZipInfo(nombre, date_time=(2026, 12, 18, 0, 0, 0)), "\r\n".join(lineas).encode("iso-8859-1"))
        return p, dict(sha256_esperado=fc._sha(p))

    def con_sha(sha):
        def preparar(f, d):
            return zip_valido(f, d), dict(sha256_esperado=sha)
        return preparar

    def sumas_mal_formadas(d):
        sumas = d / "SHA256SUMS"
        sumas.write_text(f"{'a' * 64}  a.zip\nesto no es una suma\n", encoding="utf-8")
        return sumas

    def sha_discrepante():
        d = tmp / "sha_discrepante"
        f = _con(fc.GeneralesFallaCerrado, "dir", d)
        p = f._zip(*fc.base())
        sumas = d / "SHA256SUMS"
        sumas.write_text(f"{fc._sha(p)}  {p.name}\n", encoding="utf-8")
        return gen.sha256_esperado_de(p, "1" * 64, sumas)

    def sumas_invalidas():
        d = tmp / "sumas_invalidas"
        d.mkdir()
        return gen.leer_sumas(sumas_mal_formadas(d))

    def r10_voto(i, valor):
        def mutar(r9, r10_, r3):
            r10_[i] = r10_[i][:29] + valor
        return mutar

    def vaciar(r9, r10_, r3):
        r9.clear(), r10_.clear(), r3.clear()

    def voto_negativo_compensado(r9, r10_, r3):
        r10_[0] = fc.r10("22", "001", "01", "001", "A", "000001", -5)
        r9[0] = fc.r09("22", "001", "01", "001", "A", 200, 3, 2, 35)  # la suma cuadra: antes entraba

    def provincia_99(r9, r10_, r3):
        r9.append(fc.r09("99", "001", "01", "001", "A", 10, 0, 0, 5))
        r10_.append(fc.r10("99", "001", "01", "001", "A", "000001", 5))

    def suma_no_cuadra(r9, r10_, r3):
        r10_[0] = fc.r10("22", "001", "01", "001", "A", "000001", 61)  # 61 + 40 ≠ 100 votos a candidaturas del 09

    return [
        sobre_lineas("vacio", "sin_ninguna_mesa", vaciar, codigo="GEN_SIN_MESAS"),
        sobre_zip("vacio", "zip_de_0_bytes", zip_vacio, texto="not a zip", excepcion=zipfile.BadZipFile),
        sobre_lineas("truncado", "linea_del_10", r10_voto(0, ""), codigo="GEN_LINEA_CORTA"),
        sobre_lineas("truncado", "linea_del_09", lambda r9, r10_, r3: r9.__setitem__(0, r9[0][:70]), codigo="GEN_LINEA_CORTA"),
        sobre_zip("truncado", "zip_cortado", zip_cortado, texto="not a zip", excepcion=zipfile.BadZipFile),
        sobre_lineas("no_numerico", "voto_con_letras", r10_voto(2, "ABCDEFG"), codigo="GEN_ENTERO_INVALIDO"),
        sobre_lineas("no_numerico", "seccion_con_letra",
                     lambda r9, r10_, r3: r9.__setitem__(0, fc.r09("22", "001", "01", "A01", "A", 200, 3, 2, 100)), codigo="GEN_SECCION_NO_NUMERICA"),
        sobre_lineas("negativo", "voto_negativo_compensado_en_el_09", voto_negativo_compensado, codigo="GEN_ENTERO_NEGATIVO"),
        sobre_lineas("negativo", "nulos_negativos", lambda r9, r10_, r3: r9.__setitem__(1, r9[1][:72] + "-000001" + r9[1][79:]), codigo="GEN_ENTERO_NEGATIVO"),
        sobre_lineas("duplicado", "candidatura_repetida_en_el_03", lambda r9, r10_, r3: r3.append(fc.r03("000001", "OTRO")), codigo="GEN_CANDIDATURA_REPETIDA"),
        sobre_lineas("duplicado", "mesa_repetida_en_el_09", lambda r9, r10_, r3: r9.append(r9[0]), codigo="GEN_MESA_DUPLICADA"),
        sobre_lineas("duplicado", "voto_repetido_en_el_10", lambda r9, r10_, r3: r10_.append(r10_[0]), codigo="GEN_CANDIDATURA_REPETIDA_EN_MESA"),
        sobre_lineas("huerfano", "voto_de_mesa_ausente_del_09",
                     lambda r9, r10_, r3: r10_.append(fc.r10("22", "005", "01", "001", "A", "000001", 3)), codigo="GEN_VOTO_SIN_MESA"),
        sobre_lineas("huerfano", "candidatura_sin_siglas_en_el_03",
                     lambda r9, r10_, r3: r10_.append(fc.r10("22", "001", "01", "001", "A", "000009", 3)), codigo="GEN_CANDIDATURA_SIN_SIGLAS"),
        sobre_lineas("codificacion", "siglas_en_utf8_no_latin1", lambda r9, r10_, r3: None, kw=dict(enc3="utf-8"), codigo="GEN_CODIFICACION"),
        sobre_lineas("provincia_invalida", "provincia_99_fuera_de_cera", provincia_99, codigo="GEN_PROVINCIA_INVALIDA"),
        sobre_lineas("provincia_invalida", "filtro_con_provincia_99", lambda r9, r10_, r3: None, kw=dict(provincias={"99"}), codigo="GEN_PROVINCIA_INVALIDA"),
        sobre_zip("sha_ausente", "sin_sha256", con_sha(None), codigo="GEN_SHA256_AUSENTE"),
        sobre_zip("sha_incorrecto", "sha256_distinto", con_sha("0" * 64), codigo="GEN_SHA256_DISTINTO"),
        sobre_zip("sha_incorrecto", "sha256_mal_formado", con_sha("no-es-un-sha"), codigo="GEN_SHA256_INVALIDO"),
        Caso("sha_incorrecto", "sha256_contradice_al_sha256sums", sha_discrepante, codigo="GEN_SHA256_DISCREPANTE"),
        sobre_lineas("especifica", "linea_ajena_a_la_convocatoria", lambda r9, r10_, r3: r9.insert(1, "BASURA 0123"), codigo="GEN_LINEA_AJENA"),
        sobre_lineas("especifica", "votos_del_10_no_suman_los_del_09", suma_no_cuadra, codigo="GEN_SUMA_NO_CUADRA"),
        sobre_zip("especifica", "zip_sin_el_fichero_03", zip_sin_candidaturas, codigo="GEN_FICHEROS_AUSENTES"),
        Caso("especifica", "sha256sums_mal_formado", sumas_invalidas, codigo="GEN_SUMAS_INVALIDAS"),
    ]


# ───────────────────────── Doble vuelta: votos por distrito ─────────────────────────
def casos_doble_vuelta(tmp: Path) -> list[Caso]:
    dv = importlib.import_module("herramientas.doble_vuelta")

    def con_filas(mutacion, etiqueta, filas, **resto):
        d = tmp / etiqueta
        f = _con(fc.DobleVueltaCargarVotos, "dir", d)
        return Caso(mutacion, etiqueta, lambda: dv.cargar_votos(f._csv(*filas)), **resto)

    def con_bytes(mutacion, etiqueta, contenido: bytes, **resto):
        d = tmp / etiqueta
        d.mkdir()
        p = d / "votos.csv"

        def llamada():
            p.write_bytes(contenido)
            return dv.cargar_votos(p)
        return Caso(mutacion, etiqueta, llamada, **resto)

    cab = b"district_id,party,votes\n"
    return [
        con_bytes("vacio", "solo_la_cabecera", cab,
                  acepta="`cargar_votos` devuelve {} sin error con un CSV sin filas: nada en esta función lo rechaza (¿lo para `generar`?)"),
        con_bytes("truncado", "fila_sin_la_celda_de_votos", cab + b"1,PP\n", codigo="DV_VOTO_NO_ENTERO"),
        con_filas("no_numerico", "votos_abc", [("1", "PP", "abc")], codigo="DV_VOTO_NO_ENTERO"),
        con_filas("negativo", "votos_negativos", [("1", "PP", "-5"), ("1", "PSOE", "10")], codigo="DV_VOTO_NEGATIVO"),
        con_bytes("codificacion", "latin1_no_utf8", cab + "1,Ñ,5\n".encode("latin-1"), texto="codec can't decode", excepcion=UnicodeDecodeError),
        con_bytes("especifica", "columna_votes_ausente", b"district_id,party\n1,PP\n", texto="votes", excepcion=KeyError),
    ]


# ───────────────────────── Minsait CSV por mesa ─────────────────────────
def casos_minsait(tmp: Path) -> list[Caso]:
    def caso(mutacion, etiqueta, mutar=None, bytes_=None, args=None, **resto):
        d = tmp / etiqueta
        f = _con(t_minsait.MinsaitCsvAdapterTests, None, d)
        f.setUp()
        out = d / "package"

        def llamada():
            origen = f._source(d)
            if mutar:
                with origen.open(encoding="utf-8", newline="") as fh:
                    lector = csv.DictReader(fh)
                    campos, filas = lector.fieldnames, list(lector)
                mutar(filas)
                with origen.open("w", encoding="utf-8", newline="") as fh:
                    w = csv.DictWriter(fh, fieldnames=campos)
                    w.writeheader()
                    w.writerows(filas)
            if bytes_ is not None:
                origen.write_bytes(bytes_(origen.read_bytes()))
            kw = dict(territory_id="aut01", election_id="andalucia_parlamento_2026", election_date="2026-05-17", edition="2025",
                      expected_sha256=f.adapter.sha256(origen), expected_ccaa="01", expected_provinces=8, expected_sections=8,
                      expected_polling_stations=8, expected_candidate_votes=36, source_url="https://example.invalid/source.csv", publisher="Minsait mirror")
            kw.update(args or {})
            return f.adapter.build(origen, out, **kw)
        return Caso(mutacion, etiqueta, llamada, salida=out, **resto)

    def fila_votos(i, valor):
        def mutar(filas):
            filas[i]["votos"] = valor
        return mutar

    return [
        caso("vacio", "fichero_de_0_bytes", bytes_=lambda b: b"", texto="sin columnas requeridas"),
        caso("vacio", "solo_la_cabecera", mutar=lambda filas: filas.clear(), texto="Secciones Minsait: 0 != 8"),
        caso("truncado", "fichero_cortado_a_la_mitad", bytes_=lambda b: b[:len(b) // 2], texto="Código territorial vacío"),
        caso("no_numerico", "votos_abc", mutar=fila_votos(0, "abc"), texto="invalid literal for int"),
        caso("negativo", "votos_negativos", mutar=fila_votos(0, "-1"), args=dict(expected_candidate_votes=35), texto="Votos negativos"),
        caso("duplicado", "fila_repetida_con_el_total_ajustado", mutar=lambda filas: filas.append(dict(filas[0])), args=dict(expected_candidate_votes=37),
             acepta="H-A1-05: una fila exacta repetida entra si el total del contrato se ajusta; solo protege ese total"),
        caso("codificacion", "latin1_no_utf8", mutar=lambda filas: filas[0].__setitem__("partido", "Ñ"), bytes_=lambda b: b.decode("utf-8").encode("latin-1"),
             texto="codec can't decode", excepcion=UnicodeDecodeError),
        caso("provincia_invalida", "provincia_99", mutar=lambda filas: filas[0].__setitem__("codigo_provincia", "99"),
             acepta="H-A1-05: no contrasta las provincias con la lista del INE; solo cuenta `expected_provinces`"),
        caso("sha_ausente", "sha256_vacio", args=dict(expected_sha256=""), texto="SHA-256 Minsait no coincide"),
        caso("sha_incorrecto", "sha256_distinto", args=dict(expected_sha256="0" * 64), texto="SHA-256 Minsait no coincide"),
        caso("especifica", "columna_votos_ausente", bytes_=lambda b: b.replace(b"votos", b"vot0", 1), texto="sin columnas requeridas"),
        caso("especifica", "comunidad_distinta_de_la_del_contrato", args=dict(expected_ccaa="02"), texto="CCAA inesperada"),
    ]


# ───────────────────────── Infoelectoral por mesa (conversión del contrato P12) ─────────────────────────
def casos_infoelectoral_mesas(tmp: Path) -> list[Caso]:
    from herramientas import fuente_infoelectoral_mesas as mesas

    def caso(mutacion, etiqueta, mutar=None, contrato=None, esperados=None, preparar_zip=None, **resto):
        d = tmp / etiqueta
        f = _con(t_mesas.InfoelectoralConversionTests, "root", d)
        out = d / "mesas.csv"

        def llamada():
            r9, r10_ = f._fixture()
            if mutar:
                mutar(r9, r10_)
            zip_path = preparar_zip(f, d, r9, r10_) if preparar_zip else f._zip(r9, r10_)
            c = f._contract(zip_path, **(esperados or {}))
            if contrato:
                contrato(c)
            return mesas.convert(zip_path, c, out)
        return Caso(mutacion, etiqueta, llamada, salida=out, **resto)

    def sin_clave(c):
        c.pop("source_sha256")

    def zip_de_0_bytes(f, d, r9, r10_):
        p = d / "cero.zip"
        p.write_bytes(b"")
        return p

    def zip_con_siglas_utf8(f, d, r9, r10_):
        p = d / "utf8.zip"
        with zipfile.ZipFile(p, "w") as zf:
            zf.writestr("09022307.DAT", "\r\n".join(r9).encode("iso-8859-1"))
            zf.writestr("10022307.DAT", "\r\n".join(r10_).encode("iso-8859-1"))
            zf.writestr("03022307.DAT", "\r\n".join([t_mesas.r03("000001", "ÑAÑA"), t_mesas.r03("000002", "PSOE")]).encode("utf-8"))
        return p

    def contrato_con(**campos):
        def mutar(c):
            c.update(campos)
        return mutar

    def voto_negativo_compensado(r9, r10_):
        # mesa 001/01/001/A: 4 + 6 = 10 votos en el 09; con -4 y 14 la suma se conserva (10) y solo el signo es inválido
        r10_[0] = t_mesas.r10("001", "01", "001", "A", "000001", -4)
        r10_[1] = t_mesas.r10("001", "01", "001", "A", "000002", 14)

    def voto_cortado_compensado(r9, r10_):
        # la línea 0 se corta justo antes del voto (columnas 30-36: vacío = 0) y la otra lleva los 10 de la mesa
        r10_[0] = r10_[0][:29]
        r10_[1] = t_mesas.r10("001", "01", "001", "A", "000002", 10)

    def a_provincia_99(r9, r10_):
        # la provincia son las columnas 12-13 de cada registro: todo el fichero (09 y 10) pasa a la 99
        r9[:] = [linea[:11] + "99" + linea[13:] for linea in r9]
        r10_[:] = [linea[:11] + "99" + linea[13:] for linea in r10_]

    return [
        caso("vacio", "sin_registros_del_10", mutar=lambda r9, r10_: r10_.clear(), texto="3 mesas con votos 10 distintos"),
        caso("vacio", "zip_de_0_bytes", preparar_zip=zip_de_0_bytes, texto="not a zip", excepcion=zipfile.BadZipFile),
        caso("truncado", "voto_cortado_del_10_con_la_suma_conservada", mutar=voto_cortado_compensado,
             acepta="R7: una línea del 10 cortada antes del voto se lee como 0 y entra si la otra línea de la mesa lleva la suma; el cuadre de totales solo lo para "
                    "si la suma cambia (el adaptador de generales sí lo cierra: GEN_LINEA_CORTA)"),
        caso("truncado", "linea_del_09", mutar=lambda r9, r10_: r9.__setitem__(0, r9[0][:70]), texto="mesas con votos 10 distintos"),
        caso("no_numerico", "voto_con_letras", mutar=lambda r9, r10_: r10_.__setitem__(0, r10_[0][:29] + "ABCDEFG"), texto="invalid literal for int"),
        caso("negativo", "voto_negativo_con_la_suma_conservada", mutar=voto_negativo_compensado,
             acepta="R7: un voto negativo entra y se escribe («-4») si otro voto de la mesa lo compensa; el cuadre de totales solo lo para si la suma cambia "
                    "(el adaptador de generales sí lo cierra: GEN_ENTERO_NEGATIVO)"),
        caso("duplicado", "mesa_repetida_en_el_09", mutar=lambda r9, r10_: r9.append(r9[0]), texto="Mesa duplicada en fichero 09"),
        caso("duplicado", "voto_repetido_en_el_10", mutar=lambda r9, r10_: r10_.append(r10_[0]), texto="Candidatura repetida en la mesa"),
        caso("huerfano", "voto_de_mesa_ausente_del_09",
             mutar=lambda r9, r10_: r10_.append(t_mesas.r10("005", "01", "001", "A", "000001", 3)), texto="Votos de una mesa ausente del fichero 09"),
        caso("huerfano", "candidatura_sin_siglas_en_el_03",
             mutar=lambda r9, r10_: r10_.append(t_mesas.r10("001", "01", "001", "A", "000009", 3)), texto="Candidatura sin siglas en fichero 03"),
        caso("codificacion", "siglas_en_utf8_no_latin1", preparar_zip=zip_con_siglas_utf8,
             acepta="H-A1-05: las siglas en UTF-8 de un fichero que debe ser ISO-8859-1 entran como mojibake (el adaptador de generales ya lo rechaza: GEN_CODIFICACION)"),
        caso("provincia_invalida", "provincia_99_con_datos_coherentes", mutar=a_provincia_99, contrato=contrato_con(province="99"),
             acepta="R7: no contrasta la provincia con la lista del INE (01-52): con el fichero 09, el 10 y el contrato coherentes en la provincia 99 convierte y escribe «99» "
                    "(solo cambiar el contrato, sin tocar el fichero, cae por «CCAA inesperada en el fichero 09: []», que no es esta validación; el adaptador de generales sí "
                    "la cierra: GEN_PROVINCIA_INVALIDA)"),
        caso("sha_ausente", "contrato_sin_source_sha256", contrato=sin_clave, texto="source_sha256", excepcion=KeyError),
        caso("sha_incorrecto", "sha256_distinto", contrato=contrato_con(source_sha256="0" * 64), texto="SHA-256 del ZIP Infoelectoral no coincide"),
        caso("especifica", "seccion_no_numerica",
             mutar=lambda r9, r10_: r9.__setitem__(0, r9[0][:18] + "A01 " + r9[0][22:]), texto="Sección no numérica"),
        caso("especifica", "totales_del_contrato_distintos", esperados=dict(candidate_votes=31, voters=34), texto="candidate_votes"),
    ]


CASOS_COMUNES = {
    "eleccionesdb": casos_eleccionesdb,
    "generales": casos_generales,
    "doble_vuelta_votos": casos_doble_vuelta,
    "minsait_csv": casos_minsait,
    "infoelectoral_mesas": casos_infoelectoral_mesas,
}


def casos_de(a: reg.Adaptador, tmp: Path) -> list[Caso]:
    if a.caso:
        modulo, funcion = a.caso.split(":")
        return getattr(importlib.import_module(modulo), funcion)(tmp)
    return CASOS_COMUNES[a.id](tmp)


def _codigo_de(exc: BaseException) -> str | None:
    propio = getattr(exc, "codigo", None)
    en_mensaje = re.match(r"([A-Z]{2,5}_[A-Z0-9_]+): ", str(exc))
    if propio and en_mensaje:
        assert propio == en_mensaje.group(1), f"el código del atributo ({propio}) no es el del mensaje ({en_mensaje.group(1)})"
    return propio or (en_mensaje.group(1) if en_mensaje else None)


# ───────────────────────── pruebas ─────────────────────────
class RegistroCuadraConElCodigo(unittest.TestCase):
    def test_el_registro_no_declara_nada_falso(self):
        self.assertEqual(reg.problemas(), [])

    def test_cada_prueba_citada_existe(self):
        for a in reg.ADAPTADORES:
            for t in a.cubierto_por:
                self.assertTrue((ROOT / "pruebas/tests" / f"{t}.py").is_file(), f"{a.id}: cubierto_por cita {t}, que no existe")

    def test_los_casos_vienen_de_la_bateria_o_de_un_modulo_que_existe(self):
        for a in reg.ADAPTADORES:
            if a.pendiente:
                self.assertNotIn(a.id, CASOS_COMUNES, f"{a.id}: tiene casos pero sigue `pendiente`: quita el motivo y baja TECHO_SIN_BATERIA")
            elif a.caso:
                modulo, funcion = a.caso.split(":")
                self.assertTrue(callable(getattr(importlib.import_module(modulo), funcion)), f"{a.id}: {a.caso} no es una función")
            else:
                self.assertIn(a.id, CASOS_COMUNES, f"{a.id}: sin `caso` ni casos en la batería común")
        self.assertEqual(set(CASOS_COMUNES) - {a.id for a in reg.ADAPTADORES}, set(), "casos de un adaptador que ya no está registrado")


class AdaptadorSinRegistro(unittest.TestCase):
    def test_no_hay_adaptador_sin_registro(self):
        self.assertEqual(reg.sin_registro(), [], "módulo que lee una fuente (por nombre, lista cerrada o función lectora) sin registrar: añádelo a ADAPTADORES (o, si no lo es, a EXCEPCIONES_SIN_REGISTRO con el motivo)")

    def test_un_adaptador_nuevo_sin_registro_se_detecta(self):
        # Prueba de la guarda: una carpeta de herramientas con un adaptador inventado y los registrados.
        with tempfile.TemporaryDirectory() as td:
            herr = Path(td)
            for nombre in ("adaptador_zeta_2030", "fuente_zeta", "resultados_oficiales_zeta", "calcular_otra_cosa"):
                (herr / f"{nombre}.py").write_text("# inventado\n", encoding="utf-8")
            for a in reg.ADAPTADORES:
                (herr / f"{a.modulo}.py").write_text("# registrado\n", encoding="utf-8")
            self.assertEqual(reg.sin_registro(herr), ["adaptador_zeta_2030", "fuente_zeta", "resultados_oficiales_zeta"])
            (herr / "fuente_r2.py").write_text("# excepción declarada\n", encoding="utf-8")
            self.assertEqual(reg.sin_registro(herr), ["adaptador_zeta_2030", "fuente_zeta", "resultados_oficiales_zeta"])

    def test_la_lista_cerrada_es_exactamente_lo_que_el_nombre_no_encuentra(self):
        registrados = {a.modulo for a in reg.ADAPTADORES}
        self.assertEqual(registrados - set(reg.descubrir_por_nombre()), set(reg.LECTORES_FUERA_DE_PATRON))
        self.assertEqual(len(reg.LECTORES_FUERA_DE_PATRON), len(set(reg.LECTORES_FUERA_DE_PATRON)))

    def test_los_lectores_que_el_nombre_no_atrapaba_estan_registrados_con_su_ruta(self):
        por_modulo = {a.modulo: a for a in reg.ADAPTADORES}
        for m in LECTORES_HALLADOS_EN_R7:
            self.assertIn(m, por_modulo, f"{m}: lee una fuente oficial y debe estar registrado")
            self.assertIn(m, reg.descubrir(), f"{m}: el descubrimiento no lo encuentra")
            self.assertTrue(por_modulo[m].pendiente, f"{m}: sin batería todavía: debe llevar el motivo en `pendiente`")
            self.assertIn(f"motor/herramientas/{m}.py", por_modulo[m].pendiente, f"{m}: el motivo debe citar la ruta del módulo")

    def test_un_lector_registrado_que_se_quita_del_registro_se_detecta(self):
        # Sin su entrada, el lector sigue en la lista cerrada y en el descubrimiento: `problemas()` y `sin_registro()` lo dicen.
        quitado = LECTORES_HALLADOS_EN_R7[0]
        sin_el = tuple(a for a in reg.ADAPTADORES if a.modulo != quitado)
        with mock.patch.object(reg, "ADAPTADORES", sin_el):
            self.assertTrue(any(quitado in m and "no está registrado" in m for m in reg.problemas()), reg.problemas())
            self.assertIn(quitado, reg.sin_registro())

    def test_un_lector_con_nombre_ajeno_se_detecta_por_su_contenido(self):
        # Prueba de la guarda por contenido: nombres que ningún patrón atrapa, con y sin función lectora de nivel superior.
        casos = {
            "calcular_zeta": "def parse_votes(payload):\n    return payload\n",
            "volcar_otra_cosa": "import csv\n\n\ndef read_results(ruta):\n    return list(csv.DictReader(open(ruta)))\n",
            "importar_zeta": "def cargar_votos(ruta):\n    pass\n",
            "calcular_sin_lector": "import csv, hashlib\n\n\ndef sumar(ruta):\n    return sum(1 for _ in csv.DictReader(open(ruta)))  # DictReader y sha256 no bastan\n",
            "calcular_metodo": "class A:\n    def parse_votes(self):\n        pass\n",
            "calcular_parecida": "def parse_votes_extra(x):\n    pass\n",
        }
        with tempfile.TemporaryDirectory() as td:
            herr = Path(td)
            for nombre, texto in casos.items():
                (herr / f"{nombre}.py").write_text(texto, encoding="utf-8")
            for a in reg.ADAPTADORES:
                (herr / f"{a.modulo}.py").write_text("# registrado\n", encoding="utf-8")
            self.assertEqual(reg.descubrir_por_nombre(herr), sorted(m for m in {a.modulo for a in reg.ADAPTADORES} if m not in reg.LECTORES_FUERA_DE_PATRON))
            self.assertEqual(reg.descubrir_por_contenido(herr), ["calcular_zeta", "importar_zeta", "volcar_otra_cosa"])
            self.assertEqual(reg.sin_registro(herr), ["calcular_zeta", "importar_zeta", "volcar_otra_cosa"])
            (herr / "tiempos_motor.py").write_text("def leer_resultados(c):\n    pass\n", encoding="utf-8")  # la excepción declarada
            self.assertEqual(reg.sin_registro(herr), ["calcular_zeta", "importar_zeta", "volcar_otra_cosa"])

    def test_la_lista_de_excepciones_solo_encoge(self):
        self.assertEqual(len(reg.EXCEPCIONES_SIN_REGISTRO), TECHO_EXCEPCIONES, "si quitas una excepción, baja TECHO_EXCEPCIONES; añadir una no está permitido: registra el adaptador")
        for modulo, motivo in reg.EXCEPCIONES_SIN_REGISTRO.items():
            self.assertGreaterEqual(len(motivo.split()), 4, f"{modulo}: motivo ilegible")

    def test_los_adaptadores_sin_bateria_solo_encogen(self):
        self.assertEqual(len(reg.sin_bateria()), TECHO_SIN_BATERIA, "al registrar una batería, quita `pendiente` y baja TECHO_SIN_BATERIA; añadir adaptadores sin batería no está permitido")


class BateriaDeMutacion(unittest.TestCase):
    """Una prueba por adaptador con batería (`test_<id>`, creadas abajo): cada caso es un `subTest` con adaptador, mutación y variante."""

    def _ejecutar(self, a: reg.Adaptador, c: Caso):
        with self.subTest(adaptador=a.id, mutacion=c.mutacion, caso=c.etiqueta):
            if c.acepta:
                try:
                    c.llamada()
                except Exception as exc:  # noqa: BLE001 - cualquier rechazo cuenta
                    self.fail(f"{a.id}/{c.etiqueta}: ya rechaza esto ({type(exc).__name__}: {str(exc)[:120]}). Cambia el caso para exigir el fallo (`codigo=` o `texto=`) y quita el hallazgo: «{c.acepta}»")
                return
            esperada = c.excepcion or (getattr(_modulo(a), a.excepcion, ValueError) if c.codigo else ValueError)
            with self.assertRaises(esperada) as cm:
                c.llamada()
            if c.codigo:
                self.assertEqual(_codigo_de(cm.exception), c.codigo, str(cm.exception)[:200])
                self.assertTrue(str(cm.exception).startswith(c.codigo + ": "), str(cm.exception)[:200])
            else:
                self.assertRegex(str(cm.exception), c.texto)
            if c.salida is not None and not c.residuo:
                self.assertFalse(c.salida.exists(), f"{a.id}/{c.etiqueta}: el rechazo dejó escrito {c.salida}")

    def _verificar_casos(self, a: reg.Adaptador, casos: list[Caso]):
        self.assertTrue(casos, f"{a.id}: sin casos")
        etiquetas = [c.etiqueta for c in casos]
        self.assertEqual(len(etiquetas), len(set(etiquetas)), f"{a.id}: etiquetas repetidas")
        self.assertEqual({c.mutacion for c in casos}, set(a.mutaciones), f"{a.id}: las mutaciones con caso no son las declaradas en el registro")
        for c in casos:
            self.assertEqual(sum(bool(x) for x in (c.codigo, c.texto, c.acepta)), 1, f"{a.id}/{c.etiqueta}: un caso lleva exactamente uno de codigo, texto o acepta")
            if c.codigo:
                self.assertIn(c.codigo, a.codigos, f"{a.id}/{c.etiqueta}: {c.codigo} no está declarado en el registro")
        usados = {c.codigo for c in casos if c.codigo}
        self.assertEqual(usados, set(a.codigos), f"{a.id}: los códigos declarados y los que la batería provoca difieren: faltan {sorted(set(a.codigos) - usados)}")


def _crear_prueba(a: reg.Adaptador):
    def prueba(self):
        with tempfile.TemporaryDirectory() as td:
            casos = casos_de(a, Path(td))
            self._verificar_casos(a, casos)
            for c in casos:
                self._ejecutar(a, c)
    prueba.__name__ = f"test_{a.id}"
    prueba.__doc__ = f"{a.modulo}.{a.entrada}: {len(a.mutaciones)} mutaciones genéricas sobre su fixture"
    return prueba


for _a in reg.ADAPTADORES:
    if not _a.pendiente:
        setattr(BateriaDeMutacion, f"test_{_a.id}", _crear_prueba(_a))


if __name__ == "__main__":
    unittest.main()
