#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba de los totales oficiales (`official_totals`) de los contratos Infoelectoral de las generales del 23-07-2023 (M-A1-12, H-A1-06)
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: cada total de `official_totals` se compara con el FICHERO OFICIAL versionado en `datos/fuentes/congreso_2023_totales_oficiales/` (sha256 en su
  ORIGEN.json y en el propio contrato), leído aquí con lectores propios del test (posiciones de FICHEROS.doc y expresión regular del Cuadro I), no con el
  código del conversor ni con cifras recalculadas por él: (1) Cuadro I de la Resolución de la JEC (BOE-A-2023-18907): censo, votantes, votos a candidaturas,
  en blanco y nulos de cada provincia, con CERA; (2) registros de CERA de cada provincia del fichero 09 del ZIP de Interior; (3) totales provinciales y número
  de mesas del fichero 07 del mismo ZIP. Falla si falta la fuente o su sha256, si el fichero no tiene ese sha256 o si una cifra no es la del fichero.
  Mutaciones: contrato sin fuente o sin sha256, cifra tocada, mesa eliminada del contrato (el total oficial la detecta) y mesa eliminada del ZIP
  (`polling_stations: N != M` en todos los contratos de 2023).
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "motor") not in sys.path:
    sys.path.insert(0, str(ROOT / "motor"))

from herramientas import fuente_infoelectoral_mesas as fim  # noqa: E402

FUENTES = ROOT / "datos/fuentes/congreso_2023_totales_oficiales"
CONTRATOS = ROOT / "motor/configuracion/contratos_infoelectoral.yaml"
FECHA = "2023-07-23"
PREFIJO = "02202307"
# Literales de la fuente (ORIGEN.json los repite; aquí se fijan aparte para que cambiar uno exija cambiar los dos).
SHA_ZIP = "e78fc231326a03cf67bbec87b7100ea0c8c46859daa1b2a631c06daaaf1717f8"  # 02202307_MESA.zip, 4.578.794 bytes (el de cada contrato)
SHA_PDF_BOE = "f2146cfbf00d2b6eb6f8dd0dcdebc1e10298019589b2254e244e0ebc513d2f8a"  # BOE-A-2023-18907.pdf, 1.915.000 bytes
SHA_RECORTES = {
    "BOE-A-2023-18907_cuadro_I.txt": "3a3f3c028aa084e697abdfb7d9fbe196815f289089f832dd67ebd110f8da5680",
    "09022307_cera.DAT": "9b2b97eed6a6d8dfbb63635ce019a31635e39621cb78ef42b81f15d5da5b3dfb",
    "07022307_provincias.DAT": "b99e8226b2feacf06246ea10773e79bccf14c2e012a02257201cc7280c9ea2a0",
}
# Total estatal impreso en el Cuadro I (electores, votantes, válidos, candidaturas, blancos, nulos).
TOTAL_ESTATAL = (37469458, 24952447, 24688087, 24487414, 200673, 264360)
# Código INE de la provincia de cada fila del Cuadro I, en el orden del BOE (alfabético por el nombre oficial). Se contrasta con el fichero 07 de Interior,
# que lleva el código en cada fila: un orden mal puesto no igualaría ninguna fila.
ORDEN_BOE = ["02", "03", "04", "01", "33", "05", "06", "07", "08", "48", "09", "10", "11", "39", "12", "13", "14", "15", "16", "20", "17", "18",
             "19", "21", "22", "23", "24", "25", "27", "28", "29", "30", "31", "32", "34", "35", "36", "26", "37", "38", "40", "41", "42", "43",
             "44", "45", "46", "47", "49", "50", "51", "52"]
# Provincias cuya suma de mesas (expected + CERA del ZIP) NO cuadra con el total oficial (BOE = fichero 07 de Interior): sin `official_totals`
# porque `resolve` pararía la P12. Valor: votos a candidaturas, en blanco y nulos que las mesas traen DE MÁS. Decisión pendiente del propietario.
EXCLUIDAS = {"39": (0, 4, 12), "45": (175, 5, 10)}  # foto: 2026-12-18 medido con el ZIP sha e78fc231… (ficheros 09 y 07)
# Texto del `publisher` que ya llevan los dos contratos de Huesca. Los otros 95 NO lo llevan: P10 lo copia a `definitive_reference.publisher` del paquete (hoy «null»)
# y añadirlo cambiaría 95 paquetes; es decisión del propietario, así que la prueba acepta que falte pero no que diga otra cosa.
PUBLISHER = "Junta Electoral Central — Resolución de 30-08-2023 (BOE), resultados definitivos"


