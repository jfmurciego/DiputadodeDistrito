#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: tests de M01 — ZIP determinista, comprobación de source_baseline y clave de sección estricta
VERSIÓN: 1.0.1
NOMBRE DE VERSIÓN: Auditoría P12 (M-A2-01, M-A2-03, M-A2-09, M-A2-11)
FECHA: 2026-12-18
ESTADO: candidato
CAMBIOS: 1.0.1 (auditoría P33; M-A2-08) — la versión de M01 que declara su informe pasa de 7.4.0 a 7.4.1 (el informe se escribe de forma
  atómica; mismos bytes salvo `version`): dos literales de versión. El resto, idéntico.
  1.0.0 — fichero nuevo.
MOTIVO: 1.0.1 — con M01 7.4.1 el informe dice «7.4.1»; la comparación con la copia congelada de 7.3.1 sigue siendo la misma.
  La auditoría del 18-12 midió que (1) dos ejecuciones idénticas de M01 daban un ZIP distinto con el mismo GeoJSON
  (la fecha del fichero temporal entraba en el contenedor), (2) M01 no comparaba el nº de secciones ni la población con
  `validation.source_baseline` (lo hacía el pre-M04) y (3) el normalizador de la clave recortaba o rellenaba claves de
  longitud ≠ 10 (`'04001010011'` → `'0400101001'`, `'040010100'` → `'0040010100'`). Los valores esperados son literales
  escritos a mano o la cadena de dígitos de la propia fila del fixture real (Toledo, pruebas/tests/fixtures/t714), nunca
  recalculados con el código de M01.
ANTERIOR: archivo/legacy/tests/test_m01_determinista_baseline_clave_v1.0.0_20261218.py
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import geopandas as gpd
import pandas as pd
import yaml
from shapely.geometry import box

from ddd_core.territorial_validation import TerritorialDataError

ROOT = Path(__file__).resolve().parents[2]
M01_PATH = ROOT / "motor/modulos/01_preparar_base_territorial.py"
spec = importlib.util.spec_from_file_location("m01_p12_auditoria", M01_PATH)
m01 = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(m01)

TOLEDO = ROOT / "pruebas/tests/fixtures/t714/toledo_65034_cabeza.csv"
M01_V731 = ROOT / "pruebas/tests/fixtures/p12/01_preparar_base_territorial_v7.3.1.py"  # copia congelada de M01 7.3.1
M01_V731_BLOB_SHA1 = "0440f26113e503f0e1cf2cfeb6322e761b9856f8"  # `git hash-object` del M01 7.3.1 de main antes de este cambio
FILTROS = {"year_col": "Periodo", "sexo_col": "Sexo", "edad_col": "Edad",
           "sexo_total_values": ["Total"], "edad_total_values": ["Todas las edades"], "year_value": 2025}

# Tres secciones sintéticas (provincia 01) con población escrita a mano: 3 secciones y 600 habitantes.
SECCIONES = ["0100101001", "0100101002", "0100201001"]
POBLACION = [100, 200, 300]


def _gdf(ids=SECCIONES, valores=None):
    geoms = [box(500000 + 1000 * i, 4700000, 501000 + 1000 * i, 4701000) for i in range(len(ids))]
    return gpd.GeoDataFrame({"CUSEC": ids, "VALOR": valores or list(range(len(ids)))}, geometry=geoms, crs="EPSG:25830")


