#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Filas del histórico por época en el catálogo de preparación (T-599 PR 1; diseño T-393 §3-§5, D-150/D-152).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.1
CAMBIOS: 1.1.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
NOMBRE DE VERSIÓN: Filas `<t>_hAAAA_MM` del catálogo de preparación, generadas de los contratos por elección
FECHA: 2026-12-07
ESTADO: candidato
ANTERIOR: archivo/legacy/herramientas/catalogo_historico_epoca_v1.0.0_20261205.py
CAMBIOS: 1.1.0 (decisión del Planificador, 05-12): `production_authorization` de cada fila = el `meta.production_authorization` del contrato vigente de su
  provincia (el `contrato_base` del contrato por elección), nunca a mano ni según el estado: `territory_contract.py` exige que catálogo y contrato
  coincidan. El permiso real de lanzar sigue siendo la ficha D-52, no este campo. 1.0.0: fichero nuevo.
MOTIVO: D-150/D-152 (T-393): una fila por provincia y elección (52 × 5), derivada del contrato de su elección; nunca a mano.
QUÉ HACE: lee `motor/configuracion/historico_epoca/contrato_AAAA_MM.json` y escribe el fichero lateral
  `motor/configuracion/catalogo_preparacion_historico.yaml` (mismo esquema que el catálogo vivo) con una fila `nacNN_hAAAA_MM` (clave de
  edición `AAAA-MM`) por provincia y elección. Va aparte del catálogo vivo (desvío de T-393 §3, medido: con las filas dentro fallaron
  11 tests de 8 consumidores que asumen su universo de 120 filas); `catalogo_preparacion.lookup/resolve/validate` lo leen para ids `_h`. Solo es `territory_declared: true` (y
  `READY_INITIAL`) la provincia con `estado == LISTA` y sin `secciones_sin_seccionado`; el resto, `false` y `PENDING_INCORPORATION`.
  Producto, fuentes y evidencias nacen a `false`: los pone a `true` quien las produce (P10, P20, P30), nunca esta herramienta.
  Idempotente: el fichero lateral es íntegramente generado.
USO: python motor/herramientas/catalogo_historico_epoca.py generar|comprobar [--root .]
SALIDA: `comprobar` devuelve 1 si el catálogo no coincide con los contratos.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import yaml
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)

ROOT = Path(__file__).resolve().parents[2]
CATALOGO = "configuracion/catalogo_preparacion_historico.yaml"
CABECERA = "schema: ddd-preparation-catalog/1.1\ndefault_edition: '2025'\nterritories:\n"
MAESTRO = "configuracion/catalogo_territorios_espana_2025.yaml"
DIR_CONTRATOS = "configuracion/historico_epoca"
RE_CONTRATO = re.compile(r"^contrato_(\d{4})_(\d{2})\.json$")


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _nombres_maestro(root: Path) -> dict[str, str]:
    d = yaml.safe_load((raiz_motor(root) / MAESTRO).read_text(encoding="utf-8")) or {}
    out: dict[str, str] = {}
    for seccion in ("territories", "pilot_territories"):
        for r in d.get(seccion) or []:
            out[str(r["territory_id"])] = str(r["name"])
    return out


def _autorizacion(root: Path, p: dict, rel: str) -> str:
    """`meta.production_authorization` del contrato vigente de la provincia (el contrato base que declara el contrato por elección)."""
    ruta = raiz_motor(root) / str((p.get("contrato_base") or {}).get("ruta") or "")
    if not ruta.is_file():
        raise ValueError(f"{rel}: contrato base de {p['territorio']} inexistente: {ruta}")
    meta = (yaml.safe_load(ruta.read_text(encoding="utf-8")) or {}).get("meta") or {}
    return str(meta.get("production_authorization") or "NONE")


def _generable(p: dict) -> bool:
    """LISTA y sin secciones con población sin geometría (D-126, D-153): lo único que `materializar` acepta."""
    return p.get("estado") == "LISTA" and not (p.get("poblacion") or {}).get("secciones_sin_seccionado")


