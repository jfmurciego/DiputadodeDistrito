#!/usr/bin/env python3
"""Decide si una PR exige revisión independiente por tocar rutas protegidas (T-550, D-217).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.1 · FECHA: 2026-12-05 · ESTADO: candidato
CAMBIOS: 1.0.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
CAMBIOS 1.0.0 (T-550): fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: criterio de T-550 aprobado por el propietario el 05-12 («Apruebo los criterios de T-550, T-552 y T-554 con las dos
  excepciones»), excepción a T-293 (revisor de PR solo con la etiqueta `revisar-ia`): en toda PR que toque una ruta que
  gobierna la fusión o la CI, la revisión independiente es obligatoria con o sin etiqueta.
QUÉ HACE: con la lista de ficheros de la PR (GET pulls/<n>/files, completa) devuelve
  {"revision_obligatoria": bool, "rutas": [...], "motivo": "..."}. Las rutas son las mismas que impiden la fusión
  automática (`decidir_auto_merge.RUTAS_PROTEGIDAS`, una sola fuente). Falla cerrado: lista ausente, vacía o ilegible →
  obligatoria. No mira etiquetas: la etiqueta no la evita. Sin red; código de salida 0 siempre.
NO HACE: lanzar el revisor ni bloquear nada; el enganche en `p90-automatico.yml` (el job `revisor` y el veredicto) es una PR
  posterior, con el turno del Coordinador sobre ese workflow.
Uso: python motor/herramientas/exigir_revision.py --ficheros f.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "motor") not in sys.path:
    sys.path.insert(0, str(ROOT / "motor"))
from herramientas.decidir_auto_merge import RUTAS_PROTEGIDAS, protegidas  # noqa: E402,F401


def decidir(ficheros, etiquetas=None) -> dict:
    """`etiquetas` se acepta para dejar claro que no cuenta; la decisión solo mira los ficheros."""
    del etiquetas
    if not isinstance(ficheros, list) or not ficheros or not all(
            isinstance(f, dict) and f.get("filename") for f in ficheros):
        return {"revision_obligatoria": True, "rutas": [], "motivo": "lista de ficheros ausente, vacía o ilegible"}
    tocadas = protegidas(ficheros)
    if tocadas:
        return {"revision_obligatoria": True, "rutas": tocadas,
                "motivo": "toca rutas protegidas: " + ", ".join(tocadas[:5])}
    return {"revision_obligatoria": False, "rutas": [], "motivo": "ninguna ruta protegida"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ficheros", type=Path, required=True, help="JSON de GET pulls/<n>/files (lista completa)")
    a = ap.parse_args(argv)
    try:
        ficheros = json.loads(a.ficheros.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        ficheros = None
    print(json.dumps(decidir(ficheros), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
