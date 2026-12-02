#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Sube a R2 las fuentes del índice que faltan (T-670; D-126, D-198): el equivalente en Python del .ps1 del espejo, para P70.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Subir a R2 las fuentes del índice que faltan
FECHA: 2026-12-02
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo (T-670).
MOTIVO: subir fuentes del índice (`orchestracion/fuentes_r2.json`) solo se podía desde un ordenador con las claves de R2
  (`herramientas/espejo_ine_observatorio_r2.ps1`, PowerShell). Ahora lo hace P70 con los secretos de R2 que ya usan sus jobs.
QUÉ HACE (grupo `padron`: tabla INE 30832, Censo 2011 por sección y cartografía del Censo 2011; mismo filtro de URL que el .ps1):
  1. Lee el índice y exige que la ficha de cada pieza traiga clave, sha256 y bytes (lo que no se puede verificar no se sube).
  2. Mira en R2 (head-object, sin bajar nada) el estado de cada clave del índice:
     - igual (metadato sha256 y bytes iguales a los del índice): se SALTA.
     - sin metadato sha256 pero con los bytes iguales: se salta comparando por bytes (no se descarga) y se avisa.
     - distinta (otro sha256 o otros bytes): PARA TODO antes de bajar o subir nada (D-198, fuentes inmutables); no se resube.
     - falta: se sube.
  3. Para cada pieza que falta: baja del INE, mide sha256 y bytes y los compara con el índice; si no coinciden NO sube y falla
     con la huella medida. Si coinciden, sube con la clave del índice y `--metadata sha256=<sha>` y comprueba en R2 que la
     huella y los bytes son los del índice.
  4. Imprime una línea `FUENTE_R2` por pieza y el resumen (subidas, saltadas, fallidas) en el log y en el resumen del job.
SALIDA: 0 = todo en R2; 1 = alguna pieza fallida; 2 = faltan claves o la CLI aws; 3 = D-198 (una clave existe con otra huella).
CLAVES DE ENTORNO: AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, R2_ACCOUNT_ID, R2_BUCKET (como los demás jobs de P70).
USO: python herramientas/subir_fuentes_r2.py [--indice orchestracion/fuentes_r2.json] [--grupo padron] [--trabajo DIR]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

SALIDA_FALLO = 1
SALIDA_CONFIG = 2
SALIDA_INMUTABLE = 3
INDICE = "orchestracion/fuentes_r2.json"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
PREFIJOS_CLAVE = ("fuentes/", "arc-e/fuentes/")
# Mismo filtro de URL que espejo_ine_observatorio_r2.ps1 (grupo padron: 3 piezas).
URLS_PADRON = (
    "https://www.ine.es/jaxiT3/files/t/es/csv_bdsc/30832.csv",
    "https://www.ine.es/censos2011_datos/indicadores_seccion_censal_csv.zip",
    "https://www.ine.es/censos2011_datos/cartografia_censo2011_nacional.zip",
)
GRUPOS = {"padron": URLS_PADRON}


class FuentesError(Exception):
    def __init__(self, codigo: int, mensaje: str):
        super().__init__(mensaje)
        self.codigo = codigo


@dataclass
class Pieza:
    nombre: str
    clave: str
    sha256: str
    bytes: int
    url: str


@dataclass
class Resultado:
    pieza: str
    clave: str
    estado: str  # subida | saltada | saltada_por_bytes | fallida | no_procesada
    detalle: str = ""
    sha256: str = ""
    bytes: int = 0


@dataclass
class Informe:
    resultados: list[Resultado] = field(default_factory=list)
    codigo: int = 0

    def cuenta(self, *estados: str) -> int:
        return sum(1 for r in self.resultados if r.estado in estados)


