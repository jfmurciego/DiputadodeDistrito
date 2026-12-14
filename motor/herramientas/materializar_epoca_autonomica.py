#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Contrato M01-M06 de una comunidad autónoma en una época del histórico (piloto: Castilla y León 2019-11).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.0 · FECHA: 2026-12-14 · ESTADO: candidato
CAMBIOS: 1.1.0: acción `id` (valida autNN_hAAAA_MM para el ensayo en seco de P00). El resto, idéntico.
ANTERIOR: archivo/legacy/herramientas/materializar_epoca_autonomica_v1.0.0_20261214.py
MOTIVO: histórico de autonómicas del ciclo anterior (propietario): mismas épocas que las generales (D-125). Con el contrato por época
  (`contrato_epoca_autonomica.py`: K oficial, reparto Hamilton y estado) falta generar el contrato M01-M06 de la comunidad con el
  seccionado y la población de la época.
QUÉ HACE: `config_aut` (puro, sin geometría) deriva el contrato vigente de la comunidad (`territorios/autNN/config/autNN_2025.yaml`) al de la época:
  fuentes, años, K, reparto por provincia, puentes, acreditaciones de topología y línea base; todo lo demás, idéntico.
  `materializar` lo hace con las fuentes locales: para cada provincia resuelve la población como `contrato_historico_epoca.materializar` (asignadas,
  repartidas y rellenadas declaradas en el contrato nacional de la época), normaliza su seccionado (auditado, T-402), junta las provincias en un
  único zip y una tabla de población, y escribe `territorios/<aut>/config/<aut>_h<AAAA_MM>.yaml` (no versionado). `cadena` añade la
  admisión del contrato y M01-M06 (sin M07/M08: los votos por época son el paso siguiente).
NO HACE: votos, M07/M08, puerta ni publicar. Solo comunidades con estado LISTA en el contrato por época; las demás fallan cerradas con su estado.
Uso: python motor/herramientas/materializar_epoca_autonomica.py materializar|cadena --epoca 2019-11 --comunidad aut07 --fuentes DIR
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
sys.path.insert(0, str(ROOT / "motor"))
import contrato_epoca_autonomica as cea  # noqa: E402
import contrato_historico_epoca as ch  # noqa: E402
from herramientas.rutas_logicas import raiz_motor  # noqa: E402

ErrorContrato = ch.ErrorContrato


def run_name(com: str, epoca: str) -> str:
    return ch.run_name(com, epoca)


