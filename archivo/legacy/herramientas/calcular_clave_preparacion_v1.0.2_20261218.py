#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
HERRAMIENTA: Clave de preparación territorial
VERSIÓN: 1.0.2
CAMBIOS: 1.0.2 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
NOMBRE DE VERSIÓN: Caché selectiva M01-M03 — Gobernanza R015
FECHA: 2026-12-07
QUÉ HACE: calcula una huella SHA-256 solo de fuentes, configuración y código que pueden cambiar M01-M03.
POR QUÉ EXISTE: cambiar M04/M05 o parámetros electorales no debe invalidar una preparación territorial costosa e idéntica.
ESTADO: vigente — R015 de gobernanza; lógica funcional heredada sin cambios.
CAMBIOS: normaliza cabecera y predecesor legacy; no modifica algoritmo ni contrato funcional.
MOTIVO: cerrar la deuda de auditoría y hacer verificable la disciplina de versiones.
ANTERIOR: archivo/legacy/herramientas/calcular_clave_preparacion_v1.0.0.py
"""
import argparse,hashlib,json
from pathlib import Path
import sys as _sys_t754  # noqa: E402
from pathlib import Path as _Path_t754  # noqa: E402
if str(_Path_t754(__file__).resolve().parents[1]) not in _sys_t754.path:  # T-754: los paquetes viven en motor/
    _sys_t754.path.insert(0, str(_Path_t754(__file__).resolve().parents[1]))
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)
import yaml
ROOT=Path(__file__).resolve().parents[2]
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--params',required=True);a=ap.parse_args();p=(ROOT/a.params).resolve();cfg=yaml.safe_load(p.read_text(encoding='utf-8'));mods=cfg.get('modulos',{});payload={'meta':{k:cfg.get('meta',{}).get(k) for k in ('run_name','territory','year','scope')},'input':cfg.get('io',{}).get('input',{}),'m01':mods.get('modulo_01_preparar_base_territorial',{}),'m02':mods.get('modulo_02_construir_adyacencias',{}),'m03':mods.get('modulo_03_construir_grafo',{})};h=hashlib.sha256(json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode())
    for rel in ['inputs/MANIFEST.sha256','modulos/01_preparar_base_territorial.py','modulos/02_construir_adyacencias.py','modulos/03_construir_grafo.py','ddd_core/config.py']:
        q=raiz_motor(ROOT)/rel
        if q.exists():h.update(rel.encode());h.update(q.read_bytes())
    print(h.hexdigest())
if __name__=='__main__':main()