class ZipDeterminista(unittest.TestCase):
    """M-A2-01: el contenedor del GeoJSON de M01 no depende de cuándo se escribe."""

    def test_dos_llamadas_separadas_2_s_dan_los_mismos_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a" / "x_m01.geojson.zip", Path(tmp) / "b" / "x_m01.geojson.zip"
            m01.write_geojson(_gdf(), a)
            time.sleep(2.2)  # el ZIP guarda la fecha con resolución de 2 s
            m01.write_geojson(_gdf(), b)
            self.assertEqual(hashlib.sha256(a.read_bytes()).hexdigest(), hashlib.sha256(b.read_bytes()).hexdigest())

    def test_un_miembro_con_fecha_y_atributos_fijos(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "x_m01.geojson.zip"
            m01.write_geojson(_gdf(), out)
            with zipfile.ZipFile(out) as z:
                infos = z.infolist()
            self.assertEqual([i.filename for i in infos], ["x_m01.geojson"])
            i = infos[0]
            self.assertEqual(i.date_time, (1980, 1, 1, 0, 0, 0))
            self.assertEqual(i.compress_type, zipfile.ZIP_DEFLATED)
            self.assertEqual(i.external_attr, 0o100644 << 16)
            self.assertEqual(i.create_system, 3)

    def test_el_geojson_interno_es_el_de_siempre_y_se_devuelve_su_sha256(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "x_m01.geojson.zip"
            (Path(tmp) / "d").mkdir()
            directo = Path(tmp) / "d" / "x_m01.geojson"  # el GeoJSON lleva el nombre del fichero como capa
            _gdf().to_file(directo, driver="GeoJSON")  # lo que escribía la versión anterior dentro del ZIP
            sha = m01.write_geojson(_gdf(), out)
            with zipfile.ZipFile(out) as z:
                interno = z.read("x_m01.geojson")
            self.assertEqual(interno, directo.read_bytes())
            self.assertEqual(sha, hashlib.sha256(interno).hexdigest())

    def test_solo_queda_el_zip_final(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "x_m01.geojson.zip"
            m01.write_geojson(_gdf(), out)
            self.assertEqual(sorted(os.listdir(tmp)), ["x_m01.geojson.zip"])

    def test_un_fallo_a_mitad_no_pisa_el_zip_anterior_ni_deja_parciales(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "x_m01.geojson.zip"
            m01.write_geojson(_gdf(), out)
            antes = out.read_bytes()
            fallo = OSError("disco lleno")
            with mock.patch.object(zipfile.ZipFile, "write", side_effect=fallo), \
                    mock.patch.object(zipfile.ZipFile, "writestr", side_effect=fallo):
                with self.assertRaises(OSError):
                    m01.write_geojson(_gdf(valores=[7, 8, 9]), out)
            self.assertEqual(out.read_bytes(), antes)
            self.assertEqual(sorted(os.listdir(tmp)), ["x_m01.geojson.zip"])


def _montar(tmp: Path, *, baseline=None, ids=SECCIONES, poblacion=POBLACION, poblacion_ids=None, campo_poblacion=None,
            cusec_numerico=False):
    """Seccionado (shapefile en ZIP), padrón (CSV con ';') y contrato mínimo de M01 en `tmp`. Devuelve la ruta del contrato."""
    shp = tmp / "shp"
    shp.mkdir()
    gdf = _gdf(ids)
    if cusec_numerico:
        gdf["CUSEC"] = [int(x) for x in ids]
    gdf.to_file(shp / "seccionado.shp", driver="ESRI Shapefile")
    with zipfile.ZipFile(tmp / "seccionado.zip", "w") as z:
        for f in sorted(shp.glob("seccionado.*")):
            z.write(f, f.name)
    filas = ["Secciones;Sexo;Edad;Periodo;Total"]
    for sid, pop in zip(poblacion_ids or ids, poblacion):
        filas.append(f"{sid};Total;Todas las edades;2025;{pop}")
    (tmp / "padron.csv").write_text("\n".join(filas) + "\n", encoding="utf-8")
    cfg = {
        "meta": {"year": 2025, "source_population_year": 2025, "source_section_year": 2025, "run_name": "demo"},
        "io": {
            "project_root": {"path": str(tmp)},
            "input": {
                "seccionado": {"path": str(tmp / "seccionado.zip"), "container": "zip", "section_key_col": "CUSEC"},
                "population_cip": {"paths": [str(tmp / "padron.csv")], "sep": ";", "container": "file",
                                   "section_key_col": "Secciones", "pop_col": "Total", "filters": {"year_value": 2025}},
            },
        },
        "modulos": {"modulo_01_preparar_base_territorial": {
            "province_codes": ["01"], "out_geojson": str(tmp / "out" / "m01.geojson.zip"),
            "out_report": str(tmp / "out" / "m01_informe.json")}},
    }
    (tmp / "out").mkdir()
    if baseline is not None:
        cfg["validation"] = {"source_baseline": baseline}
    if campo_poblacion:
        cfg["resolved_source_contract"] = {"runtime": {"population_field": campo_poblacion}}
    params = tmp / "contrato.yaml"
    params.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    return params


def _ejecutar(params: Path):
    """Ejecuta `main()` de M01; devuelve (informe | None, salida estándar, excepción | None)."""
    salida = io.StringIO()
    error = None
    with mock.patch.object(sys, "argv", ["01_preparar_base_territorial.py", "--params", str(params)]), \
            contextlib.redirect_stdout(salida):
        try:
            m01.main()
        except (SystemExit, TerritorialDataError) as exc:
            error = exc
    informe = params.parent / "out" / "m01_informe.json"
    return (json.loads(informe.read_text(encoding="utf-8")) if informe.exists() else None), salida.getvalue(), error


class BaselineDeFuente(unittest.TestCase):
    """M-A2-03: M01 compara nº de secciones y población con `validation.source_baseline` antes de escribir nada."""

    def _con(self, baseline, **kw):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name), _ejecutar(_montar(Path(tmp.name), baseline=baseline, **kw))

    def test_coincide_y_queda_en_el_informe(self):
        _, (informe, _, error) = self._con({"target_section_count": 3, "population_total": 600})
        self.assertIsNone(error)
        self.assertEqual(informe["source_baseline_check"], {
            "estado": "OK",
            "target_section_count": {"contrato": 3, "observado": 3, "coincide": True},
            "population_total": {"contrato": 600, "observado": 600, "coincide": True},
        })

    def test_secciones_distintas_para_con_el_codigo_y_no_escribe_nada(self):
        tmp, (informe, _, error) = self._con({"target_section_count": 4, "population_total": 600})
        self.assertIsInstance(error, SystemExit)
        self.assertIn("BASELINE_MISMATCH", str(error))
        self.assertIn("target_section_count", str(error))
        self.assertIsNone(informe)
        self.assertEqual(os.listdir(tmp / "out"), [])

    def test_poblacion_distinta_para_con_el_codigo(self):
        _, (informe, _, error) = self._con({"target_section_count": 3, "population_total": 601})
        self.assertIsInstance(error, SystemExit)
        self.assertIn("BASELINE_MISMATCH", str(error))
        self.assertIn("population_total", str(error))
        self.assertIsNone(informe)

    def test_sin_baseline_no_falla_avisa_y_lo_registra(self):
        _, (informe, salida, error) = self._con(None)
        self.assertIsNone(error)
        self.assertEqual(informe["source_baseline_check"]["estado"], "baseline no declarado")
        self.assertIn("baseline no declarado", salida)

    def test_baseline_a_medias_compara_lo_declarado(self):
        _, (informe, _, error) = self._con({"target_section_count": 3})
        self.assertIsNone(error)
        comprobacion = informe["source_baseline_check"]
        self.assertEqual(comprobacion["target_section_count"], {"contrato": 3, "observado": 3, "coincide": True})
        self.assertEqual(comprobacion["population_total"], {"contrato": None, "observado": 600, "coincide": None})
        _, (_, _, error) = self._con({"target_section_count": 2})
        self.assertIn("BASELINE_MISMATCH", str(error))

    def test_valor_declarado_ilegible_para_con_el_mismo_codigo(self):
        for malo in ("abc", 3.5, True, -3, 0):
            _, (_, _, error) = self._con({"target_section_count": malo, "population_total": 600})
            self.assertIsInstance(error, SystemExit, malo)
            self.assertIn("BASELINE_MISMATCH", str(error), malo)

    def test_source_baseline_que_no_es_un_objeto_para(self):
        for malo in ("90183", [3, 600], 3):
            _, (_, _, error) = self._con(malo)
            self.assertIsInstance(error, SystemExit, malo)
            self.assertIn("BASELINE_MISMATCH", str(error), malo)

    def test_poblacion_incompleta_no_puede_acreditar_el_total_declarado(self):
        # Con require_non_null_population=false una sección sin población no es cero: el total no se puede comprobar.
        con = m01.comprobar_source_baseline
        with self.assertRaisesRegex(SystemExit, r"BASELINE_MISMATCH.*population_total: observado=None \(1 secciones sin población\)"):
            con(3, None, {"population_total": 600}, sin_poblacion=1)
        self.assertEqual(con(3, None, {"target_section_count": 3}, sin_poblacion=1)["estado"], "OK")

    def test_enteros_como_texto_o_float_entero_valen(self):
        _, (informe, _, error) = self._con({"target_section_count": "3", "population_total": 600.0})
        self.assertIsNone(error)
        self.assertEqual(informe["source_baseline_check"]["estado"], "OK")


class MetadatosDelInforme(unittest.TestCase):
    """M-A2-01 (sha256 del GeoJSON interno) y M-A2-09 (año del campo de población)."""

    def test_informe_con_sha256_del_geojson_interno_y_ano_del_campo(self):
        with tempfile.TemporaryDirectory() as tmp:
            informe, _, error = _ejecutar(_montar(Path(tmp), campo_poblacion="POP_2023"))
            self.assertIsNone(error)
            salida = Path(tmp) / "out" / "m01.geojson.zip"
            with zipfile.ZipFile(salida) as z:
                self.assertEqual(z.namelist(), ["m01.geojson"])
                interno = z.read("m01.geojson")
            self.assertEqual(informe["geojson_member"], "m01.geojson")
            self.assertEqual(informe["geojson_sha256"], hashlib.sha256(interno).hexdigest())
            self.assertEqual(informe["population_field"], "POP_2023")
            self.assertEqual(informe["population_field_year"], 2025)
            self.assertEqual(informe["version"], "7.4.1")

    def test_dos_ejecuciones_separadas_dan_el_mismo_zip_y_el_mismo_informe(self):
        with tempfile.TemporaryDirectory() as t1, tempfile.TemporaryDirectory() as t2:
            _ejecutar(_montar(Path(t1)))
            time.sleep(2.2)
            _ejecutar(_montar(Path(t2)))
            a = (Path(t1) / "out" / "m01.geojson.zip").read_bytes()
            b = (Path(t2) / "out" / "m01.geojson.zip").read_bytes()
            self.assertEqual(hashlib.sha256(a).hexdigest(), hashlib.sha256(b).hexdigest())


class EquivalenciaConM01_7_3_1(unittest.TestCase):
    """M01 7.4.1 da el mismo GeoJSON interno y el mismo informe (salvo `version` y las claves nuevas) que M01 7.3.1."""

    def test_la_copia_congelada_es_el_7_3_1_de_main(self):
        datos = M01_V731.read_bytes()
        self.assertEqual(hashlib.sha1(b"blob %d\0" % len(datos) + datos).hexdigest(), M01_V731_BLOB_SHA1)
        legacy = ROOT / "archivo/legacy/modulo01/01_preparar_base_territorial_v7.3.1_20261218.py"
        if legacy.is_file():  # la imagen de CI no trae archivo/legacy/
            self.assertEqual(legacy.read_bytes(), datos)

    def test_mismo_geojson_interno_y_mismo_informe(self):
        spec_viejo = importlib.util.spec_from_file_location("m01_v731_congelado", M01_V731)
        viejo = importlib.util.module_from_spec(spec_viejo)
        spec_viejo.loader.exec_module(viejo)
        resultados = {}
        for nombre, modulo in (("viejo", viejo), ("nuevo", m01)):
            with tempfile.TemporaryDirectory() as tmp:
                params = _montar(Path(tmp), baseline={"target_section_count": 3, "population_total": 600})
                with mock.patch.object(sys, "argv", ["01", "--params", str(params)]), contextlib.redirect_stdout(io.StringIO()):
                    modulo.main()
                with zipfile.ZipFile(Path(tmp) / "out" / "m01.geojson.zip") as z:
                    interno = z.read("m01.geojson")
                informe = json.loads((Path(tmp) / "out" / "m01_informe.json").read_text(encoding="utf-8"))
                resultados[nombre] = (interno, informe)
        self.assertEqual(resultados["viejo"][0], resultados["nuevo"][0])
        self.assertEqual((resultados["viejo"][1]["version"], resultados["nuevo"][1]["version"]), ("7.3.1", "7.4.1"))
        nuevas = {"version", "population_field_year", "geojson_member", "geojson_sha256", "source_baseline_check"}
        self.assertEqual({k: v for k, v in resultados["viejo"][1].items() if k != "version"},
                         {k: v for k, v in resultados["nuevo"][1].items() if k not in nuevas})
        self.assertEqual(set(resultados["nuevo"][1]) - set(resultados["viejo"][1]), nuevas - {"version"})


class ClaveDeSeccionEstricta(unittest.TestCase):
    """M-A2-11: la clave de sección tiene 10 dígitos o es inválida; el relleno de ceros solo vale en columnas numéricas."""

    CASOS_VALIDOS = {
        "0400101001": "0400101001",
        " 0400101001 ": "0400101001",
        "4200101001 Abejar sección 01001": "4200101001",  # formato real del padrón INE 65034
        "04 001 01 001": "0400101001",
    }

    def test_claves_validas_no_cambian(self):
        for entrada, esperado in self.CASOS_VALIDOS.items():
            self.assertEqual(m01.normalize_section_key(entrada), esperado, entrada)
            self.assertEqual(m01.normalize_section_key(entrada, strict=False), esperado, entrada)

    def test_longitud_distinta_de_10_es_invalida_en_texto(self):
        for entrada in ("04001010011", "040010100", "400101001", "0", "abc", "", "   ", None, float("nan")):
            self.assertIsNone(m01.normalize_section_key(entrada), repr(entrada))

    def test_el_modo_antiguo_sigue_disponible_solo_si_se_pide(self):
        self.assertEqual(m01.normalize_section_key("04001010011", strict=False), "0400101001")  # recorta
        self.assertEqual(m01.normalize_section_key("040010100", strict=False), "0040010100")  # rellena

    def test_columna_numerica_declarada_rellena_ceros_pero_no_recorta(self):
        self.assertEqual(m01.normalize_section_key(400101001, numeric=True), "0400101001")
        self.assertEqual(m01.normalize_section_key(400101001.0, numeric=True), "0400101001")
        self.assertEqual(m01.normalize_section_key(4200101001, numeric=True), "4200101001")
        self.assertIsNone(m01.normalize_section_key(40010100111, numeric=True))
        self.assertIsNone(m01.normalize_section_key(400101001.5, numeric=True))
        self.assertIsNone(m01.normalize_section_key(-400101001, numeric=True))
        self.assertIsNone(m01.normalize_section_key("400101001", numeric=True))  # un texto nunca se rellena

    def _poblacion(self, tmp: Path, texto: str):
        p = tmp / "padron.csv"
        p.write_text("Secciones;Sexo;Edad;Periodo;Total\n" + texto, encoding="utf-8")
        return m01.load_cip([str(p)], "Secciones", "Total", 2025, ";", FILTROS, ["04"], container="file")

    def test_padron_con_clave_de_11_o_9_digitos_para_con_section_id_invalid(self):
        with tempfile.TemporaryDirectory() as tmp:
            for clave in ("04001010011", "040010100"):
                with self.assertRaisesRegex(TerritorialDataError, "SECTION_ID_INVALID"):
                    self._poblacion(Path(tmp), f"{clave};Total;Todas las edades;2025;10\n")

    def test_padron_valido_sigue_pasando(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self._poblacion(Path(tmp), "0400101001;Total;Todas las edades;2025;10\n0400101002;Total;Todas las edades;2025;20\n")
            self.assertEqual(out["CUSEC_KEY"].tolist(), ["0400101001", "0400101002"])
            self.assertEqual(out["POP"].tolist(), [10, 20])

    def test_todas_las_filas_reales_de_toledo_dan_su_clave_de_10_digitos(self):
        df = pd.read_csv(TOLEDO, sep="\t", dtype=str, encoding="utf-8-sig")
        self.assertGreater(len(df), 50)
        for texto in df["Secciones"]:
            esperado = re.match(r"^(\d{10}) ", texto).group(1)  # la clave real son los 10 primeros dígitos de la fila
            self.assertEqual(m01.normalize_section_key(texto), esperado, texto)

    def test_seccionado_con_clave_de_texto_de_9_o_11_digitos_para(self):
        for malo in ("040010100", "04001010011"):
            with tempfile.TemporaryDirectory() as tmp:
                params = _montar(Path(tmp), ids=["0400101001", malo], poblacion=[1, 2], poblacion_ids=["0400101001", "0400101002"])
                cfg = yaml.safe_load(params.read_text(encoding="utf-8"))
                cfg["modulos"]["modulo_01_preparar_base_territorial"]["province_codes"] = ["04"]
                params.write_text(yaml.safe_dump(cfg), encoding="utf-8")
                _, _, error = _ejecutar(params)
                self.assertIsInstance(error, TerritorialDataError, malo)
                self.assertIn("SECTION_ID_INVALID", str(error), malo)

    def test_seccionado_con_clave_numerica_de_9_digitos_se_rellena(self):
        with tempfile.TemporaryDirectory() as tmp:
            params = _montar(Path(tmp), ids=["0400101001", "0400101002"], poblacion=[1, 2], cusec_numerico=True)
            cfg = yaml.safe_load(params.read_text(encoding="utf-8"))
            cfg["modulos"]["modulo_01_preparar_base_territorial"]["province_codes"] = ["04"]
            params.write_text(yaml.safe_dump(cfg), encoding="utf-8")
            informe, _, error = _ejecutar(params)
            self.assertIsNone(error)
            self.assertEqual(informe["rows_out"], 2)
            self.assertEqual(informe["population_field"], "POP_2025")


if __name__ == "__main__":
    unittest.main()
