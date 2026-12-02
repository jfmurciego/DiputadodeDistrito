#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Espejo en un release del repositorio de las respuestas OGC del INE (secciones censales, una por provincia).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Espejo de secciones OGC del INE (T-683)
FECHA: 2026-12-02
ESTADO: candidato
CAMBIOS: fichero nuevo (T-683 (ii)).
MOTIVO: el geoserver del INE corta la conexión desde los runners y desde la nube (nac22, run 46885089168); la adquisición lee primero un espejo con
  sha256 (`orchestracion/espejo_ine_ogc_secciones.json`) y solo después el OGC (herramientas/adquirir_fuentes_oficiales.py 1.5.0).
ANTERIOR: ninguna (fichero nuevo)
QUÉ HACE (las tres órdenes se ejecutan donde el INE conteste, p. ej. un runner o el equipo del propietario; el índice solo cambia por PR):
  `bajar --edicion 2025 --salida DIR`: pide al OGC cada provincia dos veces (mismas URL que la adquisición), exige bytes idénticos entre las dos
    (si difieren: NO_DETERMINISTA y para; no se normaliza a ciegas) y escribe `DIR/<asset>` y `DIR/MANIFIESTO.json` (url, asset, sha256, bytes).
  `indexar --salida DIR`: copia sha256 y bytes del manifiesto al índice (solo piezas ya declaradas; una huella ya fijada y distinta falla).
  `subir --salida DIR [--repositorio R]`: crea el release (si no existe) y sube cada asset por REST (`gh api` a uploads.github.com; `gh release` usa GraphQL y no
    funciona). Verifica el sha256 de cada fichero contra el índice; nunca sobrescribe: un asset del mismo nombre se compara por tamaño y, si difiere, falla.
USO (Operador o propietario, con su frase):
  python herramientas/espejo_ine_ogc.py bajar --edicion 2025 --salida "$RUNNER_TEMP/espejo-ogc"
  python herramientas/espejo_ine_ogc.py indexar --salida "$RUNNER_TEMP/espejo-ogc"     # y PR con el índice
  GH_TOKEN=... python herramientas/espejo_ine_ogc.py subir --salida "$RUNNER_TEMP/espejo-ogc"
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from herramientas import adquirir_fuentes_oficiales as aq  # noqa: E402

INDICE = aq.INDICE_ESPEJO
REPOSITORIO = "jfmurciego/DiputadodeDistrito"
PROVINCIAS = [f"{n:02d}" for n in range(1, 53)]


def urls_provincias(edicion: int) -> dict[str, str]:
    catalogo = aq.load_yaml(ROOT / "fuentes" / "catalogo_oficial.yaml")
    fuente = catalogo["sources"]["secciones_censales"]
    urls = aq._source_urls(fuente, edicion, [{"code": c} for c in PROVINCIAS])
    return dict(zip(PROVINCIAS, urls))


def asset_de(edicion: int, cpro: str) -> str:
    return f"secciones_{edicion}_{cpro}.geojson"


def indice_vacio(edicion: int) -> dict:
    return {
        "schema": "ddd-espejo-ine-ogc/1.0",
        "nota": "T-683: respuestas OGC del INE (secciones censales, una por provincia) en un release público del repositorio. sha256 null = pendiente de subir.",
        "repositorio": REPOSITORIO,
        "release_tag": f"fuente-ine-ogc-secciones-{edicion}",
        "edicion": edicion,
        "piezas": [
            {"cpro": c, "asset": asset_de(edicion, c), "url": u, "sha256": None, "bytes": None}
            for c, u in urls_provincias(edicion).items()
        ],
    }


