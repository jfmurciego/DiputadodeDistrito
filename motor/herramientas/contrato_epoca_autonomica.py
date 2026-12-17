#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Contrato autonómico por época: para cada comunidad aplicable, K oficial, reparto por provincia, estado y fuentes de una época.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-14 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: histórico de autonómicas del ciclo anterior (propietario, 12-12 y 14-12): mismas épocas que las generales (D-125), K = escaños
  oficiales de la legislatura (opción A). Este contrato es el paso previo a materializar mapas: fija, sin tocar el motor, qué se puede
  generar de cada comunidad en cada época y con qué datos.
QUÉ HACE: por época y comunidad lee (1) el contrato nacional de la época (`historico_epoca/contrato_AAAA_MM.json`: estado, población y
  seccionado de cada provincia), (2) `epocas_autonomicas.csv` (elección que rige y granularidad), (3) `escanos_autonomicas.csv` (K y huella),
  (4) el contrato vigente de la comunidad (`territorios/autNN/config/autNN_2025.yaml`, con su sha256: política, tolerancias y reparto) y
  escribe `historico_epoca/autonomicas/contrato_AAAA_MM.json` con: estado, K, reparto Hamilton por provincia con la población de la época
  (`materializar_contrato_generacion.hamilton`), media de habitantes por distrito y su razón con el suelo, y las fuentes de voto con huella.
ESTADOS: LISTA; BLOQUEADA_PROVINCIA (alguna provincia no está LISTA en el contrato nacional de la época); BLOQUEADA_SUELO (el reparto deja una
  provincia fuera de [suelo, techo] de la política); SIN_VOTOS_POR_SECCION (no aplicable, D-113); APROXIMADA (municipal completa, D-183; falta
  su método de reparto a sección); NO_SOPORTADA (reparto distinto de Hamilton simple, p. ej. islas con particiones: Baleares, Canarias).
NO HACE: materializar YAML, bajar fuentes, ejecutar M01-M08 ni publicar.
Uso: python motor/herramientas/contrato_epoca_autonomica.py generar --epoca 2019-11 | comprobar --epoca 2019-11 | ver --epoca 2019-11 [--comunidad aut07]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
sys.path.insert(0, str(ROOT / "motor"))
EPOCA_DIR = ROOT / "motor/configuracion/historico_epoca"
SALIDA_DIR = EPOCA_DIR / "autonomicas"
CATALOGO = ROOT / "motor/configuracion/catalogo_territorios_espana_2025.yaml"
SCHEMA = "ddd.contrato-historico-epoca-aut/1.0"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _csv(p: Path) -> list[dict]:
    with p.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _catalogo() -> dict[str, dict]:
    import yaml
    d = yaml.safe_load(CATALOGO.read_text(encoding="utf-8"))
    return {t["territory_id"]: t for t in d["territories"] if str(t["territory_id"]).startswith("aut")}


def _base(com: str) -> tuple[dict, Path]:
    import yaml
    ruta = ROOT / f"motor/territorios/{com}/config/{com}_2025.yaml"
    return yaml.safe_load(ruta.read_text(encoding="utf-8")), ruta


def reparto(poblacion: dict[str, int], k: int) -> dict[str, int]:
    from materializar_contrato_generacion import hamilton
    return hamilton(poblacion, k)


