#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Contraste con el BOE del histórico reagregado, solo con lo versionado (M-A5-12).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: H-A5-04 de la auditoría del 18-12-2026: en `datos/resultados/historico/MANIFEST.json`, 208 pares (52 provincias × 2011-11, 2015-12, 2016-06 y 2019-04) decían
  «sin fuente oficial local: AVISO» aunque los CSV del BOE de esas elecciones están versionados con su ficha y su sha256. `reagregacion_historico.py` ya los usa
  (`fuente_nazioenbehatokia.OFICIALES` 1.2.0) en cada reagregación nueva; esta herramienta pone al día el manifiesto vigente sin repetir la reagregación, que exige el espejo
  del Observatorio (R2) y los seccionados del INE.
ANTERIOR: ninguna (fichero nuevo)
QUÉ HACE: para cada par (territorio, elección) del manifiesto cuyo campo `oficial` sea el aviso, suma por sigla los votos por partido de los distritos reagregados
  (`datos/resultados/historico/<elección>/<territorio>_partidos.csv`) y los contrasta con el CSV del BOE de la provincia con la misma regla y la misma tolerancia que
  `reagregacion_historico.cuadre` (`fuente_nazioenbehatokia.contrastar_provincia`): sin superar nunca a la oficial (el espejo no incluye el voto CERA) y con defecto aceptado
  hasta la tolerancia del manifiesto. El bloque lleva `base: "distritos"`: la base es lo reagregado a distritos y no el total del espejo, que no está en git; la diferencia es
  `votos_perdidos` del propio par (0 en casi todos) y solo puede aumentar el defecto, nunca ocultar un exceso. Una reagregación nueva escribe el bloque del espejo, sin `base`.
  `comprobar` recalcula todos los bloques desde los ficheros versionados: sale con 1 si algún par conserva el aviso teniendo CSV del BOE, si el sha256 de un CSV no es el de su
  ficha, o si un bloque no coincide con lo recalculado. No usa red ni escribe nada. `escribir` reescribe solo el manifiesto (mismo formato que la reagregación).
USO: python motor/herramientas/contraste_boe_historico.py comprobar|escribir [--raiz DIR]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fuente_nazioenbehatokia as fnb  # noqa: E402

