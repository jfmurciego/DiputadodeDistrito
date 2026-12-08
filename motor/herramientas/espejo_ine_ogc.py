#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Espejo en un release del repositorio de las fuentes del INE que cortan la conexión: secciones OGC (una por provincia) y padrón 65034.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.3.2
CAMBIOS: 1.3.2 (T-762 5/5, D-293): `cobertura --escribir` deja la tabla en archivo/docs/ESTUDIOS/T683_ESPEJO_INE/TABLA_TERRITORIO_EDICION.md (la carpeta se movió en la PR3 de T-762 y la ruta vieja ya no existe); citas de cabecera a archivo/docs/ y archivo/legacy/. El resto, idéntico.
CAMBIOS: 1.3.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
NOMBRE DE VERSIÓN: Espejo del INE por ediciones de seccionado y tabla de cobertura (T-683c)
FECHA: 2026-12-08
ESTADO: candidato
CAMBIOS: 1.3.0 (T-683c): el índice (schema 1.3) declara además de la edición 2025 las `ediciones_adicionales` (una por release `fuente-ine-ogc-secciones-<edición>`, las 52 provincias, sin padrón); `añadir-edicion` crea la de una edición nueva (todo `sha256: null` = pendiente) y se niega a pisar una ya declarada; `indexar` y `traer` eligen la edición por el `edicion` del MANIFIESTO (o `--edicion`); `cobertura` genera desde `motor/orchestracion/catalogo_procedencia.json` la tabla territorio → edición → provincias → presente en el índice (`--escribir` la deja en archivo/docs/ESTUDIOS/T683_ESPEJO_INE/TABLA_TERRITORIO_EDICION.md, `--exigir-subido` falla mientras haya piezas sin huella) y `ediciones_de_guion` da las ediciones y provincias que deben llevar los guiones. Un hueco (territorio sin edición o provincia sin pieza) es un error.
  1.2.0: UNA función compartida, `huella_normalizada(datos)`: sha256 del JSON canónico (claves ordenadas, números tal como vienen en el texto, sin espacios) SIN la clave de primer nivel `timeStamp`; es la huella con la que se compara cualquier descarga VIVA del OGC con el espejo (adquisición/P10, T-689), porque el INE
  añade un `timeStamp` distinto a cada respuesta. `indexar` la escribe en el índice (`sha256_normalizado`) a partir de los assets del release, sin depender de la serialización de PowerShell. `indexar` copia al índice `comparacion_excluye` (timeStamp) cuando el manifiesto lo anota (regla de determinismo: dos descargas que solo difieren en el valor del timeStamp de primer nivel; se indexa la primera tal cual).
  1.2.0: `indexar` exige además que cada provincia esté COMPLETA (ESPEJO_INCOMPLETO): sin enlace `rel=next` en `links` y con `numberMatched` y `numberReturned` (si vienen) iguales al nº de features recibidas; el guion del Mac pasa a 1.0.2 y el de Windows lo trae desde 1.0.0.
  1.1.0: el espejo se genera con un guion de un solo paso para el Mac del propietario (archivo/docs/ESTUDIOS/T683_ESPEJO_INE/espejo_mac.sh: curl, shasum, gzip y gh; sin repositorio local), que baja las 52
  respuestas OGC (dos veces cada una) y el padrón 65034 vivo, escribe `MANIFIESTO.json` y lo sube al release sin sobrescribir. Esta herramienta queda del lado del repositorio y de la nube, solo con la
  biblioteca estándar: `traer` (baja el release), `indexar` (rellena el índice desde lo traído tras recomprobar cada sha256 contra el MANIFIESTO) y `generar-indice`. Entra el padrón como pieza 53
  (`cpro: padron`, gzip -n de los bytes tal como los sirve el INE, `compresion: gzip`, `contenido_sha256` = sha256 de esos bytes). Se retiran `bajar` y `subir` de la 1.0.0 (solo existió en la PR #1237). 1.0.0: fichero nuevo.
MOTIVO: el geoserver del INE y el padrón dinámico cortan la conexión desde los runners y la nube (nac22, run 46885089168); la adquisición lee primero este espejo con sha256
  (`motor/orchestracion/espejo_ine_ogc_secciones.json`) y solo después el INE (motor/herramientas/adquirir_fuentes_oficiales.py 1.5.0).
ANTERIOR: archivo/legacy/herramientas/espejo_ine_ogc_v1.3.1_20261208.py
ANTERIOR (1.3.1): archivo/legacy/herramientas/espejo_ine_ogc_v1.2.0_20261203.py
QUÉ HACE (el índice solo cambia por PR; el release lo rellena el guion del Mac):
  `traer --salida DIR [--repositorio R]`: baja a DIR todos los assets del release (`gh api`, sin GraphQL).
  `indexar --salida DIR [--indice F]`: comprueba cada fichero de DIR contra `MANIFIESTO.json` y copia sha256, bytes y contenido_sha256 al índice; una huella ya fijada y distinta falla.
  `añadir-edicion --edicion 2023 [--indice F]`: añade al índice la edición (52 URL, huellas null) para que el propietario la suba con el guion; no toca las ya declaradas.
  `cobertura [--escribir] [--exigir-subido]`: tabla territorio → edición → provincias → presente (declarada en el índice y, aparte, subida con huella).
  `indexar`/`traer` aceptan `--edicion` (por defecto la del MANIFIESTO / la principal).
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

ROOT = Path(__file__).resolve().parents[2]
INDICE = ROOT / "motor/orchestracion" / "espejo_ine_ogc_secciones.json"
TABLA = ROOT / "archivo" / "docs" / "ESTUDIOS" / "T683_ESPEJO_INE" / "TABLA_TERRITORIO_EDICION.md"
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


def cargar_indice(ruta: Path = INDICE) -> dict:
    return json.loads(ruta.read_text(encoding="utf-8"))


def ediciones(doc: dict) -> list[dict]:
    """Todas las ediciones del índice: la principal (campos de primer nivel) y las `ediciones_adicionales`; cada una con `edicion`, `release_tag` y `piezas`."""
    principal = {"edicion": doc["edicion"], "release_tag": doc["release_tag"], "piezas": doc["piezas"]}
    return [principal, *doc.get("ediciones_adicionales", [])]


def _edicion_de(doc: dict, edicion: int) -> dict:
    for e in ediciones(doc):
        if e["edicion"] == edicion:
            return e
    raise SystemExit(f"INDICE_SIN_EDICION {edicion}: el índice declara {[e['edicion'] for e in ediciones(doc)]}")


def _piezas_provincias(edicion: int) -> list[dict]:
    """Solo en el repositorio (necesita las dependencias del motor): las 52 URL salen de la misma función que usa la adquisición."""
    if str(ROOT / "motor") not in sys.path:
        sys.path.insert(0, str(ROOT / "motor"))
    from herramientas import adquirir_fuentes_oficiales as aq
    catalogo = aq.load_yaml(ROOT / "datos/fuentes" / "catalogo_oficial.yaml")
    urls = aq._source_urls(catalogo["sources"]["secciones_censales"], edicion, [{"code": c} for c in PROVINCIAS])
    return [{"cpro": c, "asset": f"secciones_{edicion}_{c}.geojson", "url": u, "sha256": None, "sha256_normalizado": None, "bytes": None} for c, u in zip(PROVINCIAS, urls)]


def anadir_edicion(edicion: int, indice: Path = INDICE) -> None:
    """Declara en el índice una edición nueva (52 provincias, sin huellas). Una edición ya declarada no se toca."""
    doc = cargar_indice(indice)
    if edicion in {e["edicion"] for e in ediciones(doc)}:
        raise SystemExit(f"INDICE_YA_DECLARA {edicion}: no se pisa")
    doc["schema"] = "ddd-espejo-ine-ogc/1.3"
    doc.setdefault("ediciones_adicionales", []).append({"edicion": edicion, "release_tag": f"fuente-ine-ogc-secciones-{edicion}", "piezas": _piezas_provincias(edicion)})
    doc["ediciones_adicionales"].sort(key=lambda e: e["edicion"])
    indice.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _provincias_de_territorios() -> dict[str, list[str]]:
    """Provincias de cada territorio canónico (aut* del catálogo de territorios; nac* de sus pilotos): de ficheros del repositorio, nunca de memoria."""
    import yaml
    cat = yaml.safe_load((ROOT / "motor/configuracion" / "catalogo_territorios_espana_2025.yaml").read_text(encoding="utf-8"))
    return {t["territory_id"]: [str(c).zfill(2) for c in t["province_codes"]] for t in cat["territories"] + cat.get("pilot_territories", [])}


def cobertura(catalogo: Path | None = None, indice: Path = INDICE) -> list[dict]:
    """Tabla territorio → edición de seccionado → provincias → presente. `catalogo` = motor/orchestracion/catalogo_procedencia.json (`section_year` de cada territorio; el id viejo y el nuevo
    de un mismo territorio deben dar la misma edición). Una fila: territorio, edicion, provincias, declarada (todas las provincias tienen pieza en el índice de esa edición),
    subida (todas con sha256) y huecos (provincias sin pieza; todas si la edición no está en el índice)."""
    if str(ROOT / "motor") not in sys.path:
        sys.path.insert(0, str(ROOT / "motor"))
    from ddd_core import territorio_ids as ti
    catalogo = catalogo or ROOT / "motor/orchestracion" / "catalogo_procedencia.json"
    territorios = json.loads(catalogo.read_text(encoding="utf-8"))["territorios"]
    provincias = _provincias_de_territorios()
    por_tid: dict[str, int] = {}
    for tid, ficha in territorios.items():
        canon = ti.resolver_id(tid)
        anio = int(ficha["fuente_territorial"]["section_year"])
        if por_tid.setdefault(canon, anio) != anio:
            raise SystemExit(f"EDICION_CONTRADICTORIA {canon}: {tid} declara {anio} y otro id del mismo territorio {por_tid[canon]}")
    doc = cargar_indice(indice)
    en_indice = {e["edicion"]: {p["cpro"]: p for p in e["piezas"]} for e in ediciones(doc)}
    filas = []
    for canon in sorted(por_tid):
        if canon not in provincias:
            raise SystemExit(f"TERRITORIO_SIN_PROVINCIAS {canon}")
        anio = por_tid[canon]
        piezas = en_indice.get(anio, {})
        huecos = [c for c in provincias[canon] if c not in piezas]
        filas.append({"territorio": canon, "edicion": anio, "provincias": provincias[canon], "declarada": not huecos,
                      "subida": not huecos and all(piezas[c].get("sha256") for c in provincias[canon]), "huecos": huecos})
    return filas


def ediciones_de_guion(filas: list[dict]) -> dict[int, list[str]]:
    """Ediciones que algún territorio usa y las provincias que cada una necesita (los guiones bajan las 52 de cada edición: esta tabla es lo que prueba que cubren lo necesario)."""
    res: dict[int, set[str]] = {}
    for f in filas:
        res.setdefault(f["edicion"], set()).update(f["provincias"])
    return {a: sorted(v) for a, v in sorted(res.items())}


def tabla_markdown(filas: list[dict]) -> str:
    resumen: dict[int, int] = {}
    for f in filas:
        resumen[f["edicion"]] = resumen.get(f["edicion"], 0) + 1
    l = ["<!-- Generada por `python herramientas/espejo_ine_ogc.py cobertura --escribir` desde orchestracion/catalogo_procedencia.json (section_year) y orchestracion/espejo_ine_ogc_secciones.json; no se edita a mano. -->",
         "# Espejo del INE: territorio → edición de seccionado (T-683c)", "",
         "Resumen (territorios canónicos por edición): " + ", ".join(f"{a}: {n}" for a, n in sorted(resumen.items())) + f"; total {len(filas)}.", "",
         "«Declarada» = el índice declara la pieza de cada provincia del territorio en el release de esa edición. Si falta alguna, la fila dice HUECO y el test falla.", "",
         "| Territorio | Edición | Provincias | En el índice |", "|---|---|---|---|"]
    for f in filas:
        l.append(f"| {f['territorio']} | {f['edicion']} | {' '.join(f['provincias'])} | {'sí' if f['declarada'] else 'HUECO ' + ' '.join(f['huecos'])} |")
    return "\n".join(l) + "\n"


def generar_indice(edicion: int) -> dict:
    """Índice de una sola edición (la principal): 52 provincias y el padrón."""
    piezas = _piezas_provincias(edicion)
    piezas.append({"cpro": "padron", "asset": ASSET_PADRON, "url": URL_PADRON, "compresion": "gzip", "sha256": None, "bytes": None, "contenido_sha256": None})
    return {
        "schema": "ddd-espejo-ine-ogc/1.3",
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


def indexar(salida: Path, indice: Path = INDICE, edicion: int | None = None) -> int:
    manifiesto = _comprobar_ficheros(salida)
    doc = cargar_indice(indice)
    edicion = int(edicion if edicion is not None else manifiesto.get("edicion", doc["edicion"]))
    if manifiesto.get("edicion") is not None and int(manifiesto["edicion"]) != edicion:
        raise SystemExit(f"MANIFIESTO_OTRA_EDICION: el manifiesto es de {manifiesto['edicion']} y se pide {edicion}")
    por_asset = {p["asset"]: p for p in _edicion_de(doc, edicion)["piezas"]}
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
    if edicion == doc["edicion"]:
        doc["descargado_en"] = manifiesto["descargado_en"]
    else:
        _edicion_de(doc, edicion)["descargado_en"] = manifiesto["descargado_en"]
    indice.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return len(manifiesto["piezas"])


def _gh(args: list[str], entrada: Path | None = None) -> str:
    comando = ["gh", "api", *args] + (["--input", str(entrada)] if entrada else [])
    return subprocess.run(comando, check=True, capture_output=True, text=True).stdout


def _gh_a_fichero(args: list[str], destino: Path) -> None:
    with open(destino, "wb") as fh:
        subprocess.run(["gh", "api", "-H", "Accept: application/octet-stream", *args], check=True, stdout=fh)


def traer(salida: Path, repositorio: str = REPOSITORIO, indice: Path = INDICE, gh=_gh, gh_fichero=_gh_a_fichero, edicion: int | None = None) -> int:
    doc = cargar_indice(indice)
    tag = _edicion_de(doc, int(edicion if edicion is not None else doc["edicion"]))["release_tag"]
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
        p.add_argument("--edicion", type=int, default=None)
        if nombre == "traer":
            p.add_argument("--repositorio", default=REPOSITORIO)
    g = sub.add_parser("generar-indice")
    g.add_argument("--edicion", type=int, required=True)
    g.add_argument("--indice", type=Path, default=INDICE)
    n = sub.add_parser("añadir-edicion")
    n.add_argument("--edicion", type=int, required=True)
    n.add_argument("--indice", type=Path, default=INDICE)
    c = sub.add_parser("cobertura")
    c.add_argument("--indice", type=Path, default=INDICE)
    c.add_argument("--escribir", action="store_true")
    c.add_argument("--exigir-subido", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "indexar":
        print(f"indexadas {indexar(a.salida, a.indice, a.edicion)} piezas")
    elif a.cmd == "traer":
        print(f"traídos {traer(a.salida, a.repositorio, a.indice, edicion=a.edicion)} ficheros")
    elif a.cmd == "añadir-edicion":
        anadir_edicion(a.edicion, a.indice)
    elif a.cmd == "cobertura":
        filas = cobertura(indice=a.indice)
        if a.escribir:
            TABLA.write_text(tabla_markdown(filas), encoding="utf-8")
        huecos = [f for f in filas if not f["declarada"]]
        sin_subir = [f for f in filas if not f["subida"]]
        print(f"{len(filas)} territorios; ediciones {sorted({f['edicion'] for f in filas})}; huecos {len(huecos)}; sin subir {len(sin_subir)}")
        for f in huecos:
            print(f"HUECO {f['territorio']} {f['edicion']}: provincias {' '.join(f['huecos'])}")
        return 1 if huecos or (a.exigir_subido and sin_subir) else 0
    else:
        a.indice.write_text(json.dumps(generar_indice(a.edicion), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