def config_aut(base: dict, nac: dict, aut: dict, com: str, epoca: str, huellas: dict, secc_rel: str, pob_rel: str,
               contrato_sha: str, secciones: int, poblacion_total: int, puentes: list, topologia: list,
               geometria: dict | None = None) -> dict:
    """Contrato M01-M06 de la época desde el vigente de la comunidad: cambian fuentes, años, K, reparto y rutas; nada más."""
    if aut["estado"] != "LISTA":
        raise ErrorContrato(f"COMUNIDAD_NO_LISTA {com} {epoca}: {aut['estado']} ({aut.get('motivo', '')})")
    k, cuota = int(aut["K"]), dict(aut["cuota"])
    if sum(cuota.values()) != k:
        raise ErrorContrato(f"CUOTA_NO_CONSERVA_K {com} {epoca}")
    rn = run_name(com, epoca)
    anio_p, anio_s = nac["poblacion"]["anio_referencia"], nac["seccionado"]["anio"]
    pop_viejo = f"POP_{base['meta']['source_population_year']}"
    cfg = copy.deepcopy(base)
    cfg.pop("resolved_source_contract", None)
    cfg["modulos"] = ch._reemplazar(cfg["modulos"], f"{base['meta']['run_name']}_", f"{rn}_")
    cfg["modulos"] = ch._reemplazar(cfg["modulos"], pop_viejo, f"POP_{anio_p}")
    m = cfg["meta"]
    m.update({"run_name": rn, "year": int(epoca[:4]), "source_population_year": anio_p, "source_section_year": anio_s,
              "status": "generation_ready",
              "historico_epoca": {"eleccion": epoca, "election_date": nac["fecha"], "eleccion_autonomica": aut["eleccion_autonomica"],
                                  "contrato": cea.SALIDA_DIR.relative_to(ROOT / "motor").as_posix() + f"/contrato_{epoca.replace('-', '_')}.json",
                                  "contrato_sha256": contrato_sha, "contrato_base_sha256": aut["contrato_base"]["sha256"],
                                  "decision": "D-125 + K oficial por legislatura",
                                  **({"geometria": geometria} if geometria else {})}})
    cfg["io"]["input"]["seccionado"].update({"path": secc_rel, "container": "zip", "materialized_format": "shapefile",
                                             "archive_member": "", "layer": "", "section_key_col": "CUSEC"})
    cfg["io"]["input"]["population_cip"] = {
        "paths": [pob_rel], "sep": ",", "section_key_col": "Secciones", "pop_col": "Total",
        "filters": {"year_col": "Periodo", "year_value": anio_p}, "container": "file", "materialized_format": "csv",
        "archive_member": "", "encoding": "utf-8"}
    tc = cfg["territory_contract"]
    tc.update({"k_districts": k, "k_source": "norma", "k_reference_source": aut["k_fuente"]["fichero"],
               "k_reference_scope": "escanos_oficiales_legislatura",
               "k_rationale": f"D-125 + opción A: K = escaños oficiales de la legislatura {aut['eleccion_autonomica']} de {com} "
                              f"({aut['k_fuente']['fichero']}, sha256 {aut['k_fuente']['sha256'][:12]}); reparto Hamilton con la población de {anio_p}."})
    cfg["modulos"]["modulo_04_generar_semillas"]["k_districts"] = k
    cfg["modulos"]["modulo_06_consolidar_distritos"]["expected_districts"] = k
    cfg["modulos"]["modulo_02_construir_adyacencias"]["topology_bridges"] = copy.deepcopy(puentes)
    v = cfg["validation"]
    if v.get("topology_accreditation"):
        raise ErrorContrato(f"TOPOLOGIA_ACREDITADA_CON_OTRA_FUENTE {com}: re-acreditar para el seccionado {anio_s}")
    v["expected_districts"] = k
    v["province_districts"] = cuota
    for viejo in [x for x in v if x.startswith("expected_population_total_")]:
        del v[viejo]
    v[f"expected_population_total_{anio_p}"] = poblacion_total
    v["expected_sections_geometry"] = secciones
    v["expected_topology_bridges"] = len(puentes)
    paquete = hashlib.sha256(json.dumps(huellas, sort_keys=True).encode()).hexdigest()
    v["source_baseline"] = {"schema": "ddd.source-baseline/1.0", "edition": epoca, "population_year": anio_p, "section_year": anio_s,
                            "population_total": poblacion_total, "target_section_count": secciones, "package_sha256": paquete,
                            "compatibility_report_sha256": None, "compatibility_identity_sha256": paquete}
    if topologia:
        from ddd_core.topology_preflight import TOPOLOGY_ACCREDITATION_SCHEMA, topology_source_binding
        v["topology_accreditation"] = {"schema": TOPOLOGY_ACCREDITATION_SCHEMA, "source_binding": topology_source_binding(cfg),
                                       "administrative_components": copy.deepcopy(topologia)}
    cfg["generation_state"] = {
        "source_prepared": True, "generation_enabled": True, "package_sha256": paquete, "compatibility_identity_sha256": paquete,
        "source_inputs": [{"path": secc_rel, "sha256": huellas["seccionado"], "role": "target_sectioning"},
                          {"path": pob_rel, "sha256": huellas["poblacion"], "role": "population"}]}
    return cfg


def _base_de_provincia(base: dict, cpro: str) -> dict:
    """Copia del contrato con solo los puentes de la provincia (los de otras provincias no existen en su geo)."""
    b = copy.deepcopy(base)
    m2 = b["modulos"]["modulo_02_construir_adyacencias"]
    m2["topology_bridges"] = [p for p in (m2.get("topology_bridges") or []) if str(p.get("admin_scope", "")).split(":")[-1] == cpro
                              or str(p["u"]).zfill(10)[:2] == cpro]
    return b


def _poblacion_provincia(nac: dict, cpro: str, tabla: dict, geo: set[str]) -> dict:
    """Como `contrato_historico_epoca.materializar`: asignadas, excluidas, repartidas y rellenadas declaradas en el contrato nacional."""
    p = nac["provincias"][cpro]
    pob = {s: x for s, x in tabla.items() if s[:2] == cpro}
    sin_geo_tabla = sorted(set(pob) - geo)
    res = p["poblacion"].get("sin_seccionado_resuelto") or {}
    asig, excl = res.get("asignadas", []), res.get("excluidas", [])
    declaradas = sorted(set(p["poblacion"].get("secciones_sin_seccionado", sin_geo_tabla)) | {x["seccion"] for x in asig + excl})
    if sin_geo_tabla != declaradas:
        raise ErrorContrato(f"SIN_SECCIONADO_DISTINTO_DEL_CONTRATO {cpro}")
    pob = ch.aplicar_asignacion(pob, asig, excl)
    sp = p["poblacion"].get("sin_poblacion_resuelto") or {}
    pob = ch.aplicar_relleno(ch.aplicar_reparto(pob, sp.get("repartidas", [])), sp.get("rellenadas", []))
    sin_pob, sin_geo = sorted(geo - set(pob)), sorted(set(pob) - geo)
    if sin_pob or sin_geo:
        raise ErrorContrato(f"CASADO_POBLACION_SECCIONADO {cpro}: sin población {len(sin_pob)} {sin_pob[:5]}; población sin geometría {len(sin_geo)} {sin_geo[:5]}")
    return pob


