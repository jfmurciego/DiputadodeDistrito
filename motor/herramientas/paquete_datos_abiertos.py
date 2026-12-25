#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Paquete de datos abiertos reutilizable (T-531, E-4): descriptor de máquina, JSON-LD, validador y guion de ejemplo.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.3.0 · FECHA: 2026-12-20 · ESTADO: candidato
CAMBIOS: 1.3.0 (M-A1-06): `datapackage.json` lista en `sources` TODAS las fuentes de las que parte el paquete, no solo dos: además de los resultados de 2023 (Ministerio del Interior) y la cartografía de
  secciones (INE), la población por sección del INE y, si `votos/` lleva elecciones anteriores a la vigente, esos votos del Observatorio Electoral de las Naciones (fuente secundaria, no oficial). Cada
  fuente lleva su `rol` (resultados, secciones, población); las que ninguna regla de `licencias_fuentes.REGLAS` acredita dicen «sin acreditar» en vez de callar su licencia. Una prueba
  (`test_licencias_informe`) comprueba que `sources` coincide con las filas que `licencias_fuentes.py informe` da al paquete. Recursos, esquemas, JSON-LD y `validar`, idénticos.
MOTIVO 1.3.0: H-A1-02 de la auditoría del 17-12-2026: el descriptor decía que el paquete parte de dos fuentes oficiales, pero `votos/` lleva votos de 2011 a 2019 que parten del Observatorio y la población sale de una tabla del INE sin licencia acreditada.
ANTERIOR: archivo/legacy/herramientas/paquete_datos_abiertos_v1.2.0_20261220.py
CAMBIOS: 1.2.0 (M-A6-18): `empaquetar` genera `votos/*.csv` con `datos_abiertos_votos.paquete_votos()` (desde las entradas versionadas con sha256) en vez de copiarlos de archivo/docs/ESTUDIOS/T476/votos
  (`--votos` desaparece), escribe `votos/FUENTES.json` (por CSV, la lista ruta → sha256 de lo que lo determina) y REGISTRA los CSV en el INDEX.json del paquete (bloque `votos`: ruta, sha256, bytes,
  filas y `fuente_sha256` de cada uno, y la huella de FUENTES.json). `validar` falla si el INDEX.json no lista algún CSV de votos, si falta en el paquete o en el descriptor, si su sha256 no es el
  registrado o si `fuente_sha256` no sale de la lista de FUENTES.json. El INDEX.json de datos/abiertos/ del repositorio no cambia (el paquete es una copia); lo demás, idéntico.
CAMBIOS: 1.1.0 (M-A6-01): `validar` pasa cada GeoJSON del paquete por la puerta geométrica `validar_geojson_publico` (validez, vacíos, rango WGS84,
  ids 1..K, K obligatorio y > 0, solape por encima de la línea base medida) y sus fallos son errores del paquete; los avisos (solapes menores,
  huecos) y el resumen salen por la salida de error y la estándar. `validar(raiz, exigir_geometria=None, informe=None)`: con `exigir_geometria` (o
  `--exigir-geometria`, o DDD_EXIGIR_GEOMETRIA=1) que shapely no esté instalado es un error; sin él es un aviso y se hacen las comprobaciones que no lo
  necesitan. Lo demás, idéntico: el valor de retorno sigue siendo la lista de errores y la salida «paquete válido» / «N errores».
  1.0.0: fichero nuevo.
ANTERIOR (1.2.0): archivo/legacy/herramientas/paquete_datos_abiertos_v1.1.0_20261218.py
ANTERIOR (1.1.0): archivo/legacy/herramientas/paquete_datos_abiertos_v1.0.0_20261218.py
MOTIVO 1.2.0: H-A6-12 de la auditoría del 17-12-2026: los votos publicados se copiaban de archivo/docs/ESTUDIOS/T476/votos y INDEX.json no los mencionaba ni registraba su procedencia (CLAUDE.md: datos oficiales de un fichero con fuente y sha256).
MOTIVO 1.1.0: H-A6-02 de la auditoría del 17-12-2026: la P40 ejecuta `validar` sobre el paquete candidato, pero este solo comprobaba que los ids fueran 1..K
  (con `n_distritos` 0 y un GeoJSON vacío pasaba); un polígono inválido, vacío o fuera de rango se publicaba con todo en verde.
MOTIVO: T-531. Un tercero con solo el paquete (y su DOI, cuando exista) debe poder validarlo y pintar una provincia sin
  leer ningún otro documento. Hasta hoy el paquete solo traía INDEX.json (propio), README y fichas: sin descriptor estándar,
  sin datos estructurados de conjunto de datos y sin los votos por partido de T-476.
