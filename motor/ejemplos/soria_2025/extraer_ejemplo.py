#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Extractor del ejemplo reproducible de Soria (M01-M03).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Extracto de Soria con procedencia verificable
FECHA: 2026-12-18
ESTADO: candidato
QUÉ HACE: saca de las dos fuentes oficiales versionadas (`motor/inputs/seccionado_2025.zip` y `motor/inputs/65034.csv.zip`,
  o sus partes en `motor/inputs/partes/`) lo mínimo que M01 necesita para Soria: los 218 registros del seccionado con CPRO 42 y
  las filas de población de esas secciones (Sexo Total, Edad Todas las edades, todos los periodos). Los registros y las filas
  se copian TAL CUAL (ni se reproyecta, ni se simplifica, ni se reescribe un solo byte): el seccionado se corta por registros
  con la biblioteca estándar, sin GDAL. Verifica el sha256 de cada fuente (y de cada parte) antes de leerla.
POR QUÉ ES SEPARADO: el motor no necesita este código; es la prueba de que `datos/` sale de las fuentes oficiales y no de otra cosa.
CAMBIOS: 1.0.0 — fichero nuevo (M-A2-07).
MOTIVO: el contrato de producción de Soria lee fuentes preparadas fuera del repositorio; un tercero no podía reproducir M01-M03
  con solo el repositorio (H-A2-01).
ANTERIOR: ninguna (fichero nuevo)

Uso (desde la raíz del repositorio; no descarga nada y solo escribe en un directorio temporal o en el que se indique):
  python motor/ejemplos/soria_2025/extraer_ejemplo.py verificar [--entradas DIR]
      comprueba el extracto de `datos/` contra su procedencia y lo vuelve a sacar de las fuentes oficiales (≈ 40 s)
  python motor/ejemplos/soria_2025/extraer_ejemplo.py extraer --salida DIR [--entradas DIR]
      escribe el extracto en DIR (así se generó `datos/`)
Salida 0 si todo coincide; 1 si algo no coincide o falta una fuente.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import struct
import sys
import tempfile
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
DATOS = Path(__file__).resolve().parent / "datos"

CPRO = "42"
BASE_SHP = "SECC_CE_20250101"
# Fuentes oficiales: los sha256 son los de `motor/inputs/MANIFEST.sha256` y `motor/inputs/partes/reconstruir_fuentes.sh`.
FUENTES = {
    "seccionado": {"zip": "seccionado_2025.zip",
                   "sha256": "55c9da7e34d3bb3cb725400c35b58e72f4db2ea8321ef91237a89e708d2dbcc4"},
    "padron": {"zip": "65034.csv.zip", "miembro": "65034.csv",
               "sha256": "91d3ff9a90bac1c06e26df97179daa325b65fa77c9209879d6a40333b17057f3"},
}
CABECERA_PADRON = b"\xef\xbb\xbfTotal Nacional\tProvincias\tMunicipios\tSecciones\tSexo\tEdad\tPeriodo\tTotal\r\n"
ZIP_SECCIONADO = "seccionado_soria_2025.zip"
CSV_PADRON = "poblacion_soria_2025.csv"
PROCEDENCIA = "procedencia.json"
# Orden fijo de los miembros del ZIP del extracto (la `.CPG` conserva las mayúsculas de la fuente).
MIEMBROS_SHP = (BASE_SHP + ".shp", BASE_SHP + ".shx", BASE_SHP + ".dbf", BASE_SHP + ".prj", BASE_SHP + ".CPG")


class ErrorEjemplo(Exception):
    pass


