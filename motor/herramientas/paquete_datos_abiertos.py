#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Paquete de datos abiertos reutilizable (T-531, E-4): descriptor de máquina, JSON-LD, validador y guion de ejemplo.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-11-30 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: T-531. Un tercero con solo el paquete (y su DOI, cuando exista) debe poder validarlo y pintar una provincia sin
  leer ningún otro documento. Hasta hoy el paquete solo traía INDEX.json (propio), README y fichas: sin descriptor estándar,
  sin datos estructurados de conjunto de datos y sin los votos por partido de T-476.
QUÉ HACE: sobre un paquete ya materializado (`generar_datos_abiertos.py --materializar DIR`; trae los GeoJSON):
  `empaquetar DIR` copia los votos por partido y la composición de T-476 a DIR/votos/, el guion de 10 líneas
  `pintar_provincia.py` (SVG, sin dependencias), escribe DIR/datapackage.json
  (Frictionless Data Package: licencia CC BY 4.0, fuentes oficiales con la licencia acreditada por `licencias_fuentes.py`,
  un recurso por GeoJSON y CSV con bytes y sha256 y esquema de tabla) e inserta en DIR/index.html un bloque
  application/ld+json (schema.org Dataset). `validar DIR` (solo biblioteca estándar; sale con 1 si hay errores) comprueba
  que los sha256 y bytes del descriptor y del JSON-LD sean los de INDEX.json y los del disco, que los CSV tengan las
  columnas de su esquema, que cada GeoJSON tenga tantos distritos 1..K como dice INDEX.json y que los votos cuadren con
  los distritos. `frictionless validate datapackage.json` sobre el mismo directorio debe salir también sin errores.
  No toca `generar_datos_abiertos.py` ni la P40: trabaja sobre una copia del paquete, no sobre `datos/abiertos/` del árbol
  (que no lleva los GeoJSON). Que el bloque JSON-LD y el descriptor salgan en `datos/abiertos/` de main exige tocar el
  generador y la P40: queda fuera de esta tarea.
USO: python motor/herramientas/paquete_datos_abiertos.py empaquetar DIR [--votos archivo/docs/ESTUDIOS/T476/votos] [--url-base URL]
     python motor/herramientas/paquete_datos_abiertos.py validar DIR
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import licencias_fuentes as lf  # noqa: E402

VOTOS = ROOT / "archivo" / "docs" / "ESTUDIOS" / "T476" / "votos"
CSV_VOTOS = ("votos_partido_distrito.csv", "composicion_distrito.csv")
NOMBRE = "diputado-de-distrito-congreso-2023"
TITULO = "Diputado de Distrito: distritos y resultados por provincia (Congreso, 2023)"
DESCRIPCION = ("Distritos uninominales propuestos para las 52 provincias del Congreso, con población, ganador y votos por "
               "partido en las elecciones generales de 2023. GeoJSON en CRS84; CSV con diccionario de campos.")
ENTERO, TEXTO, REAL = "integer", "string", "number"
ESQUEMA_RESULTADOS = (("distrito", ENTERO), ("poblacion", ENTERO), ("votos_totales", ENTERO), ("ganador", TEXTO),
                      ("votos_ganador", ENTERO), ("porcentaje_ganador", REAL))
ESQUEMAS_VOTOS = {
    "votos_partido_distrito.csv": (("territorio", TEXTO), ("eleccion", TEXTO), ("distrito", ENTERO), ("partido", TEXTO),
                                   ("votos", ENTERO)),
    "composicion_distrito.csv": (("territorio", TEXTO), ("distrito", ENTERO), ("poblacion", ENTERO), ("secciones", ENTERO)),
}
CAMPOS_LD = ("@type", "name", "license", "version", "distribution")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _esquema(campos) -> dict:
    return {"fields": [{"name": n, "type": t} for n, t in campos]}


def _recurso(nombre: str, ruta: str, formato: str, media: str, datos: bytes | None, esquema=None) -> dict:
    r = {"name": nombre, "path": ruta, "format": formato, "mediatype": media}
    if datos is not None:
        r["bytes"] = len(datos)
        r["hash"] = "sha256:" + sha(datos)
    if esquema:
        r["schema"] = _esquema(esquema)
        r["encoding"] = "utf-8"
    return r


