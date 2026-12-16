#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Adaptador nacional de las elecciones generales (Congreso) de Infoelectoral por mesa, para cualquier convocatoria.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-16 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: la carga del histórico de generales 1977-2008 (diez convocatorias) necesita un lector que no dependa de un contrato por
  provincia con totales fijados de antemano (`fuente_infoelectoral_mesas.py`, solo 2023). El ZIP oficial `02AAAAMM_MESA.zip` trae todas
  las provincias y la misma estructura de ancho fijo (ficheros 03 candidaturas, 09 mesas y 10 votos por candidatura).
QUÉ HACE: lee un ZIP `02AAAAMM_MESA.zip`, verifica su sha256 si se da, y por cada provincia escribe un CSV largo por mesa con las columnas de
  `fuente_infoelectoral_mesas.OUTPUT_FIELDS` y un `MANIFEST.json` con totales por provincia y sha256 de cada CSV. Excluye el voto exterior
  (CERA, municipio 999) y lo declara. Comprueba, sin datos de memoria: mesa duplicada, voto de una mesa ausente, candidatura sin siglas,
  candidatura repetida en una mesa, y que los votos del fichero 10 sumen los votos a candidaturas del 09 en cada mesa. Falla cerrado.
NO HACE: descargar, subir a R2, lanzar ni publicar; no contrasta con los totales oficiales de la Junta Electoral Central (eso va en el
  contrato de la convocatoria, con su fuente, cuando llegue el ZIP).
Uso: python motor/herramientas/adaptador_infoelectoral_generales.py --zip 02200807_MESA.zip --anio 2008 --mes 03 --salida DIR [--sha256 H] [--provincia 22]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

