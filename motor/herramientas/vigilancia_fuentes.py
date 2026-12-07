#!/usr/bin/env python3
"""Vigilancia de fuentes del INE: compara el paquete territorial nuevo con el que hay en R2.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Vigilancia de fuentes (T-660)
FECHA: 2026-12-02
ESTADO: candidato
QUÉ HACE: T-660 (T-323 + T-347, D-262; amplía D-112/D-117). Compara dos paquetes de fuentes con el formato real que
  escribe `motor/herramientas/adquirir_fuentes_oficiales.py` (`--referencia` = la copia de R2, `--nuevo` = lo que acaba de
  publicar el INE; cada uno, un directorio o un ZIP con `inventario_fuentes.json` en la raíz y los ficheros en
  `materialized/<path>`). De `inventario_fuentes.json` toma
  1. la fuente con `role: target_sectioning` (ZIP con shapefile, CRS obligatorio, campo CUSEC según
     `consumer_contract.fields.section_id`);
  2. la fuente con `role: population` (CSV o ZIP de un CSV; columnas y filtros de `consumer_contract`: `fields` y
     `filters.year_value/sex_total_values/age_total_values`, con los mismos valores por defecto que la adquisición).
  y detecta, con un código propio cada uno:
  - `CUSEC_ANADIDO`: CUSEC que solo está en el paquete nuevo;
  - `CUSEC_QUITADO`: CUSEC que solo está en la referencia;
  - `CUSEC_RECODIFICADO`: un CUSEC quitado y otro añadido con la misma geometría (solape/unión >= `--umbral-recodificacion`,
    0,95 por defecto: un recodificado conserva su polígono, y un 5 % de holgura absorbe el redondeo de coordenadas sin
    confundir una sección con su vecina; las parejas se eligen por solape decreciente, sin depender del orden);
  - `GEOMETRIA_CAMBIADA`: mismo CUSEC cuya diferencia simétrica de áreas, dividida por el área de la referencia, supera
    `--umbral-area` (0,01 por defecto). Las áreas se miden SIEMPRE reproyectadas a `--working-crs` (EPSG:25830 por
    defecto, métrico; un CRS no proyectado se rechaza y un paquete sin CRS para con 56): nunca en grados;
  - `POBLACION_CAMBIADA`: mismo CUSEC (o par recodificado) con distinta población.
  Un cambio solo es aceptable si está declarado en `--declaracion` (JSON, ver DECLARACION_EJEMPLO). Lo no declarado
  PARA con el código de salida 55 (`CAMBIO_FUENTE_NO_DECLARADO`) y un informe legible (texto en stdout; `--informe-json`
  guarda el mismo contenido estructurado). No descarga nada ni escribe en R2: solo lee los dos paquetes.
  Fuera de turno (T-660b, tras T-598b): el enganche a P10.
SALIDAS: 0 sin cambios o todos declarados; 55 cambio no declarado; 56 paquete ilegible o ambiguo (fallo cerrado).
DEPENDENCIAS: geopandas, pyproj y shapely (en operacion/requirements.lock).
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any, Mapping, Sequence

from herramientas.adquirir_fuentes_oficiales import _detect_delimiter, _normalize_section_id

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

WORKING_CRS = "EPSG:25830"
ROL_SECCIONES = "target_sectioning"
ROL_POBLACION = "population"
_VALORES_POBLACION = {
    "section_id": "Secciones", "population": "Total", "year": "Periodo", "sex": "Sexo", "age": "Edad",
    "sex_total_values": ["Total"], "age_total_values": ["Todas las edades"],
}


class PaqueteIlegible(Exception):
    """El paquete no se puede leer sin ambigüedad: se para en vez de comparar a ciegas."""


# --- lectura de paquetes (formato real de adquirir_fuentes_oficiales) -----------------------------------------------

class _Paquete:
    """Directorio o ZIP con `inventario_fuentes.json` y `materialized/<path>`."""

    def __init__(self, ruta: Path):
        self.ruta = Path(ruta)
        self._zip = None
        if self.ruta.is_dir():
            pass
        elif self.ruta.is_file() and zipfile.is_zipfile(self.ruta):
            self._zip = zipfile.ZipFile(self.ruta)
        else:
            raise PaqueteIlegible(f"{ruta}: no es un directorio ni un ZIP")

    def leer(self, nombre: str) -> bytes:
        limpio = PurePosixPath(nombre)
        if limpio.is_absolute() or ".." in limpio.parts:
            raise PaqueteIlegible(f"{self.ruta}: ruta insegura en el inventario: {nombre!r}")
        try:
            if self._zip is not None:
                return self._zip.read(nombre)
            return (self.ruta / nombre).read_bytes()
        except (KeyError, OSError) as exc:
            raise PaqueteIlegible(f"{self.ruta}: falta {nombre}") from exc

    def inventario(self) -> list[dict]:
        try:
            fuentes = json.loads(self.leer("inventario_fuentes.json").decode("utf-8-sig"))["sources"]
        except (ValueError, KeyError, TypeError) as exc:
            raise PaqueteIlegible(f"{self.ruta}: inventario_fuentes.json ilegible ({exc})") from exc
        if not isinstance(fuentes, list):
            raise PaqueteIlegible(f"{self.ruta}: inventario_fuentes.json sin lista de fuentes")
        return [f for f in fuentes if isinstance(f, dict)]

    def fuente(self, rol: str) -> tuple[dict, bytes]:
        candidatas = [f for f in self.inventario() if f.get("role") == rol]
        if len(candidatas) != 1:
            raise PaqueteIlegible(f"{self.ruta}: se esperaba una única fuente con role={rol} y hay {len(candidatas)}")
        fuente = candidatas[0]
        rel = str(fuente.get("path") or "")
        if not rel:
            raise PaqueteIlegible(f"{self.ruta}: la fuente {rol} no declara path")
        return fuente, self.leer("materialized/" + rel.lstrip("/"))


def leer_secciones(fuente: Mapping[str, Any], payload: bytes, origen: str = "", working_crs: str = WORKING_CRS) -> dict[str, Any]:
    """CUSEC → geometría shapely (válida), reproyectada a `working_crs`, de un ZIP con shapefile de secciones."""
    import geopandas as gpd
    from pyproj import CRS

    try:
        crs_trabajo = CRS.from_user_input(working_crs)
    except Exception as exc:
        raise PaqueteIlegible(f"working_crs inválido: {working_crs!r}") from exc
    if not crs_trabajo.is_projected:
        raise PaqueteIlegible(f"working_crs {working_crs!r} no es proyectado: las áreas no se miden en grados")
    campo = str(((fuente.get("consumer_contract") or {}).get("fields") or {}).get("section_id") or "CUSEC")
    try:
        with tempfile.TemporaryDirectory(prefix="ddd_vigilancia_") as td:
            with zipfile.ZipFile(io.BytesIO(payload)) as zf:
                shp = [n for n in zf.namelist() if n.lower().endswith(".shp") and "__macosx/" not in n.lower()]
                if len(shp) != 1:
                    raise PaqueteIlegible(f"{origen}: el ZIP de secciones debe traer un único .shp y trae {len(shp)}")
                for info in zf.infolist():
                    destino = PurePosixPath(info.filename)
                    if destino.is_absolute() or ".." in destino.parts:
                        raise PaqueteIlegible(f"{origen}: ruta insegura en el ZIP de secciones: {info.filename!r}")
                zf.extractall(td)
            gdf = gpd.read_file(Path(td) / shp[0])
    except PaqueteIlegible:
        raise
    except Exception as exc:  # zip corrupto, shapefile ilegible…
        raise PaqueteIlegible(f"{origen}: seccionado ilegible ({exc})") from exc
    if gdf.crs is None:
        raise PaqueteIlegible(f"{origen}: CRS_MISSING: el seccionado no declara CRS")
    if campo not in gdf.columns:
        raise PaqueteIlegible(f"{origen}: el seccionado no tiene el campo {campo!r}")
    if bool(gdf.geometry.isna().any()):
        raise PaqueteIlegible(f"{origen}: el seccionado tiene geometrías nulas")
    gdf = gdf.to_crs(crs_trabajo)
    secciones: dict[str, Any] = {}
    for cusec, geom in zip(gdf[campo], gdf.geometry):
        cusec = _normalize_section_id(cusec)
        if not cusec:
            raise PaqueteIlegible(f"{origen}: sección sin identificador")
        if cusec in secciones:
            raise PaqueteIlegible(f"{origen}: CUSEC duplicado: {cusec}")
        secciones[cusec] = geom if geom.is_valid else geom.buffer(0)
    if not secciones:
        raise PaqueteIlegible(f"{origen}: seccionado sin entidades")
    return secciones


def _entero(texto: str) -> int:
    limpio = re.sub(r"[.\s]", "", texto or "")
    if not limpio.isdigit():
        raise ValueError(f"población no numérica: {texto!r}")
    return int(limpio)


def leer_poblacion(fuente: Mapping[str, Any], payload: bytes, origen: str = "") -> dict[str, int]:
    """CUSEC → población del año del contrato, con el filtro de la adquisición (Periodo, Sexo «Total», Edad «Todas»)."""
    contrato = fuente.get("consumer_contract") or {}
    campos = {**_VALORES_POBLACION, **(contrato.get("fields") or {})}
    filtros = contrato.get("filters") or {}
    anio = filtros.get("year_value", fuente.get("edition"))
    if anio in (None, ""):
        raise PaqueteIlegible(f"{origen}: la fuente de población no declara año (filters.year_value / edition)")
    sexos = [str(x) for x in (filtros.get("sex_total_values") or _VALORES_POBLACION["sex_total_values"])]
    edades = [str(x) for x in (filtros.get("age_total_values") or _VALORES_POBLACION["age_total_values"])]
    try:
        if zipfile.is_zipfile(io.BytesIO(payload)):
            with zipfile.ZipFile(io.BytesIO(payload)) as zf:
                miembros = [n for n in zf.namelist() if not n.endswith("/") and n.lower().endswith((".csv", ".tsv", ".txt"))
                            and "__macosx/" not in n.lower()]
                pedido = str(contrato.get("archive_member") or "")
                if pedido in miembros:
                    miembros = [pedido]
                if len(miembros) != 1:
                    raise PaqueteIlegible(f"{origen}: el ZIP de población debe traer un único CSV y trae {len(miembros)}")
                payload = zf.read(miembros[0])
        texto = payload.decode("utf-8-sig")
        delimitador = _detect_delimiter(texto)
        lector = csv.DictReader(io.StringIO(texto, newline=""), delimiter=delimitador)
        faltan = [campos[k] for k in ("section_id", "population", "year", "sex", "age") if campos[k] not in (lector.fieldnames or [])]
        if faltan:
            raise PaqueteIlegible(f"{origen}: CSV de población sin columnas {faltan}")
        poblacion: dict[str, int] = {}
        for fila in lector:
            if str(fila.get(campos["year"], "")).strip() != str(anio):
                continue
            if str(fila.get(campos["sex"], "")).strip() not in sexos or str(fila.get(campos["age"], "")).strip() not in edades:
                continue
            cusec = _normalize_section_id(fila.get(campos["section_id"]))
            if not cusec:  # fila de nivel nacional, provincial o municipal
                continue
            if cusec in poblacion:
                raise PaqueteIlegible(f"{origen}: población duplicada para {cusec}")
            poblacion[cusec] = _entero(fila[campos["population"]])
    except PaqueteIlegible:
        raise
    except (ValueError, IndexError, KeyError, UnicodeDecodeError, zipfile.BadZipFile) as exc:
        raise PaqueteIlegible(f"{origen}: extracto de población ilegible ({exc})") from exc
    if not poblacion:
        raise PaqueteIlegible(f"{origen}: la población no tiene filas del año {anio}")
    return poblacion


def cargar_paquete(ruta: Path, working_crs: str = WORKING_CRS) -> dict[str, Any]:
    paquete = _Paquete(Path(ruta))
    fuente_geo, bytes_geo = paquete.fuente(ROL_SECCIONES)
    fuente_pob, bytes_pob = paquete.fuente(ROL_POBLACION)
    return {
        "secciones": leer_secciones(fuente_geo, bytes_geo, str(ruta), working_crs),
        "poblacion": leer_poblacion(fuente_pob, bytes_pob, str(ruta)),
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
    # Recodificación: parejas (quitado, añadido) con solape >= umbral, elegidas por solape decreciente (empates por
    # código): el resultado no depende del orden de entrada. El índice espacial evita comparar todos contra todos.
    from shapely.strtree import STRtree

    candidatos: list[tuple[float, str, str]] = []
    if quitados and anadidos:
        arbol = STRtree([nue_geo[a] for a in anadidos])
        for q in quitados:
            for idx in arbol.query(ref_geo[q], predicate="intersects"):
                s = _solape(ref_geo[q], nue_geo[anadidos[int(idx)]])
                if s >= umbral_recodificacion:
                    candidatos.append((s, q, anadidos[int(idx)]))
    pares: dict[str, str] = {}
    libres = set(anadidos)
    for _, q, a in sorted(candidatos, key=lambda t: (-t[0], t[1], t[2])):
        if q not in pares and a in libres:
            pares[q] = a
            libres.discard(a)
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


def vigilar(referencia: Path, nuevo: Path, declaracion: Mapping[str, Any] | None = None, *, working_crs: str = WORKING_CRS,
            **umbrales: float) -> dict[str, Any]:
    return evaluar(comparar(cargar_paquete(referencia, working_crs), cargar_paquete(nuevo, working_crs), **umbrales), declaracion)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--referencia", required=True, type=Path, help="paquete de R2 (directorio o ZIP)")
    ap.add_argument("--nuevo", required=True, type=Path, help="paquete nuevo del INE (directorio o ZIP)")
    ap.add_argument("--declaracion", type=Path, help="JSON con los cambios aceptados (ver DECLARACION_EJEMPLO)")
    ap.add_argument("--umbral-area", type=float, default=UMBRAL_AREA)
    ap.add_argument("--umbral-recodificacion", type=float, default=UMBRAL_RECODIFICACION)
    ap.add_argument("--working-crs", default=WORKING_CRS, help="CRS proyectado en el que se miden las áreas")
    ap.add_argument("--informe-json", type=Path)
    args = ap.parse_args(argv)
    try:
        declaracion = json.loads(args.declaracion.read_text(encoding="utf-8")) if args.declaracion else {}
        informe = vigilar(args.referencia, args.nuevo, declaracion,
                          working_crs=args.working_crs, umbral_area=args.umbral_area,
                          umbral_recodificacion=args.umbral_recodificacion)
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
