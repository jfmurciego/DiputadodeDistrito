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
  Presupuesto total por llamada (intentos + esperas) 540 s, bajo los 15 min de los jobs de la cadena;
  transferencias y escrituras condicionales, un solo intento (sin reintentar un cp largo ni un put-object condicional que
  pudo llegar a escribir). Al agotar el tiempo mata el grupo de procesos, hijos incluidos (`run_grupo`).
  Variables: DDD_AWS_TOPE_S (tope por intento: 120, o 480 en cp/sync/put-object), DDD_AWS_PRESUPUESTO_S (540), DDD_AWS_ESPERAS_S («5,15»), DDD_AWS_CONNECT_S (20),
  DDD_AWS_READ_S (60); `tope_s=` lo cambia por llamada y la variable manda.
USO: python motor/herramientas/aws_r2.py s3api list-objects-v2 --bucket B --max-items 1   (CLI para los YAML; sale 124 si se agota)
"""
from __future__ import annotations

import os
import re
import signal
import subprocess
import sys
import time

TOPE_S = 120.0                    # tope duro por intento (el proceso se mata) en operaciones pequeñas
TOPE_TRANSFERENCIA_S = 480.0      # cp/sync/put-object de ficheros: UN intento; la CLI sigue vigilada por --cli-read-timeout
PRESUPUESTO_S = 540.0             # total por llamada (intentos + esperas): cabe en los jobs de 15 min de la cadena, con margen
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


def run_grupo(argv, timeout=None, input=None, capture_output=False, text=False, env=None, **kw):
    """`subprocess.run` que, al agotar el tiempo, mata el GRUPO de procesos (la CLI y sus hijos), no solo el proceso: con una
    tubería abierta por un nieto, `subprocess.run` se quedaba esperando tras matar al padre."""
    if capture_output:
        kw["stdout"] = kw["stderr"] = subprocess.PIPE
    if input is not None:
        kw["stdin"] = subprocess.PIPE
    proc = subprocess.Popen(argv, text=text, env=env, start_new_session=True, **kw)
    try:
        out, err = proc.communicate(input, timeout=timeout)
    except BaseException:  # TimeoutExpired, Ctrl-C…
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            proc.kill()
        proc.communicate()
        raise
    return subprocess.CompletedProcess(argv, proc.returncode, out, err)


def ejecutar(args: list[str], endpoint: str, *, run=None, dormir=time.sleep, reloj=time.monotonic, esperas=None,
             tope_s: float | None = None, check: bool = False, **kw) -> subprocess.CompletedProcess:
    """Equivale a `subprocess.run(["aws", *args, "--endpoint-url", endpoint], **kw)` con tope. `kw` va a `run` (input,
    capture_output, text, env…). `check=True` lanza CalledProcessError como subprocess.run.
    Presupuesto TOTAL por llamada (PRESUPUESTO_S): ningún intento ni espera lo rebasa, para que una llamada colgada falle antes
    del `timeout-minutes` del job. Transferencias y escrituras condicionales: un solo intento (no se repite un cp largo; un
    put-object con --if-match/--if-none-match que da tiempo agotado puede haber llegado a escribir: reintentarlo daría un
    412 falso; se falla cerrado y el llamador comprueba el objeto)."""
    run = run or run_grupo
    condicional = "--if-match" in args or "--if-none-match" in args
    transferencia = len(args) > 1 and args[1] in TRANSFERENCIAS
    if esperas is None:
        env_e = os.environ.get("DDD_AWS_ESPERAS_S")  # p. ej. "0,0" en pruebas: sin dormir de verdad
        esperas = () if (transferencia or condicional) else (
            tuple(float(x) for x in env_e.split(",") if x.strip()) if env_e is not None else ESPERAS_S)
    presupuesto = _entero("DDD_AWS_PRESUPUESTO_S", PRESUPUESTO_S)
    tope = _entero("DDD_AWS_TOPE_S", tope_s or (TOPE_TRANSFERENCIA_S if transferencia else TOPE_S))  # el entorno manda
    argv = ["aws", *args, "--endpoint-url", endpoint,
            "--cli-connect-timeout", str(int(_entero("DDD_AWS_CONNECT_S", CONNECT_S))),
            "--cli-read-timeout", str(int(_entero("DDD_AWS_READ_S", READ_S)))]
    op = " ".join(args[:2])
    fin = reloj() + presupuesto
    codigo, ultimo, intentos = "AWS_TIMEOUT", "", 0
    while True:
        restante = fin - reloj()
        if restante <= 0:
            break
        t = min(tope, restante)
        intentos += 1
        try:
            p = run(argv, timeout=t, **kw)
        except subprocess.TimeoutExpired:
            codigo, ultimo = "AWS_TIMEOUT", f"sin respuesta en {t:g} s"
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
        if intentos > len(esperas) or reloj() + esperas[intentos - 1] >= fin:
            break
        dormir(esperas[intentos - 1])
    nota = "; escritura condicional: no se reintenta, comprobar el objeto" if condicional else ""
    raise AwsFallo(codigo, f"{op}: {ultimo} ({intentos} intento(s) dentro de un presupuesto de {presupuesto:g} s; fallo cerrado{nota})")


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] in (["-h"], ["--help"]):
        print("uso: aws_r2.py <args de aws…>  (R2_ACCOUNT_ID en el entorno; timeouts, reintentos acotados y fallo cerrado; sale 124 si se agota)")
        return 0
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
