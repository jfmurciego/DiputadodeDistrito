#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Espejo en un release del repositorio de las fuentes del INE que cortan la conexión: secciones OGC (una por provincia) y padrón 65034.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.0
NOMBRE DE VERSIÓN: Espejo del INE (secciones OGC y padrón) para ejecutar fuera de la nube (T-683)
FECHA: 2026-12-02
ESTADO: candidato
CAMBIOS: 1.1.0: solo biblioteca estándar (se ejecuta en el Mac del propietario con `herramientas/espejo_ine_mac.sh`, sin instalar nada); entra el padrón 65034 vivo como una pieza más
  (`cpro: padron`, zip de un solo miembro `65034.csv` con los bytes tal como los sirve el INE, `contenido_sha256` = sha256 de esos bytes); `subir` se basa en el MANIFIESTO
  (no exige el índice relleno: el índice se rellena después, por PR, con lo que haya en el release) y sube también `MANIFIESTO.json`; `traer` baja el release a una carpeta
  (para comprobar y rellenar el índice desde la nube); `generar-indice` (solo en el repositorio) crea el índice con las 52 URL. 1.0.0: fichero nuevo (T-683 (ii)).
MOTIVO: el geoserver del INE y el padrón dinámico cortan la conexión desde los runners y la nube (nac22, run 46885089168); la adquisición lee primero este espejo con sha256
  (`orchestracion/espejo_ine_ogc_secciones.json`) y solo después el INE (herramientas/adquirir_fuentes_oficiales.py 1.5.0).