# --- índice ---------------------------------------------------------------------------------------------------------------
def seleccionar_piezas(indice: dict, grupo: str = "padron") -> list[Pieza]:
    """Piezas del grupo según la URL de origen; falla cerrado si falta alguna o su ficha no se puede verificar."""
    if grupo not in GRUPOS:
        raise FuentesError(SALIDA_CONFIG, f"FUENTES_GRUPO_DESCONOCIDO: {grupo!r} (grupos: {', '.join(GRUPOS)})")
    urls = GRUPOS[grupo]
    piezas: list[Pieza] = []
    for nombre, ficha in (indice.get("fuentes") or {}).items():
        url = str(ficha.get("origen_url", ""))
        if url not in urls:
            continue
        clave, sha, nbytes = ficha.get("clave"), ficha.get("sha256"), ficha.get("bytes")
        if not (clave and sha and nbytes):
            raise FuentesError(SALIDA_CONFIG, f"FUENTES_FICHA_INCOMPLETA: {nombre} sin clave, sha256 o bytes en el índice; no se sube lo que no se puede verificar.")
        if not re.fullmatch(r"[0-9a-f]{64}", str(sha)):
            raise FuentesError(SALIDA_CONFIG, f"FUENTES_SHA_INVALIDO: {nombre}: {sha!r}")
        if not str(clave).startswith(PREFIJOS_CLAVE) or ".." in str(clave).split("/") or str(clave).startswith("/"):
            raise FuentesError(SALIDA_CONFIG, f"FUENTES_CLAVE_FUERA_DE_FUENTES: {nombre}: {clave!r} (prefijos válidos: {', '.join(PREFIJOS_CLAVE)})")
        piezas.append(Pieza(nombre, str(clave), str(sha), int(nbytes), url))
    if sorted(p.url for p in piezas) != sorted(urls):
        raise FuentesError(SALIDA_CONFIG, f"FUENTES_PIEZAS_INCOMPLETAS: el índice trae {len(piezas)} de {len(urls)} piezas del grupo {grupo}; no se continúa.")
    return piezas


# --- R2 (CLI aws) y descarga ------------------------------------------------------------------------------------------------
class R2Aws:
    """R2 con la CLI `aws` del runner (como producto_ci_r2.py). Interfaz: head(clave) y put(ruta, clave, sha256)."""

    def __init__(self, bucket: str, endpoint: str):
        self.bucket, self.endpoint = bucket, endpoint

    @classmethod
    def desde_entorno(cls) -> "R2Aws":
        faltan = [n for n in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "R2_ACCOUNT_ID", "R2_BUCKET") if not os.environ.get(n)]
        if faltan:
            raise FuentesError(SALIDA_CONFIG, f"FUENTES_SIN_CLAVES_R2: faltan {', '.join(faltan)}; no se ha subido nada.")
        return cls(os.environ["R2_BUCKET"], f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com")

    def _aws(self, args: list[str]) -> subprocess.CompletedProcess:
        env = dict(os.environ, AWS_DEFAULT_REGION="auto", AWS_MAX_ATTEMPTS="5", AWS_RETRY_MODE="standard")
        try:
            return subprocess.run(["aws", *args, "--endpoint-url", self.endpoint], capture_output=True, text=True, env=env)
        except FileNotFoundError:
            raise FuentesError(SALIDA_CONFIG, "FUENTES_SIN_AWS_CLI: el runner no trae la CLI aws; no se ha subido nada.") from None

    def head(self, clave: str) -> dict | None:
        """None si no existe (404); si existe, {'bytes': int, 'sha256': str|None}. Otro error (403, red) se propaga."""
        p = self._aws(["s3api", "head-object", "--bucket", self.bucket, "--key", clave])
        if p.returncode != 0:
            err = (p.stderr or "") + (p.stdout or "")
            if re.search(r"(?i)\b404\b|not\s*found|NoSuchKey", err):
                return None
            raise FuentesError(SALIDA_FALLO, f"FUENTES_R2_HEAD_FALLO: {clave} rc={p.returncode}: {err.strip()[:300]}")
        try:
            j = json.loads(p.stdout)
        except ValueError:
            raise FuentesError(SALIDA_FALLO, f"FUENTES_R2_HEAD_ILEGIBLE: {clave}") from None
        meta = {str(k).lower(): v for k, v in (j.get("Metadata") or {}).items()}
        return {"bytes": int(j.get("ContentLength", -1)), "sha256": meta.get("sha256") or None}

    def put(self, ruta: Path, clave: str, sha256: str) -> None:
        p = self._aws(["s3", "cp", str(ruta), f"s3://{self.bucket}/{clave}", "--metadata", f"sha256={sha256}", "--only-show-errors"])
        if p.returncode != 0:
            raise FuentesError(SALIDA_FALLO, f"FUENTES_R2_SUBIDA_FALLO: {clave} rc={p.returncode}: {(p.stderr or '').strip()[:300]}")


def descargar_http(url: str, destino: Path, reintentos: int = 5) -> tuple[str, int]:
    """Baja a disco por bloques con reintentos ante 429/5xx/reset; devuelve (sha256, bytes) medidos."""
    for intento in range(1, reintentos + 1):
        h, n = hashlib.sha256(), 0
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=600) as r, destino.open("wb") as f:
                for bloque in iter(lambda: r.read(1 << 20), b""):
                    f.write(bloque)
                    h.update(bloque)
                    n += len(bloque)
            return h.hexdigest(), n
        except urllib.error.HTTPError as e:
            reintentable = e.code == 429 or e.code >= 500
            if not reintentable or intento == reintentos:
                raise FuentesError(SALIDA_FALLO, f"FUENTES_DESCARGA_HTTP_{e.code}: {url} (intento {intento})") from None
        except (urllib.error.URLError, OSError, TimeoutError) as e:
            if intento == reintentos:
                raise FuentesError(SALIDA_FALLO, f"FUENTES_DESCARGA_RED: {url}: {type(e).__name__}: {str(e)[:200]} (intento {intento})") from None
        time.sleep(10 * 2 ** (intento - 1))
    raise FuentesError(SALIDA_FALLO, f"FUENTES_DESCARGA_AGOTADA: {url}")  # inalcanzable


