#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ver el visor v2 en local con las secciones censales y la rotación, sin publicar (T-119).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.2 · FECHA: 2026-12-08 · ESTADO: candidato
CAMBIOS: 1.0.2 (T-762 2/4): el visor v2 vive en web/visor/v2; la URL local pasa a /web/visor/v2/ y el servidor responde
  /web/web/textos.md (lo que pide `data-textos="../../web/textos.md"` desde ahí) con web/textos.md, como el `sed` de P40/P90.
CAMBIOS 1.0.1 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/herramientas/ver_visor_v2_local_v1.0.1_20261208.py
ANTERIOR (1.0.1): archivo/legacy/herramientas/ver_visor_v2_local_v1.0.0_20261207.py
ANTERIOR (1.0.0): ninguna (fichero nuevo)
QUÉ HACE: reconstruye el seccionado INE 2025 de motor/inputs/partes (sha256 verificado), genera web/visor/v2/datos/secciones/ y
  web/visor/v2/datos/rotacion.json (no versionados) y sirve el repositorio en http://localhost:8000/web/visor/v2/ (Ctrl+C para parar).
  Funciona igual en Windows PowerShell, macOS y Linux. Necesita internet (MapLibre) y geopandas (`pip install geopandas`).
Uso (desde la raíz del repositorio): python motor/herramientas/ver_visor_v2_local.py [--puerto 8000] [--sin-servidor]
"""
from __future__ import annotations

import argparse
import functools
import hashlib
import http.server
import sys
import webbrowser
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]  # T-754: raíz del repositorio (la herramienta vive en motor/herramientas)
sys.path.insert(0, str(RAIZ / "motor/herramientas"))
ZIP_SHA = "55c9da7e34d3bb3cb725400c35b58e72f4db2ea8321ef91237a89e708d2dbcc4"


def reconstruir(destino: Path) -> Path:
    zp = destino / "seccionado_2025.zip"
    if zp.exists() and hashlib.sha256(zp.read_bytes()).hexdigest() == ZIP_SHA:
        return zp
    datos = b"".join((RAIZ / "motor/inputs" / "partes" / f"seccionado_2025.zip.part0{i}").read_bytes() for i in range(3))
    if hashlib.sha256(datos).hexdigest() != ZIP_SHA:
        raise SystemExit("El seccionado reconstruido no coincide con el sha256 esperado.")
    destino.mkdir(parents=True, exist_ok=True)
    zp.write_bytes(datos)
    return zp


def ruta_local(ruta: str) -> str:
    """T-762: `data-textos="../../web/textos.md"` de index.html (sin tocar: es lo publicado) pide /web/web/textos.md desde
    /web/visor/v2/; P40 y P90 lo reescriben con `sed` al publicar. El servidor local lo sirve desde web/textos.md."""
    base, sep, resto = ruta.partition("?")
    return "/web/textos.md" + sep + resto if base == "/web/web/textos.md" else ruta


class Manejador(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path):
        return super().translate_path(ruta_local(path))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--puerto", type=int, default=8000)
    ap.add_argument("--sin-servidor", action="store_true")
    a = ap.parse_args(argv)
    import generar_rotacion_visor as gr
    import generar_secciones_visor as gs
    zp = reconstruir(RAIZ / "motor/inputs" / "reconstruido")
    gs.generar(zp, RAIZ / "web/visor" / "v2" / "datos" / "secciones", RAIZ / "motor/datos" / "composicion",
               indice=RAIZ / "datos/abiertos" / "INDEX.json")
    gr.generar(RAIZ / "web/visor" / "v2" / "datos" / "rotacion.json", RAIZ / "datos" / "resultados" / "historico" / "rotacion", RAIZ / "motor/datos" / "composicion")
    if a.sin_servidor:
        return 0
    url = f"http://localhost:{a.puerto}/web/visor/v2/"
    print(f"Abre {url} (elige una provincia, pulsa «Secciones» y acerca el mapa). Ctrl+C para parar.")
    webbrowser.open(url)
    h = functools.partial(Manejador, directory=str(RAIZ))
    http.server.ThreadingHTTPServer(("127.0.0.1", a.puerto), h).serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
