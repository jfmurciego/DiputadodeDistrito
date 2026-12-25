#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: test de gobernanza T-553 (Seguridad 4) — permisos declarados y acciones fijadas por sha en los workflows
VERSIÓN: 1.0.3
CAMBIOS 1.0.3: M-A7-04 (auditoría 18-12): `test_todo_job_tiene_timeout`: todo job sin `uses:` declara `timeout-minutes` (entero de 1 a 360). Sin él GitHub
  deja colgado un job hasta 6 h reteniendo el runner y el grupo de concurrencia. Con control negativo.
CAMBIOS 1.0.2: T-677 (T-554): la P40 declara permisos en todos sus jobs y sale de PENDIENTES.
CAMBIOS 1.0.1: T-591a-3c: la 00 y la Legislatura se borran; sus aserciones se retiran con gemelo o motivo (ver documentacion/registro).
FECHA: 2026-12-18
ANTERIOR: archivo/legacy/tests/test_t553_permisos_workflows_v1.0.2_20261218.py
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: un workflow o un job sin `permissions:` recibe los permisos por defecto del repositorio, y una acción de terceros
  por etiqueta puede cambiar sin que cambie el workflow. Falla si un workflow no declara sus permisos arriba, si un job
  no declara los suyos (salvo los ficheros de PENDIENTES), si se usa `write-all`/`read-all` o si una acción externa no
  va fijada por un sha de 40 caracteres.
"""
import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WF_DIR = ROOT / ".github" / "workflows"
SHA = re.compile(r"@[0-9a-f]{40}$")

# Cadena de la P00 y de la P40: sus jobs aún heredan el bloque de arriba. No se tocan en T-553 (un permiso de menos
# rompe la 00 o la publicación); cuando un fichero quede completo, sale de esta lista (el test lo exige).
PENDIENTES = {
    "p10-fuentes.yml": "llamado por la P00",
    "p20-distritos.yml": "llamado por la P00",
    "p30-resultados-electorales.yml": "llamado por la P00",
    "p70-archivo.yml": "llamado por la P00",
    "_reutilizable-puerta-validacion.yml": "llamado por la P00 y la P70",
    "p00-cadena.yml": "P00 Campaña; T-553 no toca la cadena P00/P40",
}


def problemas(texto, exigir_jobs=True):
    """Lista de problemas de permisos y de fijación de acciones de un workflow (texto YAML)."""
    d = yaml.safe_load(texto) or {}
    out = []
    if "permissions" not in d:
        out.append("sin permissions arriba")
    bloques = [("workflow", d.get("permissions"))]
    for nombre, job in (d.get("jobs") or {}).items():
        if "permissions" in job:
            bloques.append((nombre, job["permissions"]))
        elif exigir_jobs:
            out.append(f"job {nombre} sin permissions")
        usos = [job.get("uses")] + [s.get("uses") for s in job.get("steps") or []]
        for u in filter(None, usos):
            if not u.startswith("./") and not SHA.search(u):
                out.append(f"job {nombre}: {u} sin sha")
    for nombre, p in bloques:
        if isinstance(p, str):
            out.append(f"{nombre}: permissions {p}")
    return out


def sin_timeout(texto):
    """Jobs sin `uses:` que no declaran `timeout-minutes` (entero de 1 a 360); los que llaman a un reutilizable lo heredan de sus jobs."""
    d = yaml.safe_load(texto) or {}
    out = []
    for nombre, job in (d.get("jobs") or {}).items():
        if "uses" in job:
            continue
        t = job.get("timeout-minutes")
        if isinstance(t, bool) or not isinstance(t, int) or not 1 <= t <= 360:
            out.append(nombre)
    return out


class PermisosWorkflows(unittest.TestCase):
    def test_detecta_un_workflow_sin_permisos(self):
        malo = (
            "on: push\njobs:\n  a:\n    runs-on: ubuntu-latest\n"
            "    steps:\n      - uses: actions/checkout@v4\n"
        )
        self.assertEqual(
            problemas(malo),
            ["sin permissions arriba", "job a sin permissions", "job a: actions/checkout@v4 sin sha"],
        )
        bueno = (
            "on: push\npermissions: {}\njobs:\n  a:\n    permissions:\n      contents: read\n"
            "    runs-on: ubuntu-latest\n    steps:\n"
            "      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1\n"
        )
        self.assertEqual(problemas(bueno), [])
        self.assertEqual(problemas("on: push\npermissions: write-all\njobs: {}\n"), ["workflow: permissions write-all"])

    def test_todos_los_workflows(self):
        ficheros = sorted(WF_DIR.glob("*.y*ml"))
        self.assertTrue(ficheros)
        for f in ficheros:
            with self.subTest(workflow=f.name):
                self.assertEqual(problemas(f.read_text(encoding="utf-8"), f.name not in PENDIENTES), [])

    def test_detecta_un_job_sin_timeout(self):
        malo = (
            "on: push\npermissions: {}\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps: []\n"
            "  b:\n    runs-on: ubuntu-latest\n    timeout-minutes: 0\n    steps: []\n"
            "  c:\n    runs-on: ubuntu-latest\n    timeout-minutes: '15'\n    steps: []\n"
            "  d:\n    runs-on: ubuntu-latest\n    timeout-minutes: 400\n    steps: []\n"
            "  e:\n    uses: ./.github/workflows/x.yml\n"
            "  f:\n    runs-on: ubuntu-latest\n    timeout-minutes: 15\n    steps: []\n"
        )
        self.assertEqual(sin_timeout(malo), ["a", "b", "c", "d"])

    def test_todo_job_tiene_timeout(self):
        ficheros = sorted(WF_DIR.glob("*.y*ml"))
        self.assertTrue(ficheros)
        for f in ficheros:
            with self.subTest(workflow=f.name):
                self.assertEqual(sin_timeout(f.read_text(encoding="utf-8")), [],
                                 "declara `timeout-minutes` en cada job (máximo observado + margen; no recortes los largos)")

    def test_pendientes_solo_mientras_falten(self):
        for nombre in PENDIENTES:
            with self.subTest(workflow=nombre):
                f = WF_DIR / nombre
                self.assertTrue(f.exists(), "fichero de PENDIENTES que ya no existe: quítalo de la lista")
                self.assertTrue(
                    problemas(f.read_text(encoding="utf-8")),
                    "ya declara permisos en todos sus jobs: quítalo de PENDIENTES",
                )


if __name__ == "__main__":
    unittest.main()
