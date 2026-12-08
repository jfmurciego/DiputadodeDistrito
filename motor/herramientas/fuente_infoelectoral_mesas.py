#!/usr/bin/env python3
"""Fuente oficial Infoelectoral por mesa (Ministerio del Interior) para la 03.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.4.1 · FECHA: 2026-12-05 · ESTADO: candidato
CAMBIOS: 1.4.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
CAMBIOS 1.4.0 (T-745): lectura del CSV oficial de resultados por mesa del Gobierno de La Rioja (`formato: csv_detalle_votos_mesa_larioja`, Parlamento
  2023): `resolve` pide un contrato propio (año, provincia, totales sin CERA, reparto oficial por partido y el municipio del CERA) y `convert` lee el CSV
  (ISO-8859-1, «;»), se queda con el año del contrato, aparta la pseudo-sección del CERA (código de municipio fuera del INE, como el 999 de Interior;
  sin geometría) y exige que ordinarias + CERA sumen el reparto oficial partido a partido (fichero distinto, con su sha256), que el CERA no sea negativo
  y que no pase del 2 % (D-274). La exclusión se prueba también por el nombre: las filas de ese código se llaman «Residentes Ausentes» (columna
  MUNICIPIO) y ninguna fila ordinaria lleva ese nombre. Una sección del CSV que no está en el seccionado del mapa (2608904040, Logroño) se lleva a su sección
  contenedora con la correspondencia ya gobernada del Congreso 2023 (`equivalencia_secciones_congreso_2023.csv`, T-85/T-103: fila tipo «reparto» con peso de
  área 1,0, que el desajuste del Congreso clasifica como «contenida»):
  `resolve` comprueba el sha256 de la tabla y la fila, y `convert` aplica solo los pares declarados en el contrato (`equivalencias_seccion`). La lista de
  secciones ordinarias del CSV (344 CUSEC, antes de llevar ninguna) va fijada en el contrato (`secciones_ordinarias`: n y sha256 de la lista ordenada, una por
  línea con salto final) y `convert` exige igualdad exacta: una sección de más, de menos o cambiada falla cerrado aunque los totales cuadren. El CSV no trae blancos, nulos ni censo: en este formato no se exigen. Sin `formato`, igual que antes.
ANTERIOR (1.3.0): archivo/legacy/herramientas/fuente_infoelectoral_mesas_v1.3.0_20261205.py
CAMBIOS 1.3.0 (T-741): `resolve` valida el CERA DERIVADO de un contrato (`official_totals.cera.origen: derivado`; elecciones locales, cuyo
  fichero por mesa no trae CERA: Asambleas de Ceuta y Melilla 2023). Solo se acepta con las cuatro condiciones de D-274, que se recalculan
  de las cifras del contrato y del fichero guardado, no se toman de un campo declarado: (1) no negativo, (2) ≤ 2 % de los votos oficiales
  a candidaturas, (3) participación del CERA menor que la de las mesas, (4) exclusión documentada en un fichero oficial del repositorio
  (ruta, sha256 y cita). Si falla alguna, ValueError CERA_DERIVADO_NO_VALIDO y la P12 se para (no rellena nada). Sin `origen: derivado`
  el comportamiento no cambia.
ANTERIOR (1.2.0): archivo/legacy/herramientas/fuente_infoelectoral_mesas_v1.2.0_20261203.py
CAMBIOS 1.2.0 (T-712): la parada por datos pendientes (salida 4) imprime ELECCION_SIN_DATOS_OFICIALES con territorio y
  election_id en la salida estándar y como ::error::; antes solo el ::error:: y el paso de la P12 lo mandaba a /dev/null
  (P00 lote A, run 47090607867: exit 4 mudo en nac01, nac02, nac06, nac08, nac09 y nac13). Sigue fail-closed.
ANTERIOR (1.1.0): archivo/legacy/herramientas/fuente_infoelectoral_mesas_v1.1.0_20261130.py
CAMBIOS 1.1.0 (T-586): sin contrato para la elección, la 03 se para con ContratoAusente (subclase de KeyError) y un
  mensaje claro, antes de descargar o escribir nada.
  T-594: una elección marcada en el registro electoral con `datos_oficiales: PENDIENTES` se para antes, con
  DatosOficialesPendientes (código de salida 4, que la 03 no confunde con «sin contrato»), sin leer contratos, descargar
  ni escribir nada; la marca y un contrato a la vez son un error. Con ENSAYO=true (paso de la 03) sale con 3 («no es este
  adaptador») para que el ensayo siga con su contrato de ensayo, que nunca se publica.
ANTERIOR: archivo/legacy/herramientas/fuente_infoelectoral_mesas_v1.0.0_20261130.py
QUÉ HACE: resuelve el contrato gobernado de ``motor/configuracion/contratos_infoelectoral.yaml`` y convierte
  el ZIP oficial ``{tipo}{AAAA}{MM}_MESA.zip`` (ficheros 09 de mesa, 10 de votos por candidatura y 03 de
  candidaturas, ancho fijo ISO-8859-1) en el CSV largo por mesa que consume el adaptador común
  (``adaptador_minsait_csv.py``). Excluye el CERA (municipio 999), que no tiene sección, y exige que
  mesas, secciones, candidaturas, votos, blancos, nulos y votantes cuadren con el contrato.
MOTIVO: piloto Congreso Huesca; resultados oficiales definitivos del Congreso 23-07-2023 por mesa.
ANTERIOR: ninguno (herramienta nueva).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import zipfile
from collections import defaultdict
from pathlib import Path
import sys as _sys_t754  # noqa: E402
from pathlib import Path as _Path_t754  # noqa: E402
if str(_Path_t754(__file__).resolve().parents[1]) not in _sys_t754.path:  # T-754: los paquetes viven en motor/
    _sys_t754.path.insert(0, str(_Path_t754(__file__).resolve().parents[1]))
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)

import yaml

SCHEMA = "ddd-infoelectoral-contracts/1.0"
DEFAULT_PATH = Path("motor/configuracion/contratos_infoelectoral.yaml")
CERA_MUNICIPALITY = "999"
TOPE_CERA_DERIVADO = 0.02  # D-274 / Planificador 02-12: como mucho el 2 % de los votos oficiales a candidaturas
FORMATO_CSV_LARIOJA = "csv_detalle_votos_mesa_larioja"  # T-745
CABECERA_CSV_LARIOJA = ("ANIO_ELECTORAL", "CODIGO_MUNICIPIO", "MUNICIPIO", "DISTRITO", "SECCION", "MESA", "IDENTIFICADOR_INTERANUAL",
                        "SIGLAS_PARTIDO", "DENOMINACION_PARTIDO", "VOTOS", "PORC_VOTOS")
OUTPUT_FIELDS = (
    "codigo_ccaa", "codigo_provincia", "codigo_municipio", "codigo_distrito",
    "codigo_seccion", "codigo_mesa", "partido", "votos",
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


class ContratoAusente(KeyError):
    """La elección no tiene contrato Infoelectoral: la parte electoral no puede prepararse (T-586)."""


class DatosOficialesPendientes(RuntimeError):
    """La elección está registrada con los datos oficiales pendientes (T-594): no hay nada que cargar todavía."""


REGISTRO = Path("configuracion/registro_electoral.yaml")


def eleccion_pendiente(root_dir: Path, election_id: str) -> bool:
    """True si alguna fila del registro electoral común con ese election_id lleva `datos_oficiales: PENDIENTES`.
    Falla cerrado: sin registro legible no se puede saber, y la carga se para (DatosOficialesPendientes)."""
    path = raiz_motor(root_dir) / REGISTRO
    try:
        filas = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("territories")
    except (OSError, yaml.YAMLError) as exc:
        raise DatosOficialesPendientes(f"DATOS_OFICIALES_PENDIENTES: registro electoral ilegible ({path}): {exc}") from exc
    if not isinstance(filas, dict) or not filas:
        raise DatosOficialesPendientes(f"DATOS_OFICIALES_PENDIENTES: registro electoral sin territorios ({path})")
    return any(str((r or {}).get("election_id") or "") == election_id
               and str((r or {}).get("datos_oficiales") or "").upper() == "PENDIENTES" for r in filas.values())


def _validar_cera_derivado(election_id: str, official: dict, expected: dict, root_dir: Path) -> None:
    """T-741 (D-274): un CERA derivado (total oficial − suma de mesas) solo vale con condiciones independientes del propio contrato."""
    cera = official["cera"]
    fallos = []
    try:
        cand, blank, null = int(cera["candidate_votes"]), int(cera["blank_votes"]), int(cera["null_votes"])
        census, voters = int(cera["census"]), int(cera["voters"])
        if int(official["census_total"]) - census != int(expected["census"]):
            fallos.append("el censo oficial menos el del CERA no cuadra con expected.census")
        if voters != cand + blank + null:
            fallos.append("los votantes del CERA no suman candidaturas, blancos y nulos")
        if min(cand, blank, null) < 0 or census <= 0:
            fallos.append("CERA negativo o sin censo")
        elif cand > TOPE_CERA_DERIVADO * int(official["candidate_votes_total"]):
            fallos.append(f"el CERA supera el {TOPE_CERA_DERIVADO:.0%} de los votos oficiales")
        elif not voters / census < int(expected["voters"]) / int(expected["census"]):
            fallos.append("la participación del CERA no es menor que la de las mesas")
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        fallos.append(f"cifras incompletas o no numéricas ({type(exc).__name__}: {exc})")
    doc = official.get("exclusion_documentada") or {}
    try:
        fichero = (root_dir / str(doc["path"])).resolve()
        fichero.relative_to(root_dir.resolve())
        datos = fichero.read_bytes()
        if hashlib.sha256(datos).hexdigest() != str(doc["sha256"]).lower():
            fallos.append("el fichero de la exclusión documentada no tiene el sha256 del contrato")
        elif str(doc["cita"]).encode("cp1252") not in datos:
            fallos.append("el fichero oficial no trae la cita que excluye el CERA")
    except (KeyError, OSError, ValueError, UnicodeEncodeError) as exc:
        fallos.append(f"exclusión del CERA sin documentar en un fichero oficial ({type(exc).__name__})")
    if fallos:
        raise ValueError(f"CERA_DERIVADO_NO_VALIDO ({election_id}): " + "; ".join(fallos))


def _validar_contrato_csv_larioja(election_id: str, row: dict, root_dir: Path) -> None:
    """T-745: un contrato de CSV por mesa sin blancos ni nulos. Ordinarias + CERA = reparto oficial por partido (D-274: el total viene de otro fichero)."""
    expected, official = row["expected"] or {}, row["official_totals"] or {}
    for key in ("ccaa", "sections", "polling_stations", "candidate_votes", "parties"):
        if expected.get(key) in (None, ""):
            raise ValueError(f"Contrato Infoelectoral sin expected.{key}: {election_id}")
    partidos, cera = official.get("partidos") or {}, official.get("cera") or {}
    cera_partidos = cera.get("partidos") or {}
    fallos = []
    lista = row.get("secciones_ordinarias") or {}
    if not lista.get("n") or len(str(lista.get("sha256") or "")) != 64:
        fallos.append("falta secciones_ordinarias (n y sha256 de la lista de CUSEC del CSV)")
    elif lista.get("lista"):  # copia de la lista en el repositorio: debe ser la fijada
        try:
            f = (root_dir / str(lista["lista"])).resolve()
            f.relative_to(root_dir.resolve())
            datos = f.read_bytes()
            if hashlib.sha256(datos).hexdigest() != str(lista["sha256"]).lower() or len(datos.decode("utf-8").split()) != int(lista["n"]):
                fallos.append("la lista guardada de secciones no es la fijada en el contrato")
        except (OSError, ValueError) as exc:
            fallos.append(f"lista de secciones ilegible ({type(exc).__name__})")
    if not partidos or not cera.get("municipio") or not cera.get("nombre"):
        fallos.append("falta official_totals.partidos o cera.municipio o cera.nombre")
    else:
        if sum(int(v) for v in partidos.values()) != int(official.get("candidate_votes_total", -1)):
            fallos.append("los partidos del reparto no suman candidate_votes_total")
        if sum(int(v) for v in cera_partidos.values()) != int(cera.get("candidate_votes", -1)):
            fallos.append("los partidos del CERA no suman cera.candidate_votes")
        if int(official["candidate_votes_total"]) - int(cera["candidate_votes"]) != int(expected["candidate_votes"]):
            fallos.append("reparto oficial menos CERA no cuadra con expected.candidate_votes")
        if len(partidos) != int(expected["parties"]):
            fallos.append("expected.parties distinto de los partidos del reparto")
        for p, v in partidos.items():
            if int(v) - int(cera_partidos.get(p, 0)) < 0 or int(cera_partidos.get(p, 0)) < 0:
                fallos.append(f"CERA negativo o mayor que el reparto en {p}")
        if int(cera["candidate_votes"]) > TOPE_CERA_DERIVADO * int(official["candidate_votes_total"]):
            fallos.append(f"el CERA supera el {TOPE_CERA_DERIVADO:.0%} de los votos oficiales")
    fallos += _validar_equivalencias_seccion(row.get("equivalencias_seccion"), root_dir)
    if fallos:
        raise ValueError(f"CONTRATO_CSV_INVALIDO ({election_id}): " + "; ".join(fallos))


def _validar_equivalencias_seccion(eq: dict | None, root_dir: Path) -> list[str]:
    """Cada par declarado debe estar en la tabla gobernada (sha256 fijado) como sección contenida entera (peso de área 1,0)."""
    if not eq:
        return []
    fallos = []
    try:
        tabla = (raiz_motor(root_dir) / str(eq["tabla"]["ruta"])).resolve()
        tabla.relative_to(root_dir.resolve())
        if _sha256(tabla) != str(eq["tabla"]["sha256"]).lower():
            return ["la tabla de equivalencias no tiene el sha256 del contrato"]
        with tabla.open(encoding="utf-8", newline="") as fh:
            filas = {(r["seccion_zip"], r["seccion_m06"]): r for r in csv.DictReader(fh)}
        for origen, destino in (eq.get("secciones") or {}).items():
            r = filas.get((str(origen), str(destino)))
            if r is None:
                fallos.append(f"el par {origen}→{destino} no está en la tabla de equivalencias")
            elif float(r["peso_area"]) != 1.0 or r["tipo"] not in ("reparto", "contenida", "1:1"):
                fallos.append(f"el par {origen}→{destino} no es una sección contenida entera (tipo {r['tipo']}, peso_area {r['peso_area']})")
        if not eq.get("secciones"):
            fallos.append("equivalencias_seccion sin secciones")
    except (KeyError, OSError, ValueError, TypeError) as exc:
        fallos.append(f"equivalencias_seccion ilegible ({type(exc).__name__}: {exc})")
    return fallos


def resolve(*, election_id: str, territory_id: str, election_date: str,
            root_dir: Path = Path("."), contract_path: Path = DEFAULT_PATH, comprobar_registro: bool = True) -> dict:
    # comprobar_registro=False solo para verificar un fichero de contratos sintético antes de registrarlo (generador
    # de contratos 2026): no es una carga de resultados.
    if comprobar_registro and eleccion_pendiente(root_dir, election_id):
        raise DatosOficialesPendientes(
            f"DATOS_OFICIALES_PENDIENTES: {election_id} está registrada con los datos oficiales pendientes; la carga de "
            "resultados no se prepara hasta que lleguen (se quita la marca y se añade el contrato en la misma PR)")
    raw = yaml.safe_load((root_dir / contract_path).read_text(encoding="utf-8")) or {}
    if raw.get("schema") != SCHEMA:
        raise ValueError(f"Schema de contratos Infoelectoral inválido: {raw.get('schema')!r}")
    row = (raw.get("contracts") or {}).get(election_id)
    if row is None:
        raise ContratoAusente(
            f"CONTRATO_INFOELECTORAL_AUSENTE: {election_id} no tiene contrato en {contract_path}; la parte electoral "
            "no puede prepararse hasta generarlo con el ZIP real de Interior (motor/herramientas/generar_contratos_infoelectoral_2026.py)"
        )
    formato = str(row.get("formato") or "")
    if formato and formato != FORMATO_CSV_LARIOJA:
        raise ValueError(f"Formato de contrato Infoelectoral desconocido {formato!r}: {election_id}")
    required = {"territory_id", "election_date", "publisher", "source_url", "source_sha256",
                "election_prefix", "files", "province", "expected"}
    if formato:
        required = {"territory_id", "election_date", "publisher", "source_url", "source_sha256", "anio_electoral",
                    "province", "expected", "official_totals"}
    missing = sorted(required - set(row))
    if missing:
        raise ValueError(f"Contrato Infoelectoral incompleto {election_id}: {missing}")
    if str(row["territory_id"]) != territory_id or str(row["election_date"]) != election_date:
        raise ValueError(f"Contrato Infoelectoral de otra identidad: {election_id}")
    expected = row["expected"] or {}
    if formato:
        _validar_contrato_csv_larioja(election_id, row, root_dir)
        return {"election_id": election_id, **row}
    for key in ("ccaa", "sections", "polling_stations", "candidate_votes", "blank_votes",
                "null_votes", "voters", "parties"):
        if expected.get(key) in (None, ""):
            raise ValueError(f"Contrato Infoelectoral sin expected.{key}: {election_id}")
    if int(expected["candidate_votes"]) + int(expected["blank_votes"]) + int(expected["null_votes"]) != int(expected["voters"]):
        raise ValueError(f"Totales incoherentes en el contrato Infoelectoral: {election_id}")
    official = row.get("official_totals") or {}
    cera = official.get("cera") or {}
    if official and cera:
        pairs = (("candidate_votes_total", "candidate_votes", "candidate_votes"), ("blank_votes_total", "blank_votes", "blank_votes"),
                 ("null_votes_total", "null_votes", "null_votes"), ("voters_total", "voters", "voters"))
        for total_key, cera_key, expected_key in pairs:
            if int(official[total_key]) - int(cera[cera_key]) != int(expected[expected_key]):
                raise ValueError(f"Totales oficiales menos CERA no cuadran con expected.{expected_key}: {election_id}")
        if str(cera.get("origen") or "") == "derivado":
            _validar_cera_derivado(election_id, official, expected, root_dir)
    return {"election_id": election_id, **row}


def _records(archive: zipfile.ZipFile, member: str):
    with archive.open(member) as fh:
        for raw in fh:
            line = raw.decode("iso-8859-1").rstrip("\r\n")
            if line:
                yield line


def _int(line: str, start: int, end: int) -> int:
    return int(line[start - 1:end].strip() or "0")


def convert(zip_path: Path, contract: dict, out_csv: Path) -> dict:
    """Convierte el ZIP oficial en CSV largo por mesa y devuelve el resumen verificado."""
    actual_sha = _sha256(zip_path)
    if actual_sha != str(contract["source_sha256"]).lower():
        raise ValueError(f"SHA-256 del ZIP Infoelectoral no coincide: {actual_sha}")
    if str(contract.get("formato") or "") == FORMATO_CSV_LARIOJA:
        return _convert_csv_larioja(zip_path, contract, out_csv, actual_sha)
    prefix = str(contract["election_prefix"])
    province = str(contract["province"]).zfill(2)
    files = contract["files"]
    expected = contract["expected"]

    def mesa_key(line: str) -> tuple[str, str, str, str, str]:
        section = line[18:22].strip()
        if not section.isdigit():
            raise ValueError(f"Sección no numérica en registro Infoelectoral: {line[:30]!r}")
        return (line[11:13], line[13:16], line[16:18], f"{int(section):03d}", line[22:23])

    with zipfile.ZipFile(zip_path) as archive:
        names = {}
        for line in _records(archive, files["candidaturas"]):
            if line.startswith(prefix[:8]):
                names[line[8:14]] = line[14:64].strip()

        mesas: dict[tuple, dict[str, int]] = {}
        ccaa_seen: set[str] = set()
        cera = {"records": 0, "blank_votes": 0, "null_votes": 0, "candidate_votes": 0}
        for line in _records(archive, files["mesas"]):
            if not line.startswith(prefix) or line[11:13] != province:
                continue
            blank, null, candidates = _int(line, 66, 72), _int(line, 73, 79), _int(line, 80, 86)
            if line[13:16] == CERA_MUNICIPALITY:
                cera["records"] += 1
                cera["blank_votes"] += blank
                cera["null_votes"] += null
                cera["candidate_votes"] += candidates
                continue
            key = mesa_key(line)
            if key in mesas:
                raise ValueError(f"Mesa duplicada en fichero 09: {key}")
            ccaa_seen.add(line[9:11])
            mesas[key] = {"census": _int(line, 24, 30), "blank_votes": blank,
                          "null_votes": null, "candidate_votes": candidates}

        votes: dict[tuple, dict[str, int]] = defaultdict(dict)
        for line in _records(archive, files["candidaturas_mesa"]):
            if not line.startswith(prefix) or line[11:13] != province or line[13:16] == CERA_MUNICIPALITY:
                continue
            key = mesa_key(line)
            if key not in mesas:
                raise ValueError(f"Votos de una mesa ausente del fichero 09: {key}")
            code = line[23:29]
            if code not in names:
                raise ValueError(f"Candidatura sin siglas en fichero 03: {code}")
            if code in votes[key]:
                raise ValueError(f"Candidatura repetida en la mesa {key}: {code}")
            votes[key][code] = _int(line, 30, 36)

    mismatched = [k for k, row in mesas.items() if sum(votes.get(k, {}).values()) != row["candidate_votes"]]
    if mismatched:
        raise ValueError(f"{len(mismatched)} mesas con votos 10 distintos de candidaturas 09; p. ej. {mismatched[0]}")
    if ccaa_seen != {str(expected["ccaa"]).zfill(2)}:
        raise ValueError(f"CCAA inesperada en el fichero 09: {sorted(ccaa_seen)}")

    summary = {
        "polling_stations": len(mesas),
        "sections": len({k[:4] for k in mesas}),
        "candidate_votes": sum(r["candidate_votes"] for r in mesas.values()),
        "blank_votes": sum(r["blank_votes"] for r in mesas.values()),
        "null_votes": sum(r["null_votes"] for r in mesas.values()),
        "parties": len({code for row in votes.values() for code in row}),
    }
    summary["voters"] = summary["candidate_votes"] + summary["blank_votes"] + summary["null_votes"]
    for key, value in summary.items():
        if int(expected[key]) != value:
            raise ValueError(f"Infoelectoral {key}: {value} != {expected[key]} (contrato)")
    if "cera_records" in expected and int(expected["cera_records"]) != cera["records"]:
        raise ValueError(f"Registros CERA: {cera['records']} != {expected['cera_records']}")

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=OUTPUT_FIELDS)
        writer.writeheader()
        for key in sorted(votes):
            prov, muni, dist, sec, mesa = key
            for code in sorted(votes[key]):
                writer.writerow({
                    "codigo_ccaa": str(expected["ccaa"]).zfill(2), "codigo_provincia": prov,
                    "codigo_municipio": muni, "codigo_distrito": dist, "codigo_seccion": sec,
                    "codigo_mesa": mesa, "partido": names[code], "votos": votes[key][code],
                })
    return {"schema": "ddd.infoelectoral-conversion/1.0", "election_id": contract["election_id"],
            "source_sha256": actual_sha, "province": province, **summary, "cera_excluded": cera,
            "csv_sha256": _sha256(out_csv)}


def _convert_csv_larioja(csv_path: Path, contract: dict, out_csv: Path, actual_sha: str) -> dict:
    """T-745: CSV oficial por mesa de La Rioja (todas las elecciones; se queda con `anio_electoral`) → CSV largo por mesa sin el CERA."""
    expected, official = contract["expected"], contract["official_totals"]
    cera_municipio = int(official["cera"]["municipio"])
    cera_nombre = str(official["cera"]["nombre"]).strip().casefold()
    remap = {str(k): str(v) for k, v in ((contract.get("equivalencias_seccion") or {}).get("secciones") or {}).items()}
    llevadas: dict[str, int] = defaultdict(int)
    votos_origen: set[tuple] = set()
    anio, province, ccaa = str(contract["anio_electoral"]), str(contract["province"]).zfill(2), str(expected["ccaa"]).zfill(2)
    votos: dict[tuple, dict[str, int]] = defaultdict(dict)
    cera: dict[str, int] = defaultdict(int)
    cera_filas = 0
    with csv_path.open("r", encoding="iso-8859-1", newline="") as fh:
        lector = csv.reader(fh, delimiter=";")
        cabecera = tuple(c.strip().lstrip("\ufeff") for c in next(lector, ()))
        if cabecera != CABECERA_CSV_LARIOJA:
            raise ValueError(f"Cabecera del CSV de La Rioja inesperada: {cabecera}")
        for fila in lector:
            if not fila:
                continue
            if len(fila) != len(CABECERA_CSV_LARIOJA):
                raise ValueError(f"Fila con {len(fila)} columnas en el CSV de La Rioja: {fila[:6]}")
            r = dict(zip(CABECERA_CSV_LARIOJA, (c.strip() for c in fila)))
            if r["ANIO_ELECTORAL"] != anio:
                continue
            partido, n = r["SIGLAS_PARTIDO"], int(r["VOTOS"])
            if not partido or n < 0:
                raise ValueError(f"Fila sin partido o con votos negativos: {fila[:10]}")
            nombre = r["MUNICIPIO"].strip().casefold()
            if int(r["CODIGO_MUNICIPIO"]) == cera_municipio:
                if nombre != cera_nombre:
                    raise ValueError(f"El código {cera_municipio} no se llama {official['cera']['nombre']!r} en el CSV: {r['MUNICIPIO']!r}; no se trata como CERA")
                cera[partido] += n
                cera_filas += 1
                continue
            if nombre == cera_nombre:
                raise ValueError(f"Una fila ordinaria lleva el nombre del CERA ({r['MUNICIPIO']!r}) con otro código: {fila[:7]}")
            for campo in ("CODIGO_MUNICIPIO", "DISTRITO", "SECCION"):
                if not r[campo].isdigit() or int(r[campo]) == 0:
                    raise ValueError(f"{campo} no numérico o cero en una mesa ordinaria: {fila[:7]}")
            if not r["MESA"]:
                raise ValueError(f"Mesa vacía: {fila[:7]}")
            clave = (province, f"{int(r['CODIGO_MUNICIPIO']):03d}", f"{int(r['DISTRITO']):02d}", f"{int(r['SECCION']):03d}", r["MESA"])
            cusec = "".join(clave[:4])
            votos_origen.add(clave[:4])
            if cusec in remap:  # sección del CSV ausente del seccionado: va a la contenedora con la tabla gobernada; la mesa conserva su origen
                d = remap[cusec]
                clave = (d[:2], d[2:5], d[5:7], d[7:10], f"{r['MESA']}~{cusec[7:]}")
                llevadas[cusec] += n
            if partido in votos[clave]:
                raise ValueError(f"Candidatura repetida en la mesa {clave}: {partido}")
            votos[clave][partido] = n
    origen_cusec = sorted({k[0] + k[1] + k[2] + k[3] for k in votos_origen})
    lista = contract["secciones_ordinarias"]
    huella_lista = hashlib.sha256("".join(c + "\n" for c in origen_cusec).encode("utf-8")).hexdigest()
    if len(origen_cusec) != int(lista["n"]) or huella_lista != str(lista["sha256"]).lower():
        fijas = set()
        if lista.get("lista") and Path(lista["lista"]).is_file():
            fijas = set(Path(lista["lista"]).read_text(encoding="utf-8").split())
        raise ValueError(f"Las secciones ordinarias del CSV no son las fijadas en el contrato: {len(origen_cusec)} (sha256 {huella_lista[:8]}…) frente a "
                         f"{lista['n']} ({str(lista['sha256'])[:8]}…)" + (f"; de más: {sorted(set(origen_cusec) - fijas)[:5]}, de menos: {sorted(fijas - set(origen_cusec))[:5]}" if fijas else ""))
    ordinarias: dict[str, int] = defaultdict(int)
    for por_partido in votos.values():
        for partido, n in por_partido.items():
            ordinarias[partido] += n
    esperados = {p: int(v) - int(official["cera"]["partidos"].get(p, 0)) for p, v in official["partidos"].items()}
    if dict(ordinarias) != esperados:
        dif = {p: (ordinarias.get(p, 0), esperados.get(p)) for p in sorted(set(ordinarias) | set(esperados)) if ordinarias.get(p, 0) != esperados.get(p)}
        raise ValueError(f"Las mesas ordinarias no suman el reparto oficial menos el CERA (partido: (mesas, oficial−CERA)): {dif}")
    if dict(cera) != {p: int(v) for p, v in official["cera"]["partidos"].items()}:
        raise ValueError(f"El CERA del fichero no es el declarado en el contrato: {dict(cera)}")
    resumen = {
        "polling_stations": len(votos),
        "sections": len({k[:4] for k in votos}),
        "candidate_votes": sum(ordinarias.values()),
        "parties": len(ordinarias),
    }
    for key, value in resumen.items():
        if int(expected[key]) != value:
            raise ValueError(f"CSV de La Rioja {key}: {value} != {expected[key]} (contrato)")
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=OUTPUT_FIELDS)
        writer.writeheader()
        for clave in sorted(votos):
            prov, muni, dist, sec, mesa = clave
            for partido in sorted(votos[clave]):
                writer.writerow({"codigo_ccaa": ccaa, "codigo_provincia": prov, "codigo_municipio": muni, "codigo_distrito": dist,
                                 "codigo_seccion": sec, "codigo_mesa": mesa, "partido": partido, "votos": votos[clave][partido]})
    return {"schema": "ddd.infoelectoral-conversion/1.0", "election_id": contract["election_id"], "source_sha256": actual_sha,
            "province": province, **resumen,
            "cera_excluded": {"records": cera_filas, "candidate_votes": sum(cera.values()), "municipio": cera_municipio},
            "secciones_llevadas": {k: {"a": remap[k], "votos": v} for k, v in sorted(llevadas.items())},
            "csv_sha256": _sha256(out_csv)}


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    rs = sub.add_parser("resolve")
    cv = sub.add_parser("convert")
    for p in (rs, cv):
        p.add_argument("--election-id", required=True)
        p.add_argument("--territory-id", required=True)
        p.add_argument("--election-date", required=True)
        p.add_argument("--root-dir", type=Path, default=Path("."))
        p.add_argument("--output", type=Path)
    cv.add_argument("--zip", type=Path, required=True)
    cv.add_argument("--csv", type=Path, required=True)
    ns = ap.parse_args()
    try:
        contract = resolve(election_id=ns.election_id, territory_id=ns.territory_id,
                           election_date=ns.election_date, root_dir=ns.root_dir)
    except DatosOficialesPendientes as exc:
        if os.environ.get("ENSAYO") == "true":
            raise SystemExit(3)
        print(f"ELECCION_SIN_DATOS_OFICIALES territorio={ns.territory_id} election_id={ns.election_id}")
        print(f"::error::ELECCION_SIN_DATOS_OFICIALES territorio={ns.territory_id} election_id={ns.election_id}: {exc}")
        raise SystemExit(4)
    except KeyError:
        raise SystemExit(3)
    payload = contract if ns.cmd == "resolve" else convert(ns.zip, contract, ns.csv)
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if ns.output:
        ns.output.write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()
