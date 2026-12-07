# -*- coding: utf-8 -*-
"""Las claves de R2 NO cambian con la mudanza de `fuentes/` y `publicado/` (T-750b, D-295).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Claves de R2 fijas
FECHA: 2026-12-07
ESTADO: candidato
CAMBIOS: fichero nuevo.
MOTIVO: `fuentes/` y `publicado/` son también raíces de claves de R2 (`rutas_r2`, `espejo_fuente_oficial`, `podar_r2`, `subir_fuentes_r2`): la mudanza de las
  carpetas locales a `datos/fuentes/` y `datos/publicado/` no puede tocar una sola clave. Los valores esperados salen de `origin/main` antes de la mudanza.
ANTERIOR: ninguna (fichero nuevo)
"""
import json
import unittest
from pathlib import Path

from herramientas import espejo_fuente_oficial as espejo
from herramientas import podar_r2, rutas_r2, subir_fuentes_r2

RAIZ = Path(__file__).resolve().parents[1]
RAICES_R2 = ("fuentes/", "mapas/", "interno/", "arc-e/", "arc-p/", "web/actual/", "publicado/")
# Punteros LOCALES (rutas del repositorio, no claves) que empiezan por `fuentes/` en `motor/orchestracion/*.json` antes de la mudanza.
LOCALES = {"fuentes/observatorio_autonomicas/iturriak.html", "fuentes/catalogo_oficial.yaml"}  # mudanza:sitio (punteros locales ANTIGUOS: ya no son claves ni rutas)


def _cadenas(x, res):
    if isinstance(x, dict):
        for k, v in x.items():
            _cadenas(k, res)
            _cadenas(v, res)
    elif isinstance(x, list):
        for v in x:
            _cadenas(v, res)
    elif isinstance(x, str) and x.startswith(RAICES_R2) and x not in LOCALES:
        res.append(x)


CAMPOS_DE_CLAVE = ("clave", "clave_r2", "key", "r2_key", "prefijo", "prefijos_r2")


def _claves_con_datos(x, res, campo=None):
    """Valores bajo un campo de clave de R2 que empiezan por `datos/` (la carpeta local no puede ser parte de una clave)."""
    if isinstance(x, dict):
        for k, v in x.items():
            _claves_con_datos(v, res, k if k in CAMPOS_DE_CLAVE else None)
    elif isinstance(x, list):
        for v in x:
            _claves_con_datos(v, res, campo)
    elif isinstance(x, str) and campo and x.startswith("datos/"):
        res.append(x)


class ClavesR2(unittest.TestCase):
    def test_raices_y_protecciones(self):
        self.assertEqual(rutas_r2.RAICES, ('fuentes/', 'mapas/', 'interno/'))
        self.assertEqual(espejo.RAICES, ('fuentes', 'fuentes-archivadas'))
        self.assertEqual(podar_r2.PROTEGIDAS, ('fuentes/', 'interno/', 'mapas/'))
        self.assertEqual(subir_fuentes_r2.PREFIJOS_CLAVE, ('fuentes/', 'arc-e/fuentes/'))

    def test_claves_compuestas(self):
        self.assertEqual(rutas_r2.ruta_fuente("ine", "2023", "x.zip"), 'fuentes/ine/2023/x.zip')
        self.assertEqual(rutas_r2.ruta_fuente("gobierno-vasco", None, "a.json"), 'fuentes/gobierno-vasco/a.json')
        self.assertEqual(rutas_r2.ruta_estado("nac01", "ddd-state-1-M06.zip", "publicado"), 'interno/estados/nacionales/alava/publicado/minimo-m06.zip')
        self.assertEqual(rutas_r2.ruta_estado("nac01", "ddd-state-1-M06.zip"), 'interno/estados/nacionales/alava/ultimo/minimo-m06.zip')
        self.assertEqual(rutas_r2.ruta_paquete_p10("nac01", "2025"), 'fuentes/por-territorio/nacionales/alava/2025/paquete.zip')
        self.assertEqual(rutas_r2.ruta_mapa("nac01", "mapa.geojson", "2023-07"), 'mapas/nacionales/congreso-2023/alava/mapa.geojson')
        self.assertEqual(espejo.clave_r2("ine", 2023, "x.zip"), 'fuentes/ine/2023/x.zip')
        self.assertEqual(espejo.clave_r2("ine", 2023, "x.zip", "fuentes-archivadas"), 'fuentes-archivadas/ine/2023/x.zip')

    def test_ninguna_clave_lleva_datos(self):
        for clave in (rutas_r2.ruta_fuente("ine", "2023", "x.zip"), rutas_r2.ruta_estado("nac01", "ddd-state-1-M06.zip", "publicado"),
                      espejo.clave_r2("ine", 2023, "x.zip")):
            self.assertFalse(clave.startswith("datos/"), clave)
            self.assertNotIn("datos/fuentes", clave)
            self.assertNotIn("datos/publicado", clave)

    def test_ningun_inventario_de_r2_lleva_la_carpeta_local_en_una_clave(self):
        """Invariante (sin fotos de ficheros vivos, T-728): en los inventarios de R2 de `motor/orchestracion/`, ningún valor bajo una clave de R2
        (`clave`, `clave_r2`, `key`, `r2_key`, `prefijo`, `prefijos_r2`) empieza por `datos/`: las claves nunca llevan la carpeta local."""
        res = []
        for f in sorted((RAIZ / "motor/orchestracion").glob("*.json")):
            _claves_con_datos(json.loads(f.read_text(encoding="utf-8")), res)
        self.assertEqual(res, [])
        solo_claves = []
        for f in sorted((RAIZ / "motor/orchestracion").glob("*.json")):
            _cadenas(json.loads(f.read_text(encoding="utf-8")), solo_claves)
        self.assertTrue(solo_claves, "sin claves de R2 en los inventarios: ¿se movió algo?")

    def test_control_negativo_de_las_claves(self):
        """Una clave que lleva la carpeta local SÍ se detecta (la mitad negativa no es vacua)."""
        res = []
        _claves_con_datos({"a": [{"clave": "datos/fuentes/ine/2023/x.zip"}, {"clave": "fuentes/ine/2023/x.zip"}],
                           "prefijos_r2": ["datos/publicado/x/"], "licencia": {"fuente": "datos/fuentes/observatorio_autonomicas/iturriak.html"}}, res)
        self.assertEqual(sorted(res), ["datos/fuentes/ine/2023/x.zip", "datos/publicado/x/"])


if __name__ == "__main__":
    unittest.main()
