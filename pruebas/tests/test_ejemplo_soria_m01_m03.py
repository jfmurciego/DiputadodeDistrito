#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ejemplo ejecutable de Soria: M01 → M02 → M03 sobre los datos versionados de `motor/ejemplos/soria_2025/` (M-A2-07).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Soria reproducible con solo el repositorio
FECHA: 2026-12-18
ESTADO: candidato
QUÉ HACE: ejecuta los tres módulos DOS veces (en copias distintas del ejemplo y con PYTHONHASHSEED distinto) por su línea de
  órdenes y compara el CONTENIDO de lo que escriben con huellas literales. No compara el ZIP de M01: guarda la fecha del
  fichero temporal y sus bytes cambian entre ejecuciones (H-A2-02); se compara el GeoJSON de dentro. No usa red, R2 ni
  `motor/inputs/` (la comprobación contra las fuentes oficiales es `extraer_ejemplo.py verificar`, que no cabe en la CI).
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: sin un ejemplo ejecutable con datos versionados, un tercero no reproduce M01-M03 y un cambio involuntario en su salida
  no salta en ningún test (H-A2-01, H-A2-17).
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EJEMPLO = ROOT / "motor" / "ejemplos" / "soria_2025"
SCRIPTS = ("01_preparar_base_territorial.py", "02_construir_adyacencias.py", "03_construir_grafo.py")
CONTRATO = "contrato_soria_2025.yaml"
SALIDA = "salida"

# Huellas esperadas del CONTENIDO, escritas a mano. Los prefijos a3932bec…, 6d1aa485… y 5d05711b… los obtuvo antes la auditoría
# del 18-12 con otro extracto, otra máquina y otra ejecución; con ellos se comprobó que estos valores no salen del propio código.
GEOJSON_M01 = "5d05711bb7c8f27279a0ef27652fc6dd996f3347ff3dd37356f85d93743b2689"
ADYACENCIAS_M02 = "a3932bec759bea57f7467009fc9b0896ad7dc84c625eeda4bc58cac184bca5a9"
GRAFO_M03 = "6d1aa485d714904c467cf3645a7ab774925ffc8f207610ec558031baa436729d"
# Fuentes oficiales de las que sale el extracto (los de `motor/inputs/MANIFEST.sha256`).
SHA_SECCIONADO = "55c9da7e34d3bb3cb725400c35b58e72f4db2ea8321ef91237a89e708d2dbcc4"
SHA_PADRON = "91d3ff9a90bac1c06e26df97179daa325b65fa77c9209879d6a40333b17057f3"


def _cargar_extractor():
    spec = importlib.util.spec_from_file_location("extraer_ejemplo_soria", EJEMPLO / "extraer_ejemplo.py")
    modulo = importlib.util.module_from_spec(spec)
    previo, sys.dont_write_bytecode = sys.dont_write_bytecode, True  # que importarlo no deje un __pycache__ en el ejemplo
    try:
        spec.loader.exec_module(modulo)
    finally:
        sys.dont_write_bytecode = previo
    return modulo


