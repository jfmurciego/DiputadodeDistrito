#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
Módulo 01 — Preparar base territorial
VERSIÓN: 7.4.1
NOMBRE DE VERSIÓN: Informe escrito de forma atómica (sobre ZIP determinista, source_baseline y clave estricta)
FECHA: 2026-12-18
QUÉ HACE: integra cartografía y población oficial bloqueando ausencias, duplicados normalizados, valores inválidos y geometría/CRS no acreditados.
POR QUÉ ES SEPARADO: es la base estable, costosa y cacheable de todos los módulos posteriores.
ESTADO: candidato multi-territorio — frontera territorial estricta.
CAMBIOS: 7.4.1 (auditoría P33; M-A2-08) — el informe se escribe a `<salida>.tmp` y se mueve con `os.replace`
  (`ddd_core.escritura_atomica`), como ya hacía `write_geojson` con el ZIP: una excepción a mitad de la escritura no deja un informe
  parcial ni pisa el anterior. Mismos bytes que 7.4.0 salvo `version`.
  7.4.0 (auditoría P12; M-A2-01, -03, -09, -11) — (1) el ZIP del GeoJSON es determinista (miembro con fecha 1980-01-01,
  DEFLATE nivel 6, atributos fijos, escritura a .tmp + os.replace) y el informe trae `geojson_sha256` y `geojson_member`; (2) tras unir
  la población se compara nº de secciones y población con `validation.source_baseline` y para con BASELINE_MISMATCH si difiere
  (sin baseline declarado: aviso y «baseline no declarado» en el informe, sin parar); (3) la clave de sección exige 10 dígitos
  (SECTION_ID_INVALID); el relleno de ceros solo vale en columnas numéricas del seccionado y `strict=False` devuelve el
  comportamiento anterior; (4) el informe lleva `population_field_year`. El GeoJSON interno y los totales no cambian.
  7.3.1 (T-714) — la muestra de 4096 bytes con la que se detecta el separador de la población se decodifica
  con `ddd_core.lectura_texto.leer_muestra` (incremental y estricta): un carácter multibyte partido por el byte 4096
  ya no da UnicodeDecodeError; un fichero en otra codificación sigue parando. Mismo texto de muestra en todo fichero
  que 7.3.0 aceptaba: la salida no cambia.
  7.3.0 (T-666c) — una sección de la población sin geometría ya no para con POPULATION_WITHOUT_GEOMETRY sin
  más: pasa por `deslinde.entradas.reconciliar_codigos` (ENTRADA_CODIGO_CAMBIADO). Solo se renombra con una fila 1:1
  de la tabla oficial de equivalencias que declare el contrato (`tabla_equivalencias_secciones` de M01: json con
  fuentes y sha256, columna de origen y de destino); sin tabla, sin fila 1:1, con destino sin geometría o con dos
  poblaciones en un destino, para con el código. El informe lista los renombrados. Sin secciones huérfanas (todos los
  contratos de hoy) la salida no cambia.
  7.2.0 — hace efectivo require_non_null_population, conserva cero explícito y elimina pérdidas silenciosas de población y geometría.
MOTIVO: 7.4.1 — la auditoría del 18-12 (M-A2-08) pidió que ninguna salida de M01-M03 pueda quedar a medias; el ZIP ya lo cumplía.
  7.4.0 — la auditoría del 18-12 midió que dos ejecuciones idénticas daban un ZIP distinto con el mismo GeoJSON (la fecha del
  fichero temporal entraba en el contenedor), que M01 no cerraba el lazo con `source_baseline` hasta el pre-M04 y que el normalizador
  recortaba (`'04001010011'`) o rellenaba (`'040010100'`) claves de otra sección.
  7.3.1 — Toledo (nac45) paraba en M01 (run 47096278205): «sección» partida en los bytes 4092-4096 del recorte.
  7.3.0 — D-266 punto 1 y D-275: cada defecto de entrada con un código y una sola regla declarada que lo repara
  o que para (T-666b dejó la función en Deslinde 1.5 sin conectar para invalidar la preparación una sola vez).
  7.2.0 — impedir que datos territoriales incompletos o inválidos avancen a grafo, consolidación o validación.
