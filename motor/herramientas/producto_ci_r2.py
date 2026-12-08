#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Productos de CI en R2 con su sha256 (T-598a, D-233/D-242): sustituye a `actions/upload-artifact` en P40, P50, P70 y P80.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.1
NOMBRE DE VERSIÓN: Producto de CI en R2
FECHA: 2026-12-03
ESTADO: candidato
ANTERIOR: archivo/legacy/herramientas/producto_ci_r2_v1.0.0_20261201.py (fichero nuevo)
CAMBIOS: 1.0.1 (T-717): `_aws` usa `aws_r2.ejecutar`: tiempo agotado o red caída falla cerrado con PRODUCTO_R2_FALLO y el código AWS_*; sin CLI, igual que antes.
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: los artefactos de Actions caducan, consumen la cuota de almacenamiento y la nube no los descarga. El producto de cada job se
  guarda en R2 en el mismo job, con su sha256, y el job que lo recibe lo baja de R2 y lo verifica antes de usarlo. Solo biblioteca
  estándar y la CLI `aws` del runner (como P71 y `almacen_m06_r2`); sin boto3 ni pip.
QUÉ HACE:
  `subir --flujo p80 --nombre bateria-motor RUTA...`: empaqueta las rutas (globs relativos al directorio actual) en un tar.gz,
  calcula su sha256, lo sube a `ci-productos/<flujo>/<run>/<nombre>.tar.gz` (sin el intento: un «Re-run failed jobs» encuentra lo que subió el intento anterior; el job que se repite pisa su propio producto) con el metadato `sha256` y un `.sha256` al lado,
  comprueba con `head-object` tamaño y metadato, e imprime `PRODUCTO_R2 clave=… sha256=… bytes=… ficheros=…` (el log es lo único que
  se lee desde la nube) y lo añade al resumen del job. `--base DIR` toma las rutas relativas a DIR. `--si-vacio error|aviso|ignorar` (por defecto `aviso`: lo que hacía
  `if-no-files-found: warn`).
  `bajar --flujo p80 --nombre plan [--destino .]`: baja el tar.gz, comprueba su sha256 contra el `.sha256` de R2 (y contra `--sha256`
  si se da) y lo extrae. `bajar --carpeta competicion` baja todos los de una subcarpeta (el traspaso de una matriz). Código 45 = el
  sha256 no coincide: se para.
CLAVES DE ENTORNO: AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, R2_ACCOUNT_ID, R2_BUCKET (las del repositorio), GITHUB_RUN_ID.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
_RAIZ_T717 = str(__import__("pathlib").Path(__file__).resolve().parents[1])
if _RAIZ_T717 not in __import__("sys").path:
    __import__("sys").path.insert(0, _RAIZ_T717)
try:  # T-717: aws con timeouts; copiada sin el paquete (tests, runners), el módulo vecino
    from herramientas import aws_r2  # noqa: E402
except ImportError:
    import aws_r2  # noqa: E402

RAIZ = "ci-productos"
SALIDA_SHA_DISTINTO = 45
SALIDA_CONFIG = 2


class ProductoError(Exception):
    def __init__(self, codigo: int, mensaje: str):
        super().__init__(mensaje)
        self.codigo = codigo


def clave_producto(flujo: str, run: str, nombre: str) -> str:
    for parte in (flujo, nombre):
        if not parte or parte.startswith("/") or ".." in parte.split("/"):
            raise ProductoError(SALIDA_CONFIG, f"PRODUCTO_NOMBRE_INVALIDO: {parte!r}")
    return f"{RAIZ}/{flujo}/{run}/{nombre}.tar.gz"