def sha(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def leer_boe() -> tuple[dict[str, dict], tuple[int, ...]]:
    """Cuadro I del BOE (capa de texto de la página 2 del PDF): código de provincia → cifras, y la fila «Total estatal»."""
    filas, total = [], None
    for linea in (FUENTES / "BOE-A-2023-18907_cuadro_I.txt").read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s+(\S.*?)\s{2,}((?:\d{1,3}(?:\.\d{3})*\s+){5}\d{1,3}(?:\.\d{3})*)\s*$", linea)
        if not m:
            continue
        cifras = tuple(int(x.replace(".", "")) for x in m.group(2).split())
        if m.group(1).startswith("Total estatal"):
            total = cifras
        else:
            filas.append(cifras)
    assert len(filas) == len(ORDEN_BOE) == 52, len(filas)
    return {p: dict(electores=f[0], votantes=f[1], validos=f[2], candidaturas=f[3], blancos=f[4], nulos=f[5]) for p, f in zip(ORDEN_BOE, filas)}, total


def leer_cera() -> dict[str, dict]:
    """Registro de CERA de cada provincia (fichero 09, municipio 999). Posiciones de FICHEROS.doc (1-based): provincia 12-13, municipio 14-16,
    censo de escrutinio o censo CERA 31-37, votos en blanco 66-72, nulos 73-79, a candidaturas 80-86."""
    out = {}
    for linea in (FUENTES / "09022307_cera.DAT").read_bytes().decode("latin-1").splitlines():
        assert linea[:8] == PREFIJO and linea[13:16] == "999", linea[:20]
        c = dict(censo=int(linea[30:37]), blancos=int(linea[65:72]), nulos=int(linea[72:79]), candidaturas=int(linea[79:86]))
        c["votantes"] = c["blancos"] + c["nulos"] + c["candidaturas"]
        out[linea[11:13]] = c
    return out


def leer_07() -> dict[str, dict]:
    """Totales provinciales de Interior (fichero 07; con CERA). Posiciones de FICHEROS.doc: provincia 12-13, distrito 14 (9 = total provincial),
    número de mesas 73-77, censo de escrutinio 86-93, blancos 126-133, nulos 134-141, candidaturas 142-149."""
    out = {}
    for linea in (FUENTES / "07022307_provincias.DAT").read_bytes().decode("latin-1").splitlines():
        assert linea[:8] == PREFIJO and linea[13:14] == "9", linea[:20]
        out[linea[11:13]] = dict(mesas=int(linea[72:77]), electores=int(linea[85:93]), blancos=int(linea[125:133]),
                                 nulos=int(linea[133:141]), candidaturas=int(linea[141:149]))
    return out


def _problemas_fuente(f, nombre: str, ref_sha: str, claves: tuple[str, ...]) -> list[str]:
    if not isinstance(f, dict):
        return [f"{nombre}: falta la fuente"]
    p = [f"{nombre}.{k}: falta" for k in claves if not str(f.get(k) or "").strip()]
    huella = str(f.get("sha256") or "")
    if huella and not re.fullmatch(r"[0-9a-f]{64}", huella):
        p.append(f"{nombre}.sha256: no son 64 hexadecimales")
    ruta = str(f.get("fichero") or "")
    if ruta:
        fichero = (ROOT / ruta).resolve()
        try:
            fichero.relative_to(FUENTES.resolve())
        except ValueError:
            p.append(f"{nombre}.fichero: fuera de datos/fuentes/congreso_2023_totales_oficiales/")
        else:
            if not fichero.is_file():
                p.append(f"{nombre}.fichero: no existe")
            elif huella and sha(fichero) != huella:
                p.append(f"{nombre}.sha256: no es el del fichero")
    if huella and huella != ref_sha:
        p.append(f"{nombre}.sha256: no es el de ORIGEN.json")
    return p


def problemas(contrato: dict, boe: dict, cera: dict) -> list[str]:
    """Problemas de `official_totals` de un contrato frente a los ficheros oficiales (lista vacía = todo coincide)."""
    ot = contrato.get("official_totals")
    if not isinstance(ot, dict):
        return ["falta official_totals"]
    p = []
    if "publisher" in ot and ot["publisher"] != PUBLISHER:  # los 95 contratos nuevos no lo llevan a propósito (ver PUBLISHER); Huesca sí
        p.append("publisher distinto del declarado")
    p += _problemas_fuente(ot.get("fuente"), "official_totals.fuente", SHA_RECORTES["BOE-A-2023-18907_cuadro_I.txt"], ("documento", "cuadro", "fichero", "sha256"))
    if isinstance(ot.get("fuente"), dict) and (ot["fuente"].get("documento"), ot["fuente"].get("cuadro")) != ("BOE-A-2023-18907", "I"):
        p.append("official_totals.fuente no es el Cuadro I de BOE-A-2023-18907")
    c = ot.get("cera")
    if not isinstance(c, dict):
        return p + ["falta official_totals.cera"]
    p += _problemas_fuente(c.get("fuente"), "official_totals.cera.fuente", SHA_RECORTES["09022307_cera.DAT"], ("fichero", "sha256"))
    prov = str(contrato["province"])
    b, r = boe[prov], cera[prov]
    esperado = {"census_total": b["electores"], "voters_total": b["votantes"], "candidate_votes_total": b["candidaturas"],
                "blank_votes_total": b["blancos"], "null_votes_total": b["nulos"]}
    esperado_cera = {"census": r["censo"], "voters": r["votantes"], "candidate_votes": r["candidaturas"],
                     "blank_votes": r["blancos"], "null_votes": r["nulos"]}
    for k, v in esperado.items():
        if type(ot.get(k)) is not int or ot[k] != v:
            p.append(f"official_totals.{k}: {ot.get(k)!r} != {v} (BOE)")
    for k, v in esperado_cera.items():
        if type(c.get(k)) is not int or c[k] != v:
            p.append(f"official_totals.cera.{k}: {c.get(k)!r} != {v} (fichero 09)")
    return p


def resolver(eid: str, fila: dict, tmp: Path) -> dict:
    """`resolve` de la 03 sobre un fichero de un solo contrato (leer los 100 KB de YAML por contrato costaría minutos)."""
    (tmp / "c.yaml").write_text(yaml.safe_dump({"schema": fim.SCHEMA, "contracts": {eid: fila}}, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return fim.resolve(election_id=eid, territory_id=fila["territory_id"], election_date=fila["election_date"], root_dir=tmp,
                       contract_path=Path("c.yaml"), comprobar_registro=False)


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contratos = {k: v for k, v in yaml.safe_load(CONTRATOS.read_text(encoding="utf-8"))["contracts"].items() if v["election_date"] == FECHA}
        cls.boe, cls.total = leer_boe()
        cls.cera = leer_cera()
        cls.i07 = leer_07()
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def cubiertos(self) -> dict[str, dict]:
        return {k: v for k, v in self.contratos.items() if v["province"] not in EXCLUIDAS}


class Fuentes(Base):
    def test_origen_y_recortes_con_sha256(self):
        o = json.loads((FUENTES / "ORIGEN.json").read_text(encoding="utf-8"))
        self.assertEqual((o["boe"]["identificador"], o["boe"]["sha256_pdf"], o["boe"]["bytes_pdf"]), ("BOE-A-2023-18907", SHA_PDF_BOE, 1915000))
        self.assertEqual((o["zip_interior"]["sha256"], o["zip_interior"]["bytes"]), (SHA_ZIP, 4578794))
        self.assertEqual(sorted(o["recortes"]), sorted(SHA_RECORTES))
        for nombre, huella in SHA_RECORTES.items():
            self.assertEqual(sha(FUENTES / nombre), huella, nombre)
            self.assertEqual(o["recortes"][nombre]["sha256"], huella, nombre)
            self.assertEqual(o["recortes"][nombre]["bytes"], (FUENTES / nombre).stat().st_size, nombre)

    def test_cuadro_I_del_boe_se_suma_a_si_mismo(self):
        """Control de la lectura: las 52 filas suman el «Total estatal» impreso y cada fila cuadra (válidos = candidaturas + blancos; votantes = válidos + nulos)."""
        self.assertEqual(self.total, TOTAL_ESTATAL)
        sumas = tuple(sum(f[k] for f in self.boe.values()) for k in ("electores", "votantes", "validos", "candidaturas", "blancos", "nulos"))
        self.assertEqual(sumas, TOTAL_ESTATAL)
        for prov, f in self.boe.items():
            self.assertEqual(f["validos"], f["candidaturas"] + f["blancos"], prov)
            self.assertEqual(f["votantes"], f["validos"] + f["nulos"], prov)

    def test_dos_fuentes_oficiales_distintas_dicen_lo_mismo(self):
        """El BOE (JEC) y el fichero 07 de Interior, con el código de provincia en cada fila, coinciden en las 52 provincias."""
        self.assertEqual(sorted(self.i07), sorted(ORDEN_BOE))
        for prov, f in self.boe.items():
            o = self.i07[prov]
            self.assertEqual((o["electores"], o["candidaturas"], o["blancos"], o["nulos"]), (f["electores"], f["candidaturas"], f["blancos"], f["nulos"]), prov)


class Contratos2023(Base):
    def test_cobertura_exacta(self):
        """101 contratos de las generales 2023 (52 provincias y 49 gemelos de 350 escaños): todos con `official_totals` salvo Cantabria y Toledo y sus gemelos."""
        congreso = {k: v for k, v in self.contratos.items() if k.startswith(("congreso_", "congreso350_"))}
        self.assertEqual(len(congreso), len(self.contratos))  # todos los contratos con la fecha de las generales son de Congreso
        self.assertEqual((len([k for k in congreso if k.startswith("congreso_")]), len([k for k in congreso if k.startswith("congreso350_")])), (52, 49))
        sin = sorted(k for k, v in congreso.items() if "official_totals" not in v)
        self.assertEqual(sin, ["congreso350_cantabria_2023-07-23", "congreso350_toledo_2023-07-23", "congreso_cantabria_2023-07-23", "congreso_toledo_2023-07-23"])
        self.assertEqual({v["province"] for k, v in congreso.items() if k in sin}, set(EXCLUIDAS))
        self.assertEqual(len([k for k, v in congreso.items() if "official_totals" in v]), 97)

    def test_cada_total_oficial_coincide_con_su_fuente(self):
        for eid, c in self.cubiertos().items():
            self.assertEqual(problemas(c, self.boe, self.cera), [], eid)

    def test_total_oficial_menos_cera_es_lo_esperado_de_las_mesas(self):
        """Valor independiente: `expected` (suma de mesas) = BOE − CERA del fichero 09; y `resolve` de la 03 lo acepta en los 97."""
        for eid, c in self.cubiertos().items():
            b, r, e = self.boe[c["province"]], self.cera[c["province"]], c["expected"]
            self.assertEqual((e["candidate_votes"], e["blank_votes"], e["null_votes"], e["voters"]),
                             (b["candidaturas"] - r["candidaturas"], b["blancos"] - r["blancos"], b["nulos"] - r["nulos"], b["votantes"] - r["votantes"]), eid)
            self.assertEqual(resolver(eid, c, self.dir)["official_totals"], c["official_totals"], eid)

    def test_mesas_esperadas_son_las_oficiales_del_fichero_07(self):
        """`expected.polling_stations` de los 101 contratos (también los excluidos) es el número de mesas que declara Interior para la provincia."""
        for eid, c in self.contratos.items():
            if eid.startswith(("congreso_", "congreso350_")):
                self.assertEqual(c["expected"]["polling_stations"], self.i07[c["province"]]["mesas"], eid)

    def test_gemelos_de_350_escanos_con_los_mismos_totales(self):
        for eid, c in self.contratos.items():
            if eid.startswith("congreso350_"):
                base = self.contratos["congreso_" + eid.removeprefix("congreso350_")]
                self.assertEqual((c["expected"], c.get("official_totals"), c["source_sha256"], c["province"]),
                                 (base["expected"], base.get("official_totals"), base["source_sha256"], base["province"]), eid)
                self.assertEqual(c["source_sha256"], SHA_ZIP, eid)

    def test_las_dos_provincias_excluidas_siguen_sin_cuadrar(self):
        """Cantabria y Toledo: BOE y fichero 07 coinciden, pero expected + CERA (fichero 09) trae de más lo documentado. Si cambia, se quita la exclusión."""
        for prov, (cand, blancos, nulos) in EXCLUIDAS.items():
            e, r, b = next(v for k, v in self.contratos.items() if k.startswith("congreso_") and v["province"] == prov)["expected"], self.cera[prov], self.boe[prov]
            self.assertEqual((e["candidate_votes"] + r["candidaturas"] - b["candidaturas"], e["blank_votes"] + r["blancos"] - b["blancos"],
                              e["null_votes"] + r["nulos"] - b["nulos"]), (cand, blancos, nulos), prov)
            self.assertEqual((self.i07[prov]["candidaturas"], self.i07[prov]["blancos"], self.i07[prov]["nulos"]), (b["candidaturas"], b["blancos"], b["nulos"]), prov)
        for prov in set(ORDEN_BOE) - set(EXCLUIDAS):  # control: en las otras 50 la suma de mesas + CERA es exactamente el total oficial
            e, r, b = next(v for k, v in self.contratos.items() if k.startswith("congreso_") and v["province"] == prov)["expected"], self.cera[prov], self.boe[prov]
            self.assertEqual((e["candidate_votes"] + r["candidaturas"], e["blank_votes"] + r["blancos"], e["null_votes"] + r["nulos"]),
                             (b["candidaturas"], b["blancos"], b["nulos"]), prov)


class MutacionesDelContrato(Base):
    def _muestra(self) -> tuple[str, dict]:
        eid = "congreso_albacete_2023-07-23"
        return eid, self.contratos[eid]

    def _falla(self, mutar, esperado: str):
        c = json.loads(json.dumps(self._muestra()[1]))
        mutar(c)
        p = problemas(c, self.boe, self.cera)
        self.assertTrue(any(esperado in x for x in p), (esperado, p))

    def test_control_sin_mutar(self):
        eid, c = self._muestra()
        self.assertEqual(problemas(c, self.boe, self.cera), [])

    def test_sin_fuente_o_sin_sha256_falla(self):
        self._falla(lambda c: c["official_totals"].pop("fuente"), "official_totals.fuente: falta la fuente")
        self._falla(lambda c: c["official_totals"]["fuente"].pop("sha256"), "official_totals.fuente.sha256: falta")
        self._falla(lambda c: c["official_totals"]["fuente"].update(sha256="0" * 64), "no es el del fichero")
        self._falla(lambda c: c["official_totals"]["fuente"].update(sha256="abc"), "no son 64 hexadecimales")
        self._falla(lambda c: c["official_totals"]["fuente"].update(fichero="datos/fuentes/congreso_2023_totales_oficiales/no_existe.txt"), "no existe")
        self._falla(lambda c: c["official_totals"]["fuente"].update(fichero="motor/configuracion/contratos_infoelectoral.yaml"), "fuera de datos/fuentes")
        self._falla(lambda c: c["official_totals"].pop("cera"), "falta official_totals.cera")
        self._falla(lambda c: c["official_totals"]["cera"].pop("fuente"), "official_totals.cera.fuente: falta la fuente")
        self._falla(lambda c: c["official_totals"]["cera"]["fuente"].pop("sha256"), "official_totals.cera.fuente.sha256: falta")
        self._falla(lambda c: c.pop("official_totals"), "falta official_totals")

    def test_cifra_tocada_falla(self):
        for k in ("census_total", "voters_total", "candidate_votes_total", "blank_votes_total", "null_votes_total"):
            self._falla(lambda c, k=k: c["official_totals"].update({k: c["official_totals"][k] + 1}), f"official_totals.{k}")
        for k in ("census", "voters", "candidate_votes", "blank_votes", "null_votes"):
            self._falla(lambda c, k=k: c["official_totals"]["cera"].update({k: c["official_totals"]["cera"][k] - 1}), f"official_totals.cera.{k}")
        self._falla(lambda c: c["official_totals"].update(candidate_votes_total=str(c["official_totals"]["candidate_votes_total"])), "official_totals.candidate_votes_total")

    def test_mesa_eliminada_del_contrato_la_detecta_el_total_oficial(self):
        """Un contrato regenerado desde un ZIP al que falta una mesa (con sus votos) ya no cuadra con el total oficial: `resolve` para la P12, en los 97."""
        for eid, c in self.cubiertos().items():
            m = json.loads(json.dumps(c))
            m["expected"].update(polling_stations=c["expected"]["polling_stations"] - 1, candidate_votes=c["expected"]["candidate_votes"] - 1,
                                 voters=c["expected"]["voters"] - 1)
            with self.assertRaisesRegex(ValueError, r"Totales oficiales menos CERA no cuadran con expected\.candidate_votes"):
                resolver(eid, m, self.dir)

    def test_total_oficial_tocado_lo_detecta_resolve(self):
        for eid, c in list(self.cubiertos().items())[::10]:
            m = json.loads(json.dumps(c))
            m["official_totals"]["blank_votes_total"] += 1
            with self.assertRaisesRegex(ValueError, r"no cuadran con expected\.blank_votes"):
                resolver(eid, m, self.dir)


def _zip_sintetico(c: dict, n_mesas: int, cera_real: str, destino: Path, quitar_una: bool) -> None:
    """ZIP mínimo con `n_mesas` mesas que suman exactamente los totales de `expected` y el registro de CERA real de la provincia (fichero 09)."""
    e, pref, prov = c["expected"], c["election_prefix"], str(c["province"]).zfill(2)
    ccaa = str(e["ccaa"]).zfill(2)
    secciones, partidos = int(e["sections"]), int(e["parties"])
    cand, blancos, nulos = int(e["candidate_votes"]), int(e["blank_votes"]), int(e["null_votes"])
    assert n_mesas >= secciones and cand >= partidos
    mesas = []  # (municipio, distrito, sección, letra)
    por_seccion: dict[int, int] = {}
    for k in range(n_mesas):
        s = k % secciones
        j = por_seccion.get(s, 0)
        por_seccion[s] = j + 1
        mesas.append((f"{s // 100 + 1:03d}", "01", f"{s % 100 + 1:03d} ", chr(ord("A") + j)))
    votos = [dict() for _ in range(n_mesas)]  # código de candidatura → votos
    for p in range(partidos):  # cada partido recibe un voto en una mesa; el resto, al primero repartido por igual
        votos[p % n_mesas][f"{p + 1:06d}"] = 1
    resto = cand - partidos
    for m in range(n_mesas):
        votos[m]["000001"] = votos[m].get("000001", 0) + resto // n_mesas + (resto % n_mesas if m == 0 else 0)
    r09, r10 = [], []
    for m, (mun, dis, sec, letra) in enumerate(mesas):
        total_m = sum(votos[m].values())
        bl, nu = (blancos, nulos) if m == 0 else (0, 0)
        cabeza = f"{pref}1{ccaa}{prov}{mun}{dis}{sec}{letra}"
        r09.append((cabeza + f"{1000:07d}{1000:07d}{0:07d}{0:07d}{0:07d}{0:07d}{bl:07d}{nu:07d}{total_m:07d}").ljust(100, "0") + "S")
        for codigo, v in votos[m].items():
            r10.append(f"{cabeza}{codigo}{v:07d}")
    if quitar_una:  # la última mesa desaparece de los ficheros 09 y 10 a la vez
        cab = r09.pop()[:23]
        r10 = [x for x in r10 if not x.startswith(cab)]
    r09.append(cera_real)
    r03 = [f"{pref}{p + 1:06d}{'P' + str(p + 1):<50}{'P' + str(p + 1):<150}" for p in range(partidos)]
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_STORED) as z:
        z.writestr(c["files"]["mesas"], "\r\n".join(r09).encode("iso-8859-1"))
        z.writestr(c["files"]["candidaturas_mesa"], "\r\n".join(r10).encode("iso-8859-1"))
        z.writestr(c["files"]["candidaturas"], "\r\n".join(r03).encode("iso-8859-1"))


class MesaEliminadaDelZip(Base):
    def test_polling_stations_n_distinto_de_m_en_todos_los_contratos(self):
        """Mutación «mesa eliminada» sobre un ZIP sintético con el número OFICIAL de mesas (fichero 07) de cada provincia: el control convierte y la mutación
        falla con `polling_stations: N-1 != N`. Los 101 contratos de 2023 (52 provincias y 49 gemelos)."""
        cera_lineas = {l[11:13]: l for l in (FUENTES / "09022307_cera.DAT").read_bytes().decode("latin-1").splitlines()}
        n = 0
        for eid, c in self.contratos.items():
            if not eid.startswith(("congreso_", "congreso350_")):
                continue
            oficial = self.i07[c["province"]]["mesas"]
            ct = resolver(eid, c, self.dir)
            zp = self.dir / "z.zip"
            _zip_sintetico(c, oficial, cera_lineas[c["province"]], zp, quitar_una=False)
            ct["source_sha256"] = sha(zp)
            res = fim.convert(zp, ct, self.dir / "o.csv")  # control: sin mutar, convierte
            self.assertEqual(res["polling_stations"], oficial, eid)
            _zip_sintetico(c, oficial, cera_lineas[c["province"]], zp, quitar_una=True)
            ct["source_sha256"] = sha(zp)
            with self.assertRaises(ValueError) as cm:
                fim.convert(zp, ct, self.dir / "o.csv")
            self.assertEqual(str(cm.exception), f"Infoelectoral polling_stations: {oficial - 1} != {oficial} (contrato)", eid)
            n += 1
        self.assertEqual(n, 101)


if __name__ == "__main__":
    unittest.main()
