#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Productor del snapshot de EleccionesDB que lee el P12 desde R2 (T-737, regresión de T-598b).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.1
CAMBIOS: 1.0.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
NOMBRE DE VERSIÓN: Regenerar el snapshot de EleccionesDB
FECHA: 2026-12-07
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: la P00 de aut18 y aut19 (run 47507292269) salió del P12 con exit 51: el snapshot `ddd-eleccionesdb-snapshot` no estaba en R2
  (`ci-productos/fijos/`) ni en Actions (caducado). El workflow que lo producía estaba retirado y nadie lo subía a R2. Esta herramienta
  es el productor: reconstruye el snapshot desde el export upstream (`construir_snapshot_eleccionesdb`) y solo lo deja listo para
  subir si su sha256 coincide con `ELECCIONESDB_SNAPSHOT_SHA256` (el pin de P10). Si no coincide NO sube nada: deja un resumen de
  diferencias y sale con 60 (decisión del Planificador, 05-12: el pin no se toca sin decisión del propietario).
QUÉ HACE:
  `elegir --artefactos F.json --registro R --pin SHA`: de la lista de artefactos de la API (`eleccionesdb-descargas` de
    hmeleiro/eleccionesdb-etl) elige el vigente: el registrado en `motor/configuracion/procedencia_eleccionesdb_legacy.json` para el pin si
    sigue vivo; si no, el más reciente no caducado. Imprime JSON y escribe `id` y `created_at` en GITHUB_OUTPUT. Sin ninguno: 61.
  `construir --source DB --created-at T --artefacto-id N --salida D --registro R --pin SHA`: construye el snapshot, escribe
    `D/comprobacion.json` y el resumen (stdout y GITHUB_STEP_SUMMARY). Con el pin: deja en `D/producto/` el .sqlite y el .json (el
    `retrieved_at` es el registrado para ese sha256 en el registro de procedencia, que es el que acredita el validador) y sale 0.
    Sin el pin: no deja producto y sale 60.
  `verificar --dir D --pin SHA`: lo que comprueba el P12 al recibir el snapshot (el .sqlite y el .json casan con el pin y `retrieved_at`
    es una fecha con zona); sirve para releer lo sembrado en R2. 0 bien; 52 huella; 54 `retrieved_at`.
CÓDIGOS: 0 bien; 52 huella distinta; 54 retrieved_at inválido; 60 sha256 distinto del pin (resumen de diferencias, nada que subir);
  61 sin artefacto upstream vigente; 63 el pin no tiene `retrieved_at` en el registro de procedencia (no se sube nada); 1 otro fallo.
Sin red ni R2: la descarga y la subida (`producto_r2.py subir --fijo`) son pasos del workflow.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "motor") not in sys.path:
    sys.path.insert(0, str(ROOT / "motor"))
from herramientas import construir_snapshot_eleccionesdb as construir_mod  # noqa: E402
from herramientas.adaptador_eleccionesdb import sha256  # noqa: E402

NOMBRE_UPSTREAM = "eleccionesdb-descargas"
NOMBRE_SQLITE = "ddd-eleccionesdb-snapshot.sqlite"
NOMBRE_JSON = "ddd-eleccionesdb-snapshot.json"
DISTINTO, SIN_ARTEFACTO, SIN_PROCEDENCIA, HUELLA, RETRIEVED = 60, 61, 63, 52, 54
_RETRIEVED = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T.*(Z|[+-][0-9]{2}:[0-9]{2})$")


def _salida(**valores: str) -> None:
    destino = os.environ.get("GITHUB_OUTPUT")
    if destino:
        with open(destino, "a", encoding="utf-8") as f:
            for k, v in valores.items():
                f.write(f"{k}={v}\n")


def _resumen(texto: str) -> None:
    print(texto)
    destino = os.environ.get("GITHUB_STEP_SUMMARY")
    if destino:
        with open(destino, "a", encoding="utf-8") as f:
            f.write(texto + "\n")


