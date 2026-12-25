#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Contraste de la población recién medida (INE 65034) con las cifras oficiales del real decreto (M-A1-07, auditoría 18-12-2026).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Puerta viva de población frente al real decreto
FECHA: 2026-12-18
ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: el contraste del INE 65034 con el RD 1117/2025 era estático (un CSV y un test, T-586/T-594): una edición nueva del padrón no se
  contrastaba sola. Esta herramienta lo repite con lo que mide cada P11. Solo avisa: bloquear es decisión del propietario (`--bloquear`).
ANTERIOR: ninguna (fichero nuevo)
QUÉ HACE: suma el padrón por sección (INE 65034: Periodo = año, Sexo «Total», Edad «Todas las edades») por provincia, lo compara con
  `motor/configuracion/poblacion_oficial_provincias_<año>-01-01.csv` (cifras del real decreto, con el sha256 de su XML en la cabecera) y emite
  `::warning::` si |Δ| supera las tolerancias YA aprobadas (documentacion/registro/2026-11-30_t586-poblacion-2025-nacionales.md, D-236 B):
  1,5 % por provincia y 0,1 % en España. El contraste de España solo vale con las 52 provincias; con un conjunto parcial (un territorio
  de P11) se avisa con `::notice::` y se contrasta cada provincia. Solo biblioteca estándar: corre en el job sin instalar nada.
  Sale con 0 aunque avise; con `--bloquear` sale con 1 si hay un aviso. Un padrón ilegible o un año sin cifra oficial no se compara:
  `::warning::`/`::notice::` y 0 (con `--bloquear`, el ilegible sale con 1).
USO: python motor/herramientas/contrastar_poblacion_rd.py --paquete .ddd-source-package --anio 2025 [--resumen "$GITHUB_STEP_SUMMARY"]
     python motor/herramientas/contrastar_poblacion_rd.py --padron 65034.csv.zip --anio 2025 [--bloquear]
  `--paquete`: directorio o ZIP con `inventario_fuentes.json` y `materialized/<path>` (formato de adquirir_fuentes_oficiales; fuente `role: population`).
  `--padron`: el CSV del INE 65034 (o un ZIP con un único CSV), nacional o ya filtrado.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import zipfile
from fractions import Fraction
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]
OFICIAL = "motor/configuracion/poblacion_oficial_provincias_{anio}-01-01.csv"
TOLERANCIA_PROVINCIA = Fraction(15, 1000)  # 1,5 % por provincia (aprobada, D-236 B)
TOLERANCIA_ESPANA = Fraction(1, 1000)  # 0,1 % en España (aprobada, D-236 B)
ROL_POBLACION = "population"
COLUMNAS = {"section_id": "Secciones", "population": "Total", "year": "Periodo", "sex": "Sexo", "age": "Edad"}
SEXO_TOTAL, EDAD_TOTAL = "Total", "Todas las edades"


class PadronIlegible(Exception):
    """El padrón no se puede leer sin ambigüedad: no se compara a ciegas."""


def _pct(fraccion: Fraction) -> str:
    return f"{float(fraccion) * 100:+.3f}".replace(".", ",") + " %"


def _seccion(valor: object) -> str:
    digitos = "".join(c for c in str(valor or "") if c.isdigit())
    if not digitos:
        return ""
    return digitos.zfill(10)[:10]


def _delimitador(cabecera: str) -> str:
    cuentas = {d: cabecera.count(d) for d in ("\t", ";", ",")}
    mejor = max(cuentas, key=cuentas.get)
    if cuentas[mejor] == 0:
        raise PadronIlegible("no se reconoce un CSV delimitado")
    return mejor