QUÉ HACE: sobre un paquete ya materializado (`generar_datos_abiertos.py --materializar DIR`; trae los GeoJSON):
  `empaquetar DIR` genera los votos por partido y la composición de T-476 en DIR/votos/ (con su procedencia en DIR/votos/FUENTES.json y registrados en DIR/INDEX.json), copia el guion de 10 líneas
  `pintar_provincia.py` (SVG, sin dependencias), escribe DIR/datapackage.json
  (Frictionless Data Package: licencia CC BY 4.0, las fuentes de las que parte el paquete con la licencia que acredita `licencias_fuentes.py` o «sin acreditar»
  (resultados de 2023 y secciones, oficiales; población del INE; votos de 2011 a 2019 del Observatorio, secundaria),
  un recurso por GeoJSON y CSV con bytes y sha256 y esquema de tabla) e inserta en DIR/index.html un bloque
  application/ld+json (schema.org Dataset). `validar DIR` (biblioteca estándar, y shapely para la puerta geométrica si está instalado; sale con 1 si hay errores) comprueba
  que los sha256 y bytes del descriptor y del JSON-LD sean los de INDEX.json y los del disco, que los CSV tengan las
  columnas de su esquema, que cada GeoJSON tenga tantos distritos 1..K como dice INDEX.json, que cada GeoJSON pase la puerta geométrica
  (`validar_geojson_publico.py`, M-A6-01) y que los votos cuadren con los distritos. `frictionless validate datapackage.json` sobre el mismo directorio debe salir también sin errores.
  No toca `generar_datos_abiertos.py` ni la P40: trabaja sobre una copia del paquete, no sobre `datos/abiertos/` del árbol
  (que no lleva los GeoJSON). Que el bloque JSON-LD y el descriptor salgan en `datos/abiertos/` de main exige tocar el
  generador y la P40: queda fuera de esta tarea.
USO: python motor/herramientas/paquete_datos_abiertos.py empaquetar DIR [--url-base URL]
     python motor/herramientas/paquete_datos_abiertos.py validar DIR [--exigir-geometria]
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
import validar_geojson_publico as vgp  # noqa: E402  (M-A6-01: la puerta geométrica importa shapely solo al usarla)
import datos_abiertos_votos as dav  # noqa: E402  (M-A6-18: los CSV de votos se generan desde las entradas versionadas)

CSV_VOTOS = (dav.F_VOTOS, dav.F_COMP)  # votos_partido_distrito.csv, composicion_distrito.csv
F_FUENTES = "FUENTES.json"
ESQUEMA_VOTOS = "ddd.datos-abiertos-votos/1.0"
RE_SHA = re.compile(r"[0-9a-f]{64}")
# Fuentes del paquete que ninguna regla de `lf.REGLAS` acredita (M-A1-06): (rol, título, URL). Las URL son las del catálogo de procedencia.
POBLACION_INE = ("población", "Población por sección censal (INE)", "https://www.ine.es/jaxiT3/files/t/csv_bdsc/65034.csv")
VOTOS_OBSERVATORIO = ("resultados", f"Votos por partido de elecciones generales anteriores a {dav.VIGENTE[:4]} (Observatorio Electoral de las Naciones, fuente secundaria no oficial)",
                      "https://nazioenbehatokia.eus/")
SIN_ACREDITAR = "sin acreditar: el repositorio no guarda la licencia de esta fuente"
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


def _elecciones_anteriores(raiz: Path) -> list[str]:
    """Elecciones anteriores a la vigente cuyos votos lleva el `votos/` del paquete en `raiz` (vacío si el paquete no lleva el CSV de votos)."""
    f = raiz / "votos" / dav.F_VOTOS
    if not f.exists():
        return []
    with f.open(encoding="utf-8", newline="") as h:
        return sorted({fila["eleccion"] for fila in csv.DictReader(h)} - {dav.VIGENTE})


