#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: producto territorial sintético mínimo para probar la puerta P40 (ayudante de tests)
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Producto M06 de cuatro secciones y dos distritos
FECHA: 2026-12-18
ESTADO: vigente
CAMBIOS: fichero nuevo (auditoría 18-12, M-A4CERT-18).
MOTIVO: desde la 1.1.0 la puerta exige el digest del productor y la composición M06 dentro del artefacto; los tests que antes daban por válido
  un artefacto vacío (carpetas, `CHAIN_STATE.json` y `production_status.json`) construyen aquí un producto con mapa.
ANTERIOR: ninguna (fichero nuevo)
QUÉ HACE: `producto(raiz, ...)` escribe el estado (`cache/`, `run/`, `sources/`, `run/CHAIN_STATE.json`), la composición M06
  `run/ejecuciones/<run>/<territorio>_2025_m06_composicion_distritos.csv` (4 secciones de 100 habitantes, 2 distritos, una provincia), la
  auditoría `production_status.json` y el contrato mínimo `demo.yaml`; devuelve las rutas. Cada argumento permite mutar una pieza.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import yaml

CABECERA = ["CUSEC_KEY", "district_id", "section_pop", "CPRO", "CUMUN"]
FILAS = [
    {"CUSEC_KEY": "0100101001", "district_id": 0, "section_pop": 100, "CPRO": "01", "CUMUN": "01001"},
    {"CUSEC_KEY": "0100101002", "district_id": 0, "section_pop": 100, "CPRO": "01", "CUMUN": "01001"},
    {"CUSEC_KEY": "0100201001", "district_id": 1, "section_pop": 100, "CPRO": "01", "CUMUN": "01002"},
    {"CUSEC_KEY": "0100201002", "district_id": 1, "section_pop": 100, "CPRO": "01", "CUMUN": "01002"},
]


def contrato(year: int = 2025, sin: tuple = (), **validation) -> dict:
    """Contrato mínimo con lo que lee el verificador independiente (K=2, 400 habitantes, 4 secciones); `validation` pisa claves y `sin` las quita."""
    val = {"expected_districts": 2, "population_floor_ratio": 0.8, "population_cap_ratio": 1.75, "target_tolerance_ratio": 0.12,
           "require_graph_contiguity": True, "require_single_province_per_district": True, "require_municipality_discipline": True,
           "province_districts": {"01": 2}, "source_baseline": {"population_total": 400, "target_section_count": 4}}
    val.update(validation)
    for clave in sin:
        val.pop(clave, None)
    return {"meta": {"year": year, "territory_id": "demo"}, "validation": val}


def producto(raiz: Path, *, filas=None, composicion: bool = True, stage: int = 6, territory_id: str = "demo", cfg: dict | None = None,
             escribir_status: bool = True) -> dict:
    """Escribe un producto territorial y devuelve {'state', 'audit', 'params'}; `filas=None` usa el plan válido."""
    raiz = Path(raiz)
    state, audit = raiz / "state", raiz / "audit"
    for nombre in ("cache", "run", "sources"):
        (state / nombre).mkdir(parents=True, exist_ok=True)
    audit.mkdir(parents=True, exist_ok=True)
    (state / "run/CHAIN_STATE.json").write_text(json.dumps({"completed_stage": stage}), encoding="utf-8")
    if composicion:
        destino = state / "run/ejecuciones/123" / "demo_2025_m06_composicion_distritos.csv"
        destino.parent.mkdir(parents=True, exist_ok=True)
        with destino.open("w", encoding="utf-8", newline="") as handle:
            escritor = csv.DictWriter(handle, fieldnames=CABECERA)
            escritor.writeheader()
            escritor.writerows(FILAS if filas is None else filas)
    if escribir_status:
        (audit / "production_status.json").write_text(
            json.dumps({"territory_id": territory_id, "decision": "PASS", "scope_through_stage": "M06"}), encoding="utf-8")
    params = raiz / "demo.yaml"
    params.write_text(yaml.safe_dump(cfg if cfg is not None else contrato()), encoding="utf-8")
    return {"state": state, "audit": audit, "params": params}
