# -*- coding: utf-8 -*-
"""Productos fijos de R2 sin huecos: todo `bajar --fijo X` tiene un productor `subir --fijo X`.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-05 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: tema 6 de ESTADO (orden D-286, tarea B). Un producto «fijo» (`ci-productos/fijos/<F>.json`) se lee sin saber el run: si
  nadie lo escribe, la lectura falla en producción (o, peor, cae a Actions, cuyo almacenamiento está al límite). El test lee
  los workflows y las herramientas reales, exige nombres literales (un nombre calculado no se puede comprobar) y no lee R2.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RX = re.compile(r"producto_r2(?:\.py)?\s+(bajar|subir)\b([^\n]*)")
RX_FIJO = re.compile(r"--fijo[ =]+(\S+)")


def _texto(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\\\n", " ")  # continuaciones de línea del shell


def _lineas_sin_comentario(texto: str):
    for linea in texto.splitlines():
        if not linea.lstrip().startswith("#"):
            yield linea


def usos(textos: dict[str, str]) -> list[tuple[str, str, str]]:
    """(fichero, 'bajar'|'subir', nombre del fijo) de cada uso de `producto_r2 … --fijo X` en los textos dados."""
    salida = []
    for nombre, texto in textos.items():
        for linea in _lineas_sin_comentario(texto):
            for m in RX.finditer(linea):
                f = RX_FIJO.search(m.group(2))
                if f:
                    salida.append((nombre, m.group(1), f.group(1).strip("\"'")))
    return salida


def huecos(textos: dict[str, str]) -> dict:
    u = usos(textos)
    no_literales = sorted({f for _, _, f in u if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", f)})
    escritos = {f for _, a, f in u if a == "subir"}
    leidos = {f for _, a, f in u if a == "bajar"}
    return {"no_literales": no_literales, "sin_productor": sorted(leidos - escritos), "leidos": sorted(leidos),
            "escritos": sorted(escritos)}


def _reales() -> dict[str, str]:
    textos = {}
    for p in sorted((ROOT / ".github" / "workflows").glob("*.yml")):
        textos[p.name] = _texto(p)
    for p in sorted((ROOT / "motor/herramientas").rglob("*")):
        if p.suffix in {".py", ".sh", ".ps1"} and p.name != "producto_r2.py" and p.is_file():
            textos["motor/herramientas/" + p.relative_to(ROOT / "motor/herramientas").as_posix()] = _texto(p)
    return textos


class FijosSinHuecos(unittest.TestCase):
    def test_todo_fijo_leido_tiene_productor_y_hay_fijos(self):
        h = huecos(_reales())
        self.assertEqual([], h["no_literales"], "un nombre de fijo calculado no se puede comprobar")
        self.assertEqual([], h["sin_productor"], "fijo que se lee de R2 y nadie escribe")
        # No vacuo: los dos fijos que existen hoy (snapshot de EleccionesDB y hoja de imágenes).
        self.assertIn("ddd-eleccionesdb-snapshot", h["leidos"])
        self.assertIn("imagenes-distritos-ultimo", h["leidos"])

    def test_control_negativo_un_fijo_leido_sin_productor_se_detecta(self):
        textos = {
            "a.yml": "run: python3 motor/herramientas/producto_r2.py bajar --fijo huerfano --destino x",
            "b.yml": "run: python3 motor/herramientas/producto_r2.py subir --fijo otro --dir y",
        }
        self.assertEqual(["huerfano"], huecos(textos)["sin_productor"])

    def test_control_negativo_nombre_calculado_y_continuacion_de_linea(self):
        textos = {"a.yml": 'python3 motor/herramientas/producto_r2.py subir \\\n  --fijo "$F" --dir y\n'}
        self.assertEqual(["$F"], huecos(_normalizado(textos))["no_literales"])

    def test_los_comentarios_no_cuentan(self):
        textos = {"a.yml": "# producto_r2.py bajar --fijo comentado\nrun: echo hola"}
        self.assertEqual([], huecos(textos)["leidos"])


def _normalizado(textos: dict[str, str]) -> dict[str, str]:
    return {k: v.replace("\\\n", " ") for k, v in textos.items()}


if __name__ == "__main__":
    unittest.main()