MANIFIESTO = "datos/resultados/historico/MANIFEST.json"
AVISO = "sin fuente oficial local"  # prefijo del texto que escribe reagregacion_historico.cuadre sin CSV oficial
BASE = "distritos"
EXPLICACION = "el espejo suma secciones y excluye el voto CERA"  # el mismo texto que escribe reagregacion_historico.cuadre


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def leer_oficial(raiz: Path, clave: str) -> dict[str, dict[str, int]]:
    """{provincia: {sigla BOE: votos}} del CSV de `fnb.OFICIALES[clave]`, tras comprobar su sha256 con el de su ficha (fallo cerrado)."""
    ruta = raiz / fnb.OFICIALES[clave]
    ficha = json.loads(ruta.with_suffix(".json").read_text(encoding="utf-8"))
    if sha256(ruta) != ficha["sha256_csv"]:
        raise ValueError(f"CSV_BOE_SHA256_DISTINTO {ruta.name}: no es el de su ficha ({ficha['boe']})")
    out: dict[str, dict[str, int]] = {}
    with open(ruta, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            out.setdefault(r["codigo"], {})[r["partido"]] = int(r["votos"])
    return out


def totales_distritos(ruta: Path) -> dict[str, int]:
    """{sigla: votos} sumando los distritos de `<territorio>_partidos.csv` (siglas tal cual vienen del espejo)."""
    tot: Counter = Counter()
    with open(ruta, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            tot[r["partido"]] += int(r["votos"])
    return dict(tot)


def bloque_oficial(tot: dict[str, int], oficial: dict[str, int], tolerancia: float) -> dict:
    """Mismo contenido que `reagregacion_historico.cuadre(...)["oficial"]`, más `base`."""
    c = fnb.contrastar_provincia(tot, oficial, tolerancia)
    tot_of = sum(oficial[p] for p in c["comparaciones"])
    tot_es = sum(x["secundaria"] for x in c["comparaciones"].values())
    return {"partidos_comparados": len(c["comparaciones"]), "sin_homologar": c["sin_homologar"],
            "defecto_total": round((tot_of - tot_es) / tot_of, 5) if tot_of else 0.0,
            "defecto_max_partido": max([x["defecto"] for x in c["comparaciones"].values()] or [0.0]),
            "tolerancia": tolerancia, "errores": c["errores"], "avisos": c["avisos"],
            "explicacion": EXPLICACION, "base": BASE}


def _sin_base(b: dict) -> dict:
    return {k: v for k, v in b.items() if k != "base"}


def recalcular(man: dict, raiz: Path, solo_aviso: bool) -> tuple[dict, list[str]]:
    """Devuelve (manifiesto con los bloques recalculados, problemas). `solo_aviso`: toca solo los pares que conservan el aviso."""
    problemas: list[str] = []
    nuevo = json.loads(json.dumps(man))
    tol = float(man["tolerancia_cuadre"])
    oficiales: dict[str, dict] = {}
    for t, ent in sorted(nuevo["territorios"].items()):
        for clave, cu in sorted(ent["cuadre"].items()):
            actual = cu["oficial"]
            es_aviso = isinstance(actual, str)
            if es_aviso and not actual.startswith(AVISO):
                problemas.append(f"{t} {clave}: oficial con texto desconocido {actual!r}")
                continue
            if clave not in fnb.OFICIALES:
                if not es_aviso:
                    problemas.append(f"{t} {clave}: tiene contraste y la elección no está en fnb.OFICIALES")
                continue  # sin CSV del BOE: el aviso explícito se queda
            if solo_aviso and not es_aviso:
                continue
            if clave not in oficiales:
                oficiales[clave] = leer_oficial(raiz, clave)
            of = oficiales[clave].get(ent["provincia"])
            ruta = raiz / f"datos/resultados/historico/{clave}/{t}_partidos.csv"
            if not of or not ruta.is_file():
                problemas.append(f"{t} {clave}: sin filas del BOE para la provincia {ent['provincia']} o sin {ruta.name}")
                continue
            b = bloque_oficial(totales_distritos(ruta), of, tol)
            cu["oficial"] = b
            cu["ok"] = cu["dif_max_partido"] == 0 and not b["errores"]
            if b["errores"]:
                problemas.append(f"{t} {clave}: lo reagregado supera al BOE: {'; '.join(b['errores'])}")
    return nuevo, problemas


def comprobar(raiz: Path = ROOT) -> list[str]:
    man = json.loads((raiz / MANIFIESTO).read_text(encoding="utf-8"))
    errores: list[str] = []
    for t, ent in sorted(man["territorios"].items()):
        for clave, cu in sorted(ent["cuadre"].items()):
            if isinstance(cu["oficial"], str) and clave in fnb.OFICIALES:
                errores.append(f"{t} {clave}: conserva el aviso aunque hay CSV del BOE ({fnb.OFICIALES[clave]})")
    recalculado, problemas = recalcular(man, raiz, solo_aviso=False)
    errores += problemas
    for t, ent in sorted(man["territorios"].items()):
        for clave, cu in sorted(ent["cuadre"].items()):
            a, b = cu["oficial"], recalculado["territorios"][t]["cuadre"][clave]["oficial"]
            if isinstance(a, dict) and isinstance(b, dict) and _sin_base(a) != _sin_base(b):
                errores.append(f"{t} {clave}: el bloque oficial no coincide con lo recalculado desde lo versionado")
    return errores


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("orden", choices=["comprobar", "escribir"])
    ap.add_argument("--raiz", type=Path, default=ROOT)
    a = ap.parse_args(argv)
    ruta = a.raiz / MANIFIESTO
    man = json.loads(ruta.read_text(encoding="utf-8"))
    if a.orden == "comprobar":
        errores = comprobar(a.raiz)
        for e in errores[:50]:
            print("ERROR", e)
        print("OK" if not errores else f"{len(errores)} errores")
        return 1 if errores else 0
    nuevo, problemas = recalcular(man, a.raiz, solo_aviso=True)
    for p in problemas:
        print("::error::", p, file=sys.stderr)
    ruta.write_text(json.dumps(nuevo, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    n = sum(1 for t in nuevo["territorios"].values() for c in t["cuadre"].values()
            if isinstance(c["oficial"], dict) and c["oficial"].get("base") == BASE)
    print(f"{n} pares con el contraste del BOE calculado desde lo versionado; problemas: {len(problemas)}")
    return 1 if problemas else 0


if __name__ == "__main__":
    sys.exit(main())
