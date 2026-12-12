#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Copia en R2 cada paquete P10 citado a su ruta por edición (D-198), sin bajarlo y sin borrar nada.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Copias P10 por edición
FECHA: 2026-12-11
ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: la poda de los 142 paquetes P10 de `arc-e/paquetes-p10/` (11,11 GB) exige antes `fuentes/por-territorio/<ámbito>/<territorio>/<edición>/paquete.zip`
  de cada paquete citado (120), con su `manifiesto.json` (huella = package_sha256; sha256 del zip = metadato de R2), y hoy hay 0. Los `ddd-source-package`
  de Actions caducan a los 30 días: archivar de nuevo con P71 no vale para los viejos; el objeto de `arc-e/` ya se validó al archivarse (la clave lleva el
  package_sha256 del contrato), así que la copia es del propio objeto de R2.
QUÉ HACE: `lista` escribe el CSV (territorio, edición, package_sha256, clave_origen, clave_destino) desde `podar_r2.paquetes_citados` (catálogo y contratos).
  `copiar` lee ese CSV (sha256 fijado con `--sha-lista`; sin él solo simula) y por fila: head del origen (debe existir y llevar sha256); si el destino existe con
  otro sha256 → EDICION_CAMBIADA (nunca se pisa); si no existe, copy-object en el servidor (metadatos COPY) y comprueba el sha256 del destino; escribe el
  `manifiesto.json` de la carpeta solo si no existe (put «solo si no existe»; si existe, comprueba huella y sha256). No borra, no baja el zip, no toca `arc-e/`.
  Sigue con las demás filas ante un fallo y sale 1 si alguna falló; es idempotente (una fila ya copiada es YA_COPIADA). Simulación por defecto.
USO: python motor/herramientas/copiar_p10_por_edicion.py lista --salida <csv>
     python motor/herramientas/copiar_p10_por_edicion.py copiar --lista <csv> [--sha-lista <sha256>] [--informe <json>]   (R2_BUCKET, R2_ACCOUNT_ID, AWS_*)
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Callable, Optional

ROOT = Path(__file__).resolve().parents[2]
for _p in (ROOT / "motor", ROOT / "motor" / "herramientas"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
from herramientas import podar_r2, rutas_r2  # noqa: E402

CAB = ["territorio", "edicion", "package_sha256", "clave_origen", "clave_destino"]


def construir_lista(root: Path = ROOT) -> list[dict]:
    filas = []
    for c in podar_r2.paquetes_citados(root):
        if not c.get("clave"):
            raise ValueError(f"SIN_RUTA_POR_EDICION: {c['territorio']} {c['edicion']}")
        filas.append({"territorio": c["territorio"], "edicion": c["edicion"], "package_sha256": c["package_sha256"],
                      "clave_origen": f"arc-e/paquetes-p10/{c['package_sha256']}.zip", "clave_destino": c["clave"]})
    if len({f["clave_destino"] for f in filas}) != len(filas):
        raise ValueError("LISTA_INVALIDA: destinos duplicados")
    return sorted(filas, key=lambda f: f["clave_destino"])


def escribir_lista(ruta: Path, filas: list[dict]) -> str:
    with ruta.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, CAB, lineterminator="\n")
        w.writeheader()
        w.writerows(filas)
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def leer_lista(ruta: Path, sha_esperado: str) -> list[dict]:
    real = hashlib.sha256(ruta.read_bytes()).hexdigest()
    if real != sha_esperado.strip().lower():
        raise ValueError(f"LISTA_NO_APROBADA: sha256 de la lista {real} != fijado {sha_esperado}")
    return leer_lista_sin_fijar(ruta)


def leer_lista_sin_fijar(ruta: Path) -> list[dict]:
    with ruta.open(encoding="utf-8", newline="") as fh:
        filas = list(csv.DictReader(fh))
    for f in filas:
        if not f["clave_origen"].startswith("arc-e/paquetes-p10/") or not f["clave_destino"].startswith(("fuentes/por-territorio/", "interno/competicion/")):
            raise ValueError(f"LISTA_INVALIDA: {f['clave_origen']} -> {f['clave_destino']}")
        if f["clave_origen"] != f"arc-e/paquetes-p10/{f['package_sha256']}.zip" or rutas_r2.validar(f["clave_destino"]):
            raise ValueError(f"LISTA_INVALIDA: {f['clave_destino']}")
    if len({f["clave_destino"] for f in filas}) != len(filas):
        raise ValueError("LISTA_INVALIDA: destinos duplicados")
    return filas


class Cliente:
    """Lo que necesita `copiar`: cab(k) → {sha256, bytes} o None; copiar(origen, destino); leer_json(k); subir_nuevo(k, contenido)."""

    def __init__(self, cab: Callable, copiar: Callable, leer_json: Callable, subir_nuevo: Callable):
        self.cab, self.copiar, self.leer_json, self.subir_nuevo = cab, copiar, leer_json, subir_nuevo


