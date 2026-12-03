#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Envoltorio único de la CLI `aws` contra R2: timeouts explícitos, reintentos acotados y fallo cerrado con motivo.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: aws con tope
FECHA: 2026-12-03
ESTADO: candidato
CAMBIOS: 1.0.0 (T-717): fichero nuevo.
MOTIVO: P00 del lote 2 (run 47096278205): «Cierre en main» llegó a su tope de 30 min con un `aws s3` de R2 colgado (el paso no
  imprimió nada de 13:15 a 13:43 y quedó un `aws` huérfano); no se registró ningún sano. La CLI no tiene tope global: sin
  `--cli-read-timeout` un socket abierto y mudo espera para siempre.
ANTERIOR: ninguna (fichero nuevo)
QUÉ HACE: `ejecutar(args, endpoint, ...)` lanza `aws <args> --endpoint-url <ep> --cli-connect-timeout N --cli-read-timeout N` con un
  tope duro del proceso (`subprocess timeout`, que lo mata) y, ante tiempo agotado o un fallo de red de la CLI (connect/read
  timeout de la CLI), repite con espera creciente hasta `ESPERAS_S`; agotadas, lanza `AwsFallo("AWS_TIMEOUT …")`
  (o `AWS_RED`) con la operación y la causa. Un fallo normal de la CLI (404, 412, permisos) se DEVUELVE tal cual: cada llamador
  decide (p. ej. `AlmacenR2.leer` reintenta PreconditionFailed, T-702). Sin la CLI: `AwsFallo("AWS_SIN_CLI")`.
  Variables: DDD_AWS_TOPE_S (tope duro por intento: 120, o 900 en cp/sync/put-object; `tope_s=` lo cambia por llamada; la variable manda sobre ambos), DDD_AWS_CONNECT_S (20), DDD_AWS_READ_S (60).
USO: python herramientas/aws_r2.py s3api list-objects-v2 --bucket B --max-items 1   (CLI para los YAML; sale 124 si se agota)
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import time

TOPE_S = 120.0                    # tope duro por intento (el proceso se mata) en operaciones pequeñas
TOPE_TRANSFERENCIA_S = 900.0      # cp/sync/put-object de ficheros: la CLI sigue vigilada por --cli-read-timeout
TRANSFERENCIAS = {"cp", "sync", "put-object", "get-object"}
CONNECT_S = 20
READ_S = 60
ESPERAS_S = (5.0, 15.0)           # espera antes de cada reintento: 3 intentos en total
SALIDA_TIEMPO = 124               # como `timeout(1)`
RE_RED = re.compile(r"Read timeout on endpoint URL|Connect timeout on endpoint URL", re.I)  # solo los tiempos de la propia CLI


class AwsFallo(RuntimeError):
    """Fallo cerrado de la CLI: el mensaje empieza por el código (AWS_TIMEOUT, AWS_RED, AWS_SIN_CLI)."""

    def __init__(self, codigo: str, msg: str):
        super().__init__(f"{codigo} {msg}")
        self.codigo = codigo


def _entero(nombre: str, defecto: float) -> float:
    try:
        v = float(os.environ.get(nombre, ""))
        return v if v > 0 else defecto
    except ValueError:
        return defecto


def _texto(b) -> str:
    return b if isinstance(b, str) else (b or b"").decode("utf-8", "replace")


def ejecutar(args: list[str], endpoint: str, *, run=subprocess.run, dormir=time.sleep, esperas=None,
             tope_s: float | None = None, check: bool = False, **kw) -> subprocess.CompletedProcess:
    """Equivale a `subprocess.run(["aws", *args, "--endpoint-url", endpoint], **kw)` con tope. `kw` va a subprocess.run
    (input, capture_output, text, env, stdout…). `check=True` lanza CalledProcessError como subprocess.run."""
    por_defecto = TOPE_TRANSFERENCIA_S if len(args) > 1 and args[1] in TRANSFERENCIAS else TOPE_S
    esperas = ESPERAS_S if esperas is None else esperas
    tope = _entero("DDD_AWS_TOPE_S", tope_s or por_defecto)  # el entorno manda (operador/pruebas), luego `tope_s`, luego el tipo de operación
    argv = ["aws", *args, "--endpoint-url", endpoint,
            "--cli-connect-timeout", str(int(_entero("DDD_AWS_CONNECT_S", CONNECT_S))),
            "--cli-read-timeout", str(int(_entero("DDD_AWS_READ_S", READ_S)))]
    op = " ".join(args[:2])
    ultimo = ""
    for i in range(len(esperas) + 1):
        try:
            p = run(argv, timeout=tope, **kw)
        except subprocess.TimeoutExpired:
            codigo, ultimo = "AWS_TIMEOUT", f"sin respuesta en {tope:g} s"
        except FileNotFoundError:
            raise AwsFallo("AWS_SIN_CLI", "el runner no trae la CLI aws") from None
        else:
            err = _texto(getattr(p, "stderr", None))
            if p.returncode != 0 and RE_RED.search(err):
                codigo, ultimo = "AWS_RED", err.strip()[:200]
            else:
                if check and p.returncode != 0:
                    raise subprocess.CalledProcessError(p.returncode, argv, p.stdout, p.stderr)
                return p
        if i < len(esperas):
            dormir(esperas[i])
    raise AwsFallo(codigo, f"{op}: {ultimo} ({len(esperas) + 1} intentos de hasta {tope:g} s; fallo cerrado)")


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    cuenta = os.environ.get("R2_ACCOUNT_ID")
    if not args or not cuenta:
        print("uso: aws_r2.py <args de aws…> (R2_ACCOUNT_ID en el entorno)", file=sys.stderr)
        return 2
    try:
        p = ejecutar(args, f"https://{cuenta}.r2.cloudflarestorage.com")
    except AwsFallo as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return SALIDA_TIEMPO if exc.codigo != "AWS_SIN_CLI" else 127
    sys.stdout.write(_texto(p.stdout))
    sys.stderr.write(_texto(p.stderr))
    return p.returncode


if __name__ == "__main__":
    raise SystemExit(main())
