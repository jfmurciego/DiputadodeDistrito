#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Votos por sección de las Asambleas de Ceuta (aut18) y Melilla (aut19) 2023, desde el fichero oficial por mesa de Interior (T-676).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.2 · FECHA: 2026-12-10 · ESTADO: candidato
CAMBIOS: 1.0.2 (T-785): `construir(…, run=None)` recibe el run M08 (el de COMUNIDADES solo es el valor por defecto de la CLI) y `verificar_origen` comprueba el sha256 de cada recorte contra ORIGEN.json: así `reagregar_votos_aut` (P77) regenera aut18 y aut19 sobre cualquier run sin editar este fichero. Mismos datos y mismas salidas.
CAMBIOS: 1.0.1 (T-746e): el run M08 vigente de aut18 y aut19 pasa a 47598808416 (P00 del 06-12; antes 43755466122 y 43755885850); sin otro cambio.
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: archivo/legacy/herramientas/adaptador_infoelectoral_asambleas_2023_v1.0.1_20261206.py
MOTIVO: T-676. Ceuta y Melilla no tienen parlamento autonómico: su Asamblea se elige el día de las elecciones locales (Estatutos,
  LO 1/1995 y LO 2/1995, arts. 7 y 8.3; texto del BOE en datos/fuentes/estatutos_asambleas/). El fichero de municipales de Interior del 28-05-2023
  (04202305_MESA.zip, release `fuente-infoelectoral-municipales-202305`) trae sus mesas como municipios 51001 y 52001.
QUÉ HACE: `extraer` recorta del ZIP (verificado por sha256) las filas de las comunidades 18 y 19 de los ficheros 03, 07, 08, 09 y 10 y las guarda
  tal cual en datos/fuentes/infoelectoral_asambleas_2023/ (ORIGEN.json: organismo, fecha, bytes, sha256 del ZIP y de cada recorte).
  `construir` suma los votos de las mesas por sección y partido (sigla de la fuente tal cual), los lleva al distrito del mapa vigente con
  `doble_vuelta_votos_aut.construir` (nivel sección) y escribe `datos/resultados/doble_vuelta_autonomicas/<aut>/202305/` con `procedencia: oficial` (D-259).
  Cuadre D-17 (TOPE_D17 0,005): el total oficial de la comunidad (fichero 08, sin mirar las mesas; contrastado con el 07) frente a la suma de mesas.
  Lo que el total oficial trae y las mesas no es el CERA DERIVADO (decisión del Planificador, T-676/T-681): total oficial − suma de mesas, porque en
  municipales los ficheros de mesas no incluyen el CERA (FICHEROS.doc de Interior, guardado con su sha256). No es una cifra oficial de CERA: el MANIFEST
  la declara derivada (votos, votantes, blancos, nulos y censo) y va a `fuera_de_distritos`; no se reparte. REGLA DEL CERA DERIVADO (Planificador, más
  estricta que D-17): se acepta solo si (1) no es negativo, (2) es ≤ 2 % del total oficial, (3) su participación es menor que la de las mesas y (4) la
  exclusión está documentada en un fichero oficial con sha256 (FICHEROS.doc); si falla cualquiera, `cuadre.ok` es falso y la comunidad queda apartada.
NO HACE: descargar, lanzar ni publicar.
Uso: python motor/herramientas/adaptador_infoelectoral_asambleas_2023.py extraer --zip 04202305_MESA.zip
     python motor/herramientas/adaptador_infoelectoral_asambleas_2023.py construir [--aut aut18 aut19]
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

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import doble_vuelta_votos_aut as dv  # noqa: E402

ORIGEN_DIR = "datos/fuentes/infoelectoral_asambleas_2023"
SALIDA_DIR = "datos/resultados/doble_vuelta_autonomicas"
ELECCION = "202305"
TOPE_D17 = dv.TOPE_D17
TOPE_CERA_DERIVADO = 0.02  # regla del CERA derivado de D-17 (Planificador, 02-12): como mucho el 2 % del total oficial
CITA_EXCLUSION = "no constarán datos procedentes del C.E.R.A. ni de mesas de municipios de menos de 250 habitantes"
ZIP_SHA256 = "20dac696cd2efaa63c9346384ddb682f3da4fda92c6af67447159a60f1ab0de3"
ZIP_BYTES = 8503878
FICHEROS_DOC_SHA256 = "b441f5f5f2f3d61943d17f27db8f190b9788cbd1fcaa3976853fb2d98a2d37a5"  # FICHEROS.doc del ZIP: formatos de Interior
RELEASE = {"repositorio": "jfmurciego/DiputadodeDistrito", "tag": "fuente-infoelectoral-municipales-202305",
           "asset": "04202305_MESA.zip", "asset_id": 822311342}
