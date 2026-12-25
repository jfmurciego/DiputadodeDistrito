#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Durabilidad de los blobs del registro de publicaciones del visor, solo lectura: GET de cada `git/blobs/<sha>` y comparación con el registro.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Verificador de blobs del registro del visor
FECHA: 2026-12-18
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 (M-A6-10): fichero nuevo.
MOTIVO: la auditoría (a6, M-A6-10) señala que cada producto de `motor/orchestracion/publicaciones_visor.json` vive como blob de git (`immutable_location`
  = `github-git-blob://<repositorio>/<blob_sha>`) y que nada comprueba que siga alcanzable y sin alterar: un blob que ninguna ref mantiene puede recogerlo el
  recolector de basura de GitHub y el registro seguiría dándolo por inmutable. Este verificador solo comprueba; el ancla (ref o tag mantenidos por el pipeline,
  o declarar R2 como copia canónica de recuperación) escribiría en GitHub y es decisión del propietario: no se implementa aquí.
QUÉ HACE: para cada producto del registro pide `GET /repos/<repositorio>/git/blobs/<blob_sha>` y comprueba (1) que existe (404 = AUSENTE), (2) que el sha1 de git
  del contenido recibido (`blob <n>\\0` + contenido) es el `blob_sha` y (3) que su sha256 es el `sha256` del registro; si no, ALTERADO. Ni el 403 de la cuota ni un 5xx
  ni un corte de red cuentan como correctos ni como alterados: quedan NO VERIFICADOS (se reintentan antes). El registro mismo se valida sin red (formas del sha, de la
  ubicación inmutable, un mismo blob con dos sha256).
CLIENTE: `main(argv, http_get=…)`; `http_get(url, cabeceras) -> (estado, cuerpo)` es inyectable y solo recibe peticiones GET (la implementación por defecto usa
  urllib con método GET fijo). El token sale de GH_TOKEN o GITHUB_TOKEN en el entorno (nunca del código ni del informe); sin token en modo real no se pide nada.
SALIDA: 0 = todos coinciden; 1 = algún blob ausente o alterado, o registro incoherente; 3 = alguno no se pudo comprobar y ninguno falló con evidencia; 2 = uso o
  configuración (falta token, registro ilegible). El 1 manda sobre el 3.
SIMULAR: `--simular` no usa la red ni pide token: valida el registro y describe qué haría (peticiones, repositorios, tipos de producto, uso de la cuota).
NO HACE: escribir en GitHub (ni refs, tags, releases ni ramas), ni en R2, ni en el repositorio; descargar nada que no sea el blob; decidir el ancla.
USO: python motor/herramientas/verificar_blobs_registro.py --simular
     GH_TOKEN=… python motor/herramientas/verificar_blobs_registro.py [--limite N] [--informe RUTA.json] [--registro RUTA.json]
