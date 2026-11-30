#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Huella del sitio publicado (`version.json`), comprobación de la web pública y vuelta a la versión anterior (T-582, diseño T-535).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-11-30 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — fichero nuevo (T-582, diseño T-535 aprobado por el propietario, D-232).
MOTIVO: hoy nadie comprueba que la web pública sea la que se acaba de publicar y no hay vuelta atrás directa (T-509, F-3 y F-4).
QUÉ HACE (subcomandos):
  escribir   --sitio D --run R --intento I --commit C   deja `_sitio/ficheros.sha256` (líneas «ruta sha256», ordenadas por ruta, sin
             `version.json` ni la propia lista) y `version.json` {run, intento, commit, fecha, sitio_sha256}; `sitio_sha256` es el sha256
             del texto de la lista.
  comprobar  --sitio D [--esperado-run R]               recalcula la lista y exige que coincida con la del sitio y con `sitio_sha256`.
  recuperar  --tar T --destino D [--esperado-run R]     desempaqueta el `artifact.tar` de Pages (sin rutas absolutas, `..` ni enlaces)
             en un destino vacío y lo comprueba byte a byte contra su propia huella. Nada se reconstruye.
  leer       --sitio D                                  imprime «<run>.<intento>» del `version.json` del sitio.
  comprobar-publico --url U --esperado R.I [--tope 600] pide `<U>/version.json?r=<run>` con espera creciente hasta el tope e imprime
             siempre «version.json público = X (esperado Y)»; si no coincide, ::error::PUBLICO_DISTINTO y salida 1. No deshace nada.
  anterior   --repo O/R [--url U]                       toma la versión pública y busca el último run anterior a ella, desde `main`,
             con el job «Desplegar página seleccionada» correcto y su artefacto `github-pages-<intento>` vivo. Imprime un JSON.
Salidas: 0 bien; 1 comprobación fallida (código en la línea ::error::); 2 uso o datos ausentes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tarfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

VERSION = "version.json"
LISTA = "_sitio/ficheros.sha256"
TRABAJO_DESPLIEGUE = "Desplegar página seleccionada"
ARTEFACTO = re.compile(r"^github-pages-(\d+)$")
INTENTOS_MAX = 3  # nombres github-pages-1..3 que se buscan


class ErrorSitio(Exception):
    """Comprobación fallida; el mensaje empieza por su código."""


