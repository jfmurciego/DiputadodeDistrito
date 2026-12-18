#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""M-A8-10: el pyproject.toml de la raíz hace instalable el motor (`pip install -e .`) y sus versiones salen de los locks de operacion/.

VERSIÓN: 1.0.0
FECHA: 2026-12-18
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: auditoría 18-12-2026 (M-A8-10). El pyproject repite los pines de los locks (pip no lee un lock con hashes como dependencia de un
  paquete); este test falla si alguno se separa de su lock, si aparece un lock sin extra ni nota, o si los metadatos (versión, licencia,
  Python mínimo, pytest) se separan de CITATION.cff y de operacion/Dockerfile. Solo stdlib (tomllib: Python 3.11 o superior).
"""
from __future__ import annotations

import re
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OPERACION = ROOT / "operacion"
PYPROJECT = ROOT / "pyproject.toml"
BASE = "requirements.lock"  # mudanza:vieja
# extra del pyproject → lock del que sale (los pines del lock que NO están ya en el entorno base). GerryChain no es un extra: se instala con --no-deps
EXTRAS = {
    "exacto": "requirements-exacto.lock",  # mudanza:vieja
    "banco-motor": "requirements-banco-motor.lock",  # mudanza:vieja
    "cartografia-nacional": "requirements-cartografia-nacional.lock",  # mudanza:vieja
    "f10-electoral": "requirements-f10-electoral.lock",  # mudanza:vieja
}
# pilas alternativas con pandas 3: no caben junto al entorno base y se instalan en su propio venv, no como extra
PILAS_ALTERNATIVAS = {"requirements-ensemble.lock", "requirements-congreso-piloto.lock", "requirements-gerrychain-m05.lock"}  # mudanza:vieja
# locks completos con hashes de la imagen de CI (M-A8-03): no son un extra, son el entorno base y la pila de GerryChain con hashes
LOCKS_DE_IMAGEN = {"requirements-hashes.lock", "requirements-gerrychain-m05-hashes.lock"}  # mudanza:vieja
PIN = re.compile(r"(?m)^([A-Za-z0-9_.-]+)==([^\s\\]+)")


def normal(nombre: str) -> str:
    return re.sub(r"[-_.]+", "-", nombre).lower()  # PEP 503


def pines_lock(nombre: str) -> dict[str, str]:
    texto = (OPERACION / nombre).read_text(encoding="utf-8")
    return {normal(n): v for n, v in PIN.findall(texto)}


def pines(requisitos: list[str]) -> dict[str, str]:
    salida = {}
    for r in requisitos:
        m = re.fullmatch(r"([A-Za-z0-9_.-]+)==(\S+)", r.strip())
        assert m, f"requisito sin versión exacta: {r!r}"
        salida[normal(m.group(1))] = m.group(2)
    return salida


def pyproject() -> dict:
    return tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))


class Dependencias(unittest.TestCase):
    def test_las_dependencias_son_las_del_lock_base(self):
        self.assertEqual(pines(pyproject()["project"]["dependencies"]), pines_lock(BASE))

    def test_cada_extra_es_su_lock_sin_lo_que_ya_trae_el_entorno_base(self):
        extras = pyproject()["project"]["optional-dependencies"]
        base = pines_lock(BASE)
        for extra, lock in EXTRAS.items():
            with self.subTest(extra=extra):
                esperado = {n: v for n, v in pines_lock(lock).items() if n not in base}
                self.assertTrue(esperado, f"{lock} no aporta nada sobre el entorno base")
                self.assertEqual(pines(extras[extra]), esperado)

    def test_todo_lock_tiene_extra_o_esta_declarado_como_pila_alternativa(self):
        locks = {p.name for p in OPERACION.glob("requirements*.lock")}
        self.assertEqual(locks, {BASE, *EXTRAS.values(), *PILAS_ALTERNATIVAS, *LOCKS_DE_IMAGEN},
                         "lock nuevo (o retirado): añade su extra a pyproject.toml y a EXTRAS, o decláralo pila alternativa")

    def test_el_extra_de_pruebas_es_el_pytest_de_la_imagen_de_ci(self):
        # M-A8-03: pytest ya no se instala suelto en la imagen: entra en el lock con hashes de la imagen de CI
        lock = (OPERACION / "requirements-hashes.lock").read_text(encoding="utf-8")  # mudanza:vieja
        self.assertEqual(pines(pyproject()["project"]["optional-dependencies"]["pruebas"]),
                         dict(re.findall(r"(?m)^(pytest)==([0-9.]+)", lock)))

    def test_los_extras_no_declaran_nada_fuera_de_la_lista(self):
        self.assertEqual(set(pyproject()["project"]["optional-dependencies"]), {*EXTRAS, "pruebas"})


class Metadatos(unittest.TestCase):
    def test_version_y_licencia_son_las_de_citation(self):
        cff = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
        proyecto = pyproject()["project"]
        self.assertEqual(proyecto["version"], re.search(r'(?m)^version: "([^"]+)"$', cff).group(1))
        self.assertEqual(proyecto["license"]["text"], re.search(r"(?m)^license: (\S+)$", cff).group(1))

    def test_python_minimo_cubre_la_imagen_de_ci(self):
        imagen = re.search(r"(?m)^FROM python:(\d+)\.(\d+)", (OPERACION / "Dockerfile").read_text(encoding="utf-8"))  # mudanza:vieja
        minimo = re.fullmatch(r">=(\d+)\.(\d+)", pyproject()["project"]["requires-python"])
        self.assertTrue(imagen and minimo)
        self.assertLessEqual(tuple(map(int, minimo.groups())), tuple(map(int, imagen.groups())))


class Paquetes(unittest.TestCase):
    def test_los_paquetes_salen_de_motor_y_de_las_pruebas(self):
        setuptools = pyproject()["tool"]["setuptools"]
        self.assertEqual(setuptools["package-dir"], {"": "motor", "tests": "pruebas/tests"})
        for nombre in setuptools["packages"]:
            with self.subTest(paquete=nombre):
                carpeta = ROOT / setuptools["package-dir"].get(nombre, setuptools["package-dir"][""]) / ("" if nombre == "tests" else nombre)
                self.assertTrue(carpeta.is_dir(), carpeta)
                if nombre != "herramientas":  # `herramientas` es un paquete sin __init__ (espacio de nombres), como con PYTHONPATH=motor
                    self.assertTrue((carpeta / "__init__.py").is_file(), carpeta)

    def test_los_imports_del_motor_y_de_las_pruebas_tienen_paquete(self):
        # lo que importan las pruebas por nombre de carpeta (no se renombra nada: `modulos/0X_*` y `herramientas/` siguen igual)
        paquetes = set(pyproject()["tool"]["setuptools"]["packages"])
        for nombre in ("ddd_core", "ddd_ensemble", "ddd_motor2", "herramientas", "tests"):
            self.assertIn(nombre, paquetes)


if __name__ == "__main__":
    unittest.main()