# --- lógica ---------------------------------------------------------------------------------------------------------------
def estado_en_r2(r2, p: Pieza) -> str:
    """falta | igual | igual_por_bytes | distinta (la comparación que manda es la del índice)."""
    h = r2.head(p.clave)
    if h is None:
        return "falta"
    if h["sha256"] is None:
        # Sin metadato no se puede verificar la huella: se compara por bytes y no se descarga.
        return "igual_por_bytes" if h["bytes"] == p.bytes else "distinta"
    return "igual" if (h["sha256"] == p.sha256 and h["bytes"] == p.bytes) else "distinta"


def subir_faltantes(piezas: list[Pieza], r2, trabajo: Path, bajar: Callable[[str, Path], tuple[str, int]] = descargar_http, log: Callable[[str], None] = print) -> Informe:
    inf = Informe()
    # Fase 1: solo head-object. Una clave con otra huella para todo antes de bajar o subir nada (D-198).
    estados = {p.nombre: estado_en_r2(r2, p) for p in piezas}
    distintas = [p for p in piezas if estados[p.nombre] == "distinta"]
    if distintas:
        for p in piezas:
            if p in distintas:
                det = f"D-198: la clave ya existe en R2 con otro sha256 o bytes (índice: {p.sha256}, {p.bytes} bytes); fuentes inmutables, no se resube"
                inf.resultados.append(Resultado(p.nombre, p.clave, "fallida", det, p.sha256, p.bytes))
            else:
                inf.resultados.append(Resultado(p.nombre, p.clave, "no_procesada", "PARADA por D-198 en otra pieza", p.sha256, p.bytes))
        inf.codigo = SALIDA_INMUTABLE
        return inf
    trabajo.mkdir(parents=True, exist_ok=True)
    for p in piezas:
        e = estados[p.nombre]
        if e == "igual":
            inf.resultados.append(Resultado(p.nombre, p.clave, "saltada", "ya en R2 con la misma huella", p.sha256, p.bytes))
            continue
        if e == "igual_por_bytes":
            inf.resultados.append(Resultado(p.nombre, p.clave, "saltada_por_bytes", "ya en R2 con los mismos bytes; sin metadato sha256 (no se descarga)", p.sha256, p.bytes))
            continue
        destino = trabajo / (p.nombre.replace("/", "_") + ".part")
        try:
            sha, n = bajar(p.url, destino)
            if sha != p.sha256 or n != p.bytes:
                raise FuentesError(SALIDA_FALLO, f"FUENTES_HUELLA_DISTINTA: lo bajado de {p.url} no coincide con el índice; NO se sube. medido sha256={sha} bytes={n}; índice sha256={p.sha256} bytes={p.bytes}")
            r2.put(destino, p.clave, p.sha256)
            h = r2.head(p.clave)
            if h is None or h["bytes"] != p.bytes or h["sha256"] != p.sha256:
                raise FuentesError(SALIDA_FALLO, f"FUENTES_R2_NO_CUADRA: tras subir, R2 no tiene {p.clave} con el sha256 y los bytes del índice (R2: {h})")
            inf.resultados.append(Resultado(p.nombre, p.clave, "subida", "subida y comprobada en R2", p.sha256, p.bytes))
        except FuentesError as ex:
            inf.resultados.append(Resultado(p.nombre, p.clave, "fallida", str(ex), p.sha256, p.bytes))
        finally:
            destino.unlink(missing_ok=True)
    inf.codigo = SALIDA_FALLO if inf.cuenta("fallida") else 0
    return inf