ANTERIOR: archivo/legacy/modulo01/01_preparar_base_territorial_v7.4.0_20261218.py
"""
from __future__ import annotations

import argparse
import atexit
import hashlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

import geopandas as gpd
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

_DESLINDE = PROJECT_ROOT / "paquetes" / "deslinde" / "src"
if str(_DESLINDE) not in sys.path:
    sys.path.insert(0, str(_DESLINDE))

from deslinde import entradas as E  # noqa: E402  (ENTRADA_CODIGO_CAMBIADO, T-666c)
from ddd_core.comarcas import attach_comarcas as attach_comarcas_by_municipality
from ddd_core.lectura_texto import leer_muestra
from ddd_core.config import load_params_yaml, module_cfg, require
from ddd_core.escritura_atomica import escribir_texto_atomico
from ddd_core.territorial_validation import (
    TerritorialDataError,
    normalized_unique_keys,
    strict_population_series,
    validate_geodataframe,
)


SECTION_KEY_LEN = 10


def normalize_section_key(x, *, strict=True, numeric=False):
    """Clave de sección de 10 dígitos, o None si `x` no la contiene.

    Extrae la secuencia de 10 dígitos de la cadena (también la del formato del padrón INE, «4200101001 Abejar sección
    01001»). Estricto (por defecto): con otra longitud no hay clave (None; quien llama para con SECTION_ID_INVALID); no se
    recorta ni se rellena. `numeric=True` es para una columna numérica del seccionado (el cero inicial se pierde al
    guardarla como entero): solo ahí se rellena con ceros hasta 10 dígitos; nunca se recorta. `strict=False` restituye el
    comportamiento anterior a 7.4.0 (recorta a 10 y rellena con ceros) para herramientas ajenas a producción."""
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return None
    if numeric:
        if isinstance(x, (bool, str, bytes)):
            return None
        try:
            valor = float(x)
        except (TypeError, ValueError):
            return None
        if not valor.is_integer() or valor < 0:
            return None
        digits = str(int(x) if hasattr(x, "__index__") else int(valor))
        return digits.zfill(SECTION_KEY_LEN) if len(digits) <= SECTION_KEY_LEN else None
    s = str(x).strip()
    exact = re.search(r"(?<!\d)(\d{10})(?!\d)", s)
    if exact:
        return exact.group(1)
    digits = re.sub(r"\D+", "", s)
    if len(digits) == SECTION_KEY_LEN:
        return digits
    if not strict:
        if len(digits) > SECTION_KEY_LEN:
            return digits[:SECTION_KEY_LEN]
        if digits:
            return digits.zfill(SECTION_KEY_LEN)
    return None


def _first_member_with_ext(z, exts):
    for name in z.namelist():
        if (
            not name.endswith("/")
            and name.lower().endswith(tuple(e.lower() for e in exts))
            and not name.lower().endswith((".sbn", ".sbx"))
        ):
            return name
    return None


def _extract_shapefile_family(zip_path, shp_member):
    tmpdir = Path(tempfile.mkdtemp(prefix="ddd_seccionado_"))
    atexit.register(lambda: shutil.rmtree(tmpdir, ignore_errors=True))
    base = shp_member.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    folder = shp_member.rsplit("/", 1)[0] if "/" in shp_member else ""
    exts = {".shp", ".shx", ".dbf", ".prj", ".cpg", ".sbn", ".sbx"}
    with zipfile.ZipFile(zip_path, "r") as z:
        for m in z.namelist():
            name = m.rsplit("/", 1)[-1]
            if (
                not m.endswith("/")
                and (not folder or m.startswith(folder + "/"))
                and name.startswith(base + ".")
                and ("." + name.rsplit(".", 1)[-1].lower()) in exts
            ):
                z.extract(m, path=tmpdir)
    shp = tmpdir / (folder if folder else "") / (base + ".shp")
    if not shp.exists():
        raise FileNotFoundError(f"No se encontró shapefile extraído: {shp}")
    return shp


def load_seccionado(
    path_str,
    layer="",
    province_codes=None,
    *,
    container="auto",
    materialized_format="",
    archive_member="",
):
    p = Path(path_str).expanduser().resolve()
    if not p.exists():
        raise FileNotFoundError(f"Seccionado no encontrado: {p}")

    container = str(container or "auto").strip().lower()
    materialized_format = str(materialized_format or "").strip().lower()
    use_zip = container == "zip" or (container == "auto" and p.suffix.lower() == ".zip")

    if materialized_format and materialized_format not in {
        "shapefile",
        "geojson",
        "geopackage",
        "gpkg",
    }:
        raise ValueError(
            f"Formato de seccionado no soportado por M01: {materialized_format}"
        )

    if use_zip:
        with zipfile.ZipFile(p, "r") as z:
            shp_member = str(archive_member or "").strip()
            if shp_member:
                if shp_member not in z.namelist():
                    raise ValueError(
                        f"archive_member de seccionado no existe: {shp_member}"
                    )
                if not shp_member.lower().endswith(".shp"):
                    raise ValueError(
                        "archive_member de seccionado debe apuntar al .shp materializado"
                    )
            else:
                shp_member = _first_member_with_ext(z, (".shp",))
        if not shp_member:
            raise ValueError("Contenedor ZIP de seccionado sin .shp")
        shp = _extract_shapefile_family(p, shp_member)
        try:
            import pyogrio

            where = (
                "CPRO IN (" + ",".join(f"'{x}'" for x in province_codes) + ")"
                if province_codes
                else None
            )
            return pyogrio.read_dataframe(str(shp), layer=layer or None, where=where)
        except Exception as exc:
            print(f"[Módulo 1] AVISO filtro temprano no disponible: {exc}")
            return gpd.read_file(str(shp))

    if container not in {"auto", "file"}:
        raise ValueError(f"Container de seccionado no soportado por M01: {container}")
    return gpd.read_file(str(p), layer=layer or None)

def _sniff_sep(sample):
    first = sample.splitlines()[0] if sample.splitlines() else sample
    counts = {d: first.count(d) for d in ("\t", ";", ",")}
    sep = max(counts, key=counts.get)
    if counts[sep] == 0:
        raise ValueError("CSV sin delimitador reconocible")
    return sep


def load_cip(
    paths,
    section_key_col,
    pop_col,
    year,
    sep,
    filters,
    province_codes=None,
    chunksize=100000,
    *,
    container="auto",
    materialized_format="",
    archive_member="",
    encoding="utf-8-sig",
):
    partials = []
    year_col = filters.get("year_col", "Periodo")
    sexo_col = filters.get("sexo_col", "Sexo")
    edad_col = filters.get("edad_col", "Edad")
    sexo_vals = [str(x) for x in filters.get("sexo_total_values", ["Total"])]
    edad_vals = [str(x) for x in filters.get("edad_total_values", ["Todas las edades"])]

    container = str(container or "auto").strip().lower()
    materialized_format = str(materialized_format or "").strip().lower()
    archive_member = str(archive_member or "").strip()
    encoding = str(encoding or "utf-8-sig").strip()

    if materialized_format and materialized_format not in {"csv", "tsv", "txt"}:
        raise ValueError(
            f"Formato poblacional no soportado por M01: {materialized_format}"
        )

    def consume(reader):
        for df in reader:
            for required in (section_key_col, pop_col):
                if required not in df.columns:
                    raise TerritorialDataError(f"POPULATION_COLUMN_MISSING: {required}")
            if year_col in df.columns:
                df = df[df[year_col].astype(str).str.strip() == str(filters.get("year_value", year))]
            if sexo_col in df.columns:
                df = df[df[sexo_col].astype(str).str.strip().isin(sexo_vals)]
            if edad_col in df.columns:
                df = df[df[edad_col].astype(str).str.strip().isin(edad_vals)]
            if df.empty:
                continue

            normalized = df[section_key_col].map(normalize_section_key)
            if normalized.isna().any():
                sample = df.loc[normalized.isna(), section_key_col].astype(str).head(5).tolist()
                raise TerritorialDataError(f"SECTION_ID_INVALID: población: {sample}")

            scope = pd.Series(True, index=df.index)
            if province_codes:
                scope &= normalized.str[:2].isin(province_codes)
            if not scope.any():
                continue

            d = df.loc[scope].copy()
            o = pd.DataFrame(index=d.index)
            o["CUSEC_KEY"] = normalized.loc[scope].astype(str)
            o["POP"] = strict_population_series(
                d[pop_col],
                section_ids=o["CUSEC_KEY"],
                label="población CIP",
                require_non_null=True,
            )
            partials.append(o[["CUSEC_KEY", "POP"]])

    def reader_from_binary(binary, *, effective_sep):
        return pd.read_csv(
            binary,
            sep=effective_sep,
            dtype=str,
            chunksize=chunksize,
            encoding=encoding,
        )

    for pstr in paths:
        p = Path(pstr).expanduser().resolve()
        if not p.exists():
            raise FileNotFoundError(f"Fuente poblacional no encontrada: {p}")
        use_zip = container == "zip" or (container == "auto" and p.suffix.lower() == ".zip")
        if use_zip:
            with zipfile.ZipFile(p, "r") as z:
                member = archive_member
                if member:
                    if member not in z.namelist():
                        raise ValueError(
                            f"archive_member poblacional no existe: {member}"
                        )
                else:
                    member = _first_member_with_ext(z, (".csv", ".tsv", ".txt"))
                    if not member:
                        raise ValueError("ZIP de población sin CSV/TSV/TXT")
                with z.open(member) as fh:
                    sample = leer_muestra(fh, encoding)
                sep2 = _sniff_sep(sample) if sep == "auto" else sep
                with z.open(member) as fh:
                    consume(reader_from_binary(fh, effective_sep=sep2))
        else:
            if container not in {"auto", "file"}:
                raise ValueError(
                    f"Container poblacional no soportado por M01: {container}"
                )
            with p.open("rb") as fh:
                sample = leer_muestra(fh, encoding)
            sep2 = _sniff_sep(sample) if sep == "auto" else sep
            consume(reader_from_binary(p, effective_sep=sep2))

    if not partials:
        raise TerritorialDataError("POPULATION_MISSING: no hay filas de población en el ámbito")
    out = pd.concat(partials, ignore_index=True)
    duplicates = out.loc[out["CUSEC_KEY"].duplicated(keep=False), "CUSEC_KEY"]
    if not duplicates.empty:
        raise TerritorialDataError(
            "SECTION_ID_DUPLICATE_AFTER_NORMALIZATION: población: "
            + str(sorted(set(duplicates.astype(str)))[:10])
        )
    out["POP"] = out["POP"].astype("int64")
    return out

def reconciliar_codigos_m01(population_keys, geometry_keys, tabla_cfg, raiz: Path = PROJECT_ROOT) -> dict:
    """ENTRADA_CODIGO_CAMBIADO (Deslinde, T-666c). Devuelve {código de la población: código del seccionado} con las
    filas 1:1 de la tabla oficial declarada; vacío si no hay secciones de la población sin geometría. Para (SystemExit
    con el código) si alguna no se puede renombrar. `tabla_cfg`: {json, columna_origen, columna_destino} o None."""
    tabla = None
    if tabla_cfg:
        for clave in ("json", "columna_origen", "columna_destino"):
            if not tabla_cfg.get(clave):
                raise SystemExit(f"[Módulo 1] {E.CODIGO_CAMBIADO}: tabla_equivalencias_secciones sin {clave}")
        try:
            tabla = E.cargar_tabla_equivalencias(
                tabla_cfg["json"], raiz,
                columna_origen=str(tabla_cfg["columna_origen"]),
                columna_destino=str(tabla_cfg["columna_destino"]),
            )
        except E.ErrorEntrada as exc:
            raise SystemExit(f"[Módulo 1] {exc}") from exc
    try:
        return E.reconciliar_codigos(population_keys, geometry_keys, tabla)
    except E.ErrorEntrada as exc:
        raise SystemExit(f"[Módulo 1] {exc}") from exc


ZIP_FECHA_FIJA = (1980, 1, 1, 0, 0, 0)  # primera fecha que admite el formato ZIP: el contenedor no depende de cuándo se escribe


def write_geojson(gdf, out_path):
    """Escribe `gdf` como GeoJSON dentro de un ZIP determinista y devuelve el sha256 del GeoJSON interno.

    Mismo GeoJSON que antes (`to_file`); el contenedor lleva un solo miembro con fecha, sistema de origen, permisos y nivel
    de compresión fijos (dos llamadas con el mismo `gdf` dan los mismos bytes, también separadas en el tiempo). Se escribe
    a `<salida>.tmp` y se mueve con `os.replace`: un fallo a mitad no pisa el ZIP anterior ni deja ficheros parciales."""
    outp = Path(out_path)
    outp.parent.mkdir(parents=True, exist_ok=True)
    nombre = outp.stem.replace(".geojson", "") + ".geojson"
    tmp = outp.parent / nombre
    parcial = outp.with_name(outp.name + ".tmp")
    try:
        gdf.to_file(tmp, driver="GeoJSON")
        datos = tmp.read_bytes()
        miembro = zipfile.ZipInfo(nombre, date_time=ZIP_FECHA_FIJA)
        miembro.create_system = 3
        miembro.external_attr = 0o100644 << 16
        with zipfile.ZipFile(parcial, "w") as z:
            z.writestr(miembro, datos, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
        os.replace(parcial, outp)
    finally:
        tmp.unlink(missing_ok=True)
        parcial.unlink(missing_ok=True)
    return hashlib.sha256(datos).hexdigest()


BASELINE_MISMATCH = "BASELINE_MISMATCH"
BASELINE_CLAVES = ("target_section_count", "population_total")


def _baseline_entero(valor):
    """Entero positivo declarado en el contrato (int, float entero o texto de dígitos); ValueError si no lo es."""
    if isinstance(valor, bool):
        raise ValueError(valor)
    if isinstance(valor, str) and valor.strip().isascii() and valor.strip().isdigit():
        valor = int(valor.strip())
    elif isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    if not isinstance(valor, int) or valor <= 0:
        raise ValueError(valor)
    return valor


def comprobar_source_baseline(secciones, poblacion, baseline, *, sin_poblacion=0):
    """M-A2-03: compara el nº de secciones y la población de la salida con `validation.source_baseline` del contrato.

    Devuelve el bloque que va al informe. Una clave no declarada no falla: se avisa y queda «baseline no declarado». Un valor
    declarado que no coincide (o que no es un entero positivo, o una población incompleta: `poblacion=None`) o un
    `source_baseline` que no es un objeto para con BASELINE_MISMATCH."""
    if baseline is not None and not isinstance(baseline, dict):
        raise SystemExit(f"[Módulo 1] {BASELINE_MISMATCH}: validation.source_baseline no es un objeto: {baseline!r}")
    declarado = baseline or {}
    observado = {"target_section_count": int(secciones), "population_total": None if poblacion is None else int(poblacion)}
    bloque, fallos = {}, []
    for clave in BASELINE_CLAVES:
        bruto = declarado.get(clave)
        if bruto is None or (isinstance(bruto, str) and not bruto.strip()):
            print(f"[Módulo 1] AVISO baseline no declarado: validation.source_baseline.{clave}")
            bloque[clave] = {"contrato": None, "observado": observado[clave], "coincide": None}
            continue
        try:
            esperado = _baseline_entero(bruto)
        except ValueError:
            fallos.append(f"validation.source_baseline.{clave}={bruto!r} no es un entero positivo")
            continue
        coincide = observado[clave] == esperado
        bloque[clave] = {"contrato": esperado, "observado": observado[clave], "coincide": coincide}
        if not coincide:
            nota = f" ({sin_poblacion} secciones sin población)" if observado[clave] is None else ""
            fallos.append(f"{clave}: observado={observado[clave]}{nota}, contrato={esperado}")
    if fallos:
        raise SystemExit(f"[Módulo 1] {BASELINE_MISMATCH}: " + "; ".join(fallos))
    comprobadas = [c for c in BASELINE_CLAVES if bloque[c]["contrato"] is not None]
    return {"estado": "OK" if comprobadas else "baseline no declarado", **bloque}


def normalize_archive_member(value: object, cfg: dict) -> str:
    raw = str(value or "").strip()
    if not raw:
        return ""
    candidate = Path(raw)
    if not candidate.is_absolute():
        return raw.replace("\\", "/")
    root_raw = str(((cfg.get("_internal") or {}).get("root") or "")).strip()
    if root_raw:
        root = Path(root_raw).resolve()
        try:
            return candidate.resolve().relative_to(root).as_posix()
        except ValueError:
            pass
    # Un archive_member nunca debe apuntar al filesystem local.
    return candidate.name


def resolve_runtime_fields(cfg: dict, population_year: int) -> tuple[str, str]:
    runtime = ((cfg.get("resolved_source_contract") or {}).get("runtime") or {})
    return (
        str(runtime.get("section_id_field") or "CUSEC_KEY"),
        str(runtime.get("population_field") or f"POP_{population_year}"),
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--params", required=True)
    args = ap.parse_args()
    cfg = load_params_yaml(args.params)
    meta = cfg.get("meta", {})
    edition = int(require(meta.get("year"), "Falta meta.year (edición DDD)"))
    population_year = int(require(meta.get("source_population_year"), "Falta meta.source_population_year acreditado"))
    section_year = int(require(meta.get("source_section_year"), "Falta meta.source_section_year acreditado"))
    runtime_section_field, runtime_population_field = resolve_runtime_fields(
        cfg,
        population_year,
    )
    internal_section_field = "__DDD_SECTION_ID"
    val = cfg.get("validation", {}) or {}
    require_non_null_population = bool(val.get("require_non_null_population", True))
    io_in = cfg["io"]["input"]
    secc = io_in["seccionado"]
    cip_cfg = io_in["population_cip"]
    s1 = module_cfg(cfg, "modulo_01_preparar_base_territorial", legacy_step_key="step1_build_sections")
    prov = [str(x).zfill(2) for x in s1.get("province_codes", [])]

    gdf = load_seccionado(
        secc["path"],
        secc.get("layer", "") or "",
        prov,
        container=secc.get("container", "auto"),
        materialized_format=secc.get("materialized_format", ""),
        archive_member=normalize_archive_member(
            secc.get("archive_member", ""),
            cfg,
        ),
    )
    validate_geodataframe(gdf, label="M01 seccionado de entrada")
    section_source_col = secc.get("section_key_col", "CUSEC")
    if section_source_col not in gdf.columns:
        raise SystemExit(f"[Módulo 1] Seccionado sin campo {section_source_col!r}")
    # El relleno de ceros de la clave solo vale en una columna numérica del seccionado (7.4.0); el padrón se lee como texto.
    clave_numerica = pd.api.types.is_numeric_dtype(gdf[section_source_col]) and not pd.api.types.is_bool_dtype(gdf[section_source_col])
    gdf[internal_section_field] = normalized_unique_keys(
        gdf[section_source_col],
        normalize=(lambda v: normalize_section_key(v, numeric=True)) if clave_numerica else normalize_section_key,
        label="geometría M01",
    )
    gdf = gdf[gdf[internal_section_field].str[:2].isin(prov)].copy()
    if gdf.empty:
        raise SystemExit("[Módulo 1] Seccionado vacío para las provincias declaradas")

    filters = {
        "year_col": "Periodo",
        "sexo_col": "Sexo",
        "edad_col": "Edad",
        "sexo_total_values": ["Total"],
        "edad_total_values": ["Todas las edades"],
        "year_value": population_year,
    }
    filters.update(cip_cfg.get("filters", {}))
    configured_year = filters.get("year_value")
    if int(configured_year) != population_year:
        raise ValueError(
            f"population_cip.filters.year_value={configured_year} contradice "
            f"source_population_year={population_year}"
        )
    cip = load_cip(
        cip_cfg["paths"],
        cip_cfg.get("section_key_col", "Secciones"),
        cip_cfg.get("pop_col", "Total"),
        population_year,
        cip_cfg.get("sep", "auto"),
        filters,
        prov,
        container=cip_cfg.get("container", "auto"),
        materialized_format=cip_cfg.get("materialized_format", ""),
        archive_member=normalize_archive_member(
            cip_cfg.get("archive_member", ""),
            cfg,
        ),
        encoding=cip_cfg.get("encoding", "utf-8-sig"),
    )

    cip = cip.rename(columns={"CUSEC_KEY": internal_section_field})
    geometry_keys = set(gdf[internal_section_field])
    population_keys = set(cip[internal_section_field])
    renombrados = reconciliar_codigos_m01(population_keys, geometry_keys, s1.get("tabla_equivalencias_secciones"))
    if renombrados:
        cip[internal_section_field] = cip[internal_section_field].map(lambda k: renombrados.get(k, k))

    pop_field = runtime_population_field
    gdf = gdf.merge(
        cip.rename(columns={"POP": pop_field}),
        on=internal_section_field,
        how="left",
        validate="one_to_one",
    )
    missing = int(gdf[pop_field].isna().sum())
    if require_non_null_population and missing:
        missing_ids = gdf.loc[gdf[pop_field].isna(), internal_section_field].astype(str).head(10).tolist()
        raise SystemExit(
            f"[Módulo 1] POPULATION_MISSING: {missing} secciones sin población: {missing_ids}"
        )
    if not require_non_null_population and missing:
        # La ausencia queda explícita; nunca se transforma en cero.
        gdf[pop_field] = strict_population_series(
            gdf[pop_field],
            section_ids=gdf[internal_section_field],
            label="población M01",
            require_non_null=False,
        )
    else:
        gdf[pop_field] = strict_population_series(
            gdf[pop_field],
            section_ids=gdf[internal_section_field],
            label="población M01",
            require_non_null=True,
        ).astype("int64")

    # M-A2-03 (7.4.0): el lazo con `validation.source_baseline` se cierra aquí, antes de escribir nada.
    baseline_check = comprobar_source_baseline(
        len(gdf),
        None if missing else int(gdf[pop_field].sum()),
        val.get("source_baseline"),
        sin_poblacion=missing,
    )

    # Compatibilidad interna: comarcas todavía consume CUSEC_KEY. Ese alias
    # no es contractual y se elimina si runtime declara otro nombre público.
    gdf["CUSEC_KEY"] = gdf[internal_section_field]
    gdf, comarcas_report = attach_comarcas_by_municipality(
        gdf,
        io_in.get("comarcas", {}),
    )
    gdf[runtime_section_field] = gdf[internal_section_field]
    drop_cols = [internal_section_field]
    if runtime_section_field != "CUSEC_KEY":
        drop_cols.append("CUSEC_KEY")
    gdf = gdf.drop(columns=[col for col in drop_cols if col in gdf.columns])

    validate_geodataframe(gdf, label="M01 salida territorial")

    out_geo = require(s1.get("out_geojson"), "Falta M01 salida")
    geojson_sha256 = write_geojson(gdf, out_geo)
    out_report = s1.get("out_report", "")
    if out_report:
        escribir_texto_atomico(
            out_report,
            json.dumps(
                {
                    "module": "01",
                    "version": "7.4.1",
                    "rows_out": len(gdf),
                    "missing_population_rows": missing,
                    "require_non_null_population": require_non_null_population,
                    "province_codes": prov,
                    "edition": edition,
                    "population_year": population_year,
                    "section_year": section_year,
                    "section_id_field": runtime_section_field,
                    "population_field": pop_field,
                    "population_field_year": population_year,
                    "geojson_member": Path(out_geo).stem.replace(".geojson", "") + ".geojson",
                    "geojson_sha256": geojson_sha256,
                    "source_baseline_check": baseline_check,
                    "comarcas": comarcas_report,
                    **({"codigos_reconciliados": renombrados} if renombrados else {}),
                },
                ensure_ascii=False,
                indent=2,
            ),
        )
    print(f"[Módulo 1] OK rows={len(gdf)} missing_population={missing} out={out_geo}")


if __name__ == "__main__":
    main()
