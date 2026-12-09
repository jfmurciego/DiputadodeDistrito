#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: auditoría de las tablas de equivalencia año→2023 contra las secciones con votos (T-775)
VERSIÓN: 1.0.0 · FECHA: 2026-12-08 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: 2019-11 falló en 6 provincias porque 8 secciones con votos no estaban en la tabla 2020 ni en el mapa 2023.
ANTERIOR: ninguna (fichero nuevo)
QUÉ HACE: por época y provincia lista las secciones con votos que no están ni en la tabla de su época ni en el mapa 2023
  (la tabla solo lista lo que cambia: lo ausente es identidad y debe existir en la composición nacional de motor/datos/composicion).
  Con `--verificar` exige que cada fichero del Observatorio tenga el sha256 fijado en orchestracion/fuente_nazioenbehatokia.json
  (sin él el resultado es solo indicativo). Salida: TSV (epoca, provincia, seccion, votos_candidaturas, estado).
Uso: python motor/herramientas/auditar_equivalencia_votos.py --votos DIR [--verificar] [--salida TSV]
  (DIR contiene data/<clave>/sekzioa/<cpro>.json: espejo R2 `fuentes/nazioenbehatokia/` o copia local)
"""
import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]  # motor/
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
from ddd_core.territorio_ids import fichero_por_id, ids_nuevos  # noqa: E402  (T-220: ámbito por resolutor)
ANIO = {"201111": "2012", "201512": "2015", "201606": "2016", "201904": "2019", "201911": "2020"}


def mapa_2023(raiz: Path = RAIZ) -> set:
    out = set()
    for t in ids_nuevos("NAC"):
        f = fichero_por_id(raiz / "datos/composicion", "{}.csv", t)
        with f.open(encoding="utf-8", newline="") as fh:
            out.update(r["seccion"] for r in csv.DictReader(fh))
    return out


def tabla(anio: str, raiz: Path = RAIZ) -> set:
    with (raiz / f"configuracion/equivalencia_seccionado_ine_{anio}_a_2023.csv").open(encoding="utf-8", newline="") as fh:
        return {r[0] for r in list(csv.reader(fh))[1:]}


def huecos(secciones: dict, anio: str, mapa: set, raiz: Path = RAIZ) -> list:
    """secciones = {sección: votos_candidaturas}; devuelve [(sección, votos)] fuera de tabla y de mapa 2023."""
    t = tabla(anio, raiz)
    return sorted((s, v) for s, v in secciones.items() if s not in t and s not in mapa)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--votos", required=True)
    ap.add_argument("--verificar", action="store_true")
    ap.add_argument("--salida")
    a = ap.parse_args(argv)
    base = Path(a.votos)
    fijos = json.loads((RAIZ / "orchestracion/fuente_nazioenbehatokia.json").read_text(encoding="utf-8"))["ficheros"]
    mapa = mapa_2023()
    filas = ["epoca\tprovincia\tseccion\tvotos_candidaturas\testado"]
    for clave, anio in ANIO.items():
        for f in sorted((base / "data" / clave / "sekzioa").glob("*.json")):
            rel = f"data/{clave}/sekzioa/{f.name}"
            ok = hashlib.sha256(f.read_bytes()).hexdigest() == fijos[rel]["sha256"]
            if a.verificar and not ok:
                print(f"SHA256_DISTINTO {rel}", file=sys.stderr)
                return 2
            r = json.loads(f.read_text(encoding="utf-8"))["r"]
            for s, v in huecos({k: x[2] for k, x in r.items()}, anio, mapa):
                filas.append(f"{clave}\t{f.stem[:2]}\t{s}\t{v}\t{'verificado' if ok else 'indicativo'}")
    txt = "\n".join(filas) + "\n"
    if a.salida:
        Path(a.salida).write_text(txt, encoding="utf-8")
    else:
        sys.stdout.write(txt)
    return 0


if __name__ == "__main__":
    sys.exit(main())
