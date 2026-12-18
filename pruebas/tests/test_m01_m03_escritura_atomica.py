#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: tests de M01-M03 — escritura atómica y «validar antes de escribir» (M-A2-08)
VERSIÓN: 1.0.1
NOMBRE DE VERSIÓN: Sin grafo tras un fallo y sin ficheros a medias
FECHA: 2026-12-18
ESTADO: candidato
QUÉ HACE: (1) `ddd_core.escritura_atomica`: una excepción a mitad de la escritura no deja destino parcial ni `.tmp`, y no pisa el anterior;
  (2) M02 `write_edges_jsonl` y M03 `main` con un fallo a mitad de la escritura; (3) M03 con una provincia desconectada y
  `require_one_graph_component_per_province: true` (y las demás paradas): NO queda grafo ni informe estándar, ni los de una ejecución
  anterior, y solo queda `<informe>_fallido.json`; (4) M01 con un fallo al mover el informe; (5) Soria real: se desconecta M02 cortando su JSONL.
CAMBIOS: 1.0.1 (auditoría; M-A8-18) — la versión que declara el informe de M03 deja de ser un literal («7.7.0») y se lee de la cabecera de
  `03_construir_grafo.py` (con el lector único de geodatos M03 pasa a 7.7.1): una línea. El resto, idéntico.
  1.0.0 — fichero nuevo.
MOTIVO: la auditoría del 18-12 (H-A2-05, M-A2-08) midió que M03 escribía el grafo antes de poder fallar y que ninguna salida de M01-M03 era
  atómica. Los valores esperados son literales deducidos a mano de la geometría (tres cajas de 1 m, dos aristas) o cifras de Soria (218 secciones,
  90.183 habitantes) del extracto versionado de `motor/ejemplos/soria_2025/datos/`; no se recalculan con el código de M01-M03.
ANTERIOR: archivo/legacy/tests/test_m01_m03_escritura_atomica_v1.0.0_20261218.py
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import geopandas as gpd
import yaml
from shapely.geometry import box

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "motor") not in sys.path:
    sys.path.insert(0, str(ROOT / "motor"))

from ddd_core import escritura_atomica as EA  # noqa: E402


def _cargar(nombre: str, fichero: str):
    spec = importlib.util.spec_from_file_location(nombre, ROOT / "motor" / "modulos" / fichero)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


M01 = _cargar("ddd_m01_atomico", "01_preparar_base_territorial.py")
M02 = _cargar("ddd_m02_atomico", "02_construir_adyacencias.py")
M03 = _cargar("ddd_m03_atomico", "03_construir_grafo.py")
EJEMPLO = ROOT / "motor" / "ejemplos" / "soria_2025"


def _restos(carpeta: Path) -> list[str]:
    """Ficheros temporales `.tmp` que quedan bajo `carpeta`."""
    return sorted(p.relative_to(carpeta).as_posix() for p in carpeta.rglob("*.tmp"))


