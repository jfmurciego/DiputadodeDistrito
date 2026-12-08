#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba del catálogo veraz y de las licencias de fuentes (T-530, E-7 y E-8)
VERSIÓN: 1.5.0 · FECHA: 2026-12-08 · ESTADO: candidato
CAMBIOS: 1.5.0 (T-771): 874 fuentes, 851 sin acreditar (215 rutas de data/autonomikoak del Observatorio). 1.4.0 (T-747h): 659 fuentes, 636 sin acreditar (cinco fuentes oficiales de autonómicas). 1.3.1 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t530_catalogo_licencias_v1.4.0_20261208.py
ANTERIOR (1.4.0): archivo/legacy/tests/test_t530_catalogo_licencias_v1.3.1_20261208.py
ANTERIOR (1.3.1): archivo/legacy/tests/test_t530_catalogo_licencias_v1.3.0_20261207.py
CAMBIOS: 1.3.0 (T-599): 654 fuentes, 631 sin acreditar (padrón 29005 del INE). 1.2.0 (T-664): 653 fuentes, 630 sin acreditar (cartografía del Censo 2011). 1.1.0 (T-605): 652 fuentes, 23 acreditadas (callejero del INE). 1.0.0: fichero nuevo.
ANTERIOR (1.3.0): archivo/legacy/tests/test_t530_catalogo_licencias_v1.2.0_20261202.py
FUNCIÓN: E-7: el catálogo del repositorio no da avisos SIN_COPIA_R2 y avisa si se quita del índice de R2 la copia de un producto.
  E-8: las 654 fuentes llevan licencia; los totales (23 acreditadas, 631 sin acreditar) son literales contados a mano por proveedor
  (Interior 1, seccionado INE 17, Xunta 4, callejero INE 1; Observatorio 625, 5 tablas estadísticas (la 29005 entre ellas) y la cartografía del Censo 2011 del INE, sin acreditar).
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import catalogo_procedencia as cp  # noqa: E402
import licencias_fuentes as lf  # noqa: E402


def raiz_con_entradas(tmp: Path) -> Path:
    (tmp / "motor").mkdir()  # T-754: árbol como el del repositorio (lo del motor bajo motor/)
    for rel in cp.ENTRADAS.values():
        destino = cp._fisica(tmp, rel)
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(cp._fisica(ROOT, rel), destino)
    return tmp


class CatalogoVeraz(unittest.TestCase):
    def test_sin_avisos_falsos_de_copia_r2(self):
        cat = cp.generar(ROOT)
        self.assertEqual([i for i in cat["incoherencias"] if i["codigo"] == "SIN_COPIA_R2"], [])

    def test_quitar_la_copia_del_indice_hace_avisar(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = raiz_con_entradas(Path(d))
            ruta = cp._fisica(raiz, cp.ENTRADAS["r2"])
            idx = json.loads(ruta.read_text(encoding="utf-8"))
            # aut01 es «andalucia» en la ruta vieja: se quitan las copias de las dos rutas
            claves = [k for k, v in idx["artefactos"].items() if v["territorio"] in ("aut01", "andalucia")]
            self.assertTrue(claves)
            for k in claves:
                del idx["artefactos"][k]
            ruta.write_text(json.dumps(idx), encoding="utf-8")
            avisos = [i for i in cp.generar(raiz)["incoherencias"] if i["codigo"] == "SIN_COPIA_R2" and i["territorio"] == "aut01"]
            self.assertTrue(avisos)


class LicenciasFuentes(unittest.TestCase):
    FUENTES = json.loads((ROOT / "motor/orchestracion/fuentes_r2.json").read_text(encoding="utf-8"))["fuentes"]

    def test_651_con_licencia_y_conteo_por_estado(self):
        r = lf.resumen({"fuentes": self.FUENTES})
        self.assertEqual(r, {"fuentes": 874, "acreditadas": 23, "sin_acreditar": 851, "sin_campo": 0})

    def test_acreditada_cita_fuente_y_sin_acreditar_no_inventa_texto(self):
        for nombre, f in self.FUENTES.items():
            lic = f["licencia"]
            if lic["estado"] == "acreditada":
                # T-754: la fuente es del motor (relativa a motor/) o de fuera (docs/, datos/fuentes)
                self.assertTrue(lic["texto"] and ((ROOT / "motor" / lic["fuente"]).exists() or (ROOT / lic["fuente"]).exists()), nombre)
            else:
                self.assertEqual(lic["estado"], "sin acreditar", nombre)
                self.assertNotIn("texto", lic, nombre)

    def test_literales_por_proveedor(self):
        self.assertIn("CC BY 4.0", self.FUENTES["02202307_MESA.zip"]["licencia"]["texto"])
        self.assertEqual(self.FUENTES["seccionado_2023.zip"]["licencia"]["texto"], "CC BY 4.0")
        self.assertEqual(self.FUENTES["galicia_parlamento_2024_lugo_mesas.csv"]["licencia"]["estado"], "acreditada")
        self.assertEqual(self.FUENTES["30832.csv"]["licencia"]["estado"], "sin acreditar")
        self.assertEqual(self.FUENTES["nazioenbehatokia/data/201111/sekzioa/01.json"]["licencia"]["estado"], "sin acreditar")

    def test_indice_al_dia_y_frases_de_acreditacion_presentes(self):
        self.assertEqual(lf.main(["--comprobar"]), 0)
        self.assertEqual(lf.evidencias(ROOT), [])

    def test_comprobar_falla_si_la_frase_ya_no_consta(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            for rel in (lf.INDICE, lf.TABLA, "motor/" + lf.CONTRATOS):  # T-754: CONTRATOS es relativa a motor/
                (raiz / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(ROOT / rel, raiz / rel)
            (raiz / lf.TABLA).write_text("sin licencias", encoding="utf-8")
            self.assertEqual(lf.main(["--raiz", d, "--comprobar"]), 1)


if __name__ == "__main__":
    unittest.main()
