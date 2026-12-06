#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regenera los votos de una autonómica vigente sobre el run M08 vigente, con las fuentes del INE bajadas de R2 por sha256 (T-747a).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-06 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: tras cada P00 que cambia el run M08 vigente de una autonómica, los votos de `datos/resultados/doble_vuelta_autonomicas/<aut>/` quedan
  sobre el mapa anterior (`VOTOS_DE_OTRO_MAPA`, T-746). Reagregar exige el seccionado INE (2025 y el de la elección) y el padrón 65034, que la nube
  no puede bajar del INE (falta el intermedio FNMT): salen de R2 con el sha256 de `orchestracion/fuentes_r2.json`, nunca del INE directo.
QUÉ HACE: por cada `aut:run` (1) baja de R2 (`fuente_r2.bajar`, sha256 verificado) el seccionado de cada año necesario, el de 2025 y el padrón;
  (2) ejecuta `reagregacion_autonomicas.py --mapa-vigente` (Observatorio, procedencia secundaria) o `reagregacion_autonomicas_oficial.py` (aut12,
  Xunta) en una carpeta temporal; (3) FALLA CERRADO si el MANIFEST de la elección no trae `cuadre.ok` verdadero o su `run_m08` no es el pedido, o si
  aparecen siglas sin homologar: no copia nada; (4) solo entonces copia `<aut>/` a `datos/resultados/doble_vuelta_autonomicas/`. No fuerza el cuadre
  (D-17/D-274), no escribe en R2 y no publica. Una comunidad con procedencia oficial distinta de aut12 (Interior, SADEI, gencat…) no tiene vía aquí.
USO: python herramientas/reagregar_votos_aut.py --items aut02:47557396352 aut07:47557396352 aut12:47557396352 --trabajo DIR
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "herramientas"))
SALIDA = "datos/resultados/doble_vuelta_autonomicas"
FUENTES = "orchestracion/fuentes_r2.json"
INDICE_OBSERVATORIO = "fuentes/observatorio_autonomicas/index.json"
CALENDARIO = "configuracion/calendario_autonomicas.csv"
OFICIALES = {"aut12": "herramientas/reagregacion_autonomicas_oficial.py"}  # vías oficiales con adaptador propio aquí
OBSERVATORIO = "herramientas/reagregacion_autonomicas.py"


class VotosError(Exception):
    pass


def _procedencia_vigente(aut: str, raiz: Path) -> str | None:
    for f in sorted((raiz / SALIDA / aut).glob("[0-9]*/MANIFEST.json")):
        return json.loads(f.read_text(encoding="utf-8")).get("procedencia")
    return None


def _años(aut: str, raiz: Path) -> list[int]:
    """Años de seccionado histórico de la elección vigente de `aut` (como los calcula reagregacion_autonomicas)."""
    import csv
    indice = json.loads((raiz / INDICE_OBSERVATORIO).read_text(encoding="utf-8"))["sekzioak"]
    with open(raiz / CALENDARIO, encoding="utf-8", newline="") as f:
        filas = [r for r in csv.DictReader(f) if r["en_alcance"] == "si" and r["comunidad"] == aut and r.get("vigente") == "si"]
    años = sorted({y for r in filas if (y := indice.get(f"{r['cod_ine']}-{r['mes'].replace('-', '')}"))})
    if not años:
        raise VotosError(f"SIN_ANIO {aut}: sin seccionado histórico declarado para su elección vigente")
    return [int(y) for y in años]


def _bajar_r2(nombre: str, destino: Path) -> int:
    import fuente_r2
    destino.parent.mkdir(parents=True, exist_ok=True)
    return fuente_r2.bajar(nombre, destino)


def _correr(cmd: list[str]) -> int:
    return subprocess.run(cmd, cwd=ROOT).returncode


def regenerar(aut: str, run: str, trabajo: Path, raiz: Path = ROOT, bajar=_bajar_r2, correr=_correr) -> dict:
    """Regenera `aut` sobre `run`; devuelve {aut, run, eleccion, procedencia} o lanza VotosError sin tocar `raiz`."""
    proc = _procedencia_vigente(aut, raiz)
    if proc == "oficial" and aut not in OFICIALES:
        raise VotosError(f"VIA_NO_SOPORTADA {aut}: procedencia oficial sin adaptador en esta herramienta")
    herramienta = OFICIALES.get(aut, OBSERVATORIO)
    tr = trabajo / aut
    for año in _años(aut, raiz):
        if bajar(f"seccionado_{año}.zip", tr / "historicos" / f"seccionado_{año}.zip") != 0:
            raise VotosError(f"FUENTE_R2 seccionado_{año}.zip: sin copia verificada en R2")
    for nombre, destino in (("seccionado_2025.zip", tr / "seccionado_2025.zip"), ("65034.csv.zip", tr / "65034.csv.zip")):
        if bajar(nombre, destino) != 0:
            raise VotosError(f"FUENTE_R2 {nombre}: sin copia verificada en R2")
    salida = tr / "salida"
    shutil.rmtree(salida, ignore_errors=True)
    salida.mkdir(parents=True)
    cmd = [sys.executable, str(raiz / herramienta), "--comunidad", aut, "--trabajo", str(tr), "--seccionado", str(tr / "seccionado_2025.zip"),
           "--padron", str(tr / "65034.csv.zip"), "--salida", str(salida)]
    if aut not in OFICIALES:
        cmd.append("--mapa-vigente")
    if correr(cmd) != 0:
        raise VotosError(f"CUADRE_NO_OK {aut}: la reagregación terminó con error o el cuadre no es válido (no se fuerza)")
    if (salida / "siglas_sin_homologar.json").exists():
        raise VotosError(f"SIGLAS_SIN_HOMOLOGAR {aut}: hay siglas sin homologar; no se copia nada")
    mans = sorted((salida / aut).glob("[0-9]*/MANIFEST.json"))
    if len(mans) != 1:
        raise VotosError(f"SIN_ELECCION_VIGENTE {aut}: {len(mans)} MANIFEST de elección en la salida (debe haber 1)")
    m = json.loads(mans[0].read_text(encoding="utf-8"))
    if str(m.get("run_m08")) != str(run):
        raise VotosError(f"RUN_NO_ES_EL_VIGENTE {aut}: la reagregación usó el run {m.get('run_m08')} y se pidió {run}")
    if m.get("cuadre", {}).get("ok") is not True:
        raise VotosError(f"CUADRE_NO_OK {aut}: cuadre.ok no es verdadero")
    destino = raiz / SALIDA / aut
    shutil.copytree(salida / aut, destino, dirs_exist_ok=True)
    return {"aut": aut, "run": str(run), "eleccion": mans[0].parent.name, "procedencia": m.get("procedencia")}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--items", nargs="+", required=True, help="aut:run, p. ej. aut02:47557396352")
    ap.add_argument("--trabajo", type=Path, required=True)
    a = ap.parse_args(argv)
    pares = []
    for it in a.items:
        aut, _, run = it.partition(":")
        if not (aut.startswith("aut") and run.isdigit()):
            ap.error(f"elemento no válido: {it!r} (aut:run)")
        pares.append((aut, run))
    fallos = 0
    for aut, run in pares:
        try:
            r = regenerar(aut, run, a.trabajo)
            print(f"VOTOS_AUT {r['aut']} run={r['run']} eleccion={r['eleccion']} procedencia={r['procedencia']} ok")
        except VotosError as e:
            fallos += 1
            print(f"::error::{e}")
    return 1 if fallos else 0


if __name__ == "__main__":
    raise SystemExit(main())
