#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Lectores de las últimas autonómicas OFICIALES por mesa/sección (T-747h): Islas Baleares, Cantabria, Comunidad Valenciana, Navarra y País Vasco.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-08 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: la P77 de aut04, aut06, aut10, aut15 y aut16 solo disponía del Observatorio (no oficial). Cada organismo publica la
  elección por mesa; aquí se leen, se verifica su sha256 y se llevan al formato de aut14 (`secciones.csv`: section_id, party, votes;
  section_id = CUSEC de 10 cifras = municipio INE de 5 + distrito 2 + sección 3) con un `MANIFEST.json` que lleva el control.
QUÉ HACE: por comunidad, suma las mesas por sección, excluye (y declara) el voto exterior (CERA) y comprueba los totales que
  la propia fuente publica (por provincia o por municipio) y, donde los publica, los escaños.
NO HACE: descargar, subir a R2, lanzar ni publicar; no toca el motor ni las huellas.
Uso: python motor/herramientas/adaptador_oficial_autonomicas.py <vasco|navarra|valencia|cantabria|baleares> --fuente F [--fuente2 F] --salida DIR
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import zipfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Fuente oficial de cada comunidad: URL, sha256 de los bytes bajados dos veces y nombre en el release `fuente-<organismo>-<id>`.
FUENTES = {
    "vasco": {"territory_id": "aut16", "eleccion": "2024-04-21", "organismo": "hauteskundeak-euskadi",
              "url": "https://hauteskundeak.euskadi.eus/contenidos/informacion/w_em_descargas/es_def/adjuntos/csv/P24_c.zip",
              "sha256": "cd42f70f7a177e620f9897a32c6e6b591c4f60e35931494be9fe2873c66190a9", "bytes": 175051},
    "navarra": {"territory_id": "aut15", "eleccion": "2023-05-28", "organismo": "navarra-datos-abiertos",
                "url": "https://datosabiertos.navarra.es/dataset/be88dde7-330c-4b86-aa5c-480514608cbd/resource/56b7ce53-4881-475a-8c79-82da43cb01ed/download/escrutinio_parlamento_mesas_2023.csv",
                "sha256": "e2ac72bdb83f0fb9b026bf5bf44f9060f1be27921d3e5e6a641f524e33dd6fa2", "bytes": 84695},
    "valencia": {"territory_id": "aut10", "eleccion": "2023-05-28", "organismo": "gva-datos-abiertos",
                 "url": "https://dadesobertes.gva.es/dataset/dfbe99da-62d8-4be9-86bd-4ac965abfe03/resource/60f818a5-9ae2-483a-ad31-f61b8d016513/download/resultados-elecciones-autonomicas-1-2023.csv",
                 "sha256": "3a457408c7d9f01048e066ead0c76177d413cc4ae01281e68982c2f6707a486d", "bytes": 13211676},
    "cantabria": {"territory_id": "aut06", "eleccion": "2023-05-28", "organismo": "cantabria-es",
                  "url": "https://www.cantabria.es/documents/16323/31095795/DatEscrut_Def_Auto_2023_Cantabria.xls/1d402f4a-a879-9e12-13c5-f297fe0b0fc8",
                  "sha256": "bf9a7c1453babecde900688fdf7ffceeb66231da4fb00b8ace94b5c85670b6fb", "bytes": 353280,
                  # volcado hoja a hoja del xls con `volcar_cantabria` (xlrd; las celdas numéricas salen como «39.0»); su huella es obligatoria
                  "volcados": {"cantabria_mesas.csv": "1332ca7e3d997656ac5c86e63c06f00eb42a2523151f7e7538ecfac26ba331d0",
                               "cantabria_municipios.csv": "71563b270995eea965ee2ad8e66a973839f4cf97453572216d508c82aa46bf46"}},
    # El servidor de eDatos devuelve las mismas observaciones con los códigos de territorio en distinto orden (1 de 4 descargas):
    # la huella estable es la del CSV canónico (`canonico_baleares`), no la del JSON crudo.
    "baleares": {"territory_id": "aut04", "eleccion": "2023-05-28", "organismo": "ibestat",
                 "url": "https://ibestat.es/edatos/apis/statistical-resources/v1.0/datasets/IBESTAT/000199A_000081/1.0?fields=%2Bdata",
                 "sha256": None, "bytes": None, "sha256_canonico": "0de643eb2d403fec1e69253f699aa3d07d6a9eca2a2e9bed969aef142df73aaf", "bytes_canonico": 10253232},
}
PROVINCIA_VASCA = {"Álava": "01", "Gipuzkoa": "20", "Bizkaia": "48"}
NOMBRE_PROVINCIA = {"01": "Álava", "20": "Guipúzcoa", "48": "Vizcaya"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _int(x) -> int:
    x = str(x).strip()
    return int(float(x)) if x else 0


def _municipios_ine(raiz: Path = ROOT) -> set[str]:
    with (raiz / "datos/distritos/municipios_ine_2025.csv").open(encoding="utf-8", newline="") as f:
        return {r["codigo_ine"] for r in csv.DictReader(f)}


def _cera(ine5: str) -> bool:
    """Los códigos de municipio 990 y 999 son el voto exterior (CERA/residentes ausentes): sin sección."""
    return ine5[2:] in ("990", "999")


def _cusec(ine5: str, distrito, seccion, ine: set[str]) -> str:
    if ine5 not in ine:
        raise ValueError(f"municipio fuera de la tabla INE: {ine5}")
    return f"{ine5}{int(distrito):02d}{int(seccion):03d}"


def _sumar(destino: dict, clave: str, partido: str, votos: int) -> None:
    destino.setdefault(clave, defaultdict(int))[partido] += votos


# ---------- País Vasco (aut16) ----------
def leer_vasco(zip_path: Path, ine: set[str]) -> dict:
    with zipfile.ZipFile(zip_path) as z:
        mes = list(csv.reader(io.StringIO(z.read("P24_c/MesPV24_c.csv").decode("latin-1")), delimiter=";"))
        cir = list(csv.reader(io.StringIO(z.read("P24_c/CirPV24_c.csv").decode("latin-1")), delimiter=";"))
    partidos = [mes[0][i] for i in range(13, len(mes[0]), 3) if mes[0][i]]
    sec, cera = {}, 0
    for f in mes[2:]:
        if not f or not f[0]:
            continue
        ine5 = PROVINCIA_VASCA[f[0]] + f[2].strip().zfill(3)
        if _cera(ine5) or not f[3].strip() or not f[4].strip():  # voto exterior
            cera += sum(_int(f[13 + 3 * i]) for i in range(len(partidos)))
            continue
        c = _cusec(ine5, f[3].strip(), f[4].strip(), ine)
        for i, p in enumerate(partidos):
            _sumar(sec, c, p, _int(f[13 + 3 * i]))
    control = {}
    cpart = [cir[0][i] for i in range(8, len(cir[0]), 4) if cir[0][i]]
    for f in cir[2:]:
        if not f or not f[0]:
            continue
        control[f[0]] = {p: {"votos": _int(f[8 + 4 * i]), "escanos": _int(f[11 + 4 * i])} for i, p in enumerate(cpart)}
    if cpart != partidos:
        raise ValueError("candidaturas de mesa y de circunscripción difieren")
    return {"secciones": sec, "excluidos_votos": cera, "control": control, "prov": lambda c: c[:2]}


def provincia_vasca(cusec: str) -> str:
    return {"01": "ARABA/ÁLAVA", "20": "GIPUZKOA", "48": "BIZKAIA"}[cusec[:2]]


# ---------- Navarra (aut15) ----------
def leer_navarra(path: Path, ine: set[str]) -> dict:
    with Path(path).open(encoding="utf-8", newline="") as f:
        filas = list(csv.DictReader(f))
    partidos = list(filas[0])[13:]
    sec, cera = {}, 0
    for r in filas:
        d, s, _m = r["Mesa"].split("-")
        if _cera("31" + r["Codmun"].zfill(3)):
            cera += sum(_int(r[p]) for p in partidos)
            continue
        c = _cusec("31" + r["Codmun"].zfill(3), d, s, ine)
        for p in partidos:
            _sumar(sec, c, p, _int(r[p]))
        if sum(_int(r[p]) for p in partidos) != _int(r["Votos_Totales"]) - _int(r["Votos_Nulos"]) - _int(r["Votos_Blancos"]):
            raise ValueError(f"mesa que no cuadra: {r['Municipio']} {r['Mesa']}")
    return {"secciones": sec, "excluidos_votos": cera, "control": {}}


# ---------- Comunidad Valenciana (aut10) ----------
def leer_valencia(path: Path, ine: set[str]) -> dict:
    with Path(path).open(encoding="latin-1", newline="") as f:
        filas = list(csv.DictReader(f))
    sec, mesas, cera = {}, {}, 0
    for r in filas:
        if _cera(r["Codimuni"].zfill(5)):
            cera += _int(r["V_CAND"])
            continue
        c = _cusec(r["Codimuni"].zfill(5), r["Districte"], r[[k for k in r if k.startswith("Secci")][0]], ine)
        _sumar(sec, c, r["SIGLES_CANDIDATURA"], _int(r["V_CAND"]))
        mesas.setdefault((r["Codimuni"], r["CodiMesa"]), [0, _int(r["VOTANTS"]) - _int(r["V_NULS"]) - _int(r["V_BLANC"])])[0] += _int(r["V_CAND"])
    # 8 de 6172 mesas de la propia fuente no cuadran (votantes − nulos − blancos ≠ suma de candidaturas): se declaran, no se corrigen
    malas = {f"{m[0]}/{m[1]}": {"suma_candidaturas": a, "votantes_menos_nulos_blancos": b} for m, (a, b) in sorted(mesas.items()) if a != b}
    if len(malas) > 0.005 * len(mesas):
        raise ValueError(f"demasiadas mesas que no cuadran: {len(malas)} de {len(mesas)}")
    return {"secciones": sec, "excluidos_votos": cera, "control": {}, "avisos": {"mesas_que_no_cuadran_en_la_fuente": malas, "mesas": len(mesas)}}


# ---------- Cantabria (aut06) ----------
def volcar_cantabria(xls: Path, destino: Path) -> None:
    """Vuelca las hojas «Mesas» y «Municipios» a `cantabria_mesas.csv` y `cantabria_municipios.csv` (requiere xlrd)."""
    import xlrd
    libro = xlrd.open_workbook(str(xls))
    for hoja, nombre in (("Mesas", "cantabria_mesas.csv"), ("Municipios", "cantabria_municipios.csv")):
        h = libro.sheet_by_name(hoja)
        with (destino / nombre).open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            for r in range(h.nrows):
                w.writerow(h.row_values(r))


def leer_cantabria(mesas_csv: Path, municipios_csv: Path, ine: set[str]) -> dict:
    with Path(mesas_csv).open(encoding="utf-8", newline="") as f:
        filas = list(csv.reader(f))
    cab = filas[0]
    partidos = cab[13:]
    sec, cera, cera_p = {}, 0, defaultdict(int)
    for r in filas[1:]:
        if r[0] == "Total" or not r[1]:
            continue
        cod = int(float(r[1]))
        if cod == 990:  # «Residentes ausentes-Cantabria»: voto exterior sin sección
            cera += sum(_int(r[13 + i]) for i in range(len(partidos)))
            for i, p in enumerate(partidos):
                cera_p[p] += _int(r[13 + i])
            continue
        d, s, _m = r[3].split("-")
        c = _cusec("39" + f"{cod:03d}", d, s, ine)
        for i, p in enumerate(partidos):
            _sumar(sec, c, p, _int(r[13 + i]))
    with Path(municipios_csv).open(encoding="utf-8", newline="") as f:
        mf = list(csv.reader(f))
    mp = mf[0][13:]
    total = next(r for r in mf[1:] if r[0] == "Total")
    control = {"CANTABRIA": {p: {"votos": _int(total[13 + i]), "escanos": None} for i, p in enumerate(mp)}}
    municipios = {"39" + f"{int(float(r[1])):03d}": {p: _int(r[13 + i]) for i, p in enumerate(mp)} for r in mf[1:] if r[0] != "Total" and int(float(r[1])) != 990}
    return {"secciones": sec, "excluidos_votos": cera, "control": control, "municipios": municipios, "partidos": partidos, "excluidos_por_partido": dict(cera_p)}


# ---------- Islas Baleares (aut04) ----------
def canonico_baleares(json_path: Path) -> list[tuple]:
    """Observaciones ordenadas (territorio, medida, candidatura, valor): el JSON de eDatos cambia el orden de los códigos entre descargas."""
    d = json.loads(Path(json_path).read_text(encoding="utf-8"))
    dims = d["data"]["dimensions"]["dimension"]
    cods = [[r["code"] for r in x["representations"]["representation"]] for x in dims]
    obs = [x.strip() for x in d["data"]["observations"].split("|")]
    if len(obs) != len(cods[0]) * len(cods[1]) * len(cods[2]):
        raise ValueError("observaciones y dimensiones no cuadran")
    out, k = [], 0
    for t in cods[0]:
        for m in cods[1]:
            for c in cods[2]:
                out.append((t, m, c, obs[k]))
                k += 1
    return sorted(out)


def escribir_canonico_baleares(json_path: Path, destino: Path) -> str:
    with Path(destino).open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerows(canonico_baleares(json_path))
    return sha256(destino)


def leer_baleares(canonico_csv: Path, ine: set[str]) -> dict:
    with Path(canonico_csv).open(encoding="utf-8", newline="") as f:
        filas = list(csv.reader(f))
    sec, mesa_sec, control = {}, defaultdict(lambda: defaultdict(int)), {}
    for t, m, c, v in filas:
        if c == "_T" or v in ("", "-"):
            continue
        if re.fullmatch(r"\d{8}_\d{5}_D\d{2}_S\d{3}", t) and m == "VOTOS_VALIDOS_CANDIDATURA":
            _, mun, d, s = t.split("_")
            sec.setdefault(_cusec(mun, d[1:], s[1:], ine), defaultdict(int))[c] += _int(v)
        elif re.fullmatch(r"\d{8}_\d{5}_D\d{2}_S\d{3}_M\w", t) and m == "VOTOS_VALIDOS_CANDIDATURA":
            _, mun, d, s, _mm = t.split("_")
            mesa_sec[_cusec(mun, d[1:], s[1:], ine)][c] += _int(v)
        elif t.startswith("ES53"):
            control.setdefault(t, {}).setdefault(c, {"votos": 0, "escanos": 0})[("escanos" if m.startswith("DIPUTADOS") else "votos") if m != "TASA_VOTOS_VALIDOS_CANDIDATURA" else "tasa"] = _int(v) if m != "TASA_VOTOS_VALIDOS_CANDIDATURA" else v
    # la fuente publica la sección y sus mesas: se usa la sección y se comprueba contra la suma de sus mesas
    if mesa_sec:
        for c, d in mesa_sec.items():
            if c in sec and {k: v for k, v in sec[c].items() if v} != {k: v for k, v in d.items() if v}:
                raise ValueError(f"sección que no cuadra con sus mesas: {c}")
        for c, d in mesa_sec.items():
            sec.setdefault(c, d)
    ra_p = defaultdict(int)
    for t, m, c, v in filas:
        if t.endswith("_RA") and t.startswith("ES53") and m == "VOTOS_VALIDOS_CANDIDATURA" and c != "_T" and v not in ("", "-"):
            ra_p[c] += _int(v)
    return {"secciones": sec, "excluidos_votos": sum(ra_p.values()), "control": control, "excluidos_por_partido": dict(ra_p)}


# ---------- control contra los totales que publica la propia fuente ----------
def controlar(comunidad: str, res: dict) -> dict:
    """Compara las secciones con los totales publicados (más el voto exterior excluido); falla si algo no cuadra."""
    sec, mal = res["secciones"], []
    if comunidad == "vasco":
        por = defaultdict(lambda: defaultdict(int))
        for c, d in sec.items():
            for p, v in d.items():
                por[provincia_vasca(c)][p] += v
        for prov, ctl in res["control"].items():
            mal += [(prov, p, por[prov].get(p, 0), x["votos"]) for p, x in ctl.items() if por[prov].get(p, 0) != x["votos"]]
        esc = {prov: sum(x["escanos"] for x in ctl.values()) for prov, ctl in res["control"].items()}
    elif comunidad in ("cantabria", "baleares"):
        tot, ctl = defaultdict(int), res["control"]["CANTABRIA" if comunidad == "cantabria" else "ES53"]
        for d in sec.values():
            for p, v in d.items():
                tot[p] += v
        ex = res["excluidos_por_partido"]
        mal += [("region", p, tot.get(p, 0) + ex.get(p, 0), x["votos"]) for p, x in ctl.items() if tot.get(p, 0) + ex.get(p, 0) != x["votos"]]
        if comunidad == "cantabria":
            mun = defaultdict(lambda: defaultdict(int))
            for c, d in sec.items():
                for p, v in d.items():
                    mun[c[:5]][p] += v
            mal += [(m, p, mun[m].get(p, 0), v) for m, ps in res["municipios"].items() for p, v in ps.items() if mun[m].get(p, 0) != v]
        esc = {"region": sum(x.get("escanos") or 0 for x in ctl.values())} if comunidad == "baleares" else None
    else:
        return {"control": "sin totales publicados en la fuente: cuadre por mesa"}
    if mal:
        raise ValueError(f"los totales de la fuente no cuadran con las secciones: {mal[:5]}")
    return {"control": "secciones + voto exterior = totales publicados por la fuente", "escanos_publicados": esc}


# ---------- salida ----------
def escribir(res: dict, comunidad: str, huellas: dict, salida: Path) -> dict:
    ctl = controlar(comunidad, res)
    sec = res["secciones"]
    salida.mkdir(parents=True, exist_ok=True)
    with (salida / "secciones.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["section_id", "party", "votes"])
        for s in sorted(sec):
            for p, n in sorted(sec[s].items()):
                if n:
                    w.writerow([s, p, n])
    votos = defaultdict(int)
    for d in sec.values():
        for p, n in d.items():
            votos[p] += n
    fu = FUENTES[comunidad]
    man = {"schema": "ddd-oficial-autonomicas/1.0", "territory_id": fu["territory_id"], "election_date": fu["eleccion"],
           "fuente": {"url": fu["url"], "organismo": fu["organismo"], "huellas": huellas},
           "secciones": len(sec), "votos_por_partido": dict(sorted(votos.items())),
           "votos_a_candidaturas": sum(votos.values()), "votos_exterior_excluidos": res["excluidos_votos"]}
    man.update(ctl)
    if res.get("avisos"):
        man["avisos"] = res["avisos"]
    (salida / "MANIFEST.json").write_text(json.dumps(man, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return man


def construir(comunidad: str, fuente: Path, salida: Path, fuente2: Path | None = None, raiz: Path = ROOT, verificar_sha: bool = True):
    ine = _municipios_ine(raiz)
    fu = FUENTES[comunidad]
    huellas = {}
    if comunidad == "baleares":
        huellas["canonico.csv"] = sha256(fuente)
        if verificar_sha and huellas["canonico.csv"] != fu["sha256_canonico"]:
            raise ValueError(f"sha256 del CSV canónico no coincide: {huellas['canonico.csv']}")
        res = leer_baleares(fuente, ine)
    else:
        h = sha256(fuente)
        if comunidad != "cantabria" and verificar_sha and h != fu["sha256"]:
            raise ValueError(f"sha256 de {Path(fuente).name} no coincide: {h}")
        huellas[Path(fuente).name] = h
        if comunidad == "vasco":
            res = leer_vasco(fuente, ine)
        elif comunidad == "navarra":
            res = leer_navarra(fuente, ine)
        elif comunidad == "valencia":
            res = leer_valencia(fuente, ine)
        else:
            huellas[Path(fuente2).name] = sha256(fuente2)
            if verificar_sha:
                for ruta in (fuente, fuente2):
                    if huellas[Path(ruta).name] != fu["volcados"].get(Path(ruta).name):
                        raise ValueError(f"sha256 del volcado {Path(ruta).name} no coincide: {huellas[Path(ruta).name]}")
            res = leer_cantabria(fuente, fuente2, ine)
    return escribir(res, comunidad, huellas, salida), res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("comunidad", choices=sorted(FUENTES))
    ap.add_argument("--fuente", required=True, type=Path)
    ap.add_argument("--fuente2", type=Path)
    ap.add_argument("--salida", required=True, type=Path)
    a = ap.parse_args(argv)
    man, _ = construir(a.comunidad, a.fuente, a.salida, a.fuente2)
    print(json.dumps({k: man[k] for k in ("territory_id", "secciones", "votos_a_candidaturas", "votos_exterior_excluidos")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
