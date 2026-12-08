#!/usr/bin/env python3
"""Guardián de main: comprobaciones mecánicas que antes rompieron main.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.4.0 · FECHA: 2026-12-07 · ESTADO: candidato
CAMBIOS 1.4.0 (T-750b2): el registro vive en documentacion/REGISTRO_DE_CAMBIOS.md; al leer el predecesor «git:<sha>» se prueba también la ruta anterior (bajo docs/, sin el prefijo nuevo; un commit previo a la mudanza lo tiene allí).
CAMBIOS 1.3.0 (T-545): `registro` acepta «Anterior: git:<sha>» (40 hex) además de archivo/legacy/; el commit debe existir (si falta, se pide a origin con fetch --depth=1; si no aparece, falla) y la Versión actual ser mayor que la del predecesor; sin git, falla. Solo rige para el registro. El registro ya no se copia a archivo/legacy/ (motor/herramientas/numerar_registro.py 1.1.0).
CAMBIOS 1.2.0 (T-505): comprobación `coautores`: ningún commit de la PR (base..head), y por tanto ningún cuerpo de squash que GitHub
  prevea a partir de ellos, lleva líneas «Co-authored-by:» ni «Claude-Session:» (orden del propietario, 24-11). Solo en PR; `todo` no la incluye.
CAMBIOS 1.1.0 (T-46): `registro` comprueba también las entradas por fichero de documentacion/registro/ (nombre, título con
  la fecha del nombre, sin número ni cabecera, con cuerpo) y que el índice del registro solo apunte a entradas
  existentes, con números únicos y no mayores que la Versión de la cabecera.
ANTERIOR: archivo/legacy/herramientas/comprobar_guardian_main_v1.3.0_20261202.py
ANTERIOR (1.3.0): archivo/legacy/herramientas/comprobar_guardian_main_v1.2.0_20261126.py
ANTERIOR (1.2.0): archivo/legacy/herramientas/comprobar_guardian_main_v1.1.0_20261126.py
ANTERIOR (1.1.0): archivo/legacy/herramientas/comprobar_guardian_main_v1.0.0_20261107.py
QUÉ HACE: dos comprobaciones deterministas, sin modelo y solo con la biblioteca estándar:
  - marcas: ningún fichero versionado (git ls-files) contiene marcas de conflicto de Git
    (líneas que empiezan por «<<<<<<<», «|||||||» o «>>>>>>>», o «=======» dentro de un bloque abierto).
  - registro: la cabecera de documentacion/REGISTRO_DE_CAMBIOS.md es consecutiva a su ANTERIOR: el predecesor existe,
    su propia Versión es la que nombra el fichero y la Versión actual es la siguiente (último componente + 1);
    y las entradas por fichero de documentacion/registro/ tienen el formato de motor/herramientas/numerar_registro.py.
MOTIVO: marcas de conflicto en el registro rompieron main (hotfix #422); el plan de agentes (paso 1,
  documentacion/ARQUITECTURA/FRAMEWORK_AGENTES_Y_ESTRUCTURA.md §12) pide estas dos comprobaciones en CI.
Uso: python motor/herramientas/comprobar_guardian_main.py {marcas,registro,todo} [--raiz RUTA]
     python motor/herramientas/comprobar_guardian_main.py coautores --base SHA --head SHA [--raiz RUTA]
Salida: 0 si pasa; 1 con una línea «::error» por fallo.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTRO = "documentacion/REGISTRO_DE_CAMBIOS.md"
REGISTRO_ANTERIOR = "docs/" + "REGISTRO_DE_CAMBIOS.md"  # ruta del registro en los commits previos a T-750b2


def _registro_de(raiz, sha: str):
    """`git show <sha>:<registro>`: la ruta actual y, si el commit es anterior a la mudanza, la antigua."""
    r = None
    for ruta in (REGISTRO, REGISTRO_ANTERIOR):
        r = subprocess.run(["git", "show", f"{sha}:{ruta}"], cwd=raiz, capture_output=True, text=True, timeout=60)
        if r.returncode == 0:
            break
    return r

_OPEN = re.compile(r"^<{7}(?: |$)")
_BASE = re.compile(r"^\|{7}(?: |$)")
_SEP = re.compile(r"^={7}$")
_CLOSE = re.compile(r"^>{7}(?: |$)")
_VERSION = re.compile(r"(?mi)^\s*(?:\*\*)?Versi[oó]n:(?:\*\*)?\s*`?(\d+(?:\.\d+)+)`?\s*$")
_ANTERIOR = re.compile(r"(?mi)^\s*(?:\*\*)?Anterior:(?:\*\*)?\s*`?([^`\s]+)`?\s*$")


def marcas_en_texto(texto: str) -> list[int]:
    """Números de línea (1-based) con marcas de conflicto."""
    lineas: list[int] = []
    abierto = False
    for numero, linea in enumerate(texto.splitlines(), start=1):
        linea = linea.rstrip("\r")
        if _OPEN.match(linea):
            abierto = True
            lineas.append(numero)
        elif _BASE.match(linea) or _CLOSE.match(linea):
            lineas.append(numero)
            if _CLOSE.match(linea):
                abierto = False
        elif abierto and _SEP.match(linea):
            lineas.append(numero)
    return lineas


def ficheros_versionados(raiz: Path) -> list[Path]:
    salida = subprocess.run(
        ["git", "-C", str(raiz), "ls-files", "-z"], capture_output=True, check=True
    ).stdout.decode("utf-8", "surrogateescape")
    return [raiz / rel for rel in salida.split("\0") if rel]


def comprobar_marcas(ficheros: list[Path], raiz: Path) -> list[str]:
    errores: list[str] = []
    for ruta in ficheros:
        try:
            datos = ruta.read_bytes()
        except (FileNotFoundError, IsADirectoryError):
            continue
        if b"\0" in datos[:8192]:
            continue  # binario
        texto = datos.decode("utf-8", "replace")
        if "<<<<<<<" not in texto and ">>>>>>>" not in texto and "|||||||" not in texto:
            continue
        for numero in marcas_en_texto(texto):
            rel = ruta.relative_to(raiz) if ruta.is_relative_to(raiz) else ruta
            errores.append(f"::error file={rel},line={numero}::marca de conflicto de Git en {rel}:{numero}")
    return errores


def _version(texto: str) -> str | None:
    m = _VERSION.search(texto[:5000])
    return m.group(1) if m else None


def siguiente(version: str) -> str:
    partes = version.split(".")
    partes[-1] = str(int(partes[-1]) + 1)
    return ".".join(partes)


def comprobar_registro(raiz: Path) -> list[str]:
    ruta = raiz / REGISTRO
    if not ruta.is_file():
        return [f"::error file={REGISTRO}::no existe {REGISTRO}"]
    texto = ruta.read_text(encoding="utf-8")
    actual = _version(texto)
    if not actual:
        return [f"::error file={REGISTRO}::cabecera sin «Versión: X.Y.Z» parseable"]
    m = _ANTERIOR.search(texto[:5000])
    if not m:
        return [f"::error file={REGISTRO}::cabecera sin «Anterior:» parseable"]
    anterior_rel = m.group(1)
    if anterior_rel.startswith("git:"):
        sha = anterior_rel[4:]
        if not re.fullmatch(r"[0-9a-f]{40}", sha):
            return [f"::error file={REGISTRO}::Anterior git: sin sha de 40 hex: {anterior_rel}"]
        try:
            existe = subprocess.run(["git", "cat-file", "-e", f"{sha}^{{commit}}"], cwd=raiz,
                                    capture_output=True, text=True, timeout=60)
            r = _registro_de(raiz, sha)
        except (OSError, subprocess.SubprocessError) as e:
            return [f"::error file={REGISTRO}::git no responde al comprobar Anterior {anterior_rel}: {e}"]
        if existe.returncode != 0:
            # clon superficial (CI): el commit puede no estar descargado; se pide a origin y, si no aparece, falla
            try:
                subprocess.run(["git", "fetch", "--depth=1", "-q", "origin", sha], cwd=raiz, capture_output=True,
                               text=True, timeout=120)
                existe = subprocess.run(["git", "cat-file", "-e", f"{sha}^{{commit}}"], cwd=raiz,
                                        capture_output=True, text=True, timeout=60)
                r = _registro_de(raiz, sha)
            except (OSError, subprocess.SubprocessError) as e:
                return [f"::error file={REGISTRO}::git no responde al pedir {anterior_rel} a origin: {e}"]
            if existe.returncode != 0:
                return [f"::error file={REGISTRO}::Anterior {anterior_rel}: el commit no existe ni en origin"]
        previa = _version(r.stdout) if r.returncode == 0 else None
        if not previa:
            return [f"::error file={REGISTRO}::el commit {sha[:7]} no contiene un registro con «Versión:» parseable"]
        if tuple(map(int, actual.split("."))) <= tuple(map(int, previa.split("."))):
            return [f"::error file={REGISTRO}::Versión {actual} no es posterior a la del predecesor {previa}"]
        return []
    if not anterior_rel.startswith("archivo/legacy/"):
        return [f"::error file={REGISTRO}::Anterior debe apuntar a archivo/legacy/: {anterior_rel}"]
    anterior = raiz / anterior_rel
    if not anterior.is_file():
        return [f"::error file={REGISTRO}::falta la copia legacy del predecesor: {anterior_rel}"]
    previa = _version(anterior.read_text(encoding="utf-8"))
    if not previa:
        return [f"::error file={anterior_rel}::el predecesor no tiene «Versión:» parseable"]
    errores: list[str] = []
    nombrada = re.search(r"_v(\d+(?:\.\d+)+)(?:_|\.md$)", anterior.name)
    if nombrada and nombrada.group(1) != previa:
        errores.append(
            f"::error file={anterior_rel}::el nombre dice {nombrada.group(1)} y la cabecera {previa}"
        )
    if actual != siguiente(previa):
        errores.append(
            f"::error file={REGISTRO}::numeración no consecutiva: Versión {actual} tras {previa} "
            f"(se esperaba {siguiente(previa)}); no edites el registro a mano: deja tu entrada en documentacion/registro/"
        )
    return errores


def comprobar_fragmentos(raiz: Path) -> list[str]:
    """Entradas por fichero (T-46): formato de documentacion/registro/*.md e índice coherente."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import numerar_registro as nr  # noqa: E402

    errores: list[str] = []
    for f in nr.fragmentos(raiz):
        try:
            nr.leer_fragmento(f)
        except nr.FormatoError as e:
            errores.append(f"::error file={nr.FRAGMENTOS}/{f.name}::{e}")
    ruta = raiz / REGISTRO
    if not ruta.is_file():
        return errores
    texto = ruta.read_text(encoding="utf-8")
    actual = _version(texto)
    vistos: set[str] = set()
    for version, rel in nr.indice(texto):
        if version in vistos:
            errores.append(f"::error file={REGISTRO}::número {version} repetido en el índice")
        vistos.add(version)
        if not (raiz / "documentacion" / rel).is_file():
            errores.append(f"::error file={REGISTRO}::el índice apunta a documentacion/{rel}, que no existe")
        if actual and tuple(map(int, version.split("."))) > tuple(map(int, actual.split("."))):
            errores.append(f"::error file={REGISTRO}::el índice tiene {version}, mayor que la Versión {actual}")
    return errores


_PROHIBIDAS = re.compile(r"(?mi)^[ \t]*(co-authored-by|claude-session)[ \t]*:")


def prohibidas_en_mensaje(mensaje: str) -> list[str]:
    """Marcas «Co-authored-by»/«Claude-Session» (al inicio de línea) de un mensaje de commit."""
    return sorted({m.group(1).lower() for m in _PROHIBIDAS.finditer(mensaje)})


def comprobar_coautores(raiz: Path, base: str, head: str) -> list[str]:
    """Commits de base..head (sin merges) y cuerpo previsto del squash sin «Co-authored-by» ni «Claude-Session»."""
    salida = subprocess.run(
        ["git", "-C", str(raiz), "log", "--no-merges", "--format=%H%x00%B%x01", f"{base}..{head}"],
        capture_output=True, check=True,
    ).stdout.decode("utf-8", "replace")
    errores: list[str] = []
    for bloque in salida.split("\x01"):
        if not bloque.strip():
            continue
        sha, _, mensaje = bloque.strip().partition("\0")
        marcas = prohibidas_en_mensaje(mensaje)
        if marcas:
            errores.append(
                f"::error::el commit {sha[:10]} lleva {', '.join(marcas)}: GitHub lo copia al cuerpo del squash; "
                f"reescribe el mensaje sin esas líneas (orden del propietario, 24-11)"
            )
    return errores


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("comprobacion", choices=["marcas", "registro", "todo", "coautores"])
    parser.add_argument("--base")
    parser.add_argument("--head")
    parser.add_argument("--raiz", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    raiz = args.raiz.resolve()
    errores: list[str] = []
    if args.comprobacion == "coautores":
        if not (args.base and args.head):
            parser.error("coautores exige --base y --head")
        errores += comprobar_coautores(raiz, args.base, args.head)
    if args.comprobacion in ("marcas", "todo"):
        errores += comprobar_marcas(ficheros_versionados(raiz), raiz)
    if args.comprobacion in ("registro", "todo"):
        errores += comprobar_registro(raiz)
        errores += comprobar_fragmentos(raiz)
    for error in errores:
        print(error)
    if not errores:
        print(f"OK: {args.comprobacion}")
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
