"""PROYECTO: Diputado de Distrito
PRUEBA: M06 7.2.6 (auditoría 2026-12-18): ZIP determinista, estado estructural honesto (`checks_run`) y aviso de tolerancia.
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: M-A4CERT-06 (el ZIP de M06 llevaba la hora del fichero: dos ejecuciones con las mismas entradas daban sha256 distintos),
  M-A4CERT-16 (`structural_status: "PASS"` era un literal que afirmaba más de lo que M06 comprueba) y M-A4CERT-15 (la tolerancia
  objetivo solo constaba como contador). Los valores esperados son literales o se leen del ZIP con `zipfile`, no se recalculan como el código.
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import geopandas as gpd
import yaml
from shapely.geometry import Polygon, box

ROOT = Path(__file__).resolve().parents[2]
M06 = ROOT / "motor/modulos" / "06_consolidar_distritos.py"
ESTADO = ROOT / "motor/herramientas" / "estado_produccion.py"
ESPERA_ZIP = 2.2  # la fecha de un ZIP tiene resolución de 2 s: con menos, el fallo antiguo no se vería


def cargar_m06():
    spec = importlib.util.spec_from_file_location("ddd_m06_zip_estado_tolerancia", M06)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def escribir_entrada(path: Path, secciones, geometrias=None):
    """secciones: lista de (id, distrito, población, provincia). Una caja de lado 1 por sección, en fila."""
    n = len(secciones)
    gdf = gpd.GeoDataFrame(
        {
            "CUSEC_KEY": [s[0] for s in secciones],
            "district_id": [s[1] for s in secciones],
            "POP_2025": [s[2] for s in secciones],
            "CPRO": [s[3] for s in secciones],
            "NPRO": ["Sintética"] * n,
            "CUMUN": [f"{s[3]}{i:03d}" for i, s in enumerate(secciones)],
            "NMUN": [f"M{i}" for i in range(n)],
            "CUDIS": ["01"] * n,
        },
        geometry=geometrias or [box(i, 0, i + 1, 1) for i in range(n)],
        crs="EPSG:4326",
    )
    miembro = path.with_suffix("")
    gdf.to_file(miembro, driver="GeoJSON")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(miembro, arcname="entrada.geojson")
    miembro.unlink()


def contrato(raiz: Path, entrada: Path, *, k: int, tolerancia=0.10, esperado=True, una_provincia=True):
    return {
        "meta": {"run_name": "m06-auditoria", "year": 2025},
        "io": {"project_root": {"path": str(raiz)}},
        "modulos": {
            "modulo_06_consolidar_distritos": {
                "in_geojson": str(entrada),
                "id_field": "CUSEC_KEY",
                "district_field": "district_id",
                "pop_field": "POP_2025",
                "province_field": "CPRO",
                "province_name_field": "NPRO",
                "municipality_field": "CUMUN",
                "municipality_name_field": "NMUN",
                "cudis_field": "CUDIS",
                "metric_crs": "EPSG:3035",
                "expected_districts": k if esperado else 0,
                "strict_expected_k": True,
                "out_summary_csv": str(raiz / "summary.csv"),
                "out_catalog_csv": str(raiz / "catalog.csv"),
                "out_composition_csv": str(raiz / "composition.csv"),
                "out_geojson": str(raiz / "sections.geojson.zip"),
                "out_district_geojson": str(raiz / "districts.geojson.zip"),
                "out_diagnostic_json": str(raiz / "diagnostic.json"),
            }
        },
        "validation": {
            "expected_districts": k,
            "population_floor_ratio": 0.50,
            "population_cap_ratio": 1.50,
            "target_tolerance_ratio": tolerancia,
            "province_districts": {"01": k},
            "province_field": "CPRO",
            "municipality_field": "CUMUN",
            "require_single_province_per_district": una_provincia,
        },
    }


def ejecutar_m06(modulo, raiz: Path, secciones, *, k=None, geometrias=None, **opciones):
    """Ejecuta `main()` en proceso sobre `raiz` y devuelve el diagnóstico (lanza lo que lance M06)."""
    raiz.mkdir(parents=True, exist_ok=True)
    entrada = raiz / "m05.geojson.zip"
    escribir_entrada(entrada, secciones, geometrias)
    params = raiz / "params.yaml"
    k = k if k is not None else len({s[1] for s in secciones})
    params.write_text(yaml.safe_dump(contrato(raiz, entrada, k=k, **opciones), sort_keys=False), encoding="utf-8")
    with mock.patch.object(sys, "argv", ["06_consolidar_distritos.py", "--params", str(params)]), \
            contextlib.redirect_stdout(io.StringIO()) as salida:
        modulo.main()
    diagnostico = json.loads((raiz / "diagnostic.json").read_text(encoding="utf-8"))
    return diagnostico, salida.getvalue()


def sha_zip(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def geojson_interno(path: Path) -> bytes:
    with zipfile.ZipFile(path) as z:
        (miembro,) = z.namelist()
        return z.read(miembro)


# cuatro distritos de una sección (id, distrito, población, provincia): objetivo 100; 75 y 125 quedan a ±25 %
CUATRO_CON_DOS_FUERA = [("0100100001", 1, 100, "01"), ("0100100002", 2, 100, "01"),
                        ("0100100003", 3, 75, "01"), ("0100100004", 4, 125, "01")]
CUATRO_EXACTOS = [("0100100001", 1, 100, "01"), ("0100100002", 2, 100, "01"),
                  ("0100100003", 3, 100, "01"), ("0100100004", 4, 100, "01")]


class ZipDeterminista(unittest.TestCase):
    """M-A4CERT-06: las mismas entradas dan los mismos bytes, aunque pasen segundos entre ejecuciones."""

    def gdf(self):
        return gpd.GeoDataFrame({"district_id": [1, 2], "district_pop": [100, 100]},
                                geometry=[box(0, 0, 1, 1), box(1, 0, 2, 1)], crs="EPSG:4326")

    def test_dos_ejecuciones_separadas_dan_el_mismo_zip_y_el_mismo_sha256(self):
        modulo = cargar_m06()
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            # primera ejecución: la función suelta y M06 entero
            funcion_a = modulo.ensure_geojson_zip(self.gdf(), raiz / "a" / "mapa.geojson.zip")
            diag_a, _ = ejecutar_m06(modulo, raiz / "m06_a", CUATRO_EXACTOS)
            time.sleep(ESPERA_ZIP)
            funcion_b = modulo.ensure_geojson_zip(self.gdf(), raiz / "b" / "mapa.geojson.zip")
            diag_b, _ = ejecutar_m06(modulo, raiz / "m06_b", CUATRO_EXACTOS)

            self.assertEqual(sha_zip(raiz / "a" / "mapa.geojson.zip"), sha_zip(raiz / "b" / "mapa.geojson.zip"),
                             "ensure_geojson_zip no es determinista")
            self.assertEqual(funcion_a, funcion_b)
            for nombre in ("sections.geojson.zip", "districts.geojson.zip"):
                self.assertEqual(sha_zip(raiz / "m06_a" / nombre), sha_zip(raiz / "m06_b" / nombre),
                                 f"M06 no es determinista: {nombre}")
            self.assertEqual(diag_a["geojson_sha256"], diag_b["geojson_sha256"])

    def test_cabecera_del_zip_fija_y_sin_restos(self):
        modulo = cargar_m06()
        with tempfile.TemporaryDirectory() as tmp:
            destino = Path(tmp) / "mapa.geojson.zip"
            modulo.ensure_geojson_zip(self.gdf(), destino)
            self.assertEqual(sorted(os.listdir(tmp)), ["mapa.geojson.zip"])  # ni .tmp ni el GeoJSON intermedio
            with zipfile.ZipFile(destino) as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(z.namelist(), ["mapa.geojson"])
                (info,) = z.infolist()
                self.assertEqual(info.date_time, (1980, 1, 1, 0, 0, 0))
                self.assertEqual(info.compress_type, zipfile.ZIP_DEFLATED)
                self.assertEqual(info.create_system, 3)
                self.assertEqual(info.external_attr, 0o644 << 16)

    def test_devuelve_el_sha256_del_geojson_interno(self):
        modulo = cargar_m06()
        with tempfile.TemporaryDirectory() as tmp:
            destino = Path(tmp) / "mapa.geojson.zip"
            devuelto = modulo.ensure_geojson_zip(self.gdf(), destino)
            self.assertRegex(devuelto, r"^[0-9a-f]{64}$")
            self.assertEqual(devuelto, hashlib.sha256(geojson_interno(destino)).hexdigest())
            self.assertNotEqual(devuelto, sha_zip(destino))  # es el del contenido, no el del contenedor

    def test_un_fallo_no_pisa_el_zip_anterior_ni_deja_restos(self):
        modulo = cargar_m06()
        with tempfile.TemporaryDirectory() as tmp:
            destino = Path(tmp) / "mapa.geojson.zip"
            modulo.ensure_geojson_zip(self.gdf(), destino)
            antes = destino.read_bytes()

            class Roto:
                def to_file(self, ruta, **_):
                    Path(ruta).write_bytes(b'{"type": "FeatureCollection", "feat')  # escritura a medias
                    raise OSError("disco lleno")

            with self.assertRaises(OSError):
                modulo.ensure_geojson_zip(Roto(), destino)
            self.assertEqual(destino.read_bytes(), antes)
            self.assertEqual(sorted(os.listdir(tmp)), ["mapa.geojson.zip"])


class EstadoEstructuralHonesto(unittest.TestCase):
    """M-A4CERT-16: `structural_status` ya no es el literal «PASS»; `checks_run` dice lo que se comprobó de verdad."""

    # (comprobación declarada) → (entrada que la viola, opciones de M06, excepción esperada, texto del fallo)
    VIOLACIONES = {
        "section_ids_unique": (
            [("0100100001", 1, 100, "01"), ("0100100001", 2, 100, "01")], {}, SystemExit, "duplicado"),
        "expected_districts": (
            [("0100100001", 1, 100, "01"), ("0100100002", 2, 100, "01")], {"k": 3}, SystemExit, "distritos=2 esperados=3"),
        "single_province_per_district": (
            [("0100100001", 1, 100, "01"), ("0200100002", 1, 100, "02")], {}, SystemExit, "cruza provincias"),
        "section_population_valid": (
            [("0100100001", 1, -5, "01"), ("0100100002", 2, 100, "01")], {}, ValueError, "POPULATION_NEGATIVE"),
        "input_geometries_valid": (
            [("0100100001", 1, 100, "01"), ("0100100002", 2, 100, "01")],
            {"geometrias": [Polygon([(0, 0), (1, 1), (1, 0), (0, 1), (0, 0)]), box(1, 0, 2, 1)]}, ValueError, "GEOMETRY_INVALID"),
    }
    # invariantes internos: con una entrada válida no hay forma de violarlos desde fuera; solo se exige que consten
    INTERNAS = {"composition_conserves_rows_and_population", "catalog_conserves_population_and_k"}

    def test_checks_run_con_contrato_completo(self):
        modulo = cargar_m06()
        with tempfile.TemporaryDirectory() as tmp:
            diagnostico, salida = ejecutar_m06(modulo, Path(tmp), CUATRO_EXACTOS)
        self.assertEqual(diagnostico["structural_status"], "MATERIALIZED")
        self.assertEqual(diagnostico["checks_run"], [
            "input_geometries_valid", "required_columns_present", "section_population_valid", "section_ids_unique",
            "expected_districts", "single_province_per_district",
            "composition_conserves_rows_and_population", "catalog_conserves_population_and_k",
        ])
        self.assertIn(f"OK v{diagnostico['version']} ", salida)  # el print ya no lleva una versión literal desfasada
        self.assertNotIn("v7.2.3", salida)

    def test_checks_run_omite_lo_que_el_contrato_no_pidio(self):
        modulo = cargar_m06()
        with tempfile.TemporaryDirectory() as tmp:
            diagnostico, _ = ejecutar_m06(modulo, Path(tmp), CUATRO_EXACTOS, esperado=False, una_provincia=False)
        self.assertEqual(diagnostico["checks_run"], [
            "input_geometries_valid", "required_columns_present", "section_population_valid", "section_ids_unique",
            "composition_conserves_rows_and_population", "catalog_conserves_population_and_k",
        ])

    def test_cada_comprobacion_declarada_rechaza_su_violacion(self):
        modulo = cargar_m06()
        with tempfile.TemporaryDirectory() as tmp:
            completo, _ = ejecutar_m06(modulo, Path(tmp) / "completo", CUATRO_EXACTOS)
            self.assertEqual(
                set(completo["checks_run"]) - set(self.VIOLACIONES) - self.INTERNAS, {"required_columns_present"},
                "una comprobación nueva de checks_run necesita su caso de violación")
            for nombre, (secciones, opciones, excepcion, texto) in self.VIOLACIONES.items():
                with self.subTest(nombre):
                    with self.assertRaises(excepcion) as ctx:
                        ejecutar_m06(modulo, Path(tmp) / nombre, secciones, **opciones)
                    self.assertIn(texto, str(ctx.exception))
            # columna obligatoria ausente (la entrada sin población)
            raiz = Path(tmp) / "sin_columna"
            raiz.mkdir()
            entrada = raiz / "m05.geojson.zip"
            escribir_entrada(entrada, CUATRO_EXACTOS)
            gdf = gpd.read_file(f"zip://{entrada}").drop(columns=["POP_2025"])
            gdf.to_file(raiz / "sin.geojson", driver="GeoJSON")
            with zipfile.ZipFile(entrada, "w") as z:
                z.write(raiz / "sin.geojson", arcname="sin.geojson")
            (raiz / "params.yaml").write_text(
                yaml.safe_dump(contrato(raiz, entrada, k=4), sort_keys=False), encoding="utf-8")
            with mock.patch.object(sys, "argv", ["06", "--params", str(raiz / "params.yaml")]):
                with self.assertRaises(SystemExit) as ctx:
                    modulo.main()
            self.assertIn("Entrada sin columna 'POP_2025'", str(ctx.exception))

    def test_un_mapa_no_contiguo_se_materializa_pero_ya_no_se_llama_pass(self):
        """H-A4CERT-03 en miniatura: M06 no mira contigüidad; el estado no puede afirmarla."""
        modulo = cargar_m06()
        salteado = [("0100100001", 1, 100, "01"), ("0100100002", 2, 100, "01"),
                    ("0100100003", 1, 100, "01"), ("0100100004", 2, 100, "01")]  # cada distrito = dos cajas no adyacentes
        with tempfile.TemporaryDirectory() as tmp:
            diagnostico, _ = ejecutar_m06(modulo, Path(tmp), salteado)
        self.assertEqual(diagnostico["structural_status"], "MATERIALIZED")
        self.assertNotEqual(diagnostico["structural_status"], "PASS")
        self.assertFalse({"contiguity", "municipal_discipline", "section_universe"} & set(diagnostico["checks_run"]))


class AvisoDeTolerancia(unittest.TestCase):
    """M-A4CERT-15: se mide y se declara; no cambia ningún veredicto."""

    def test_dos_distritos_fuera_de_tolerancia_valores_literales(self):
        modulo = cargar_m06()
        with tempfile.TemporaryDirectory() as tmp:
            diagnostico, _ = ejecutar_m06(modulo, Path(tmp), CUATRO_CON_DOS_FUERA, tolerancia=0.10)
        aviso = diagnostico["tolerance_conformance"]
        self.assertEqual(aviso["status"], "OUTSIDE_TARGET_TOLERANCE")
        self.assertEqual(aviso["target_tolerance_ratio"], 0.10)
        self.assertEqual(aviso["target_population"], 100.0)
        self.assertEqual(aviso["districts_outside_target_tolerance"], 2)
        self.assertEqual(aviso["outside_target_tolerance"], [
            {"district_id": 3, "district_pop": 75, "relative_deviation": -0.25},
            {"district_id": 4, "district_pop": 125, "relative_deviation": 0.25},
        ])
        self.assertIn("BLOCKED_TARGET_TOLERANCE", aviso["note"])
        # el contador de siempre sigue ahí y coincide
        self.assertEqual(diagnostico["districts_outside_target_tolerance"], 2)

    def test_no_cambia_ningun_veredicto(self):
        """Mismo valor que daba M06 7.2.5 para esta entrada: duros PASS (floor 50, cap 150) y conformidad declarada."""
        modulo = cargar_m06()
        with tempfile.TemporaryDirectory() as tmp:
            diagnostico, _ = ejecutar_m06(modulo, Path(tmp), CUATRO_CON_DOS_FUERA, tolerancia=0.10)
        self.assertEqual(diagnostico["population_conformance"], "PASS")
        self.assertTrue(diagnostico["conformance_declared"])
        self.assertEqual(diagnostico["hard_population_violations"], 0)
        self.assertEqual(diagnostico["violations"], [])
        self.assertEqual((diagnostico["districts_below_floor"], diagnostico["districts_above_ceiling"]), (0, 0))
        self.assertEqual((diagnostico["population_floor"], diagnostico["population_cap"]), (50.0, 150.0))
        self.assertTrue(diagnostico["product_written"])

    def test_todos_dentro_de_tolerancia(self):
        modulo = cargar_m06()
        with tempfile.TemporaryDirectory() as tmp:
            diagnostico, _ = ejecutar_m06(modulo, Path(tmp), CUATRO_EXACTOS, tolerancia=0.10)
        aviso = diagnostico["tolerance_conformance"]
        self.assertEqual(aviso["status"], "WITHIN_TARGET_TOLERANCE")
        self.assertEqual(aviso["districts_outside_target_tolerance"], 0)
        self.assertEqual(aviso["outside_target_tolerance"], [])

    def test_el_sha256_interno_del_diagnostico_es_el_del_geojson_de_cada_zip(self):
        modulo = cargar_m06()
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            diagnostico, _ = ejecutar_m06(modulo, raiz, CUATRO_EXACTOS)
            self.assertEqual(set(diagnostico["geojson_sha256"]), {"sections", "districts"})
            self.assertEqual(diagnostico["geojson_sha256"]["sections"],
                             hashlib.sha256(geojson_interno(raiz / "sections.geojson.zip")).hexdigest())
            self.assertEqual(diagnostico["geojson_sha256"]["districts"],
                             hashlib.sha256(geojson_interno(raiz / "districts.geojson.zip")).hexdigest())


class ConsumidorEstadoProduccion(unittest.TestCase):
    """El informe de M06 sigue siendo aceptado por `estado_produccion` (y lo inválido, rechazado)."""

    def estado(self, raiz: Path, diagnostico: dict):
        informe_m05 = raiz / "m05_report.json"
        informe_m05.write_text(json.dumps({"objective_start": [0, 0, 0, 0.0, 0.0], "objective_final": [0, 0, 0, 0.0, 0.0]}))
        (raiz / "diagnostic.json").write_text(json.dumps(diagnostico), encoding="utf-8")
        auditoria = raiz / "geometric.json"
        auditoria.write_text(json.dumps({"schema": "ddd.geometric-components-audit/2.0", "decision": "PASS",
                                         "connected_districts": 2, "governed_exceptions": 0, "blocked_districts": 0,
                                         "policy_mismatches": 0, "contract_blockers": [], "districts": []}))
        params = raiz / "params.yaml"
        params.write_text(yaml.safe_dump({
            "meta": {"run_name": "x", "year": 2025},
            "io": {"project_root": {"path": str(raiz)}},
            "modulos": {"modulo_05_optimizar_distritos": {"out_report": str(informe_m05)},
                        "modulo_06_consolidar_distritos": {"out_diagnostic_json": str(raiz / "diagnostic.json")}},
        }), encoding="utf-8")
        salida = raiz / "status.json"
        subprocess.run(
            [sys.executable, str(ESTADO), "--params", str(params), "--territory-id", "t", "--run-id", "r1",
             "--from-stage", "M01", "--to-stage", "M06", "--geometric-outcome", "success", "--geometric-decision", "PASS",
             "--geometric-audit", str(auditoria), "--output", str(salida)],
            cwd=ROOT, text=True, capture_output=True, check=True)
        return json.loads(salida.read_text(encoding="utf-8"))

    BASE = {"hard_population_violations": 0, "population_conformance": "PASS", "violations": []}

    def test_el_diagnostico_real_de_m06_es_aceptado_y_viaja_al_estado(self):
        modulo = cargar_m06()
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            real, _ = ejecutar_m06(modulo, raiz / "m06", CUATRO_CON_DOS_FUERA)
            estado = self.estado(raiz, real)
        self.assertEqual(estado["decision"], "PASS")
        self.assertEqual(estado["m06_structural_status"], "MATERIALIZED")
        self.assertEqual(estado["m06_checks_run"], real["checks_run"])
        self.assertEqual(estado["m06_tolerance_conformance"]["districts_outside_target_tolerance"], 2)
        # el aviso de tolerancia no bloquea: 2 distritos fuera de tolerancia y la decisión sigue siendo PASS
        self.assertEqual(estado["population_hard_constraints_after"], 0)

    def test_el_literal_pass_de_los_diagnosticos_anteriores_sigue_valiendo(self):
        with tempfile.TemporaryDirectory() as tmp:
            estado = self.estado(Path(tmp), {**self.BASE, "structural_status": "PASS"})
        self.assertEqual(estado["decision"], "PASS")
        self.assertNotIn("m06_checks_run", estado)  # un diagnóstico antiguo produce el mismo estado que antes
        self.assertNotIn("m06_tolerance_conformance", estado)

    def test_estados_estructurales_no_aceptados_bloquean(self):
        casos = {
            "FAIL": {**self.BASE, "structural_status": "FAIL"},
            "ausente": dict(self.BASE),
            "MATERIALIZED sin checks_run": {**self.BASE, "structural_status": "MATERIALIZED"},
            "MATERIALIZED con checks_run vacío": {**self.BASE, "structural_status": "MATERIALIZED", "checks_run": []},
            "MATERIALIZED con checks_run no lista": {**self.BASE, "structural_status": "MATERIALIZED", "checks_run": "todo"},
        }
        for nombre, diagnostico in casos.items():
            with self.subTest(nombre), tempfile.TemporaryDirectory() as tmp:
                estado = self.estado(Path(tmp), diagnostico)
                self.assertEqual(estado["decision"], "BLOCK")
                self.assertEqual(estado["population_decision"], "HARD_BLOCK")
                self.assertEqual(estado["population_evidence_status"], "INVALID_CONTENT")


if __name__ == "__main__":
    unittest.main()