def _sha(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def _listado(carpeta: Path) -> list[tuple[str, int]]:
    return sorted((p.relative_to(carpeta).as_posix(), p.stat().st_size) for p in carpeta.rglob("*")
                  if p.is_file() and "__pycache__" not in p.parts)


def _ejecutar(destino: Path, semilla: str) -> dict:
    """Copia el ejemplo a `destino`, corre M01→M03 con el contrato de la copia y devuelve el contenido de las salidas."""
    shutil.copytree(EJEMPLO, destino, ignore=shutil.ignore_patterns("extraer_ejemplo.py", "__pycache__", "README.md"))
    env = {**os.environ, "PYTHONHASHSEED": semilla, "PYTHONIOENCODING": "utf-8"}
    for script in SCRIPTS:
        p = subprocess.run([sys.executable, str(ROOT / "motor" / "modulos" / script), "--params", str(destino / CONTRATO)],
                           cwd=destino, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if p.returncode != 0:
            raise AssertionError(f"{script} (PYTHONHASHSEED={semilla}) terminó con {p.returncode}\n{p.stdout}\n{p.stderr}")
    salida = destino / SALIDA
    with zipfile.ZipFile(salida / "nac42_2025_m01_secciones_poblacion.geojson.zip") as z:
        miembros = z.namelist()
        geojson = z.read(miembros[0])
    return {
        "miembros_zip": miembros,
        "geojson": geojson,
        "adyacencias": (salida / "nac42_2025_m02_adyacencias.jsonl").read_bytes(),
        "grafo": (salida / "nac42_2025_m03_grafo.json").read_bytes(),
        "informe_m01": (salida / "nac42_2025_m01_informe.json").read_bytes(),
        "informe_m03": json.loads((salida / "nac42_2025_m03_informe.json").read_text(encoding="utf-8")),
    }


class EjemploSoriaM01M03(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.antes = _listado(EJEMPLO)
        cls._tmp = tempfile.TemporaryDirectory(prefix="ddd_test_soria_")
        base = Path(cls._tmp.name)
        cls.a = _ejecutar(base / "a", "1")
        cls.b = _ejecutar(base / "b", "2")

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_las_huellas_del_contenido_son_las_esperadas(self):
        self.assertEqual(_sha(self.a["geojson"]), GEOJSON_M01)
        self.assertEqual(_sha(self.a["adyacencias"]), ADYACENCIAS_M02)
        self.assertEqual(_sha(self.a["grafo"]), GRAFO_M03)
        # el informe de M01 NO se fija por huella: cambia con la versión de M01 y no es contenido del mapa (la determinación se prueba abajo)
        self.assertEqual(self.a["miembros_zip"], ["nac42_2025_m01_secciones_poblacion.geojson"])

    def test_dos_ejecuciones_con_semilla_de_hash_distinta_dan_lo_mismo(self):
        for clave in ("geojson", "adyacencias", "grafo", "informe_m01"):
            with self.subTest(clave=clave):
                self.assertEqual(_sha(self.a[clave]), _sha(self.b[clave]))
        a, b = dict(self.a["informe_m03"]), dict(self.b["informe_m03"])
        for informe in (a, b):  # la única diferencia admisible entre directorios: la ruta de salida que el informe cita
            informe.pop("out_graph_json")
        self.assertEqual(a, b)

    def test_el_grafo_de_soria_es_el_conocido(self):
        # 218 secciones, 90.183 habitantes en 2025 y un solo componente: las cifras de `source_baseline` del contrato real de
        # Soria (nac42), que M01-M03 no leen; 572 aristas, contrastadas por la auditoría con un cálculo independiente en shapely.
        grafo = json.loads(self.a["grafo"])
        self.assertEqual(len(grafo["nodes"]), 218)
        self.assertEqual(sum(n["pop"] for n in grafo["nodes"]), 90183)
        self.assertEqual(len(grafo["edges"]), 572)
        self.assertEqual({e["edge_type"] for e in grafo["edges"]}, {"geometric"})
        auditoria = self.a["informe_m03"]["global_component_audit"]
        self.assertEqual((auditoria["components"], auditoria["component_sizes"]), (1, [218]))
        self.assertEqual(self.a["informe_m03"]["isolated"], 0)

    def test_ejecutar_no_escribe_en_el_ejemplo(self):
        self.assertEqual(_listado(EJEMPLO), self.antes)
        self.assertFalse((EJEMPLO / SALIDA).exists())

    def test_el_extracto_coincide_con_su_procedencia(self):
        extractor = _cargar_extractor()
        self.assertEqual(extractor.comprobar_extracto(EJEMPLO / "datos"), [])
        procedencia = json.loads((EJEMPLO / "datos" / "procedencia.json").read_text(encoding="utf-8"))
        self.assertEqual(procedencia["fuentes"]["seccionado"]["sha256"], SHA_SECCIONADO)
        self.assertEqual(procedencia["fuentes"]["padron"]["sha256"], SHA_PADRON)
        self.assertEqual(extractor.FUENTES["seccionado"]["sha256"], SHA_SECCIONADO)
        self.assertEqual(extractor.FUENTES["padron"]["sha256"], SHA_PADRON)

    def test_el_readme_cita_las_huellas_y_los_comandos(self):
        readme = (EJEMPLO / "README.md").read_text(encoding="utf-8")
        for huella in (GEOJSON_M01, ADYACENCIAS_M02, GRAFO_M03, SHA_SECCIONADO, SHA_PADRON):
            self.assertIn(huella, readme)
        for orden in SCRIPTS:
            self.assertIn(f"motor/modulos/{orden} --params", readme)
        self.assertIn("extraer_ejemplo.py verificar", readme)


class ExtractorConDatosSinteticos(unittest.TestCase):
    """La lógica del extractor sobre fuentes de juguete (la CI no lleva `motor/inputs/`): qué copia y qué descarta."""

    def test_el_corte_del_shapefile_conserva_los_registros_de_la_provincia(self):
        import geopandas as gpd
        import pyogrio
        from shapely.geometry import box
        extractor = _cargar_extractor()
        with tempfile.TemporaryDirectory(prefix="ddd_test_corte_") as td:
            raiz = Path(td)
            ids = ["0100101001", "4200101001", "4200201001", "0200101001"]
            gpd.GeoDataFrame({"CUSEC": ids, "CPRO": [i[:2] for i in ids], "NMUN": ["A", "B", "C", "D"]},
                             geometry=[box(k, 0, k + 2, 1 + k) for k in range(4)], crs="EPSG:25830").to_file(raiz / "SECC_CE_20250101.shp")
            with zipfile.ZipFile(raiz / "fuente.zip", "w") as z:
                for sufijo in (".shp", ".shx", ".dbf", ".prj", ".cpg"):
                    z.write(raiz / f"SECC_CE_20250101{sufijo}", "carpeta/SECC_CE_20250101" + sufijo.replace(".cpg", ".CPG"))
            miembros, n = extractor.extraer_seccionado(raiz / "fuente.zip", "42")
            self.assertEqual(n, 2)
            for nombre, datos in miembros.items():
                (raiz / "corte").mkdir(exist_ok=True)
                (raiz / "corte" / nombre).write_bytes(datos)
            leido = pyogrio.read_dataframe(str(raiz / "corte" / "SECC_CE_20250101.shp"))
            self.assertEqual(leido["CUSEC"].tolist(), ["4200101001", "4200201001"])
            self.assertEqual(leido["NMUN"].tolist(), ["B", "C"])
            # GDAL orienta los anillos al escribir el shapefile: se compara la figura, no el orden de los vértices
            self.assertEqual([g.equals(c) for g, c in zip(leido.geometry, (box(1, 0, 3, 2), box(2, 0, 4, 3)))], [True, True])
            self.assertEqual(str(leido.crs), "EPSG:25830")

    def test_la_seleccion_del_padron_copia_filas_literales_de_las_secciones(self):
        extractor = _cargar_extractor()
        filas = [
            b"Total Nacional\t\t\t\tTotal\tTodas las edades\t2025\t49.128.297\r\n",
            b"Total Nacional\t42 Soria\t\t\tTotal\tTodas las edades\t2025\t90.183\r\n",
            b"Total Nacional\t42 Soria\t42001 Abejar\t\tTotal\tTodas las edades\t2025\t285\r\n",
            b"Total Nacional\t42 Soria\t42001 Abejar\t4200101001 Abejar secci\xc3\xb3n 01001\tTotal\tTodas las edades\t2025\t1.285\r\n",
            b"Total Nacional\t42 Soria\t42001 Abejar\t4200101001 Abejar secci\xc3\xb3n 01001\tTotal\tTodas las edades\t2024\t383\r\n",
            b"Total Nacional\t42 Soria\t42001 Abejar\t4200101001 Abejar secci\xc3\xb3n 01001\tTotal\tDe 0 a 4 a\xc3\xb1os\t2025\t4\r\n",
            b"Total Nacional\t42 Soria\t42001 Abejar\t4200101001 Abejar secci\xc3\xb3n 01001\tHombres\tTodas las edades\t2025\t150\r\n",
            b"Total Nacional\t02 Albacete\t02001 Abengibre\t0200101001 Abengibre secci\xc3\xb3n 01001\tTotal\tTodas las edades\t2025\t900\r\n",
        ]
        with tempfile.TemporaryDirectory(prefix="ddd_test_padron_") as td:
            ruta = Path(td) / "padron.zip"
            with zipfile.ZipFile(ruta, "w") as z:
                z.writestr("65034.csv", extractor.CABECERA_PADRON + b"".join(filas))
            csv, cuenta = extractor.extraer_padron(ruta, "65034.csv", "42")
        self.assertEqual(csv, extractor.CABECERA_PADRON + filas[3] + filas[4])
        self.assertEqual(cuenta, {"filas": 2, "secciones": 1, "poblacion_2025": 1285})


if __name__ == "__main__":
    unittest.main()