class EscrituraAtomica(unittest.TestCase):
    def test_escribe_el_texto_y_no_deja_temporal(self):
        with tempfile.TemporaryDirectory() as td:
            destino = Path(td) / "sub" / "x.json"
            EA.escribir_texto_atomico(destino, "ñ\n")
            self.assertEqual(destino.read_bytes(), "ñ\n".encode("utf-8"))
            self.assertEqual(_restos(Path(td)), [])

    def test_una_excepcion_a_mitad_no_deja_parcial_ni_tmp_y_no_pisa_el_anterior(self):
        with tempfile.TemporaryDirectory() as td:
            destino = Path(td) / "x.jsonl"
            with self.assertRaises(RuntimeError):  # sin destino anterior: no existe nada
                with EA.abrir_atomico(destino, "w", encoding="utf-8") as fh:
                    fh.write("primera línea\n")
                    fh.flush()
                    self.assertTrue(EA.ruta_parcial(destino).exists())  # el parcial existe mientras se escribe
                    raise RuntimeError("interrupción simulada")
            self.assertFalse(destino.exists())
            self.assertEqual(_restos(Path(td)), [])
            destino.write_text("anterior\n", encoding="utf-8")  # con destino anterior: se conserva tal cual
            with self.assertRaises(RuntimeError):
                with EA.abrir_atomico(destino, "w", encoding="utf-8") as fh:
                    fh.write("a medias")
                    raise RuntimeError("interrupción simulada")
            self.assertEqual(destino.read_text(encoding="utf-8"), "anterior\n")
            self.assertEqual(_restos(Path(td)), [])

    def test_un_fallo_al_mover_tampoco_deja_tmp(self):
        with tempfile.TemporaryDirectory() as td:
            destino = Path(td) / "x.json"
            with mock.patch("ddd_core.escritura_atomica.os.replace", side_effect=OSError("disco lleno simulado")):
                with self.assertRaises(OSError):
                    EA.escribir_texto_atomico(destino, "{}")
            self.assertFalse(destino.exists())
            self.assertEqual(_restos(Path(td)), [])

    def test_quitar_borra_la_salida_y_su_temporal_y_no_falla_si_no_existen(self):
        with tempfile.TemporaryDirectory() as td:
            destino = Path(td) / "x.json"
            destino.write_text("1", encoding="utf-8")
            EA.ruta_parcial(destino).write_text("2", encoding="utf-8")
            EA.quitar(destino)
            EA.quitar(destino)
            self.assertEqual(sorted(p.name for p in Path(td).iterdir()), [])


class M02JsonlAtomico(unittest.TestCase):
    def test_un_fallo_a_mitad_del_jsonl_no_deja_fichero_parcial(self):
        with tempfile.TemporaryDirectory() as td:
            salida = Path(td) / "m02.jsonl"
            aristas = [("a", "b"), ("b", "c")]
            # Falta la longitud de la 2.ª arista: `write_edges_jsonl` escribe la 1.ª línea y revienta con KeyError en la 2.ª.
            with self.assertRaises(KeyError):
                M02.write_edges_jsonl(aristas, [], salida, {("a", "b"): 1.5})
            self.assertFalse(salida.exists())
            self.assertEqual(_restos(Path(td)), [])
            salida.write_text("anterior\n", encoding="utf-8")
            with self.assertRaises(KeyError):
                M02.write_edges_jsonl(aristas, [], salida, {("a", "b"): 1.5})
            self.assertEqual(salida.read_text(encoding="utf-8"), "anterior\n")
            self.assertEqual(_restos(Path(td)), [])

    def test_con_todas_las_longitudes_escribe_las_aristas_ordenadas(self):
        with tempfile.TemporaryDirectory() as td:
            salida = Path(td) / "m02.jsonl"
            n = M02.write_edges_jsonl([("b", "c"), ("a", "b")], [], salida, {("a", "b"): 1.5, ("b", "c"): 2.0})
            self.assertEqual(n, (2, 2, 0))
            self.assertEqual(salida.read_text(encoding="utf-8"),
                             '{"u": "a", "v": "b", "edge_type": "geometric", "shared_border_m": 1.5}\n'
                             '{"u": "b", "v": "c", "edge_type": "geometric", "shared_border_m": 2.0}\n')
            self.assertEqual(_restos(Path(td)), [])


