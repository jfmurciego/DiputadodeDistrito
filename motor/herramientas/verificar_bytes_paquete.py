#!/usr/bin/env python3
"""Descarga el ZIP de un artefacto de Actions y comprueba el sha256 de sus bytes antes de extraerlo.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.0
NOMBRE DE VERSIÓN: Verificación de bytes del paquete de fuentes
FECHA: 2026-12-04
ESTADO: candidato
QUÉ HACE: T-625. La 00 antigua acreditaba el paquete territorial comparando el digest del artefacto con el del
  recibo (motor/herramientas/consumir_par_fuentes_legislatura.py y sus pasos de la 00); en P20 el paquete se bajaba con
  `gh run download` (ya extraído) y nadie comparaba los bytes con `source_package_artifact_sha256`. Aquí:
  1. localiza el artefacto `--name` del run `--run-id` (único y no caducado);
  2. digest de referencia = `--expected` (sin prefijo «sha256:»); vacío → el `digest` que GitHub registró al subirlo;
  3. baja el ZIP (`actions/artifacts/<id>/zip`), calcula su sha256 y lo compara con la referencia;
  4. solo si coinciden, lo extrae en `--dir` (rechaza rutas absolutas o con «..»).
SALIDAS: 0 verificado y extraído; 52 digest distinto o sin digest de referencia (fallo cerrado);
  44 ausente o caducado; 75 cuota de egress de Actions; 42 otro fallo (clasificación de descargar_artefacto).
CAMBIOS: 1.0.1 (T-695): el nombre va codificado en la URL de `?name=` (antes sin codificar).
CAMBIOS: 1.1.0 (T-721): el ZIP se baja con `descargar_artefacto.descargar_zip` (cuota de Actions reintentada con tope y, agotada, copia de R2
  verificada contra el digest de Actions); antes un 503 de cuota salía con 75 al primer intento (P00 47186701552, nac43, job 144557629411).
  Un objeto de R2 con sha256 distinto = 52. La comparación con `--expected` sigue igual.
ANTERIOR: archivo/legacy/herramientas/verificar_bytes_paquete_v1.0.1_20261204.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from typing import Sequence
from urllib.parse import quote

from herramientas import descargar_artefacto as _desc
from herramientas.descargar_artefacto import EXIT_EGRESS, EXIT_MISSING, EXIT_OTHER, clasificar

EXIT_DIGEST = 52


class Fallo(Exception):
    def __init__(self, codigo: int, mensaje: str):
        super().__init__(mensaje)
        self.codigo = codigo


def _norm(digest: object) -> str:
    return str(digest or "").strip().lower().removeprefix("sha256:")


def _gh(args: Sequence[str]) -> bytes:
    proc = subprocess.run(["gh", *args], capture_output=True)
    if proc.returncode != 0:
        salida = (proc.stdout + b"\n" + proc.stderr).decode("utf-8", "replace").strip()
        clase = clasificar(salida)
        codigo = {"missing": EXIT_MISSING, "egress": EXIT_EGRESS}.get(clase, EXIT_OTHER)
        raise Fallo(codigo, f"gh {' '.join(args[:2])}: {salida[-300:]}")
    return proc.stdout


def _artefacto(repo: str, run_id: str, nombre: str) -> dict:
    datos = json.loads(_gh(["api", f"repos/{repo}/actions/runs/{run_id}/artifacts?name={quote(nombre, safe='')}&per_page=100"]))
    vivos = [a for a in datos.get("artifacts") or [] if a.get("name") == nombre and not a.get("expired")]
    if not vivos:
        raise Fallo(EXIT_MISSING, f"ARTIFACT_MISSING: {nombre} (run {run_id}) ausente o caducado")
    if len(vivos) > 1:
        raise Fallo(EXIT_OTHER, f"ARTIFACT_AMBIGUOUS: {len(vivos)} artefactos {nombre} en el run {run_id}")
    return vivos[0]


def _extraer(zip_path: Path, destino: Path) -> None:
    with zipfile.ZipFile(zip_path) as zf:
        for nombre in zf.namelist():
            ruta = PurePosixPath(nombre)
            if ruta.is_absolute() or ".." in ruta.parts:
                raise Fallo(EXIT_DIGEST, f"SOURCE_PACKAGE_DIGEST_BLOCK: ruta no admitida en el ZIP: {nombre}")
        destino.mkdir(parents=True, exist_ok=True)
        zf.extractall(destino)


def verificar(repo: str, run_id: str, nombre: str, esperado: str, destino: Path) -> str:
    artefacto = _artefacto(repo, run_id, nombre)
    remoto = _norm(artefacto.get("digest"))
    referencia = _norm(esperado) or remoto
    if not referencia:
        raise Fallo(EXIT_DIGEST, f"SOURCE_PACKAGE_DIGEST_BLOCK: {nombre} (run {run_id}) sin digest de referencia")
    if remoto and remoto != referencia:
        raise Fallo(EXIT_DIGEST, f"SOURCE_PACKAGE_DIGEST_BLOCK: digest remoto {remoto} != esperado {referencia}")
    with tempfile.TemporaryDirectory() as td:
        zip_path = Path(td) / "artefacto.zip"
        r = _desc.descargar_zip(repo, str(artefacto["id"]), str(zip_path), respaldo=_desc.respaldo_real)  # T-721: cuota + R2
        if r.rc:
            print(f"::error::{r.mensaje}", file=sys.stderr)
            raise Fallo(EXIT_DIGEST if r.rc == _desc.EXIT_DIGEST else r.rc, r.mensaje)
        calculado = hashlib.sha256(zip_path.read_bytes()).hexdigest()
        if calculado != referencia:
            raise Fallo(EXIT_DIGEST,
                        f"SOURCE_PACKAGE_DIGEST_BLOCK: sha256 de los bytes {calculado} != esperado {referencia}")
        try:
            _extraer(zip_path, destino)
        except zipfile.BadZipFile as exc:
            raise Fallo(EXIT_DIGEST, f"SOURCE_PACKAGE_DIGEST_BLOCK: ZIP ilegible: {exc}") from exc
    return calculado


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--repo", required=True)
    p.add_argument("--run-id", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--expected", default="")
    p.add_argument("--dir", required=True, type=Path)
    a = p.parse_args(argv)
    try:
        digest = verificar(a.repo, a.run_id, a.name, a.expected, a.dir)
    except Fallo as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return exc.codigo
    print(f"SOURCE_PACKAGE_DIGEST_OK {a.name} (run {a.run_id}) sha256:{digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