def resumen(inf: Informe) -> str:
    lineas = ["### P76 · subir a R2 las fuentes del índice que faltan", ""]
    lineas.append(f"Subidas: {inf.cuenta('subida')} · saltadas: {inf.cuenta('saltada', 'saltada_por_bytes')} · fallidas: {inf.cuenta('fallida')}"
                  + (f" · sin procesar: {inf.cuenta('no_procesada')}" if inf.cuenta("no_procesada") else ""))
    lineas += ["", "| Pieza | Estado | Bytes | sha256 | Clave |", "|---|---|---:|---|---|"]
    for r in inf.resultados:
        lineas.append(f"| {r.pieza} | {r.estado} | {r.bytes} | `{r.sha256}` | `{r.clave}` |")
    for r in inf.resultados:
        if r.estado in ("fallida", "no_procesada", "saltada_por_bytes"):
            lineas.append(f"\n- {r.pieza}: {r.detalle}")
    return "\n".join(lineas) + "\n"


def imprimir(inf: Informe) -> None:
    for r in inf.resultados:
        print(f"FUENTE_R2 pieza={r.pieza} estado={r.estado} bytes={r.bytes} sha256={r.sha256} clave={r.clave}" + (f" detalle={r.detalle}" if r.detalle else ""))
    print(f"FUENTES_R2_RESUMEN subidas={inf.cuenta('subida')} saltadas={inf.cuenta('saltada', 'saltada_por_bytes')} fallidas={inf.cuenta('fallida')} sin_procesar={inf.cuenta('no_procesada')}")
    for r in inf.resultados:
        if r.estado == "fallida":
            print(f"::error::FUENTES_R2_FALLIDA {r.pieza}: {r.detalle}")
    ruta = os.environ.get("GITHUB_STEP_SUMMARY")
    if ruta:
        with open(ruta, "a", encoding="utf-8") as f:
            f.write(resumen(inf))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--indice", default=INDICE)
    ap.add_argument("--grupo", default="padron", choices=sorted(GRUPOS))
    ap.add_argument("--trabajo", default="trabajo_fuentes_r2")
    a = ap.parse_args(argv)
    try:
        piezas = seleccionar_piezas(json.loads(Path(a.indice).read_text(encoding="utf-8")), a.grupo)
        inf = subir_faltantes(piezas, R2Aws.desde_entorno(), Path(a.trabajo))
    except FuentesError as ex:
        print(f"::error::{ex}")
        return ex.codigo
    imprimir(inf)
    return inf.codigo


if __name__ == "__main__":
    sys.exit(main())