ORGANISMO = "Ministerio del Interior (Infoelectoral)"
FECHA_ELECCION = "2023-05-28"
# código de comunidad del fichero → (territory_id, provincia INE, nombre, run M08 vigente de la composición)
COMUNIDADES = {"18": ("aut18", "51", "Ceuta", "47598808416"), "19": ("aut19", "52", "Melilla", "47598808416")}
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
        doc = z.read("FICHEROS.doc")
    if sha256(doc) != FICHEROS_DOC_SHA256:
        raise ValueError(f"FICHEROS.doc no es el fijado: {sha256(doc)}")
    (destino / "FICHEROS.doc").write_bytes(doc)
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
              "documento_formatos": {"nombre": "FICHEROS.doc", "bytes": len(doc), "sha256": FICHEROS_DOC_SHA256,
                                     "dice": "no constarán datos procedentes del C.E.R.A. ni de mesas de municipios de menos de 250 habitantes"},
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
    m09 = [l for l in L["09"] if l[9:11] == com]
    mesas = {"cand": sum(int(l[79:86]) for l in m09), "blancos": sum(int(l[65:72]) for l in m09), "nulos": sum(int(l[72:79]) for l in m09),
             "censo": sum(int(l[30:37]) for l in m09)}
    ofi08: dict[str, int] = {}
    for l in L["08"]:
        if l[9:11] == com and l[11:13] == "99":  # total de comunidad (provincia 99)
            ofi08[siglas[l[14:20]] if l[14:20] in siglas else l[14:20]] = int(l[20:28])
    # fila oficial de la comunidad del fichero 07 (provincia 99): censo de escrutinio, blancos, nulos y votos a candidaturas
    f07 = [l for l in L["07"] if l[9:11] == com and l[11:13] == "99"]
    if len(f07) != 1:
        raise ValueError(f"fichero 07: {len(f07)} filas de comunidad {com}")
    o = f07[0]
    return {"por_seccion": dict(por_seccion), "por_partido": dict(por_partido), "mesas": mesas,
            "oficial_08": ofi08, "oficial_07": {"cand": int(o[141:149]), "blancos": int(o[125:133]), "nulos": int(o[133:141]), "censo": int(o[85:93])}}


def exclusion_documentada(origen: Path) -> bool:
    """Condición 4: `FICHEROS.doc` de Interior está en el repositorio, con el sha256 fijado, y trae la cita que excluye el CERA de los ficheros de mesas."""
    f = origen / "FICHEROS.doc"
    if not f.is_file():
        return False
    b = f.read_bytes()
    return sha256(b) == FICHEROS_DOC_SHA256 and CITA_EXCLUSION.encode("cp1252") in b


def cuadre(d: dict, documentado: bool = False) -> dict:
    """D-17 con CERA derivado: el total oficial de la comunidad (08, contrastado con el 07) frente a la suma de mesas; la diferencia (votos, blancos,
    nulos, votantes y censo) es el CERA DERIVADO. Sin cifras a mano: todo sale del fichero.
    REGLA DEL CERA DERIVADO (más estricta que D-17, no la relaja): se acepta SOLO si (1) no es negativo, (2) es ≤ 2 % del total oficial, (3) su participación es
    menor que la de las mesas y (4) la exclusión del CERA está documentada en un fichero oficial con sha256 (`documentado`; por defecto NO, falla cerrado).
    Si falla cualquiera, `dentro_tope_d17` es falso (`cuadre.ok=false`) y el defecto queda en el bruto."""
    of, me = d["oficial_07"], d["mesas"]
    of08 = sum(d["oficial_08"].values())
    if of08 != of["cand"]:
        raise ValueError(f"el total oficial no cuadra entre los ficheros 08 ({of08}) y 07 ({of['cand']})")
    if sum(d["por_partido"].values()) != me["cand"]:
        raise ValueError("los ficheros 09 y 10 no suman lo mismo")
    cera = {"votos_candidaturas": of["cand"] - me["cand"], "blancos": of["blancos"] - me["blancos"], "nulos": of["nulos"] - me["nulos"],
            "censo": of["censo"] - me["censo"]}
    cera["votantes"] = cera["votos_candidaturas"] + cera["blancos"] + cera["nulos"]
    votantes_mesas = me["cand"] + me["blancos"] + me["nulos"]
    cera["participacion"] = round(cera["votantes"] / cera["censo"], 4) if cera["censo"] > 0 else None
    cera["participacion_mesas"] = round(votantes_mesas / me["censo"], 4)
    cera["sobre_total_oficial"] = round(cera["votos_candidaturas"] / of08, 6) if of08 else 0.0
    cond = {"no_negativo": all(cera[k] >= 0 for k in ("votos_candidaturas", "blancos", "nulos")) and cera["censo"] > 0,
            "hasta_2_por_ciento": cera["sobre_total_oficial"] <= TOPE_CERA_DERIVADO,
            "participacion_menor_que_mesas": cera["participacion"] is not None and cera["participacion"] < cera["participacion_mesas"],
            "exclusion_documentada": bool(documentado)}
    aceptado = all(cond.values())
    bruto = cera["sobre_total_oficial"]
    defecto = 0.0 if aceptado else bruto  # con CERA derivado aceptado, la fuente por mesa cubre el total oficial sin CERA
    cera["origen"] = "derivado"  # a diferencia de aut14, donde `cera_votos_a_candidaturas_excluidos` es una cifra oficial
    cera["nota"] = "derivado (total oficial − suma de mesas); no es una cifra oficial de CERA"
    cera["condiciones"] = cond
    cera["tope_cera_derivado"] = TOPE_CERA_DERIVADO
    return {"total_oficial": of08, "votos_mesas": me["cand"], "cera_origen": "derivado", "cera_derivado": cera, "defecto_frente_total_bruto": bruto,
            "defecto_frente_total": defecto, "tope_d17": TOPE_D17, "dentro_tope_d17": aceptado and defecto <= TOPE_D17,
            "dif_max_partido": max(abs(o - d["por_partido"].get(s, 0)) for s, o in d["oficial_08"].items())}


