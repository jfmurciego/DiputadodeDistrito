#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reproducción por un tercero: qué huella debe salir y si salió.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Comprobador de reproducción por un tercero
FECHA: 2026-12-12
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: JOSS y la revisión externa piden que alguien ajeno regenere un territorio con la guía
  (`documentacion/REPRODUCCION_POR_TERCEROS.md`) y obtenga la misma huella. Esta herramienta lee solo lo que está en
  git (sin red, sin secretos) y dice, para un territorio, qué commit, qué paquete de fuentes y qué huellas esperar; y
  compara lo que ha salido de la ejecución local con ello.
QUÉ HACE:
  esperado <territorio>   imprime (JSON) el run del M06 publicado, el commit con el que se generó, la identidad del
                          paquete de fuentes, la huella del P30 (`huella_resultado`, `motor2_fingerprint`) y el sha256 del
                          GeoJSON del M06 (`sha256_origen`) y del GeoJSON público de `datos/abiertos/INDEX.json`.
  comprobar <territorio>  compara con lo obtenido en local: `--runs-dir` (lleva `p30_motor2/P30.json`) y `--m06`
                          (el ZIP M06 o su GeoJSON). Sale 0 solo si todas las huellas pedidas coinciden; 1 si alguna
                          difiere; 2 si falta un dato. Nunca da por buena una huella que no se ha podido medir.
NO HACE: ejecutar el motor, descargar fuentes ni escribir en el repositorio.
USO: python motor/herramientas/reproduccion_tercero.py esperado nac22
     python motor/herramientas/reproduccion_tercero.py comprobar nac22 --runs-dir <run> --m06 <M06.zip>
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDEX = ROOT / "datos/abiertos/INDEX.json"
TERRITORIOS = ROOT / "motor/territorios"


class FaltaDato(Exception):
    """Falta un dato que el repositorio debería tener o que la ejecución local no produjo."""


def sha256(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def _json(ruta: Path) -> dict:
    return json.loads(ruta.read_text(encoding="utf-8"))


def _run_m06(territorio: str, run_publicado: str, raiz: Path) -> str:
    """El run que generó el M06: el del INDEX, o el que acredita el manifiesto del run completo (M06 reutilizado)."""
    evid = raiz / territorio / "evidencia"
    if (evid / "generaciones_m06" / f"{run_publicado}.json").exists():
        return run_publicado
    completo = evid / "ejecuciones_completas" / f"{run_publicado}.json"
    if completo.exists():
        for fase in _json(completo).get("phases", []):
            if fase.get("name", "").startswith("02") and fase.get("run_id"):
                return str(fase["run_id"])
    raise FaltaDato(f"{territorio}: sin generaciones_m06/{run_publicado}.json ni run completo que lo remita")


def esperado(territorio: str, index: Path = INDEX, raiz: Path = TERRITORIOS) -> dict:
    ent = _json(index)["territorios"].get(territorio)
    if ent is None:
        raise FaltaDato(f"{territorio} no está en datos/abiertos/INDEX.json (solo las provincias del Congreso)")
    run_m06 = _run_m06(territorio, str(ent["run_id"]), raiz)
    gen = _json(raiz / territorio / "evidencia" / "generaciones_m06" / f"{run_m06}.json")
    p30 = (gen.get("execution") or {}).get("p30") or {}
    return {
        "territorio": territorio,
        "provincia": ent["provincia"],
        "distritos": ent["n_distritos"],
        "run_publicado": str(ent["run_id"]),
        "run_m06": run_m06,
        "commit": (gen.get("identity") or {}).get("checkout_sha"),
        "contrato_sha256": (gen.get("contract") or {}).get("sha256"),
        "fuentes_source_manifest_sha256": (gen.get("inputs") or {}).get("source_manifest_sha256"),
        "p30_huella_resultado": p30.get("huella_resultado"),
        "p30_motor2_fingerprint": p30.get("motor2_fingerprint"),
        "p30_ganador": p30.get("ganador"),
        "geojson_m06_sha256": ent["geojson"]["sha256_origen"],
        "geojson_publico_sha256": ent["geojson"]["sha256"],
    }


def geojson_de(ruta: Path) -> bytes:
    """El GeoJSON del M06, tanto si `ruta` es el ZIP (el zip cambia de hash en cada ejecución) como si es el GeoJSON."""
    datos = ruta.read_bytes()
    if zipfile.is_zipfile(io.BytesIO(datos)):
        z = zipfile.ZipFile(io.BytesIO(datos))
        miembros = sorted(n for n in z.namelist() if n.endswith(".geojson"))
        if not miembros:
            raise FaltaDato(f"{ruta}: el ZIP no contiene ningún .geojson")
        return z.read(miembros[0])
    return datos


def comprobar(territorio: str, runs_dir: Path | None, m06: Path | None,
              index: Path = INDEX, raiz: Path = TERRITORIOS) -> list[tuple[str, str, str, str]]:
    """Lista (huella, esperado, obtenido, 'OK'|'DISTINTA'). Lanza FaltaDato si no se pudo medir alguna pedida."""
    esp = esperado(territorio, index, raiz)
    filas: list[tuple[str, str, str, str]] = []
    if runs_dir is None and m06 is None:
        raise FaltaDato("indica --runs-dir y/o --m06: sin nada medido no hay nada que comprobar")
    if runs_dir is not None:
        p30_json = runs_dir / "p30_motor2" / "P30.json"
        if not p30_json.exists():
            raise FaltaDato(f"falta {p30_json}: el P30 no se ejecutó o --runs-dir no es el del run")
        p30 = _json(p30_json)
        for clave, nombre in (("huella_resultado", "p30_huella_resultado"), ("motor2", "p30_motor2_fingerprint")):
            obtenido = p30.get(clave)
            if isinstance(obtenido, dict):
                obtenido = obtenido.get("fingerprint") or obtenido.get("huella")
            if not obtenido:
                raise FaltaDato(f"P30.json no trae «{clave}»")
            filas.append((nombre, str(esp[nombre]), str(obtenido), "OK" if obtenido == esp[nombre] else "DISTINTA"))
    if m06 is not None:
        obtenido = sha256(geojson_de(m06))
        filas.append(("geojson_m06_sha256", esp["geojson_m06_sha256"], obtenido,
                      "OK" if obtenido == esp["geojson_m06_sha256"] else "DISTINTA"))
    return filas


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    sub.add_parser("esperado").add_argument("territorio")
    c = sub.add_parser("comprobar")
    c.add_argument("territorio")
    c.add_argument("--runs-dir", type=Path)
    c.add_argument("--m06", type=Path)
    a = ap.parse_args(argv)
    try:
        if a.orden == "esperado":
            print(json.dumps(esperado(a.territorio), ensure_ascii=False, indent=2))
            return 0
        filas = comprobar(a.territorio, a.runs_dir, a.m06)
    except FaltaDato as e:
        print(f"REPRODUCCION_FALTA_DATO {e}", file=sys.stderr)
        return 2
    for nombre, esp, obt, estado in filas:
        print(f"{estado:9} {nombre}\n          esperado {esp}\n          obtenido {obt}")
    ok = all(f[3] == "OK" for f in filas)
    print("REPRODUCCION_OK" if ok else "REPRODUCCION_DISTINTA")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
