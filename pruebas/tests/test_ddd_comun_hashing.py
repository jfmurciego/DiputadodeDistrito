#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: pruebas de `ddd_comun.hashing` (sha256 de bytes, texto y fichero) — M-A8-11, fase 1
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: sha256 común contra vectores publicados
FECHA: 2026-12-18
ESTADO: candidato
QUÉ COMPRUEBA: (1) los vectores de FIPS 180-2 / NIST (cadena vacía, «abc», los de 448 y 896 bits, un millón de «a»), escritos como literales y
  contrastados con `sha256sum` de coreutils (otra implementación, no `hashlib`); (2) un texto con tilde en UTF-8 y en latin-1; (3) ficheros
  vacío, de un bloque exacto, de un bloque más un byte y de tres bloques y siete bytes (literales de `sha256sum`), con el bloque por
  defecto y con bloques pequeños que no dividen el tamaño; (4) que el fichero se lee POR BLOQUES (`read(bloque)`, nunca `read()` entero) con
  un fichero simulado; (5) que falla cerrado: fichero que falta, directorio, `str` a `sha256_bytes`, `bytes` a `sha256_texto`, bloque no
  válido; (6) que el módulo solo importa la biblioteca estándar.
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: antes de migrar las copias locales de `sha256` a `ddd_comun.hashing` hace falta una sola prueba, con valores que no salen del mismo
  código que se prueba (los vectores no se recalculan con `hashlib` en el test).
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import ast
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
MOTOR = ROOT / "motor"
if str(MOTOR) not in sys.path:
    sys.path.insert(0, str(MOTOR))

from ddd_comun import hashing  # noqa: E402
from ddd_comun.hashing import BLOQUE, sha256_bytes, sha256_fichero, sha256_texto  # noqa: E402

# Vectores de FIPS 180-2 (apéndices B y C) y del conjunto de ejemplos del NIST; los tres últimos, de `sha256sum` (coreutils 8.x o posterior).
VACIO = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
ABC = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
M448 = "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1"
MSG448 = b"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq"
M896 = "cf5b16a778af8380036ce59e7b0492370b249b11e8f07a51afac45037afee9d1"
MSG896 = b"abcdefghbcdefghicdefghijdefghijkefghijklfghijklmghijklmnhijklmnoijklmnopjklmnopqklmnopqrlmnopqrsmnopqrstnopqrstu"
MILLON_A = "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0"  # 1.000.000 bytes «a»
ANO_UTF8 = "f5b8fbdc12f475287cbc62727eecdb6f145a80de49c76b84779a083816b93932"  # printf 'año' | sha256sum
ANO_LATIN1 = "f7b634ca12e1020edb1f0bf502b5dcc0d7f56f4e3d6f307b4c5657b9f3155024"  # printf 'a\xf1o' | sha256sum
UN_BLOQUE_DE_CEROS = "30e14955ebf1352266dc2ff8067e68104607e750abb9d3b36582b8af909fcb58"  # head -c 1048576 /dev/zero | sha256sum
UN_BLOQUE_Y_UN_BYTE = "2cb74edba754a81d121c9db6833704a8e7d417e5b13d1a19f4a52f007d644264"  # head -c 1048577 /dev/zero | sha256sum
TRES_BLOQUES_Y_SIETE = "fe7e0700bcb9675f42818ca978019316e5d0a1832351d1d7ab2678fe8a8b35e6"  # 3145735 bytes «b»


class FicheroSimulado:
    """Fichero binario en memoria que anota con qué tamaño se le pide cada lectura (para probar que no se lee entero)."""

    def __init__(self, datos: bytes):
        self.datos, self.pos, self.lecturas = datos, 0, []

    def read(self, n=-1):
        self.lecturas.append(n)
        if n is None or n < 0:
            n = len(self.datos)
        trozo = self.datos[self.pos:self.pos + n]
        self.pos += len(trozo)
        return trozo

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class Vectores(unittest.TestCase):
    def test_bytes_vectores_publicados(self):
        self.assertEqual(sha256_bytes(b""), VACIO)
        self.assertEqual(sha256_bytes(b"abc"), ABC)
        self.assertEqual(sha256_bytes(MSG448), M448)
        self.assertEqual(sha256_bytes(MSG896), M896)
        self.assertEqual(sha256_bytes(b"a" * 1_000_000), MILLON_A)

    def test_bytes_acepta_cualquier_objeto_de_bytes(self):
        self.assertEqual(sha256_bytes(bytearray(b"abc")), ABC)
        self.assertEqual(sha256_bytes(memoryview(b"abc")), ABC)

    def test_texto_vectores_y_codificacion(self):
        self.assertEqual(sha256_texto(""), VACIO)
        self.assertEqual(sha256_texto("abc"), ABC)
        self.assertEqual(sha256_texto("año"), ANO_UTF8)  # UTF-8 por defecto
        self.assertEqual(sha256_texto("año", "latin-1"), ANO_LATIN1)
        self.assertNotEqual(ANO_UTF8, ANO_LATIN1)

    def test_formato_64_hexadecimales_en_minuscula(self):
        for valor in (sha256_bytes(b""), sha256_texto("abc"), sha256_bytes(b"\xff" * 5)):
            self.assertRegex(valor, r"^[0-9a-f]{64}$")


