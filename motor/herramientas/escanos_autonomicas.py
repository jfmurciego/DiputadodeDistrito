#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Escaños (K) de cada elección autonómica de las épocas del histórico, desde los ficheros fijados del Observatorio.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.2 · FECHA: 2026-12-14 · ESTADO: candidato
CAMBIOS: 1.0.2: `huellas_fijadas` completa los MANIFEST con las filas de `escanos_autonomicas.csv` (huella_fijada=si): Asturias (aut03) no tiene MANIFEST de paso B y su huella, medida en el run 49258285272, se fija en la propia tabla.
CAMBIOS: 1.0.1: run 49252737630: aut03, aut04 y aut05 fallaban (total 45, 59, 60/70 != suma por provincia 5, 1, 10/20) porque `escanos_de` sobrescribía la entrada de `barrutiak` cuando una provincia tiene varias circunscripciones (Asturias 3, Baleares 4 islas, Canarias 7 islas). Ahora suma por (circunscripción, provincia) y acumula las repetidas; el detalle de una provincia con varias circunscripciones sale como `07/Mallorca`.
ANTERIOR: archivo/legacy/herramientas/escanos_autonomicas_v1.0.1_20261214.py
ANTERIOR (1.0.1): archivo/legacy/herramientas/escanos_autonomicas_v1.0.0_20261214.py
MOTIVO: tema «histórico de autonómicas del ciclo anterior», opción A del propietario (12-12): K = escaños oficiales de cada
  legislatura. El repositorio solo tiene votos; los escaños están en `hauteskundea/<cod>-<AAAAMM>.json` del Observatorio
  (fuente secundaria, D-259), campos `eserlekuak` (total) y `barrutiak` (por provincia).
QUÉ HACE: `plan` lista las elecciones de `epocas_autonomicas.csv` aplicables (si o aproximado) con la huella que ya fijan los
  MANIFEST de `datos/resultados/historico/autonomicas/` (si no hay, se informa la huella medida para fijarla después).
  `ejecutar --salida DIR` baja cada fichero (R2 antes que el sitio, como `historico_autonomico._bajar_obs`; con huella conocida,
  otra huella falla cerrado), suma los escaños, comprueba total = suma por provincia y escribe `escanos_autonomicas.csv`
  y un resumen Markdown. Solo lectura: no escribe en el repositorio, en R2 ni en main.
NO HACE: generar mapas, cambiar K del catálogo ni publicar. K se toma de este CSV solo tras revisarlo y fijarlo por PR.
CÓDIGOS: 0 bien; 1 algún fichero no cuadra o no se pudo bajar (se informan todos antes de salir).
Uso: python motor/herramientas/escanos_autonomicas.py plan | ejecutar --salida DIR
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
sys.path.insert(0, str(ROOT / "motor"))
EPOCAS = ROOT / "motor/configuracion/historico_epoca/epocas_autonomicas.csv"
CALENDARIO = ROOT / "motor/configuracion/calendario_autonomicas.csv"
MANIFESTS = ROOT / "datos/resultados/historico/autonomicas"
BASE_OBS = "https://nazioenbehatokia.eus/data/autonomikoak/"
TABLA = ROOT / "motor/configuracion/historico_epoca/escanos_autonomicas.csv"
CAMPOS = ["comunidad", "eleccion", "k", "por_provincia", "fichero", "sha256", "huella_fijada", "procedencia"]


def escanos_de(crudo: bytes) -> tuple[int, dict[str, int]]:
    """Total de escaños y escaños por provincia de un `hauteskundea`; falla si no cuadran."""
    d = json.loads(crudo.decode("utf-8"))
    total = sum(int(e[1]) for e in d["eserlekuak"])
    prov: dict[str, int] = {}
    for b in d.get("barrutiak", []):
        clave = f"{b[1]}/{b[0]}" if b[0] else str(b[1])
        prov[clave] = prov.get(clave, 0) + sum(int(e[1]) for e in b[2])
    if prov and sum(prov.values()) != total:
        raise ValueError(f"total {total} != suma por provincia {sum(prov.values())}")
    return total, prov