def _licencias_fuentes() -> list[dict]:
    """Las fuentes oficiales del paquete (resultados: Interior; secciones: INE) con la licencia que acredita el repositorio."""
    fuentes = []
    for (patron, texto, fichero, _), titulo, url in zip(
            lf.REGLAS[:2], ("Resultados electorales (Ministerio del Interior, Infoelectoral)",
                            "Cartografía digitalizada de secciones censales (INE)"),
            ("https://infoelectoral.interior.gob.es/", "https://www.ine.es/prodyser/cartografia/")):
        fuentes.append({"title": titulo, "path": url, "license": texto, "acreditada_en": fichero})
    return fuentes


def construir_descriptor(raiz: Path, idx: dict, url_base: str = "") -> dict:
    """datapackage.json de un paquete en `raiz`: INDEX.json manda; los bytes y el sha256 de un fichero salen del disco."""
    lic = idx["licencia"]
    recursos = []
    for t, e in idx["territorios"].items():
        gj = raiz / e["geojson"]["ruta"]
        csv_ = raiz / e["resultados"]["ruta"]
        recursos.append(_recurso(f"{t}-distritos", url_base + e["geojson"]["ruta"], "geojson", "application/geo+json",
                                 gj.read_bytes() if gj.exists() else None))
        recursos.append(_recurso(f"{t}-resultados", url_base + e["resultados"]["ruta"], "csv", "text/csv",
                                 csv_.read_bytes(), ESQUEMA_RESULTADOS))
    for nombre in CSV_VOTOS:
        f = raiz / "votos" / nombre
        if f.exists():
            recursos.append(_recurso(nombre[:-4].replace("_", "-"), url_base + f"votos/{nombre}", "csv", "text/csv",
                                     f.read_bytes(), ESQUEMAS_VOTOS[nombre]))
    version = idx["schema"].rsplit("/", 1)[-1] + ".0"
    return {"name": NOMBRE, "title": TITULO, "description": DESCRIPCION, "version": version,
            "licenses": [{"name": lic["id"], "path": lic["url"], "title": lic["nombre"]}],
            "sources": _licencias_fuentes(), "contributors": [{"title": idx["atribucion"], "role": "author"}],
            "resources": recursos}


def construir_jsonld(desc: dict, idx: dict) -> dict:
    return {"@context": "https://schema.org", "@type": "Dataset", "name": desc["title"], "description": desc["description"],
            "version": desc["version"], "license": idx["licencia"]["url"], "isAccessibleForFree": True,
            "creator": {"@type": "Organization", "name": idx["atribucion"]},
            "distribution": [{"@type": "DataDownload", "name": r["name"], "contentUrl": r["path"],
                              "encodingFormat": r["mediatype"], "sha256": r["hash"].split(":", 1)[1]}
                             for r in desc["resources"] if "hash" in r]}


def _bloque_ld(ld: dict) -> str:
    return ('<script type="application/ld+json">\n' + json.dumps(ld, ensure_ascii=False, indent=1) + "\n</script>\n")


RE_LD = re.compile(r'<script type="application/ld\+json">\n(.*?)\n</script>\n', re.S)