def _montar_m03(raiz: Path, *, conectado: bool, require=True, con_informe=True) -> tuple[Path, Path, Path]:
    """Tres secciones de la provincia 01 (cajas de 1 m). Conectado: a-b y b-c (1 componente); si no, solo a-b (c aislada: 2 componentes)."""
    geo, aristas, params = raiz / "m01.geojson", raiz / "m02.jsonl", raiz / "params.yaml"
    grafo, informe = raiz / "salida" / "m03_grafo.json", raiz / "salida" / "m03_informe.json"
    gdf = gpd.GeoDataFrame(
        {"CUSEC_KEY": ["a", "b", "c"], "POP_2025": [10, 20, 30], "CPRO": ["01"] * 3, "CUMUN": ["01001"] * 3, "NMUN": ["Uno"] * 3},
        geometry=[box(0, 0, 1, 1), box(1, 0, 2, 1), box(2, 0, 3, 1)], crs="EPSG:3035")
    gdf.to_file(geo, driver="GeoJSON")
    lineas = [{"u": "a", "v": "b", "edge_type": "geometric"}] + ([{"u": "b", "v": "c", "edge_type": "geometric"}] if conectado else [])
    aristas.write_text("".join(json.dumps(x) + "\n" for x in lineas), encoding="utf-8")
    modulo = {"in_geojson": str(geo), "in_edges_jsonl": str(aristas), "id_field": "CUSEC_KEY", "pop_field": "POP_2025", "out_graph_json": str(grafo)}
    if con_informe:
        modulo["out_report"] = str(informe)
    cfg = {"meta": {"year": 2025}, "modulos": {"modulo_03_construir_grafo": modulo},
           "validation": {"audit_graph_components": True, "audit_admin_level_1_components": True,
                          "require_one_graph_component_per_province": require, "province_field": "CPRO",
                          "municipality_field": "CUMUN", "municipality_name_field": "NMUN"}}
    params.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    return params, grafo, informe


def _correr_m03(modulo, params: Path) -> None:
    with mock.patch.object(sys, "argv", ["03_construir_grafo.py", "--params", str(params)]), contextlib.redirect_stdout(io.StringIO()):
        modulo.main()