def huellas_fijadas() -> dict[str, str]:
    out: dict[str, str] = {}
    for m in sorted(MANIFESTS.glob("*/*/MANIFEST.json")):
        for ruta, sha in json.loads(m.read_text(encoding="utf-8")).get("fuentes", {}).get("observatorio", {}).items():
            if ruta.startswith("hauteskundea/"):
                out[ruta] = sha
    if TABLA.exists():  # lo que no tiene MANIFEST se fija en la propia tabla
        with TABLA.open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r["huella_fijada"] == "si":
                    out.setdefault(r["fichero"], r["sha256"])
    return out


def plan() -> list[dict]:
    cod = {}
    with CALENDARIO.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            cod[r["comunidad"]] = r["cod_ine"]
    fij = huellas_fijadas()
    vistos, filas = set(), []
    with EPOCAS.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["aplicable"] in ("si", "aproximado") and (r["comunidad"], r["eleccion"]) not in vistos:
                vistos.add((r["comunidad"], r["eleccion"]))
                ruta = f"hauteskundea/{cod[r['comunidad']]}-{r['eleccion'].replace('-', '')}.json"
                filas.append({"comunidad": r["comunidad"], "eleccion": r["eleccion"], "fichero": ruta, "huella_fijada": fij.get(ruta, "")})
    return sorted(filas, key=lambda x: (x["comunidad"], x["eleccion"]))


def _bajar(ruta: str, destino: Path, esperado: str) -> bytes:
    destino.parent.mkdir(parents=True, exist_ok=True)
    rc = 3
    try:
        import reagregar_votos_aut as rva
        rc = rva._bajar_obs_r2(ruta, destino)
    except ImportError:
        pass
    if rc != 0:
        destino.unlink(missing_ok=True)
        req = urllib.request.Request(BASE_OBS + ruta, headers={"User-Agent": "ddd-escanos"})
        with urllib.request.urlopen(req, timeout=120) as r:
            destino.write_bytes(r.read())
    crudo = destino.read_bytes()
    if esperado and hashlib.sha256(crudo).hexdigest() != esperado:
        raise ValueError(f"HUELLA_DISTINTA {ruta}: {hashlib.sha256(crudo).hexdigest()} != {esperado}")
    return crudo


def ejecutar(salida: Path) -> int:
    salida.mkdir(parents=True, exist_ok=True)
    filas, fallos = [], []
    for p in plan():
        try:
            crudo = _bajar(p["fichero"], salida / "fuentes" / p["fichero"], p["huella_fijada"])
            k, prov = escanos_de(crudo)
            filas.append({"comunidad": p["comunidad"], "eleccion": p["eleccion"], "k": k,
                          "por_provincia": ";".join(f"{c}={n}" for c, n in sorted(prov.items())), "fichero": p["fichero"],
                          "sha256": hashlib.sha256(crudo).hexdigest(), "huella_fijada": "si" if p["huella_fijada"] else "no",
                          "procedencia": "secundaria (Observatorio, D-259)"})
        except Exception as exc:  # noqa: BLE001 — se informan todos
            fallos.append(f"{p['comunidad']} {p['eleccion']}: {exc}")
    with (salida / "escanos_autonomicas.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, CAMPOS, lineterminator="\n")
        w.writeheader()
        w.writerows(filas)
    md = ["| Comunidad | Elección | K | Huella fijada | sha256 |", "|---|---|---|---|---|"]
    md += [f"| {f['comunidad']} | {f['eleccion']} | {f['k']} | {f['huella_fijada']} | `{f['sha256']}` |" for f in filas]
    md += [""] + [f"- FALLO {m}" for m in fallos]
    (salida / "escanos_autonomicas.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    return 1 if fallos else 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("plan")
    e = sp.add_parser("ejecutar")
    e.add_argument("--salida", required=True, type=Path)
    a = ap.parse_args(argv[1:])
    if a.cmd == "plan":
        for f in plan():
            print(f["comunidad"], f["eleccion"], f["fichero"], f["huella_fijada"][:12] or "sin huella fijada")
        return 0
    return ejecutar(a.salida)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