def bajar(edicion: int, salida: Path, fetch=None) -> dict:
    fetch = fetch or aq.live_fetch
    salida.mkdir(parents=True, exist_ok=True)
    piezas = []
    for cpro, url in urls_provincias(edicion).items():
        primera, segunda = fetch(url), fetch(url)
        if primera != segunda:
            raise SystemExit(f"NO_DETERMINISTA CPRO={cpro}: dos peticiones seguidas dan bytes distintos ({aq.sha256_bytes(primera)[:12]} / {aq.sha256_bytes(segunda)[:12]}); no se espeja sin decidir la normalización")
        if aq._looks_like_html(primera):
            raise SystemExit(f"ESPEJO_ES_HTML CPRO={cpro}")
        (salida / asset_de(edicion, cpro)).write_bytes(primera)
        piezas.append({"cpro": cpro, "asset": asset_de(edicion, cpro), "url": url, "sha256": aq.sha256_bytes(primera), "bytes": len(primera)})
        print(f"{cpro} {asset_de(edicion, cpro)} {aq.sha256_bytes(primera)} {len(primera)}")
    manifiesto = {"edicion": edicion, "piezas": piezas}
    (salida / "MANIFIESTO.json").write_text(json.dumps(manifiesto, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifiesto


def indexar(salida: Path, indice: Path = INDICE) -> int:
    manifiesto = json.loads((salida / "MANIFIESTO.json").read_text(encoding="utf-8"))
    doc = json.loads(indice.read_text(encoding="utf-8")) if indice.is_file() else indice_vacio(int(manifiesto["edicion"]))
    por_asset = {p["asset"]: p for p in doc["piezas"]}
    for pieza in manifiesto["piezas"]:
        destino = por_asset.get(pieza["asset"])
        if destino is None or destino["url"] != pieza["url"]:
            raise SystemExit(f"INDICE_NO_DECLARA {pieza['asset']}")
        fichero = salida / pieza["asset"]
        if aq.sha256_bytes(fichero.read_bytes()) != pieza["sha256"]:
            raise SystemExit(f"MANIFIESTO_NO_CUADRA {pieza['asset']}")
        if destino["sha256"] and destino["sha256"] != pieza["sha256"]:
            raise SystemExit(f"INDICE_HUELLA_FIJADA_DISTINTA {pieza['asset']}: {destino['sha256']} != {pieza['sha256']}")
        destino["sha256"], destino["bytes"] = pieza["sha256"], pieza["bytes"]
    indice.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return len(manifiesto["piezas"])


def _gh(args: list[str], entrada: Path | None = None) -> str:
    comando = ["gh", "api", *args] + (["--input", str(entrada)] if entrada else [])
    return subprocess.run(comando, check=True, capture_output=True, text=True).stdout


def subir(salida: Path, repositorio: str = REPOSITORIO, indice: Path = INDICE, gh=_gh) -> int:
    doc = json.loads(indice.read_text(encoding="utf-8"))
    pendientes = [p for p in doc["piezas"] if not p["sha256"]]
    if pendientes:
        raise SystemExit(f"INDICE_SIN_HUELLAS: {len(pendientes)} piezas sin sha256; ejecuta `indexar` y fusiona el índice antes de subir")
    for pieza in doc["piezas"]:
        fichero = salida / pieza["asset"]
        if aq.sha256_bytes(fichero.read_bytes()) != pieza["sha256"]:
            raise SystemExit(f"ESPEJO_HUELLA_DISTINTA {pieza['asset']}: el fichero no es el del índice")
    tag = doc["release_tag"]
    try:
        release = json.loads(gh([f"repos/{repositorio}/releases/tags/{tag}"]))
    except subprocess.CalledProcessError:
        release = json.loads(gh(["-X", "POST", f"repos/{repositorio}/releases", "-f", f"tag_name={tag}", "-f", f"name={tag}",
                                 "-f", "target_commitish=main", "-f", f"body=Espejo de las respuestas OGC del INE (secciones censales {doc['edicion']}); huellas en orchestracion/espejo_ine_ogc_secciones.json (T-683)."]))
    existentes = {a["name"]: a for a in release.get("assets", [])}
    subidas = 0
    for pieza in doc["piezas"]:
        previo = existentes.get(pieza["asset"])
        if previo is not None:
            if previo["size"] != pieza["bytes"]:
                raise SystemExit(f"ASSET_DISTINTO {pieza['asset']}: release {previo['size']} bytes != índice {pieza['bytes']}; nunca se sobrescribe")
            continue
        gh(["-X", "POST", f"https://uploads.github.com/repos/{repositorio}/releases/{release['id']}/assets?name={pieza['asset']}",
            "-H", "Content-Type: application/geo+json"], entrada=salida / pieza["asset"])
        subidas += 1
        print(f"subida {pieza['asset']}")
    return subidas


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("bajar"); b.add_argument("--edicion", type=int, required=True); b.add_argument("--salida", type=Path, required=True)
    i = sub.add_parser("indexar"); i.add_argument("--salida", type=Path, required=True)
    u = sub.add_parser("subir"); u.add_argument("--salida", type=Path, required=True); u.add_argument("--repositorio", default=REPOSITORIO)
    a = ap.parse_args(argv)
    if a.cmd == "bajar":
        bajar(a.edicion, a.salida)
    elif a.cmd == "indexar":
        print(f"indexadas {indexar(a.salida)} piezas")
    else:
        print(f"subidas {subir(a.salida, a.repositorio)} piezas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