def _entrada_registro(registro: Path, pin: str) -> dict:
    datos = json.loads(Path(registro).read_text(encoding="utf-8"))
    return (datos.get("snapshots") or {}).get(pin) or {}


def elegir(artefactos: dict, entrada: dict) -> dict | None:
    """El artefacto registrado para el pin si sigue vivo; si no, el más reciente. `None` si no hay ninguno vigente."""
    vivos = [a for a in artefactos.get("artifacts") or []
             if a.get("name", NOMBRE_UPSTREAM) == NOMBRE_UPSTREAM and not a.get("expired")]
    if not vivos:
        return None
    registrado = (entrada.get("upstream_artifact") or {}).get("artifact_id")
    for a in vivos:
        if registrado is not None and a.get("id") == registrado:
            return {**a, "preferido": True}
    return {**max(vivos, key=lambda a: str(a.get("created_at") or "")), "preferido": False}


def _filas_por_eleccion(sqlite_path: Path) -> dict[str, dict[str, int]]:
    con = sqlite3.connect(sqlite_path)
    try:
        salida: dict[str, dict[str, int]] = {}
        for (eid,) in con.execute("SELECT id FROM elecciones ORDER BY id"):
            r = con.execute("SELECT COUNT(*) FROM resumen_territorial WHERE eleccion_id=?", (eid,)).fetchone()[0]
            v = con.execute("SELECT COUNT(*) FROM votos_territoriales WHERE eleccion_id=?", (eid,)).fetchone()[0]
            salida[str(eid)] = {"resumen_territorial": r, "votos_territoriales": v}
        return salida
    finally:
        con.close()


