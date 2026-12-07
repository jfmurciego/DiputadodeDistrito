#!/usr/bin/env python3
"""Espejo de los productos del registro del visor: un árbol con todos sus blobs bajo una referencia (T-527, E-1 de T-509).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-11-29 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
MOTIVO: P40 sube cada producto con `POST git/blobs` y guarda solo el sha: sin árbol ni referencia, GitHub no promete conservarlo.
QUÉ HACE: lee `motor/orchestracion/publicaciones_visor.json`, cuenta N objetos (`blob_sha` únicos de `products`), comprueba cada uno con
  `git cat-file -e` y construye un árbol plano (nombre = `id` del registro) y un commit SIN padres, determinista (autor y fecha fijos:
  el mismo registro da siempre el mismo commit). Por defecto es ENSAYO: escribe objetos pero no crea ninguna referencia.
  `--ref refs/ddd/productos` crea la referencia LOCAL. NUNCA empuja: el push lo hace el Operador con frase del propietario.
  `--traer` baja con `gh api .../git/blobs/<sha>` los que falten, comprueba su sha256 contra el registro y los guarda con
  `git hash-object -w` (sin él, un objeto ausente es un fallo: el árbol no se construye con objetos que no existen).
Uso: python motor/herramientas/espejo_registro_productos.py [--registro F] [--repo DIR] [--traer] [--ref REF]
Salida: 0 si N de N existen y el árbol los contiene todos; 1 con una línea «::error» por fallo.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTRO = ROOT / "motor/orchestracion" / "publicaciones_visor.json"
REF_POR_DEFECTO = "refs/ddd/productos"
_SHA1 = re.compile(r"^[0-9a-f]{40}$")
_ENTORNO_COMMIT = {
    "GIT_AUTHOR_NAME": "ddd-espejo", "GIT_AUTHOR_EMAIL": "ddd-espejo@users.noreply.github.com",
    "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z", "GIT_COMMITTER_NAME": "ddd-espejo",
    "GIT_COMMITTER_EMAIL": "ddd-espejo@users.noreply.github.com", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z",
}


class EspejoError(Exception):
    pass


def leer_objetos(registro: Path = REGISTRO) -> list[dict]:
    """Los productos del registro con su blob; rechaza ids o blobs repetidos o mal formados."""
    productos = json.loads(Path(registro).read_text(encoding="utf-8"))["products"]
    ids, blobs = set(), set()
    for p in productos:
        i, b = p.get("id"), p.get("blob_sha")
        if not i or "/" in i or "\t" in i or "\n" in i:
            raise EspejoError(f"id no válido como nombre de árbol: {i!r}")
        if not isinstance(b, str) or not _SHA1.match(b):
            raise EspejoError(f"{i}: blob_sha no válido: {b!r}")
        if i in ids or b in blobs:
            raise EspejoError(f"{i}: id o blob_sha repetido")
        ids.add(i)
        blobs.add(b)
    return productos


def _git(repo: Path, *args: str, entrada: bytes | None = None, entorno: dict | None = None) -> subprocess.CompletedProcess:
    env = {**os.environ, **(entorno or {})}
    return subprocess.run(["git", "-C", str(repo), *args], input=entrada, capture_output=True, env=env)


def existe(repo: Path, blob_sha: str) -> bool:
    return _git(repo, "cat-file", "-e", blob_sha).returncode == 0


def faltan(repo: Path, objetos: list[dict]) -> list[dict]:
    return [o for o in objetos if not existe(repo, o["blob_sha"])]


def traer(repo: Path, objetos: list[dict], gh: tuple[str, ...] = ("gh",)) -> list[str]:
    """Baja los blobs que faltan; devuelve los errores (sha256 distinto, sha git distinto, fallo de gh)."""
    errores = []
    for o in objetos:
        r = subprocess.run([*gh, "api", f"repos/{o['repository']}/git/blobs/{o['blob_sha']}",
                            "-H", "Accept: application/vnd.github.raw"], capture_output=True)
        if r.returncode != 0:
            errores.append(f"{o['id']}: gh api falló ({r.stderr.decode(errors='replace').strip()[:120]})")
        elif hashlib.sha256(r.stdout).hexdigest() != o.get("sha256"):
            errores.append(f"{o['id']}: sha256 de lo bajado distinto del registro")
        else:
            h = _git(repo, "hash-object", "-w", "--stdin", entrada=r.stdout)
            if h.stdout.decode().strip() != o["blob_sha"]:
                errores.append(f"{o['id']}: el sha git de lo bajado no es {o['blob_sha']}")
    return errores


def construir(repo: Path, objetos: list[dict], ref: str | None = None) -> tuple[str, str]:
    """Árbol plano + commit sin padres; devuelve (árbol, commit). Con `ref`, crea esa referencia local."""
    lineas = "".join(f"100644 blob {o['blob_sha']}\t{o['id']}\n" for o in sorted(objetos, key=lambda o: o["id"]))
    t = _git(repo, "mktree", entrada=lineas.encode())
    if t.returncode != 0:
        raise EspejoError("git mktree falló: " + t.stderr.decode(errors="replace").strip())
    arbol = t.stdout.decode().strip()
    msg = f"Espejo de los productos del registro del visor: {len(objetos)} objetos (T-527)\n"
    c = _git(repo, "commit-tree", arbol, entrada=msg.encode(), entorno=_ENTORNO_COMMIT)
    if c.returncode != 0:
        raise EspejoError("git commit-tree falló: " + c.stderr.decode(errors="replace").strip())
    commit = c.stdout.decode().strip()
    if ref:
        if not ref.startswith("refs/ddd/"):
            raise EspejoError("la referencia debe estar bajo refs/ddd/")
        u = _git(repo, "update-ref", ref, commit)
        if u.returncode != 0:
            raise EspejoError("git update-ref falló: " + u.stderr.decode(errors="replace").strip())
    return arbol, commit


def comprobar_arbol(repo: Path, commit: str, objetos: list[dict]) -> list[str]:
    """El árbol del commit contiene exactamente los objetos del registro y cada uno existe (`git cat-file -e`)."""
    ls = _git(repo, "ls-tree", "-r", commit)
    en_arbol = {}
    for linea in ls.stdout.decode().splitlines():
        meta, nombre = linea.split("\t", 1)
        en_arbol[nombre] = meta.split()[2]
    errores = []
    for o in objetos:
        if en_arbol.get(o["id"]) != o["blob_sha"]:
            errores.append(f"{o['id']}: no está en el árbol con su blob_sha")
        elif not existe(repo, o["blob_sha"]):
            errores.append(f"{o['id']}: git cat-file -e falla para {o['blob_sha']}")
    if len(en_arbol) != len(objetos):
        errores.append(f"el árbol tiene {len(en_arbol)} entradas y el registro {len(objetos)}")
    return errores


def ejecutar(registro: Path, repo: Path, con_traer: bool = False, ref: str | None = None, gh: tuple[str, ...] = ("gh",)) -> int:
    objetos = leer_objetos(registro)
    n = len(objetos)
    ausentes = faltan(repo, objetos)
    if ausentes and con_traer:
        for e in traer(repo, ausentes, gh):
            print(f"::error::{e}")
        ausentes = faltan(repo, objetos)
    print(f"Registro: {n} objetos · presentes (git cat-file -e): {n - len(ausentes)} de {n}")
    if ausentes:
        for o in ausentes:
            print(f"::error::{o['id']}: falta el objeto {o['blob_sha']}")
        return 1
    arbol, commit = construir(repo, objetos, ref)
    errores = comprobar_arbol(repo, commit, objetos)
    for e in errores:
        print(f"::error::{e}")
    if errores:
        return 1
    print(f"Árbol {arbol} · commit {commit} · {n} de {n} objetos en el árbol y presentes · "
          + (f"referencia local {ref} actualizada" if ref else "ENSAYO: sin referencia") + " · sin push")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--registro", type=Path, default=REGISTRO)
    ap.add_argument("--repo", type=Path, default=ROOT)
    ap.add_argument("--traer", action="store_true", help="baja con gh los blobs ausentes")
    ap.add_argument("--ref", default=None, help=f"crea la referencia local (p. ej. {REF_POR_DEFECTO}); sin ella, ensayo")
    a = ap.parse_args(argv)
    try:
        return ejecutar(a.registro, a.repo, a.traer, a.ref)
    except EspejoError as e:
        print(f"::error::{e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
