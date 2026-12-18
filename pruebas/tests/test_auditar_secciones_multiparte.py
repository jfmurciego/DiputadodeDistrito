#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: tests de `auditar_secciones_multiparte.py` — medición de secciones MultiPolygon por provincia (M-A2-13)
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Soria con datos versionados y casos sintéticos de geometría conocida
FECHA: 2026-12-18
ESTADO: candidato
QUÉ HACE: (1) cajas de 10 m con separaciones fijadas a mano (990 m, 10 m + 250 m → 261 m, partes que se tocan por un vértice → 0 m) y los
  recuentos que de ellas se deducen; (2) el extracto de Soria de `motor/ejemplos/soria_2025/datos/`: 218 secciones, 9 MultiPolygon y 227 partes, las
  cifras que midió la auditoría del 18-12 por su cuenta; (3) determinismo (dos ejecuciones y semillas de hash distintas, mismos bytes), filtro de
  provincias, rechazo de un CRS en grados y escritura atómica en `--salida`; (4) los textos del parche usan solo topónimos en español (regla del
  propietario: Baleares, no la forma en otra lengua). La herramienta solo mide: ninguna regla de contigüidad cambia.
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: M-A2-13. Baleares (46 de 674 secciones, 837 partes) y Madrid (15 de 4.518, 4.536 partes) se midieron con el seccionado nacional
  (`motor/inputs/seccionado_2025.zip`, sha256 55c9da7e…): la imagen de CI no lleva ese fichero y no se fijan aquí; están citadas en
  documentacion/MODULOS/M03_GRAFO_TERRITORIAL.md y en el registro. Con 218 secciones y 227 partes en 9 MultiPolygon, cada uno tiene
  exactamente 2 partes (209·1 + 9·2 = 227), cuenta que no usa el código de la herramienta.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import geopandas as gpd
from shapely.geometry import MultiPolygon, box

ROOT = Path(__file__).resolve().parents[2]
HERRAMIENTA = ROOT / "motor/herramientas/auditar_secciones_multiparte.py"
SORIA_ZIP = ROOT / "motor/ejemplos/soria_2025/datos/seccionado_soria_2025.zip"
_spec = importlib.util.spec_from_file_location("auditar_secciones_multiparte_p33", HERRAMIENTA)
H = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(H)


def _sintetico(destino: Path, crs="EPSG:25830") -> Path:
    """Cinco secciones en dos provincias, en metros. Valores esperados deducidos a mano (ver `ESPERADO`)."""
    filas = [
        ("0100000001", "01", box(0, 0, 10, 10)),                                                    # 1 parte
        ("0100000002", "01", MultiPolygon([box(100, 0, 110, 10), box(1100, 0, 1110, 10)])),         # 2 partes a 990 m (de x=110 a x=1100)
        ("0100000003", "01", MultiPolygon([box(0, 100, 1, 101), box(11, 100, 12, 101), box(262, 100, 263, 101)])),  # 3 partes: 10 m, 250 m y 261 m
        ("0200000001", "02", box(0, 0, 10, 10)),
        ("0200000002", "02", MultiPolygon([box(0, 0, 1, 1), box(1, 1, 2, 2)])),                      # 2 partes que se tocan en un vértice: 0 m
    ]
    gdf = gpd.GeoDataFrame({"CUSEC": [f[0] for f in filas], "CPRO": [f[1] for f in filas]}, geometry=[f[2] for f in filas], crs=crs)
    shp = destino / "SECC_PRUEBA.shp"
    gdf.to_file(shp)
    archivo = destino / "seccionado_prueba.zip"
    with zipfile.ZipFile(archivo, "w") as z:
        for hermano in sorted(destino.glob("SECC_PRUEBA.*")):
            z.write(hermano, hermano.name)
    return archivo


ESPERADO = {
    "01": {"secciones": 3, "multipolygon": 2, "partes": 6, "con_varias_partes": 2, "vacias": 0, "distancia_max_entre_partes_m": 990.0,
           "secciones_multiparte": [{"seccion": "0100000002", "partes": 2, "distancia_max_entre_partes_m": 990.0},
                                    {"seccion": "0100000003", "partes": 3, "distancia_max_entre_partes_m": 261.0}]},
    "02": {"secciones": 2, "multipolygon": 1, "partes": 3, "con_varias_partes": 1, "vacias": 0, "distancia_max_entre_partes_m": 0.0,
           "secciones_multiparte": [{"seccion": "0200000002", "partes": 2, "distancia_max_entre_partes_m": 0.0}]},
}


