#!/usr/bin/env python3
"""Regenera `pruebas/tests/tiempos_ci.json` con los segundos por módulo de una batería de «P90 Automático» (T-583, reparto D-8).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.1
CAMBIOS: 1.0.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
NOMBRE DE VERSIÓN: Tiempos de la suite desde el log
FECHA: 2026-12-07
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: `pruebas/tests/tiempos_ci.json` era del 07-11: 243 de 521 ficheros sin tiempo (pesaban la mediana) y el reparto LPT de los
  5 grupos de `suite` quedaba desequilibrado (max/min 2,8 de mediana; diseño T-547, #1080).
QUÉ HACE: lee por la API REST (`gh api`, con reintentos) los logs de los jobs `suite (N)` de un run (la nocturna) y, dentro
  del paso de tests de cada grupo (de la línea «Grupo K/N:» a la primera «Ran N tests»), atribuye a cada módulo el tiempo
  entre el final del test anterior y el final de cada uno de sus tests (marca de tiempo de GitHub en cada línea; los tests
  con docstring cierran «... ok» en la línea siguiente). Escribe {"_fuente", "modulos"} con los módulos ordenados.
NO HACE: lanzar runs, descargar artefactos ni tocar el reparto (`motor/herramientas/repartir_tests.py` lo usa tal cual).

Uso: python motor/herramientas/tiempos_ci.py --run <id de la nocturna> [--repo dueño/repo] [--salida pruebas/tests/tiempos_ci.json]
     python motor/herramientas/tiempos_ci.py --logs a.log b.log ...   (sin red: logs ya bajados)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPO = "jfmurciego/DiputadodeDistrito"
LINEA = re.compile(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?)Z (.*)$")
INICIO = re.compile(r"Grupo \d+/\d+: \d+ de \d+ ficheros")
FIN_PASO = re.compile(r"^Ran \d+ tests? in ")
ID = re.compile(r"^\w+ \((test_\w+)\.[\w.]+\)")  # «test_x (test_mod.Clase.test_x)»: fija el módulo en curso
CIERRE = re.compile(r"(?:^|\.\.\. )(ok|FAIL|ERROR|skipped\b.*|expected failure|unexpected success)$")


def _ts(texto: str) -> float:
    entero, _, frac = texto.partition(".")
    base = dt.datetime.strptime(entero, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc).timestamp()
    return base + (float("0." + frac) if frac else 0.0)


def tiempos_de_log(texto: str) -> dict[str, float]:
    """Segundos por módulo en el paso de tests de un grupo. Sin «Grupo K/N:» no cuenta nada (fallo cerrado)."""
    salida: dict[str, float] = {}
    dentro, modulo, anterior = False, None, None
    for cruda in texto.splitlines():
        m = LINEA.match(cruda.rstrip("\r"))
        if not m:
            continue
        ts, linea = _ts(m.group(1)), m.group(2)
        if not dentro:
            if not INICIO.search(linea):  # la línea «Grupo» puede salir pegada a la primera de unittest (stdout y stderr)
                continue
            dentro, anterior = True, ts
        if FIN_PASO.match(linea):
            break
        mid = ID.match(linea)
        if mid:
            modulo = mid.group(1)
        if modulo and CIERRE.search(linea):
            salida[modulo] = salida.get(modulo, 0.0) + max(0.0, ts - anterior)
            anterior = ts
    return salida


def sumar(partes) -> dict[str, float]:
    total: dict[str, float] = {}
    for p in partes:
        for k, v in p.items():
            total[k] = total.get(k, 0.0) + v
    return {k: round(total[k], 1) for k in sorted(total)}


def gh(ruta: str, intentos: int = 4) -> str:
    for i in range(intentos):
        r = subprocess.run(["gh", "api", ruta], capture_output=True, text=True)
        if r.returncode == 0:
            return r.stdout
        if i + 1 < intentos:
            time.sleep(2 ** i * 5)
    raise RuntimeError(f"gh api {ruta}: {r.stderr.strip()[:300]}")


def logs_del_run(repo: str, run: int) -> list[str]:
    jobs = json.loads(gh(f"repos/{repo}/actions/runs/{run}/jobs?per_page=100"))["jobs"]
    suite = [j for j in jobs if re.fullmatch(r"suite \(\d+\)", j["name"])]
    if not suite or any(j["conclusion"] != "success" for j in suite):
        raise SystemExit(f"run {run}: hace falta una batería con todos los jobs suite en success ({[(j['name'], j['conclusion']) for j in suite]})")
    return [gh(f"repos/{repo}/actions/jobs/{j['id']}/logs") for j in sorted(suite, key=lambda j: j["name"])]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--run", type=int)
    g.add_argument("--logs", type=Path, nargs="+")
    ap.add_argument("--repo", default=REPO)
    ap.add_argument("--salida", type=Path, default=ROOT / "pruebas/tests" / "tiempos_ci.json")
    a = ap.parse_args(argv)
    textos = logs_del_run(a.repo, a.run) if a.run else [p.read_text(encoding="utf-8") for p in a.logs]
    partes = [tiempos_de_log(t) for t in textos]
    if not all(partes):
        raise SystemExit("algún log no tiene el paso de tests («Grupo K/N:» … «Ran N tests»): no se escribe nada")
    fuente = (f"run {a.run} (P90 Automático, {len(textos)} jobs suite)" if a.run else "logs locales") + \
        ": segundos por módulo de la suite unittest, medidos con las marcas de tiempo del log (herramientas/tiempos_ci.py)"
    modulos = sumar(partes)
    a.salida.write_text(json.dumps({"_fuente": fuente, "modulos": modulos}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(modulos)} módulos, {round(sum(modulos.values()))} s en total → {a.salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