def empaquetar(raiz: Path, votos: Path = VOTOS, url_base: str = "") -> dict:
    idx = json.loads((raiz / "INDEX.json").read_text(encoding="utf-8"))
    (raiz / "votos").mkdir(exist_ok=True)
    for nombre in CSV_VOTOS:
        shutil.copyfile(votos / nombre, raiz / "votos" / nombre)
    shutil.copyfile(ROOT / "motor/herramientas" / "pintar_provincia.py", raiz / "pintar_provincia.py")
    desc = construir_descriptor(raiz, idx, url_base)
    (raiz / "datapackage.json").write_text(json.dumps(desc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    html = (raiz / "index.html").read_text(encoding="utf-8")
    html = RE_LD.sub("", html).replace("</head>", _bloque_ld(construir_jsonld(desc, idx)) + "</head>", 1)
    (raiz / "index.html").write_text(html, encoding="utf-8")
    return desc


def _leer_csv(ruta: Path):
    with ruta.open(encoding="utf-8", newline="") as f:
        r = csv.reader(f)
        return next(r, []), list(r)


def validar(raiz: Path) -> list[str]:
    err: list[str] = []
    try:
        idx = json.loads((raiz / "INDEX.json").read_text(encoding="utf-8"))
        desc = json.loads((raiz / "datapackage.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as ex:
        return [f"INDEX.json o datapackage.json ilegible: {ex}"]
    esperado = {}  # ruta -> sha256 que manda INDEX.json
    for t, e in idx["territorios"].items():
        esperado[e["geojson"]["ruta"]] = e["geojson"]["sha256"]
        esperado[e["resultados"]["ruta"]] = e["resultados"]["sha256"]
    for campo in ("licenses", "name", "version", "resources"):
        if not desc.get(campo):
            err.append(f"datapackage.json sin «{campo}»")
    if desc.get("licenses", [{}])[0].get("name") != idx["licencia"]["id"]:
        err.append("licencia del descriptor distinta de la de INDEX.json")
    for r in desc.get("resources", []):
        ruta = r["path"]
        f = raiz / ruta
        if not f.exists():
            err.append(f"{ruta}: falta")
            continue
        datos = f.read_bytes()
        if r.get("hash") != "sha256:" + sha(datos) or r.get("bytes") != len(datos):
            err.append(f"{ruta}: bytes o sha256 del descriptor no son los del fichero")
        if ruta in esperado and sha(datos) != esperado[ruta]:
            err.append(f"{ruta}: sha256 distinto del de INDEX.json")
        if "schema" in r:
            cab, filas = _leer_csv(f)
            if cab != [c["name"] for c in r["schema"]["fields"]]:
                err.append(f"{ruta}: columnas {cab} distintas del esquema")
            for c in r["schema"]["fields"]:
                i = cab.index(c["name"]) if c["name"] in cab else None
                if i is not None and c["type"] in (ENTERO, REAL):
                    try:
                        [float(fl[i]) for fl in filas]
                    except ValueError:
                        err.append(f"{ruta}: «{c['name']}» no es numérico")
    for t, e in idx["territorios"].items():
        f = raiz / e["geojson"]["ruta"]
        if f.exists():
            ds = sorted(ft["properties"].get("distrito") for ft in json.loads(f.read_text(encoding="utf-8"))["features"])
            if ds != list(range(1, e["n_distritos"] + 1)):
                err.append(f"{t}: distritos del GeoJSON {ds} distintos de 1..{e['n_distritos']}")
    vp = raiz / "votos" / "votos_partido_distrito.csv"
    if vp.exists():
        cab, filas = _leer_csv(vp)
        vistos = {(t, int(d)) for t, _, d, _, _ in filas}
        for t, e in idx["territorios"].items():
            if t in {x for x, _ in vistos} and {d for x, d in vistos if x == t} != set(range(1, e["n_distritos"] + 1)):
                err.append(f"{t}: los distritos de votos_partido_distrito.csv no son 1..{e['n_distritos']}")
    m = RE_LD.search((raiz / "index.html").read_text(encoding="utf-8")) if (raiz / "index.html").exists() else None
    if not m:
        err.append("index.html sin bloque application/ld+json")
    else:
        try:
            ld = json.loads(m.group(1))
        except ValueError as ex:
            return err + [f"JSON-LD no se analiza: {ex}"]
        err += [f"JSON-LD sin «{c}»" for c in CAMPOS_LD if not ld.get(c)]
        if ld.get("@type") != "Dataset":
            err.append("JSON-LD: @type no es Dataset")
        for d in ld.get("distribution", []):
            if esperado.get(d.get("contentUrl"), d.get("sha256")) != d.get("sha256"):
                err.append(f"JSON-LD: {d['contentUrl']} con sha256 distinto del de INDEX.json")
        if {d["contentUrl"] for d in ld.get("distribution", [])} != {r["path"] for r in desc.get("resources", []) if "hash" in r}:
            err.append("JSON-LD: distribution no coincide con los recursos del descriptor")
    return err


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("empaquetar")
    e.add_argument("dir", type=Path)
    e.add_argument("--votos", type=Path, default=VOTOS)
    e.add_argument("--url-base", default="")
    sub.add_parser("validar").add_argument("dir", type=Path)
    a = ap.parse_args(argv)
    if a.cmd == "empaquetar":
        d = empaquetar(a.dir, a.votos, a.url_base)
        print(f"datapackage.json: {len(d['resources'])} recursos, versión {d['version']}")
        return 0
    err = validar(a.dir)
    for x in err:
        print(f"::error::{x}", file=sys.stderr)
    print("paquete válido" if not err else f"{len(err)} errores")
    return 1 if err else 0


if __name__ == "__main__":
    sys.exit(main())
