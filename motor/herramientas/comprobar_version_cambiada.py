#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Guardián de la PR: un fichero versionado que cambia sube su cabecera VERSIÓN.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-20 · ESTADO: candidato
CAMBIOS: 1.0.0 — fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: hallazgo del 20-12-2026 de la auditoría global, descubierto al construir los controles limpios de M-A4CERT-14. La regla de
  `.claude/rules/gobernanza.md` («cada cambio de un fichero versionado sube su cabecera VERSIÓN y deja la copia anterior en
  `archivo/legacy/`») solo la comprobaba `tests.test_r015_invariantes.GovernanceHeaders`, y solo para 17 ficheros fijos: ninguna guardia
  comparaba la VERSIÓN de un fichero cambiado con la de su base. Desde el 20-11, de 201 cambios de código fusionados en `main`, 24
  tocaron ficheros versionados sin subirla (322 ficheros): 6 reorganizaciones de rutas (D-293, T-762) y 18 cambios de uno o dos ficheros,
  como #1585 en `huella_checkpoint_m05.py` (1.2.0) y `huella_checkpoint_motor.py` (1.6.0), que pasó la CI.
QUÉ HACE: compara la base común de la PR con su cabeza (`git merge-base BASE HEAD`..`HEAD`, sin los cambios que `main` metió después) y,
  para cada fichero `.py` de `motor/` y `pruebas/` MODIFICADO (o renombrado con cambios) cuya versión de la base ya tenía una cabecera
  `VERSIÓN: X.Y.Z` en sus primeras 80 líneas (con o sin «#»), exige que la cabecera de la cabeza tenga otra versión. Falla si la
  VERSIÓN no cambia o si el fichero pierde la cabecera. No mira ficheros nuevos, borrados ni renombrados sin cambios, ni lo que no tiene
  cabecera. Solo biblioteca estándar y `git`; determinista; de solo lectura. NO exige la copia de `archivo/legacy/`: eso lo siguen
  vigilando `GovernanceHeaders`, `test_t545_legacy` y `test_mudanza`; aquí solo avisa (`::warning`) si el `ANTERIOR` de un fichero cuya
  VERSIÓN sube apunta a una copia de `archivo/legacy/` que no existe.
EXENCIONES: una línea en la entrada de registro de la propia PR (`documentacion/registro/AAAA-MM-DD_<rama>.md`, añadida o modificada por
  ella): `Sin subir VERSIÓN: <ruta o patrón>[, <ruta o patrón>…] — <motivo de al menos 10 caracteres>`. Los patrones son de `fnmatch`
  (el `*` casa también con `/`). Una exención sin motivo no vale; una exención que no casa con ningún fichero cambiado avisa. Así la
  excepción queda escrita, firmada por la PR y a la vista de quien revise (mudanzas de rutas D-293/D-295, cambios mecánicos).
USO: python motor/herramientas/comprobar_version_cambiada.py --base SHA [--head SHA] [--raiz RUTA] [--modo exigir|aviso]
  En CI de una PR: `git fetch --no-tags --depth=1000 origin "$BASE_SHA" "$HEAD_SHA"` y después este script con `--base "$BASE_SHA" --head "$HEAD_SHA"`.
  En local: `--base origin/main` (con `--head HEAD` por defecto). `--modo aviso` imprime `::warning` y sale con 0.
SALIDA: 0 si pasa (o con `--modo aviso`); 1 con una línea `::error file=<ruta>::…` por incumplimiento, o si git no responde, no se puede
  resolver la base o no deja leer un fichero cambiado (falla cerrado: sin ancestro común o sin lectura no se da nada por bueno).
LÍMITES: no valida el contenido de la VERSIÓN (que sea mayor, que el CAMBIOS la cuente), solo que cambie; no mira `.yml` ni `.js`; no se
  engancha a ningún workflow (la activación en la CI es una PR protegida aparte); no corre en `main` (allí un fallo dejaría `main` en rojo
  sin que la PR lo hubiera visto).
"""
from __future__ import annotations

import argparse
import fnmatch
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERSION = "1.0.0"
LINEAS_DE_CABECERA = 80
PREFIJOS_DEL_ALCANCE = ("motor/", "pruebas/")
FRAGMENTOS = "documentacion/registro/"
MIN_MOTIVO = 10

_VERSION = re.compile(r"(?m)^[ \t]*(?:#[ \t]*)?VERSI[ÓO]N[ \t]*:[ \t]*v?(\d+(?:\.\d+)+)")
_ANTERIOR = re.compile(r"(?m)^[ \t]*(?:#[ \t]*)?ANTERIOR[^:\n]*:[ \t]*`?([^\s`]+)`?")
_EXENCION = re.compile(r"(?m)^[ \t]*(?:[-*][ \t]+)?(?:\*\*)?Sin subir (?:la )?VERSI[ÓO]N[ \t]*(?:\*\*[ \t]*:|:(?:\*\*)?)[ \t]*"
                       r"(?P<rutas>.+?)[ \t]+[—–][ \t]+(?P<motivo>\S.*?)[ \t]*$")


class ErrorDeGit(RuntimeError):
    pass


def version_de(texto: str | None) -> str | None:
    """La VERSIÓN de la cabecera (primeras 80 líneas), o None si no hay cabecera versionada."""
    if texto is None:
        return None
    m = _VERSION.search("\n".join(texto.splitlines()[:LINEAS_DE_CABECERA]))
    return m.group(1) if m else None


def del_alcance(ruta: str) -> bool:
    """Ficheros `.py` de `motor/` y `pruebas/`; fuera `archivo/` (copias), fixtures y cachés."""
    return (ruta.endswith(".py") and ruta.startswith(PREFIJOS_DEL_ALCANCE)
            and "/fixtures/" not in ruta and "/__pycache__/" not in ruta)


def _git(raiz: Path, *args: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(["git", "-C", str(raiz), *args], capture_output=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as e:
        raise ErrorDeGit(f"git no responde: {e}") from e


def _resolver(raiz: Path, rev: str) -> str:
    r = _git(raiz, "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}")
    if r.returncode != 0:
        raise ErrorDeGit(f"no encuentro el commit «{rev}» en el clon (¿superficial? `git fetch --no-tags --depth=1000 origin {rev}`)")
    return r.stdout.decode().strip()


def _base_comun(raiz: Path, base: str, head: str) -> str:
    r = _git(raiz, "merge-base", base, head)
    if r.returncode != 0 or not r.stdout.strip():
        raise ErrorDeGit(f"{base[:10]} y {head[:10]} no tienen ancestro común en el clon (¿superficial? "
                         f"`git fetch --no-tags --depth=1000 origin {base} {head}`): sin base común no se da nada por bueno")
    return r.stdout.decode().strip()


def _leer(raiz: Path, rev: str, ruta: str) -> str:
    """Texto de `ruta` en `rev`. Un fichero que el diff da por existente y no se deja leer es un fallo de git, no «sin cabecera»: falla cerrado."""
    r = _git(raiz, "show", f"{rev}:{ruta}")
    if r.returncode != 0:
        raise ErrorDeGit(f"no puedo leer {ruta} en {rev[:10]}: {r.stderr.decode('utf-8', 'replace').strip()[:150]}")
    return r.stdout.decode("utf-8", "replace")


def _cambios(raiz: Path, base_comun: str, head: str, pathspec: str) -> list[tuple[str, str, str]]:
    """(estado, ruta_antes, ruta_ahora) de lo que `git diff -M` ve entre la base común y la cabeza, filtrado por pathspec."""
    r = _git(raiz, "-c", "core.quotepath=off", "diff", "--name-status", "-z", "-M", "--diff-filter=AMR", base_comun, head, "--", pathspec)
    if r.returncode != 0:
        raise ErrorDeGit(f"git diff falló: {r.stderr.decode('utf-8', 'replace').strip()[:200]}")
    partes = r.stdout.decode("utf-8", "replace").split("\0")
    salida, i = [], 0
    while i < len(partes) and partes[i]:
        estado = partes[i]
        if estado.startswith("R"):
            salida.append((estado, partes[i + 1], partes[i + 2]))
            i += 3
        else:
            salida.append((estado, partes[i + 1], partes[i + 1]))
            i += 2
    return salida


def exenciones(raiz: Path, base_comun: str, head: str) -> list[dict]:
    """Líneas «Sin subir VERSIÓN: patrón[, patrón] — motivo» de las entradas de registro que la PR añade o modifica."""
    salida = []
    for _estado, _antes, ruta in _cambios(raiz, base_comun, head, f"{FRAGMENTOS}*.md"):
        texto = _leer(raiz, head, ruta)
        for m in _EXENCION.finditer(texto):
            patrones = [p.strip("` ") for p in re.split(r"[,\s]+", m.group("rutas")) if p.strip("` ")]
            salida.append({"patrones": patrones, "motivo": m.group("motivo").strip(), "registro": ruta})
    return salida


def _copia_anterior_inexistente(raiz: Path, head: str, texto_nuevo: str) -> list[str]:
    """Rutas de `archivo/legacy/` que el ANTERIOR del fichero nombra y que no existen en la cabeza (aviso, no fallo)."""
    faltan = []
    for ruta in _ANTERIOR.findall("\n".join(texto_nuevo.splitlines()[:LINEAS_DE_CABECERA])):
        if ruta.startswith("archivo/legacy/") and _git(raiz, "cat-file", "-e", f"{head}:{ruta}").returncode != 0:
            faltan.append(ruta)
    return faltan


def comprobar(raiz: Path, base: str, head: str = "HEAD") -> dict:
    """Resultado de la comprobación: errores, avisos y cifras. Lanza ErrorDeGit si no se puede resolver la base."""
    base_sha, head_sha = _resolver(raiz, base), _resolver(raiz, head)
    comun = _base_comun(raiz, base_sha, head_sha)
    exentas = exenciones(raiz, comun, head_sha)
    usadas: set[int] = set()
    errores: list[dict] = []
    avisos: list[dict] = []
    revisados = subieron = exentos = sin_cabecera = 0
    for estado, antes, ahora in _cambios(raiz, comun, head_sha, "*.py"):
        if estado == "A" or not del_alcance(ahora) or not del_alcance(antes):
            continue
        texto_antes, texto_ahora = _leer(raiz, comun, antes), _leer(raiz, head_sha, ahora)
        if texto_antes == texto_ahora:
            continue  # renombrado sin cambios
        v_antes = version_de(texto_antes)
        if v_antes is None:
            sin_cabecera += 1
            continue
        revisados += 1
        v_ahora = version_de(texto_ahora)
        if v_ahora is not None and v_ahora != v_antes:
            subieron += 1
            for ruta in _copia_anterior_inexistente(raiz, head_sha, texto_ahora):
                avisos.append({"ruta": ahora, "mensaje": f"su ANTERIOR apunta a {ruta}, que no existe: deja la copia de la versión {v_antes}"})
            continue
        problema = (f"cambia y conserva la VERSIÓN {v_antes}" if v_ahora == v_antes
                    else f"ha perdido su cabecera VERSIÓN (era {v_antes})")
        exencion = next(((i, e) for i, e in enumerate(exentas)
                         if len(e["motivo"]) >= MIN_MOTIVO and any(fnmatch.fnmatchcase(ahora, p) or fnmatch.fnmatchcase(antes, p) for p in e["patrones"])), None)
        if exencion is not None:
            usadas.add(exencion[0])
            exentos += 1
            avisos.append({"ruta": ahora, "mensaje": f"{problema}; exenta en {exencion[1]['registro']}: {exencion[1]['motivo']}", "nivel": "notice"})
            continue
        errores.append({"ruta": ahora, "mensaje": (
            f"{problema}. Sube la cabecera VERSIÓN (con CAMBIOS y MOTIVO) y deja la copia anterior en archivo/legacy/ "
            f"(.claude/rules/gobernanza.md), o declara la exención en el registro de la PR: «Sin subir VERSIÓN: {ahora} — motivo de al menos {MIN_MOTIVO} caracteres»")})
    for i, e in enumerate(exentas):
        if len(e["motivo"]) < MIN_MOTIVO:
            avisos.append({"ruta": e["registro"], "mensaje": f"la exención «{', '.join(e['patrones'])}» no vale: el motivo tiene menos de {MIN_MOTIVO} caracteres"})
        elif i not in usadas:
            avisos.append({"ruta": e["registro"], "mensaje": f"la exención «{', '.join(e['patrones'])}» no casa con ningún fichero versionado que la PR cambie sin subir la VERSIÓN"})
    return {"base_comun": comun, "revisados": revisados, "subieron": subieron, "exentos": exentos, "sin_cabecera": sin_cabecera,
            "errores": errores, "avisos": avisos}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", required=True, help="SHA o referencia de la base de la PR (p. ej. origin/main)")
    parser.add_argument("--head", default="HEAD", help="SHA o referencia de la cabeza de la PR (por defecto HEAD)")
    parser.add_argument("--raiz", type=Path, default=ROOT)
    parser.add_argument("--modo", choices=["exigir", "aviso"], default="exigir")
    args = parser.parse_args(argv)
    try:
        r = comprobar(args.raiz.resolve(), args.base, args.head)
    except ErrorDeGit as e:
        print(f"::error::{e}")
        return 1
    nivel_error = "error" if args.modo == "exigir" else "warning"
    for a in r["avisos"]:
        print(f"::{a.get('nivel', 'warning')} file={a['ruta']}::{a['mensaje']}")
    for e in r["errores"]:
        print(f"::{nivel_error} file={e['ruta']}::{e['mensaje']}")
    resumen = (f"{r['revisados']} ficheros versionados cambiados: {r['subieron']} con VERSIÓN nueva, {r['exentos']} exentos, "
               f"{len(r['errores'])} sin subirla ({r['sin_cabecera']} cambiados sin cabecera, no cuentan)")
    if r["errores"] and args.modo == "exigir":
        print(f"FALLO: version — {resumen}")
        return 1
    print(f"OK: version — {resumen}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