class M03ValidarAntesDeEscribir(unittest.TestCase):
    def test_provincia_desconectada_con_require_no_deja_grafo_ni_informe_estandar(self):
        with tempfile.TemporaryDirectory() as td:
            params, grafo, informe = _montar_m03(Path(td), conectado=False)
            with self.assertRaisesRegex(SystemExit, "provincias desconectadas tras M02 sin acreditación vigente"):
                _correr_m03(M03, params)
            self.assertFalse(grafo.exists(), "M03 no debe dejar un grafo tras un fallo")
            self.assertFalse(informe.exists(), "el informe estándar solo existe si M03 termina bien")
            fallido = informe.with_name("m03_informe_fallido.json")
            self.assertEqual(sorted(p.name for p in grafo.parent.iterdir()), ["m03_informe_fallido.json"])
            datos = json.loads(fallido.read_text(encoding="utf-8"))
            # el diagnóstico de bloqueo de p20-distritos.yml busca por `module == "03"` y lee `province_component_audit.violations`
            self.assertEqual(datos["module"], "03")
            self.assertEqual((datos["status"], datos["graph_written"]), ("FAILED", False))
            self.assertIn("provincias desconectadas", datos["failure"])
            auditoria = datos["province_component_audit"]
            self.assertEqual((auditoria["disconnected"], auditoria["unresolved"]), (1, 1))
            self.assertEqual(auditoria["violations"][0]["key"], "01")
            self.assertEqual(auditoria["violations"][0]["component_sizes"], [2, 1])

    def test_el_fallo_borra_el_grafo_y_el_informe_de_una_ejecucion_anterior(self):
        with tempfile.TemporaryDirectory() as td:
            raiz = Path(td)
            params, grafo, informe = _montar_m03(raiz, conectado=True)
            _correr_m03(M03, params)  # ejecución buena: deja grafo e informe
            self.assertTrue(grafo.is_file() and informe.is_file())
            _montar_m03(raiz, conectado=False)  # misma ruta, aristas que desconectan la provincia
            with self.assertRaises(SystemExit):
                _correr_m03(M03, params)
            self.assertFalse(grafo.exists())
            self.assertFalse(informe.exists())
            self.assertTrue(informe.with_name("m03_informe_fallido.json").is_file())

    def test_una_ejecucion_buena_borra_el_informe_fallido_anterior(self):
        with tempfile.TemporaryDirectory() as td:
            raiz = Path(td)
            params, grafo, informe = _montar_m03(raiz, conectado=False)
            with self.assertRaises(SystemExit):
                _correr_m03(M03, params)
            self.assertTrue(informe.with_name("m03_informe_fallido.json").is_file())
            _montar_m03(raiz, conectado=True)
            _correr_m03(M03, params)
            self.assertEqual(sorted(p.name for p in grafo.parent.iterdir()), ["m03_grafo.json", "m03_informe.json"])
            datos = json.loads(grafo.read_text(encoding="utf-8"))
            self.assertEqual([n["pop"] for n in datos["nodes"]], [10, 20, 30])
            self.assertEqual(len(datos["edges"]), 2)
            version_m03 = re.search(r"(?m)^VERSIÓN:\s*(\S+)\s*$", (ROOT / "motor" / "modulos" / "03_construir_grafo.py").read_text(encoding="utf-8"))
            self.assertEqual(json.loads(informe.read_text(encoding="utf-8"))["version"], version_m03.group(1))

    def test_sin_require_la_provincia_desconectada_solo_se_audita(self):
        with tempfile.TemporaryDirectory() as td:
            params, grafo, informe = _montar_m03(Path(td), conectado=False, require=False)
            _correr_m03(M03, params)
            self.assertTrue(grafo.is_file() and informe.is_file())
            self.assertEqual(json.loads(informe.read_text(encoding="utf-8"))["province_component_audit"]["disconnected"], 1)

    def test_sin_out_report_el_informe_fallido_va_junto_al_grafo(self):
        with tempfile.TemporaryDirectory() as td:
            params, grafo, _ = _montar_m03(Path(td), conectado=False, con_informe=False)
            with self.assertRaises(SystemExit):
                _correr_m03(M03, params)
            self.assertEqual(sorted(p.name for p in grafo.parent.iterdir()), ["m03_grafo_informe_fallido.json"])

    def test_un_fallo_a_mitad_de_la_escritura_del_grafo_no_deja_parcial_ni_tmp(self):
        with tempfile.TemporaryDirectory() as td:
            params, grafo, informe = _montar_m03(Path(td), conectado=True)
            original = os.replace

            def falla_al_mover_el_grafo(origen, destino):
                if str(destino).endswith("m03_grafo.json"):
                    raise OSError("interrupción simulada al mover el grafo")
                return original(origen, destino)

            with mock.patch("ddd_core.escritura_atomica.os.replace", side_effect=falla_al_mover_el_grafo):
                with self.assertRaisesRegex(OSError, "interrupción simulada"):
                    _correr_m03(M03, params)
            self.assertEqual(sorted(p.name for p in grafo.parent.iterdir()) if grafo.parent.exists() else [], [])


class M01InformeAtomico(unittest.TestCase):
    def _copia_ejemplo(self, raiz: Path) -> Path:
        destino = raiz / "ej"
        shutil.copytree(EJEMPLO, destino, ignore=shutil.ignore_patterns("extraer_ejemplo.py", "__pycache__", "README.md"))
        return destino / "contrato_soria_2025.yaml"

    def test_un_fallo_al_mover_el_informe_no_deja_informe_ni_tmp_y_el_zip_queda_completo(self):
        with tempfile.TemporaryDirectory() as td:
            contrato = self._copia_ejemplo(Path(td))
            salida = contrato.parent / "salida"
            original = os.replace

            def falla_al_mover_el_informe(origen, destino):
                if str(destino).endswith("_m01_informe.json"):
                    raise OSError("interrupción simulada al mover el informe")
                return original(origen, destino)

            with mock.patch("ddd_core.escritura_atomica.os.replace", side_effect=falla_al_mover_el_informe), \
                    mock.patch.object(sys, "argv", ["01", "--params", str(contrato)]), contextlib.redirect_stdout(io.StringIO()):
                cwd = os.getcwd()
                os.chdir(contrato.parent)
                try:
                    with self.assertRaisesRegex(OSError, "interrupción simulada"):
                        M01.main()
                finally:
                    os.chdir(cwd)
            self.assertEqual(sorted(p.name for p in salida.iterdir()), ["nac42_2025_m01_secciones_poblacion.geojson.zip"])


