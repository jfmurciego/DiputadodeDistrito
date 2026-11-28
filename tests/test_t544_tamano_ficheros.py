#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-544 (D-217, informe T-509 D-7): guardia de tamaño. Ningún fichero versionado supera 1 MB salvo los de la lista,
que solo puede encoger. Un fichero de 2 MB fuera de la lista deja este test en rojo."""
from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LISTA = ROOT / "configuracion" / "excepciones_tamano_ficheros.tsv"
LIMITE = 1_000_000  # bytes


def ficheros_versionados(raiz: Path) -> list[str]:
    try:
        salida = subprocess.run(
            ["git", "ls-files", "-z"], cwd=raiz, check=True, capture_output=True
        ).stdout
        return [r.decode("utf-8") for r in salida.split(b"\0") if r]
    except (OSError, subprocess.CalledProcessError):
        rutas = []
        for base, dirs, nombres in os.walk(raiz):
            dirs[:] = [d for d in dirs if d != ".git"]
            rutas += [os.path.relpath(os.path.join(base, n), raiz) for n in nombres]
        return rutas


def leer_excepciones(lista: Path) -> dict[str, int]:
    excepciones: dict[str, int] = {}
    for linea in lista.read_text(encoding="utf-8").splitlines():
        if not linea.strip() or linea.startswith("#"):
            continue
        tamano, ruta = linea.split("\t", 1)
        excepciones[ruta] = int(tamano)
    return excepciones


def infracciones(raiz: Path, excepciones: dict[str, int]) -> list[str]:
    fallos = []
    versionados = set(ficheros_versionados(raiz))
    for ruta in sorted(versionados):
        ruta_abs = raiz / ruta
        if not ruta_abs.is_file() or ruta_abs.is_symlink():
            continue
        tamano = ruta_abs.stat().st_size
        if tamano <= LIMITE:
            continue
        if ruta not in excepciones:
            fallos.append(f"{ruta}: {tamano} bytes, más de {LIMITE} y fuera de la lista")
        elif tamano > excepciones[ruta]:
            fallos.append(f"{ruta}: crece de {excepciones[ruta]} a {tamano} bytes")
    for ruta, tope in sorted(excepciones.items()):
        ruta_abs = raiz / ruta
        if ruta not in versionados or not ruta_abs.is_file():
            fallos.append(f"{ruta}: está en la lista y ya no existe; borra la línea")
        elif ruta_abs.stat().st_size <= LIMITE:
            fallos.append(f"{ruta}: ya no supera {LIMITE} bytes; borra la línea de la lista")
    return fallos


class GuardiaTamanoFicheros(unittest.TestCase):
    def test_arbol_cumple_la_lista(self):
        self.assertEqual([], infracciones(ROOT, leer_excepciones(LISTA)))

    def test_fichero_de_2_mb_fuera_de_la_lista_da_rojo(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            (raiz / "datos.bin").write_bytes(b"\0" * 2_000_000)
            (raiz / "pequeno.txt").write_text("ok", encoding="utf-8")
            fallos = infracciones(raiz, {})
            self.assertEqual(1, len(fallos))
            self.assertIn("datos.bin", fallos[0])

    def test_excepcion_no_puede_crecer_ni_sobrevivir_a_su_fichero(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            (raiz / "a.bin").write_bytes(b"\0" * 1_500_000)
            self.assertEqual([], infracciones(raiz, {"a.bin": 1_500_000}))
            self.assertEqual(1, len(infracciones(raiz, {"a.bin": 1_200_000})))
            self.assertEqual(1, len(infracciones(raiz, {"a.bin": 1_500_000, "b.bin": 2_000_000})))
            (raiz / "a.bin").write_bytes(b"\0" * 10)
            self.assertEqual(1, len(infracciones(raiz, {"a.bin": 1_500_000})))

    def test_lista_bien_formada(self):
        excepciones = leer_excepciones(LISTA)
        self.assertGreater(len(excepciones), 0)
        for ruta, tamano in excepciones.items():
            self.assertGreater(tamano, LIMITE, ruta)


if __name__ == "__main__":
    unittest.main()