class MedidaSintetica(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory(prefix="ddd_test_multiparte_")
        cls.dir = Path(cls._td.name)
        cls.zip = _sintetico(cls.dir)

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def test_recuentos_y_distancias_de_las_cajas(self):
        informe = H.auditar(self.zip)
        self.assertEqual(informe["provincias"], ESPERADO)
        self.assertEqual(informe["total"], {"secciones": 5, "multipolygon": 3, "partes": 9, "con_varias_partes": 3})
        self.assertEqual((informe["esquema"], informe["crs"], informe["fuente"]["fichero"]), ("ddd.secciones-multiparte/1.0", "EPSG:25830", "seccionado_prueba.zip"))
        self.assertEqual(informe["fuente"]["miembro"], "SECC_PRUEBA.shp")
        self.assertEqual(informe["fuente"]["sha256"], H.sha256_fichero(self.zip))

    def test_filtro_de_provincias(self):
        informe = H.auditar(self.zip, provincias=["02"])
        self.assertEqual(list(informe["provincias"]), ["02"])
        self.assertEqual(informe["provincias"]["02"], ESPERADO["02"])
        self.assertEqual(informe["total"]["secciones"], 2)

    def test_la_salida_es_determinista_y_no_cita_rutas_absolutas(self):
        a = H.a_texto(H.auditar(self.zip))
        self.assertEqual(a, H.a_texto(H.auditar(self.zip)))
        salidas = []
        for semilla in ("1", "2"):
            p = subprocess.run([sys.executable, "-I", str(HERRAMIENTA), "--seccionado", str(self.zip)], capture_output=True, text=True,
                               encoding="utf-8", env={**os.environ, "PYTHONHASHSEED": semilla})
            self.assertEqual(p.returncode, 0, p.stderr)
            salidas.append(p.stdout)
        self.assertEqual(salidas[0], salidas[1])
        self.assertEqual(salidas[0], a)
        self.assertNotIn(str(self.dir), a)
        self.assertTrue(a.endswith("}\n"))

    def test_un_crs_en_grados_se_rechaza(self):
        with tempfile.TemporaryDirectory(prefix="ddd_test_multiparte_grados_") as td:
            archivo = _sintetico(Path(td), crs="EPSG:4326")
            p = subprocess.run([sys.executable, "-I", str(HERRAMIENTA), "--seccionado", str(archivo)], capture_output=True, text=True, encoding="utf-8")
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("CRS_NO_METRICO", p.stderr)
            self.assertEqual(p.stdout, "")

    def test_un_campo_ausente_o_un_zip_ambiguo_paran_con_un_mensaje(self):
        with self.assertRaisesRegex(SystemExit, "no tiene el campo 'REGION'"):
            H.auditar(self.zip, campo_provincia="REGION", provincias=None)
        with self.assertRaisesRegex(SystemExit, "no contiene 'otra.shp'"):
            H.auditar(self.zip, miembro="otra.shp")

    def test_salida_a_fichero_es_atomica(self):
        with tempfile.TemporaryDirectory(prefix="ddd_test_multiparte_salida_") as td:
            destino = Path(td) / "sub" / "medida.json"
            p = subprocess.run([sys.executable, "-I", str(HERRAMIENTA), "--seccionado", str(self.zip), "--provincias", "01,02", "--salida", str(destino)],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual((p.returncode, p.stdout), (0, ""), p.stderr)
            self.assertEqual(destino.read_text(encoding="utf-8"), H.a_texto(H.auditar(self.zip, provincias=["01", "02"])))
            self.assertEqual(sorted(x.name for x in destino.parent.iterdir()), ["medida.json"])


class SoriaConDatosVersionados(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.informe = H.auditar(SORIA_ZIP, provincias=["42"])

    def test_218_secciones_9_multipolygon_227_partes(self):
        # Cifras de la auditoría del 18-12 (medidas por su cuenta sobre el seccionado nacional): 9 de 218 secciones, 227 partes.
        soria = self.informe["provincias"]["42"]
        self.assertEqual((soria["secciones"], soria["multipolygon"], soria["partes"], soria["vacias"]), (218, 9, 227, 0))
        self.assertEqual(self.informe["total"], {"secciones": 218, "multipolygon": 9, "partes": 227, "con_varias_partes": 9})

    def test_cada_multipolygon_tiene_exactamente_dos_partes_y_las_distancias_son_no_negativas(self):
        # 227 partes − 218 secciones = 9 partes de más repartidas en 9 MultiPolygon: dos partes cada uno (cuenta hecha a mano).
        detalle = self.informe["provincias"]["42"]["secciones_multiparte"]
        self.assertEqual(len(detalle), 9)
        self.assertEqual({d["partes"] for d in detalle}, {2})
        self.assertEqual([d["seccion"] for d in detalle], sorted(d["seccion"] for d in detalle))
        self.assertTrue(all(d["seccion"].startswith("42") and len(d["seccion"]) == 10 and d["distancia_max_entre_partes_m"] >= 0 for d in detalle))
        self.assertEqual(self.informe["provincias"]["42"]["distancia_max_entre_partes_m"], max(d["distancia_max_entre_partes_m"] for d in detalle))

    def test_la_fuente_es_el_extracto_versionado(self):
        procedencia = json.loads((ROOT / "motor/ejemplos/soria_2025/datos/procedencia.json").read_text(encoding="utf-8"))
        esperado = procedencia["extracto"]["seccionado_soria_2025.zip"]["sha256"]
        self.assertEqual(self.informe["fuente"], {"fichero": "seccionado_soria_2025.zip", "miembro": "SECC_CE_20250101.shp", "sha256": esperado})

    def test_medir_no_escribe_en_el_repositorio(self):
        antes = sorted(p.relative_to(ROOT / "motor/ejemplos/soria_2025").as_posix() for p in (ROOT / "motor/ejemplos/soria_2025").rglob("*") if p.is_file())
        H.auditar(SORIA_ZIP)
        despues = sorted(p.relative_to(ROOT / "motor/ejemplos/soria_2025").as_posix() for p in (ROOT / "motor/ejemplos/soria_2025").rglob("*") if p.is_file())
        self.assertEqual(antes, [x for x in despues if "__pycache__" not in x])

    def test_la_documentacion_cita_la_herramienta_y_las_tres_medidas(self):
        doc = (ROOT / "documentacion/MODULOS/M03_GRAFO_TERRITORIAL.md").read_text(encoding="utf-8")
        self.assertIn("motor/herramientas/auditar_secciones_multiparte.py", doc)
        for cifra in ("9 de 218", "46 de 674", "15 de 4.518"):
            self.assertIn(cifra, doc)


class ToponimosEnEspanol(unittest.TestCase):
    """Regla del propietario: topónimos solo en español (Baleares, Mahón, Ciudadela, Ibiza, Gerona, Lérida, Alicante, Castellón, Valencia, Cataluña).
    Los patrones llevan una clase de caracteres para que este fichero no se detecte a sí mismo."""

    PROHIBIDOS = (r"Ill[e]s\s+Bal[e]ars", r"\bBal[e]ars\b", r"\bEiv[i]ssa\b", r"\bMa[ó]\b", r"\bCiut[a]della\b", r"\bGir[o]na\b", r"\bLl[e]ida\b",
                  r"\bBizk[a]ia\b", r"\bGipu[z]koa\b", r"\bDon[o]stia\b", r"\bAlac[a]nt\b", r"\bCastell[ó]\b", r"\bVal[è]ncia\b", r"\bCatal[u]nya\b")
    # Ficheros que el parche añade o edita y que llevan texto (no las copias legacy, que son bytes de versiones anteriores).
    FICHEROS = (
        "motor/ddd_core/escritura_atomica.py", "motor/herramientas/auditar_secciones_multiparte.py", "motor/herramientas/calcular_clave_preparacion.py",
        "motor/modulos/01_preparar_base_territorial.py", "motor/modulos/02_construir_adyacencias.py", "motor/modulos/03_construir_grafo.py",
        "documentacion/MODULOS/M01_BASE_TERRITORIAL.md", "documentacion/MODULOS/M02_ADYACENCIAS.md", "documentacion/MODULOS/M03_GRAFO_TERRITORIAL.md",
        "documentacion/registro/2026-12-18_auditoria-m01-m03-atomico-multiparte.md",
        "pruebas/tests/test_m01_m03_escritura_atomica.py", "pruebas/tests/test_clave_preparacion_cierre.py", "pruebas/tests/test_auditar_secciones_multiparte.py",
    )

    def hallazgos(self, texto: str) -> list[str]:
        return [m.group(0) for patron in self.PROHIBIDOS for m in re.finditer(patron, texto)]

    def test_los_patrones_detectan_las_formas_prohibidas_y_dejan_pasar_las_espanolas(self):
        for malo in ("Il" + "les Ba" + "lears", "Ba" + "lears", "Eiv" + "issa", "Ma" + "ó", "Ciut" + "adella", "Gir" + "ona", "Lle" + "ida",
                     "Bizk" + "aia", "Gipuz" + "koa", "Don" + "ostia", "Alac" + "ant", "Castell" + "ó", "Val" + "ència", "Catal" + "unya"):
            self.assertTrue(self.hallazgos(f"las cifras de {malo}, y más."), malo)
        for bueno in ("Baleares", "Mahón", "Ciudadela", "Ibiza", "Gerona", "Lérida", "Vizcaya", "Guipúzcoa", "San Sebastián", "Alicante", "Castellón",
                      "Valencia", "Cataluña", "Madrid", "Soria"):
            self.assertEqual(self.hallazgos(f"las cifras de {bueno}, y más."), [], bueno)

    def test_ningun_texto_del_parche_usa_un_toponimo_que_no_sea_espanol(self):
        encontrados = {}
        for rel in self.FICHEROS:
            hallados = self.hallazgos((ROOT / rel).read_text(encoding="utf-8"))
            if hallados:
                encontrados[rel] = hallados
        self.assertEqual(encontrados, {})

    def test_la_documentacion_cita_baleares_con_la_cifra_medida(self):
        doc = (ROOT / "documentacion/MODULOS/M03_GRAFO_TERRITORIAL.md").read_text(encoding="utf-8")
        self.assertRegex(doc, r"Baleares \(46 de 674")


if __name__ == "__main__":
    unittest.main()