def filas(root: Path = ROOT) -> list[dict]:
    """Filas del histórico, en orden de elección y de provincia, derivadas de los contratos de `root`."""
    nombres = _nombres_maestro(root)
    out = []
    contratos = sorted(f for f in (raiz_motor(root) / DIR_CONTRATOS).iterdir() if RE_CONTRATO.match(f.name))
    for f in contratos:
        anio, mes = RE_CONTRATO.match(f.name).groups()
        eleccion = f"{anio}-{mes}"
        d = json.loads(f.read_text(encoding="utf-8"))
        if d.get("eleccion") != eleccion:
            raise ValueError(f"{f.name}: `eleccion` ({d.get('eleccion')!r}) no es la del nombre del fichero")
        rel = f"{DIR_CONTRATOS}/{f.name}"
        sha = _sha256(f)
        for cod in sorted(d["provincias"]):
            p = d["provincias"][cod]
            base = p["territorio"]
            if base not in nombres:
                raise ValueError(f"{rel}: {base} no está en el catálogo territorial maestro")
            tid = f"{base}_h{anio}_{mes}"
            ok = _generable(p)
            out.append({
                "territory_id": tid,
                "name": f"{nombres[base]} ({eleccion})",
                "editions": {eleccion: {
                    "territory_declared": ok,
                    "preparation_status": "READY_INITIAL" if ok else "PENDING_INCORPORATION",
                    "contract_path": f"territorios/{base}/config/{tid}.yaml",
                    "territorial_source_declaration": rel if ok else None,
                    "electoral_source_declaration": None,
                    "territorial_sources_prepared": False,
                    "territorial_contract_complete": ok,
                    "territorial_product_available": False,
                    "electoral_source_prepared": False,
                    "electoral_product_available": False,
                    "territorial_certification": "NOT_CERTIFIED",
                    "production_authorization": _autorizacion(root, p, rel),
                    "last_valid_checkpoint": None,
                    "historico_epoca": {"eleccion": eleccion, "contrato": rel, "contrato_sha256": sha,
                                        "estado": p["estado"], "K": p["K"]},
                }},
            })
    return out


def _bloque(fila: dict) -> str:
    """Texto YAML de una fila (formato del catálogo: sangría de 2, claves en orden de inserción)."""
    txt = yaml.safe_dump([fila], sort_keys=False, allow_unicode=True, default_flow_style=False, width=1000)
    return txt if txt.endswith("\n") else txt + "\n"


def render(root: Path = ROOT) -> str:
    """El fichero lateral completo, derivado de los contratos de `root`."""
    return CABECERA + "".join(_bloque(f) for f in filas(root))


def generar(root: Path = ROOT) -> bool:
    ruta = raiz_motor(root) / CATALOGO
    antes = ruta.read_text(encoding="utf-8") if ruta.is_file() else ""
    despues = render(root)
    if despues != antes:
        ruta.write_text(despues, encoding="utf-8")
    return despues != antes


def comprobar(root: Path = ROOT) -> list[str]:
    """Diferencias entre el fichero lateral y las filas que salen de los contratos (vacío = coinciden)."""
    ruta = raiz_motor(root) / CATALOGO
    if not ruta.is_file():
        return ["falta el fichero lateral del histórico"]
    antes = ruta.read_text(encoding="utf-8")
    if render(root) == antes:
        return []
    actuales = {r["territory_id"]: r for r in (yaml.safe_load(antes).get("territories") or [])}
    esperadas = {f["territory_id"]: f for f in filas(root)}
    errs = [f"falta {t}" for t in esperadas if t not in actuales] + [f"sobra {t}" for t in actuales if t not in esperadas]
    errs += [f"difiere {t}" for t in esperadas if t in actuales and actuales[t] != esperadas[t]]
    return errs or ["el orden o el formato de las filas del histórico no es el generado"]


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("cmd", choices=["generar", "comprobar"])
    ap.add_argument("--root", type=Path, default=ROOT)
    a = ap.parse_args(argv)
    if a.cmd == "generar":
        print("CAMBIADO" if generar(a.root) else "SIN CAMBIOS")
        return 0
    errs = comprobar(a.root)
    for e in errs[:20]:
        print(f"::error::{e}", file=sys.stderr)
    print("OK" if not errs else f"{len(errs)} diferencias")
    return 1 if errs else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
