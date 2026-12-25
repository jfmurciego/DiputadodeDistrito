"""PRUEBAS: inventario de fuentes de ARC-E con estado controlado y copias calculadas (M-A1-11, auditoría 18-12-2026).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ESTADO: candidato
QUÉ PRUEBA: `motor/herramientas/inventario_fuentes.py` (`errores`, `copias`, `resumen`, `main`) y el índice vivo
  `motor/orchestracion/fuentes_r2.json`. Sin red ni R2 (el índice declara; lo que hay en el bucket lo contrasta el listado del Operador).
  1. El índice vivo valida: 659 entradas, todas con `estado` del conjunto cerrado; `sha256: null` solo en las 7 piezas sin medir que
     nombra el informe de la auditoría (seccionados 2010, 2011, 2013, 2014, 2017, 2018 y 2026), y ahí solo con `pendiente_medir`.
  2. Cada violación (estado inventado, sha nulo con otro estado, `pendiente_medir` ya medido, sha256 corto, `en_r2` sin clave, nota que
     no es texto, índice vacío) se detecta; el control positivo pasa.
  3. El recuento de copias sale de la herramienta: índice sintético con las cuentas hechas a mano y el vivo contra su propia nota.
  4. La línea de órdenes: `--comprobar` sale con 1 si el índice incumple y con 0 si no.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from herramientas import inventario_fuentes as inv

ROOT = Path(__file__).resolve().parents[2]
SHA = "a" * 64
# Piezas con `sha256: null` que nombra el informe de la auditoría (H-A1-04): seccionados del INE aún sin medir.
SIN_MEDIR = ["seccionado_2010.zip", "seccionado_2011.zip", "seccionado_2013.zip", "seccionado_2014.zip",
             "seccionado_2017.zip", "seccionado_2018.zip", "seccionado_2026.zip"]


def _ficha(estado: str, **extra) -> dict:
    ficha = {"clave": f"arc-e/{estado}", "sha256": SHA, "bytes": 3, "origen_url": "https://example.invalid/x", "estado": estado,
             "nota": "texto libre"}
    ficha.update(extra)
    return ficha


def _sintetico() -> dict:
    return {"schema": "ddd-fuentes-r2/1.0", "fuentes": {
        "a": _ficha("en_r2"),
        "b": _ficha("en_r2", respaldo="release x"),
        "c": _ficha("solo_release", clave=None, release="x"),
        "d": _ficha("solo_ordenador", clave=None),
        "e": _ficha("pendiente_subir", release="y"),
        "f": _ficha("pendiente_medir", clave=None, sha256=None, bytes=None),
    }}


class IndiceVivo(unittest.TestCase):
    # foto: 2026-12-18 el índice vivo de ARC-E: 659 entradas y recuento por estado tras la migración M-A1-11 (cambia al subir piezas a R2)
    def test_el_indice_vivo_valida_y_el_recuento_sale_de_la_herramienta(self):
        datos = json.loads((ROOT / "motor/orchestracion/fuentes_r2.json").read_text(encoding="utf-8"))
        self.assertEqual(inv.errores(datos), [])
        self.assertEqual(sorted(n for n, f in datos["fuentes"].items() if f["sha256"] is None), SIN_MEDIR)
        self.assertTrue(all(f["estado"] == "pendiente_medir" for n, f in datos["fuentes"].items() if n in SIN_MEDIR))
        self.assertEqual(inv.resumen(datos), {
            "entradas": 659,
            "por_estado": {"en_r2": 11, "solo_release": 6, "solo_ordenador": 0, "pendiente_subir": 635, "pendiente_medir": 7},
            "sin_copia": 7,
            "una_sola_copia": 651,
            "una_sola_copia_por_estado": {"en_r2": 10, "solo_release": 6, "solo_ordenador": 0, "pendiente_subir": 635, "pendiente_medir": 0},
            "dos_o_mas_copias": 1,
            "sha256_nulo": 7,
        })

    def test_ninguna_entrada_en_r2_dice_estar_pendiente_de_subir(self):
        datos = json.loads((ROOT / "motor/orchestracion/fuentes_r2.json").read_text(encoding="utf-8"))
        contradictorias = [n for n, f in datos["fuentes"].items() if f["estado"] == "en_r2" and "pendiente de subir" in f.get("nota", "")]
        self.assertEqual(contradictorias, [])

    def test_el_texto_libre_anterior_no_se_perdio(self):
        datos = json.loads((ROOT / "motor/orchestracion/fuentes_r2.json").read_text(encoding="utf-8"))
        self.assertTrue(all(isinstance(f.get("nota"), str) and f["nota"].strip() for f in datos["fuentes"].values()))


class Violaciones(unittest.TestCase):
    def test_control_positivo(self):
        self.assertEqual(inv.errores(_sintetico()), [])

    def _falla(self, mutar, fragmento):
        datos = _sintetico()
        mutar(datos["fuentes"])
        fallos = inv.errores(datos)
        self.assertTrue(any(fragmento in f for f in fallos), (fragmento, fallos))

    def test_estado_fuera_del_conjunto_o_ausente(self):
        self._falla(lambda f: f["a"].__setitem__("estado", "pendiente de subir a R2 (T-356)"), "a: estado 'pendiente de subir a R2 (T-356)' fuera del conjunto")
        self._falla(lambda f: f["a"].pop("estado"), "a: estado None fuera del conjunto")

    def test_sha_nulo_solo_con_pendiente_medir(self):
        self._falla(lambda f: f["a"].__setitem__("sha256", None), "a: sha256 nulo solo se admite con pendiente_medir")
        self._falla(lambda f: f["f"].__setitem__("sha256", SHA), "f: pendiente_medir exige sha256 nulo")

    def test_sha256_corto_y_en_r2_sin_clave_y_nota_que_no_es_texto(self):
        self._falla(lambda f: f["a"].__setitem__("sha256", "abc"), "a: sha256 no son 64 hexadecimales")
        self._falla(lambda f: f["a"].__setitem__("clave", None), "a: en_r2 exige la clave de R2")
        self._falla(lambda f: f["a"].__setitem__("nota", 5), "a: nota debe ser texto")

    def test_indice_vacio_o_sin_fuentes(self):
        self.assertEqual(inv.errores({"fuentes": {}}), ["`fuentes` debe ser un objeto con al menos una entrada"])
        self.assertEqual(inv.errores({}), ["`fuentes` debe ser un objeto con al menos una entrada"])


class Recuento(unittest.TestCase):
    def test_copias_de_cada_estado(self):
        f = _sintetico()["fuentes"]
        self.assertEqual({n: inv.copias(ficha) for n, ficha in f.items()}, {"a": 1, "b": 2, "c": 1, "d": 1, "e": 2, "f": 0})

    def test_resumen_del_indice_sintetico_con_las_cuentas_hechas_a_mano(self):
        self.assertEqual(inv.resumen(_sintetico()), {
            "entradas": 6,
            "por_estado": {"en_r2": 2, "solo_release": 1, "solo_ordenador": 1, "pendiente_subir": 1, "pendiente_medir": 1},
            "sin_copia": 1,
            "una_sola_copia": 3,
            "una_sola_copia_por_estado": {"en_r2": 1, "solo_release": 1, "solo_ordenador": 1, "pendiente_subir": 0, "pendiente_medir": 0},
            "dos_o_mas_copias": 2,
            "sha256_nulo": 1,
        })


class LineaDeOrdenes(unittest.TestCase):
    def _ejecutar(self, datos: dict, *args: str):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "indice.json").write_text(json.dumps(datos), encoding="utf-8")
            salida, errores = io.StringIO(), io.StringIO()
            with redirect_stdout(salida), redirect_stderr(errores):
                rc = inv.main(["--raiz", d, "--indice", "indice.json", *args])
        return rc, salida.getvalue(), errores.getvalue()

    def test_comprobar_sale_con_cero_y_cuenta(self):
        rc, salida, errores = self._ejecutar(_sintetico(), "--comprobar")
        self.assertEqual((rc, errores), (0, ""))
        self.assertEqual(json.loads(salida)["una_sola_copia"], 3)

    def test_comprobar_sale_con_uno_ante_un_estado_inventado(self):
        datos = _sintetico()
        datos["fuentes"]["a"]["estado"] = "pendiente de subir"
        rc, _, errores = self._ejecutar(datos, "--comprobar")
        self.assertEqual(rc, 1)
        self.assertIn("::error::indice.json: a: estado 'pendiente de subir' fuera del conjunto", errores)
        rc, _, errores = self._ejecutar(datos)
        self.assertEqual(rc, 0)  # sin --comprobar solo avisa
        self.assertIn("::warning::", errores)


if __name__ == "__main__":
    unittest.main()
