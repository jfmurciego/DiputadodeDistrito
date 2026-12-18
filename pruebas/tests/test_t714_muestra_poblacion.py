#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: tests de T-714 — la muestra de la población de M01 no corta caracteres
VERSIÓN: 1.1.0
NOMBRE DE VERSIÓN: Caso real de Toledo, control negativo y equivalencia con M01 7.3.0 (frente a la copia congelada de 7.3.1)
FECHA: 2026-12-18
ESTADO: candidato
CAMBIOS: 1.1.0 (auditoría P12) — `EquivalenciaM01.test_m01_solo_cambia_la_muestra` compara 7.3.0 con la copia congelada de 7.3.1
  (pruebas/tests/fixtures/p12) y no con el M01 vivo, que pasa a 7.4.0; de 7.3.1 a 7.4.0 lo fija test_m01_determinista_baseline_clave.
  Mismos cambios esperados que antes; el resto del fichero, idéntico.
  1.0.0 — fichero nuevo.
MOTIVO: 1.1.0 — el test fijaba que el M01 VIVO solo difería de 7.3.0 en la muestra del separador; con M01 7.4.0 eso deja de ser cierto
  por diseño y el mismo hecho (7.3.1 frente a 7.3.0) se sigue comprobando contra la copia congelada de 7.3.1.
  T-714. Toledo (nac45) paró en M01 en el lote 2 de la campaña (run 47096278205, job 144244860837):
  `fh.read(4096).decode("utf-8-sig", errors="strict")` daba «can't decode byte 0xc3 in position 4092: unexpected end of
  data» (posición sin el BOM: byte 4095 del fichero, la «ó» de «sección» partida en 4095-4096).
  Fixture `pruebas/tests/fixtures/t714/toledo_65034_cabeza.csv`: los 6.075 primeros bytes (líneas completas) del recorte de Toledo
  que hace `motor/herramientas/adquirir_fuentes_oficiales._filter_population` (declaración motor/territorios/nac45/config/
  fuentes_oficiales.yaml, edición 2025, provincia 45) sobre la tabla INE 65034 versionada (motor/inputs/partes,
  65034.csv.zip sha256 91d3ff9a90bac1c06e26df97179daa325b65fa77c9209879d6a40333b17057f3). Recorte completo: 62.279 bytes,
  sha256 c8f734f14bebe2f8757b26d0239e63f76e738897ffc4138378d59489d084aad6; reproduce la posición 4092 del log.