def copiar(filas: list[dict], r2: Cliente, *, simular: bool = True, run: Optional[str] = None) -> dict:
    informe = {"simular": simular, "filas": len(filas), "resultados": [], "fallos": 0}
    for f in filas:
        o, d, h = f["clave_origen"], f["clave_destino"], f["package_sha256"]
        res = {"destino": d, "estado": ""}
        try:
            org = r2.cab(o)
            if org is None:
                res["estado"] = "FALTA_ORIGEN"
            elif not org.get("sha256"):
                res["estado"] = "ORIGEN_SIN_SHA256"
            else:
                sha, tam = org["sha256"], org.get("bytes")
                dst = r2.cab(d)
                if dst is not None and dst.get("sha256") != sha:
                    res["estado"] = "EDICION_CAMBIADA"
                elif simular:
                    res["estado"] = "YA_COPIADA" if dst is not None else "COPIARIA"
                else:
                    if dst is None:
                        r2.copiar(o, d)
                        dst = r2.cab(d)
                        if dst is None or dst.get("sha256") != sha or (tam is not None and dst.get("bytes") != tam):
                            res["estado"] = "COPIA_DISTINTA"
                    if not res["estado"]:
                        km = rutas_r2.ruta_manifiesto(d)
                        man = r2.leer_json(km)
                        if man is None:
                            man = rutas_r2.manifiesto({"paquete.zip": {"sha256": sha, "bytes": tam}}, run=run, huella=h,
                                                      fecha=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                                      extra={"carpeta": d.rsplit("/", 1)[0], "territorio": f["territorio"], "origen": o})
                            r2.subir_nuevo(km, json.dumps(man, indent=2, ensure_ascii=False, sort_keys=True) + "\n")
                            res["estado"] = "COPIADA"
                        elif man.get("huella") != h or ((man.get("ficheros") or {}).get("paquete.zip") or {}).get("sha256") != sha:
                            res["estado"] = "MANIFIESTO_DISTINTO"
                        else:
                            res["estado"] = "YA_COPIADA"
        except Exception as exc:  # noqa: BLE001 - una fila rota no detiene las demás; consta y la salida es 1
            res["estado"] = f"ERROR {type(exc).__name__}: {exc}"
        if res["estado"] not in ("COPIADA", "YA_COPIADA", "COPIARIA"):
            informe["fallos"] += 1
        informe["resultados"].append(res)
    return informe


def cliente_r2(bucket: str, cuenta: str) -> Cliente:
    from herramientas import aws_r2
    from herramientas.archivar_artefactos_r2 import r2_cabecera, r2_cliente
    ep = f"https://{cuenta}.r2.cloudflarestorage.com"
    cab = r2_cabecera(bucket, cuenta)
    _, subir = r2_cliente(bucket, cuenta)

    def copiar_obj(o: str, d: str) -> None:
        aws_r2.ejecutar(["s3api", "copy-object", "--bucket", bucket, "--key", d, "--copy-source", f"{bucket}/{o}",
                         "--metadata-directive", "COPY", "--output", "json"], ep, check=True, capture_output=True, text=True)

    def leer_json(k: str) -> Optional[dict]:
        if cab(k) is None:
            return None
        with tempfile.TemporaryDirectory() as td:
            z = Path(td) / "m.json"
            aws_r2.ejecutar(["s3", "cp", f"s3://{bucket}/{k}", str(z), "--only-show-errors"], ep, check=True)
            return json.loads(z.read_text(encoding="utf-8"))

    def subir_nuevo(k: str, contenido: str) -> None:
        with tempfile.TemporaryDirectory() as td:
            z = Path(td) / "m.json"
            z.write_text(contenido, encoding="utf-8")
            subir(k, z, hashlib.sha256(z.read_bytes()).hexdigest(), condicion="*")

    return Cliente(cab, copiar_obj, leer_json, subir_nuevo)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("lista")
    a.add_argument("--salida", required=True)
    c = sub.add_parser("copiar")
    c.add_argument("--lista", required=True)
    c.add_argument("--sha-lista", default="", help="sha256 fijado de la lista; sin él solo se simula")
    c.add_argument("--informe", default="")
    c.add_argument("--run", default=os.environ.get("GITHUB_RUN_ID"))
    args = ap.parse_args(argv)
    if args.cmd == "lista":
        filas = construir_lista()
        print(f"{len(filas)} copias; sha256 de la lista: {escribir_lista(Path(args.salida), filas)}")
        return 0
    bucket, cuenta = os.environ.get("R2_BUCKET", ""), os.environ.get("R2_ACCOUNT_ID", "")
    if not bucket or not cuenta:
        print("::error::COPIAS_P10_SIN_CREDENCIALES (R2_BUCKET/R2_ACCOUNT_ID)")
        return 2
    real = bool(args.sha_lista)
    filas = leer_lista(Path(args.lista), args.sha_lista) if real else leer_lista_sin_fijar(Path(args.lista))
    inf = copiar(filas, cliente_r2(bucket, cuenta), simular=not real, run=args.run)
    if args.informe:
        Path(args.informe).write_text(json.dumps(inf, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    cuenta_est: dict[str, int] = {}
    for r in inf["resultados"]:
        cuenta_est[r["estado"].split(":")[0]] = cuenta_est.get(r["estado"].split(":")[0], 0) + 1
    print(json.dumps({"simular": inf["simular"], "filas": inf["filas"], "fallos": inf["fallos"], "estados": cuenta_est}, ensure_ascii=False))
    for r in inf["resultados"]:
        if r["estado"] not in ("COPIADA", "YA_COPIADA", "COPIARIA"):
            print(f"::error::{r['estado']} {r['destino']}")
    return 1 if inf["fallos"] else 0


if __name__ == "__main__":
    sys.exit(main())
