#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: informe de normalidad de un run del motor (T-778)
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Informe de normalidad
FECHA: 2026-12-11
ESTADO: candidato (solo lectura; no lanza el motor ni escribe en R2 ni en main)
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: T-778: el propietario definió el informe (11-12): la desviación de población queda entre el suelo y el techo,
  el resultado sale igual al repetirlo, y los escaños y los votos perdidos están en rango frente a la línea base publicada.
ANTERIOR: ninguna (fichero nuevo)
USO: python motor/herramientas/informe_normalidad.py --candidato DIR --base DIR [--repeticion DIR]
       [--tol-escanos N] [--tol-perdidos R] --salida DIR
QUÉ HACE: cada DIR contiene tres ficheros con los nombres de las salidas de P26 y P31-P32:
  `resumen_distritos.csv` (P26: district_id, district_pop, population_floor, population_cap; opcional population_cap_exempt),
  `resumen_electoral.csv` (P31: district_id, winner_party) e `informe_p31.json` (unassigned_votes, total_votes opcional).
  Cuatro comprobaciones, cada una OK / FALLA / NO_APLICA:
  1. POBLACION  todo distrito entre su suelo y su techo (techo infinito si population_cap_exempt es verdadero).
  2. DETERMINISMO  con --repeticion: los tres ficheros del candidato y de la repetición tienen el mismo sha256.
  3. ESCANOS  por partido, |escaños del candidato − escaños de la base| ≤ --tol-escanos (por defecto 2); los escaños son
     los distritos que gana cada partido.
  4. VOTOS_PERDIDOS  unassigned_votes del candidato ≤ el de la base + --tol-perdidos × total de votos (por defecto 0,001).
  Los umbrales de 3 y 4 son parámetros del informe, no criterios del motor: no deciden qué es un mapa válido. Sale con 0
  si no hay ninguna FALLA (NO_APLICA no falla) y con 1 si hay alguna. Escribe `INFORME_NORMALIDAD.json` y `.md`.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
from pathlib import Path

FICHEROS = ("resumen_distritos.csv", "resumen_electoral.csv", "informe_p31.json")
VERDADERO = {"true", "1", "si", "sí", "yes"}