def _licencias_fuentes(anteriores=()) -> list[dict]:
    """Las fuentes de las que parte el paquete (M-A1-06), una por rol y proveedor, con la licencia que acredita el repositorio o «sin acreditar».
    Oficiales y acreditadas: resultados (Interior) y secciones (INE). Sin acreditar: la población (INE) y, si `votos/` lleva elecciones anteriores
    a la vigente (`anteriores`, de `_elecciones_anteriores`), esos votos del Observatorio, fuente secundaria. `test_licencias_informe` comprueba
    que coinciden con las filas que `licencias_fuentes.py informe` da al paquete."""
    fuentes = []
    for (patron, texto, fichero, _), rol, titulo, url in zip(
            lf.REGLAS[:2], ("resultados", "secciones"),
            ("Resultados electorales (Ministerio del Interior, Infoelectoral)", "Cartografía digitalizada de secciones censales (INE)"),
            ("https://infoelectoral.interior.gob.es/", "https://www.ine.es/prodyser/cartografia/")):
        fuentes.append({"title": titulo, "path": url, "rol": rol, "license": texto, "acreditada_en": fichero})
    sin_regla = [POBLACION_INE + ("",)]
    if anteriores:
        sin_regla.append(VOTOS_OBSERVATORIO + ("votos de " + ", ".join(f"{e[:4]}-{e[4:]}" for e in anteriores),))
    for rol, titulo, url, nota in sin_regla:
        lic = lf.licencia_de(url)
        ficha = {"title": titulo, "path": url, "rol": rol}
        ficha.update({"license": lic["texto"], "acreditada_en": lic["fuente"]} if lic["estado"] == lf.ACREDITADA else {"license": SIN_ACREDITAR})
        if nota:
            ficha["nota"] = nota
        fuentes.append(ficha)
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
            "sources": _licencias_fuentes(_elecciones_anteriores(raiz)), "contributors": [{"title": idx["atribucion"], "role": "author"}],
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


def registrar_votos(raiz: Path, votos: dict) -> dict:
    """Escribe votos/*.csv y votos/FUENTES.json en `raiz` y devuelve el bloque `votos` que va en su INDEX.json (ruta, sha256, bytes, filas y `fuente_sha256` de cada CSV)."""
    (raiz / "votos").mkdir(exist_ok=True)
    ficheros, fuentes = {}, {}
    for nombre in CSV_VOTOS:
        v = votos[nombre]
        (raiz / "votos" / nombre).write_bytes(v["datos"])
        ficheros[nombre] = {"ruta": f"votos/{nombre}", "sha256": sha(v["datos"]), "bytes": len(v["datos"]), "filas": v["filas"],
                            "fuente_sha256": v["fuente_sha256"], "entradas": len(v["fuentes"])}
        fuentes[nombre] = v["fuentes"]
    lista = (json.dumps(fuentes, ensure_ascii=False, indent=1, sort_keys=True) + "\n").encode("utf-8")
    (raiz / "votos" / F_FUENTES).write_bytes(lista)
    return {"schema": ESQUEMA_VOTOS, "generador": "motor/herramientas/datos_abiertos_votos.py", "numeracion": "1..K", "ficheros": ficheros,
            "fuentes": {"ruta": f"votos/{F_FUENTES}", "sha256": sha(lista)}}


