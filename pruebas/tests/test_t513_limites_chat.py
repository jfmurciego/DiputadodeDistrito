"""Pruebas de los límites de chat del libro de costes (T-513, D-217).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.0 · FECHA: 2026-12-11 · ESTADO: candidato
CAMBIOS 1.1.0: pasar de 200.000 tokens o de linaje 6 es un aviso (salida 0, `::warning::`), no un error; `--anotar` escribe la fila.
CAMBIOS 1.0.0: fichero nuevo.
ANTERIOR: archivo/legacy/tests/test_t513_limites_chat_v1.0.0_20261205.py
MOTIVO: criterio de aceptación de T-513 (informe T-509, apartado 4): el guion del libro de costes avisa (sin error) si un
  chat de rol pasa de 200.000 tokens usados o de linaje 6; el resumen semanal da el porcentaje de coordinación (objetivo
  < 15 %). Los topes (200.000 y 6) y el objetivo (15 %) son literales del criterio, no leídos del código.
"""
from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from herramientas import libro_costes as lc

NUEVA = {"fecha": "2026-12-05", "sesion": "session_01ABC", "rol": "implementador", "tarea": "T-2", "cost_usd": 2.0,
         "origen": "nuevo"}


def correr(*args: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = lc.main(list(args))
    return rc, out.getvalue(), err.getvalue()


def libro(*filas: dict) -> Path:
    d = Path(tempfile.mkdtemp())
    ruta = d / "libro.jsonl"
    ruta.write_text("".join(json.dumps(f) + "\n" for f in filas), encoding="utf-8")
    return ruta


class LimitesDeChat(unittest.TestCase):
    def test_200000_tokens_sin_aviso_y_200001_avisa_sin_error(self):
        rc, _, err = correr("--comprobar", "--libro", str(libro(dict(NUEVA, tokens=200_000))))
        self.assertEqual((rc, err), (0, ""))
        rc, _, err = correr("--comprobar", "--libro", str(libro(dict(NUEVA, tokens=200_001))))
        self.assertEqual(rc, 0)
        self.assertIn("::warning::", err)
        self.assertIn("200000", err)
        self.assertNotIn("::error", err)

    def test_linaje_6_sin_aviso_y_7_avisa_sin_error(self):
        rc, _, err = correr("--comprobar", "--libro", str(libro(dict(NUEVA, linaje=6))))
        self.assertEqual((rc, err), (0, ""))
        rc, _, err = correr("--comprobar", "--libro", str(libro(dict(NUEVA, linaje=7))))
        self.assertEqual(rc, 0)
        self.assertIn("::warning::", err)
        self.assertIn("linaje", err)

    def test_el_resumen_tambien_solo_avisa(self):
        rc, _, err = correr("--resumen", "--libro", str(libro(dict(NUEVA, tokens=900_000))))
        self.assertEqual(rc, 0)
        self.assertIn("::warning::", err)

    def test_tokens_o_linaje_que_no_son_enteros_fallan(self):
        for malo in ({"tokens": "mucho"}, {"tokens": -1}, {"linaje": 1.5}, {"linaje": -2}):
            with self.subTest(malo=malo):
                self.assertEqual(correr("--comprobar", "--libro", str(libro(dict(NUEVA, **malo))))[0], 1)

    def test_una_fila_historica_no_esta_sujeta_a_los_limites(self):
        hist = {"fecha": "2026-11-20", "sesion": None, "rol": "implementador", "tarea": "T-1", "cost_usd": 1.5,
                "origen": "historico", "fuente": "x:1", "tokens": 900_000}
        self.assertEqual(correr("--comprobar", "--libro", str(libro(hist)))[0], 0)

    def test_anotar_con_tokens_y_linaje_los_guarda_y_los_valida(self):
        ruta = libro()
        rc, _, _ = correr("--anotar", "--libro", str(ruta), "--sesion", "session_01XYZ", "--rol", "coordinador",
                          "--tarea", "T-9", "--coste", "3,5", "--fecha", "2026-12-05", "--tokens", "150000",
                          "--linaje", "5")
        self.assertEqual(rc, 0)
        fila = json.loads(ruta.read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual((fila["tokens"], fila["linaje"]), (150000, 5))
        rc, _, err = correr("--anotar", "--libro", str(ruta), "--sesion", "session_01XYZ", "--rol", "coordinador",
                            "--tarea", "T-10", "--coste", "1", "--fecha", "2026-12-05", "--tokens", "250000")
        self.assertEqual(rc, 0)
        self.assertIn("::warning::", err)
        self.assertEqual(len(ruta.read_text(encoding="utf-8").splitlines()), 2, "escribe la fila y avisa")
        rc, _, _ = correr("--anotar", "--libro", str(ruta), "--sesion", "session_01XYZ", "--rol", "coordinador",
                          "--tarea", "T-11", "--coste", "1", "--fecha", "2026-12-05", "--tokens", "-3")
        self.assertEqual(rc, 1)
        self.assertEqual(len(ruta.read_text(encoding="utf-8").splitlines()), 2, "un valor mal formado sí es error")


class PorcentajeDeCoordinacion(unittest.TestCase):
    def test_el_resumen_da_el_porcentaje_de_coordinacion_por_semana(self):
        # Semana ISO 2026-S49 (30-11 a 06-12): coordinación 1,0 de 10,0 USD = 10,0 %; semana S50: 3,0 de 10,0 = 30,0 %.
        filas = [
            dict(NUEVA, fecha="2026-12-01", sesion="session_01A", rol="coordinador", tarea="T-1", cost_usd=1.0),
            dict(NUEVA, fecha="2026-12-02", sesion="session_01B", rol="implementador", tarea="T-2", cost_usd=9.0),
            dict(NUEVA, fecha="2026-12-08", sesion="session_01C", rol="coordinador", tarea="T-3", cost_usd=3.0),
            dict(NUEVA, fecha="2026-12-09", sesion="session_01D", rol="implementador", tarea="T-4", cost_usd=7.0),
        ]
        rc, out, _ = correr("--resumen", "--libro", str(libro(*filas)))
        self.assertEqual(rc, 0)
        self.assertRegex(out, r"2026-S49.*coordinación 10,0 %")
        self.assertRegex(out, r"2026-S50.*coordinación 30,0 % \(por encima del objetivo")
        self.assertNotRegex(out.split("2026-S49")[1].split("2026-S50")[0], "por encima del objetivo")


if __name__ == "__main__":
    unittest.main()
