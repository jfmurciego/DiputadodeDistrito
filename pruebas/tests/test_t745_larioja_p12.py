#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: la P12 de aut17 (La Rioja, Parlamento 2023) sale del CSV oficial por mesa del Gobierno de La Rioja, no del snapshot de EleccionesDB (T-745)
VERSIÓN: 1.0.2 · FECHA: 2026-12-06 · ESTADO: candidato
CAMBIOS: 1.0.2 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t745_larioja_p12_v1.0.1_20261207.py
CAMBIOS 1.0.1 (T-745, revisor): la lista de secciones ordinarias va fijada en el contrato y `convert` exige igualdad exacta (pruebas con sección de más, de menos y cambiada).
ANTERIOR (1.0.1): archivo/legacy/tests/test_t745_larioja_p12_v1.0.0_20261205.py
FUNCIÓN: (1) el contrato real: URL, sha256 y bytes de los dos ficheros (literales medidos por el Planificador, 05-12), reparto oficial coherente y
  «reparto − CERA = suma sin CERA de bloques_partidos_autonomicas» (otra tabla gobernada, con su sha256); (2) conversión con un CSV sintético del MISMO formato
  (ISO-8859-1, «;», CRLF, varios años, pseudo-sección del CERA) con los valores esperados puestos a mano: votos por sección y partido, CERA fuera, años
  ajenos ignorados; (3) los `run:` reales de la P12 bajo `bash -eo pipefail` con un `curl` de prueba; (4) un control negativo por cada comprobación;
  (5) siglas homologadas y encaminado (aut17 fuera de `ELECTIONS`). El CSV real no está en el repositorio (la nube no llega al portal): su sha256 lo comprueba
  el runner contra la URL; el cuadre contra el reparto oficial se hace en cada ejecución (falla cerrado).