def empaquetar(raiz: Path, votos: dict | None = None, url_base: str = "") -> dict:
    idx = json.loads((raiz / "INDEX.json").read_text(encoding="utf-8"))
    idx["votos"] = registrar_votos(raiz, votos if votos is not None else dav.paquete_votos())  # M-A6-18: generados, no copiados; registrados con ruta, sha256 y fuente
    (raiz / "INDEX.json").write_text(json.dumps(idx, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    shutil.copyfile(ROOT / "motor/herramientas" / "pintar_provincia.py", raiz / "pintar_provincia.py")
    desc = construir_descriptor(raiz, idx, url_base)
    (raiz / "datapackage.json").write_text(json.dumps(desc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    html = (raiz / "index.html").read_text(encoding="utf-8")
    html = RE_LD.sub("", html).replace("</head>", _bloque_ld(construir_jsonld(desc, idx)) + "</head>", 1)
    (raiz / "index.html").write_text(html, encoding="utf-8")
    return desc


def validar_votos(raiz: Path, idx: dict, desc: dict) -> list[str]:
    """Errores del bloque `votos` de INDEX.json: lista cada CSV con sha256 y fuente, y todo cuadra con el disco, el descriptor y votos/FUENTES.json."""
    v = idx.get("votos")
    if not isinstance(v, dict) or not isinstance(v.get("ficheros"), dict):
        return ["INDEX.json sin «votos»: no registra los CSV de votos con su sha256 y su fuente"]
    err: list[str] = []
    rutas_desc = {r.get("path") for r in desc.get("resources", [])}
    try:
        fuentes = json.loads((raiz / v["fuentes"]["ruta"]).read_text(encoding="utf-8"))
        if sha((raiz / v["fuentes"]["ruta"]).read_bytes()) != v["fuentes"].get("sha256"):
            err.append(f"{v['fuentes']['ruta']}: sha256 distinto del de INDEX.json")
    except (OSError, ValueError, KeyError, TypeError):
        fuentes = {}
        err.append(f"INDEX.json: votos/{F_FUENTES} (lista de fuentes) falta o no se lee")
    for nombre in CSV_VOTOS:
        e = v["ficheros"].get(nombre)
        if not isinstance(e, dict):
            err.append(f"INDEX.json no lista votos/{nombre}")
            continue
        f = raiz / str(e.get("ruta", ""))
        if not f.is_file():
            err.append(f"votos/{nombre}: falta en el paquete")
        elif sha(f.read_bytes()) != e.get("sha256"):
            err.append(f"votos/{nombre}: sha256 distinto del de INDEX.json")
        if not RE_SHA.fullmatch(str(e.get("sha256", ""))):
            err.append(f"INDEX.json: votos/{nombre} sin sha256")
        if not RE_SHA.fullmatch(str(e.get("fuente_sha256", ""))):
            err.append(f"INDEX.json: votos/{nombre} sin fuente_sha256")
        elif not fuentes.get(nombre) or dav.digest_fuentes(fuentes[nombre]) != e["fuente_sha256"]:
            err.append(f"INDEX.json: fuente_sha256 de votos/{nombre} no sale de la lista de {F_FUENTES}")
        if e.get("ruta") not in rutas_desc:
            err.append(f"datapackage.json no lista {e.get('ruta')}")
    return err


def _leer_csv(ruta: Path):
    with ruta.open(encoding="utf-8", newline="") as f:
        r = csv.reader(f)
        return next(r, []), list(r)


def validar(raiz: Path, exigir_geometria: bool | None = None, informe: dict | None = None) -> list[str]:
    """Errores del paquete en `raiz` (lista vacía = válido). `informe`, si se pasa, recibe en «geometria» el resultado de la puerta geométrica."""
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
    err += validar_votos(raiz, idx, desc)  # M-A6-18: INDEX.json lista cada CSV de votos con sha256 y fuente; si falta o no cuadra, error
    geo = vgp.validar_paquete(raiz, exigir_shapely=exigir_geometria)  # M-A6-01: validez, vacíos, rango, ids, K > 0 y solapes de cada GeoJSON
    if informe is not None:
        informe["geometria"] = geo
    for t, r in geo["resultados"].items():
        for m in r["errores"]:
            linea = m if m.startswith("shapely") else f"{t}: {m}"  # «sin shapely» es igual en todos los territorios: una sola vez
            if linea not in err:  # el texto de los ids coincide con el de la comprobación de arriba: no se repite
                err.append(linea)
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
    e.add_argument("--url-base", default="")
    v = sub.add_parser("validar")
    v.add_argument("dir", type=Path)
    v.add_argument("--exigir-geometria", action="store_true", help="sin shapely la puerta geométrica falla (también DDD_EXIGIR_GEOMETRIA=1)")
    a = ap.parse_args(argv)
    if a.cmd == "empaquetar":
        d = empaquetar(a.dir, url_base=a.url_base)
        print(f"datapackage.json: {len(d['resources'])} recursos, versión {d['version']}")
        return 0
    informe: dict = {}
    err = validar(a.dir, True if a.exigir_geometria else None, informe)
    for x in err:
        print(f"::error::{x}", file=sys.stderr)
    g = informe.get("geometria")
    if g:  # M-A6-01: los avisos no fallan; el aviso de «sin shapely» es el mismo en todos los territorios y sale una vez
        sin_shapely = any(r["shapely"] is None for r in g["resultados"].values())
        avisado = False
        for t, r in g["resultados"].items():
            for m in r["avisos"]:
                if m.startswith("shapely"):
                    if not avisado:
                        print(f"::warning::{m}", file=sys.stderr)
                    avisado = True
                else:
                    print(f"::warning::{t}: {m}", file=sys.stderr)
        if sin_shapely:
            print(f"puerta geométrica: {g['ficheros']} GeoJSON, {g['distritos']} distritos; sin shapely solo se comprueban estructura, rango, ids y K "
                  f"(validez, vacíos, solapes y huecos NO), {g['segundos']} s")
        else:
            print(f"puerta geométrica: {g['ficheros']} GeoJSON, {g['distritos']} distritos, {g['invalidos']} inválidos, "
                  f"{g['pares_solapados']} pares solapados (≈{g['area_solape_m2']} m²), {g['huecos']} huecos, {g['segundos']} s")
    print("paquete válido" if not err else f"{len(err)} errores")
    return 1 if err else 0


if __name__ == "__main__":
    sys.exit(main())