def _juntar_seccionados(zips: list[Path], destino: Path) -> int:
    import tempfile
    import zipfile
    import geopandas as gpd
    import pandas as pd
    gs = []
    for z in zips:
        shp = next(n for n in zipfile.ZipFile(z).namelist() if n.lower().endswith(".shp"))
        gs.append(gpd.read_file(f"zip://{z}!{shp}"))
    g = gpd.GeoDataFrame(pd.concat(gs, ignore_index=True), crs=gs[0].crs)
    with tempfile.TemporaryDirectory() as t:
        g.to_file(Path(t) / "seccionado_aut.shp")
        with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in sorted(Path(t).iterdir()):
                zf.writestr(zipfile.ZipInfo(f.name, (1980, 1, 1, 0, 0, 0)), f.read_bytes(), zipfile.ZIP_DEFLATED)
    return len(g)


def materializar(epoca: str, com: str, fuentes: Path, root: Path = ROOT) -> Path:
    import csv
    import yaml
    aut_c = json.loads((cea.SALIDA_DIR / f"contrato_{epoca.replace('-', '_')}.json").read_text(encoding="utf-8"))
    aut = aut_c["comunidades"].get(com)
    if aut is None:
        raise ErrorContrato(f"COMUNIDAD_FUERA_DEL_CONTRATO {com} {epoca}")
    if aut["estado"] != "LISTA":
        raise ErrorContrato(f"COMUNIDAD_NO_LISTA {com} {epoca}: {aut['estado']} ({aut.get('motivo', '')})")
    nacp = raiz_motor(root) / ch.DIR_CONTRATOS / f"contrato_{epoca.replace('-', '_')}.json"
    if ch.sha256(nacp) != aut_c["contrato_nacional"]["sha256"]:
        raise ErrorContrato(f"CONTRATO_NACIONAL_DISTINTO {nacp}: regenera el contrato por época")
    nac = json.loads(nacp.read_text(encoding="utf-8"))
    base_path = raiz_motor(root) / aut["contrato_base"]["ruta"]
    if ch.sha256(base_path) != aut["contrato_base"]["sha256"]:
        raise ErrorContrato(f"CONTRATO_BASE_HUELLA_DISTINTA {base_path}")
    base = yaml.safe_load(base_path.read_text(encoding="utf-8"))
    secc = ch._fuente(fuentes, nac["seccionado"]["fichero"], nac["seccionado"]["sha256"])
    tabla_f = ch._fuente(fuentes, nac["poblacion"]["fichero"], nac["poblacion"]["sha256"])
    tabla = ch.leer_tabla(tabla_f, epoca)
    rn = run_name(com, epoca)
    cache = raiz_motor(root) / f"territorios/{com}/.cache/ddd/historico_epoca/{rn}"
    cache.mkdir(parents=True, exist_ok=True)
    pobs, zips, geometrias, puentes, topologia = {}, [], {}, [], []
    for cpro in aut["provincias"]:
        geo = ch._secciones_seccionado(secc, cpro)
        pobs.update(_poblacion_provincia(nac, cpro, tabla, geo))
        z, g = ch._normalizar_seccionado(secc, cpro, cache, nac["seccionado"]["sha256"])
        zips.append(z)
        geometrias[cpro] = g
        puentes += ch._puentes_de_epoca(root, nac, epoca, cpro, _base_de_provincia(base, cpro), geo, secc)
        topologia += ch._topologia_declarada(root, nac, epoca, cpro, secc)
    total_bases = len([p for p in (base["modulos"]["modulo_02_construir_adyacencias"].get("topology_bridges") or [])])
    asignados = {str(p["u"]).zfill(10)[:2] for p in base["modulos"]["modulo_02_construir_adyacencias"].get("topology_bridges") or []}
    if not asignados <= set(aut["provincias"]):
        raise ErrorContrato(f"PUENTE_DE_PROVINCIA_AJENA {com}: {sorted(asignados - set(aut['provincias']))} ({total_bases} puentes)")
    secc_local = cache / f"seccionado_normalizado_{com}.zip"
    n_secc = _juntar_seccionados(zips, secc_local)
    if n_secc != len(pobs):
        raise ErrorContrato(f"SECCIONES_DISTINTAS_DE_LA_POBLACION {com}: geometría {n_secc}, población {len(pobs)}")
    pob_local = cache / f"poblacion_{com}.csv"
    with open(pob_local, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["Periodo", "Secciones", "Total", "origen"])
        for s in sorted(pobs):
            w.writerow([nac["poblacion"]["anio_referencia"], s, pobs[s]["poblacion"], pobs[s]["origen"]])
    huellas = {"seccionado": ch.sha256(secc_local), "poblacion": ch.sha256(pob_local), "tabla": nac["poblacion"]["sha256"],
               "contrato_base": aut["contrato_base"]["sha256"], "escanos": aut["k_fuente"]["sha256"],
               "geometrias": {p: g["normalizado_sha256"] for p, g in sorted(geometrias.items())}}
    rel = lambda q: q.relative_to(raiz_motor(root) if q.is_relative_to(raiz_motor(root)) else root).as_posix()  # noqa: E731
    cfg = config_aut(base, nac, aut, com, epoca, huellas, rel(secc_local), rel(pob_local),
                     ch.sha256(cea.SALIDA_DIR / f"contrato_{epoca.replace('-', '_')}.json"), n_secc,
                     sum(x["poblacion"] for x in pobs.values()), puentes, topologia, {"provincias": geometrias})
    out = raiz_motor(root) / f"territorios/{com}/config/{rn}.yaml"
    out.write_text("# Generado por herramientas/materializar_epoca_autonomica.py; no versionado: se regenera desde el contrato por época.\n"
                   + yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return out


def cadena(epoca: str, com: str, fuentes: Path, root: Path = ROOT) -> int:
    from ddd_core.territory_contract import validate_production_contract
    params = materializar(epoca, com, fuentes, root)
    adm = validate_production_contract(params, expected_territory=com)
    if adm["status"] != "ADMITTED":
        raise ErrorContrato(f"CONTRATO_NO_ADMITIDO {params}: {adm['errors']}")
    for n in range(1, 7):
        mod = sorted((raiz_motor(root) / "modulos").glob(f"0{n}_*.py"))[0]
        r = subprocess.run([sys.executable, str(mod), "--params", str(params)], cwd=root, capture_output=True, text=True)
        if r.returncode != 0:
            sys.stderr.write(r.stdout[-3000:] + r.stderr[-3000:])
            raise ErrorContrato(f"MODULO_FALLA {mod.name} rc={r.returncode}")
        print(f"[aut-epoca] {mod.name} OK", flush=True)
    return 0


def identificar(ident: str) -> dict:
    """Id `autNN_hAAAA_MM` (campo «Territorios» de P00, ensayo en seco) → {epoca, comunidad, clave, cpro}; falla cerrado si no es LISTA.
    `cpro` es una provincia de la comunidad: `bajar_fuentes.sh` la pide solo para los votos; seccionado y población son nacionales."""
    import re
    m = re.fullmatch(r"(aut\d\d)_h(\d{4})_(\d{2})", str(ident).strip().lower())
    if not m:
        raise ErrorContrato(f"ID_AUTONOMICO_INVALIDO {ident!r}: se espera autNN_hAAAA_MM (p. ej. aut07_h2019_11)")
    com, epoca = m.group(1), f"{m.group(2)}-{m.group(3)}"
    f = cea.SALIDA_DIR / f"contrato_{m.group(2)}_{m.group(3)}.json"
    if not f.is_file():
        raise ErrorContrato(f"EPOCA_SIN_CONTRATO_AUTONOMICO {epoca}")
    aut = json.loads(f.read_text(encoding="utf-8"))["comunidades"].get(com)
    if aut is None:
        raise ErrorContrato(f"COMUNIDAD_FUERA_DEL_CONTRATO {com} {epoca}")
    if aut["estado"] != "LISTA":
        raise ErrorContrato(f"COMUNIDAD_NO_LISTA {com} {epoca}: {aut['estado']} ({aut.get('motivo', '')})")
    return {"epoca": epoca, "comunidad": com, "clave": m.group(2) + m.group(3), "cpro": sorted(aut["cuota"])[0]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("accion", choices=["materializar", "cadena", "id"])
    ap.add_argument("--id", dest="ident")
    ap.add_argument("--epoca")
    ap.add_argument("--comunidad")
    ap.add_argument("--fuentes", type=Path)
    a = ap.parse_args(argv)
    if a.accion == "id":
        try:
            print(json.dumps(identificar(a.ident or ""), ensure_ascii=False))
        except ErrorContrato as e:
            print(f"::error::{e}", file=sys.stderr)
            return 22
        return 0
    if not (a.epoca and a.comunidad and a.fuentes):
        ap.error("materializar y cadena piden --epoca, --comunidad y --fuentes")
    if a.accion == "materializar":
        print(materializar(a.epoca, a.comunidad, a.fuentes))
        return 0
    return cadena(a.epoca, a.comunidad, a.fuentes)


if __name__ == "__main__":
    sys.exit(main())