def _leer_csv(ruta: Path) -> list[dict]:
    with open(ruta, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _sha256(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def comprobar_poblacion(filas: list[dict]) -> dict:
    """Todo distrito entre suelo y techo; un techo exento no cuenta."""
    if not filas:
        return {"estado": "FALLA", "detalle": "sin distritos"}
    fuera = []
    for f in filas:
        pob = float(f["district_pop"])
        suelo = float(f["population_floor"])
        exento = str(f.get("population_cap_exempt", "")).strip().lower() in VERDADERO
        techo = math.inf if exento else float(f["population_cap"])
        if pob < suelo or pob > techo:
            fuera.append({"distrito": f["district_id"], "poblacion": pob, "suelo": suelo,
                          "techo": None if exento else techo})
    return {"estado": "FALLA" if fuera else "OK", "distritos": len(filas), "fuera": fuera}


def comprobar_determinismo(candidato: Path, repeticion: Path | None) -> dict:
    if repeticion is None:
        return {"estado": "NO_APLICA", "detalle": "sin --repeticion"}
    distintos = [n for n in FICHEROS if _sha256(candidato / n) != _sha256(repeticion / n)]
    return {"estado": "FALLA" if distintos else "OK", "distintos": distintos}


def escanos(filas: list[dict]) -> dict[str, int]:
    cuenta: dict[str, int] = {}
    for f in filas:
        cuenta[f["winner_party"]] = cuenta.get(f["winner_party"], 0) + 1
    return cuenta


def comprobar_escanos(cand: list[dict], base: list[dict], tol: int) -> dict:
    c, b = escanos(cand), escanos(base)
    fuera = {}
    for partido in sorted(set(c) | set(b)):
        dif = c.get(partido, 0) - b.get(partido, 0)
        if abs(dif) > tol:
            fuera[partido] = {"candidato": c.get(partido, 0), "base": b.get(partido, 0), "diferencia": dif}
    return {"estado": "FALLA" if fuera else "OK", "tolerancia": tol, "fuera": fuera,
            "candidato": c, "base": b}


def comprobar_votos_perdidos(cand: dict, base: dict, tol: float) -> dict:
    perdidos_c = float(cand["unassigned_votes"])
    perdidos_b = float(base["unassigned_votes"])
    total = float(cand.get("total_votes") or base.get("total_votes") or 0)
    if total <= 0 and tol > 0:
        return {"estado": "FALLA", "detalle": "sin total_votes para aplicar la tolerancia relativa"}
    limite = perdidos_b + tol * total
    return {"estado": "OK" if perdidos_c <= limite else "FALLA", "candidato": perdidos_c,
            "base": perdidos_b, "limite": limite, "tolerancia_relativa": tol}


def informe(candidato: Path, base: Path, repeticion: Path | None, tol_escanos: int, tol_perdidos: float) -> dict:
    for d in (candidato, base) + ((repeticion,) if repeticion else ()):
        faltan = [n for n in FICHEROS if not (d / n).is_file()]
        if faltan:
            raise SystemExit(f"INFORME_NORMALIDAD_ENTRADA_INCOMPLETA: {d} sin {faltan}")
    comprobaciones = {
        "POBLACION": comprobar_poblacion(_leer_csv(candidato / "resumen_distritos.csv")),
        "DETERMINISMO": comprobar_determinismo(candidato, repeticion),
        "ESCANOS": comprobar_escanos(_leer_csv(candidato / "resumen_electoral.csv"),
                                     _leer_csv(base / "resumen_electoral.csv"), tol_escanos),
        "VOTOS_PERDIDOS": comprobar_votos_perdidos(
            json.loads((candidato / "informe_p31.json").read_text(encoding="utf-8")),
            json.loads((base / "informe_p31.json").read_text(encoding="utf-8")), tol_perdidos),
    }
    return {"normal": all(c["estado"] != "FALLA" for c in comprobaciones.values()),
            "comprobaciones": comprobaciones}


def a_markdown(inf: dict) -> str:
    lineas = ["# Informe de normalidad", "", f"Resultado: **{'NORMAL' if inf['normal'] else 'NO NORMAL'}**", "",
              "| Comprobación | Estado |", "|---|---|"]
    lineas += [f"| {k} | {v['estado']} |" for k, v in inf["comprobaciones"].items()]
    for k, v in inf["comprobaciones"].items():
        if v["estado"] == "FALLA":
            lineas += ["", f"## {k}", "", "```json", json.dumps(v, ensure_ascii=False, indent=1), "```"]
    return "\n".join(lineas) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("QUÉ HACE")[0])
    ap.add_argument("--candidato", type=Path, required=True)
    ap.add_argument("--base", type=Path, required=True)
    ap.add_argument("--repeticion", type=Path)
    ap.add_argument("--tol-escanos", type=int, default=2)
    ap.add_argument("--tol-perdidos", type=float, default=0.001)
    ap.add_argument("--salida", type=Path, required=True)
    a = ap.parse_args(argv)
    inf = informe(a.candidato, a.base, a.repeticion, a.tol_escanos, a.tol_perdidos)
    a.salida.mkdir(parents=True, exist_ok=True)
    (a.salida / "INFORME_NORMALIDAD.json").write_text(json.dumps(inf, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                                                      encoding="utf-8")
    (a.salida / "INFORME_NORMALIDAD.md").write_text(a_markdown(inf), encoding="utf-8")
    print(f"INFORME_NORMALIDAD {'NORMAL' if inf['normal'] else 'NO_NORMAL'}")
    return 0 if inf["normal"] else 1


if __name__ == "__main__":
    sys.exit(main())
