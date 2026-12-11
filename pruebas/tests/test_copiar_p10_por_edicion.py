#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba de las copias P10 por edición en R2 (D-198)
VERSIÓN: 1.0.0 · FECHA: 2026-12-11 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: la lista sale del catálogo (120), la copia no pisa ni borra, es idempotente y sin sha fijado solo simula.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import copiar_p10_por_edicion as c  # noqa: E402

H = "a" * 64
FILA = {"territorio": "aut01", "edicion": "2025", "package_sha256": H, "clave_origen": f"arc-e/paquetes-p10/{H}.zip",
        "clave_destino": "fuentes/por-territorio/autonomicas/andalucia/2025/paquete.zip"}


class FakeR2:
    def __init__(self, objs):
        self.objs, self.json, self.llamadas = dict(objs), {}, []

    def cliente(self):
        def cab(k):
            return self.objs.get(k)

        def copiar(o, d):
            self.llamadas.append(("copiar", o, d))
            self.objs[d] = dict(self.objs[o])

        def leer_json(k):
            return self.json.get(k)

        def subir_nuevo(k, txt):
            self.llamadas.append(("subir", k))
            self.json[k] = json.loads(txt)
        return c.Cliente(cab, copiar, leer_json, subir_nuevo)


class Copias(unittest.TestCase):
    def test_lista_real_120(self):
        filas = c.construir_lista()
        self.assertEqual(len(filas), 120)
        with tempfile.TemporaryDirectory() as td:
            sha = c.escribir_lista(Path(td) / "l.csv", filas)
            self.assertEqual(c.leer_lista(Path(td) / "l.csv", sha), filas)
            with self.assertRaises(ValueError):
                c.leer_lista(Path(td) / "l.csv", "0" * 64)

    def test_simular_no_escribe(self):
        r = FakeR2({FILA["clave_origen"]: {"sha256": "z", "bytes": 5}})
        inf = c.copiar([FILA], r.cliente(), simular=True)
        self.assertEqual(inf["resultados"][0]["estado"], "COPIARIA")
        self.assertEqual(r.llamadas, [])

    def test_copia_y_es_idempotente(self):
        r = FakeR2({FILA["clave_origen"]: {"sha256": "z", "bytes": 5}})
        self.assertEqual(c.copiar([FILA], r.cliente(), simular=False)["resultados"][0]["estado"], "COPIADA")
        man = r.json["fuentes/por-territorio/autonomicas/andalucia/2025/manifiesto.json"]
        self.assertEqual((man["huella"], man["ficheros"]["paquete.zip"]["sha256"]), (H, "z"))
        n = len(r.llamadas)
        self.assertEqual(c.copiar([FILA], r.cliente(), simular=False)["resultados"][0]["estado"], "YA_COPIADA")
        self.assertEqual(len(r.llamadas), n)

    def test_no_pisa_y_falta_origen(self):
        r = FakeR2({FILA["clave_origen"]: {"sha256": "z", "bytes": 5}, FILA["clave_destino"]: {"sha256": "otro", "bytes": 5}})
        self.assertEqual(c.copiar([FILA], r.cliente(), simular=False)["resultados"][0]["estado"], "EDICION_CAMBIADA")
        self.assertEqual(r.llamadas, [])
        inf = c.copiar([FILA], FakeR2({}).cliente(), simular=False)
        self.assertEqual((inf["resultados"][0]["estado"], inf["fallos"]), ("FALTA_ORIGEN", 1))

    def test_copia_distinta_y_manifiesto_distinto(self):
        r = FakeR2({FILA["clave_origen"]: {"sha256": "z", "bytes": 5}})
        cl = r.cliente()
        cl.copiar = lambda o, d: r.objs.__setitem__(d, {"sha256": "z", "bytes": 9})
        self.assertEqual(c.copiar([FILA], cl, simular=False)["resultados"][0]["estado"], "COPIA_DISTINTA")
        r2 = FakeR2({FILA["clave_origen"]: {"sha256": "z", "bytes": 5}, FILA["clave_destino"]: {"sha256": "z", "bytes": 5}})
        r2.json["fuentes/por-territorio/autonomicas/andalucia/2025/manifiesto.json"] = {"huella": "x", "ficheros": {}}
        self.assertEqual(c.copiar([FILA], r2.cliente(), simular=False)["resultados"][0]["estado"], "MANIFIESTO_DISTINTO")

    def test_sin_borrar(self):
        self.assertNotIn("delete", Path(c.__file__).read_text(encoding="utf-8").lower().replace("no borra", ""))


if __name__ == "__main__":
    unittest.main()
