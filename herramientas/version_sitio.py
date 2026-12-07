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
  guardar-r2 --sitio D --retencion N                    (D-233) guarda el sitio desplegado en R2 (`versiones-web/<run>.<intento>/sitio.tar`,
             metadatos sha256 y run, comprobado con head-object) y su ficha `version.json` (huella del sitio + sha256 y bytes del tar);
             después borra las versiones de más de N días (nunca las dos más recientes; tope de 20 por pasada; solo claves del prefijo).
  anterior-r2 --repo O/R [--url U]                     toma la versión pública y elige en R2 la más reciente anterior a ella con ficha. Imprime un JSON.
  recuperar-r2 --version V --destino D                 baja de R2 esa versión, exige el sha256 del tar de su ficha y la recupera byte a byte.
  R2 con la CLI `aws` del runner (sin boto3 ni pip); sin R2_BUCKET, R2_ACCOUNT_ID, AWS_ACCESS_KEY_ID o AWS_SECRET_ACCESS_KEY:
  ::error::R2_SIN_CLAVES y salida 3. Nada se guarda en el almacén de artefactos de GitHub (D-233).
Salidas: 0 bien; 1 comprobación fallida (código en la línea ::error::); 2 uso o datos ausentes; 3 sin claves de R2.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

VERSION = "version.json"
LISTA = "_sitio/ficheros.sha256"
TRABAJO_DESPLIEGUE = "Desplegar página seleccionada"
PREFIJO = "versiones-web/"  # t220: no es id
VERSION_R2 = re.compile(r"^(\d+)\.(\d+)$")
CONSERVAR = 2  # versiones más recientes que nunca se borran
TOPE_BORRADO = 20
CLAVES_R2 = ("R2_BUCKET", "R2_ACCOUNT_ID", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY")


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


class ErrorR2(Exception):
    """Faltan las claves de R2."""


def _aws_real(args: list[str], cuenta: str) -> subprocess.CompletedProcess:
    ep = f"https://{cuenta}.r2.cloudflarestorage.com"
    return subprocess.run(["aws", *args, "--endpoint-url", ep], capture_output=True, text=True)


class R2:
    """Lo mínimo de R2 con la CLI `aws` (inyectable en los tests)."""

    def __init__(self, env=None, aws=None):
        env = os.environ if env is None else env
        faltan = [k for k in CLAVES_R2 if not env.get(k)]
        if faltan:
            raise ErrorR2(f"R2_SIN_CLAVES: faltan {', '.join(faltan)}; la versión de la web no se puede guardar ni recuperar")
        self.bucket, self.cuenta, self._aws = env["R2_BUCKET"], env["R2_ACCOUNT_ID"], aws or _aws_real

    def aws(self, *args: str) -> str:
        r = self._aws(list(args), self.cuenta)
        if r.returncode != 0:
            raise ErrorSitio(f"R2_FALLO: aws {' '.join(args[:2])} ({(r.stderr or '').strip()[:300]})")
        return r.stdout

    def subir(self, ruta: Path, clave: str, meta: dict) -> None:
        self.aws("s3", "cp", str(ruta), f"s3://{self.bucket}/{clave}", "--metadata", ",".join(f"{k}={v}" for k, v in meta.items()),
                 "--only-show-errors")
        cab = json.loads(self.aws("s3api", "head-object", "--bucket", self.bucket, "--key", clave, "--output", "json") or "{}")
        if (cab.get("Metadata") or {}).get("sha256") != meta["sha256"] or int(cab.get("ContentLength", -1)) != ruta.stat().st_size:
            raise ErrorSitio(f"R2_SUBIDA_DISTINTA: {clave} no quedó con sha256 {meta['sha256']}")

    def bajar(self, clave: str, destino: Path) -> None:
        self.aws("s3", "cp", f"s3://{self.bucket}/{clave}", str(destino), "--only-show-errors")

    def versiones(self) -> dict:
        """{«run.intento»: {"claves": [...], "fecha": última modificación}} bajo el prefijo."""
        out = json.loads(self.aws("s3api", "list-objects-v2", "--bucket", self.bucket, "--prefix", PREFIJO, "--output", "json") or "{}")
        vs: dict = {}
        for o in out.get("Contents") or []:
            k = o.get("Key", "")
            v = k[len(PREFIJO):].split("/", 1)[0]
            if k.startswith(PREFIJO) and VERSION_R2.match(v):
                e = vs.setdefault(v, {"claves": [], "fecha": ""})
                e["claves"].append(k)
                e["fecha"] = max(e["fecha"], str(o.get("LastModified", "")))
        return vs


def _orden(v: str) -> tuple:
    a, b = VERSION_R2.match(v).groups()
    return int(a), int(b)


def _tar(sitio: Path, destino: Path) -> None:
    with tarfile.open(destino, "w") as t:
        for p in sorted(sitio.rglob("*")):
            t.add(str(p), arcname=p.relative_to(sitio).as_posix(), recursive=False)


def podar(r2: R2, retencion: int, ahora: datetime | None = None, guardar: str = "") -> list:
    """Borra las versiones de más de `retencion` días; nunca las CONSERVAR más recientes ni `guardar`; tope por pasada."""
    ahora = ahora or datetime.now(timezone.utc)
    vs = r2.versiones()
    recientes = set(sorted(vs, key=_orden)[-CONSERVAR:]) | {guardar}
    viejas = []
    for v, e in sorted(vs.items(), key=lambda x: _orden(x[0])):
        try:
            fecha = datetime.fromisoformat(e["fecha"].replace("Z", "+00:00"))
        except ValueError:
            continue  # sin fecha legible no se borra
        if v not in recientes and (ahora - fecha).total_seconds() > retencion * 86400:
            viejas.append(v)
    for v in viejas[:TOPE_BORRADO]:
        assert VERSION_R2.match(v)
        r2.aws("s3", "rm", f"s3://{r2.bucket}/{PREFIJO}{v}/", "--recursive", "--only-show-errors")
    if len(viejas) > TOPE_BORRADO:
        print(f"::warning::VERSIONES_WEB_TOPE: quedan {len(viejas) - TOPE_BORRADO} versiones viejas para la próxima pasada")
    return viejas[:TOPE_BORRADO]


def guardar_r2(sitio: Path, retencion: int, r2: R2) -> dict:
    v = comprobar(sitio)
    version = f"{v['run']}.{v['intento']}"
    if not VERSION_R2.match(version):
        raise ErrorSitio(f"VERSION_INVALIDA: {version}")
    with tempfile.TemporaryDirectory() as td:
        tar = Path(td) / "sitio.tar"
        _tar(sitio, tar)
        h = _sha(tar)
        clave = f"{PREFIJO}{version}/sitio.tar"
        r2.subir(tar, clave, {"sha256": h, "run": v["run"]})
        ficha = {**v, "clave": clave, "tar_sha256": h, "tar_bytes": tar.stat().st_size}
        f = Path(td) / "version.json"
        f.write_text(json.dumps(ficha, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        r2.subir(f, f"{PREFIJO}{version}/{VERSION}", {"sha256": _sha(f), "run": v["run"]})  # la ficha, la última: marca la versión completa
    ficha["borradas"] = podar(r2, retencion, guardar=version)
    return ficha


def _ficha(r2: R2, version: str) -> dict:
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "v.json"
        r2.bajar(f"{PREFIJO}{version}/{VERSION}", f)
        return json.loads(f.read_text(encoding="utf-8"))


def anterior_r2(r2: R2, repo: str, url: str = "", token: str = "", obtener=_http) -> dict:
    if not url:
        api = os.environ.get("GITHUB_API_URL", "https://api.github.com").rstrip("/")
        url = json.loads(obtener(f"{api}/repos/{repo}/pages", token)).get("html_url", "")
    publico = version_publica(url, obtener=lambda u, *_: obtener(u))
    if not publico:
        raise ErrorSitio(f"VERSION_PUBLICA_AUSENTE: {url}{VERSION} no se puede leer; sin versión pública no hay «anterior»")
    run_publico = int(publico.split(".", 1)[0])
    vs = r2.versiones()
    for v in sorted(vs, key=_orden, reverse=True):
        if _orden(v)[0] < run_publico and f"{PREFIJO}{v}/{VERSION}" in vs[v]["claves"] and f"{PREFIJO}{v}/sitio.tar" in vs[v]["claves"]:
            f = _ficha(r2, v)
            return {"publico": publico, "url": url, "version": v, "run_anterior": str(f["run"]), "clave": f["clave"],
                    "tar_sha256": f["tar_sha256"], "fecha": vs[v]["fecha"]}
    raise ErrorSitio(f"SIN_VERSION_ANTERIOR: ninguna versión en R2 ({PREFIJO}) anterior a {publico}")


def recuperar_r2(r2: R2, version: str, destino: Path) -> dict:
    if not VERSION_R2.match(version):
        raise ErrorSitio(f"VERSION_INVALIDA: {version!r}")
    f = _ficha(r2, version)
    clave = f"{PREFIJO}{version}/sitio.tar"  # fija: la ficha no elige qué se baja
    if f.get("clave") != clave:
        raise ErrorSitio(f"FICHA_CLAVE_DISTINTA: la ficha de {version} dice {f.get('clave')!r}, se esperaba {clave}")
    with tempfile.TemporaryDirectory() as td:
        tar = Path(td) / "sitio.tar"
        r2.bajar(clave, tar)
        if _sha(tar) != f["tar_sha256"]:
            raise ErrorSitio(f"R2_HUELLA_DISTINTA: {f['clave']} no tiene el sha256 de su ficha ({f['tar_sha256']})")
        v = recuperar(tar, destino, esperado_run=str(f["run"]))
    if v.get("sitio_sha256") != f.get("sitio_sha256"):
        raise ErrorSitio("R2_HUELLA_DISTINTA: el sitio recuperado no es el de la ficha")
    return v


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
    g = sub.add_parser("guardar-r2")
    g.add_argument("--sitio", required=True)
    g.add_argument("--retencion", type=int, required=True)
    an = sub.add_parser("anterior-r2")
    an.add_argument("--repo", required=True)
    an.add_argument("--url", default="")
    rr = sub.add_parser("recuperar-r2")
    rr.add_argument("--version", required=True)
    rr.add_argument("--destino", required=True)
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
        elif a.orden == "guardar-r2":
            print(json.dumps(guardar_r2(Path(a.sitio), a.retencion, R2()), ensure_ascii=False))
        elif a.orden == "anterior-r2":
            print(json.dumps(anterior_r2(R2(), a.repo, a.url, os.environ.get("GH_TOKEN", "")), ensure_ascii=False))
        elif a.orden == "recuperar-r2":
            v = recuperar_r2(R2(), a.version, Path(a.destino))
            print(f"Sitio recuperado de R2 byte a byte: run {v['run']}.{v['intento']} (sitio_sha256 {v['sitio_sha256']})")
    except ErrorR2 as exc:
        print(f"::error::{exc}")
        return 3
    except ErrorSitio as exc:
        print(f"::error::{exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