class Ficheros(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def escribir(self, nombre: str, datos: bytes) -> Path:
        ruta = self.dir / nombre
        ruta.write_bytes(datos)
        return ruta

    def test_fichero_vacio(self):
        self.assertEqual(sha256_fichero(self.escribir("vacio.bin", b"")), VACIO)

    def test_fichero_vectores_publicados_con_cualquier_tamano_de_bloque(self):
        casos = [(b"abc", ABC), (MSG448, M448), (MSG896, M896), (b"a" * 1_000_000, MILLON_A)]
        for datos, esperado in casos:
            ruta = self.escribir("v.bin", datos)
            for bloque in (BLOQUE, 1, 7, 64, 4096, 333_333, len(datos), len(datos) + 1):
                with self.subTest(bytes=len(datos), bloque=bloque):
                    self.assertEqual(sha256_fichero(ruta, bloque), esperado)

    def test_fichero_de_varios_bloques_por_defecto(self):
        self.assertEqual(BLOQUE, 1 << 20)
        self.assertEqual(sha256_fichero(self.escribir("uno.bin", bytes(BLOQUE))), UN_BLOQUE_DE_CEROS)
        self.assertEqual(sha256_fichero(self.escribir("uno_y_uno.bin", bytes(BLOQUE + 1))), UN_BLOQUE_Y_UN_BYTE)
        self.assertEqual(sha256_fichero(self.escribir("tres.bin", b"b" * (3 * BLOQUE + 7))), TRES_BLOQUES_Y_SIETE)

    def test_acepta_str_y_path(self):
        ruta = self.escribir("abc.bin", b"abc")
        self.assertEqual(sha256_fichero(ruta), ABC)
        self.assertEqual(sha256_fichero(str(ruta)), ABC)

    def test_el_fichero_se_lee_por_bloques_nunca_entero(self):
        falso = FicheroSimulado(MSG448)  # 56 bytes
        with mock.patch.object(hashing, "open", create=True, return_value=falso) as abrir:  # `open` del espacio de nombres del módulo
            resultado = sha256_fichero("no-se-abre.bin", bloque=10)
        abrir.assert_called_once_with("no-se-abre.bin", "rb")
        self.assertEqual(resultado, M448)
        # 56 bytes en bloques de 10: cinco bloques de 10, uno de 6 y la lectura vacía del final; siempre con el tamaño del bloque.
        self.assertEqual(falso.lecturas, [10] * 7)

    def test_falla_cerrado_si_no_se_puede_leer(self):
        with self.assertRaises(FileNotFoundError):
            sha256_fichero(self.dir / "no_existe.bin")
        with self.assertRaises(OSError):  # IsADirectoryError en Linux, PermissionError en Windows
            sha256_fichero(self.dir)

    def test_bloque_no_valido(self):
        ruta = self.escribir("abc.bin", b"abc")
        for malo in (0, -1, 1.5, True, False, None, "10"):
            with self.subTest(bloque=malo):
                with self.assertRaises(ValueError):
                    sha256_fichero(ruta, malo)


class TiposRechazados(unittest.TestCase):
    def test_bytes_rechaza_str(self):
        with self.assertRaises(TypeError):
            sha256_bytes("abc")  # type: ignore[arg-type]

    def test_texto_rechaza_bytes_y_otros_tipos(self):
        for malo in (b"abc", bytearray(b"abc"), None, 5):
            with self.subTest(tipo=type(malo).__name__):
                with self.assertRaises(TypeError):
                    sha256_texto(malo)  # type: ignore[arg-type]

    def test_texto_codificacion_estricta(self):
        with self.assertRaises(UnicodeEncodeError):
            sha256_texto("año", "ascii")  # no se sustituye ningún carácter en silencio
        with self.assertRaises(LookupError):
            sha256_texto("abc", "no-existe")


class Modulo(unittest.TestCase):
    def test_interfaz_publica(self):
        self.assertEqual(sorted(hashing.__all__), ["BLOQUE", "sha256_bytes", "sha256_fichero", "sha256_texto"])

    def test_solo_biblioteca_estandar(self):
        arbol = ast.parse((MOTOR / "ddd_comun" / "hashing.py").read_text(encoding="utf-8"))
        importados = set()
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.Import):
                importados.update(a.name.split(".")[0] for a in nodo.names)
            elif isinstance(nodo, ast.ImportFrom) and not nodo.level:
                importados.add((nodo.module or "").split(".")[0])
        self.assertTrue(importados, "el módulo debe importar al menos hashlib")
        self.assertLessEqual(importados, set(sys.stdlib_module_names), f"importa fuera de la biblioteca estándar: {sorted(importados - set(sys.stdlib_module_names))}")

    def test_cabecera_versionada(self):
        for nombre in ("__init__.py", "hashing.py"):
            texto = (MOTOR / "ddd_comun" / nombre).read_text(encoding="utf-8")[:3000]
            self.assertRegex(texto, r"(?m)^VERSIÓN: 1\.0\.0$", nombre)
            self.assertIn("ANTERIOR: ninguna (fichero nuevo)", texto, nombre)


if __name__ == "__main__":
    unittest.main()
