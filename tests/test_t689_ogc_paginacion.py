# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: pruebas de la paginación OGC de las secciones censales (T-689)
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Paginación OGC con fallo cerrado
FECHA: 2026-12-02
ESTADO: candidato
FUNCIÓN: una página recortada del INE no puede perder secciones sin avisar.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import json
import unittest

import yaml
from pathlib import Path

from herramientas.adquirir_fuentes_oficiales import _collect_live_sections
from herramientas.resolver_fuentes_territorio import build_declaration

ROOT = Path(__file__).resolve().parents[1]


def _feat(n: int) -> dict:
    return {"properties": {"CPRO": "26", "CUSEC": f"26001{n:05d}", "CSEC": "001", "TIPO": "SECCIÓN"}}


def _pagina(feats, matched=None, siguiente=None) -> bytes:
    doc = {"type": "FeatureCollection", "features": feats}
    if matched is not None:
        doc["numberMatched"] = matched
        doc["numberReturned"] = len(feats)
    if siguiente:
        doc["links"] = [{"rel": "self", "href": "https://ine.test/p0"}, {"rel": "next", "href": siguiente}]
    return json.dumps(doc).encode()


class PaginacionOgc(unittest.TestCase):
    def setUp(self):
        self.d = build_declaration("La Rioja", 2025, source_year=2025)
        self.source = yaml.safe_load((ROOT / "fuentes/catalogo_oficial.yaml").read_text(encoding="utf-8"))["sources"]["secciones_censales"]
        self.prov = self.d["territory"]["territorial_codes"]

    def _recoger(self, fetcher):
        return _collect_live_sections(self.source, 2025, self.prov, fetcher)

    def test_pagina_recortada_sin_next_falla_cerrada(self):
        payload = _pagina([_feat(1), _feat(2)], matched=5)
        with self.assertRaisesRegex(ValueError, "OGC_RESPUESTA_INCOMPLETA"):
            self._recoger(lambda _url: payload)

    def test_dos_paginas_dan_el_conjunto_completo(self):
        pedidas = []
        p2 = "https://ine.test/p2"
        paginas = {p2: _pagina([_feat(3)], matched=3)}

        def fetcher(url):
            pedidas.append(url)
            return paginas.get(url) or _pagina([_feat(1), _feat(2)], matched=3, siguiente=p2)

        features, _, checks, _ = self._recoger(fetcher)
        self.assertEqual([f["properties"]["CUSEC"] for f in features], ["2600100001", "2600100002", "2600100003"])
        self.assertEqual(checks["sections"], 3)
        self.assertEqual(pedidas[1], p2)

    def test_siguiente_que_no_cierra_el_total_falla(self):
        p2 = "https://ine.test/p2"
        paginas = {p2: _pagina([_feat(3)], matched=9)}
        with self.assertRaisesRegex(ValueError, "OGC_RESPUESTA_INCOMPLETA"):
            self._recoger(lambda u: paginas.get(u) or _pagina([_feat(1)], matched=9, siguiente=p2))

    def test_enlace_next_en_bucle_falla(self):
        with self.assertRaisesRegex(ValueError, "OGC_RESPUESTA_INCOMPLETA"):
            self._recoger(lambda u: _pagina([_feat(1)], matched=9, siguiente=u))

    def test_sin_numbermatched_avisa_y_no_falla(self):
        payload = _pagina([_feat(1), _feat(2)])
        with self.assertLogs("herramientas.adquirir_fuentes_oficiales", level="WARNING") as cm:
            features, _, checks, _ = self._recoger(lambda _url: payload)
        self.assertEqual(len(features), 2)
        self.assertTrue(any("numberMatched" in m and "2" in m for m in cm.output))
        self.assertTrue(checks["ogc_avisos"])

    def test_numbermatched_igual_no_avisa(self):
        payload = _pagina([_feat(1), _feat(2)], matched=2)
        features, _, checks, _ = self._recoger(lambda _url: payload)
        self.assertEqual(len(features), 2)
        self.assertNotIn("ogc_avisos", checks)


if __name__ == "__main__":
    unittest.main()