ANTERIOR: ninguna (fichero nuevo; la 1.0.0 solo existió en la PR #1237 antes de fusionar)
QUÉ HACE (se ejecuta donde el INE conteste; el índice solo cambia por PR):
  `bajar --salida DIR [--indice F]`: pide al OGC cada provincia dos veces (las URL del índice), exige bytes idénticos (si no: NO_DETERMINISTA y para; no se normaliza a ciegas),
    baja el padrón en streaming, y escribe `DIR/<asset>` y `DIR/MANIFIESTO.json` (url, asset, sha256, bytes; el padrón, además, contenido_sha256).
  `subir --salida DIR [--repositorio R]`: comprueba cada fichero contra el MANIFIESTO, crea el release (si no existe) y sube cada asset y el MANIFIESTO por REST (`gh api` a uploads.github.com;
    `gh release` usa GraphQL y no funciona). Nunca sobrescribe: un asset del mismo nombre se compara por tamaño y, si difiere, falla.
  `traer --salida DIR [--repositorio R]`: baja a DIR todos los assets del release (`gh api`, sin GraphQL).
  `indexar --salida DIR [--indice F]`: copia sha256, bytes y contenido_sha256 del MANIFIESTO al índice tras recomprobar los ficheros de DIR; una huella ya fijada y distinta falla.
USO: ver herramientas/espejo_ine_mac.sh (Mac) y docs/registro/2026-12-02_t683b-espejo-ogc.md.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
INDICE = ROOT / "orchestracion" / "espejo_ine_ogc_secciones.json"
REPOSITORIO = "jfmurciego/DiputadodeDistrito"
PROVINCIAS = [f"{n:02d}" for n in range(1, 53)]
URL_PADRON = "https://www.ine.es/jaxiT3/files/t/csv_bdsc/65034.csv"
ASSET_PADRON = "padron_65034.csv.zip"
MIEMBRO_PADRON = "65034.csv"
ESPERAS = (5, 10, 20, 40, 60)
UA = "DiputadoDeDistrito/2.1 (+espejo INE)"


def sha256_bytes(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def sha256_fichero(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as fh:
        for trozo in iter(lambda: fh.read(1 << 20), b""):
            h.update(trozo)
    return h.hexdigest()


def _reintentar(accion, retries: int = 6, sleep=time.sleep):
    ultimo = None
    for intento in range(retries):
        try:
            return accion()
        except Exception as exc:  # noqa: BLE001 - corte de conexión, timeout o 5xx del INE: se espera y se repite
            ultimo = exc
            codigo = getattr(exc, "code", 0)
            if (isinstance(codigo, int) and 400 <= codigo < 500) or intento + 1 >= retries:
                break
            sleep(ESPERAS[min(intento, len(ESPERAS) - 1)])
    raise RuntimeError(f"No se pudo descargar: {ultimo}")


def get_bytes(url: str, sleep=time.sleep) -> bytes:
    def una():
        with urlopen(Request(url, headers={"User-Agent": UA}), timeout=120) as r:
            return r.read()
    return _reintentar(una, sleep=sleep)


def get_a_fichero(url: str, destino: Path, sleep=time.sleep) -> tuple[str, int]:
    """Baja `url` en streaming a `destino`; devuelve (sha256, bytes)."""
    def una():
        h, n = hashlib.sha256(), 0
        with urlopen(Request(url, headers={"User-Agent": UA}), timeout=120) as r, open(destino, "wb") as fh:
            for trozo in iter(lambda: r.read(1 << 20), b""):
                h.update(trozo)
                fh.write(trozo)
                n += len(trozo)
        return h.hexdigest(), n
    return _reintentar(una, sleep=sleep)


def cargar_indice(ruta: Path = INDICE) -> dict:
    return json.loads(ruta.read_text(encoding="utf-8"))


def generar_indice(edicion: int) -> dict:
    """Solo en el repositorio (necesita las dependencias del motor): las 52 URL salen de la misma función que usa la adquisición."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from herramientas import adquirir_fuentes_oficiales as aq
    catalogo = aq.load_yaml(ROOT / "fuentes" / "catalogo_oficial.yaml")
    urls = aq._source_urls(catalogo["sources"]["secciones_censales"], edicion, [{"code": c} for c in PROVINCIAS])
    piezas = [{"cpro": c, "asset": f"secciones_{edicion}_{c}.geojson", "url": u, "sha256": None, "bytes": None} for c, u in zip(PROVINCIAS, urls)]
    piezas.append({"cpro": "padron", "asset": ASSET_PADRON, "url": URL_PADRON, "miembro_zip": MIEMBRO_PADRON, "sha256": None, "bytes": None, "contenido_sha256": None})
    return {
        "schema": "ddd-espejo-ine-ogc/1.1",
        "nota": "T-683: fuentes del INE que cortan la conexión (respuestas OGC de secciones censales, una por provincia, y padrón 65034 vivo) en un release público del repositorio. sha256 null = pendiente de subir.",
        "repositorio": REPOSITORIO,
        "release_tag": f"fuente-ine-ogc-secciones-{edicion}",
        "edicion": edicion,
        "piezas": piezas,
    }


def _zip_padron(crudo: Path, zip_destino: Path) -> None:
    info = zipfile.ZipInfo(MIEMBRO_PADRON, date_time=(2026, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    with zipfile.ZipFile(zip_destino, "w") as z, open(crudo, "rb") as origen, z.open(info, "w", force_zip64=True) as destino:
        for trozo in iter(lambda: origen.read(1 << 20), b""):
            destino.write(trozo)


def bajar(salida: Path, indice: Path = INDICE, fetch=get_bytes, fetch_padron=get_a_fichero) -> dict:
    doc = cargar_indice(indice)
    salida.mkdir(parents=True, exist_ok=True)
    piezas = []
    for pieza in doc["piezas"]:
        destino = salida / pieza["asset"]
        if pieza["cpro"] == "padron":
            with tempfile.TemporaryDirectory() as td:
                crudo = Path(td) / "crudo.csv"
                sha_crudo, n_crudo = fetch_padron(pieza["url"], crudo)
                if crudo.read_bytes()[:200].lstrip().lower().startswith((b"<!doctype", b"<html")):
                    raise SystemExit("ESPEJO_ES_HTML padron")
                _zip_padron(crudo, destino)
            registro = {"cpro": "padron", "asset": pieza["asset"], "url": pieza["url"], "miembro_zip": MIEMBRO_PADRON, "sha256": sha256_fichero(destino),
                        "bytes": destino.stat().st_size, "contenido_sha256": sha_crudo, "contenido_bytes": n_crudo}
        else:
            primera, segunda = fetch(pieza["url"]), fetch(pieza["url"])
            if primera != segunda:
                raise SystemExit(f"NO_DETERMINISTA CPRO={pieza['cpro']}: dos peticiones seguidas dan bytes distintos ({sha256_bytes(primera)[:12]} / {sha256_bytes(segunda)[:12]}); no se espeja sin decidir la normalización")
            if primera.lstrip()[:15].lower().startswith((b"<!doctype", b"<html")):
                raise SystemExit(f"ESPEJO_ES_HTML CPRO={pieza['cpro']}")
            destino.write_bytes(primera)
            registro = {"cpro": pieza["cpro"], "asset": pieza["asset"], "url": pieza["url"], "sha256": sha256_bytes(primera), "bytes": len(primera)}
        piezas.append(registro)
        print(f"{registro['cpro']} {registro['asset']} {registro['sha256']} {registro['bytes']}", flush=True)
    manifiesto = {"edicion": doc["edicion"], "descargado_en": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "piezas": piezas}
    (salida / "MANIFIESTO.json").write_text(json.dumps(manifiesto, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifiesto


def _comprobar_ficheros(salida: Path) -> dict:
    manifiesto = json.loads((salida / "MANIFIESTO.json").read_text(encoding="utf-8"))
    for pieza in manifiesto["piezas"]:
        fichero = salida / pieza["asset"]
        if not fichero.is_file() or sha256_fichero(fichero) != pieza["sha256"]:
            raise SystemExit(f"MANIFIESTO_NO_CUADRA {pieza['asset']}")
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
        if pieza.get("contenido_sha256"):
            destino["contenido_sha256"] = pieza["contenido_sha256"]
    doc["descargado_en"] = manifiesto["descargado_en"]
    indice.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return len(manifiesto["piezas"])


def _gh(args: list[str], entrada: Path | None = None) -> str:
    comando = ["gh", "api", *args] + (["--input", str(entrada)] if entrada else [])
    return subprocess.run(comando, check=True, capture_output=True, text=True).stdout


def _gh_a_fichero(args: list[str], destino: Path) -> None:
    with open(destino, "wb") as fh:
        subprocess.run(["gh", "api", "-H", "Accept: application/octet-stream", *args], check=True, stdout=fh)


def subir(salida: Path, repositorio: str = REPOSITORIO, indice: Path = INDICE, gh=_gh) -> int:
    manifiesto = _comprobar_ficheros(salida)
    doc = cargar_indice(indice)
    fijadas = {p["asset"]: p["sha256"] for p in doc["piezas"] if p["sha256"]}
    for pieza in manifiesto["piezas"]:
        if pieza["asset"] in fijadas and fijadas[pieza["asset"]] != pieza["sha256"]:
            raise SystemExit(f"INDICE_HUELLA_FIJADA_DISTINTA {pieza['asset']}: el índice fusionado tiene otra huella; nunca se sube otra")
    tag = doc["release_tag"]
    try:
        release = json.loads(gh([f"repos/{repositorio}/releases/tags/{tag}"]))
    except subprocess.CalledProcessError:
        release = json.loads(gh(["-X", "POST", f"repos/{repositorio}/releases", "-f", f"tag_name={tag}", "-f", f"name={tag}", "-f", "target_commitish=main",
                                 "-f", f"body=Espejo de fuentes del INE (secciones censales {doc['edicion']} por provincia y padron 65034); huellas en orchestracion/espejo_ine_ogc_secciones.json (T-683)."]))
    existentes = {a["name"]: a for a in release.get("assets", [])}
    ficheros = [(p["asset"], p["bytes"]) for p in manifiesto["piezas"]] + [("MANIFIESTO.json", (salida / "MANIFIESTO.json").stat().st_size)]
    subidas = 0
    for nombre, tamano in ficheros:
        previo = existentes.get(nombre)
        if previo is not None:
            if previo["size"] != tamano:
                raise SystemExit(f"ASSET_DISTINTO {nombre}: release {previo['size']} bytes != local {tamano}; nunca se sobrescribe")
            continue
        tipo = "application/zip" if nombre.endswith(".zip") else "application/json"
        gh(["-X", "POST", f"https://uploads.github.com/repos/{repositorio}/releases/{release['id']}/assets?name={nombre}", "-H", f"Content-Type: {tipo}"], entrada=salida / nombre)
        subidas += 1
        print(f"subida {nombre}", flush=True)
    return subidas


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
    for nombre in ("bajar", "indexar", "subir", "traer"):
        p = sub.add_parser(nombre)
        p.add_argument("--salida", type=Path, required=True)
        p.add_argument("--indice", type=Path, default=INDICE)
        if nombre in ("subir", "traer"):
            p.add_argument("--repositorio", default=REPOSITORIO)
    g = sub.add_parser("generar-indice")
    g.add_argument("--edicion", type=int, required=True)
    g.add_argument("--indice", type=Path, default=INDICE)
    a = ap.parse_args(argv)
    if a.cmd == "bajar":
        bajar(a.salida, a.indice)
    elif a.cmd == "indexar":
        print(f"indexadas {indexar(a.salida, a.indice)} piezas")
    elif a.cmd == "subir":
        print(f"subidos {subir(a.salida, a.repositorio, a.indice)} ficheros")
    elif a.cmd == "traer":
        print(f"traídos {traer(a.salida, a.repositorio, a.indice)} ficheros")
    else:
        a.indice.write_text(json.dumps(generar_indice(a.edicion), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
