#!/usr/bin/env python3
"""Regenera `pruebas/tests/tiempos_ci.json` con los segundos por módulo de una batería de «P90 Automático» (T-583, reparto D-8).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.0
CAMBIOS: 1.1.0 (auditoría 18-12, M-A8-16): modo `--actualizar` (los pesos del log se funden con los vigentes en vez de reescribir el
  fichero entero: lo que el log no trae conserva su peso, lo que ya no existe en pruebas/tests se descarta), piso de `--piso` segundos
  (0,1 por defecto) en los dos modos (286 de 738 claves estaban a 0,0) e informe del reparto (concentración de los 5 módulos más
  pesados y carga del grupo más lento sobre la media en `--grupos` grupos LPT, solo informa: no cambia la partición de la CI). Sin
  `--actualizar` el fichero sale como antes salvo el piso; `tiempos_de_log`, `sumar` y `logs_del_run` no cambian.
  1.0.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
NOMBRE DE VERSIÓN: Tiempos de la suite desde el log, con actualización incremental y piso
FECHA: 2026-12-18
ESTADO: candidato
ANTERIOR: archivo/legacy/herramientas/tiempos_ci_v1.0.1_20261207.py
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO 1.1.0: `pruebas/tests/tiempos_ci.json` era del run de #1306 y el propio fichero admitía que las claves posteriores «conservan su peso
  previo» (auditoría a8, H-A8-14): 286 de 738 módulos a 0 s y 5 módulos con el 30 % del tiempo, así que el reparto LPT usaba pesos falsos.
  Regenerarlo a mano exigía acordarse; con `--actualizar` un paso de la nocturna lo deja listo en una sola orden y sin perder claves.
MOTIVO: `pruebas/tests/tiempos_ci.json` era del 07-11: 243 de 521 ficheros sin tiempo (pesaban la mediana) y el reparto LPT de los
  5 grupos de `suite` quedaba desequilibrado (max/min 2,8 de mediana; diseño T-547, #1080).
QUÉ HACE: lee por la API REST (`gh api`, con reintentos) los logs de los jobs `suite (N)` de un run (la nocturna) y, dentro
  del paso de tests de cada grupo (de la línea «Grupo K/N:» a la primera «Ran N tests»), atribuye a cada módulo el tiempo
  entre el final del test anterior y el final de cada uno de sus tests (marca de tiempo de GitHub en cada línea; los tests
  con docstring cierran «... ok» en la línea siguiente). Escribe {"_fuente", "modulos"} con los módulos ordenados.
  `--actualizar` (1.1.0): en vez de reescribir el fichero, funde lo medido con lo vigente de forma determinista (mismas entradas,
  mismos bytes; sin fechas): cada módulo del log toma su medida; los que el log no trae conservan su peso (un log parcial no borra
  claves); los que ya no son un `test_*.py` de `--tests` se descartan; ninguno baja de `--piso` s. Imprime cuántos cambian, los
  módulos sin peso y el reparto (los 5 más pesados y la carga del grupo LPT más lento sobre la media).
NO HACE: lanzar runs, descargar artefactos ni tocar el reparto (`motor/herramientas/repartir_tests.py` lo usa tal cual); tampoco
  decide el reparto de los módulos más pesados: solo mide y lo cuenta.

Uso: python motor/herramientas/tiempos_ci.py --run <id de la nocturna> [--repo dueño/repo] [--salida pruebas/tests/tiempos_ci.json]
     python motor/herramientas/tiempos_ci.py --logs a.log b.log ...   (sin red: logs ya bajados)
     python motor/herramientas/tiempos_ci.py --actualizar --run <id>  (o --logs ...): funde en el fichero vigente en vez de reescribirlo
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


PISO = 0.1  # s: ninguna clave a 0 (un peso 0 hace que el reparto LPT ignore el módulo)
GRUPOS = 6  # grupos de `suite` de la CI (p90-automatico.yml, matriz de 1 a 6)


def con_piso(pesos: dict[str, float], piso: float = PISO) -> dict[str, float]:
    return {k: max(round(float(v), 1), piso) for k, v in sorted(pesos.items())}


def actualizar(previo: dict[str, float], medidos: dict[str, float], existentes: set[str] | None = None, piso: float = PISO) -> tuple[dict[str, float], dict]:
    """Pesos tras fundir `medidos` (del log) en `previo` (los vigentes). Determinista y sin reloj.

    Un módulo medido toma su medida; uno no medido conserva el peso previo; con `existentes` (los `test_*.py` de pruebas/tests) se
    descartan los que ya no existen y se avisan los que existen sin peso (no se inventa uno: el guardián T-706 los señala).
    """
    nuevos = con_piso({n: medidos.get(n, previo.get(n)) for n in set(previo) | set(medidos) if existentes is None or n in existentes}, piso)
    descartados = sorted(n for n in set(previo) | set(medidos) if n not in nuevos)
    resumen = {"actualizados": sorted(n for n in nuevos if n in medidos), "conservados": sorted(n for n in nuevos if n not in medidos),
               "descartados": descartados, "sin_peso": sorted(existentes - set(nuevos)) if existentes is not None else [],
               "elevados_al_piso": sorted(n for n in nuevos if nuevos[n] == piso and round(float((medidos if n in medidos else previo)[n]), 1) < piso)}
    return nuevos, resumen


def reparto(pesos: dict[str, float], grupos: int = GRUPOS, cuantos: int = 5) -> dict:
    """Lo que la auditoría pide medir (H-A8-14): peso de los `cuantos` módulos más pesados y carga del grupo LPT más lento sobre la media."""
    from repartir_tests import repartir  # mismo directorio: el script lo trae en sys.path
    total = sum(pesos.values())
    cargas = [sum(pesos[n] for n in g) for g in repartir(pesos, grupos)]
    top = sorted(pesos.items(), key=lambda kv: (-kv[1], kv[0]))[:cuantos]
    return {"total_s": round(total, 1), "mas_pesados": top, "fraccion_mas_pesados": (sum(v for _, v in top) / total) if total else 0.0,
            "grupos": grupos, "cargas_s": [round(c, 1) for c in cargas], "mas_lento_sobre_la_media": (max(cargas) / (total / grupos)) if total else 0.0}


def informe(pesos: dict[str, float], resumen: dict | None, grupos: int) -> str:
    r = reparto(pesos, grupos)
    lineas = []
    if resumen:
        lineas.append(f"actualizados {len(resumen['actualizados'])}, conservados {len(resumen['conservados'])}, descartados {len(resumen['descartados'])}"
                      f" ({', '.join(resumen['descartados'][:5])}{'…' if len(resumen['descartados']) > 5 else ''}), sin peso {len(resumen['sin_peso'])}"
                      f", elevados al piso {len(resumen['elevados_al_piso'])}")
    lineas.append(f"{len(pesos)} módulos, {round(r['total_s'])} s; los {len(r['mas_pesados'])} más pesados suman {100 * r['fraccion_mas_pesados']:.1f} %: "
                  + ", ".join(f"{n} {v:g} s" for n, v in r["mas_pesados"]))
    lineas.append(f"reparto LPT en {r['grupos']} grupos: el más lento carga {r['mas_lento_sobre_la_media']:.3f} × la media (cargas {r['cargas_s']})")
    return "\n".join(lineas)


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
    ap.add_argument("--actualizar", action="store_true", help="funde lo medido en el fichero vigente (conserva lo que el log no trae)")
    ap.add_argument("--tests", type=Path, default=ROOT / "pruebas/tests", help="carpeta de los test_*.py (con --actualizar descarta los inexistentes)")
    ap.add_argument("--piso", type=float, default=PISO, help="peso mínimo en segundos de cualquier clave")
    ap.add_argument("--grupos", type=int, default=GRUPOS, help="grupos LPT con los que se informa del reparto")
    a = ap.parse_args(argv)
    textos = logs_del_run(a.repo, a.run) if a.run else [p.read_text(encoding="utf-8") for p in a.logs]
    partes = [tiempos_de_log(t) for t in textos]
    if not all(partes):
        raise SystemExit("algún log no tiene el paso de tests («Grupo K/N:» … «Ran N tests»): no se escribe nada")
    fuente = (f"run {a.run} (P90 Automático, {len(textos)} jobs suite)" if a.run else "logs locales") + \
        ": segundos por módulo de la suite unittest, medidos con las marcas de tiempo del log (motor/herramientas/tiempos_ci.py)"
    medidos = sumar(partes)
    resumen = None
    if a.actualizar:
        previo = json.loads(a.salida.read_text(encoding="utf-8"))["modulos"] if a.salida.exists() else {}
        modulos, resumen = actualizar(previo, medidos, {p.stem for p in a.tests.glob("test_*.py")}, a.piso)
        fuente += f"; actualizado con --actualizar: los módulos que el log no trae conservan su peso previo y ninguna clave baja de {a.piso:g} s"
    else:
        modulos = con_piso(medidos, a.piso)
    a.salida.write_text(json.dumps({"_fuente": fuente, "modulos": modulos}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(modulos)} módulos, {round(sum(modulos.values()))} s en total → {a.salida}")
    print(informe(modulos, resumen, a.grupos))
    return 0


if __name__ == "__main__":
    sys.exit(main())
