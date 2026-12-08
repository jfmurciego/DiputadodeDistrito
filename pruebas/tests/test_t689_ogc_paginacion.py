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

from herramientas.adquirir_fuentes_oficiales import _collect_live_sections, _leer_paginas_ogc
from herramientas.resolver_fuentes_territorio import build_declaration

ROOT = Path(__file__).resolve().parents[2]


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
        self.source = yaml.safe_load((ROOT / "datos/fuentes/catalogo_oficial.yaml").read_text(encoding="utf-8"))["sources"]["secciones_censales"]
        self.prov = self.d["territory"]["territorial_codes"]

    def _recoger(self, fetcher):
        return _collect_live_sections(self.source, 2025, self.prov, fetcher)

    def test_pagina_recortada_sin_next_falla_cerrada(self):
        payload = _pagina([_feat(1), _feat(2)], matched=5)
        with self.assertRaisesRegex(ValueError, "OGC_RESPUESTA_INCOMPLETA"):
            self._recoger(lambda _url: payload)

    def test_dos_paginas_dan_el_conjunto_completo(self):
        pedidas = []

        def fetcher(url):
            pedidas.append(url)
            if url.endswith("/p2"):
                return _pagina([_feat(3)], matched=3)
            return _pagina([_feat(1), _feat(2)], matched=3, siguiente="/p2")

        features, _, checks, _ = self._recoger(fetcher)
        self.assertEqual([f["properties"]["CUSEC"] for f in features], ["2600100001", "2600100002", "2600100003"])
        self.assertEqual(checks["sections"], 3)
        self.assertTrue(pedidas[1].endswith("/p2"))

    def test_next_a_otro_host_o_http_falla(self):
        for destino in ("https://otro.test/p2", "http://ine.test/p2"):
            with self.subTest(destino=destino):
                url0 = {}

                def fetcher(u, destino=destino):
                    url0.setdefault("u", u)
                    return _pagina([_feat(1)], matched=2, siguiente=destino)

                # el host base real es el del catálogo; el next apunta a otro host o a http
                with self.assertRaisesRegex(ValueError, "OGC_RESPUESTA_INCOMPLETA.*https del mismo host"):
                    self._recoger(fetcher)

    def test_paginas_siguientes_van_a_official_urls(self):
        base = {}

        def fetcher(u):
            if not base:
                base["u"] = u
                return _pagina([_feat(1)], matched=2, siguiente="/p2")
            return _pagina([_feat(2)], matched=2)

        _, urls, _, _ = self._recoger(fetcher)
        self.assertEqual(len(urls), 2)
        self.assertEqual(urls[1].split("/p2")[0], base["u"].split("/", 3)[0] + "//" + base["u"].split("/")[2])
        self.assertTrue(urls[1].endswith("/p2"))

    def test_presupuesto_de_paginacion_agotado_falla(self):
        t = iter([0, 0, 1000, 1000, 1000])
        base = "https://ine.test/p1"

        def fetcher(u):
            return _pagina([_feat(1)], matched=9, siguiente="https://ine.test/p2")

        with self.assertRaisesRegex(ValueError, "OGC_RESPUESTA_INCOMPLETA.*presupuesto"):
            _leer_paginas_ogc(base, fetcher, "26", reloj=lambda: next(t), presupuesto=900)

    def test_siguiente_que_no_cierra_el_total_falla(self):
        def fetcher(u):
            if u.endswith("/p2"):
                return _pagina([_feat(3)], matched=9)
            return _pagina([_feat(1)], matched=9, siguiente="/p2")

        with self.assertRaisesRegex(ValueError, "OGC_RESPUESTA_INCOMPLETA"):
            self._recoger(fetcher)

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
