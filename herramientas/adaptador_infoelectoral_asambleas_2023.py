#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Votos por sección de las Asambleas de Ceuta (aut18) y Melilla (aut19) 2023, desde el fichero oficial por mesa de Interior (T-676).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: T-676. Ceuta y Melilla no tienen parlamento autonómico: su Asamblea se elige el día de las elecciones locales (Estatutos,
  LO 1/1995 y LO 2/1995, arts. 7 y 8.3; texto del BOE en fuentes/estatutos_asambleas/). El fichero de municipales de Interior del 28-05-2023
  (04202305_MESA.zip, release `fuente-infoelectoral-municipales-202305`) trae sus mesas como municipios 51001 y 52001.
QUÉ HACE: `extraer` recorta del ZIP (verificado por sha256) las filas de las comunidades 18 y 19 de los ficheros 03, 07, 08, 09 y 10 y las guarda
  tal cual en fuentes/infoelectoral_asambleas_2023/ (ORIGEN.json: organismo, fecha, bytes, sha256 del ZIP y de cada recorte).
  `construir` suma los votos de las mesas por sección y partido (sigla de la fuente tal cual), los lleva al distrito del mapa vigente con
  `doble_vuelta_votos_aut.construir` (nivel sección) y escribe `datos/resultados/doble_vuelta_autonomicas/<aut>/202305/` con `procedencia: oficial` (D-259).
  Cuadre D-17 (TOPE_D17 0,005): el total oficial de la comunidad (fichero 08, sin mirar las mesas; contrastado con el 07) frente a la suma de mesas.
  Lo que el total oficial trae y las mesas no (votos sin mesa en el fichero) va a `fuera_de_distritos`, no se reparte.
NO HACE: descargar, lanzar ni publicar.
Uso: python herramientas/adaptador_infoelectoral_asambleas_2023.py extraer --zip 04202305_MESA.zip
     python herramientas/adaptador_infoelectoral_asambleas_2023.py construir [--aut aut18 aut19]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import tempfile
import zipfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "herramientas"))
import doble_vuelta_votos_aut as dv  # noqa: E402

ORIGEN_DIR = "fuentes/infoelectoral_asambleas_2023"
SALIDA_DIR = "datos/resultados/doble_vuelta_autonomicas"
ELECCION = "202305"
TOPE_D17 = dv.TOPE_D17
ZIP_SHA256 = "20dac696cd2efaa63c9346384ddb682f3da4fda92c6af67447159a60f1ab0de3"
ZIP_BYTES = 8503878
RELEASE = {"repositorio": "jfmurciego/DiputadodeDistrito", "tag": "fuente-infoelectoral-municipales-202305",
           "asset": "04202305_MESA.zip", "asset_id": 822311342}
ORGANISMO = "Ministerio del Interior (Infoelectoral)"
FECHA_ELECCION = "2023-05-28"
# código de comunidad del fichero → (territory_id, provincia INE, nombre, run M08 vigente de la composición)
COMUNIDADES = {"18": ("aut18", "51", "Ceuta", "43755466122"), "19": ("aut19", "52", "Melilla", "43755885850")}
FICHEROS = {"03": "03042305.DAT", "07": "07042305.DAT", "08": "08042305.DAT", "09": "09042305.DAT", "10": "10042305.DAT"}


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _recorte(nombre: str) -> str:
    return nombre.replace(".DAT", "_18_19.DAT")


def _lineas(b: bytes) -> list[str]:
    return b.decode("latin-1").splitlines()


