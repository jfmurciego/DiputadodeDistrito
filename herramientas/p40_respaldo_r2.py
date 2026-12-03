#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Respaldo de R2 para la descarga de P40 Publicación cuando el run vigente ya caducó en Actions (T-709).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Respaldo de R2 de P40 Publicación
FECHA: 2026-12-03
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS 1.0.0: fichero nuevo (T-709).
MOTIVO: la P40 de Ceuta y Melilla (run 47074766323) dio LOTE_RECHAZADO: el resolver elige la última 00 con la puerta 04 en verde
  (43755466122 y 43755885850, de hace semanas) y sus artefactos de Actions habían caducado (404). El producto sigue archivado en R2
  (`ddd-minimo-<run>-M08`, D-179) y la descarga no lo miraba si fallaba la completa.
QUÉ HACE: `p40_respaldo_r2.py <run> <raíz> [--root .]`. (1) Comprueba por la API (sin descargar) que el run caducó: 404/410 al listar sus
  artefactos o ninguno vivo; en otro caso (artefactos vivos, 5xx, red) sale 75 sin tocar nada: no es una caducidad y el llamador conserva
  su error de siempre. (2) Si caducó, busca `ddd-minimo-<run>-M08` en `orchestracion/archivo_r2.json`, lo baja de R2, verifica su sha256 contra
  ese registro y lo extrae en `<raíz>/ddd-state-<run>-M08/` (`restaurar_estado_r2.restaurar`); exige que traiga `production_status.json` y el
  GeoJSON M08 (el mínimo no trae `decision.json`; ningún paso posterior de la P40 lo lee). (3) Si no está en R2 o no se puede usar, PARA con
  `::error::P40_PRODUCTO_CADUCADO` (nombra territorio y run, rc 44): nunca elige otro run en silencio.
SALIDAS: 0 restaurado; 44 P40_PRODUCTO_CADUCADO; 75 el run no está caducado (o no se pudo saber).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import restaurar_estado_r2 as r2  # noqa: E402

RC_CADUCADO = 44
RC_NO_CADUCADO = 75


def consultar_artefactos(run: str) -> tuple[int, list[dict]]:
    """(código HTTP, artefactos) de `actions/runs/<run>/artifacts` con `gh api`; código 0 = fallo de red o de la herramienta."""
    repo = os.environ.get("GITHUB_REPOSITORY", "jfmurciego/DiputadodeDistrito")
    p = subprocess.run(["gh", "api", f"repos/{repo}/actions/runs/{run}/artifacts?per_page=100"], capture_output=True, text=True)
    if p.returncode == 0:
        try:
            return 200, list(json.loads(p.stdout).get("artifacts") or [])
        except (ValueError, AttributeError):
            return 0, []
    for codigo in (404, 410):
        if f"HTTP {codigo}" in p.stderr:
            return codigo, []
    return 0, []


def caducado(run: str, consulta=consultar_artefactos) -> bool:
    codigo, arts = consulta(run)
    if codigo in (404, 410):
        return True
    return codigo == 200 and all(a.get("expired") for a in arts)  # sin artefactos o todos caducados; con alguno vivo, no


def territorio(root: Path, run: str) -> str:
    """Territorio del run: su registro durable en git; si no, el del archivo de R2; si no, `desconocido`."""
    for p in sorted((root / "territorios").glob(f"*/evidencia/ejecuciones_completas/{run}.json")):
        return p.parents[2].name
    man = root / "orchestracion" / "archivo_r2.json"
    try:
        for e in json.loads(man.read_text(encoding="utf-8")).get("artefactos", {}).values():
            if str(e.get("run_id")) == str(run) and e.get("territorio"):
                return str(e["territorio"])
    except (OSError, ValueError):
        pass
    return "desconocido"


def _parar(t: str, run: str, motivo: str) -> int:
    print(f"::error::P40_PRODUCTO_CADUCADO: {t}: el run {run} caducó en Actions y {motivo}; no se elige otro run", file=sys.stderr)
    return RC_CADUCADO


def respaldar(run: str, destino: Path, root: Path = ROOT, consulta=consultar_artefactos, cp=r2.fuente_r2._cp,
              manifiesto: Path | None = None) -> int:
    t = territorio(root, run)
    if not caducado(run, consulta):
        print(f"P40_RESPALDO_R2: {t}: el run {run} no figura como caducado en Actions; no se usa R2", file=sys.stderr)
        return RC_NO_CADUCADO
    man = manifiesto or root / "orchestracion" / "archivo_r2.json"
    datos = json.loads(man.read_text(encoding="utf-8")) if man.is_file() else {}
    if r2.buscar(run, "M08", datos) is None:
        return _parar(t, run, f"no hay ddd-minimo-{run}-M08 en R2 (orchestracion/archivo_r2.json)")
    rc = r2.restaurar(run, destino, estados=("M08",), manifiesto=man, cp=cp)
    if rc != 0:
        return _parar(t, run, f"el respaldo de R2 no se pudo usar (restaurar_estado_r2 rc={rc}; motivo en las líneas anteriores)")
    base = Path(destino) / f"ddd-state-{run}-M08"
    faltan = [n for n, ok in (("production_status.json", any(base.rglob("production_status.json"))),
                              ("*_m08_distritos_resultados.geojson.zip", any(base.rglob("*_m08_distritos_resultados.geojson.zip"))))
              if not ok]
    if faltan:
        return _parar(t, run, f"el paquete de R2 no trae {', '.join(faltan)}")
    print(f"P40_RESPALDO_R2: {t}: run {run} restaurado desde R2 (ddd-minimo-{run}-M08, sha256 verificado)")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("run")
    ap.add_argument("destino")
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args(argv)
    return respaldar(str(a.run), Path(a.destino), Path(a.root))


if __name__ == "__main__":
    raise SystemExit(main())