"""
from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import http.client
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[2]
VERSION = "1.0.0"
REGISTRO = "motor/orchestracion/publicaciones_visor.json"
API = "https://api.github.com"
SHA1_RE = re.compile(r"^[0-9a-f]{40}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
REINTENTOS = 2
ESPERAS_S = (5.0, 20.0)
CUOTA_HORA = 5000           # peticiones/hora con token (60 sin él)
TOPE_PETICION_S = 120.0


class ErrorRed(Exception):
    """Corte de red o tiempo agotado: no prueba nada sobre el blob."""


def url_blob(repositorio: str, blob_sha: str) -> str:
    return f"{API}/repos/{repositorio}/git/blobs/{blob_sha}"


def sha1_git(contenido: bytes) -> str:
    """El id que git da a un blob: sha1(b"blob <bytes>\\0" + contenido)."""
    return hashlib.sha1(b"blob %d\x00" % len(contenido) + contenido, usedforsecurity=False).hexdigest()


def http_get(url: str, cabeceras: dict, tope_s: float = TOPE_PETICION_S) -> tuple[int, bytes]:
    """Cliente por defecto: urllib, método GET fijo. Devuelve (estado, cuerpo); un corte de red lanza ErrorRed."""
    peticion = urllib.request.Request(url, headers=cabeceras, method="GET")
    try:
        with urllib.request.urlopen(peticion, timeout=tope_s) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()
    except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError) as exc:
        raise ErrorRed(f"{type(exc).__name__}: {exc}"[:200]) from exc


def cargar_registro(ruta: Path) -> list[dict]:
    try:
        productos = json.loads(ruta.read_text(encoding="utf-8"))["products"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise RuntimeError(f"BLOBS_REGISTRO_ILEGIBLE {ruta}: {exc}") from exc
    if not isinstance(productos, list):
        raise RuntimeError(f"BLOBS_REGISTRO_ILEGIBLE {ruta}: `products` no es una lista")
    return productos


def validar_registro(productos: list[dict]) -> list[str]:
    """Incoherencias del registro que no necesitan red. Lista vacía = en orden."""
    errs: list[str] = []
    por_blob: dict[str, set] = {}
    for p in productos:
        i = p.get("id", "(sin id)")
        repo, blob, sha = str(p.get("repository", "")), str(p.get("blob_sha", "")), str(p.get("sha256", ""))
        if not REPO_RE.fullmatch(repo):
            errs.append(f"{i}: repositorio no válido {repo!r}")
        if not SHA1_RE.fullmatch(blob):
            errs.append(f"{i}: blob_sha no es un sha1 de 40 hex")
        if not SHA256_RE.fullmatch(sha):
            errs.append(f"{i}: sha256 no es de 64 hex")
        if p.get("immutable_location") != f"github-git-blob://{repo}/{blob}":
            errs.append(f"{i}: immutable_location no corresponde a repositorio y blob_sha")
        por_blob.setdefault(f"{repo}@{blob}", set()).add(sha)
    errs += [f"el blob {b} figura con {len(s)} sha256 distintos" for b, s in sorted(por_blob.items()) if len(s) > 1]
    return errs


def comprobar_producto(p: dict, get: Callable, cabeceras: dict, reintentos: int = REINTENTOS,
                       dormir: Callable[[float], None] = time.sleep) -> dict:
    """Una fila: estado ok | ausente | alterado | no_verificado."""
    base = {"id": p.get("id"), "repository": p["repository"], "blob_sha": p["blob_sha"]}
    url = url_blob(p["repository"], p["blob_sha"])
    ultimo = ""
    for intento in range(reintentos + 1):
        try:
            estado, cuerpo = get(url, cabeceras)
        except ErrorRed as exc:
            estado, cuerpo, ultimo = 0, b"", f"red: {exc}"
        if estado == 404:
            return {**base, "estado": "ausente"}
        if estado == 200:
            return {**base, **_contenido(p, cuerpo)}
        ultimo = ultimo if estado == 0 else f"HTTP {estado}"
        if estado in (401, 403) and intento == 0:  # cuota o permisos: reintentar no lo arregla; sí un 429/5xx
            break
        if intento < reintentos:
            dormir(ESPERAS_S[min(intento, len(ESPERAS_S) - 1)])
    return {**base, "estado": "no_verificado", "motivo": ultimo}


def _contenido(p: dict, cuerpo: bytes) -> dict:
    try:
        doc = json.loads(cuerpo)
        datos = base64.b64decode(doc["content"]) if doc.get("encoding") == "base64" else None
    except (ValueError, KeyError, TypeError, binascii.Error):
        datos = None
    if datos is None:
        return {"estado": "alterado", "motivo": "la respuesta no trae el contenido en base64"}
    git, s256 = sha1_git(datos), hashlib.sha256(datos).hexdigest()
    motivos = []
    if git != p["blob_sha"]:
        motivos.append(f"sha1 de git {git} != blob_sha")
    if s256 != p.get("sha256"):
        motivos.append(f"sha256 {s256} != registro {p.get('sha256')}")
    if "size" in doc and doc["size"] != len(datos):
        motivos.append(f"size {doc['size']} != {len(datos)} bytes recibidos")
    return {"estado": "alterado", "motivo": "; ".join(motivos), "sha256_calculado": s256, "sha1_git_calculado": git} if motivos \
        else {"estado": "ok", "bytes": len(datos)}


def codigo_salida(r: dict) -> int:
    if r["ausentes"] or r["alterados"] or r["registro_incoherente"]:
        return 1
    return 3 if r["no_verificados"] else 0


def simular(productos: list[dict], ruta: Path, salida=print) -> int:
    errs = validar_registro(productos)
    blobs = {(p.get("repository"), p.get("blob_sha")) for p in productos}
    tipos = Counter(f"{p.get('asset_type')}/{p.get('kind')}" for p in productos)
    salida(f"SIMULAR (sin red ni token): registro {ruta} con {len(productos)} productos y {len(blobs)} blobs distintos "
           f"de {', '.join(sorted({str(p.get('repository')) for p in productos}))}.")
    salida(f"Haría {len(blobs)} peticiones GET {API}/repos/<repositorio>/git/blobs/<blob_sha> (de una en una; {len(blobs) * 100 // CUOTA_HORA} % "
           f"de la cuota horaria de {CUOTA_HORA} con token; sin token no se pide nada), sin escribir en GitHub, en R2 ni en el repositorio.")
    salida("De cada respuesta comprobaría: existe (404 = AUSENTE), el sha1 de git del contenido es el blob_sha y su sha256 es el del registro (si no, ALTERADO).")
    salida("Productos por tipo: " + " · ".join(f"{t} {n}" for t, n in sorted(tipos.items())))
    salida(f"Registro (sin red): {len(errs)} incoherencias" + "".join(f"\n  - {e}" for e in errs[:20]) + ("\n  …" if len(errs) > 20 else ""))
    return 1 if errs else 0


def main(argv: list[str] | None = None, *, http_get: Callable = http_get, dormir: Callable[[float], None] = time.sleep) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--registro", type=Path, default=ROOT / REGISTRO)
    ap.add_argument("--simular", action="store_true", help="sin red ni token: valida el registro y describe qué haría")
    ap.add_argument("--limite", type=int, help="solo los N primeros productos (ensayo)")
    ap.add_argument("--informe", type=Path, help="JSON con el resultado completo")
    a = ap.parse_args(argv)
    try:
        productos = cargar_registro(a.registro)
    except RuntimeError as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return 2
    if a.simular:
        return simular(productos, a.registro)
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        print(f"::error::BLOBS_SIN_TOKEN: falta GH_TOKEN o GITHUB_TOKEN (sin él la API da 60 peticiones/hora y el registro pide {len(productos)})", file=sys.stderr)
        return 2
    errs = validar_registro(productos)
    cabeceras = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
                 "User-Agent": "ddd-verificar-blobs-registro"}
    pendientes = [p for p in productos if REPO_RE.fullmatch(str(p.get("repository", ""))) and SHA1_RE.fullmatch(str(p.get("blob_sha", "")))]
    if a.limite is not None:
        pendientes = pendientes[:max(0, a.limite)]
    filas = [comprobar_producto(p, http_get, cabeceras, dormir=dormir) for p in pendientes]
    por = {e: [f for f in filas if f["estado"] == e] for e in ("ok", "ausente", "alterado", "no_verificado")}
    r = {"version": VERSION, "registro": str(a.registro), "productos": len(productos), "comprobados": len(filas), "ok": len(por["ok"]),
         "ausentes": por["ausente"], "alterados": por["alterado"], "no_verificados": por["no_verificado"], "registro_incoherente": errs}
    rc = r["salida"] = codigo_salida(r)
    if a.informe:
        a.informe.parent.mkdir(parents=True, exist_ok=True)
        a.informe.write_text(json.dumps(r, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Blobs del registro: {r['comprobados']} de {r['productos']} productos comprobados; {r['ok']} correctos, {len(r['ausentes'])} ausentes, "
          f"{len(r['alterados'])} alterados, {len(r['no_verificados'])} sin poder comprobar.")
    for f in r["ausentes"]:
        print(f"::error::BLOB_AUSENTE {f['id']}: {f['repository']} no tiene el blob {f['blob_sha']}")
    for f in r["alterados"]:
        print(f"::error::BLOB_ALTERADO {f['id']}: {f['motivo']}")
    for f in r["no_verificados"]:
        print(f"::error::BLOB_SIN_COMPROBAR {f['id']}: {f['motivo']}")
    for e in errs:
        print(f"::error::BLOBS_REGISTRO_INCOHERENTE {e}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
