#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: bajada del estado M06 de un run desde el almacén duradero de R2 (T-777)
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Estado M06 desde arc-p
FECHA: 2026-12-12
ESTADO: candidato (solo lectura: baja y extrae; no escribe en R2 ni en main)
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: T-777: los estados M06 de las campañas están archivados en `arc-p/m06/<nombre>_<sha12>.zip` (`almacen_m06_r2.py conservar`),
  no en `ci-productos/territorial/<run>/…` (solo allí está el de aut03); la comparativa de P80 no los encontraba.
ANTERIOR: ninguna (fichero nuevo)
USO: python motor/herramientas/estado_m06_r2.py --nombre ddd-state-RUN-M06-… --sha256 SHA --destino DIR
QUÉ HACE: deduce la clave R2 de (nombre, sha256) como `localizar_artefacto_durable.clave_determinista`, la baja, comprueba que el
  sha256 de lo bajado es el pedido y extrae el zip sin rutas inseguras. Sale con 44 si la clave no existe, con 45 si el sha256 no
  coincide (no extrae nada) y con 2 si falta la configuración de R2.
"""
from __future__ import annotations

import argparse
import re
import sys
import tempfile
from pathlib import Path

import localizar_artefacto_durable as lad

EXIT_NO_EXISTE = 44
EXIT_SHA = 45
EXIT_CONFIG = 2


def bajar_estado(nombre: str, sha256: str, destino: Path, descargar=lad.r2_download) -> int:
    if not re.fullmatch(r"[0-9a-f]{64}", sha256 or ""):
        print(f"::error::ESTADO_M06_SHA_NO_VALIDO: {sha256!r}")
        return EXIT_CONFIG
    clave = lad.clave_determinista(nombre, sha256)
    with tempfile.TemporaryDirectory() as tmp:
        zip_local = Path(tmp) / "estado.zip"
        try:
            descargar(clave, zip_local)
        except lad.R2NoExiste:
            print(f"::error::ESTADO_M06_AUSENTE: {clave}")
            return EXIT_NO_EXISTE
        real = lad.file_sha256(zip_local)
        if real != sha256:
            print(f"::error::ESTADO_M06_SHA_DISTINTO: {clave}: {real} != {sha256}")
            return EXIT_SHA
        lad._extract(zip_local, Path(destino))
    print(f"ESTADO_M06 {clave} -> {destino}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("USO:")[0])
    ap.add_argument("--nombre", required=True)
    ap.add_argument("--sha256", required=True)
    ap.add_argument("--destino", type=Path, required=True)
    a = ap.parse_args(argv)
    if not lad.r2_configurado():
        print("::error::ESTADO_M06_SIN_R2: faltan R2_BUCKET y R2_ACCOUNT_ID")
        return EXIT_CONFIG
    return bajar_estado(a.nombre, a.sha256, a.destino)


if __name__ == "__main__":
    sys.exit(main())
