#!/usr/bin/env python3
"""Devuelve el commit de código del checkout, sin contar el commit de datos del registro en ensayo de una campaña.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.1
NOMBRE DE VERSIÓN: Checkout inmóvil con ensayo de campaña
FECHA: 2026-12-16
ESTADO: candidato
ANTERIOR: archivo/legacy/herramientas/checkout_inmovil_v1.0.0_20261216.py
CAMBIOS 1.0.1: T-636: se retira la excusa por asunto del commit. El ensayo se reconoce por lo que hace (un solo commit, un solo
  padre, solo rutas de registro), no por lo que dice su mensaje; un asunto cualquiera ya no basta ni sobra.
ANTERIOR (1.0.0): ninguna (fichero nuevo)
MOTIVO: T-634. Run 46759275496, job 143085140172 (nac43, P26 «Registrar producto territorial»): «SHA de checkout distinto
  del commit inmóvil autorizado» (exit 48). El paso «Registro en ensayo (campaña)» (`campana_registro.py ensayo`) aplica
  en el checkout las capturas anteriores del territorio y las confirma con un commit encima del commit autorizado
  (26b7e912), así que `git rev-parse HEAD` deja de serlo.
QUÉ HACE: con `--esperado <sha>` y `--original <sha del checkout antes del ensayo>` imprime el commit de código:
  - el original, si no es el esperado (el checkout ya no era el autorizado antes del ensayo);
  - HEAD, si HEAD es el esperado (sin campaña, o campaña sin capturas que re-aplicar);
  - el esperado, si HEAD es EXACTAMENTE un commit encima de él, con un solo padre, y que solo toca rutas de registro (RUTAS_ROBOT de P90 o el
    catálogo de preparación, el mismo filtro que `campana_registro.py capturar`, D-147);
  - HEAD en cualquier otro caso, de modo que la comparación del workflow siga fallando con 48.
  El código del motor no puede cambiar sin que salga 48: un commit que toque cualquier otra ruta, dos commits o un
  merge devuelven HEAD.
SALIDAS: 0 e imprime un sha; 2 si git falla.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "motor/herramientas"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import campana_estado as ce  # noqa: E402

CATALOGO = "motor/configuracion/catalogo_preparacion.yaml"


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True).stdout.strip()


def commit_de_codigo(root: Path, esperado: str, original: str = "") -> str:
    head = _git(root, "rev-parse", "HEAD")
    if original and original != esperado:  # el checkout ya no era el autorizado antes del ensayo
        return original
    if head == esperado:
        return head
    padres = _git(root, "rev-list", "--parents", "-n", "1", "HEAD").split()[1:]
    if padres != [esperado]:
        return head
    patron = ce.rutas_robot(root)
    rutas = [r for r in _git(root, "diff", "--name-only", "--no-renames", esperado, "HEAD").splitlines() if r]
    if any(r != CATALOGO and not patron.match(r) for r in rutas):
        return head
    return esperado


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root-dir", default=".")
    ap.add_argument("--esperado", required=True)
    ap.add_argument("--original", default="", help="SHA del checkout guardado antes del ensayo (vacío sin campaña)")
    args = ap.parse_args(argv)
    try:
        print(commit_de_codigo(Path(args.root_dir).resolve(), args.esperado, args.original))
    except subprocess.CalledProcessError as exc:
        print(f"::error::checkout_inmovil: git falló: {exc.stderr.strip()}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