def leer_padron(payload: bytes, anio: int) -> dict[str, int]:
    """Provincia (2 cifras) → suma de la población de sus secciones del año, con los filtros de la adquisición (Sexo y Edad totales)."""
    try:
        if zipfile.is_zipfile(io.BytesIO(payload)):
            with zipfile.ZipFile(io.BytesIO(payload)) as zf:
                miembros = [n for n in zf.namelist() if not n.endswith("/") and n.lower().endswith((".csv", ".tsv", ".txt"))
                            and "__macosx/" not in n.lower()]
                if len(miembros) != 1:
                    raise PadronIlegible(f"el ZIP de población debe traer un único CSV y trae {len(miembros)}")
                payload = zf.read(miembros[0])
        texto = payload.decode("utf-8-sig")
        lector = csv.DictReader(io.StringIO(texto, newline=""), delimiter=_delimitador(texto.splitlines()[0] if texto.strip() else ""))
        faltan = [c for c in COLUMNAS.values() if c not in (lector.fieldnames or [])]
        if faltan:
            raise PadronIlegible(f"CSV de población sin las columnas {faltan}")
        vistas: set[str] = set()
        por_provincia: dict[str, int] = {}
        for fila in lector:
            if str(fila.get(COLUMNAS["year"], "")).strip() != str(anio):
                continue
            if str(fila.get(COLUMNAS["sex"], "")).strip() != SEXO_TOTAL or str(fila.get(COLUMNAS["age"], "")).strip() != EDAD_TOTAL:
                continue
            cusec = _seccion(fila.get(COLUMNAS["section_id"]))
            if not cusec:  # fila de nivel nacional, provincial o municipal: no es una sección
                continue
            valor = re.sub(r"[.\s\"]", "", str(fila.get(COLUMNAS["population"]) or ""))
            if not valor.isdigit():  # «.» o «..»: el INE no publica esa sección
                continue
            if cusec in vistas:
                raise PadronIlegible(f"sección {cusec} repetida en el año {anio}")
            vistas.add(cusec)
            por_provincia[cusec[:2]] = por_provincia.get(cusec[:2], 0) + int(valor)
    except PadronIlegible:
        raise
    except (ValueError, UnicodeDecodeError, zipfile.BadZipFile, csv.Error) as exc:
        raise PadronIlegible(f"padrón ilegible ({type(exc).__name__}: {exc})") from exc
    if not por_provincia:
        raise PadronIlegible(f"el padrón no tiene secciones del año {anio} con Sexo «{SEXO_TOTAL}» y Edad «{EDAD_TOTAL}»")
    return por_provincia


def leer_paquete(ruta: Path) -> bytes:
    """Bytes de la fuente `role: population` de un paquete P11 (directorio o ZIP con `inventario_fuentes.json` y `materialized/<path>`)."""
    ruta = Path(ruta)

    def leer(nombre: str) -> bytes:
        limpio = PurePosixPath(nombre)
        if limpio.is_absolute() or ".." in limpio.parts:
            raise PadronIlegible(f"ruta insegura en el inventario: {nombre!r}")
        try:
            if ruta.is_dir():
                return (ruta / nombre).read_bytes()
            with zipfile.ZipFile(ruta) as zf:
                return zf.read(nombre)
        except (KeyError, OSError, zipfile.BadZipFile) as exc:
            raise PadronIlegible(f"{ruta}: falta {nombre}") from exc

    try:
        fuentes = json.loads(leer("inventario_fuentes.json").decode("utf-8-sig"))["sources"]
    except (ValueError, KeyError, TypeError) as exc:
        raise PadronIlegible(f"{ruta}: inventario_fuentes.json ilegible ({exc})") from exc
    candidatas = [f for f in fuentes if isinstance(f, dict) and f.get("role") == ROL_POBLACION]
    if len(candidatas) != 1 or not candidatas[0].get("path"):
        raise PadronIlegible(f"{ruta}: se esperaba una única fuente con role={ROL_POBLACION} y path (hay {len(candidatas)})")
    return leer("materialized/" + str(candidatas[0]["path"]).lstrip("/"))


def leer_oficial(anio: int, raiz: Path = ROOT) -> dict[str, tuple[str, int]] | None:
    """Código de provincia → (nombre del BOE, cifra oficial) del RD de ese año; None si el repositorio no tiene cifras de ese año."""
    ruta = Path(raiz) / OFICIAL.format(anio=anio)
    if not ruta.is_file():
        return None
    lineas = [linea for linea in ruta.read_text(encoding="utf-8").splitlines() if not linea.startswith("#")]
    return {f["codigo"]: (f["provincia_boe"], int(f["poblacion"])) for f in csv.DictReader(lineas)}


def contrastar(padron: dict[str, int], oficial: dict[str, tuple[str, int]]) -> dict:
    """Δ por provincia y, con las provincias del real decreto al completo, en España; marca lo que supera las tolerancias aprobadas."""
    filas = []
    for codigo in sorted(padron):
        if codigo not in oficial:
            filas.append({"codigo": codigo, "nombre": "", "padron": padron[codigo], "oficial": None, "delta": None, "fraccion": None,
                          "fuera": True, "motivo": "sin cifra oficial"})
            continue
        nombre, cifra = oficial[codigo]
        delta = padron[codigo] - cifra
        fraccion = Fraction(delta, cifra)
        filas.append({"codigo": codigo, "nombre": nombre, "padron": padron[codigo], "oficial": cifra, "delta": delta, "fraccion": fraccion,
                      "fuera": abs(fraccion) > TOLERANCIA_PROVINCIA, "motivo": "provincia"})
    completo = set(oficial) <= set(padron)
    espana = None
    if completo:
        total_padron, total_oficial = sum(padron[c] for c in oficial), sum(v for _, v in oficial.values())
        fraccion = Fraction(total_padron - total_oficial, total_oficial)
        espana = {"padron": total_padron, "oficial": total_oficial, "delta": total_padron - total_oficial, "fraccion": fraccion,
                  "fuera": abs(fraccion) > TOLERANCIA_ESPANA}
    return {"provincias": filas, "espana": espana, "provincias_medidas": len(padron), "provincias_oficiales": len(oficial)}


