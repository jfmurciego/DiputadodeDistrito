#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Clasificador de R2 BORRAR/CONSERVAR contra las citas vivas (T-760). Solo lectura: no abre R2 ni escribe en el repositorio.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Clasificador de R2 por citas vivas
FECHA: 2026-12-15
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo, T-760)
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: T-760 pide la lista de lo que R2 guarda sin cita viva antes de pedir la puerta `irreversible` (D-290). La herramienta cruza un inventario
  versionado de R2 (CSV de `listar_r2.py --inventario`, P74) con las citas vivas del repositorio y escribe BORRAR/CONSERVAR con motivo.
USO: python motor/herramientas/clasificar_r2.py --inventario inv.csv [--fecha AAAA-MM-DD] [--dias 14] [--salida lista.csv] [--ola-borrar ola3.csv]
REGLAS (la primera que aplica):
  ci-productos/**            CONSERVAR si el run (o el nombre) lo cita un fichero citante o es más joven que --dias; si no, BORRAR.
  versiones-web/<run>.<n>/   CONSERVAR las dos versiones más recientes o citadas; el resto, BORRAR.
  arc-p/m06/                 BORRAR solo con copia en Release anotada en almacen_m06_r2.json (mismo tamaño); si no, CONSERVAR (única copia).
  arc-e/paquetes-p10/<sha>   CONSERVAR (citado: por edición/contrato; no citado: BLOQUEADO por D-198 hasta tener las copias por edición en R2).
  arc-e/fuentes, fuentes/, interno/, mapas/   CONSERVAR (protegidos, D-188).
  <territorio>/<run>/ddd-*   CONSERVAR si consta en archivo_r2.json; si no, CONSERVAR con aviso (no se poda con esta herramienta; lo hace podar_r2).
  resto                      CONSERVAR (prefijo no clasificado).
CITANTES: MANIFEST*, *receipt*.json, catalogo*.yaml|json, archivo_r2.json, doi_versiones.json, INDEX.json, publicaciones_visor.json,
  productos_publicos.json, almacen_m06_r2.json, pares_fuentes/*.json; excluye archivo/ y .git. No cuentan métricas, workflows, registro ni fichas.
La orden de borrado real NO sale de aquí: va por podar_r2.py con la lista aprobada, su sha256 y las dos puertas (D-290).
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_HEX = re.compile(r"\b[0-9a-f]{64}\b")
_RUN = re.compile(r"\b\d{9,12}\b")
_WEB = re.compile(r"^versiones-web/(\d+)\.(\d+)/")
_CI = re.compile(r"^ci-productos/(?:territorial|p\d+|[a-z0-9_-]+)/(\d+)/")
_P10 = re.compile(r"^arc-e/paquetes-p10/([0-9a-f]{64})\.zip$")
VERSIONES_VIVAS = 2
PROTEGIDAS = ("arc-e/fuentes/", "fuentes/", "interno/", "mapas/")


def es_citante(nombre: str, ruta: str) -> bool:
    if nombre.startswith("MANIFEST") or nombre in ("archivo_r2.json", "doi_versiones.json", "INDEX.json", "publicaciones_visor.json",
                                                   "productos_publicos.json", "almacen_m06_r2.json"):
        return True
    if "receipt" in nombre and nombre.endswith(".json"):
        return True
    if nombre.startswith("catalogo") and nombre.endswith((".yaml", ".json")):
        return True
    return "pares_fuentes/" in ruta and nombre.endswith(".json")


def citas_vivas(root: Path = ROOT) -> tuple[set, set, set]:
    """(shas de 64 hex, ids de run, ficheros citantes) que citan los ficheros citantes."""
    shas: set = set()
    runs: set = set()
    ficheros: set = set()
    for d, dirs, files in os.walk(root):
        rel = Path(d).relative_to(root).as_posix()
        dirs[:] = [x for x in dirs if x not in (".git", "node_modules") and not (rel == "." and x == "archivo")]
        for n in files:
            ruta = (Path(d) / n).as_posix()
            if not es_citante(n, ruta):
                continue
            try:
                t = Path(d, n).read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            shas.update(_HEX.findall(t))
            runs.update(_RUN.findall(t))
            ficheros.add(Path(d, n).relative_to(root).as_posix())
    return shas, runs, ficheros


def leer_inventario(ruta: Path) -> list[dict]:
    with open(ruta, encoding="utf-8", newline="") as f:
        return [{"clave": r["clave"], "bytes": int(r["bytes"]), "mod": r["ultima_modificacion"], "etag": r["etag"]}
                for r in csv.DictReader(f) if r.get("clave") and r["clave"] != "TOTAL"]


def clasificar(inv: list[dict], shas: set, runs: set, claves_arch: set, almacen: dict, fecha: datetime, dias: int) -> list[dict]:
    """Una fila por objeto: clave, bytes, accion (BORRAR|CONSERVAR), motivo, regla."""
    vs = sorted({(int(m.group(1)), int(m.group(2))) for o in inv if (m := _WEB.match(o["clave"]))}, reverse=True)
    vivas = {f"{a}.{b}" for a, b in vs[:VERSIONES_VIVAS]}
    limite = fecha - timedelta(days=dias)
    out = []
    for o in inv:
        k, b = o["clave"], o["bytes"]
        mod = datetime.fromisoformat(o["mod"])
        if mod.tzinfo is None:
            mod = mod.replace(tzinfo=timezone.utc)
        if k.startswith(PROTEGIDAS):
            a, m, r = "CONSERVAR", "protegido (D-188): fuentes e interno no se podan", "protegida"
        elif k.startswith("ci-productos/"):
            c = _CI.match(k)
            if c and c.group(1) in runs:
                a, m, r = "CONSERVAR", f"run {c.group(1)} citado por un fichero citante vivo", "ci_citado"
            elif mod >= limite:
                a, m, r = "CONSERVAR", f"menos de {dias} días", "ci_reciente"
            else:
                a, m, r = "BORRAR", f"producto de CI de más de {dias} días sin cita viva; regenerable con la 00", "ci_sin_cita"
        elif k.startswith("versiones-web/"):
            w = _WEB.match(k)
            if w and f"{w.group(1)}.{w.group(2)}" in vivas:
                a, m, r = "CONSERVAR", "una de las dos versiones web más recientes", "web_viva"
            elif w and w.group(1) in runs:
                a, m, r = "CONSERVAR", "run citado por un fichero citante vivo", "web_citada"
            else:
                a, m, r = "BORRAR", "versión web antigua; la vigente y la anterior se conservan", "web_antigua"
        elif k.startswith("arc-p/m06/"):
            e = (almacen.get("objetos") or {}).get(k)
            if e and int(e.get("bytes", -1)) == b and e.get("sha256"):
                a, m, r = "BORRAR", f"copia en Release {e.get('release_tag')} del mismo tamaño y sha256", "m06_con_copia"
            else:
                a, m, r = "CONSERVAR", "sin copia en Release anotada: única copia", "m06_unica"
        elif k.startswith("arc-e/paquetes-p10/"):
            p = _P10.match(k)
            if p and p.group(1) in shas:
                a, m, r = "CONSERVAR", "paquete P10 citado por contrato/catálogo", "p10_citado"
            else:
                a, m, r = "CONSERVAR", "P10 sin cita viva pero BLOQUEADO: D-198 exige antes las copias por edición (hoy 0 en R2)", "p10_bloqueado"
        elif k in claves_arch:
            a, m, r = "CONSERVAR", "consta en archivo_r2.json (producto o evidencia archivada)", "archivo_manifiesto"
        elif re.match(r"^[a-z0-9_]+/\d+/ddd-", k):
            a, m, r = "CONSERVAR", "paquete de archivo fuera de archivo_r2.json: revisar, no se poda aquí", "archivo_sin_manifiesto"
        else:
            a, m, r = "CONSERVAR", "prefijo no clasificado", "no_clasificado"
        out.append({"clave": k, "bytes": b, "accion": a, "motivo": m, "regla": r, "etag": o["etag"]})
    return out


def resumen(filas: list[dict]) -> dict:
    por: dict = defaultdict(lambda: [0, 0])
    for f in filas:
        x = por[(f["accion"], f["regla"])]
        x[0] += 1
        x[1] += f["bytes"]
    return {"por_regla": {f"{a}/{r}": {"objetos": v[0], "gb": round(v[1] / 1e9, 3)} for (a, r), v in sorted(por.items())},
            "borrar_gb": round(sum(f["bytes"] for f in filas if f["accion"] == "BORRAR") / 1e9, 3),
            "conservar_gb": round(sum(f["bytes"] for f in filas if f["accion"] == "CONSERVAR") / 1e9, 3),
            "total_gb": round(sum(f["bytes"] for f in filas) / 1e9, 3)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--inventario", required=True, type=Path)
    ap.add_argument("--fecha", help="AAAA-MM-DD de referencia (por defecto, la última modificación del inventario)")
    ap.add_argument("--dias", type=int, default=14)
    ap.add_argument("--salida", type=Path, help="CSV con todas las filas")
    ap.add_argument("--ola-borrar", type=Path, help="CSV solo con las filas BORRAR (formato de entrada de podar_r2.py, sin sha256 fijado)")
    a = ap.parse_args(argv)
    inv = leer_inventario(a.inventario)
    fecha = (datetime.fromisoformat(a.fecha).replace(tzinfo=timezone.utc) if a.fecha
             else max(datetime.fromisoformat(o["mod"]) for o in inv))
    shas, runs, _ = citas_vivas()
    arch = json.loads((ROOT / "motor/orchestracion/archivo_r2.json").read_text(encoding="utf-8")).get("artefactos", {})
    alm = json.loads((ROOT / "motor/orchestracion/almacen_m06_r2.json").read_text(encoding="utf-8"))
    filas = clasificar(inv, shas, runs, set(arch), alm, fecha, a.dias)
    if a.salida:
        with open(a.salida, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["clave", "bytes", "accion", "regla", "motivo", "etag"], extrasaction="ignore")
            w.writeheader()
            w.writerows(filas)
    if a.ola_borrar:
        with open(a.ola_borrar, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["clave", "territorio", "run_id", "etapa", "tamano_bytes", "sha256", "motivo", "copia_que_conserva", "copia_clave", "copia_sha256", "etag"])
            for r in (x for x in filas if x["accion"] == "BORRAR"):
                w.writerow([r["clave"], "", "", r["regla"], r["bytes"], "", r["motivo"], "", "", "", r["etag"]])
    print(json.dumps({"fecha_ref": fecha.date().isoformat(), "dias": a.dias, "citas": {"shas": len(shas), "runs": len(runs)}, **resumen(filas)},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
