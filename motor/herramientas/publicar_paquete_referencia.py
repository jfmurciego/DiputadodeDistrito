#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Publica como release público los paquetes de fuentes de referencia para la reproducción por un tercero.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.0
NOMBRE DE VERSIÓN: Paquetes de fuentes de referencia (P79)
FECHA: 2026-12-14
ESTADO: candidato
CAMBIOS 1.1.0: el paquete se lee primero de la ruta por territorio (`fuentes/por-territorio/nacionales/<provincia>/2025/paquete.zip`, que dejó P71 y es la que consumen los lectores) y solo si falta de `arc-e/paquetes-p10/<package_sha256>.zip`. La comprobación del bundle por `package_sha256` no cambia. MOTIVO: la simulación 49253115700 dio FALTA_ORIGEN en nac22: `arc-e/` ya no tiene el objeto.
ANTERIOR: archivo/legacy/herramientas/publicar_paquete_referencia_v1.0.0_20261212.py
MOTIVO: la guía `documentacion/REPRODUCCION_POR_TERCEROS.md` necesita que el paquete de fuentes con el que se generó un mapa
  sea público y verificable. Ficha: `documentacion/autorizaciones/2026-12-12_paquetes-fuentes-reproduccion.md`.
QUÉ HACE: por cada territorio de la lista cerrada REFERENCIA (nac22 Huesca, nac51 Ceuta), lee su `package_sha256` del contrato,
  baja su paquete de R2 (ruta por territorio; si falta, `arc-e/paquetes-p10/<package_sha256>.zip`) y comprueba que el zip contiene el bundle cuyo sha256 es `package_sha256`
  (`GUIA_FUENTES_R2.md`). Simulación (por defecto): solo baja y comprueba, escribe el informe. Publicación (`--publicar`): crea
  el release `fuente-paquete-referencia-2025` con los zips tal cual y `SHA256SUMS`; si el release ya existe falla (no pisa).
NO HACE: escribir en R2, borrar nada, tocar `main`, publicar territorios fuera de la lista.
USO: python motor/herramientas/publicar_paquete_referencia.py [--publicar] --trabajo DIR
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[2]
TAG = "fuente-paquete-referencia-2025"
REFERENCIA = {"nac22": "Huesca", "nac51": "Ceuta"}
RUTA_TERRITORIO = {"nac22": "fuentes/por-territorio/nacionales/huesca/2025/paquete.zip",
                   "nac51": "fuentes/por-territorio/nacionales/ceuta/2025/paquete.zip"}


def package_sha256(territorio: str, root: Path = ROOT) -> str:
    texto = (root / f"motor/territorios/{territorio}/config/{territorio}_2025.yaml").read_text(encoding="utf-8")
    m = re.search(r"^\s*package_sha256:\s*([0-9a-f]{64})\s*$", texto, re.M)
    if not m:
        raise SystemExit(f"PAQUETE_SIN_SHA {territorio}: el contrato no declara package_sha256")
    return m.group(1)


def sha256_fichero(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def comprobar_zip(ruta: Path, esperado: str) -> str:
    """Devuelve el nombre del miembro cuyo sha256 es `esperado`; si no hay ninguno, PAQUETE_DISTINTO."""
    with zipfile.ZipFile(ruta) as z:
        for n in sorted(z.namelist()):
            if hashlib.sha256(z.read(n)).hexdigest() == esperado:
                return n
    raise SystemExit(f"PAQUETE_DISTINTO {ruta.name}: ningún miembro del zip tiene sha256 {esperado}")


def bajar_r2(clave: str, destino: Path) -> None:
    import os
    from herramientas import aws_r2
    ep = f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com"
    aws_r2.ejecutar(["s3", "cp", f"s3://{os.environ['R2_BUCKET']}/{clave}", str(destino), "--only-show-errors"], ep, check=True)


def preparar(trabajo: Path, bajar: Callable[[str, Path], None] = bajar_r2, root: Path = ROOT) -> list[dict]:
    trabajo.mkdir(parents=True, exist_ok=True)
    filas = []
    for t, nombre in sorted(REFERENCIA.items()):
        sha = package_sha256(t, root)
        destino = trabajo / f"paquete_{t}_2025_{sha[:12]}.zip"
        errores = []
        for clave in (RUTA_TERRITORIO[t], f"arc-e/paquetes-p10/{sha}.zip"):  # primero la ruta por territorio (P71), luego arc-e
            try:
                bajar(clave, destino)
                origen = clave
                break
            except Exception as e:
                errores.append(f"{clave}: {e}")
        else:  # sin el objeto no hay nada que publicar
            raise SystemExit(f"FALTA_ORIGEN {t}: " + " | ".join(errores))
        miembro = comprobar_zip(destino, sha)
        filas.append({"territorio": t, "provincia": nombre, "package_sha256": sha, "miembro_bundle": miembro,
                      "origen_r2": origen, "fichero": destino.name, "sha256_zip": sha256_fichero(destino), "bytes": destino.stat().st_size})
    (trabajo / "SHA256SUMS").write_text("".join(f"{f['sha256_zip']}  {f['fichero']}\n" for f in filas), encoding="utf-8")
    return filas


def publicar(trabajo: Path, filas: list[dict]) -> None:
    notas = ("Paquetes de fuentes (población INE 65034 y seccionado censal 2025) con los que se generaron los mapas de Huesca y Ceuta.\n"
             "Sirven para reproducir el territorio según documentacion/REPRODUCCION_POR_TERCEROS.md. Cada zip contiene el bundle "
             "cuyo sha256 es el `package_sha256` del contrato del territorio (tabla en el informe). Los datos son del INE, "
             "reutilizables con atribución; el código y el resto, según la LICENSE del repositorio.\n\n"
             + "".join(f"- {f['provincia']} ({f['territorio']}): package_sha256 {f['package_sha256']}\n" for f in filas))
    activos = [str(trabajo / f["fichero"]) for f in filas] + [str(trabajo / "SHA256SUMS")]
    subprocess.run(["gh", "release", "create", TAG, *activos, "--title", "Fuentes de referencia para reproducir Huesca y Ceuta",
                    "--notes", notas], check=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--trabajo", type=Path, default=None)
    ap.add_argument("--publicar", action="store_true")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT / "motor"))
    with tempfile.TemporaryDirectory() as td:
        trabajo = a.trabajo or Path(td)
        filas = preparar(trabajo)
        print(json.dumps(filas, ensure_ascii=False, indent=2))
        if a.publicar:
            publicar(trabajo, filas)
            print(f"PAQUETE_REFERENCIA_PUBLICADO {TAG}")
        else:
            print("PAQUETE_REFERENCIA_SIMULADO (no se ha publicado nada)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