def _sha(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def lista(sitio: Path) -> str:
    """Lista «ruta sha256» de todos los ficheros del sitio, ordenada por ruta, sin `version.json` ni la propia lista."""
    filas = []
    for p in sorted(sitio.rglob("*")):
        if p.is_symlink():
            raise ErrorSitio(f"SITIO_CON_ENLACE: {p.relative_to(sitio).as_posix()}")
        if not p.is_file():
            continue
        r = p.relative_to(sitio).as_posix()
        if r in (VERSION, LISTA):
            continue
        filas.append((r, _sha(p)))
    filas.sort()
    return "".join(f"{r} {h}\n" for r, h in filas)


def escribir(sitio: Path, run: str, intento: str, commit: str, fecha: str = "") -> dict:
    texto = lista(sitio)
    if not texto:
        raise ErrorSitio(f"SITIO_VACIO: {sitio}")
    (sitio / LISTA).parent.mkdir(parents=True, exist_ok=True)
    (sitio / LISTA).write_text(texto, encoding="utf-8")
    v = {"run": str(run), "intento": str(intento), "commit": commit,
         "fecha": fecha or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
         "sitio_sha256": hashlib.sha256(texto.encode("utf-8")).hexdigest()}
    (sitio / VERSION).write_text(json.dumps(v, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return v


def leer(sitio: Path) -> dict:
    try:
        return json.loads((sitio / VERSION).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ErrorSitio(f"SITIO_SIN_HUELLA: {sitio / VERSION} ({exc})") from exc


def comprobar(sitio: Path, esperado_run: str = "") -> dict:
    v = leer(sitio)
    try:
        guardada = (sitio / LISTA).read_text(encoding="utf-8")
    except OSError as exc:
        raise ErrorSitio(f"SITIO_SIN_HUELLA: falta {LISTA}") from exc
    actual = lista(sitio)
    if actual != guardada:
        a, g = set(actual.splitlines()), set(guardada.splitlines())
        dif = sorted({x.rsplit(" ", 1)[0] for x in a ^ g})
        raise ErrorSitio(f"SITIO_ALTERADO: {len(dif)} fichero(s) distinto(s): {', '.join(dif[:10])}")
    if hashlib.sha256(guardada.encode("utf-8")).hexdigest() != v.get("sitio_sha256"):
        raise ErrorSitio("SITIO_ALTERADO: la lista no es la de sitio_sha256")
    if esperado_run and str(v.get("run")) != str(esperado_run):
        raise ErrorSitio(f"SITIO_DE_OTRO_RUN: version.json dice {v.get('run')}, se esperaba {esperado_run}")
    return v


def recuperar(tar: Path, destino: Path, esperado_run: str = "") -> dict:
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir(parents=True)
    with tarfile.open(tar) as t:
        miembros = t.getmembers()
        for m in miembros:
            n = m.name
            if n.startswith("/") or ".." in Path(n).parts or not (m.isfile() or m.isdir()):
                raise ErrorSitio(f"TAR_INSEGURO: {n}")
        filtro = {"filter": "data"} if hasattr(tarfile, "data_filter") else {}
        t.extractall(destino, members=miembros, **filtro)  # noqa: S202 - miembros validados arriba
    return comprobar(destino, esperado_run)


def _http(url: str, token: str = "", intentos: int = 3, base: float = 2.0) -> bytes:
    """GET con reintentos ante 5xx o error de red; 4xx no se reintenta."""
    cab = {"Accept": "application/vnd.github+json", "User-Agent": "ddd-version-sitio", "Cache-Control": "no-cache"}
    if token:
        cab["Authorization"] = f"Bearer {token}"
    for n in range(1, intentos + 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=cab), timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as exc:
            if exc.code < 500 or n == intentos:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if n == intentos:
                raise
        time.sleep(n * base)
    raise RuntimeError("inalcanzable")


def version_publica(url: str, run: str = "", obtener=_http) -> str:
    """«run.intento» del `version.json` que sirve la web pública ('' si no se puede leer)."""
    sufijo = run or str(int(time.time()))
    try:
        v = json.loads(obtener(f"{url.rstrip('/')}/{VERSION}?r={sufijo}"))
        return f"{v['run']}.{v['intento']}"
    except Exception:  # noqa: BLE001 - ausente, ilegible o sin campos: no coincide
        return ""


def comprobar_publico(url: str, esperado: str, tope: float = 600, espera_base: float = 5, obtener=_http, dormir=time.sleep) -> bool:
    run = esperado.split(".", 1)[0]
    inicio, espera, visto = time.monotonic(), 0.0, ""
    while True:
        visto = version_publica(url, run, obtener)
        if visto == esperado or time.monotonic() - inicio + espera > tope:
            break
        dormir(espera)
        espera = espera_base if espera == 0 else min(espera * 2, 120)
    print(f"version.json público = {visto or 'ausente'} (esperado {esperado})")
    if visto != esperado:
        print(f"::error::PUBLICO_DISTINTO: la web pública ({url}) no sirve {esperado} tras {int(tope)} s. No se deshace nada: "
              "si lo público es erróneo, P40 «Volver a la anterior».")
        return False
    return True


def anterior(repo: str, url: str = "", token: str = "", obtener=_http) -> dict:
    api = os.environ.get("GITHUB_API_URL", "https://api.github.com").rstrip("/")

    def gh(ruta: str) -> dict:
        return json.loads(obtener(f"{api}/repos/{repo}/{ruta}", token))

    url = url or gh("pages").get("html_url", "")
    publico = version_publica(url, obtener=lambda u, *_: obtener(u))
    if not publico:
        raise ErrorSitio(f"VERSION_PUBLICA_AUSENTE: {url}{VERSION} no se puede leer; sin versión pública no hay «anterior»")
    run_publico = int(publico.split(".", 1)[0])
    candidatos = []
    for i in range(1, INTENTOS_MAX + 1):
        for pagina in range(1, 6):
            arts = gh(f"actions/artifacts?name=github-pages-{i}&per_page=100&page={pagina}").get("artifacts") or []
            for a in arts:
                wr = a.get("workflow_run") or {}
                if (ARTEFACTO.match(a.get("name", "")) and not a.get("expired") and wr.get("head_branch") == "main"
                        and int(wr.get("id") or 0) < run_publico):
                    candidatos.append((int(wr["id"]), i, a))
            if len(arts) < 100:
                break
    for run, intento, a in sorted(candidatos, key=lambda x: (x[0], x[1]), reverse=True):
        jobs = gh(f"actions/runs/{run}/attempts/{intento}/jobs?per_page=100").get("jobs") or []
        if any(j.get("name", "").endswith(TRABAJO_DESPLIEGUE) and j.get("conclusion") == "success" for j in jobs):
            return {"publico": publico, "url": url, "run_anterior": str(run), "intento": str(intento), "artefacto": a["name"],
                    "artefacto_id": a.get("id"), "caduca": a.get("expires_at")}
    raise ErrorSitio(f"SIN_VERSION_ANTERIOR: ningún run desde main anterior a {publico} con despliegue correcto y artefacto de Pages vivo")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    e = sub.add_parser("escribir")
    e.add_argument("--sitio", required=True)
    e.add_argument("--run", required=True)
    e.add_argument("--intento", required=True)
    e.add_argument("--commit", required=True)
    e.add_argument("--fecha", default="")
    c = sub.add_parser("comprobar")
    c.add_argument("--sitio", required=True)
    c.add_argument("--esperado-run", default="")
    r = sub.add_parser("recuperar")
    r.add_argument("--tar", required=True)
    r.add_argument("--destino", required=True)
    r.add_argument("--esperado-run", default="")
    le = sub.add_parser("leer")
    le.add_argument("--sitio", required=True)
    p = sub.add_parser("comprobar-publico")
    p.add_argument("--url", required=True)
    p.add_argument("--esperado", required=True)
    p.add_argument("--tope", type=float, default=600)
    p.add_argument("--espera-base", type=float, default=5)
    an = sub.add_parser("anterior")
    an.add_argument("--repo", required=True)
    an.add_argument("--url", default="")
    a = ap.parse_args(argv)
    try:
        if a.orden == "escribir":
            print(json.dumps(escribir(Path(a.sitio), a.run, a.intento, a.commit, a.fecha), ensure_ascii=False))
        elif a.orden == "comprobar":
            print(json.dumps(comprobar(Path(a.sitio), a.esperado_run), ensure_ascii=False))
        elif a.orden == "recuperar":
            v = recuperar(Path(a.tar), Path(a.destino), a.esperado_run)
            print(f"Sitio recuperado byte a byte: run {v['run']}.{v['intento']} (sitio_sha256 {v['sitio_sha256']})")
        elif a.orden == "leer":
            v = leer(Path(a.sitio))
            print(f"{v['run']}.{v['intento']}")
        elif a.orden == "comprobar-publico":
            if not re.fullmatch(r"\d+\.\d+", a.esperado):
                print(f"::error::USO: --esperado debe ser <run>.<intento>, no {a.esperado!r}")
                return 2
            return 0 if comprobar_publico(a.url, a.esperado, a.tope, a.espera_base) else 1
        elif a.orden == "anterior":
            print(json.dumps(anterior(a.repo, a.url, os.environ.get("GH_TOKEN", "")), ensure_ascii=False))
    except ErrorSitio as exc:
        print(f"::error::{exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