def verificar_origen(origen: Path) -> None:
    """Falla cerrado si un recorte no tiene el sha256 que declara ORIGEN.json (la fuente oficial recortada no se toca)."""
    info = json.loads((origen / "ORIGEN.json").read_text(encoding="utf-8"))
    for k, n in FICHEROS.items():
        nombre = _recorte(n)
        h = sha256((origen / nombre).read_bytes())
        if h != info["recortes"][nombre]["sha256"]:
            raise ValueError(f"recorte {nombre}: sha256 {h} distinto del de ORIGEN.json")


def construir(aut: str, origen: Path = ROOT / ORIGEN_DIR, salida_base: Path = ROOT / SALIDA_DIR, raiz: Path = ROOT, run: str | None = None) -> dict:
    com = next(c for c, v in COMUNIDADES.items() if v[0] == aut)
    run = str(run) if run else COMUNIDADES[com][3]
    verificar_origen(origen)
    d = leer(origen, com)
    c = cuadre(d, exclusion_documentada(origen))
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
                     "zip_sha256": info["sha256"], "zip_bytes": info["bytes"], "formatos_sha256": info["documento_formatos"]["sha256"],
                     "recortes": {k: v["sha256"] for k, v in info["recortes"].items()}}}
    fuera = {"cera_votos_a_candidaturas_excluidos": c["cera_derivado"]["votos_candidaturas"]}  # clave de aut14; aquí derivado
    m = dv.construir(aut, ELECCION, run, entrada, "seccion", salida, fu, fuera, raiz)
    man_p = salida / "MANIFEST.json"
    man = json.loads(man_p.read_text(encoding="utf-8"))
    man["procedencia"] = "oficial"  # D-259: organismo electoral directo (Ministerio del Interior)
    man["cuadre"].update({k: c[k] for k in ("total_oficial", "cera_origen", "cera_derivado", "defecto_frente_total_bruto", "defecto_frente_total", "tope_d17",
                                            "dentro_tope_d17", "dif_max_partido")})
    man["cuadre"]["ok"] = bool(man["cuadre"]["ok"]) and c["dentro_tope_d17"]
    man["cuadre"]["motivo"] = (f"CERA derivado = total oficial − suma de mesas (FICHEROS.doc de Interior, sha256 {FICHEROS_DOC_SHA256[:8]}…: "
                               "en municipales los ficheros de mesas no incluyen el CERA)"
                               + ("" if man["cuadre"]["ok"] else "; el CERA derivado NO cumple la regla: cuadre no válido"))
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
    b.add_argument("--run", help="run M08 (por defecto el de COMUNIDADES)")
    a = ap.parse_args(argv)
    if a.cmd == "extraer":
        print(json.dumps(extraer(a.zip, a.destino)["recortes"], indent=1))
        return 0
    for aut in a.aut:
        m = construir(aut, run=a.run)
        print(aut, json.dumps(m["cuadre"], ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