CERA_MUNICIPIO = "999"
CAMPOS = ("codigo_ccaa", "codigo_provincia", "codigo_municipio", "codigo_distrito",
          "codigo_seccion", "codigo_mesa", "partido", "votos")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for bloque in iter(lambda: fh.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def prefijo(anio: int, mes: str) -> str:
    """Prefijo de los registros: tipo 02 (Congreso) + año + mes, p. ej. 02202307."""
    return f"02{int(anio):04d}{int(mes):02d}"


def nombres_ficheros(anio: int, mes: str) -> dict[str, str]:
    sufijo = f"02{int(anio) % 100:02d}{int(mes):02d}"
    return {"candidaturas": f"03{sufijo}.DAT", "mesas": f"09{sufijo}.DAT", "votos": f"10{sufijo}.DAT"}


def _registros(zf: zipfile.ZipFile, miembro: str):
    with zf.open(miembro) as fh:
        for crudo in fh:
            linea = crudo.decode("iso-8859-1").rstrip("\r\n")
            if linea:
                yield linea


def _entero(linea: str, desde: int, hasta: int) -> int:
    return int(linea[desde - 1:hasta].strip() or "0")


def _clave_mesa(linea: str) -> tuple[str, str, str, str, str]:
    seccion = linea[18:22].strip()
    if not seccion.isdigit():
        raise ValueError(f"Sección no numérica en registro Infoelectoral: {linea[:30]!r}")
    return (linea[11:13], linea[13:16], linea[16:18], f"{int(seccion):03d}", linea[22:23])


def convertir(zip_path: Path, anio: int, mes: str, salida: Path, *, sha256_esperado: str | None = None,
              provincias: set[str] | None = None) -> dict:
    """Convierte el ZIP en un CSV por provincia y devuelve el manifiesto (también escrito en `salida/MANIFEST.json`)."""
    zip_path, salida = Path(zip_path), Path(salida)
    huella = sha256(zip_path)
    if sha256_esperado and huella != sha256_esperado.lower():
        raise ValueError(f"SHA-256 del ZIP Infoelectoral no coincide: {huella}")
    pre = prefijo(anio, mes)
    nombres = nombres_ficheros(anio, mes)
    filtro = {p.zfill(2) for p in provincias} if provincias else None

    siglas: dict[str, str] = {}
    mesas: dict[tuple, dict[str, int]] = {}
    ccaa: dict[str, str] = {}
    cera: dict[str, dict[str, int]] = defaultdict(lambda: {"registros": 0, "blancos": 0, "nulos": 0, "votos_candidaturas": 0})
    votos: dict[tuple, dict[str, int]] = defaultdict(dict)

    with zipfile.ZipFile(zip_path) as zf:
        miembros = set(zf.namelist())
        faltan = [n for n in nombres.values() if n not in miembros]
        if faltan:
            raise ValueError(f"Faltan ficheros en el ZIP: {faltan}")
        for linea in _registros(zf, nombres["candidaturas"]):
            if linea.startswith(pre):
                siglas[linea[8:14]] = linea[14:64].strip()
        for linea in _registros(zf, nombres["mesas"]):
            if not linea.startswith(pre) or (filtro and linea[11:13] not in filtro):
                continue
            blancos, nulos, cand = _entero(linea, 66, 72), _entero(linea, 73, 79), _entero(linea, 80, 86)
            if linea[13:16] == CERA_MUNICIPIO:
                c = cera[linea[11:13]]
                c["registros"] += 1
                c["blancos"] += blancos
                c["nulos"] += nulos
                c["votos_candidaturas"] += cand
                continue
            clave = _clave_mesa(linea)
            if clave in mesas:
                raise ValueError(f"Mesa duplicada en fichero 09: {clave}")
            ccaa[clave[0]] = linea[9:11]
            mesas[clave] = {"censo": _entero(linea, 24, 30), "blancos": blancos, "nulos": nulos, "votos_candidaturas": cand}
        for linea in _registros(zf, nombres["votos"]):
            if not linea.startswith(pre) or (filtro and linea[11:13] not in filtro) or linea[13:16] == CERA_MUNICIPIO:
                continue
            clave = _clave_mesa(linea)
            if clave not in mesas:
                raise ValueError(f"Votos de una mesa ausente del fichero 09: {clave}")
            codigo = linea[23:29]
            if codigo not in siglas:
                raise ValueError(f"Candidatura sin siglas en fichero 03: {codigo}")
            if codigo in votos[clave]:
                raise ValueError(f"Candidatura repetida en la mesa {clave}: {codigo}")
            votos[clave][codigo] = _entero(linea, 30, 36)

    mal = [k for k, f in mesas.items() if sum(votos.get(k, {}).values()) != f["votos_candidaturas"]]
    if mal:
        raise ValueError(f"{len(mal)} mesas con votos del fichero 10 distintos de los del 09; p. ej. {mal[0]}")
    if not mesas:
        raise ValueError("El ZIP no trae ninguna mesa de esa convocatoria")

    por_prov: dict[str, list[tuple]] = defaultdict(list)
    for k in mesas:
        por_prov[k[0]].append(k)
    salida.mkdir(parents=True, exist_ok=True)
    fecha = f"{int(anio):04d}-{int(mes):02d}"
    provincias_out = {}
    for prov in sorted(por_prov):
        claves = sorted(por_prov[prov])
        csv_path = salida / f"generales_{fecha}_{prov}.csv"
        with csv_path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=CAMPOS)
            w.writeheader()
            for k in claves:
                for codigo in sorted(votos[k]):
                    w.writerow({"codigo_ccaa": ccaa[prov], "codigo_provincia": prov, "codigo_municipio": k[1],
                                "codigo_distrito": k[2], "codigo_seccion": k[3], "codigo_mesa": k[4],
                                "partido": siglas[codigo], "votos": votos[k][codigo]})
        v = sum(mesas[k]["votos_candidaturas"] for k in claves)
        b = sum(mesas[k]["blancos"] for k in claves)
        n = sum(mesas[k]["nulos"] for k in claves)
        provincias_out[prov] = {
            "ccaa": ccaa[prov], "mesas": len(claves), "secciones": len({k[:4] for k in claves}),
            "partidos": len({c for k in claves for c in votos[k]}), "censo": sum(mesas[k]["censo"] for k in claves),
            "votos_candidaturas": v, "blancos": b, "nulos": n, "votantes": v + b + n,
            "cera_excluido": dict(cera.get(prov, {"registros": 0, "blancos": 0, "nulos": 0, "votos_candidaturas": 0})),
            "csv": csv_path.name, "csv_sha256": sha256(csv_path),
        }
    manifiesto = {"schema": "ddd.infoelectoral-generales/1.0", "eleccion": fecha, "zip": zip_path.name,
                  "zip_sha256": huella, "provincias": provincias_out}
    (salida / "MANIFEST.json").write_text(json.dumps(manifiesto, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifiesto


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--zip", required=True, type=Path)
    ap.add_argument("--anio", required=True, type=int)
    ap.add_argument("--mes", required=True)
    ap.add_argument("--salida", required=True, type=Path)
    ap.add_argument("--sha256")
    ap.add_argument("--provincia", action="append", help="código INE de 2 cifras; repetible (por defecto, todas)")
    a = ap.parse_args(argv)
    m = convertir(a.zip, a.anio, a.mes, a.salida, sha256_esperado=a.sha256, provincias=set(a.provincia or []) or None)
    print(f"{m['eleccion']}: {len(m['provincias'])} provincias, "
          f"{sum(p['mesas'] for p in m['provincias'].values())} mesas, zip sha256 {m['zip_sha256']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