def avisos(resultado: dict, anio: int) -> list[str]:
    """Líneas `::warning::` / `::notice::` del contraste."""
    lineas = []
    for f in resultado["provincias"]:
        if f["oficial"] is None:
            lineas.append(f"::warning::POBLACION_RD_PROVINCIA_SIN_CIFRA {f['codigo']}: el padrón de {anio} la mide ({f['padron']}) y el real decreto no la lista")
        elif f["fuera"]:
            lineas.append(f"::warning::POBLACION_RD_PROVINCIA_FUERA_DE_TOLERANCIA {f['codigo']} {f['nombre']}: padrón {anio} {f['padron']} frente al real decreto "
                          f"{f['oficial']} ({f['delta']:+d}, {_pct(f['fraccion'])}); tolerancia aprobada ±{float(TOLERANCIA_PROVINCIA) * 100:.1f} %".replace(".", ","))
    e = resultado["espana"]
    if e is None:
        lineas.append(f"::notice::POBLACION_RD_CONJUNTO_PARCIAL {resultado['provincias_medidas']} de {resultado['provincias_oficiales']} provincias: "
                      "el contraste de España (±0,1 %) solo vale con todas; se contrasta cada provincia")
    elif e["fuera"]:
        lineas.append(f"::warning::POBLACION_RD_ESPANA_FUERA_DE_TOLERANCIA padrón {anio} {e['padron']} frente al real decreto {e['oficial']} "
                      f"({e['delta']:+d}, {_pct(e['fraccion'])}); tolerancia aprobada ±{float(TOLERANCIA_ESPANA) * 100:.1f} %".replace(".", ","))
    return lineas


def tabla_markdown(resultado: dict, anio: int) -> str:
    filas = ["### Contraste de población con el real decreto", "",
             f"Padrón INE 65034 de {anio} (suma de secciones) frente a la cifra oficial del RD; tolerancias aprobadas: ±1,5 % por provincia, ±0,1 % en España.", "",
             "| Provincia | Padrón | Real decreto | Δ | Δ % | |", "|---|---:|---:|---:|---:|---|"]
    for f in resultado["provincias"]:
        if f["oficial"] is None:
            filas.append(f"| {f['codigo']} | {f['padron']} | – | – | – | sin cifra oficial |")
        else:
            filas.append(f"| {f['codigo']} {f['nombre']} | {f['padron']} | {f['oficial']} | {f['delta']:+d} | {_pct(f['fraccion'])} | {'FUERA' if f['fuera'] else 'ok'} |")
    e = resultado["espana"]
    if e is not None:
        filas.append(f"| **España** | {e['padron']} | {e['oficial']} | {e['delta']:+d} | {_pct(e['fraccion'])} | {'FUERA' if e['fuera'] else 'ok'} |")
    return "\n".join(filas) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    origen = ap.add_mutually_exclusive_group(required=True)
    origen.add_argument("--paquete", type=Path, help="paquete P11 (directorio o ZIP con inventario_fuentes.json y materialized/)")
    origen.add_argument("--padron", type=Path, help="CSV del INE 65034 o ZIP con un único CSV")
    ap.add_argument("--anio", type=int, default=2025, help="periodo del padrón y año de las cifras del real decreto (por defecto 2025)")
    ap.add_argument("--raiz", type=Path, default=ROOT)
    ap.add_argument("--resumen", type=Path, help="añade la tabla en Markdown a este fichero (p. ej. $GITHUB_STEP_SUMMARY)")
    ap.add_argument("--bloquear", action="store_true", help="sale con 1 si hay algún aviso (decisión del propietario; por defecto solo avisa)")
    a = ap.parse_args(argv)
    oficial = leer_oficial(a.anio, a.raiz)
    if oficial is None:
        print(f"::notice::POBLACION_RD_SIN_CIFRAS_OFICIALES no hay cifras del real decreto de {a.anio} en {OFICIAL.format(anio=a.anio)}: no se contrasta")
        return 0
    try:
        payload = leer_paquete(a.paquete) if a.paquete else a.padron.read_bytes()
        padron = leer_padron(payload, a.anio)
    except (PadronIlegible, OSError) as exc:
        print(f"::warning::POBLACION_RD_NO_COMPARABLE {exc}")
        return 1 if a.bloquear else 0
    resultado = contrastar(padron, oficial)
    lineas = avisos(resultado, a.anio)
    for linea in lineas:
        print(linea)
    n_fuera = sum(1 for linea in lineas if linea.startswith("::warning::"))
    print(f"población {a.anio}: {resultado['provincias_medidas']} provincias contrastadas con el real decreto, {n_fuera} aviso(s)")
    if a.resumen:
        with a.resumen.open("a", encoding="utf-8") as f:
            f.write(tabla_markdown(resultado, a.anio))
    return 1 if (a.bloquear and n_fuera) else 0


if __name__ == "__main__":
    sys.exit(main())