"""
import copy
import csv
import hashlib
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motor/herramientas"))
from herramientas import adaptador_eleccionesdb as edb  # noqa: E402
from herramientas import adaptador_minsait_csv as minsait  # noqa: E402
from herramientas import fuente_infoelectoral_mesas as fuente  # noqa: E402

EID, AUT = "la_rioja_parlamento_2023", "aut17"
CABECERA = ["ANIO_ELECTORAL", "CODIGO_MUNICIPIO", "MUNICIPIO", "DISTRITO", "SECCION", "MESA", "IDENTIFICADOR_INTERANUAL",
            "SIGLAS_PARTIDO", "DENOMINACION_PARTIDO", "VOTOS", "PORC_VOTOS"]
# Literales medidos por el Planificador (05-12) sobre los ficheros reales; el sha256 lo verifica el runner contra la URL.
DETALLE = {"url": "https://ias1.larioja.org/opendata/download?r=Y2Q9NDAwfGNmPTAz", "sha256": "7aab9496af2aaefc4aafcec65509c6f4f9905dcc7645a729ad0a1cb21d9d44a7", "bytes": 2368229}
REPARTO = {"url": "https://ias1.larioja.org/opendata/download?r=Y2Q9MzkyfGNmPTAz", "sha256": "0e5f0d807fa594bb3d59a5265ef6593fa8e8df0c6757270bbd519929662cd47e", "bytes": 3840}
OFICIAL_2023 = {"PP": 76205, "PSOE": 53562, "VOX": 12773, "PODEMOS-I.U.": 8543, "PR+E": 6016, "PLRi": 4349, "Cs": 1473, "PACMA": 1065, "VINEA": 954,
                "ESCAÑOS EN BLANCO": 619}
STEP = "Recuperar y convertir ZIP oficial Infoelectoral por mesa"


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _contrato_real() -> dict:
    raiz = yaml.safe_load((ROOT / "motor/configuracion/contratos_infoelectoral.yaml").read_text(encoding="utf-8"))
    return raiz["contracts"][EID]


# ---- CSV sintético del formato real: 2023 con 3 mesas ordinarias y la pseudo-sección del CERA (municipio 200); 2019 de distracción ----
ORD = [  # (municipio, distrito, sección, mesa, {partido: votos})
    (1, 1, 1, "U", {"PP": 120, "PSOE": 80, "VOX": 20, "ESCAÑOS EN BLANCO": 5}),
    (89, 2, 3, "A", {"PP": 300, "PSOE": 250, "VOX": 70, "ESCAÑOS EN BLANCO": 9}),
    (89, 2, 3, "B", {"PP": 310, "PSOE": 240, "VOX": 60, "ESCAÑOS EN BLANCO": 11}),
    (89, 2, 40, "A", {"PP": 10, "PSOE": 7, "VOX": 3, "ESCAÑOS EN BLANCO": 1}),  # sección ausente del seccionado: va a la 003 (equivalencias_seccion)
]
REMAP = {"2608902040": "2608902003"}
TABLA_SINTETICA = "seccion_zip,seccion_m06,tipo,peso_area,frac_m06\n2608902040,2608902003,reparto,1.000000,0.500000\n"
CERA = (200, 1, 1, "U", {"PP": 7, "PSOE": 5, "VOX": 2, "ESCAÑOS EN BLANCO": 1})


def _csv(ord_=ORD, cera=CERA, extra_cabecera=None, tras=None) -> bytes:
    out = io.StringIO(newline="")
    w = csv.writer(out, delimiter=";", lineterminator="\r\n")
    w.writerow(extra_cabecera or CABECERA)
    for anio, filas in (("2019", [(1, 1, 1, "U", {"PP": 999, "PSOE": 999})]), ("2023", list(ord_) + [cera])):
        for mun, dis, sec, mesa, votos in filas:
            for p, v in votos.items():
                w.writerow([anio, mun, "Residentes Ausentes" if mun == 200 else f"MUNICIPIO {mun}", f"{dis:02d}", f"{sec:03d}", mesa, f"{p}-id", p,
                            f"DENOMINACIÓN {p}", v, "1.0"])
    if tras:
        tras(w)
    return out.getvalue().encode("iso-8859-1")


def _suma(filas) -> dict:
    t: dict[str, int] = {}
    for _m, _d, _s, _me, votos in filas:
        for p, v in votos.items():
            t[p] = t.get(p, 0) + v
    return t


def _contrato_sintetico(datos: bytes, ord_=ORD, cera=CERA) -> dict:
    """El contrato real con las cifras del CSV sintético; los totales oficiales del test son los sumados a mano arriba."""
    c = copy.deepcopy(_contrato_real())
    ordinarias, cera_p = _suma(ord_), _suma([cera])
    oficial = {p: ordinarias.get(p, 0) + cera_p.get(p, 0) for p in set(ordinarias) | set(cera_p)}
    c["source_sha256"], c["source_bytes"] = _sha(datos), len(datos)
    cus = sorted({"26%03d%02d%03d" % (m, d, sec) for m, d, sec, _me, _v in ord_})
    c["secciones_ordinarias"] = {"n": len(cus), "sha256": _sha("".join(x + "\n" for x in cus).encode())}
    c["equivalencias_seccion"] = {"tabla": {"ruta": "configuracion/equivalencia_secciones_congreso_2023.csv", "sha256": _sha(TABLA_SINTETICA.encode())},
                                  "secciones": dict(REMAP)}
    c["expected"] = {"ccaa": "17", "sections": len({(m, d, s) for m, d, s, _me, _v in ord_ if (m, d, s) != (89, 2, 40)}), "polling_stations": len(ord_),
                     "parties": len(ordinarias), "candidate_votes": sum(ordinarias.values())}
    c["official_totals"]["partidos"] = oficial
    c["official_totals"]["candidate_votes_total"] = sum(oficial.values())
    c["official_totals"]["cera"] = {"municipio": str(cera[0]), "nombre": "Residentes Ausentes", "origen": "fichero", "candidate_votes": sum(cera_p.values()), "partidos": cera_p}
    c["election_id"] = EID
    return c


class ContratoReal(unittest.TestCase):
    def test_ficheros_con_sus_huellas(self):
        c = _contrato_real()
        self.assertEqual((c["source_url"], c["source_sha256"], c["source_bytes"]), (DETALLE["url"], DETALLE["sha256"], DETALLE["bytes"]))
        o = c["official_totals"]
        self.assertEqual((o["url"], o["sha256"], o["bytes"]), (REPARTO["url"], REPARTO["sha256"], REPARTO["bytes"]))
        self.assertEqual((c["territory_id"], c["election_date"], c["anio_electoral"], c["province"]), (AUT, "2023-05-28", 2023, "26"))

    def test_resolve_y_cifras(self):
        r = fuente.resolve(election_id=EID, territory_id=AUT, election_date="2023-05-28", root_dir=ROOT)
        self.assertEqual(r["official_totals"]["partidos"], OFICIAL_2023)
        self.assertEqual(r["official_totals"]["candidate_votes_total"], 165559)  # 5170 filas, 517 mesas, 345 secciones medidas por el Planificador
        self.assertEqual(r["expected"], {"ccaa": "17", "sections": 343, "polling_stations": 516, "parties": 10, "candidate_votes": 164561})

    def test_reparto_menos_cera_es_la_tabla_sin_cera_de_bloques(self):
        """Fuente independiente: bloques_partidos_autonomicas (suma por sección sin CERA, con su sha256) = reparto oficial − CERA, partido a partido."""
        c = _contrato_real()["official_totals"]
        with (ROOT / "motor/configuracion/bloques_partidos_autonomicas_2026-11-25.csv").open(encoding="utf-8", newline="") as fh:
            bloques = {r[2]: int(r[6]) for r in csv.reader(fh) if r and r[0] == AUT and r[1] == "2023-05"}
        self.assertEqual(bloques, {p: v - c["cera"]["partidos"][p] for p, v in c["partidos"].items()})
        self.assertEqual(sum(bloques.values()), 164561)
        self.assertEqual(c["cera"]["candidate_votes"], 998)  # la mayor mesa del fichero (200|01|001|U), segun el Planificador
        self.assertLessEqual(998 / 165559, 0.02)

    def test_lista_de_secciones_ordinarias_fijada(self):
        lista = _contrato_real()["secciones_ordinarias"]
        datos = (ROOT / lista["lista"]).read_bytes()
        cus = datos.decode("utf-8").split()
        self.assertEqual((lista["n"], len(cus), len(set(cus))), (344, 344, 344))
        self.assertEqual(_sha(datos), lista["sha256"])
        self.assertTrue(lista["sha256"].startswith("f46beb17"))  # huella de la lista dada por el Planificador (05-12) al leer el CSV real
        self.assertEqual(cus, sorted(cus))
        self.assertTrue(all(len(c) == 10 and c.isdigit() and c.startswith("26") for c in cus))
        self.assertIn("2608904040", cus)  # la ajena al seccionado, llevada a la 2608904034 por la tabla gobernada
        self.assertNotIn("2608904016", cus)  # no existe en el CSV (hueco real entre la 015 y la 017)
        self.assertFalse(any(c.startswith("26200") for c in cus))  # el CERA no está entre las ordinarias

    def test_siglas_homologadas(self):
        with (ROOT / "motor/configuracion/alias_partidos_autonomicas.csv").open(encoding="utf-8", newline="") as fh:
            tabla = {(r["comunidad"], r["eleccion"], r["id_fuente"]) for r in csv.DictReader(fh)}
        for p in OFICIAL_2023:
            self.assertIn((AUT, "202305", p), tabla, p)

    def test_encaminado(self):
        self.assertNotIn(EID, edb.ELECTIONS)
        self.assertIn(EID, edb.ELECTIONS_SNAPSHOT)
        self.assertIn(EID, edb.SERVIDAS_POR_FUENTE_OFICIAL)
        self.assertEqual(len(edb.ELECTIONS_SNAPSHOT), 12)  # el snapshot (y su sha256) sigue con las 12


class Conversion(unittest.TestCase):
    def _convertir(self, datos: bytes, contrato: dict | None = None):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "larioja.csv").write_bytes(datos)
            c = contrato or _contrato_sintetico(datos)
            return fuente.convert(tmp / "larioja.csv", c, tmp / "mesas.csv"), (tmp / "mesas.csv").read_text(encoding="utf-8")

    def test_votos_por_seccion_y_partido_sin_cera_ni_otros_anios(self):
        datos = _csv()
        resumen, texto = self._convertir(datos)
        self.assertEqual((resumen["polling_stations"], resumen["sections"], resumen["parties"], resumen["candidate_votes"]), (4, 2, 4, 1496))
        self.assertEqual(resumen["cera_excluded"], {"records": 4, "candidate_votes": 15, "municipio": 200})
        filas = list(csv.DictReader(io.StringIO(texto)))
        por_seccion: dict[tuple[str, str], int] = {}
        for f in filas:
            self.assertEqual((f["codigo_ccaa"], f["codigo_provincia"]), ("17", "26"))
            k = (f["codigo_municipio"] + f["codigo_distrito"] + f["codigo_seccion"], f["partido"])
            por_seccion[k] = por_seccion.get(k, 0) + int(f["votos"])
        self.assertEqual(por_seccion[("001" + "01" + "001", "PP")], 120)
        self.assertEqual(por_seccion[("089" + "02" + "003", "PP")], 620)  # mesas A y B de la 003 más la 040 llevada a ella (10)
        self.assertEqual(por_seccion[("089" + "02" + "003", "ESCAÑOS EN BLANCO")], 21)  # la «Ñ» ISO-8859-1 sale bien
        self.assertEqual(resumen["secciones_llevadas"], {"2608902040": {"a": "2608902003", "votos": 21}})
        self.assertIn("A~040", {f["codigo_mesa"] for f in filas})  # la mesa conserva su origen: no choca con la A de la 003
        self.assertFalse(any(k[0].startswith("200") for k in por_seccion))  # el CERA no es una sección
        self.assertNotIn(999, [int(f["votos"]) for f in filas])  # 2019 ignorado

    def test_el_paquete_de_la_p12_con_el_adaptador_comun(self):
        datos = _csv()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "larioja.csv").write_bytes(datos)
            c = _contrato_sintetico(datos)
            resumen = fuente.convert(tmp / "larioja.csv", c, tmp / "mesas.csv")
            minsait.build(tmp / "mesas.csv", tmp / "paquete", territory_id=AUT, election_id=EID, election_date="2023-05-28", edition="2025",
                          expected_sha256=resumen["csv_sha256"], expected_ccaa="17", expected_provinces=1, expected_sections=c["expected"]["sections"],
                          expected_polling_stations=c["expected"]["polling_stations"], expected_candidate_votes=c["expected"]["candidate_votes"],
                          source_url=c["source_url"], publisher=c["publisher"], source_status="DEFINITIVE",
                          definitive_reference_publisher=c["official_totals"]["publisher"], definitive_reference_url=c["source_url"],
                          definitive_candidate_votes=c["expected"]["candidate_votes"], expected_delta_definitive_minus_provisional=0,
                          production_eligible=True, source_class="official", adapter_label="infoelectoral_mesas/1.0")
            with (tmp / "paquete/data/resultados_electorales_normalizados.csv").open(encoding="utf-8") as fh:
                filas = {(f["CUSEC_KEY"], f["party"]): int(f["votes"]) for f in csv.DictReader(fh, delimiter=";")}
            self.assertEqual(filas[("2600101001", "PP")], 120)
            self.assertEqual(filas[("2608902003", "VOX")], 133)
            self.assertEqual(len({k[0] for k in filas}), 2)
            self.assertEqual(json.loads((tmp / "paquete/manifest.json").read_text(encoding="utf-8"))["decision"], "ACQUIRE")

    def test_sha256_distinto(self):
        datos = _csv()
        c = _contrato_sintetico(datos)
        c["source_sha256"] = "0" * 64
        with self.assertRaises(ValueError) as cm:
            self._convertir(datos, c)
        self.assertIn("SHA-256", str(cm.exception))

    def _falla(self, datos: bytes, texto: str, contrato: dict | None = None):
        with self.assertRaises(ValueError) as cm:
            self._convertir(datos, contrato)
        self.assertIn(texto, str(cm.exception))

    def test_una_mesa_que_no_suma_el_reparto_oficial(self):
        ok = _csv()
        c = _contrato_sintetico(ok)  # el contrato dice una cosa …
        mal = _csv(ord_=[ORD[0], ORD[1], (89, 2, 3, "B", {"PP": 311, "PSOE": 240, "VOX": 60, "ESCAÑOS EN BLANCO": 11}), ORD[3]])  # … y el fichero otra
        c["source_sha256"] = _sha(mal)
        self._falla(mal, "no suman el reparto oficial", c)

    def test_cera_distinto_del_declarado(self):
        ok = _csv()
        c = _contrato_sintetico(ok)
        mal = _csv(cera=(200, 1, 1, "U", {"PP": 8, "PSOE": 5, "VOX": 2, "ESCAÑOS EN BLANCO": 1}))
        c["source_sha256"] = _sha(mal)
        self._falla(mal, "no es el declarado", c)

    def test_el_codigo_del_cera_con_otro_nombre_no_es_cera(self):
        datos = _csv().replace(b"Residentes Ausentes", b"Otro Municipio")
        c = _contrato_sintetico(datos)
        self._falla(datos, "no se llama", c)

    def test_una_fila_ordinaria_con_el_nombre_del_cera(self):
        datos = _csv(tras=lambda w: w.writerow(["2023", 7, "Residentes Ausentes", "01", "001", "U", "PP-id", "PP", "DENOMINACIÓN PP", 1, "1.0"]))
        self._falla(datos, "lleva el nombre del CERA")

    def test_seccion_cambiada_con_los_mismos_totales_falla_cerrado(self):
        """El caso del revisor: otra sección, mismos votos, mismas mesas, mismo número de secciones."""
        ok = _csv()
        c = _contrato_sintetico(ok)
        cambiada = [(1, 1, 2, "U", ORD[0][4])] + list(ORD[1:])  # la 001/01/001 pasa a la 001/01/002
        mal = _csv(ord_=cambiada)
        c["source_sha256"] = _sha(mal)
        self._falla(mal, "no son las fijadas", c)

    def test_seccion_de_mas(self):
        ok = _csv()
        c = _contrato_sintetico(ok)
        mal = _csv(tras=lambda w: w.writerow(["2023", 9, "MUNICIPIO 9", "01", "001", "U", "PP-id", "PP", "DENOMINACIÓN PP", 0, "0"]))
        c["source_sha256"] = _sha(mal)
        self._falla(mal, "no son las fijadas", c)

    def test_seccion_de_menos(self):
        ok = _csv()
        c = _contrato_sintetico(ok)
        cus = sorted({"26%03d%02d%03d" % (m, d, sec) for m, d, sec, _me, _v in ORD} | {"2600900101"})
        c["secciones_ordinarias"] = {"n": len(cus), "sha256": _sha("".join(x + "\n" for x in cus).encode())}  # el contrato espera una más que el CSV
        self._falla(ok, "no son las fijadas", c)

    def test_cabecera_inesperada(self):
        self._falla(_csv(extra_cabecera=CABECERA[:-1] + ["OTRA"]), "Cabecera")

    def test_candidatura_repetida_en_una_mesa(self):
        datos = _csv(tras=lambda w: w.writerow(["2023", 1, "MUNICIPIO 1", "01", "001", "U", "PP-id", "PP", "DENOMINACIÓN PP", 1, "1.0"]))
        self._falla(datos, "repetida")

    def test_seccion_ordinaria_con_cero_o_no_numerica(self):
        for sec in ("000", "A1"):
            datos = _csv(tras=lambda w, s=sec: w.writerow(["2023", 5, "MUNICIPIO 5", "01", s, "U", "PP-id", "PP", "DENOMINACIÓN PP", 1, "1.0"]))
            self._falla(datos, "no numérico o cero")

    def test_votos_negativos(self):
        datos = _csv(tras=lambda w: w.writerow(["2023", 6, "MUNICIPIO 6", "01", "001", "U", "PP-id", "PP", "DENOMINACIÓN PP", -1, "1.0"]))
        self._falla(datos, "negativos")

    def test_contrato_con_secciones_distintas(self):
        datos = _csv()
        c = _contrato_sintetico(datos)
        c["expected"]["sections"] += 1
        self._falla(datos, "sections", c)


class ContratoInvalido(unittest.TestCase):
    """`resolve` para (CONTRATO_CSV_INVALIDO) si el contrato no cuadra consigo mismo."""

    def _resolver(self, cambio):
        cfg = yaml.safe_load((ROOT / "motor/configuracion/contratos_infoelectoral.yaml").read_text(encoding="utf-8"))
        cfg["contracts"] = {EID: copy.deepcopy(cfg["contracts"][EID])}
        cambio(cfg["contracts"][EID])
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "motor/configuracion").mkdir(parents=True)
            (tmp / "motor/configuracion/contratos_infoelectoral.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
            (tmp / "motor/configuracion/registro_electoral.yaml").write_text(f"territories:\n  {AUT}: {{election_id: {EID}}}\n", encoding="utf-8")
            shutil.copy(ROOT / "motor/configuracion/equivalencia_secciones_congreso_2023.csv", tmp / "motor/configuracion/equivalencia_secciones_congreso_2023.csv")
            (tmp / "datos/fuentes/larioja_parlamento_2023").mkdir(parents=True)
            shutil.copy(ROOT / "datos/fuentes/larioja_parlamento_2023/cusec_ordinarios_2023.txt", tmp / "datos/fuentes/larioja_parlamento_2023/cusec_ordinarios_2023.txt")
            return fuente.resolve(election_id=EID, territory_id=AUT, election_date="2023-05-28", root_dir=tmp)

    def test_control_positivo(self):
        self.assertEqual(self._resolver(lambda c: None)["territory_id"], AUT)

    def _falla(self, cambio, texto):
        with self.assertRaises(ValueError) as cm:
            self._resolver(cambio)
        self.assertIn("CONTRATO_CSV_INVALIDO", str(cm.exception))
        self.assertIn(texto, str(cm.exception))

    def test_reparto_que_no_suma_el_total(self):
        self._falla(lambda c: c["official_totals"].update(candidate_votes_total=165560), "no suman candidate_votes_total")

    def test_cera_que_no_suma(self):
        self._falla(lambda c: c["official_totals"]["cera"].update(candidate_votes=999), "no suman cera.candidate_votes")

    def test_oficial_menos_cera_distinto_de_lo_esperado(self):
        self._falla(lambda c: c["expected"].update(candidate_votes=164562), "no cuadra con expected.candidate_votes")

    def test_cera_negativo(self):
        def neg(c):
            c["official_totals"]["cera"]["partidos"]["PP"] = -1
            c["official_totals"]["cera"]["candidate_votes"] = 998 - 353
            c["expected"]["candidate_votes"] = 165559 - (998 - 353)
        self._falla(neg, "negativo")

    def test_cera_por_encima_del_2_por_ciento(self):
        def alto(c):
            c["official_totals"]["cera"]["partidos"] = {**c["official_totals"]["cera"]["partidos"], "PP": 352 + 2400}
            c["official_totals"]["cera"]["candidate_votes"] = 998 + 2400
            c["expected"]["candidate_votes"] = 165559 - 998 - 2400
        self._falla(alto, "2%")

    def test_sin_cera_declarado(self):
        self._falla(lambda c: c["official_totals"].pop("cera"), "falta official_totals.partidos o cera.municipio")

    def test_cera_sin_nombre(self):
        self._falla(lambda c: c["official_totals"]["cera"].pop("nombre"), "cera.nombre")

    def test_sin_lista_de_secciones(self):
        self._falla(lambda c: c.pop("secciones_ordinarias"), "falta secciones_ordinarias")

    def test_lista_guardada_que_no_es_la_fijada(self):
        self._falla(lambda c: c["secciones_ordinarias"].update(sha256="0" * 64), "no es la fijada")

    def test_formato_desconocido(self):
        with self.assertRaises(ValueError) as cm:
            self._resolver(lambda c: c.update(formato="otro"))
        self.assertIn("desconocido", str(cm.exception))


class EquivalenciaDeSeccion(unittest.TestCase):
    """La sección del CSV que no está en el seccionado va a su contenedora solo con un par de la tabla gobernada (sha256 fijado, peso de área 1,0)."""

    TABLA = "motor/configuracion/equivalencia_secciones_congreso_2023.csv"

    def test_el_par_real_esta_en_la_tabla_gobernada(self):
        eq = _contrato_real()["equivalencias_seccion"]
        self.assertEqual(eq["secciones"], {"2608904040": "2608904034"})
        lineas = (ROOT / self.TABLA).read_text(encoding="utf-8").splitlines()
        self.assertIn("2608904040,2608904034,reparto,1.000000,0.456058", lineas)  # literal de la tabla (T-85/T-103), no recalculado
        self.assertEqual(eq["tabla"]["sha256"], _sha((ROOT / self.TABLA).read_bytes()))

    def _resolver(self, cambio_tabla=None, cambio_contrato=None):
        cfg = yaml.safe_load((ROOT / "motor/configuracion/contratos_infoelectoral.yaml").read_text(encoding="utf-8"))
        cfg["contracts"] = {EID: copy.deepcopy(cfg["contracts"][EID])}
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "motor/configuracion").mkdir(parents=True)
            tabla = (ROOT / self.TABLA).read_text(encoding="utf-8")
            if cambio_tabla:
                tabla = cambio_tabla(tabla)
            (tmp / self.TABLA).write_text(tabla, encoding="utf-8")
            (tmp / "datos/fuentes/larioja_parlamento_2023").mkdir(parents=True)
            shutil.copy(ROOT / "datos/fuentes/larioja_parlamento_2023/cusec_ordinarios_2023.txt", tmp / "datos/fuentes/larioja_parlamento_2023/cusec_ordinarios_2023.txt")
            if cambio_contrato:
                cambio_contrato(cfg["contracts"][EID])
            (tmp / "motor/configuracion/contratos_infoelectoral.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
            (tmp / "motor/configuracion/registro_electoral.yaml").write_text(f"territories:\n  {AUT}: {{election_id: {EID}}}\n", encoding="utf-8")
            return fuente.resolve(election_id=EID, territory_id=AUT, election_date="2023-05-28", root_dir=tmp)

    def _falla(self, texto, **kw):
        with self.assertRaises(ValueError) as cm:
            self._resolver(**kw)
        self.assertIn("CONTRATO_CSV_INVALIDO", str(cm.exception))
        self.assertIn(texto, str(cm.exception))

    def test_control_positivo(self):
        self.assertEqual(self._resolver()["territory_id"], AUT)

    def test_tabla_con_otro_sha256(self):
        self._falla("sha256", cambio_tabla=lambda t: t + "9999999999,9999999999,1:1,1.000000,1.000000\n")

    def test_par_ausente_de_la_tabla(self):
        self._falla("no está en la tabla", cambio_contrato=lambda c: c["equivalencias_seccion"].update(secciones={"2608904040": "2608904001"}))

    def test_seccion_no_contenida_entera(self):
        def parcial(c):
            t = c["equivalencias_seccion"]["tabla"]
            c["equivalencias_seccion"]["secciones"] = {"4509901003": "4509901001"}  # fila real con peso_area 0,494896
            c["equivalencias_seccion"]["tabla"] = t
        self._falla("no es una sección contenida entera", cambio_contrato=parcial)

    def test_sin_secciones(self):
        self._falla("sin secciones", cambio_contrato=lambda c: c["equivalencias_seccion"].update(secciones={}))


class PasoRealDeLaP12(unittest.TestCase):
    """El `run:` real «Recuperar y convertir…» de P12 bajo `bash -eo pipefail`, con un `curl` de prueba que sirve el CSV sintético."""

    def _paso(self) -> str:
        doc = yaml.safe_load((ROOT / ".github/workflows/p10-fuentes.yml").read_text(encoding="utf-8"))
        return next(p["run"] for p in doc["jobs"]["p12_electorales"]["steps"] if p.get("name") == STEP)

    def _ejecutar(self, datos: bytes, contrato: dict):
        with tempfile.TemporaryDirectory() as tmp:
            raiz, bin_ = Path(tmp) / "raiz", Path(tmp) / "bin"
            raiz.mkdir()
            bin_.mkdir()
            (raiz / "motor/configuracion").mkdir(parents=True)
            for d in ("herramientas", "orchestracion"):
                os.symlink(ROOT / "motor" / d, raiz / "motor" / d)
            cfg = {"schema": "ddd-infoelectoral-contracts/1.0", "contracts": {EID: {k: v for k, v in contrato.items() if k != "election_id"}}}
            (raiz / "motor/configuracion/contratos_infoelectoral.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
            (raiz / "motor/configuracion/registro_electoral.yaml").write_text(f"territories:\n  {AUT}: {{election_id: {EID}}}\n", encoding="utf-8")
            (raiz / "motor/configuracion/equivalencia_secciones_congreso_2023.csv").write_text(TABLA_SINTETICA, encoding="utf-8")
            (Path(tmp) / "servido.csv").write_bytes(datos)
            curl = bin_ / "curl"
            curl.write_text('#!/bin/bash\nwhile [ $# -gt 0 ]; do case "$1" in -o) o="$2"; shift;; esac; shift; done\ncp "%s" "$o"\n' % (Path(tmp) / "servido.csv"))
            curl.chmod(curl.stat().st_mode | stat.S_IEXEC)
            env = {**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "PYTHONPATH": os.pathsep.join([str(ROOT / "motor"), str(ROOT)]), "ELECTION_ID": EID, "TERRITORY_ID": AUT,
                   "ELECTION_DATE": "2023-05-28", "GITHUB_REPOSITORY": "o/r"}
            for k in ("R2_BUCKET", "R2_ACCOUNT_ID", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
                env.pop(k, None)
            # el paso empieza con `test -s .ddd-infoelectoral-contract.json`: lo deja la fase de resolver (comando real)
            previo = subprocess.run([sys.executable, "motor/herramientas/fuente_infoelectoral_mesas.py", "resolve", "--root-dir", ".", "--election-id", EID,
                                     "--territory-id", AUT, "--election-date", "2023-05-28", "--output", ".ddd-infoelectoral-contract.json"],
                                    cwd=raiz, env=env, capture_output=True, text=True)
            self.assertEqual(previo.returncode, 0, previo.stdout + previo.stderr)
            r = subprocess.run(["bash", "-eo", "pipefail", "-c", self._paso()], cwd=raiz, env=env, capture_output=True, text=True)
            conv = raiz / ".ddd-infoelectoral-conversion.json"
            return r, (json.loads(conv.read_text(encoding="utf-8")) if conv.is_file() else None)

    def test_el_paso_real_convierte_con_exit_0(self):
        datos = _csv()
        r, conv = self._ejecutar(datos, _contrato_sintetico(datos))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((conv["sections"], conv["polling_stations"]), (2, 4))
        self.assertEqual(conv["cera_excluded"]["candidate_votes"], 15)

    def test_el_paso_real_con_otro_sha256_sale_con_53(self):
        datos = _csv()
        c = _contrato_sintetico(datos)
        c["source_sha256"] = "1" * 64
        r, _ = self._ejecutar(datos, c)
        self.assertEqual(r.returncode, 53, r.stdout + r.stderr)

    def test_el_paso_real_con_un_reparto_distinto_falla_cerrado(self):
        datos = _csv()
        c = _contrato_sintetico(datos)
        c["official_totals"]["partidos"]["PP"] += 1
        c["official_totals"]["candidate_votes_total"] += 1
        c["expected"]["candidate_votes"] += 1
        r, _ = self._ejecutar(datos, c)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no suman el reparto oficial", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
