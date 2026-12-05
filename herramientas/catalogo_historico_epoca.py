#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Filas del histórico por época en el catálogo de preparación (T-599 PR 1; diseño T-393 §3-§5, D-150/D-152).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Filas `<t>_hAAAA_MM` del catálogo de preparación, generadas de los contratos por elección
FECHA: 2026-12-05
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: D-150/D-152 (T-393): una fila por provincia y elección (52 × 5), derivada del contrato de su elección; nunca a mano.
QUÉ HACE: lee `configuracion/historico_epoca/contrato_AAAA_MM.json` y escribe en `configuracion/catalogo_preparacion.yaml` una
  fila `nacNN_hAAAA_MM` (clave de edición `AAAA-MM`) por provincia y elección. Solo es `territory_declared: true` (y
  `READY_INITIAL`) la provincia con `estado == LISTA` y sin `secciones_sin_seccionado`; el resto, `false` y `PENDING_INCORPORATION`.
  Producto, fuentes y evidencias nacen a `false`: los pone a `true` quien las produce (P10, P20, P30), nunca esta herramienta.
  Idempotente: sustituye todas las filas `_h` y deja las demás intactas (texto, no reserializa el catálogo).
USO: python herramientas/catalogo_historico_epoca.py generar|comprobar [--root .]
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

ROOT = Path(__file__).resolve().parents[1]
CATALOGO = "configuracion/catalogo_preparacion.yaml"
MAESTRO = "configuracion/catalogo_territorios_espana_2025.yaml"
DIR_CONTRATOS = "configuracion/historico_epoca"
RE_CONTRATO = re.compile(r"^contrato_(\d{4})_(\d{2})\.json$")
RE_FILA_H = re.compile(r"^nac\d\d_h\d{4}_\d{2}$")
INICIO = "- territory_id: "


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _nombres_maestro(root: Path) -> dict[str, str]:
    d = yaml.safe_load((root / MAESTRO).read_text(encoding="utf-8")) or {}
    out: dict[str, str] = {}
    for seccion in ("territories", "pilot_territories"):
        for r in d.get(seccion) or []:
            out[str(r["territory_id"])] = str(r["name"])
    return out


def _generable(p: dict) -> bool:
    """LISTA y sin secciones con población sin geometría (D-126, D-153): lo único que `materializar` acepta."""
    return p.get("estado") == "LISTA" and not (p.get("poblacion") or {}).get("secciones_sin_seccionado")


def filas(root: Path = ROOT) -> list[dict]:
    """Filas del histórico, en orden de elección y de provincia, derivadas de los contratos de `root`."""
    nombres = _nombres_maestro(root)
    out = []
    contratos = sorted(f for f in (root / DIR_CONTRATOS).iterdir() if RE_CONTRATO.match(f.name))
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
                    "production_authorization": "AUTHORIZED" if ok else "NONE",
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


def _partir(texto: str) -> tuple[str, list[str]]:
    """(cabecera, bloques) de un catálogo: cada bloque empieza en `- territory_id: ` a columna 0."""
    i = texto.find("\n" + INICIO)
    if i < 0:
        raise ValueError("catálogo sin filas")
    cab, resto = texto[: i + 1], texto[i + 1:]
    partes = resto.split("\n" + INICIO)
    bloques = [partes[0] + "\n"] + [INICIO + b + "\n" for b in partes[1:]]
    return cab, [b if b.endswith("\n") else b + "\n" for b in bloques]


def _id_de(bloque: str) -> str:
    return bloque.split("\n", 1)[0][len(INICIO):].strip()


def render(texto_catalogo: str, root: Path = ROOT) -> str:
    """El catálogo con las filas `_h` sustituidas por las derivadas de los contratos (al final, tras las demás)."""
    cab, bloques = _partir(texto_catalogo)
    resto = [b for b in bloques if not RE_FILA_H.match(_id_de(b))]
    nuevas = [_bloque(f) for f in filas(root)]
    sal = cab + "".join(resto) + "".join(nuevas)
    return sal if sal.endswith("\n") else sal + "\n"


def generar(root: Path = ROOT) -> bool:
    ruta = root / CATALOGO
    antes = ruta.read_text(encoding="utf-8")
    despues = render(antes, root)
    if despues != antes:
        ruta.write_text(despues, encoding="utf-8")
    return despues != antes


def comprobar(root: Path = ROOT) -> list[str]:
    """Diferencias entre las filas del catálogo y las que salen de los contratos (vacío = coinciden)."""
    ruta = root / CATALOGO
    antes = ruta.read_text(encoding="utf-8")
    if render(antes, root) == antes:
        return []
    actuales = {r["territory_id"]: r for r in (yaml.safe_load(antes).get("territories") or []) if RE_FILA_H.match(str(r.get("territory_id")))}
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
