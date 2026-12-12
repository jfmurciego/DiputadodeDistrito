#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba de la bajada del estado M06 desde arc-p/m06 (T-777)
VERSIÓN: 1.0.0 · FECHA: 2026-12-12 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: con una descarga falsa que escribe un zip de verdad: clave deducida de (nombre, sha256), extracción, sha256 distinto (45, sin
  extraer), clave ausente (44), sha256 mal formado (2) y ruta insegura dentro del zip.
"""
import hashlib
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import estado_m06_r2 as em  # noqa: E402
import localizar_artefacto_durable as lad  # noqa: E402

NOMBRE = "ddd-state-123456789-M06-campaign-123456789-1--01--nac42"


def hacer_zip(ruta: Path, miembros: dict) -> str:
    with zipfile.ZipFile(ruta, "w") as z:
        for n, c in miembros.items():
            z.writestr(n, c)
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


class Bajar(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.sha = hacer_zip(self.tmp / "origen.zip", {"run/p30_motor2/COMPETICION.json": "{}"})
        self.claves = []

    def descarga(self, clave, destino):
        self.claves.append(clave)
        destino.write_bytes((self.tmp / "origen.zip").read_bytes())

    def test_clave_extraccion_y_codigo_0(self):
        rc = em.bajar_estado(NOMBRE, self.sha, self.tmp / "d", self.descarga)
        self.assertEqual(rc, 0)
        self.assertEqual(self.claves, [f"arc-p/m06/{NOMBRE}_{self.sha[:12]}.zip"])
        self.assertTrue((self.tmp / "d" / "run/p30_motor2/COMPETICION.json").is_file())

    def test_sha256_distinto_no_extrae(self):
        otro = "0" * 64
        rc = em.bajar_estado(NOMBRE, otro, self.tmp / "d", self.descarga)
        self.assertEqual(rc, em.EXIT_SHA)
        self.assertFalse((self.tmp / "d").exists())

    def test_clave_ausente(self):
        def falla(clave, destino):
            raise lad.R2NoExiste(clave)
        self.assertEqual(em.bajar_estado(NOMBRE, self.sha, self.tmp / "d", falla), em.EXIT_NO_EXISTE)

    def test_sha256_mal_formado(self):
        self.assertEqual(em.bajar_estado(NOMBRE, "abc", self.tmp / "d", self.descarga), em.EXIT_CONFIG)
        self.assertEqual(self.claves, [])

    def test_ruta_insegura_en_el_zip(self):
        sha = hacer_zip(self.tmp / "origen.zip", {"../fuera.txt": "x"})
        with self.assertRaises(lad.LocationError):
            em.bajar_estado(NOMBRE, sha, self.tmp / "d", self.descarga)
        self.assertFalse((self.tmp / "fuera.txt").exists())


if __name__ == "__main__":
    unittest.main()