def construir(args) -> int:
    salida = Path(args.salida)
    salida.mkdir(parents=True, exist_ok=True)
    entrada = _entrada_registro(Path(args.registro), args.pin)
    trabajo = salida / "trabajo"
    trabajo.mkdir(exist_ok=True)
    sqlite_out, json_out = trabajo / NOMBRE_SQLITE, trabajo / NOMBRE_JSON
    meta = construir_mod.build(Path(args.source), sqlite_out, json_out, args.created_at)
    nuevo = sha256(sqlite_out)
    previo = entrada.get("upstream_artifact") or {}
    ok = nuevo == args.pin
    comp = {
        "pin": args.pin, "snapshot_sha256": nuevo, "coincide": ok,
        "upstream_sqlite_sha256": meta["upstream_sha256"], "upstream_sqlite_sha256_registrado": previo.get("extracted_sqlite_sha256"),
        "upstream_igual_al_registrado": meta["upstream_sha256"] == previo.get("extracted_sqlite_sha256"),
        "artefacto_id": args.artefacto_id, "artefacto_id_registrado": previo.get("artifact_id"),
        "created_at": args.created_at, "created_at_registrado": previo.get("created_at"),
        "elecciones": meta["election_ids"], "cortes": meta["territory_slices"], "tablas": meta["counts"],
        "filas_por_eleccion": _filas_por_eleccion(sqlite_out),
    }
    (salida / "comprobacion.json").write_text(json.dumps(comp, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    lineas = ["### Snapshot de EleccionesDB regenerado", "",
              f"- sha256 del snapshot: `{nuevo}` · pin: `{args.pin}` · {'COINCIDE' if ok else 'NO COINCIDE'}",
              f"- sqlite upstream: `{meta['upstream_sha256']}` · registrado: `{previo.get('extracted_sqlite_sha256')}`"
              f" · {'igual' if comp['upstream_igual_al_registrado'] else 'DISTINTO'}",
              f"- artefacto upstream: {args.artefacto_id} ({args.created_at}) · registrado: {previo.get('artifact_id')} ({previo.get('created_at')})",
              f"- elecciones: {', '.join(str(e) for e in meta['election_ids'])}"]
    if not ok:
        lineas += ["", "| elección | filas de resumen | filas de votos |", "|---|---|---|"]
        lineas += [f"| {e} | {c['resumen_territorial']} | {c['votos_territoriales']} |" for e, c in comp["filas_por_eleccion"].items()]
        lineas += ["", "| tabla | filas |", "|---|---|"] + [f"| {t} | {n} |" for t, n in meta["counts"].items()]
        lineas += ["", f"SNAPSHOT_PIN_DISTINTO: no se sube nada; el pin ({args.pin[:12]}…) no se toca sin decisión del propietario."]
        _resumen("\n".join(lineas))
        return DISTINTO
    if not str(entrada.get("retrieved_at") or "").strip():  # el validador del paquete solo acepta el retrieved_at del registro
        _resumen("\n".join(lineas + ["", "SNAPSHOT_SIN_PROCEDENCIA: el pin no tiene `retrieved_at` en el registro de procedencia; no se sube nada."]))
        return SIN_PROCEDENCIA
    producto = salida / "producto"
    producto.mkdir(exist_ok=True)
    meta["retrieved_at"] = str(entrada["retrieved_at"]).strip()  # el que acredita el registro de procedencia
    (producto / NOMBRE_SQLITE).write_bytes(sqlite_out.read_bytes())
    (producto / NOMBRE_JSON).write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _resumen("\n".join(lineas + ["", f"Listo para subir: {producto}"]))
    return 0


def _cmd_elegir(args) -> int:
    a = elegir(json.loads(Path(args.artefactos).read_text(encoding="utf-8")), _entrada_registro(Path(args.registro), args.pin))
    if a is None:
        print(f"::error::SNAPSHOT_SIN_ARTEFACTO_UPSTREAM: ningún {NOMBRE_UPSTREAM} vigente en hmeleiro/eleccionesdb-etl.", file=sys.stderr)
        return SIN_ARTEFACTO
    print(json.dumps({k: a.get(k) for k in ("id", "created_at", "size_in_bytes", "preferido")}, sort_keys=True))
    _salida(id=str(a["id"]), created_at=str(a["created_at"]))
    return 0


def verificar(args) -> int:
    d = Path(args.dir)
    sq, js = d / NOMBRE_SQLITE, d / NOMBRE_JSON
    if not (sq.is_file() and sq.stat().st_size and js.is_file() and js.stat().st_size):
        print(f"::error::SNAPSHOT_INCOMPLETO: faltan {NOMBRE_SQLITE} o {NOMBRE_JSON} en {d}", file=sys.stderr)
        return HUELLA
    meta = json.loads(js.read_text(encoding="utf-8"))
    if not (str(meta.get("snapshot_sha256")) == args.pin == sha256(sq)):
        print("::error::Huella del snapshot EleccionesDB ausente o modificada", file=sys.stderr)
        return HUELLA
    if not _RETRIEVED.match(str(meta.get("retrieved_at") or "")):
        print("::error::retrieved_at verificable ausente o inválido en snapshot EleccionesDB", file=sys.stderr)
        return RETRIEVED
    print(f"SNAPSHOT_VERIFICADO sha256={args.pin} retrieved_at={meta['retrieved_at']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    e = sub.add_parser("elegir")
    e.add_argument("--artefactos", required=True)
    e.add_argument("--registro", required=True)
    e.add_argument("--pin", required=True)
    e.set_defaults(fn=_cmd_elegir)
    c = sub.add_parser("construir")
    c.add_argument("--source", required=True)
    c.add_argument("--created-at", required=True)
    c.add_argument("--artefacto-id", required=True)
    c.add_argument("--salida", required=True)
    c.add_argument("--registro", required=True)
    c.add_argument("--pin", required=True)
    c.set_defaults(fn=construir)
    v = sub.add_parser("verificar")
    v.add_argument("--dir", required=True)
    v.add_argument("--pin", required=True)
    v.set_defaults(fn=verificar)
    args = ap.parse_args(argv)
    try:
        return args.fn(args)
    except (ValueError, OSError, sqlite3.Error) as exc:
        print(f"::error::SNAPSHOT_FALLO: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
