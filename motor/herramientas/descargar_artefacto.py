#!/usr/bin/env python3
"""Descarga un artefacto de Actions distinguiendo cuota de egress (transitorio) y caducidad (definitivo).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.0
NOMBRE DE VERSIÓN: Descarga de artefactos con cuota acotada y respaldo en R2
FECHA: 2026-12-04
ESTADO: candidato
QUÉ HACE: envuelve `gh run download <run> --name <artefacto> --dir <dir>` y clasifica el fallo:
  - «HTTP 503 Egress is over the account limit» → TRANSITORIO: reintenta con espera creciente
    (tope de intentos) y, si se agota, sale con EXIT_EGRESS explicando que es cuota de Actions
    (Settings → Billing), no un artefacto perdido;
  - artefacto caducado o inexistente (404/410, «no artifact matches», «expired») → DEFINITIVO:
    sale con EXIT_MISSING y la remediación (qué workflow lo regenera), sin reintentar;
  - cualquier otro fallo → EXIT_OTHER con el mensaje original.
CAMBIOS: herramienta nueva (T-251).
MOTIVO: la puerta de validación decía «No se pudo descargar» tanto si el artefacto había caducado
como si la cuenta había agotado el egress de Actions; se tomaban por perdidos artefactos vivos.
CAMBIOS 1.0.1: T-375 (D-136): los remedios nombran «P10 Fuentes» (p10-fuentes.yml) en lugar de los dos workflows retirados.
CAMBIOS 1.0.2: T-591a-3c: la 00 se retira; los remedios nombran «P00 Campaña» con las opciones actuales de «Cómo empezar».
CAMBIOS 1.1.0: T-721. Envoltorio único de TODA descarga de artefactos de la cadena (P00, P10, P20, P30, puerta): `--name` (como
  antes), `--pattern` y `--zip-id` (zip por id de artefacto, sustituye a `gh api .../zip`). Esperas acotadas (30, 60, 120 s) y presupuesto
  total de cuota PRESUPUESTO_S (300 s) bajo el timeout de los jobs. Agotada la cuota, toma el objeto de R2 si hay copia durable cuyo
  sha256 coincide con el digest que Actions registró (índice `almacen_m06_r2.json` o clave determinista `arc-p/m06/`); sin copia
  (o sin R2 configurado) falla cerrado con ARTIFACT_EGRESS_QUOTA; copia con sha256 distinto = 45 ARTIFACT_R2_SHA256_DISTINTO.
  Las llamadas a R2 van por `aws_r2.ejecutar` (T-717).
MOTIVO 1.1.0: P00 47186701552, job 144557629411 (nac43): la descarga de `ddd-source-package-nac43-2025-…` de P20 usaba
  `actions/download-artifact` (sin reintento) y cayó al primer «ServerBusy: Egress is over the account limit».
ANTERIOR: archivo/legacy/herramientas/descargar_artefacto_v1.0.2_20261204.py
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence
from urllib.parse import quote

_RAIZ = str(Path(__file__).resolve().parents[1])
if _RAIZ not in sys.path:
    sys.path.insert(0, _RAIZ)
try:  # copiada sin el paquete (tests, runners): el módulo vecino
    from herramientas import localizar_artefacto_durable as loc  # noqa: E402
except ImportError:
    import localizar_artefacto_durable as loc  # noqa: E402

EXIT_OTHER = 42
EXIT_MISSING = 44
EXIT_DIGEST = 45
EXIT_EGRESS = 75  # EX_TEMPFAIL

ESPERAS_S = (30, 60, 120)  # T-721: 3 reintentos (210 s); antes 5 y ~15,5 min, más que el timeout de los jobs de la cadena
PRESUPUESTO_S = 300.0      # tope de cuota POR LLAMADA (intentos + esperas); el respaldo de R2 (aws_r2, ≤ 540 s por llamada) va después
PRESUPUESTO_JOB_S = 300.0  # tope ACUMULADO de esperas por cuota en todo el job (todas las llamadas y pasos): fichero de estado en RUNNER_TEMP

_EGRESS = re.compile(r"egress\s+is\s+over\s+the\s+account\s+limit", re.I)
_MISSING = re.compile(
    r"HTTP\s+(404|410)\b|no\s+valid\s+artifacts\s+found|no\s+artifact\s+matches|artifact\s+has\s+expired",
    re.I,
)

REMEDIACION = (
    ("ddd-state-", "-M06", "regenerar con «P00 Campaña» (p00-campana.yml) en «Regenerar desde la fuente acreditada»; "
     "si la copia durable del producto territorial existe en R2, la puerta la usa sola"),
    ("ddd-audit-electoral-", "", "regenerar el producto electoral: «P00 Campaña» en «Reutilizar lo ya hecho» (rehace P12 y P30; "
     "P10 vuelve a preparar un paquete electoral caducado) o, para forzarlo, P10 Fuentes (p10-fuentes.yml) con tipo "
     "«P12 electorales» y «Regenerar aunque ya exista»"),
    ("ddd-audit-", "", "regenerar el producto territorial con «P00 Campaña» en «Regenerar desde la fuente acreditada»"),
    ("ddd-state-", "-M08", "regenerar el producto electoral con «P00 Campaña» en «Reutilizar lo ya hecho» (rehace P12 y P30)"),
    ("ddd-fuentes-", "", "regenerar el paquete con P10 Fuentes (p10-fuentes.yml, tipo «P11 territoriales»)"),
)


def remediacion(nombre: str, run_id: str) -> str:
    for prefijo, sufijo, texto in REMEDIACION:
        if nombre.startswith(prefijo) and nombre.endswith(sufijo):
            return texto
    return f"relanzar el workflow que produjo el run {run_id} para regenerar el artefacto"


@dataclass
class Resultado:
    rc: int
    clase: str  # ok | egress | missing | other
    intentos: int
    mensaje: str


Runner = Callable[[Sequence[str]], "subprocess.CompletedProcess[str]"]


def _run(cmd: Sequence[str]) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(list(cmd), capture_output=True, text=True)


def clasificar(salida: str) -> str:
    if _EGRESS.search(salida):
        return "egress"
    if _MISSING.search(salida):
        return "missing"
    return "other"


class RespaldoError(RuntimeError):
    def __init__(self, rc: int, codigo: str, msg: str):
        super().__init__(msg)
        self.rc, self.codigo = rc, codigo


def _api_json(ruta: str) -> object:
    return json.loads(subprocess.run(["gh", "api", ruta], check=True, capture_output=True, text=True).stdout)


def respaldo_r2(repo: str, run_id: str, nombre: str, destino_zip: Path, *, api=_api_json,
                r2_get: Callable[[str, Path], None] = loc.r2_download, indice: dict | None = None,
                configurado: Callable[[], bool] = loc.r2_configurado) -> str:
    """Deja en `destino_zip` el zip del artefacto tomado de R2 y devuelve su clave. Solo con copia durable cuyo sha256 coincide con
    el digest que Actions registró (la API de metadatos no gasta egress). Sin copia o sin digest: RespaldoError (75); sha256
    distinto: RespaldoError (45); nunca acepta bytes sin verificar."""
    if not configurado():
        raise RespaldoError(EXIT_EGRESS, "R2_NO_CONFIGURADO", "R2 no está configurado en este paso (R2_BUCKET/R2_ACCOUNT_ID)")
    try:
        lista = (api(f"repos/{repo}/actions/runs/{run_id}/artifacts?name={quote(nombre, safe='')}&per_page=100") or {}).get("artifacts") or []
    except (subprocess.CalledProcessError, OSError, ValueError) as exc:
        raise RespaldoError(EXIT_EGRESS, "SIN_DIGEST", f"no se pudo consultar el digest de {nombre} en Actions ({exc})") from exc
    vivos = [a for a in lista if a.get("name") == nombre and not a.get("expired")]
    digest = str(vivos[0].get("digest") or "").removeprefix("sha256:").lower() if len(vivos) == 1 else ""
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise RespaldoError(EXIT_EGRESS, "SIN_DIGEST", f"Actions no da un digest único y válido de {nombre} (run {run_id})")
    claves = [k for k, e in sorted((indice if indice is not None else loc.cargar_indice()).items())
              if str(e.get("run_id")) == str(run_id) and e.get("artifact_name") == nombre
              and str(e.get("sha256") or "").lower() == digest]
    k_det = loc.clave_determinista(nombre, digest)
    if k_det not in claves:
        claves.append(k_det)
    for clave in claves:
        destino_zip.unlink(missing_ok=True)
        try:
            r2_get(clave, destino_zip)
        except loc.R2NoExiste:
            continue
        except (OSError, subprocess.CalledProcessError, RuntimeError) as exc:  # AwsFallo incluido: R2 no responde ≠ no hay copia
            raise RespaldoError(EXIT_EGRESS, "R2_ERROR", f"R2 no respondió al pedir {clave}: {exc}") from exc
        real = loc.file_sha256(destino_zip)
        if real != digest:
            destino_zip.unlink(missing_ok=True)
            raise RespaldoError(EXIT_DIGEST, "R2_SHA256_DISTINTO", f"el objeto de R2 {clave} tiene sha256 {real[:12]}… y Actions registró {digest[:12]}…")
        return clave
    raise RespaldoError(EXIT_EGRESS, "SIN_COPIA_R2", f"no hay copia durable en R2 ({', '.join(claves)})")


Respaldo = Callable[[str, str, str, Path], str]


def _agotada(nombre: str, run_id: str, intentos: int, respaldo_msg: str) -> str:
    return (f"ARTIFACT_EGRESS_QUOTA: {nombre} (run {run_id}) no se pudo descargar tras {intentos} intento(s) por HTTP 503 "
            "«Egress is over the account limit»: es la cuota de transferencia de Actions de la cuenta (Settings → Billing), NO un "
            f"artefacto perdido. Respaldo de R2: {respaldo_msg}. Relanzar cuando se restablezca la cuota o se amplíe el límite; no regenerar.")


def _con_cuota(nombre: str, run_id: str, intento: Callable[[], "subprocess.CompletedProcess[str]"], ok_msg: str, *, dormir, esperas,
               presupuesto_s: float, reloj, respaldo: Callable[[], Resultado] | None) -> Resultado:
    inicio = reloj()
    intentos = 0
    while True:
        intentos += 1
        proc = intento()
        if proc.returncode == 0:
            return Resultado(0, "ok", intentos, ok_msg)
        salida = f"{proc.stdout or ''}\n{proc.stderr or ''}".strip()
        clase = clasificar(salida)
        if clase == "egress":
            if intentos <= len(esperas) and (reloj() - inicio) + esperas[intentos - 1] <= presupuesto_s:
                espera = esperas[intentos - 1]
                print(f"::warning::ARTIFACT_EGRESS_QUOTA {nombre}: HTTP 503 de cuota de Actions; reintento "
                      f"{intentos}/{len(esperas)} en {espera:g} s", file=sys.stderr)
                dormir(espera)
                continue
            if respaldo is not None:
                r = respaldo()
                return Resultado(r.rc, r.clase, intentos, r.mensaje)
            return Resultado(EXIT_EGRESS, clase, intentos, _agotada(nombre, run_id, intentos, "no solicitado"))
        if clase == "missing":
            return Resultado(EXIT_MISSING, clase, intentos,
                             f"ARTIFACT_MISSING: {nombre} (run {run_id}) caducado o inexistente en Actions (fallo "
                             f"definitivo). Remediación: {remediacion(nombre, str(run_id))}. Detalle: {salida[-300:]}")
        return Resultado(EXIT_OTHER, clase, intentos, f"ARTIFACT_DOWNLOAD_FAILED: {nombre} (run {run_id}): {salida[-300:]}")


def _respaldo_a(repo: str, run_id: str, nombre: str, salida: Callable[[Path], None], respaldo: Respaldo | None,
                intentos_msg: str = "") -> Callable[[], Resultado] | None:
    if respaldo is None:
        return None

    def _hacer() -> Resultado:
        tmp = Path(tempfile.mkdtemp(prefix="ddd-r2-")) / "artefacto.zip"
        try:
            clave = respaldo(repo, run_id, nombre, tmp)
            salida(tmp)
            return Resultado(0, "r2", 0, f"Descargado {nombre} (run {run_id}) desde R2 ({clave}, sha256 verificado) por cuota de Actions")
        except RespaldoError as exc:
            if exc.rc == EXIT_DIGEST:
                return Resultado(EXIT_DIGEST, "r2_sha256", 0, f"ARTIFACT_R2_SHA256_DISTINTO: {nombre} (run {run_id}): {exc}; no se usa")
            return Resultado(EXIT_EGRESS, "egress", 0, _agotada(nombre, run_id, 0, f"{exc.codigo}: {exc}"))
        finally:
            shutil.rmtree(tmp.parent, ignore_errors=True)
    return _hacer


def _extraer_en(destino: str) -> Callable[[Path], None]:
    def _f(zip_path: Path) -> None:
        loc._extract(zip_path, Path(destino))
    return _f


def descargar(repo: str, run_id: str, nombre: str, destino: str, *, runner: Runner = _run,
              dormir: Callable[[float], None] = time.sleep, esperas: Sequence[float] = ESPERAS_S,
              presupuesto_s: float = PRESUPUESTO_S, reloj: Callable[[], float] = time.monotonic,
              respaldo: Respaldo | None = None, patron: bool = False) -> Resultado:
    """`gh run download` con cuota reintentada y, si `respaldo` está, R2 como último recurso (solo con `--name`: un patrón no tiene sha256)."""
    cmd = ["gh", "run", "download", str(run_id), "--repo", repo, "--pattern" if patron else "--name", nombre, "--dir", destino]
    return _con_cuota(nombre, run_id, lambda: runner(cmd), f"Descargado {nombre} (run {run_id})", dormir=dormir, esperas=esperas,
                      presupuesto_s=presupuesto_s, reloj=reloj,
                      respaldo=None if patron else _respaldo_a(repo, str(run_id), nombre, _extraer_en(destino), respaldo))


def descargar_zip(repo: str, artefacto_id: str, destino_zip: str, *, runner: Runner | None = None,
                  dormir: Callable[[float], None] = time.sleep, esperas: Sequence[float] = ESPERAS_S,
                  presupuesto_s: float = PRESUPUESTO_S, reloj: Callable[[], float] = time.monotonic,
                  respaldo: Respaldo | None = None, api=_api_json) -> Resultado:
    """Sustituye a `gh api repos/<r>/actions/artifacts/<id>/zip > f`: mismo tratamiento de cuota; el zip queda en `destino_zip`."""
    def _gh_zip(cmd: Sequence[str]) -> "subprocess.CompletedProcess[str]":
        with open(destino_zip, "wb") as f:
            p = subprocess.run(list(cmd), stdout=f, stderr=subprocess.PIPE)
        return subprocess.CompletedProcess(p.args, p.returncode, "", (p.stderr or b"").decode("utf-8", "replace"))
    cmd = ["gh", "api", f"repos/{repo}/actions/artifacts/{artefacto_id}/zip"]
    run_ = runner or _gh_zip
    etiqueta = f"artefacto {artefacto_id}"

    def _desde_r2() -> Resultado:
        try:
            meta = api(f"repos/{repo}/actions/artifacts/{artefacto_id}")
            nombre, run_id = str(meta["name"]), str(meta["workflow_run"]["id"])  # type: ignore[index]
        except (subprocess.CalledProcessError, OSError, ValueError, KeyError, TypeError) as exc:
            return Resultado(EXIT_EGRESS, "egress", 0, _agotada(etiqueta, "?", 0, f"SIN_DIGEST: no se pudo leer el nombre del artefacto ({exc})"))
        return _respaldo_a(repo, run_id, nombre, lambda z: shutil.copyfile(z, destino_zip), respaldo)()  # type: ignore[misc]

    return _con_cuota(etiqueta, "?", lambda: run_(cmd), f"Descargado {etiqueta}", dormir=dormir, esperas=esperas,
                      presupuesto_s=presupuesto_s, reloj=reloj, respaldo=_desde_r2 if respaldo is not None else None)


def respaldo_real(repo: str, run_id: str, nombre: str, destino_zip: Path) -> str:
    return respaldo_r2(repo, run_id, nombre, destino_zip)


def _estado_job() -> Path | None:
    """Fichero con los segundos de espera por cuota ya gastados en este job (RUNNER_TEMP es por job); sin él, solo el tope por llamada."""
    ruta = os.environ.get("DDD_DESCARGA_ESTADO") or (os.path.join(os.environ["RUNNER_TEMP"], "ddd-descarga-espera-s")
                                                    if os.environ.get("RUNNER_TEMP") else "")
    return Path(ruta) if ruta else None


def _gastado(estado: Path | None) -> float:
    try:
        return float(estado.read_text().strip()) if estado else 0.0
    except (OSError, ValueError):
        return 0.0


def _tiempos_env() -> dict:
    """Ensayos de CI: DDD_DESCARGA_ESPERAS_S («0,0,0») y DDD_DESCARGA_PRESUPUESTO_S sustituyen a los valores por omisión."""
    res: dict = {}
    try:
        if os.environ.get("DDD_DESCARGA_ESPERAS_S"):
            res["esperas"] = tuple(float(x) for x in os.environ["DDD_DESCARGA_ESPERAS_S"].split(","))
        if os.environ.get("DDD_DESCARGA_PRESUPUESTO_S"):
            res["presupuesto_s"] = float(os.environ["DDD_DESCARGA_PRESUPUESTO_S"])
    except ValueError:
        pass
    return res


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--repo", required=True)
    p.add_argument("--run-id")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--name")
    g.add_argument("--pattern", help="patrón de nombre (sin respaldo de R2: no hay sha256 que verificar)")
    g.add_argument("--zip-id", help="id de artefacto: deja el zip en --out (sustituye a `gh api …/zip`)")
    p.add_argument("--dir")
    p.add_argument("--out")
    p.add_argument("--sin-respaldo", action="store_true", help="evidencia opcional (no fatal): sin respaldo de R2, solo cuota reintentada")
    a = p.parse_args(argv)
    t = _tiempos_env()
    estado, ya = _estado_job(), 0.0
    ya = _gastado(estado)
    try:
        total = float(os.environ.get("DDD_DESCARGA_JOB_S", PRESUPUESTO_JOB_S))
    except ValueError:
        total = PRESUPUESTO_JOB_S
    t["presupuesto_s"] = max(0.0, min(t.get("presupuesto_s", PRESUPUESTO_S), total - ya))  # lo que queda del job
    esperado = [0.0]

    def _dormir(seg: float) -> None:
        esperado[0] += seg
        time.sleep(seg)
    t["dormir"] = _dormir
    try:
        return _ejecutar(a, p, t)
    finally:
        if estado and esperado[0]:
            try:
                estado.write_text(str(ya + esperado[0]))
            except OSError:
                pass


def _ejecutar(a, p, t) -> int:
    if a.zip_id:
        if not a.out:
            p.error("--zip-id exige --out")
        r = descargar_zip(a.repo, a.zip_id, a.out, respaldo=None if a.sin_respaldo else respaldo_real, **t)
    else:
        if not (a.run_id and a.dir):
            p.error("--name/--pattern exigen --run-id y --dir")
        r = descargar(a.repo, a.run_id, a.name or a.pattern, a.dir, respaldo=None if a.sin_respaldo else respaldo_real, patron=bool(a.pattern), **t)
    if r.rc:
        print(f"::error::{r.mensaje}", file=sys.stderr)
    else:
        print(r.mensaje)
    return r.rc


if __name__ == "__main__":
    sys.exit(main())
