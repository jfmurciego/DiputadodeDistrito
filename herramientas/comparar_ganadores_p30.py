#!/usr/bin/env python3
# PROYECTO: Diputado de Distrito
# FICHERO: herramientas/comparar_ganadores_p30.py
# VERSIÓN: 1.0.0
# ANTERIOR: ninguna (fichero nuevo, T-704B)
# FECHA: 2026-12-03
# ESTADO: candidato
# QUÉ HACE: compara el ganador de la competición de P26 (P30 del motor 2) de DOS runs de la P00 y saca la tabla por territorio:
#   territorio, ganador y huella en cada run, y si cambia. Lo usa T-704B: la campaña con P26 en el runner (CPython 3.13.18) frente a la
#   ronda con P26 dentro de la imagen (3.11.13). Los cambios que T-666c y T-710 declaran por su motivo se marcan con --esperados; el resto
#   se atribuye al intérprete.
# ENTRADA: por cada run, o `--run-a/--run-b <id>` (baja los logs de los jobs «P26 Consolidación territorial» con `gh api`, solo lectura), o
#   `--logs-a/--logs-b <carpeta>` con un fichero por job (`*.log`). Lee la línea que imprime la competición:
#   `P30 nac13: P30_GANA_OTRO_PLAN ganador=exacto válido=True ... huella=<64 hex> ...`.
# FALLA CERRADO: sin ninguna línea en un run, o con dos líneas distintas para el mismo territorio dentro de un run, sale con 2 (no
#   compara con una tabla vacía ni elige una de dos).
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

LINEA = re.compile(r"P30 (?P<t>[a-z]{3}\d{2}): (?P<estado>\S+) ganador=(?P<g>\S+) .*?huella=(?P<h>[0-9a-f]{64})")
MARCA_TIEMPO = re.compile(r"^\d{4}-\d{2}-\d{2}T[\d:.]+Z ")
SALIDA_VACIA = 2


class ErrorComparacion(Exception):
    pass


def extraer(texto: str) -> dict[str, tuple[str, str]]:
    """{territorio: (ganador, huella)} de un log; dos líneas distintas del mismo territorio → ErrorComparacion."""
    res: dict[str, tuple[str, str]] = {}
    for linea in texto.splitlines():
        m = LINEA.search(MARCA_TIEMPO.sub("", linea))
        if not m:
            continue
        valor = (m["g"], m["h"])
        if res.get(m["t"], valor) != valor:
            raise ErrorComparacion(f"{m['t']}: dos líneas P30 distintas en el mismo run")
        res[m["t"]] = valor
    return res


def de_carpeta(carpeta: Path) -> dict[str, tuple[str, str]]:
    res: dict[str, tuple[str, str]] = {}
    for f in sorted(carpeta.glob("*.log")):
        for t, v in extraer(f.read_text(encoding="utf-8", errors="replace")).items():
            if res.get(t, v) != v:
                raise ErrorComparacion(f"{t}: ganadores distintos en {f.name} y otro log de la carpeta")
            res[t] = v
    return res


def de_run(run: str, repo: str) -> dict[str, tuple[str, str]]:  # pragma: no cover (red)
    import json

    def gh(ruta: str) -> str:
        return subprocess.run(["gh", "api", ruta], check=True, capture_output=True, text=True).stdout
    res: dict[str, tuple[str, str]] = {}
    pagina = 1
    while True:  # paginación a mano: --paginate falla tras el proxy
        jobs = json.loads(gh(f"repos/{repo}/actions/runs/{run}/jobs?per_page=100&page={pagina}"))["jobs"]
        if not jobs:
            return res
        for j in jobs:
            if "P26 Consolidación territorial" in j["name"] and j["conclusion"] == "success":
                for t, v in extraer(gh(f"repos/{repo}/actions/jobs/{j['id']}/logs")).items():
                    if res.get(t, v) != v:
                        raise ErrorComparacion(f"{t}: dos jobs del run {run} con ganadores distintos")
                    res[t] = v
        pagina += 1


def tabla(a, b, esperados: set[str] | None = None, etiqueta_a="A", etiqueta_b="B") -> tuple[str, dict]:
    esperados = esperados or set()
    filas, cuenta = [], {"cambia": 0, "esperado": 0, "intérprete": 0, "igual": 0, "solo_en_uno": 0}
    for t in sorted(set(a) | set(b)):
        ga, gb = a.get(t), b.get(t)
        if ga is None or gb is None:
            estado = "solo en " + (etiqueta_b if ga is None else etiqueta_a)
            cuenta["solo_en_uno"] += 1
        elif ga[0] == gb[0] and ga[1] == gb[1]:
            estado = "igual"
            cuenta["igual"] += 1
        else:
            cuenta["cambia"] += 1
            if t in esperados:
                estado = "cambia (esperado: T-666c/T-710)"
                cuenta["esperado"] += 1
            else:
                estado = "cambia (intérprete)"
                cuenta["intérprete"] += 1
        filas.append(f"| {t} | {ga[0] if ga else '—'} | {gb[0] if gb else '—'} | "
                     f"{(ga[1][:12] if ga else '—')} | {(gb[1][:12] if gb else '—')} | {estado} |")
    cab = (f"| territorio | ganador {etiqueta_a} | ganador {etiqueta_b} | huella {etiqueta_a} | huella {etiqueta_b} | ¿cambia? |\n"
           "|---|---|---|---|---|---|")
    return cab + "\n" + "\n".join(filas) + "\n", cuenta


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Tabla de ganadores de P26 entre dos runs (T-704B)")
    for lado in ("a", "b"):
        g = ap.add_mutually_exclusive_group(required=True)
        g.add_argument(f"--run-{lado}")
        g.add_argument(f"--logs-{lado}", type=Path)
    ap.add_argument("--repo", default="jfmurciego/DiputadodeDistrito")
    ap.add_argument("--esperados", default="", help="territorios que T-666c/T-710 declaran distintos, separados por comas")
    a = ap.parse_args(argv[1:])
    try:
        pa = de_carpeta(a.logs_a) if a.logs_a else de_run(a.run_a, a.repo)
        pb = de_carpeta(a.logs_b) if a.logs_b else de_run(a.run_b, a.repo)
    except ErrorComparacion as e:
        print(f"::error::{e}")
        return SALIDA_VACIA
    if not pa or not pb:
        print(f"::error::sin líneas P30 en {'A' if not pa else 'B'}: no se compara con una tabla vacía")
        return SALIDA_VACIA
    texto, cuenta = tabla(pa, pb, {t for t in a.esperados.split(",") if t}, "3.13.18", "3.11.13")
    print(texto)
    print(f"Resumen: {cuenta}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
