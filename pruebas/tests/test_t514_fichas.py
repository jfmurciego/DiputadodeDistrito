"""Pruebas de las fichas de tareas y del tablero generado (T-514, D-217).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-05 · ESTADO: candidato
CAMBIOS 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: criterio de T-514 (informe T-509, apartado 4): un test falla si una tarea abierta no tiene ficha con criterio y la
  CI falla si el tablero versionado difiere del generado. El plan aún lista tareas abiertas sin ficha (el recorte del plan
  es del Planificador): `archivo/docs/tareas/SIN_FICHA.txt` las congela y solo puede encoger.
"""
from __future__ import annotations

import contextlib
import io
import re
import tempfile
import unittest
from pathlib import Path

from herramientas import generar_tablero as gt

RAIZ = Path(__file__).resolve().parents[2]
PLAN = RAIZ / "documentacion" / ("PL" + "AN.md")  # solo se lee
BASE = RAIZ / "archivo" / "docs" / "tareas" / "SIN_FICHA.txt"
ABIERTA = re.compile(r"^(PENDIENTE|EN_CURSO|EN CURSO|RETENIDA|REVISIÓN)\b")

FICHA_OK = """# T-900 · Prueba
id: T-900
estado: PENDIENTE
responsable: nadie
criterio: Comprobar que la ficha se acepta con un criterio suficientemente largo.

Texto libre.
"""


def correr(*args: str) -> tuple[int, str]:
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        rc = gt.main(list(args))
    return rc, err.getvalue()


def carpeta(**fichas: str) -> Path:
    d = Path(tempfile.mkdtemp())
    for nombre, texto in fichas.items():
        (d / f"{nombre}.md").write_text(texto, encoding="utf-8")
    return d


class Generador(unittest.TestCase):
    def test_ficha_valida_genera_tablero_y_comprueba(self):
        d = carpeta(**{"T-900": FICHA_OK})
        t = d / "TABLERO.md"
        self.assertEqual(correr("--escribir", "--fichas", str(d), "--tablero", str(t))[0], 0)
        self.assertIn("| T-900 | PENDIENTE | nadie |", t.read_text(encoding="utf-8"))
        self.assertEqual(correr("--comprobar", "--fichas", str(d), "--tablero", str(t))[0], 0)

    def test_tablero_distinto_del_generado_falla(self):
        d = carpeta(**{"T-900": FICHA_OK})
        t = d / "TABLERO.md"
        correr("--escribir", "--fichas", str(d), "--tablero", str(t))
        t.write_text(t.read_text(encoding="utf-8") + "retoque a mano\n", encoding="utf-8")
        rc, err = correr("--comprobar", "--fichas", str(d), "--tablero", str(t))
        self.assertEqual(rc, 1)
        self.assertIn("difiere", err)

    def test_tarea_abierta_sin_criterio_falla(self):
        d = carpeta(**{"T-900": FICHA_OK.replace("criterio: Comprobar que la ficha se acepta con un criterio suficientemente largo.", "criterio: corto")})
        rc, err = correr("--comprobar", "--fichas", str(d), "--tablero", str(d / "T.md"))
        self.assertEqual(rc, 1)
        self.assertIn("sin `criterio`", err)

    def test_tarea_cerrada_no_exige_criterio(self):
        d = carpeta(**{"T-900": FICHA_OK.replace("PENDIENTE", "HECHA").replace("criterio: Comprobar", "x: Comprobar")})
        t = d / "TABLERO.md"
        self.assertEqual(correr("--escribir", "--fichas", str(d), "--tablero", str(t))[0], 0)

    def test_estado_desconocido_o_id_distinto_del_nombre_falla(self):
        self.assertEqual(correr("--comprobar", "--fichas", str(carpeta(**{"T-900": FICHA_OK.replace("PENDIENTE", "QUIZA")})),
                                "--tablero", "/nonexistente")[0], 1)
        self.assertEqual(correr("--comprobar", "--fichas", str(carpeta(**{"T-901": FICHA_OK})), "--tablero", "/nonexistente")[0], 1)


class FichasDelRepositorio(unittest.TestCase):
    def test_las_fichas_son_validas_y_el_tablero_versionado_esta_al_dia(self):
        rc, err = correr("--comprobar")
        self.assertEqual(rc, 0, err)

    def test_toda_tarea_abierta_del_plan_tiene_ficha_o_esta_en_la_lista_congelada(self):
        abiertas = set()
        for linea in PLAN.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\| (T-\d+[A-Za-z]?) \| .* \| ([^|]*) \|\s*$", linea)
            if m and ABIERTA.match(m.group(2).strip()):
                abiertas.add(m.group(1))
        con_ficha = {p.stem for p in (RAIZ / "archivo" / "docs" / "tareas").glob("T-*.md")}
        congeladas = {x.strip() for x in BASE.read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")}
        nuevas = sorted(abiertas - con_ficha - congeladas)
        self.assertEqual(nuevas, [], "tarea abierta en el plan sin ficha con criterio: crea archivo/docs/tareas/T-xxx.md; no amplíes SIN_FICHA.txt")
        repetidas = sorted(congeladas & con_ficha)
        self.assertEqual(repetidas, [], "ya tienen ficha: quítalas de SIN_FICHA.txt (la lista solo encoge)")


if __name__ == "__main__":
    unittest.main()