def sha256_bytes(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def sha256_fichero(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as fh:
        for bloque in iter(lambda: fh.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


# --- fuentes oficiales ---------------------------------------------------------------------------------------------

def _reconstruir(nombre: str, carpeta_partes: Path, destino: Path, esperado: str) -> Path:
    """Concatena `nombre.partNN` en `destino` comprobando cada parte contra `MANIFEST_PARTES.sha256` y el total."""
    manifiesto = carpeta_partes / "MANIFEST_PARTES.sha256"
    partes = sorted(carpeta_partes.glob(nombre + ".part*"))
    if not partes or not manifiesto.is_file():
        raise ErrorEjemplo(
            f"falta {nombre} en la carpeta de entradas y no hay partes en {carpeta_partes}: "
            "ejecuta motor/inputs/partes/reconstruir_fuentes.sh o indica --entradas")
    declarados = {}
    for linea in manifiesto.read_text(encoding="utf-8").splitlines():
        if linea.strip():
            sha, fichero = linea.split(None, 1)
            declarados[fichero.strip().lstrip("*")] = sha
    total = hashlib.sha256()
    with destino.open("wb") as salida:
        for parte in partes:
            if declarados.get(parte.name) != sha256_fichero(parte):
                raise ErrorEjemplo(f"la parte {parte.name} no coincide con MANIFEST_PARTES.sha256")
            datos = parte.read_bytes()
            total.update(datos)
            salida.write(datos)
    if total.hexdigest() != esperado:
        raise ErrorEjemplo(f"{nombre} reconstruido tiene sha256 {total.hexdigest()}, se esperaba {esperado}")
    return destino


def preparar_fuentes(entradas: Path | None, temporal: Path) -> dict[str, Path]:
    """Ruta de cada ZIP oficial con su sha256 comprobado. Sin el ZIP en `entradas` (por defecto `motor/inputs`) lo
    reconstruye en `temporal` desde las partes versionadas: nunca escribe en `motor/inputs`."""
    carpeta = entradas or (RAIZ / "motor" / "inputs")
    rutas = {}
    for clave, fuente in FUENTES.items():
        ruta = carpeta / fuente["zip"]
        if ruta.is_file():
            if sha256_fichero(ruta) != fuente["sha256"]:
                raise ErrorEjemplo(f"{ruta} no tiene el sha256 oficial {fuente['sha256']}")
            rutas[clave] = ruta
        else:
            rutas[clave] = _reconstruir(fuente["zip"], carpeta / "partes", temporal / fuente["zip"], fuente["sha256"])
    return rutas


# --- seccionado: corte por registros, sin GDAL -----------------------------------------------------------------------

def cortar_shapefile(shp: bytes, shx: bytes, dbf: bytes, cpro: str) -> tuple[bytes, bytes, bytes, int]:
    """Shapefile (.shp, .shx, .dbf) con los registros de la provincia `cpro`, copiados byte a byte de la fuente.
    Solo se recalculan lo que el formato obliga a recalcular: nº de registro, longitud de fichero, caja envolvente y nº de
    registros del .dbf. Devuelve (shp, shx, dbf, nº de registros)."""
    n_total, cabecera_dbf, largo = struct.unpack_from("<IHH", dbf, 4)
    campos, posicion, desplazamiento = {}, 32, 1
    while dbf[posicion] != 0x0D:
        nombre = dbf[posicion:posicion + 11].split(b"\0")[0].decode("ascii")
        campos[nombre] = (desplazamiento, dbf[posicion + 16])
        desplazamiento += dbf[posicion + 16]
        posicion += 32
    inicio, ancho = campos["CPRO"]
    elegidos = []
    for i in range(n_total):
        registro = dbf[cabecera_dbf + i * largo: cabecera_dbf + (i + 1) * largo]
        if registro[0] == 0x2A:
            raise ErrorEjemplo(f"registro {i + 1} marcado como borrado en el .dbf: no se copia sin decidirlo")
        if registro[inicio:inicio + ancho].strip() == cpro.encode("ascii"):
            elegidos.append(i)
    if not elegidos:
        raise ErrorEjemplo(f"el seccionado no tiene registros con CPRO {cpro}")

    cuerpo, indice, dbf_registros, caja = [], [], [], None
    desplazamiento_shp = 100 // 2
    for nuevo, i in enumerate(elegidos, start=1):
        desde, palabras = struct.unpack_from(">ii", shx, 100 + 8 * i)
        contenido = shp[desde * 2 + 8: desde * 2 + 8 + palabras * 2]
        tipo = struct.unpack_from("<i", contenido, 0)[0]
        if tipo != 5:
            raise ErrorEjemplo(f"registro {i + 1}: tipo de forma {tipo}, se esperaba Polygon (5)")
        xmin, ymin, xmax, ymax = struct.unpack_from("<4d", contenido, 4)
        caja = (xmin, ymin, xmax, ymax) if caja is None else (
            min(caja[0], xmin), min(caja[1], ymin), max(caja[2], xmax), max(caja[3], ymax))
        cuerpo.append(struct.pack(">ii", nuevo, palabras) + contenido)
        indice.append(struct.pack(">ii", desplazamiento_shp, palabras))
        desplazamiento_shp += 4 + palabras
        dbf_registros.append(dbf[cabecera_dbf + i * largo: cabecera_dbf + (i + 1) * largo])

    def cabecera(palabras_totales: int) -> bytes:
        c = bytearray(shp[:100])
        struct.pack_into(">i", c, 24, palabras_totales)
        struct.pack_into("<4d", c, 36, *caja)
        return bytes(c)

    shp_nuevo = cabecera(desplazamiento_shp) + b"".join(cuerpo)
    shx_nuevo = cabecera(100 // 2 + 4 * len(elegidos)) + b"".join(indice)
    cab_dbf = bytearray(dbf[:cabecera_dbf])
    struct.pack_into("<I", cab_dbf, 4, len(elegidos))
    dbf_nuevo = bytes(cab_dbf) + b"".join(dbf_registros) + (b"\x1a" if dbf[-1] == 0x1A else b"")
    return shp_nuevo, shx_nuevo, dbf_nuevo, len(elegidos)


def extraer_seccionado(zip_seccionado: Path, cpro: str = CPRO) -> tuple[dict[str, bytes], int]:
    """Miembros del extracto (nombre → bytes, en el orden de MIEMBROS_SHP) y nº de secciones."""
    with zipfile.ZipFile(zip_seccionado) as z:
        por_nombre = {n.rsplit("/", 1)[-1]: n for n in z.namelist() if not n.endswith("/")}
        faltan = [m for m in MIEMBROS_SHP if m not in por_nombre]
        if faltan:
            raise ErrorEjemplo(f"el seccionado oficial no trae {faltan}")
        leidos = {m: z.read(por_nombre[m]) for m in MIEMBROS_SHP}
    shp, shx, dbf, n = cortar_shapefile(leidos[BASE_SHP + ".shp"], leidos[BASE_SHP + ".shx"], leidos[BASE_SHP + ".dbf"], cpro)
    return {BASE_SHP + ".shp": shp, BASE_SHP + ".shx": shx, BASE_SHP + ".dbf": dbf,
            BASE_SHP + ".prj": leidos[BASE_SHP + ".prj"], BASE_SHP + ".CPG": leidos[BASE_SHP + ".CPG"]}, n


def zip_determinista(miembros: dict[str, bytes]) -> bytes:
    """ZIP sin compresión, con fecha y atributos fijos: los mismos bytes en cualquier máquina y versión de Python."""
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", compression=zipfile.ZIP_STORED) as z:
        for nombre, datos in miembros.items():
            info = zipfile.ZipInfo(nombre, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED
            info.create_system = 3
            info.external_attr = 0o644 << 16
            z.writestr(info, datos)
    return salida.getvalue()


# --- padrón ---------------------------------------------------------------------------------------------------------

def extraer_padron(zip_padron: Path, miembro: str, cpro: str = CPRO) -> tuple[bytes, dict]:
    """CSV con la cabecera y las filas literales de las secciones de `cpro` (Sexo Total, Edad Todas las edades, todos los
    periodos). Devuelve (bytes, {filas, secciones, poblacion_2025})."""
    prefijo = cpro.encode("ascii")
    filas, secciones, poblacion = [], set(), 0
    with zipfile.ZipFile(zip_padron) as z, z.open(miembro) as fh:
        cabecera = fh.readline()
        if cabecera != CABECERA_PADRON:
            raise ErrorEjemplo(f"cabecera inesperada en {miembro}: {cabecera!r}")
        for linea in fh:
            if b"\t" + prefijo not in linea:
                continue
            campos = linea.rstrip(b"\r\n").split(b"\t")
            seccion = campos[3] if len(campos) == 8 else b""
            if (seccion[:2] == prefijo and seccion[:10].isdigit() and seccion[10:11] == b" "
                    and campos[4] == b"Total" and campos[5] == b"Todas las edades"):
                filas.append(linea)
                if campos[6] == b"2025":
                    secciones.add(seccion[:10])
                    poblacion += int(campos[7].replace(b".", b""))
    if not filas:
        raise ErrorEjemplo(f"el padrón no tiene secciones de la provincia {cpro}")
    return cabecera + b"".join(filas), {"filas": len(filas), "secciones": len(secciones), "poblacion_2025": poblacion}


# --- extracto completo y procedencia -------------------------------------------------------------------------------

def generar(rutas: dict[str, Path]) -> dict[str, bytes]:
    """nombre del fichero de `datos/` → bytes, incluida la procedencia."""
    miembros, n_secciones = extraer_seccionado(rutas["seccionado"])
    csv, cuenta = extraer_padron(rutas["padron"], FUENTES["padron"]["miembro"])
    if cuenta["secciones"] != n_secciones:
        raise ErrorEjemplo(f"el seccionado trae {n_secciones} secciones y el padrón {cuenta['secciones']}")
    zip_secc = zip_determinista(miembros)
    procedencia = {
        "esquema": "ddd.ejemplo-extracto/1.0",
        "provincia": {"cpro": CPRO, "nombre": "Soria"},
        "fuentes": {
            "seccionado": {"ruta": "motor/inputs/" + FUENTES["seccionado"]["zip"], "sha256": FUENTES["seccionado"]["sha256"]},
            "padron": {"ruta": "motor/inputs/" + FUENTES["padron"]["zip"], "sha256": FUENTES["padron"]["sha256"],
                       "miembro": FUENTES["padron"]["miembro"]},
        },
        "seleccion": {
            "seccionado": "registros de SECC_CE_20250101 con CPRO 42, copiados tal cual (geometría y atributos sin tocar)",
            "padron": "filas literales del padrón con sección de la provincia 42, Sexo Total y Edad Todas las edades, "
                      "todos los periodos",
        },
        "extracto": {
            ZIP_SECCIONADO: {"sha256": sha256_bytes(zip_secc), "bytes": len(zip_secc), "secciones": n_secciones,
                             "miembros": {n: {"sha256": sha256_bytes(d), "bytes": len(d)} for n, d in miembros.items()}},
            CSV_PADRON: {"sha256": sha256_bytes(csv), "bytes": len(csv), **cuenta},
        },
    }
    texto = json.dumps(procedencia, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    return {ZIP_SECCIONADO: zip_secc, CSV_PADRON: csv, PROCEDENCIA: texto.encode("utf-8")}


def comprobar_extracto(carpeta: Path = DATOS) -> list[str]:
    """Discrepancias entre los ficheros de `carpeta` y la procedencia que declaran (sin las fuentes oficiales)."""
    problemas = []
    ruta = carpeta / PROCEDENCIA
    if not ruta.is_file():
        return [f"falta {PROCEDENCIA}"]
    declarado = json.loads(ruta.read_text(encoding="utf-8"))["extracto"]
    for nombre, ficha in declarado.items():
        fichero = carpeta / nombre
        if not fichero.is_file():
            problemas.append(f"falta {nombre}")
        elif sha256_fichero(fichero) != ficha["sha256"]:
            problemas.append(f"{nombre}: el sha256 no es el declarado en {PROCEDENCIA}")
    return problemas


def verificar(entradas: Path | None, carpeta: Path = DATOS) -> list[str]:
    problemas = comprobar_extracto(carpeta)
    with tempfile.TemporaryDirectory(prefix="ddd_ejemplo_soria_") as temporal:
        generado = generar(preparar_fuentes(entradas, Path(temporal)))
    for nombre, datos in generado.items():
        fichero = carpeta / nombre
        if not fichero.is_file():
            problemas.append(f"{nombre}: falta en {carpeta}")
        elif fichero.read_bytes() != datos:
            problemas.append(f"{nombre}: no coincide con lo que sale de las fuentes oficiales")
    return problemas


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    v = sub.add_parser("verificar", help="comprueba datos/ y lo regenera desde las fuentes oficiales")
    e = sub.add_parser("extraer", help="escribe el extracto en un directorio")
    e.add_argument("--salida", required=True, type=Path)
    for p in (v, e):
        p.add_argument("--entradas", type=Path, default=None,
                       help="carpeta con seccionado_2025.zip y 65034.csv.zip (por defecto motor/inputs)")
    args = ap.parse_args(argv)
    try:
        if args.orden == "verificar":
            problemas = verificar(args.entradas)
            for p in problemas:
                print(f"ERROR: {p}", file=sys.stderr)
            if not problemas:
                print("OK: el extracto de datos/ es exactamente lo que sale de las fuentes oficiales verificadas.")
            return 1 if problemas else 0
        with tempfile.TemporaryDirectory(prefix="ddd_ejemplo_soria_") as temporal:
            generado = generar(preparar_fuentes(args.entradas, Path(temporal)))
        args.salida.mkdir(parents=True, exist_ok=True)
        for nombre, datos in generado.items():
            (args.salida / nombre).write_bytes(datos)
            print(f"{sha256_bytes(datos)}  {args.salida / nombre}")
        return 0
    except ErrorEjemplo as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
