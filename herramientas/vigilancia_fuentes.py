#!/usr/bin/env python3
"""Vigilancia de fuentes del INE: compara el paquete territorial nuevo con el que hay en R2.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Vigilancia de fuentes (T-660)
FECHA: 2026-12-02
ESTADO: candidato
QUÉ HACE: T-660 (T-323 + T-347, D-262; amplía D-112/D-117). Compara dos paquetes de fuentes (directorio o ZIP):
  `--referencia` (la copia de R2) y `--nuevo` (lo que acaba de publicar el INE). De cada uno lee
  1. las secciones censales (`secciones_censales_*.geojson`, propiedad `CUSEC`, polígonos o multipolígonos);
  2. el extracto de población (`65034.csv`: columnas `Secciones` y `Total` con Sexo «Total» y Edad «Todas las edades»,
     o un CSV con `CUSEC` y una columna `POB_*`/`Total`).
  y detecta, con un código propio cada uno:
  - `CUSEC_ANADIDO`: CUSEC que solo está en el paquete nuevo;
  - `CUSEC_QUITADO`: CUSEC que solo está en la referencia;
  - `CUSEC_RECODIFICADO`: un CUSEC quitado y otro añadido con la misma geometría (solape/unión >= `--umbral-recodificacion`);
  - `GEOMETRIA_CAMBIADA`: mismo CUSEC cuya diferencia simétrica de áreas, dividida por el área de la referencia, supera
    `--umbral-area` (por defecto 0,01; el área se mide en grados, vale como cociente);
  - `POBLACION_CAMBIADA`: mismo CUSEC (o par recodificado) con distinta población.
  Un cambio solo es aceptable si está declarado en `--declaracion` (JSON, ver DECLARACION_EJEMPLO). Lo no declarado
  PARA con el código de salida 55 (`CAMBIO_FUENTE_NO_DECLARADO`) y un informe legible (texto en stdout; `--informe-json`
  guarda el mismo contenido estructurado). No descarga nada ni escribe en R2: solo lee los dos paquetes.
  Fuera de turno (T-660b, tras T-598b): el enganche a P10.
SALIDAS: 0 sin cambios o todos declarados; 55 cambio no declarado; 56 paquete ilegible o ambiguo (fallo cerrado).
DEPENDENCIAS: shapely (ya en requirements.lock).
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any, Mapping, Sequence

EXIT_OK = 0
EXIT_NO_DECLARADO = 55
EXIT_PAQUETE = 56

CAMBIO_FUENTE_NO_DECLARADO = "CAMBIO_FUENTE_NO_DECLARADO"
PAQUETE_ILEGIBLE = "PAQUETE_ILEGIBLE"
CUSEC_ANADIDO = "CUSEC_ANADIDO"
CUSEC_QUITADO = "CUSEC_QUITADO"
CUSEC_RECODIFICADO = "CUSEC_RECODIFICADO"
GEOMETRIA_CAMBIADA = "GEOMETRIA_CAMBIADA"
POBLACION_CAMBIADA = "POBLACION_CAMBIADA"

UMBRAL_AREA = 0.01
UMBRAL_RECODIFICACION = 0.95

DECLARACION_EJEMPLO = {
    "schema": "ddd.vigilancia-fuentes-declaracion/1",
    "cusec_anadidos": ["0100101009"],
    "cusec_quitados": ["0100101002"],
    "recodificados": {"0100101003": "0100101030"},
    "geometrias": ["0100101004"],
    "poblacion": ["0100101005"],
}

_CUSEC = re.compile(r"\d{10}")
_GEOJSON = re.compile(r"(^|/)secciones_censales[^/]*\.geojson$", re.IGNORECASE)
_POBLACION = re.compile(r"(^|/)65034[^/]*\.csv$", re.IGNORECASE)


class PaqueteIlegible(Exception):
    """El paquete no se puede leer sin ambigüedad: se para en vez de comparar a ciegas."""


# --- lectura de paquetes -------------------------------------------------------------------------------------------

def _miembros(ruta: Path) -> dict[str, bytes]:
    """Nombre relativo (con «/») → bytes de los ficheros candidatos de un directorio o ZIP."""
    ruta = Path(ruta)
    candidatos: dict[str, bytes] = {}
    if ruta.is_dir():
        for fichero in sorted(p for p in ruta.rglob("*") if p.is_file()):
            nombre = fichero.relative_to(ruta).as_posix()
            if _GEOJSON.search(nombre) or _POBLACION.search(nombre):
                candidatos[nombre] = fichero.read_bytes()
    elif ruta.is_file() and zipfile.is_zipfile(ruta):
        with zipfile.ZipFile(ruta) as zf:
            for nombre in sorted(zf.namelist()):
                limpio = PurePosixPath(nombre)
                if nombre.endswith("/") or limpio.is_absolute() or ".." in limpio.parts or "__MACOSX" in limpio.parts:
                    continue
                if _GEOJSON.search(nombre) or _POBLACION.search(nombre):
                    candidatos[nombre] = zf.read(nombre)
    else:
        raise PaqueteIlegible(f"{ruta}: no es un directorio ni un ZIP")
    return candidatos


def _unico(candidatos: Mapping[str, bytes], patron: re.Pattern, que: str, ruta: Path) -> bytes:
    nombres = [n for n in candidatos if patron.search(n)]
    if len(nombres) != 1:
        raise PaqueteIlegible(f"{ruta}: se esperaba un único {que} y hay {len(nombres)}: {nombres}")
    return candidatos[nombres[0]]


def leer_secciones(payload: bytes, origen: str = "") -> dict[str, Any]:
    """CUSEC → geometría shapely (válida) de un GeoJSON de secciones censales."""
    from shapely.geometry import shape

    try:
        doc = json.loads(payload.decode("utf-8-sig"))
        features = doc["features"]
    except (ValueError, KeyError, TypeError) as exc:
        raise PaqueteIlegible(f"{origen}: GeoJSON de secciones ilegible ({exc})") from exc
    secciones: dict[str, Any] = {}
    for feature in features:
        props = feature.get("properties") or {}
        cusec = str(props.get("CUSEC") or "").strip()
        if not _CUSEC.fullmatch(cusec):
            raise PaqueteIlegible(f"{origen}: CUSEC inválido o ausente: {cusec!r}")
        if cusec in secciones:
            raise PaqueteIlegible(f"{origen}: CUSEC duplicado: {cusec}")
        try:
            geom = shape(feature["geometry"])
        except Exception as exc:  # shapely lanza varios tipos
            raise PaqueteIlegible(f"{origen}: geometría ilegible en {cusec} ({exc})") from exc
        if not geom.is_valid:
            geom = geom.buffer(0)
        secciones[cusec] = geom
    if not secciones:
        raise PaqueteIlegible(f"{origen}: GeoJSON de secciones sin entidades")
    return secciones


def _entero(texto: str) -> int:
    limpio = re.sub(r"[.\s]", "", texto or "")
    if not limpio.isdigit():
        raise ValueError(f"población no numérica: {texto!r}")
    return int(limpio)


def leer_poblacion(payload: bytes, origen: str = "") -> dict[str, int]:
    """CUSEC → población de un extracto 65034 (Secciones/Total) o de un CSV CUSEC/POB_*."""
    try:
        texto = payload.decode("utf-8-sig")
        primera = texto.splitlines()[0]
        delimitador = max((";", "\t", ","), key=primera.count)
        lector = csv.DictReader(io.StringIO(texto, newline=""), delimiter=delimitador)
        columnas = lector.fieldnames or []
        poblacion: dict[str, int] = {}
        if "Secciones" in columnas:
            for fila in lector:
                if fila.get("Sexo", "Total") != "Total" or fila.get("Edad", "Todas las edades") != "Todas las edades":
                    continue
                m = re.match(r"\s*(\d{10})\b", fila["Secciones"])
                if not m:
                    continue
                cusec = m.group(1)
                if cusec in poblacion:
                    raise PaqueteIlegible(f"{origen}: población duplicada para {cusec}")
                poblacion[cusec] = _entero(fila["Total"])
        elif "CUSEC" in columnas:
            col = next((c for c in columnas if c.startswith("POB_") or c == "Total"), None)
            if col is None:
                raise PaqueteIlegible(f"{origen}: CSV de población sin columna POB_*/Total")
            for fila in lector:
                cusec = fila["CUSEC"].strip()
                if cusec in poblacion:
                    raise PaqueteIlegible(f"{origen}: población duplicada para {cusec}")
                poblacion[cusec] = _entero(fila[col])
        else:
            raise PaqueteIlegible(f"{origen}: CSV de población sin columnas Secciones/Total ni CUSEC")
    except PaqueteIlegible:
        raise
    except (ValueError, IndexError, KeyError, UnicodeDecodeError) as exc:
        raise PaqueteIlegible(f"{origen}: extracto de población ilegible ({exc})") from exc
    if not poblacion:
        raise PaqueteIlegible(f"{origen}: extracto de población sin filas utilizables")
    return poblacion


def cargar_paquete(ruta: Path) -> dict[str, Any]:
    candidatos = _miembros(Path(ruta))
    return {
        "secciones": leer_secciones(_unico(candidatos, _GEOJSON, "GeoJSON de secciones", Path(ruta)), str(ruta)),
        "poblacion": leer_poblacion(_unico(candidatos, _POBLACION, "extracto de población 65034", Path(ruta)), str(ruta)),
    }


# --- comparación ---------------------------------------------------------------------------------------------------

def _solape(a: Any, b: Any) -> float:
    union = a.union(b).area
    return a.intersection(b).area / union if union else 0.0


def comparar(
    referencia: Mapping[str, Any],
    nuevo: Mapping[str, Any],
    *,
    umbral_area: float = UMBRAL_AREA,
    umbral_recodificacion: float = UMBRAL_RECODIFICACION,
) -> list[dict[str, Any]]:
    """Lista de cambios `{codigo, cusec, ...}`; vacía si los paquetes son equivalentes."""
    ref_geo, nue_geo = referencia["secciones"], nuevo["secciones"]
    ref_pob, nue_pob = referencia["poblacion"], nuevo["poblacion"]
    cambios: list[dict[str, Any]] = []

    anadidos = sorted(set(nue_geo) - set(ref_geo))
    quitados = sorted(set(ref_geo) - set(nue_geo))
    # Recodificación: cada quitado se empareja con el añadido de mayor solape (si llega al umbral); uno a uno.
    pares: dict[str, str] = {}
    libres = set(anadidos)
    for q in quitados:
        mejor, mejor_solape = None, 0.0
        for a in sorted(libres):
            s = _solape(ref_geo[q], nue_geo[a])
            if s > mejor_solape:
                mejor, mejor_solape = a, s
        if mejor is not None and mejor_solape >= umbral_recodificacion:
            pares[q] = mejor
            libres.discard(mejor)
    for q, a in sorted(pares.items()):
        cambios.append({"codigo": CUSEC_RECODIFICADO, "cusec": q, "nuevo": a})
    for q in quitados:
        if q not in pares:
            cambios.append({"codigo": CUSEC_QUITADO, "cusec": q})
    for a in sorted(libres):
        cambios.append({"codigo": CUSEC_ANADIDO, "cusec": a})

    for cusec in sorted(set(ref_geo) & set(nue_geo)):
        base = ref_geo[cusec].area
        diferencia = ref_geo[cusec].symmetric_difference(nue_geo[cusec]).area
        relativa = diferencia / base if base else (0.0 if not diferencia else float("inf"))
        if relativa > umbral_area:
            cambios.append({"codigo": GEOMETRIA_CAMBIADA, "cusec": cusec, "diferencia_relativa": round(relativa, 6)})

    equivalentes = {c: c for c in set(ref_geo) & set(nue_geo)} | pares
    for viejo, actual in sorted(equivalentes.items()):
        antes, despues = ref_pob.get(viejo), nue_pob.get(actual)
        if antes != despues:
            cambios.append({"codigo": POBLACION_CAMBIADA, "cusec": actual, "antes": antes, "despues": despues})
    # Población de CUSEC que no está en las geometrías (extracto incoherente con sus secciones): también es cambio.
    for cusec in sorted((set(ref_pob) ^ set(nue_pob)) - set(ref_geo) - set(nue_geo)):
        cambios.append({"codigo": POBLACION_CAMBIADA, "cusec": cusec, "antes": ref_pob.get(cusec), "despues": nue_pob.get(cusec)})
    return cambios


def _declarado(cambio: Mapping[str, Any], declaracion: Mapping[str, Any]) -> bool:
    codigo, cusec = cambio["codigo"], cambio["cusec"]
    if codigo == CUSEC_ANADIDO:
        return cusec in declaracion.get("cusec_anadidos", [])
    if codigo == CUSEC_QUITADO:
        return cusec in declaracion.get("cusec_quitados", [])
    if codigo == CUSEC_RECODIFICADO:
        return declaracion.get("recodificados", {}).get(cusec) == cambio["nuevo"]
    if codigo == GEOMETRIA_CAMBIADA:
        return cusec in declaracion.get("geometrias", [])
    if codigo == POBLACION_CAMBIADA:
        return cusec in declaracion.get("poblacion", [])
    return False


def evaluar(cambios: Sequence[Mapping[str, Any]], declaracion: Mapping[str, Any] | None) -> dict[str, Any]:
    declaracion = declaracion or {}
    no_declarados = [dict(c) for c in cambios if not _declarado(c, declaracion)]
    declarados = [dict(c) for c in cambios if _declarado(c, declaracion)]
    return {
        "schema": "ddd.vigilancia-fuentes-informe/1",
        "resultado": CAMBIO_FUENTE_NO_DECLARADO if no_declarados else "SIN_CAMBIOS_NO_DECLARADOS",
        "salida": EXIT_NO_DECLARADO if no_declarados else EXIT_OK,
        "no_declarados": no_declarados,
        "declarados": declarados,
    }


def _linea(c: Mapping[str, Any]) -> str:
    detalle = {
        CUSEC_ANADIDO: "solo está en el paquete nuevo",
        CUSEC_QUITADO: "solo está en la referencia de R2",
        CUSEC_RECODIFICADO: f"pasa a {c.get('nuevo')} con la misma geometría",
        GEOMETRIA_CAMBIADA: f"la geometría difiere un {c.get('diferencia_relativa', 0) * 100:.2f} % de su área",
        POBLACION_CAMBIADA: f"población {c.get('antes')} → {c.get('despues')}",
    }[c["codigo"]]
    return f"  {c['codigo']:<20} {c['cusec']}  {detalle}"


def informe_legible(informe: Mapping[str, Any]) -> str:
    lineas = []
    if informe["no_declarados"]:
        lineas.append(f"{CAMBIO_FUENTE_NO_DECLARADO}: el INE cambió {len(informe['no_declarados'])} cosa(s) que nadie ha declarado.")
        lineas += [_linea(c) for c in informe["no_declarados"]]
        lineas.append("Qué hacer: revisar el cambio y, si se acepta, declararlo (--declaracion) antes de relanzar. No se sigue.")
    else:
        lineas.append("Sin cambios no declarados entre la referencia de R2 y el paquete nuevo.")
    if informe["declarados"]:
        lineas.append(f"Cambios declarados ({len(informe['declarados'])}):")
        lineas += [_linea(c) for c in informe["declarados"]]
    return "\n".join(lineas)


def vigilar(referencia: Path, nuevo: Path, declaracion: Mapping[str, Any] | None = None, **umbrales: float) -> dict[str, Any]:
    return evaluar(comparar(cargar_paquete(referencia), cargar_paquete(nuevo), **umbrales), declaracion)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--referencia", required=True, type=Path, help="paquete de R2 (directorio o ZIP)")
    ap.add_argument("--nuevo", required=True, type=Path, help="paquete nuevo del INE (directorio o ZIP)")
    ap.add_argument("--declaracion", type=Path, help="JSON con los cambios aceptados (ver DECLARACION_EJEMPLO)")
    ap.add_argument("--umbral-area", type=float, default=UMBRAL_AREA)
    ap.add_argument("--umbral-recodificacion", type=float, default=UMBRAL_RECODIFICACION)
    ap.add_argument("--informe-json", type=Path)
    args = ap.parse_args(argv)
    try:
        declaracion = json.loads(args.declaracion.read_text(encoding="utf-8")) if args.declaracion else {}
        informe = vigilar(args.referencia, args.nuevo, declaracion,
                          umbral_area=args.umbral_area, umbral_recodificacion=args.umbral_recodificacion)
    except (PaqueteIlegible, OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"::error::{PAQUETE_ILEGIBLE}: {exc}")
        return EXIT_PAQUETE
    if args.informe_json:
        args.informe_json.write_text(json.dumps(informe, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(informe_legible(informe))
    if informe["salida"]:
        print(f"::error::{CAMBIO_FUENTE_NO_DECLARADO}")
    return informe["salida"]


if __name__ == "__main__":
    sys.exit(main())