ANTERIOR: archivo/legacy/tests/test_t714_muestra_poblacion_v1.0.0_20261218.py
"""
from __future__ import annotations

import ast
import codecs
import difflib
import hashlib
import importlib.util
import io
import random
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "pruebas/tests/fixtures/t714"
M01_V731 = ROOT / "pruebas/tests/fixtures/p12/01_preparar_base_territorial_v7.3.1.py"  # copia congelada (el M01 vivo es 7.4.0)
TOLEDO = FIX / "toledo_65034_cabeza.csv"
TOLEDO_SHA256 = "4a18fa4a3dca119bb54298db28ae85bf8e1af91a098d438d0bdba89a1c4afb97"
FILTROS = {"year_col": "Periodo", "sexo_col": "Sexo", "edad_col": "Edad",
           "sexo_total_values": ["Total"], "edad_total_values": ["Todas las edades"]}

from ddd_core.lectura_texto import leer_muestra  # noqa: E402


def _m01():
    spec = importlib.util.spec_from_file_location("m01_t714", ROOT / "motor/modulos/01_preparar_base_territorial.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _muestra_7_3_0(binario, encoding):
    """La lectura de M01 7.3.0 (y 7.2.0), literal."""
    return binario.read(4096).decode(encoding, errors="strict")


class MuestraSinCorte(unittest.TestCase):
    def test_fixture_de_toledo_con_su_huella(self):
        self.assertEqual(hashlib.sha256(TOLEDO.read_bytes()).hexdigest(), TOLEDO_SHA256)
        datos = TOLEDO.read_bytes()
        self.assertEqual(datos[4095:4097], "ó".encode("utf-8"))  # «secci|ón» partida por el byte 4096

    def test_la_lectura_de_7_3_0_falla_con_toledo(self):
        # Lo que pasó en el run 47096278205: mismo mensaje, misma posición.
        with TOLEDO.open("rb") as fh, self.assertRaisesRegex(UnicodeDecodeError, "0xc3 in position 4092"):
            _muestra_7_3_0(fh, "utf-8-sig")

    def test_leer_muestra_no_corta_toledo(self):
        with TOLEDO.open("rb") as fh:
            texto = leer_muestra(fh, "utf-8-sig")
        self.assertTrue(texto.startswith("Total Nacional\tProvincias\tMunicipios\tSecciones\t"))
        self.assertTrue(texto.endswith("secci"))  # la «ó» incompleta queda fuera

    def test_control_negativo_otra_codificacion_sigue_fallando(self):
        latin1 = "Secciones;Total\n4500101001 Ajofrín sección 01001;1515\n".encode("latin-1")
        with self.assertRaises(UnicodeDecodeError):
            leer_muestra(io.BytesIO(latin1), "utf-8-sig")
        # Byte latin-1 justo al final de una muestra de 4096 bytes: la muestra lo aparta, pero no lo acepta.
        bloque = b"a;b\n" + b"x" * 4091 + "ó".encode("latin-1") + b"\n"
        with self.assertRaises(UnicodeDecodeError):
            leer_muestra(io.BytesIO(bloque), "utf-8-sig", n=len(bloque))  # fin del fichero: decodificación final
        texto = leer_muestra(io.BytesIO(bloque), "utf-8-sig")
        self.assertEqual(len(texto), 4095)
        # Un byte que nunca puede empezar un carácter UTF-8 falla aunque sea el último de la muestra.
        with self.assertRaises(UnicodeDecodeError):
            leer_muestra(io.BytesIO(b"a" * 4095 + b"\xff" + b"b"), "utf-8-sig")

    def test_misma_muestra_que_7_3_0_cuando_7_3_0_no_fallaba(self):
        # Equivalencia: si la lectura vieja decodificaba, la nueva da exactamente el mismo texto.
        rng = random.Random(714)
        piezas = ["a", ";", "\t", "\n", "ó", "ñ", "€", "𝄞", "ü"]
        probados = 0
        for _ in range(400):
            texto = "".join(rng.choice(piezas) for _ in range(rng.randint(0, 1800)))
            datos = (codecs.BOM_UTF8 if rng.random() < 0.5 else b"") + texto.encode("utf-8")
            try:
                viejo = _muestra_7_3_0(io.BytesIO(datos), "utf-8-sig")
            except UnicodeDecodeError:
                continue
            probados += 1
            self.assertEqual(leer_muestra(io.BytesIO(datos), "utf-8-sig"), viejo)
        self.assertGreater(probados, 100)


class LoadCipToledo(unittest.TestCase):
    def setUp(self):
        self.M01 = _m01()

    def _cargar(self, ruta: Path, **kw):
        return self.M01.load_cip([str(ruta)], "Secciones", "Total", 2025, "auto", FILTROS, ["45"], **kw)

    def _esperar(self, cip):
        pop = dict(zip(cip["CUSEC_KEY"], cip["POP"]))
        # Valores literales de las dos primeras filas del fixture (Ajofrín): «1.515» y «864».
        self.assertEqual(pop["4500101001"], 1515)
        self.assertEqual(pop["4500101002"], 864)

    def test_zip_como_en_produccion(self):
        with tempfile.TemporaryDirectory() as tmp:
            z = Path(tmp) / "65034.csv.zip"
            with zipfile.ZipFile(z, "w") as zf:
                zf.writestr("65034.csv", TOLEDO.read_bytes())
            self._esperar(self._cargar(z, container="zip", archive_member="65034.csv"))

    def test_fichero_suelto(self):
        self._esperar(self._cargar(TOLEDO, container="file"))

    def test_control_negativo_latin1_para(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "65034.csv"
            p.write_bytes(TOLEDO.read_bytes().decode("utf-8-sig").encode("latin-1"))
            with self.assertRaises(UnicodeDecodeError):
                self._cargar(p, container="file")


def _codigo(p: Path) -> list[str]:
    s = p.read_text(encoding="utf-8")
    return s.splitlines()[ast.parse(s).body[0].end_lineno:]


class EquivalenciaM01(unittest.TestCase):
    """M01 7.3.1 (copia congelada) frente a 7.3.0: solo cambian la importación, las dos lecturas de la muestra y la versión del informe.
    La muestra solo elige el separador (`_sniff_sep`, primera línea) y, donde 7.3.0 no fallaba, es el mismo texto: la
    salida es la misma byte a byte. El diff queda fijado por su sha256: otro cambio obliga a revisar T714_M01_V730."""

    def test_m01_solo_cambia_la_muestra(self):
        cambios = [x for x in difflib.unified_diff(_codigo(FIX / "01_preparar_base_territorial_v7.3.0.py"),
                                                   _codigo(M01_V731),
                                                   lineterm="", n=0)
                   if not x.startswith(("+++", "---", "@@")) and x[1:].strip()]
        self.assertEqual(cambios, [
            "+from ddd_core.lectura_texto import leer_muestra",
            '-                    sample = fh.read(4096).decode(encoding, errors="strict")',
            "+                    sample = leer_muestra(fh, encoding)",
            '-            sample = p.open("rb").read(4096).decode(encoding, errors="strict")',
            '+            with p.open("rb") as fh:',
            "+                sample = leer_muestra(fh, encoding)",
            '-                    "version": "7.3.0",',
            '+                    "version": "7.3.1",',
        ])

    def test_resolver_acepta_la_evidencia_de_7_3_0_y_7_2_0(self):
        from herramientas._resolver_ejecucion_completa_core import (
            T666C_M01_V720_BLOB_SHA1, T714_M01_V730_BLOB_SHA1, _git_blob_sha1, _pre_m04_implementation_binding,
            _pre_m04_implementation_matches)
        self.assertEqual(_git_blob_sha1(FIX / "01_preparar_base_territorial_v7.3.0.py"), T714_M01_V730_BLOB_SHA1)
        esperado = _pre_m04_implementation_binding(ROOT)
        for blob in (T714_M01_V730_BLOB_SHA1, T666C_M01_V720_BLOB_SHA1):
            self.assertTrue(_pre_m04_implementation_matches({**esperado, "m01_git_blob_sha1": blob}, esperado,
                                                            hard_partition=False))
        self.assertFalse(_pre_m04_implementation_matches({**esperado, "m01_git_blob_sha1": "0" * 40}, esperado,
                                                         hard_partition=False))


if __name__ == "__main__":
    unittest.main()
