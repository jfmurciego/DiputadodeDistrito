# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: pruebas de la huella del conjunto de páginas OGC del INE (T-689b)
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Ninguna página del INE entra sin huella
FECHA: 2026-12-03
ESTADO: candidato
FUNCIÓN: una adquisición en vivo del INE debe dar, junta, la huella normalizada de la provincia en el espejo; si no, rojo con su motivo.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import json
import unittest

from herramientas import adquirir_fuentes_oficiales as aq

URL = "https://www.ine.es/geoserver/ogc/features/v1/x/items?CPRO=26"
P2 = "https://www.ine.es/geoserver/ogc/features/v1/x/items?CPRO=26&offset=2"


def _f(n):
    return {"type": "Feature", "properties": {"CPRO": "26", "CUSEC": f"26001{n:05d}"}}


# Respuesta completa del espejo (una sola página) y su huella, fijada como literal (sha256 del JSON canónico sin timeStamp,
# calculado aparte con `python -c` sobre este mismo texto; no se recalcula con el código bajo prueba).
COMPLETA = json.dumps({"type": "FeatureCollection", "timeStamp": "T0", "numberMatched": 3, "numberReturned": 3,
                       "links": [{"rel": "self", "href": URL}], "features": [_f(1), _f(2), _f(3)]}).encode()
HUELLA = "87a7eb6db5bf785751a168f3ee664356056b1984cb311a32d5d6ea2fe6d7bf85"


def _indice(huella=HUELLA):
    return {"repositorio": "o/r", "release_tag": "t", "piezas": {URL: {"asset": "secciones_2025_26.geojson", "sha256": "x", "sha256_normalizado": huella}}}


def _paginadas():
    p1 = json.dumps({"type": "FeatureCollection", "timeStamp": "T1", "numberMatched": 3, "numberReturned": 2,
                     "links": [{"rel": "self", "href": URL}, {"rel": "next", "href": P2}], "features": [_f(1), _f(2)]}).encode()
    p2 = json.dumps({"type": "FeatureCollection", "timeStamp": "T2", "numberMatched": 3, "numberReturned": 1,
                     "links": [{"rel": "self", "href": P2}], "features": [_f(3)]}).encode()
    return [(URL, p1), (P2, p2)]


class ConjuntoContraEspejo(unittest.TestCase):
    def verificar(self, paginas, indice):
        aq.verificar_conjunto_con_espejo(URL, paginas, "26", indice=indice)

    def test_una_pagina_igual_al_espejo_pasa_aunque_cambie_el_timestamp(self):
        self.verificar([(URL, COMPLETA.replace(b'"T0"', b'"T9"'))], _indice())

    def test_dos_paginas_que_juntas_son_la_provincia_pasan(self):
        self.verificar(_paginadas(), _indice())

    def test_pagina_alterada_da_rojo(self):
        paginas = _paginadas()
        paginas[1] = (P2, paginas[1][1].replace(b"2600100003", b"2600100999"))
        with self.assertRaisesRegex(ValueError, "OGC_CONJUNTO_HUELLA_DISTINTA.*CPRO=26"):
            self.verificar(paginas, _indice())

    def test_pagina_perdida_da_rojo(self):
        with self.assertRaisesRegex(ValueError, "OGC_CONJUNTO_HUELLA_DISTINTA"):
            self.verificar(_paginadas()[:1], _indice())

    def test_provincia_sin_espejo_da_rojo(self):
        with self.assertRaisesRegex(ValueError, "OGC_PROVINCIA_SIN_ESPEJO.*CPRO=26"):
            self.verificar([(URL, COMPLETA)], {"repositorio": "o/r", "release_tag": "t", "piezas": {}})

    def test_provincia_sin_huella_normalizada_da_rojo(self):
        with self.assertRaisesRegex(ValueError, "OGC_PROVINCIA_SIN_ESPEJO"):
            self.verificar([(URL, COMPLETA)], _indice(huella=None))

    def test_integrado_en_la_lectura_de_paginas(self):
        pag = dict(_paginadas())
        ok = aq._leer_paginas_ogc(URL, lambda u: pag[u], "26", verificar=lambda u, p, c: aq.verificar_conjunto_con_espejo(u, p, c, indice=_indice()))
        self.assertEqual(len(ok[0]), 3)
        with self.assertRaisesRegex(ValueError, "OGC_PROVINCIA_SIN_ESPEJO"):
            aq._leer_paginas_ogc(URL, lambda u: pag[u], "26", verificar=lambda u, p, c: aq.verificar_conjunto_con_espejo(u, p, c, indice={"piezas": {}}))

    def test_fetch_vivo_no_compara_la_pagina_suelta_con_la_huella_normalizada(self):
        orig = aq.live_fetch
        try:
            aq.live_fetch = lambda u: b"pagina 1 de varias"
            self.assertEqual(aq.fetch_con_espejo(URL, indice={**_indice(), "piezas": {URL: {"asset": "a", "sha256": "", "sha256_normalizado": HUELLA}}}), b"pagina 1 de varias")
        finally:
            aq.live_fetch = orig


if __name__ == "__main__":
    unittest.main()