def sha256_de(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def _config() -> dict[str, str]:
    faltan = [n for n in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "R2_ACCOUNT_ID", "R2_BUCKET") if not os.environ.get(n)]
    if faltan:
        raise ProductoError(SALIDA_CONFIG, f"PRODUCTO_SIN_CLAVES_R2: faltan {', '.join(faltan)} (secretos y variables del repositorio); el producto no se ha guardado.")
    return {"bucket": os.environ["R2_BUCKET"], "endpoint": f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com"}


def _aws(args: list[str], cfg: dict[str, str], *, check: bool = True) -> subprocess.CompletedProcess:
    env = dict(os.environ, AWS_DEFAULT_REGION="auto", AWS_MAX_ATTEMPTS="5", AWS_RETRY_MODE="standard")
    try:
        p = aws_r2.ejecutar(args, cfg["endpoint"], capture_output=True, text=True, env=env)
    except aws_r2.AwsFallo as exc:  # T-717: sin CLI, tiempo agotado o red: fallo cerrado con su código
        if exc.codigo == "AWS_SIN_CLI":
            raise ProductoError(SALIDA_CONFIG, "PRODUCTO_SIN_AWS_CLI: el runner no trae la CLI aws; el producto no se ha guardado.") from None
        raise ProductoError(1, f"PRODUCTO_R2_FALLO: {exc}") from exc
    if check and p.returncode != 0:
        raise ProductoError(1, f"PRODUCTO_R2_FALLO: aws {' '.join(args[:2])} rc={p.returncode}: {(p.stderr or '').strip()[:300]}")
    return p


def _resumen(texto: str) -> None:
    destino = os.environ.get("GITHUB_STEP_SUMMARY")
    if destino:
        with open(destino, "a", encoding="utf-8") as f:
            f.write(texto + "\n")


def _contexto(args) -> str:
    run = args.run or os.environ.get("GITHUB_RUN_ID", "")
    if not run:
        raise ProductoError(SALIDA_CONFIG, "PRODUCTO_SIN_RUN: falta --run o GITHUB_RUN_ID")
    return run


def _expandir(patrones: list[str]) -> list[str]:
    salida: set[str] = set()
    for p in patrones:
        for linea in p.splitlines():
            linea = linea.strip()
            if not linea:
                continue
            salida.update(os.path.normpath(r) for r in glob.glob(linea, recursive=True, include_hidden=True))
    return sorted(salida)


def empaquetar(rutas: list[str], destino: Path) -> int:
    """tar.gz con las rutas tal cual (relativas); un directorio entra entero. Devuelve el número de ficheros."""
    n = 0
    with tarfile.open(destino, "w:gz") as tar:
        for r in rutas:
            if os.path.isabs(r) or r.startswith(".."):
                raise ProductoError(SALIDA_CONFIG, f"PRODUCTO_RUTA_INVALIDA: {r}")
            tar.add(r, arcname=r, recursive=True)
            n += sum(len(f) for _, _, f in os.walk(r)) if os.path.isdir(r) else 1
    return n


def subir(args) -> int:
    run = _contexto(args)
    if args.base:
        os.chdir(args.base)
    rutas = _expandir(args.rutas)
    if not rutas:
        msg = f"PRODUCTO_VACIO: ninguna ruta de {args.rutas} existe; no hay nada que guardar en R2 ({args.flujo}/{args.nombre})."
        if args.si_vacio == "error":
            raise ProductoError(1, msg)
        if args.si_vacio == "aviso":
            print(f"::warning::{msg}")
        return 0
    cfg = _config()
    k = clave_producto(args.flujo, run, args.nombre)
    with tempfile.TemporaryDirectory() as tmp:
        tar = Path(tmp) / "producto.tar.gz"
        ficheros = empaquetar(rutas, tar)
        sha = sha256_de(tar)
        tam = tar.stat().st_size
        lado = Path(tmp) / "producto.sha256"
        lado.write_text(f"{sha}  {Path(k).name}\n", encoding="utf-8")
        _aws(["s3", "cp", str(tar), f"s3://{cfg['bucket']}/{k}", "--metadata", f"sha256={sha}", "--only-show-errors"], cfg)
        _aws(["s3", "cp", str(lado), f"s3://{cfg['bucket']}/{k}.sha256", "--only-show-errors"], cfg)
        cab = json.loads(_aws(["s3api", "head-object", "--bucket", cfg["bucket"], "--key", k], cfg).stdout or "{}")
        if cab.get("ContentLength") != tam or (cab.get("Metadata") or {}).get("sha256") != sha:
            raise ProductoError(SALIDA_SHA_DISTINTO, f"PRODUCTO_R2_NO_COINCIDE: {k} en R2 no tiene el tamaño o el sha256 subidos.")
    linea = f"PRODUCTO_R2 clave={k} sha256={sha} bytes={tam} ficheros={ficheros}"
    print(linea)
    _resumen(f"- Producto en R2 `{k}` · sha256 `{sha}` · {tam} bytes · {ficheros} ficheros")
    return 0


def _extraer(tar_ruta: Path, destino: Path) -> None:
    destino.mkdir(parents=True, exist_ok=True)
    base = destino.resolve()
    with tarfile.open(tar_ruta, "r:gz") as tar:
        for m in tar.getmembers():
            objetivo = (destino / m.name).resolve()
            if not (objetivo == base or base in objetivo.parents) or m.issym() or m.islnk() or m.isdev():
                raise ProductoError(1, f"PRODUCTO_MIEMBRO_INVALIDO: {m.name}")
        tar.extractall(destino)  # noqa: S202 (miembros ya validados)


def _bajar_uno(cfg: dict[str, str], k: str, destino: Path, sha_esperado: str | None) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        tar, lado = Path(tmp) / "p.tar.gz", Path(tmp) / "p.sha256"
        _aws(["s3", "cp", f"s3://{cfg['bucket']}/{k}", str(tar), "--only-show-errors"], cfg)
        _aws(["s3", "cp", f"s3://{cfg['bucket']}/{k}.sha256", str(lado), "--only-show-errors"], cfg)
        sha_r2 = lado.read_text(encoding="utf-8").split()[0].lower()
        sha = sha256_de(tar)
        if sha != sha_r2 or (sha_esperado and sha != sha_esperado.lower()):
            raise ProductoError(SALIDA_SHA_DISTINTO, f"PRODUCTO_SHA256_DISTINTO: {k} (bajado {sha}, R2 {sha_r2}, esperado {sha_esperado or '-'}); no se usa.")
        _extraer(tar, destino)
    print(f"PRODUCTO_R2_RECIBIDO clave={k} sha256={sha}")
    return sha


def bajar(args) -> int:
    run = _contexto(args)
    cfg = _config()
    destino = Path(args.destino)
    if args.nombre:
        _bajar_uno(cfg, clave_producto(args.flujo, run, args.nombre), destino, args.sha256)
        return 0
    prefijo = clave_producto(args.flujo, run, args.carpeta + "/x")[: -len("x.tar.gz")]
    p = _aws(["s3api", "list-objects-v2", "--bucket", cfg["bucket"], "--prefix", prefijo, "--query", "Contents[].Key", "--output", "json"], cfg)
    claves = sorted(c for c in (json.loads(p.stdout or "null") or []) if c.endswith(".tar.gz"))
    if len(claves) < args.minimo:
        raise ProductoError(1, f"PRODUCTO_FALTAN: {len(claves)} productos en {prefijo}, se esperaban al menos {args.minimo}.")
    if not claves:
        print(f"::warning::PRODUCTO_CARPETA_VACIA: sin productos en {prefijo}")
    for k in claves:
        _bajar_uno(cfg, k, destino, None)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    comunes = argparse.ArgumentParser(add_help=False)
    comunes.add_argument("--flujo", required=True, help="p40, p50, p70 o p80")
    comunes.add_argument("--run", default="")
    s = sub.add_parser("subir", parents=[comunes])
    s.add_argument("--nombre", required=True)
    s.add_argument("--base", default="", help="directorio desde el que se toman las rutas (en el tar quedan relativas a él)")
    s.add_argument("--si-vacio", choices=("error", "aviso", "ignorar"), default="aviso")
    s.add_argument("rutas", nargs="+")
    s.set_defaults(fn=subir)
    b = sub.add_parser("bajar", parents=[comunes])
    g = b.add_mutually_exclusive_group(required=True)
    g.add_argument("--nombre")
    g.add_argument("--carpeta")
    b.add_argument("--destino", default=".")
    b.add_argument("--sha256", default=None)
    b.add_argument("--minimo", type=int, default=0)
    b.set_defaults(fn=bajar)
    args = ap.parse_args(argv)
    try:
        return args.fn(args)
    except ProductoError as e:
        print(f"::error::{e}", file=sys.stderr)
        return e.codigo


if __name__ == "__main__":
    sys.exit(main())
