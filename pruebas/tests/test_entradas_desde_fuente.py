"""M-A3-13 — `bateria_motor entradas --desde-fuente`: solo las ediciones del contrato y subprocesos con motor/ en PYTHONPATH.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: la auditoría del motor (a3, H-A3-09) midió dos fallos de la herramienta fuera de la CI. (1) `--desde-fuente` pedía siempre
  seccionado_2023/2024/2025, y sin R2 abortaba con `FuenteNacionalError … 'R2_BUCKET'` aunque el contrato fuera de 2025 (el 2025 sale de
  motor/inputs/partes). (2) El subproceso `python -m herramientas.ejecutar_fuentes_workflow` se lanza con cwd=raíz del repositorio y falla
  con `ModuleNotFoundError: herramientas` si PYTHONPATH no incluye motor/ (consecuencia de D-295).
PRUEBAS: sin red, sin R2 y sin escribir en el repositorio. Las copias nacionales y el subproceso se simulan; el valor esperado (qué ediciones
  pide un contrato de 2025, qué lleva el entorno del subproceso) es literal, no se recalcula con el código de la herramienta.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from herramientas import bateria_motor as b

ROOT = Path(__file__).resolve().parents[2]
MOTOR = str(ROOT / "motor")


def _args(*territorios: str) -> argparse.Namespace:
    return argparse.Namespace(territorios=list(territorios), todos=False, out="/nonexistent", desde_fuente=True,
                              seccionado="shapefile", permitir_red_ine=False)


def _zip_65034(destino: Path) -> None:
    """Tabla 65034 mínima, con las dos columnas que lee `nacionales` (Sexo y Edad) y una fila «Total / Todas las edades»."""
    with zipfile.ZipFile(destino, "w") as zf:
        zf.writestr("65034.csv", "Sexo\tEdad\tTotal\nTotal\tTodas las edades\t10\nHombres\tTodas las edades\t5\n")


class CopiasNacionalesSimuladas:
    """`obtener_fuente_nacional` sin R2: solo hay copia local de lo que de verdad hay en motor/inputs/partes (65034 y seccionado 2025)."""

    def __init__(self, disponibles: tuple[str, ...]):
        self.disponibles = set(disponibles)
        self.pedidas: list[str] = []

    def __call__(self, nombre: str, destino: Path) -> Path:
        self.pedidas.append(nombre)
        if nombre not in self.disponibles:
            raise b.FuenteNacionalError(f"{nombre}: sin copia local ni R2 (sin R2_BUCKET)")
        dest = Path(destino) / nombre
        dest.parent.mkdir(parents=True, exist_ok=True)
        if nombre == "65034.csv.zip":
            _zip_65034(dest)
        else:
            dest.write_bytes(b"zip simulado " + nombre.encode())
        return dest


class EdicionesDelContrato(unittest.TestCase):
    def _entradas(self, anios: dict[str, tuple[str, str, str]], disponibles: tuple[str, ...], *territorios: str):
        copias = CopiasNacionalesSimuladas(disponibles)
        recibidas: list[tuple[str, dict]] = []

        def uno(t, out, nac, seccionado="shapefile", paquete=None):
            recibidas.append((t, dict(nac)))
            return {"estado": "OK", "tiempos": {}}
        buf = io.StringIO()
        with tempfile.TemporaryDirectory() as td, contextlib.ExitStack() as st:
            st.enter_context(mock.patch.object(b, "NACIONAL", Path(td) / "_nacional"))
            st.enter_context(mock.patch.object(b, "obtener_fuente_nacional", copias))
            st.enter_context(mock.patch.object(b, "_anios_fuentes", lambda t: anios[t]))
            st.enter_context(mock.patch.object(b, "entradas_uno", uno))
            st.enter_context(contextlib.redirect_stdout(buf))
            rc = b.entradas(_args(*territorios))
        return rc, copias.pedidas, recibidas

    def test_contrato_2025_sin_r2_llega_a_m03_sin_pedir_2023_ni_2024(self):
        """Caso medido por la auditoría: nac01/nac29 (contrato 2025) con --desde-fuente y sin R2 abortaban en seccionado_2023.zip."""
        rc, pedidas, recibidas = self._entradas({"nacA": ("2025", "2025", "2025")},
                                                ("65034.csv.zip", "seccionado_2025.zip"), "nacA")
        self.assertEqual(rc, 0)
        self.assertEqual(sorted(set(pedidas)), ["65034.csv.zip", "seccionado_2025.zip"])
        self.assertEqual([t for t, _ in recibidas], ["nacA"])  # llegó a `entradas_uno` (adquisición y M01-M03)
        # lo que necesita `_declaracion_temporal` de un contrato 2025: la tabla de población reducida y el seccionado 2025
        self.assertIn("65034_totales.csv.zip", recibidas[0][1])
        self.assertIn("seccionado_2025.zip", recibidas[0][1])

    def test_edicion_distinta_de_poblacion_y_seccionado_pide_las_dos(self):
        """Población 2023 con seccionado 2025 (declaración mixta): las dos copias, y no la de 2024."""
        rc, pedidas, _ = self._entradas({"nacA": ("2025", "2023", "2025")},
                                        ("65034.csv.zip", "seccionado_2023.zip", "seccionado_2025.zip"), "nacA")
        self.assertEqual(rc, 0)
        self.assertEqual(sorted(set(pedidas)), ["65034.csv.zip", "seccionado_2023.zip", "seccionado_2025.zip"])

    def test_varios_territorios_piden_cada_edicion_una_sola_vez(self):
        anios = {"nacA": ("2025", "2025", "2025"), "nacB": ("2025", "2025", "2025"), "nacC": ("2023", "2023", "2023")}
        rc, pedidas, recibidas = self._entradas(anios, ("65034.csv.zip", "seccionado_2023.zip", "seccionado_2025.zip"),
                                                "nacA", "nacB", "nacC")
        self.assertEqual(rc, 0)
        self.assertEqual((pedidas.count("seccionado_2025.zip"), pedidas.count("seccionado_2023.zip")), (1, 1))
        self.assertNotIn("seccionado_2024.zip", pedidas)
        self.assertEqual([t for t, _ in recibidas], ["nacA", "nacB", "nacC"])
        self.assertIn("seccionado_2023.zip", recibidas[2][1])  # el tercero ya tiene su edición en el manifiesto

    def test_si_falta_la_copia_de_la_edicion_del_contrato_sigue_fallando_cerrado(self):
        """Pedir menos no relaja nada: sin la copia del año que declara el contrato, FuenteNacionalError (sin ir al INE)."""
        with self.assertRaises(b.FuenteNacionalError):
            self._entradas({"nacA": ("2025", "2025", "2025")}, ("65034.csv.zip",), "nacA")


class EntornoDelSubproceso(unittest.TestCase):
    """`entradas_uno` lanza adquisición y M01-M03 con cwd=raíz del repositorio; `herramientas` y `ddd_core` viven bajo motor/."""

    def _entorno_de_los_subprocesos(self, pythonpath_previo: str | None):
        lanzados: list[dict] = []
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            decl = td / "decl.yaml"
            decl.write_text("x: 1\n", encoding="utf-8")
            cache = td / "cache"

            def simulado(cmd, **kw):
                lanzados.append({"cmd": list(cmd), "cwd": kw.get("cwd"), "env": dict(kw.get("env") or {})})
                if "-c" in cmd:  # la adquisición deja la carpeta de entradas materializadas
                    (td / "out" / "_trabajo" / "t" / "ev" / "materialized" / "inputs").mkdir(parents=True, exist_ok=True)
                else:  # M01-M03 dejan su caché (la herramienta la borra antes de ejecutarlas)
                    cache.mkdir(exist_ok=True)
                return SimpleNamespace(returncode=0)
            entorno = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
            if pythonpath_previo is not None:
                entorno["PYTHONPATH"] = pythonpath_previo
            with mock.patch.dict(os.environ, entorno, clear=True), \
                    mock.patch.object(b.subprocess, "run", simulado), \
                    mock.patch.object(b, "_declaracion_temporal", lambda *a: decl), \
                    mock.patch.object(b, "_huellas_contrato", lambda c: {}), mock.patch.object(b, "_cfg", lambda t: {}), \
                    mock.patch.object(b, "_cache", lambda t: cache), mock.patch.object(b, "contrato", lambda t: b.ROOT / "c.yaml"), \
                    mock.patch.object(b, "_guardar_minima", lambda *a: None):
                res = b.entradas_uno("t", td / "out", {}, "shapefile")
        return res, lanzados

    def test_adquisicion_y_m01_a_m03_llevan_motor_en_pythonpath(self):
        res, lanzados = self._entorno_de_los_subprocesos(None)
        self.assertEqual(res["estado"], "OK")
        self.assertEqual(len(lanzados), 4)  # adquisición + M01 + M02 + M03
        for lanzado in lanzados:
            self.assertEqual(lanzado["env"].get("PYTHONPATH"), MOTOR, lanzado["cmd"][:3])
            self.assertEqual(lanzado["cwd"], b.ROOT)

    def test_conserva_el_pythonpath_que_ya_hubiera(self):
        _, lanzados = self._entorno_de_los_subprocesos("/otra/ruta")
        for lanzado in lanzados:
            self.assertEqual(lanzado["env"]["PYTHONPATH"], os.pathsep.join([MOTOR, "/otra/ruta"]))

    def test_no_duplica_motor_si_ya_estaba(self):
        previo = os.pathsep.join([MOTOR, str(ROOT / "pruebas")])
        _, lanzados = self._entorno_de_los_subprocesos(previo)
        for lanzado in lanzados:
            self.assertEqual(lanzado["env"]["PYTHONPATH"], previo)

    def test_con_ese_entorno_un_subproceso_real_importa_el_ejecutor_de_fuentes(self):
        """Caso medido: `python -m herramientas.ejecutar_fuentes_workflow` desde la raíz daba ModuleNotFoundError sin PYTHONPATH."""
        _, lanzados = self._entorno_de_los_subprocesos(None)
        sin = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        r0 = subprocess.run([sys.executable, "-c", "import herramientas.ejecutar_fuentes_workflow"], cwd=ROOT, env=sin,
                            capture_output=True, text=True)
        self.assertNotEqual(r0.returncode, 0, "el control negativo (sin PYTHONPATH) debe fallar: si no, la prueba no prueba nada")
        self.assertIn("ModuleNotFoundError", r0.stderr)
        r1 = subprocess.run([sys.executable, "-c", "import herramientas.ejecutar_fuentes_workflow"], cwd=ROOT,
                            env=lanzados[0]["env"], capture_output=True, text=True)
        self.assertEqual(r1.returncode, 0, r1.stderr[-600:])


if __name__ == "__main__":
    unittest.main()
