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

ROOT = Path(__file__).resolve().parents[2]
LISTA = ROOT / "motor/configuracion" / "excepciones_tamano_ficheros.tsv"
LIMITE = 1_000_000  # bytes


def ficheros_versionados(raiz: Path) -> list[str] | None:
    """Ficheros del índice de git, o None si no hay git ni .git (imagen Docker de la CI: .dockerignore los quita)."""
    try:
        salida = subprocess.run(
            ["git", "ls-files", "-z"], cwd=raiz, check=True, capture_output=True
        ).stdout
        return [r.decode("utf-8") for r in salida.split(b"\0") if r]
    except (OSError, subprocess.CalledProcessError):
        return None


def ficheros_en_disco(raiz: Path) -> list[str]:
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


def _logico(ruta: str) -> str:
    """T-754: la lista (dato del motor) nombra lo que vive bajo motor/ sin ese prefijo; lo demás, por su ruta en el repo."""
    if ruta.startswith("archivo/legacy/"):  # T-762: la lista nombra las copias archivadas por su nombre lógico (mudanza:vieja)
        return ruta[len("archivo/"):]
    return ruta[len("motor/"):] if ruta.startswith("motor/") else ruta


def infracciones(raiz: Path, excepciones: dict[str, int], versionados: list[str] | None = None) -> list[str]:
    """Con índice de git (el parámetro o `git ls-files`) se comprueba todo. Sin él (imagen de la CI, que no trae `.git`
    ni los ficheros que `.dockerignore` excluye) solo se miden los ficheros presentes: «ya no existe» no se puede
    distinguir de «no entra en la imagen», y esa comprobación queda para el job que ve el índice."""
    if versionados is None:
        versionados = ficheros_versionados(raiz)
    con_indice = versionados is not None
    presentes = sorted(set(versionados) if con_indice else ficheros_en_disco(raiz))
    fallos = []
    for ruta in presentes:
        ruta_abs = raiz / ruta
        if not ruta_abs.is_file() or ruta_abs.is_symlink():
            continue
        tamano = ruta_abs.stat().st_size
        if tamano <= LIMITE:
            continue
        nombre = _logico(ruta)
        if nombre not in excepciones:
            fallos.append(f"{ruta}: {tamano} bytes, más de {LIMITE} y fuera de la lista")
        elif tamano > excepciones[nombre]:
            fallos.append(f"{ruta}: crece de {excepciones[nombre]} a {tamano} bytes")
    if con_indice:
        indice = {_logico(r): r for r in versionados}
        for ruta in sorted(excepciones):
            ruta_abs = raiz / indice.get(ruta, ruta)
            if ruta not in indice or not ruta_abs.is_file():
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
            for indice in (None, ["datos.bin", "pequeno.txt"]):  # sin índice (imagen CI) y con él
                fallos = infracciones(raiz, {}, indice)
                self.assertEqual(1, len(fallos), indice)
                self.assertIn("datos.bin", fallos[0])

    def test_excepcion_no_puede_crecer_ni_sobrevivir_a_su_fichero(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            (raiz / "a.bin").write_bytes(b"\0" * 1_500_000)
            git = ["a.bin"]
            self.assertEqual([], infracciones(raiz, {"a.bin": 1_500_000}, git))
            self.assertEqual(1, len(infracciones(raiz, {"a.bin": 1_200_000}, git)))
            self.assertEqual(1, len(infracciones(raiz, {"a.bin": 1_500_000, "b.bin": 2_000_000}, git)))
            self.assertEqual(1, len(infracciones(raiz, {"a.bin": 1_500_000}, [])))  # fuera del índice
            (raiz / "a.bin").write_bytes(b"\0" * 10)
            self.assertEqual(1, len(infracciones(raiz, {"a.bin": 1_500_000}, git)))

    def test_imagen_sin_git_no_confunde_ausente_con_borrado(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)  # sin .git ni el fichero de la lista: lo que ve la imagen de la CI
            self.assertEqual([], infracciones(raiz, {"inputs/partes/x.zip.part00": 1_500_000}))

    def test_lista_bien_formada(self):
        excepciones = leer_excepciones(LISTA)
        self.assertGreater(len(excepciones), 0)
        for ruta, tamano in excepciones.items():
            self.assertGreater(tamano, LIMITE, ruta)


if __name__ == "__main__":
    unittest.main()