class Soria(unittest.TestCase):
    """M01 → M02 con datos reales (extracto versionado de Soria) y M03 con la provincia desconectada cortando el JSONL de M02."""

    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory(prefix="ddd_test_atomico_soria_")
        cls.dir = Path(cls._td.name) / "ej"
        shutil.copytree(EJEMPLO, cls.dir, ignore=shutil.ignore_patterns("extraer_ejemplo.py", "__pycache__", "README.md"))
        cls.contrato = cls.dir / "contrato_soria_2025.yaml"
        cwd = os.getcwd()
        os.chdir(cls.dir)
        try:
            for modulo in (M01, M02):
                with mock.patch.object(sys, "argv", ["x", "--params", str(cls.contrato)]), contextlib.redirect_stdout(io.StringIO()):
                    modulo.main()
        finally:
            os.chdir(cwd)
        cls.salida = cls.dir / "salida"

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def _con_require(self, nombre: str, jsonl: str) -> Path:
        cfg = yaml.safe_load(self.contrato.read_text(encoding="utf-8"))
        cfg["validation"]["require_one_graph_component_per_province"] = True
        m03 = cfg["modulos"]["modulo_03_construir_grafo"]
        m03["in_edges_jsonl"] = jsonl
        m03["out_graph_json"] = f"salida/{nombre}_grafo.json"
        m03["out_report"] = f"salida/{nombre}_informe.json"
        destino = self.dir / f"{nombre}.yaml"
        destino.write_text(yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True), encoding="utf-8")
        return destino

    def _correr(self, params: Path) -> None:
        cwd = os.getcwd()
        os.chdir(self.dir)
        try:
            _correr_m03(M03, params)
        finally:
            os.chdir(cwd)

    def test_m01_y_m02_no_dejan_temporales(self):
        self.assertEqual(_restos(self.dir), [])
        self.assertLessEqual({"nac42_2025_m01_informe.json", "nac42_2025_m01_secciones_poblacion.geojson.zip", "nac42_2025_m02_adyacencias.jsonl"},
                             {p.name for p in self.salida.iterdir()})

    def test_desconectar_soria_con_require_no_deja_grafo(self):
        todas = (self.salida / "nac42_2025_m02_adyacencias.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(todas), 572)  # aristas de Soria (la auditoría las contrastó con un cálculo independiente)
        cortado = self.salida / "cortado.jsonl"
        cortado.write_text("\n".join(todas[:100]) + "\n", encoding="utf-8")
        params = self._con_require("cortado", "salida/cortado.jsonl")
        with self.assertRaisesRegex(SystemExit, "provincias desconectadas"):
            self._correr(params)
        self.assertFalse((self.salida / "cortado_grafo.json").exists())
        self.assertFalse((self.salida / "cortado_informe.json").exists())
        fallido = json.loads((self.salida / "cortado_informe_fallido.json").read_text(encoding="utf-8"))
        self.assertEqual((fallido["nodes"], fallido["edges"], fallido["total_pop"]), (218, 100, 90183))
        self.assertGreater(len(fallido["province_component_audit"]["violations"][0]["component_sizes"]), 1)
        self.assertEqual(_restos(self.dir), [])

    def test_con_las_aristas_completas_termina_bien_aunque_se_exija_una_componente(self):
        params = self._con_require("completo", "salida/nac42_2025_m02_adyacencias.jsonl")
        self._correr(params)
        grafo = json.loads((self.salida / "completo_grafo.json").read_text(encoding="utf-8"))
        self.assertEqual((len(grafo["nodes"]), len(grafo["edges"]), sum(n["pop"] for n in grafo["nodes"])), (218, 572, 90183))
        self.assertFalse((self.salida / "completo_informe_fallido.json").exists())


if __name__ == "__main__":
    unittest.main()