def comunidad(epoca: str, com: str, nac: dict, fila_ep: dict, k_fila: dict | None, cat: dict, cod_ine: str) -> dict:
    base, ruta_base = _base(com)
    tc = base["territory_contract"]
    out = {"comunidad": com, "eleccion_autonomica": fila_ep["eleccion"], "granularidad": fila_ep["granularidad"],
           "contrato_base": {"ruta": ruta_base.relative_to(ROOT / "motor").as_posix(), "sha256": sha256(ruta_base)}}
    if fila_ep["aplicable"] == "no":
        return {**out, "estado": "SIN_VOTOS_POR_SECCION", "motivo": fila_ep["motivo"]}
    if tc.get("district_apportionment") != "hamilton" or base["validation"].get("partition_populations"):
        return {**out, "estado": "NO_SOPORTADA", "motivo": "reparto distinto de Hamilton simple por provincia (particiones insulares)"}
    if k_fila is None:
        return {**out, "estado": "NO_SOPORTADA", "motivo": "sin K oficial en escanos_autonomicas.csv"}
    k = int(k_fila["k"])
    provs = sorted(cat["province_codes"])
    malas = {p: nac["provincias"][p]["estado"] for p in provs if nac["provincias"][p]["estado"] != "LISTA"}
    out.update({"K": k, "k_fuente": {"fichero": k_fila["fichero"], "sha256": k_fila["sha256"], "procedencia": k_fila["procedencia"]},
                "provincias": provs})
    if fila_ep["aplicable"] == "aproximado":
        return {**out, "estado": "APROXIMADA", "motivo": fila_ep["motivo"]}
    if malas:
        return {**out, "estado": "BLOQUEADA_PROVINCIA", "motivo": f"provincias no LISTA en la época {epoca}: {malas}"}
    pob = {p: int(nac["provincias"][p]["poblacion"]["total"]) for p in provs}
    cuota = reparto(pob, k)
    total = sum(pob.values())
    objetivo = total / k
    suelo, techo = float(tc["population_floor_ratio"]), float(tc["population_cap_ratio"])
    razon = {p: round(pob[p] / cuota[p] / objetivo, 4) if cuota[p] else None for p in provs}
    fuera = {p: r for p, r in razon.items() if r is None or r < suelo or r > techo}
    out.update({"poblacion": pob, "poblacion_total": total, "cuota": cuota, "objetivo_por_distrito": round(objetivo, 1),
                "razon_con_objetivo": razon, "suelo": suelo, "techo": techo,
                "votos": {"calendario": fila_ep["eleccion"], "hauteskundea": k_fila["fichero"],
                          "sekzioa": [f"sekzioa/{cod_ine}-{fila_ep['eleccion'].replace('-', '')}/{p}.json" for p in provs]}})
    if fuera:
        return {**out, "estado": "BLOQUEADA_SUELO", "motivo": f"provincias fuera de [{suelo}, {techo}] del objetivo: {fuera}"}
    return {**out, "estado": "LISTA"}


def construir(epoca: str) -> dict:
    nacp = EPOCA_DIR / f"contrato_{epoca.replace('-', '_')}.json"
    nac = json.loads(nacp.read_text(encoding="utf-8"))
    cat = _catalogo()
    ep = {r["comunidad"]: r for r in _csv(EPOCA_DIR / "epocas_autonomicas.csv") if r["epoca"] == epoca}
    ks = {(r["comunidad"], r["eleccion"]): r for r in _csv(EPOCA_DIR / "escanos_autonomicas.csv")}
    cod = {r["comunidad"]: r["cod_ine"] for r in _csv(ROOT / "motor/configuracion/calendario_autonomicas.csv")}
    coms = {c: comunidad(epoca, c, nac, ep[c], ks.get((c, ep[c]["eleccion"])), cat[c], cod[c]) for c in sorted(cat) if c in ep and ep[c]["eleccion"]}
    return {"schema": SCHEMA, "version": "1.0.0", "generado_con": "herramientas/contrato_epoca_autonomica.py 1.0.0", "epoca": epoca,
            "contrato_nacional": {"ruta": nacp.relative_to(ROOT / "motor").as_posix(), "sha256": sha256(nacp)},
            "decision": "D-125 con K oficial por legislatura (propietario, 12-12)", "comunidades": coms}


def texto(c: dict) -> str:
    return json.dumps(c, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("modo", choices=["generar", "comprobar", "ver"])
    ap.add_argument("--epoca", required=True)
    ap.add_argument("--comunidad")
    a = ap.parse_args(argv[1:])
    c = construir(a.epoca)
    dest = SALIDA_DIR / f"contrato_{a.epoca.replace('-', '_')}.json"
    if a.modo == "ver":
        for k, v in c["comunidades"].items():
            if not a.comunidad or a.comunidad == k:
                print(k, v["estado"], v.get("K", ""), v.get("cuota", v.get("motivo", "")))
        return 0
    if a.modo == "generar":
        SALIDA_DIR.mkdir(parents=True, exist_ok=True)
        dest.write_text(texto(c), encoding="utf-8")
        print(f"escrito {dest.relative_to(ROOT)}")
        return 0
    ok = dest.exists() and dest.read_text(encoding="utf-8") == texto(c)
    print("OK" if ok else "DESACTUALIZADO: ejecuta generar")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
