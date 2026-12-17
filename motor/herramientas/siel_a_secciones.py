#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Lleva el snapshot oficial SIEL de Andalucía 2026 al formato común de las fuentes oficiales por sección (`secciones.csv` + `MANIFEST.json`).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-12 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: aut01 es la única autonómica vigente con fuente oficial por sección (SIEL, Junta de Andalucía) que la doble vuelta aún toma del
  Observatorio (`procedencia: secundaria`). `reagregacion_autonomicas_secciones.py` ya reagrega cualquier salida en el formato
  `ddd-oficial-autonomicas/1.0`; esta pieza solo traduce el snapshot a ese formato.
QUÉ HACE: valida el snapshot con `adaptador_siel_andalucia_2026.build` (identidad, huellas, reconciliación con BOJA y controles provinciales: si algo
  falla, para) y escribe `secciones.csv` (section_id, party, votes), con el voto CERA excluido y declarado, y un MANIFEST con el sha256 de los
  ficheros del snapshot.
NO HACE: descargar (`adquirir_siel_andalucia_2026.py`), repartir a distritos, lanzar ni publicar.
Uso: python motor/herramientas/siel_a_secciones.py --snapshot DIR --salida DIR
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _adaptador():
    spec = importlib.util.spec_from_file_location("ddd_siel_andalucia_adaptador", HERE / "adaptador_siel_andalucia_2026.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def convertir(snapshot: Path, salida: Path) -> dict:
    ad = _adaptador()
    with tempfile.TemporaryDirectory() as t:
        meta = ad.build(snapshot, Path(t))  # valida todo; ValueError si el snapshot no sirve
        normalizado = Path(t) / "data/resultados_electorales_normalizados.csv"
        with normalizado.open(encoding="utf-8", newline="") as f:
            filas = [(r["CUSEC_KEY"], r["party"], int(r["votes"])) for r in csv.DictReader(f, delimiter=";")]
    salida.mkdir(parents=True, exist_ok=True)
    votos: dict[str, int] = {}
    with (salida / "secciones.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["section_id", "party", "votes"])
        for s, p, v in filas:
            if v:
                w.writerow([s, p, v])
                votos[p] = votos.get(p, 0) + v
    src = json.loads((snapshot / "manifest.json").read_text(encoding="utf-8"))
    man = {"schema": "ddd-oficial-autonomicas/1.0", "territory_id": ad.TERRITORY_ID, "election_date": ad.ELECTION_DATE,
           "fuente": {"url": ad.SIEL_BASE, "organismo": "siel-junta-de-andalucia",
                      "huellas": {"andalucia_2026_siel_secciones.csv": src["sections_sha256"], "andalucia_2026_siel_cera_provincias.csv": src["cera_sha256"],
                                  "manifest.json": hashlib.sha256((snapshot / "manifest.json").read_bytes()).hexdigest()}},
           "secciones": len({s for s, _, _ in filas}), "votos_por_partido": dict(sorted(votos.items())), "votos_a_candidaturas": sum(votos.values()),
           "votos_exterior_excluidos": int(src["candidate_votes_cera"]),
           "control": "secciones + CERA = votos a candidaturas oficiales (BOJA) y controles provinciales de SIEL reconciliados",
           "escanos_publicados": None}
    (salida / "MANIFEST.json").write_text(json.dumps(man, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return man


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--snapshot", required=True, type=Path)
    ap.add_argument("--salida", required=True, type=Path)
    a = ap.parse_args(argv)
    m = convertir(a.snapshot, a.salida)
    print(json.dumps({k: m[k] for k in ("secciones", "votos_a_candidaturas", "votos_exterior_excluidos")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
