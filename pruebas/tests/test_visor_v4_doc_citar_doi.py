#!/usr/bin/env python3
"""La página «Cómo citar» nombra los DOI reales de `doi_versiones.json` (auditoría 18-12: M-A6-05).

PROYECTO: Diputado de Distrito
PRUEBA: cada DOI de serie y de versión depositada en Zenodo real figura en `documentacion/documentacion_publica/docs/citar.md`; la página no dice «Pendiente»
  habiendo DOI y no cita DOI de prueba (sandbox, 10.5072).
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Cómo citar al día con los DOI registrados
FECHA: 2026-12-18
ESTADO: vigente
CAMBIOS: fichero nuevo.
MOTIVO: H-A6-15 (la página de cita decía «DOI (Zenodo). Pendiente…» cuando ya existían el DOI de la serie y el de la versión 1.1.0). Los casos de fallo usan
  textos y registros escritos aquí; los DOI esperados son literales (los de `CITATION.cff`, decididos por el propietario). Biblioteca estándar.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CITAR = ROOT / "documentacion/documentacion_publica/docs/citar.md"
REGISTRO = ROOT / "web/visor/v4/doi_versiones.json"
SERIE = "10.5281/zenodo.24093967"
VERSION_1_1_0 = "10.5281/zenodo.24983393"


def doi_reales(registro: dict) -> list[str]:
    """DOI de la serie y de cada versión depositada en el Zenodo real (los `entorno: prueba` son del sandbox y no se citan)."""
    out = [registro["serie"]["doi"]]
    for v in registro.get("versiones", []):
        if v.get("entorno") == "Zenodo":
            out += [v["doi"], v["concepto"]]
    return sorted(set(out))


def comprobar(texto: str, registro: dict) -> list[str]:
    errores = []
    reales = doi_reales(registro)
    for d in reales:
        if d not in texto:
            errores.append(f"CITAR_FALTA_DOI {d}")
    if reales and re.search(r"\bpendiente\b", texto, flags=re.I):
        errores.append("CITAR_PENDIENTE_CON_DOI: la página dice «Pendiente» y el registro ya trae DOI")
    for v in registro.get("versiones", []):
        if v.get("entorno") != "Zenodo" and v.get("doi") and v["doi"] in texto:
            errores.append(f"CITAR_DOI_DE_PRUEBA {v['doi']}")
    return errores


class CasosDeFallo(unittest.TestCase):
    REGISTRO = {"serie": {"doi": "10.5281/zenodo.1"}, "versiones": [
        {"version": "1.0.0", "entorno": "Zenodo", "doi": "10.5281/zenodo.2", "concepto": "10.5281/zenodo.1"},
        {"version": "1.1.0", "entorno": "prueba", "doi": "10.5072/zenodo.9", "concepto": "10.5072/zenodo.8"},
    ]}

    def test_pendiente_habiendo_doi_falla(self):
        errores = comprobar("**DOI (Zenodo).** *Pendiente: se añadirá aquí.*", self.REGISTRO)
        self.assertEqual(errores, ["CITAR_FALTA_DOI 10.5281/zenodo.1", "CITAR_FALTA_DOI 10.5281/zenodo.2",
                                   "CITAR_PENDIENTE_CON_DOI: la página dice «Pendiente» y el registro ya trae DOI"])

    def test_falta_el_doi_de_la_version(self):
        self.assertEqual(comprobar("serie 10.5281/zenodo.1", self.REGISTRO), ["CITAR_FALTA_DOI 10.5281/zenodo.2"])

    def test_cita_un_doi_de_prueba(self):
        errores = comprobar("10.5281/zenodo.1 y 10.5281/zenodo.2 y 10.5072/zenodo.9", self.REGISTRO)
        self.assertEqual(errores, ["CITAR_DOI_DE_PRUEBA 10.5072/zenodo.9"])

    def test_texto_completo_pasa(self):
        self.assertEqual(comprobar("serie 10.5281/zenodo.1, versión 10.5281/zenodo.2", self.REGISTRO), [])


class CitarReal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registro = json.loads(REGISTRO.read_text(encoding="utf-8"))
        cls.texto = CITAR.read_text(encoding="utf-8")

    def test_los_doi_del_registro_estan_en_la_pagina(self):
        self.assertEqual(comprobar(self.texto, self.registro), [])

    def test_doi_literales_de_la_serie_y_de_la_1_1_0(self):
        self.assertIn(SERIE, self.texto)
        self.assertIn(VERSION_1_1_0, self.texto)
        reales = doi_reales(self.registro)
        self.assertIn(SERIE, reales)
        self.assertIn(VERSION_1_1_0, reales)

    def test_los_doi_reales_son_de_zenodo_y_estan_en_citation_cff(self):
        cff = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
        for d in doi_reales(self.registro):
            self.assertRegex(d, r"^10\.5281/zenodo\.\d+$")
            self.assertIn(d, cff)


if __name__ == "__main__":
    unittest.main()
