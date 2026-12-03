#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Espejo en un release del repositorio de las fuentes del INE que cortan la conexión: secciones OGC (una por provincia) y padrón 65034.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.3.0
NOMBRE DE VERSIÓN: Huella del conjunto de páginas de una provincia (T-689b)
FECHA: 2026-12-03
ESTADO: candidato
CAMBIOS: 1.3.0 (T-689b): `huella_conjunto(paginas)`: huella normalizada de TODAS las páginas de una provincia juntas (features unidas, sin enlaces rel=next, numberReturned = total); con una sola página es idéntica a `huella_normalizada`. Sin otro cambio. 1.2.0: UNA función compartida, `huella_normalizada(datos)`: sha256 del JSON canónico (claves ordenadas, números tal como vienen en el texto, sin espacios) SIN la clave de primer nivel `timeStamp`; es la huella con la que se compara cualquier descarga VIVA del OGC con el espejo (adquisición/P10, T-689), porque el INE
  añade un `timeStamp` distinto a cada respuesta. `indexar` la escribe en el índice (`sha256_normalizado`) a partir de los assets del release, sin depender de la serialización de PowerShell. `indexar` copia al índice `comparacion_excluye` (timeStamp) cuando el manifiesto lo anota (regla de determinismo: dos descargas que solo difieren en el valor del timeStamp de primer nivel; se indexa la primera tal cual).
  1.2.0: `indexar` exige además que cada provincia esté COMPLETA (ESPEJO_INCOMPLETO): sin enlace `rel=next` en `links` y con `numberMatched` y `numberReturned` (si vienen) iguales al nº de features recibidas; el guion del Mac pasa a 1.0.2 y el de Windows lo trae desde 1.0.0.
  1.1.0: el espejo se genera con un guion de un solo paso para el Mac del propietario (docs/ESTUDIOS/T683_ESPEJO_INE/espejo_mac.sh: curl, shasum, gzip y gh; sin repositorio local), que baja las 52
  respuestas OGC (dos veces cada una) y el padrón 65034 vivo, escribe `MANIFIESTO.json` y lo sube al release sin sobrescribir. Esta herramienta queda del lado del repositorio y de la nube, solo con la
  biblioteca estándar: `traer` (baja el release), `indexar` (rellena el índice desde lo traído tras recomprobar cada sha256 contra el MANIFIESTO) y `generar-indice`. Entra el padrón como pieza 53
  (`cpro: padron`, gzip -n de los bytes tal como los sirve el INE, `compresion: gzip`, `contenido_sha256` = sha256 de esos bytes). Se retiran `bajar` y `subir` de la 1.0.0 (solo existió en la PR #1237). 1.0.0: fichero nuevo.
MOTIVO: el geoserver del INE y el padrón dinámico cortan la conexión desde los runners y la nube (nac22, run 46885089168); la adquisición lee primero este espejo con sha256
  (`orchestracion/espejo_ine_ogc_secciones.json`) y solo después el INE (herramientas/adquirir_fuentes_oficiales.py 1.5.0).
ANTERIOR: legacy/herramientas/espejo_ine_ogc_v1.2.0_20261203.py
QUÉ HACE (el índice solo cambia por PR; el release lo rellena el guion del Mac):
  `traer --salida DIR [--repositorio R]`: baja a DIR todos los assets del release (`gh api`, sin GraphQL).
  `indexar --salida DIR [--indice F]`: comprueba cada fichero de DIR contra `MANIFIESTO.json` y copia sha256, bytes y contenido_sha256 al índice; una huella ya fijada y distinta falla.
  `generar-indice --edicion 2025`: crea el índice con las 52 URL (usa la misma función que la adquisición; solo dentro del repositorio).
"""
from __future__ import annotations

import argparse
import decimal
import gzip
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDICE = ROOT / "orchestracion" / "espejo_ine_ogc_secciones.json"
REPOSITORIO = "jfmurciego/DiputadodeDistrito"
PROVINCIAS = [f"{n:02d}" for n in range(1, 53)]
URL_PADRON = "https://www.ine.es/jaxiT3/files/t/csv_bdsc/65034.csv"
ASSET_PADRON = "padron_65034.csv.gz"


def sha256_bytes(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def sha256_fichero(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as fh:
        for trozo in iter(lambda: fh.read(1 << 20), b""):
            h.update(trozo)
    return h.hexdigest()


def _canonico(valor) -> str:
    if isinstance(valor, dict):
        return "{" + ",".join(json.dumps(k, ensure_ascii=False) + ":" + _canonico(valor[k]) for k in sorted(valor)) + "}"
    if isinstance(valor, list):
        return "[" + ",".join(_canonico(v) for v in valor) + "]"
    if isinstance(valor, decimal.Decimal):
        return str(valor)  # el número tal como viene en el texto (ceros finales y exponente incluidos)
    return json.dumps(valor, ensure_ascii=False)


def huella_normalizada(datos: bytes) -> str:
    """ÚNICA función compartida: sha256 del JSON canónico de una respuesta OGC sin la clave de primer nivel `timeStamp` (lo único que el INE cambia entre dos descargas iguales).
    La comparación de una descarga viva con el espejo (P10, T-689) usa esta huella contra `sha256_normalizado` del índice. ValueError si no es un objeto JSON."""
    try:
        doc = json.loads(datos.decode("utf-8-sig"), parse_float=decimal.Decimal)
    except (UnicodeDecodeError, ValueError) as exc:
        raise ValueError(f"no es JSON: {exc}") from exc
    if not isinstance(doc, dict):
        raise ValueError("no es un objeto JSON")
    doc.pop("timeStamp", None)
    return hashlib.sha256(_canonico(doc).encode("utf-8")).hexdigest()


def huella_conjunto(paginas: list[bytes]) -> str:
    """T-689b: huella normalizada del conjunto de páginas de una provincia, comparable con `sha256_normalizado` del índice (el espejo es la
    provincia completa en una sola respuesta). Con una página, igual que `huella_normalizada`. Con varias: la primera con las features de todas,
    sin enlaces `rel=next` y con `numberReturned` = total de features. ValueError si alguna no es un objeto JSON o la lista está vacía."""
    if not paginas:
        raise ValueError("sin páginas")
    docs = []
    for datos in paginas:
        try:
            doc = json.loads(datos.decode("utf-8-sig"), parse_float=decimal.Decimal)
        except (UnicodeDecodeError, ValueError) as exc:
            raise ValueError(f"no es JSON: {exc}") from exc
        if not isinstance(doc, dict):
            raise ValueError("no es un objeto JSON")
        docs.append(doc)
    if len(docs) == 1:
        return huella_normalizada(paginas[0])
    base = docs[0]
    features = [f for d in docs for f in (d.get("features") or [])]
    base["features"] = features
    if "numberReturned" in base:
        base["numberReturned"] = len(features)
    if isinstance(base.get("links"), list):
        base["links"] = [l for l in base["links"] if not (isinstance(l, dict) and l.get("rel") == "next")]
    base.pop("timeStamp", None)
    return hashlib.sha256(_canonico(base).encode("utf-8")).hexdigest()


def cargar_indice(ruta: Path = INDICE) -> dict:
    return json.loads(ruta.read_text(encoding="utf-8"))


def generar_indice(edicion: int) -> dict:
    """Solo en el repositorio (necesita las dependencias del motor): las 52 URL salen de la misma función que usa la adquisición."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from herramientas import adquirir_fuentes_oficiales as aq
    catalogo = aq.load_yaml(ROOT / "fuentes" / "catalogo_oficial.yaml")
    urls = aq._source_urls(catalogo["sources"]["secciones_censales"], edicion, [{"code": c} for c in PROVINCIAS])
    piezas = [{"cpro": c, "asset": f"secciones_{edicion}_{c}.geojson", "url": u, "sha256": None, "sha256_normalizado": None, "bytes": None} for c, u in zip(PROVINCIAS, urls)]
    piezas.append({"cpro": "padron", "asset": ASSET_PADRON, "url": URL_PADRON, "compresion": "gzip", "sha256": None, "bytes": None, "contenido_sha256": None})
    return {
        "schema": "ddd-espejo-ine-ogc/1.2",
        "normalizacion": "sha256_normalizado = herramientas/espejo_ine_ogc.py huella_normalizada: JSON canonico (claves ordenadas, numeros como en el texto) sin la clave de primer nivel timeStamp; la usan las comparaciones con una descarga viva",
        "nota": "T-683: fuentes del INE que cortan la conexión (respuestas OGC de secciones censales, una por provincia, y padrón 65034 vivo) en un release público del repositorio. sha256 null = pendiente de subir.",
        "repositorio": REPOSITORIO,
        "release_tag": f"fuente-ine-ogc-secciones-{edicion}",
        "edicion": edicion,
        "piezas": piezas,
    }


def validar_provincia(datos: bytes, cpro: str, asset: str) -> None:
    """Respuesta OGC completa: JSON que se parsea, FeatureCollection con features y todas con la CPRO pedida (un XML de excepción o un JSON cortado no entran al índice)."""
    try:
        doc = json.loads(datos)
    except ValueError as exc:
        raise SystemExit(f"ESPEJO_NO_VALIDO {asset}: no es JSON completo ({exc})")
    if not isinstance(doc, dict) or doc.get("type") != "FeatureCollection" or not doc.get("features"):
        raise SystemExit(f"ESPEJO_NO_VALIDO {asset}: no es un FeatureCollection con features")
    if any(isinstance(link, dict) and link.get("rel") == "next" for link in (doc.get("links") or [])):
        raise SystemExit(f"ESPEJO_INCOMPLETO {asset}: la respuesta está paginada (enlace rel=next) y solo trae {len(doc['features'])} features")
    for campo in ("numberMatched", "numberReturned"):
        if doc.get(campo) is not None and doc[campo] != len(doc["features"]):
            raise SystemExit(f"ESPEJO_INCOMPLETO {asset}: {campo}={doc[campo]} y llegaron {len(doc['features'])} features")
    cps = {str((f.get("properties") or {}).get("CPRO", "")).zfill(2) for f in doc["features"]}
    if cps != {cpro}:
        raise SystemExit(f"ESPEJO_NO_VALIDO {asset}: las features traen CPRO {sorted(cps)} y se pedía {cpro}")


def _comprobar_ficheros(salida: Path) -> dict:
    manifiesto = json.loads((salida / "MANIFIESTO.json").read_text(encoding="utf-8"))
    for pieza in manifiesto["piezas"]:
        fichero = salida / pieza["asset"]
        if not fichero.is_file() or sha256_fichero(fichero) != pieza["sha256"]:
            raise SystemExit(f"MANIFIESTO_NO_CUADRA {pieza['asset']}")
        if pieza["cpro"] != "padron":
            validar_provincia(fichero.read_bytes(), pieza["cpro"], pieza["asset"])
        if pieza.get("compresion") == "gzip":  # el contenido que lee la adquisición es el descomprimido
            with gzip.open(fichero, "rb") as fh:
                if sha256_bytes(fh.read()) != pieza.get("contenido_sha256"):
                    raise SystemExit(f"MANIFIESTO_NO_CUADRA {pieza['asset']}: el contenido descomprimido no es el declarado")
    return manifiesto


def indexar(salida: Path, indice: Path = INDICE) -> int:
    manifiesto = _comprobar_ficheros(salida)
    doc = cargar_indice(indice)
    por_asset = {p["asset"]: p for p in doc["piezas"]}
    for pieza in manifiesto["piezas"]:
        destino = por_asset.get(pieza["asset"])
        if destino is None or destino["url"] != pieza["url"]:
            raise SystemExit(f"INDICE_NO_DECLARA {pieza['asset']}")
        if destino["sha256"] and destino["sha256"] != pieza["sha256"]:
            raise SystemExit(f"INDICE_HUELLA_FIJADA_DISTINTA {pieza['asset']}: {destino['sha256']} != {pieza['sha256']}")
        destino["sha256"], destino["bytes"] = pieza["sha256"], pieza["bytes"]
        if pieza["cpro"] != "padron":
            normalizada = huella_normalizada((salida / pieza["asset"]).read_bytes())
            if destino.get("sha256_normalizado") and destino["sha256_normalizado"] != normalizada:
                raise SystemExit(f"INDICE_HUELLA_FIJADA_DISTINTA {pieza['asset']}: sha256_normalizado {destino['sha256_normalizado']} != {normalizada}")
            destino["sha256_normalizado"] = normalizada
        for campo in ("contenido_sha256", "contenido_bytes", "comparacion_excluye"):
            if pieza.get(campo):
                destino[campo] = pieza[campo]
    doc["descargado_en"] = manifiesto["descargado_en"]
    indice.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return len(manifiesto["piezas"])


def _gh(args: list[str], entrada: Path | None = None) -> str:
    comando = ["gh", "api", *args] + (["--input", str(entrada)] if entrada else [])
    return subprocess.run(comando, check=True, capture_output=True, text=True).stdout


def _gh_a_fichero(args: list[str], destino: Path) -> None:
    with open(destino, "wb") as fh:
        subprocess.run(["gh", "api", "-H", "Accept: application/octet-stream", *args], check=True, stdout=fh)


def traer(salida: Path, repositorio: str = REPOSITORIO, indice: Path = INDICE, gh=_gh, gh_fichero=_gh_a_fichero) -> int:
    tag = cargar_indice(indice)["release_tag"]
    release = json.loads(gh([f"repos/{repositorio}/releases/tags/{tag}"]))
    salida.mkdir(parents=True, exist_ok=True)
    for activo in release.get("assets", []):
        gh_fichero([f"repos/{repositorio}/releases/assets/{activo['id']}"], salida / activo["name"])
    return len(release.get("assets", []))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for nombre in ("indexar", "traer"):
        p = sub.add_parser(nombre)
        p.add_argument("--salida", type=Path, required=True)
        p.add_argument("--indice", type=Path, default=INDICE)
        if nombre == "traer":
            p.add_argument("--repositorio", default=REPOSITORIO)
    g = sub.add_parser("generar-indice")
    g.add_argument("--edicion", type=int, required=True)
    g.add_argument("--indice", type=Path, default=INDICE)
    a = ap.parse_args(argv)
    if a.cmd == "indexar":
        print(f"indexadas {indexar(a.salida, a.indice)} piezas")
    elif a.cmd == "traer":
        print(f"traídos {traer(a.salida, a.repositorio, a.indice)} ficheros")
    else:
        a.indice.write_text(json.dumps(generar_indice(a.edicion), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