def extraer(zip_path: Path, destino: Path) -> dict:
    """Recorta del ZIP las filas de Ceuta y Melilla. Para si el ZIP no es el fijado (sha256 y bytes)."""
    datos = zip_path.read_bytes()
    if len(datos) != ZIP_BYTES or sha256(datos) != ZIP_SHA256:
        raise ValueError(f"el ZIP no es el fijado: {len(datos)} bytes, sha256 {sha256(datos)}")
    destino.mkdir(parents=True, exist_ok=True)
    con = {}
    with zipfile.ZipFile(zip_path) as z:
        crudo = {k: _lineas(z.read(n)) for k, n in FICHEROS.items()}
    for k in ("07", "08", "09", "10"):  # tipo(2) año(4) mes(2) vuelta(1) comunidad(2) …
        con[k] = [l for l in crudo[k] if l[9:11] in COMUNIDADES]
    usadas = {l[23:29] for l in con["10"]}
    con["03"] = [l for l in crudo["03"] if l[8:14] in usadas]
    huellas = {}
    for k, filas in con.items():
        b = ("\n".join(filas) + "\n").encode("latin-1")
        (destino / _recorte(FICHEROS[k])).write_bytes(b)
        huellas[_recorte(FICHEROS[k])] = {"filas": len(filas), "sha256": sha256(b)}
    origen = {"schema": "ddd.fuente-recortada/1.0", "organismo": ORGANISMO, "eleccion": f"Asambleas de Ceuta y Melilla {FECHA_ELECCION}",
              "proceso": "04 Municipales 2023-05 (fichero por mesa)", "release": RELEASE, "bytes": ZIP_BYTES, "sha256": ZIP_SHA256,
              "obtenida": "2026-12-02", "formato": "ficheros de posiciones fijas de Infoelectoral (latin-1), filas tal cual de las comunidades 18 y 19",
              "recortes": huellas}
    (destino / "ORIGEN.json").write_text(json.dumps(origen, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return origen


def leer(origen: Path, com: str) -> dict:
    """Mesas, siglas y totales oficiales de una comunidad desde los recortes."""
    L = {k: _lineas((origen / _recorte(n)).read_bytes()) for k, n in FICHEROS.items()}
    siglas = {l[8:14]: l[14:64].strip() for l in L["03"]}
    por_seccion: dict[tuple[str, str], int] = defaultdict(int)
    por_partido: dict[str, int] = defaultdict(int)
    for l in L["10"]:
        if l[9:11] != com:
            continue
        sec = l[11:13] + l[13:16] + l[16:18] + l[18:21]
        if l[21] != " ":
            raise ValueError(f"sección con sufijo {l[18:22]!r}: no prevista")
        s = siglas[l[23:29]]
        por_seccion[(sec, s)] += int(l[29:36])
        por_partido[s] += int(l[29:36])
    mesas = sum(int(l[79:86]) for l in L["09"] if l[9:11] == com)
    ofi08: dict[str, int] = {}
    for l in L["08"]:
        if l[9:11] == com and l[11:13] == "99":  # total de comunidad (provincia 99)
            ofi08[siglas[l[14:20]] if l[14:20] in siglas else l[14:20]] = int(l[20:28])
    # el total oficial «a candidaturas» del fichero 07 (fila de comunidad: provincia 99)
    ofi07 = [int(l[141:149]) for l in L["07"] if l[9:11] == com and l[11:13] == "99"]
    if len(ofi07) != 1:
        raise ValueError(f"fichero 07: {len(ofi07)} filas de comunidad {com}")
    return {"por_seccion": dict(por_seccion), "por_partido": dict(por_partido), "votos_mesas": mesas,
            "oficial_08": ofi08, "oficial_07": ofi07[0]}


def cuadre(d: dict) -> dict:
    """D-17: el total oficial de la comunidad frente a la suma de mesas. Sin cifras a mano: todo sale del fichero."""
    of08 = sum(d["oficial_08"].values())
    if of08 != d["oficial_07"]:
        raise ValueError(f"el total oficial no cuadra entre los ficheros 08 ({of08}) y 07 ({d['oficial_07']})")
    fuera = of08 - d["votos_mesas"]
    defecto = round(fuera / of08, 6) if of08 else 0.0
    if sum(d["por_partido"].values()) != d["votos_mesas"]:
        raise ValueError("los ficheros 09 y 10 no suman lo mismo")
    return {"total_oficial": of08, "votos_mesas": d["votos_mesas"], "votos_no_desglosados_por_mesa": fuera,
            "defecto_frente_total": defecto, "tope_d17": TOPE_D17, "dentro_tope_d17": defecto <= TOPE_D17,
            "dif_max_partido": max(abs(of - d["por_partido"].get(s, 0)) for s, of in d["oficial_08"].items())}


def construir(aut: str, origen: Path = ROOT / ORIGEN_DIR, salida_base: Path = ROOT / SALIDA_DIR, raiz: Path = ROOT) -> dict:
    com = next(c for c, v in COMUNIDADES.items() if v[0] == aut)
    _, _, _, run = COMUNIDADES[com]
    d = leer(origen, com)
    c = cuadre(d)
    salida = salida_base / aut / ELECCION
    salida.mkdir(parents=True, exist_ok=True)
    entrada = salida / "secciones.csv"
    with entrada.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["section_id", "party", "votes"])
        for (sec, p), v in sorted(d["por_seccion"].items()):
            w.writerow([sec, p, v])
    info = json.loads((origen / "ORIGEN.json").read_text(encoding="utf-8"))
    fu = {"fuente": {"organismo": ORGANISMO, "proceso": info["proceso"], "release": RELEASE["tag"], "asset_id": RELEASE["asset_id"],
                     "zip_sha256": info["sha256"], "zip_bytes": info["bytes"],
                     "recortes": {k: v["sha256"] for k, v in info["recortes"].items()}}}
    fuera = {"votos_no_desglosados_por_mesa": c["votos_no_desglosados_por_mesa"]}
    m = dv.construir(aut, ELECCION, run, entrada, "seccion", salida, fu, fuera, raiz)
    man_p = salida / "MANIFEST.json"
    man = json.loads(man_p.read_text(encoding="utf-8"))
    man["procedencia"] = "oficial"  # D-259: organismo electoral directo (Ministerio del Interior)
    man["cuadre"].update({k: c[k] for k in ("total_oficial", "defecto_frente_total", "tope_d17", "dentro_tope_d17", "dif_max_partido")})
    man["cuadre"]["ok"] = bool(man["cuadre"]["ok"]) and c["dentro_tope_d17"]
    if not man["cuadre"]["ok"]:
        man["cuadre"]["motivo"] = ("el total oficial de la comunidad trae votos que el fichero por mesa no desglosa; "
                                   "superan el tope D-17 de votos fuera de distritos")
    man_p.write_text(json.dumps(man, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    entrada.unlink()  # el CSV de entrada se reconstruye de los recortes; en el MANIFEST queda su sha256
    return man


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("extraer")
    e.add_argument("--zip", type=Path, required=True)
    e.add_argument("--destino", type=Path, default=ROOT / ORIGEN_DIR)
    b = sub.add_parser("construir")
    b.add_argument("--aut", nargs="+", default=[v[0] for v in COMUNIDADES.values()])
    a = ap.parse_args(argv)
    if a.cmd == "extraer":
        print(json.dumps(extraer(a.zip, a.destino)["recortes"], indent=1))
        return 0
    for aut in a.aut:
        m = construir(aut)
        print(aut, json.dumps(m["cuadre"], ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
