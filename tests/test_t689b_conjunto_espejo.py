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

import copy
import hashlib
import json
import io
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from herramientas import adquirir_fuentes_oficiales as aq
from herramientas import espejo_ine_ogc as esp
from tests.test_fuentes_oficiales_preparacion import CATALOG, ROOT, SimulatedINE, declaration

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


def _canonico_independiente(datos: bytes) -> str:
    """Huella esperada con un serializador escrito aparte (no la función bajo prueba): JSON canónico sin timeStamp."""
    doc = json.loads(datos)
    doc.pop("timeStamp", None)
    return hashlib.sha256(json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


class AdquisicionRealConEspejo(unittest.TestCase):
    """`acquire()` sin fetcher (ruta real): el INE simulado entra solo por `live_fetch`; el índice tiene la forma real del espejo (`generar_indice`)."""

    def setUp(self):
        self._orig = (aq.live_fetch, aq.INDICE_ESPEJO, aq._descargar_asset)
        self.td = tempfile.TemporaryDirectory()
        self.root = Path(self.td.name)
        self.dec = copy.deepcopy(declaration("aut11"))
        self.ine = SimulatedINE(self.dec)
        aq.live_fetch = self.ine
        aq._descargar_asset = lambda *a, **k: None  # el release no tiene la pieza: va al INE en vivo

    def tearDown(self):
        aq.live_fetch, aq.INDICE_ESPEJO, aq._descargar_asset = self._orig
        self.td.cleanup()

    def indice(self, con_huellas=("06", "10"), alterar=None):
        doc = esp.generar_indice(2025)
        for pieza in doc["piezas"]:
            if pieza["cpro"] in con_huellas:
                datos = self.ine(pieza["url"])
                pieza["sha256"] = hashlib.sha256(datos).hexdigest()
                pieza["sha256_normalizado"] = _canonico_independiente(datos) if pieza["cpro"] != alterar else "0" * 64
        ruta = self.root / "indice.json"
        ruta.write_text(json.dumps(doc), encoding="utf-8")
        aq.INDICE_ESPEJO = ruta

    def adquirir(self):
        return aq.acquire(catalog=CATALOG, declaration=self.dec, evidence_dir=self.root / "ev", environment="test",
                          acquisition_mode="official_live", fetcher=None, root_dir=self.root)

    def test_caso_bueno_el_indice_real_cubre_las_provincias(self):
        self.indice()
        _, inventario, _, decision = self.adquirir()
        self.assertEqual(decision["decision"], "READY", decision)

    def test_huella_del_espejo_distinta_da_rojo(self):
        self.indice(alterar="10")
        _, _, _, decision = self.adquirir()
        self.assertNotEqual(decision["decision"], "READY")
        self.assertIn("OGC_CONJUNTO_HUELLA_DISTINTA", json.dumps(decision))

    def test_provincia_sin_pieza_con_huella_da_rojo(self):
        self.indice(con_huellas=("06",))
        _, _, _, decision = self.adquirir()
        self.assertNotEqual(decision["decision"], "READY")
        self.assertIn("OGC_PROVINCIA_SIN_ESPEJO", json.dumps(decision))

    def test_el_origen_de_poblacion_de_otra_edicion_sin_espejo_da_rojo(self):
        self.indice()  # el índice real solo trae la edición 2025
        self.dec["territory"]["population_year"] = 2024  # seccionado de origen 2024: URL Secciones_2024, que el espejo no tiene
        _, _, _, decision = self.adquirir()
        motivos = json.dumps(decision)
        self.assertNotEqual(decision["decision"], "READY")
        self.assertIn("OGC_PROVINCIA_SIN_ESPEJO", motivos)
        self.assertIn("Secciones_2024", motivos)


class HerramientasManuales(unittest.TestCase):
    """Las dos rutas «pendientes» de la tabla: recuperar_composicion_ine (OGC) y reagregacion_autonomicas (ZIP de seccionado)."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.root = Path(self.td.name)
        self._indice = aq.INDICE_ESPEJO

    def tearDown(self):
        aq.INDICE_ESPEJO = self._indice
        self.td.cleanup()

    def _con_indice(self, datos, cpro="06", normalizado=None):
        doc = esp.generar_indice(2025)
        for pieza in doc["piezas"]:
            if pieza["cpro"] == cpro:
                pieza["sha256"] = hashlib.sha256(datos).hexdigest()
                pieza["sha256_normalizado"] = normalizado or _canonico_independiente(datos)
        (self.root / "i.json").write_text(json.dumps(doc), encoding="utf-8")
        aq.INDICE_ESPEJO = self.root / "i.json"

    def test_recuperar_acepta_la_respuesta_con_huella_y_rechaza_la_alterada_o_sin_espejo(self):
        import herramientas.recuperar_composicion_ine as rec
        datos = json.dumps({"type": "FeatureCollection", "timeStamp": "T", "features": [_f(1)]}).encode()
        self._con_indice(datos)
        with mock.patch.object(rec.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(datos)):
            self.assertEqual(rec.bajar_secciones("06", 2025, None), datos)
            alterada = datos.replace(b"2600100001", b"2600100777")
            with mock.patch.object(rec.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(alterada)):
                with self.assertRaisesRegex(ValueError, "OGC_CONJUNTO_HUELLA_DISTINTA"):
                    rec.bajar_secciones("06", 2025, None)
            with self.assertRaisesRegex(ValueError, "OGC_PROVINCIA_SIN_ESPEJO"):
                rec.bajar_secciones("06", 2023, None)  # el índice no tiene la edición 2023

    def test_recuperar_tampoco_acepta_una_cache_alterada(self):
        import herramientas.recuperar_composicion_ine as rec
        datos = json.dumps({"type": "FeatureCollection", "features": [_f(1)]}).encode()
        self._con_indice(datos)
        (self.root / "secciones_2025_06.geojson").write_bytes(datos.replace(b"2600100001", b"2600100777"))
        with self.assertRaisesRegex(ValueError, "OGC_CONJUNTO_HUELLA_DISTINTA"):
            rec.bajar_secciones("06", 2025, self.root)

    def test_reagregacion_exige_el_sha256_medido_del_seccionado(self):
        import herramientas.reagregacion_autonomicas as rea
        z = self.root / "seccionado_2023.zip"
        z.write_bytes(b"zip de prueba")
        bueno = hashlib.sha256(b"zip de prueba").hexdigest()  # fuente independiente: sha256 del literal
        rea.verificar_seccionado_ine(2023, z, {"seccionado_2023.zip": {"sha256": bueno}})
        with self.assertRaisesRegex(SystemExit, "SECCIONADO_HUELLA_DISTINTA"):
            rea.verificar_seccionado_ine(2023, z, {"seccionado_2023.zip": {"sha256": "0" * 64}})
        with self.assertRaisesRegex(SystemExit, "SECCIONADO_SIN_HUELLA"):
            rea.verificar_seccionado_ine(2023, z, {"seccionado_2023.zip": {"sha256": None}})
        with self.assertRaisesRegex(SystemExit, "SECCIONADO_SIN_HUELLA"):
            rea.verificar_seccionado_ine(2023, z, {})

    def test_edicion_adicional_del_indice_tambien_cuenta(self):
        """T-683c: el índice con varias ediciones (`ediciones_adicionales`, un release por edición) verifica la 2023 como la 2025."""
        datos = json.dumps({"type": "FeatureCollection", "timeStamp": "T", "features": [_f(1)]}).encode()
        doc = esp.generar_indice(2025)
        extra = esp.generar_indice(2023)
        for pieza in extra["piezas"]:
            if pieza["cpro"] == "06":
                pieza["sha256"] = hashlib.sha256(datos).hexdigest()
                pieza["sha256_normalizado"] = _canonico_independiente(datos)
                url = pieza["url"]
        doc["ediciones_adicionales"] = [{"release_tag": "fuente-ine-ogc-secciones-2023", "piezas": extra["piezas"]}]
        (self.root / "i.json").write_text(json.dumps(doc), encoding="utf-8")
        aq.INDICE_ESPEJO = self.root / "i.json"
        aq.verificar_conjunto_con_espejo(url, [(url, datos)], "06")
        with self.assertRaisesRegex(ValueError, "OGC_CONJUNTO_HUELLA_DISTINTA"):
            aq.verificar_conjunto_con_espejo(url, [(url, datos.replace(b"2600100001", b"2600100777"))], "06")


if __name__ == "__main__":
    unittest.main()
