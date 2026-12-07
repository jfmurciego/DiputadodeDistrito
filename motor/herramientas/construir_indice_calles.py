#!/usr/bin/env python3
"""VERSIÓN: 1.0.1 · FECHA: 2026-11-30 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
"""CAMBIOS: 1.0.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
T-579 · «Busca tu distrito»: índice calle→distrito de los municipios repartidos entre varios distritos.

QUÉ HACE: lee el Callejero del Censo Electoral del INE (ZIP nacional, huella comprobada), la composición sección→distrito del mapa
  PUBLICADO de cada provincia (`ddd_motor2.vigente.vigente_publicado`, validada contra `datos/abiertos/INDEX.json`: población exacta por
  distrito) y escribe, en `--salida`, `municipios.json`, `<cod5>.json` por municipio repartido y `MANIFEST.json` (sha256 de cada pieza).
  Un municipio cuyas secciones caen todas en un distrito no necesita calle y no se emite. Numeración pública 1..K (T-135).
FORMATO DEL INE (posiciones 0-based, comprobadas con las líneas reales; el PDF `dis_registro.pdf` solo documenta VIAS y PSEU):
  TRAM: sección [0:10]; vía [160:165] (00000 = sin vía); seudovía [25:30]; tipo de numeración [47] (1 impares, 2 pares, 0 sin número);
  desde [48:52] + calificador [52]; hasta [53:57] + calificador [57]. VIAS: municipio+vía [0:10], tipo [27:32], nombre [33:73] (el diseño T-482 decía 26/31: desplazado 1-2 caracteres).
  Localidad de un tramo [135:160]. P01p (seudovías): municipio+código [0:10], nombre [27:77].
LICENCIA: aviso legal del INE, «Reutilización de la información contenida en este sitio web» (reutilización comercial o no, citando la fuente:
  «Elaboración propia con datos extraídos del sitio web del INE: www.ine.es», con la fecha de la información; sin sugerir el apoyo del INE).
Uso: python motor/herramientas/construir_indice_calles.py --zip caj_esp_072023.zip --salida DIR [--raiz RAIZ_REPO]
"""
from __future__ import annotations

import argparse
import collections
import csv
import gzip
import hashlib
import json
import sys
import zipfile
from pathlib import Path
import sys as _sys_t754  # noqa: E402
from pathlib import Path as _Path_t754  # noqa: E402
if str(_Path_t754(__file__).resolve().parents[1]) not in _sys_t754.path:  # T-754: los paquetes viven en motor/
    _sys_t754.path.insert(0, str(_Path_t754(__file__).resolve().parents[1]))
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)

RAIZ = Path(__file__).resolve().parents[2]
ZIP_SHA256 = {  # huella oficial por época (medida el 29-11-2026 con el ZIP servido por www.ine.es)
    "2023-06-30": "1f17e473ae5b0e16f8c4eb8ed3205a1a5cebde1d9cacf00d4efccae118c5bda3",
}
URL_ZIP = {"2023-06-30": "https://www.ine.es/prodyser/callejero/caj_esp/caj_esp_072023.zip"}
ATRIBUCION = "Elaboración propia con datos extraídos del sitio web del INE: www.ine.es (Callejero del Censo Electoral, {epoca})"
MAX_FICHERO_GZ = 110_000
MAX_TOTAL_GZ = 1_100_000
SIN_DISTRITO_MAX = 0.002  # ≥ 99,8 % de tramos con distrito

# Topónimos en español (regla del propietario): el callejero trae formas cooficiales.
NOMBRES_ES: dict[str, str] = {
    "01059": "Vitoria", "03014": "Alicante", "03065": "Elche", "07040": "Palma de Mallorca", "08101": "Hospitalet de Llobregat",
    "12040": "Castellón de la Plana", "15030": "La Coruña", "20069": "San Sebastián", "25120": "Lérida", "31201": "Pamplona",
    "35016": "Las Palmas de Gran Canaria", "46250": "Valencia",
}


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_fichero(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def composicion_publicada(raiz: Path) -> tuple[dict[str, tuple[str, int]], dict]:
    """sección(10) → (nacNN, distrito público 1..K) de los mapas publicados; falla si la población por distrito no cuadra con INDEX.json."""
    sys.path.insert(0, str(raiz_motor(raiz)))
    from ddd_motor2.vigente import vigente_publicado  # noqa: E402
    idx = json.loads((raiz / "datos/abiertos" / "INDEX.json").read_text(encoding="utf-8"))["territorios"]
    secc: dict[str, tuple[str, int]] = {}
    huellas = {}
    for t, v in sorted(idx.items()):
        vp = vigente_publicado(t, raiz_motor(raiz))
        if not vp.ruta:
            raise SystemExit(f"COMPOSICION_NO_VIGENTE {t}: {vp.motivo}")
        pob: dict[int, int] = collections.Counter()
        with open(vp.ruta, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                d = int(r["distrito"]) + 1
                s = r["seccion"].zfill(10)
                if s in secc:
                    raise SystemExit(f"SECCION_REPETIDA {s} ({t})")
                secc[s] = (t, d)
                pob[d] += int(float(r["poblacion"]))
        esperado = {x["distrito"]: x["poblacion"] for x in v["distritos"]}
        if dict(pob) != esperado:
            raise SystemExit(f"POBLACION_NO_CUADRA {t}: la composición {vp.ruta.name} no es la del mapa publicado")
        huellas[t] = {"run_id": vp.run, "fichero": str(vp.ruta.relative_to(raiz_motor(raiz))), "sha256": sha256_fichero(vp.ruta)}
    return secc, huellas


def nombre_fichero(z: zipfile.ZipFile, prefijo: str) -> str:
    return next(n for n in z.namelist() if n.rsplit("/", 1)[-1].startswith(prefijo))


def leer_tramos(z: zipfile.ZipFile, municipios: set[bytes] | None = None):
    """Genera (sección, municipio, vía|seudovía, tipo, desde, hasta, localidad, unidad poblacional) de cada registro de TRAM; `municipios` filtra por código de 5 cifras."""
    with z.open(nombre_fichero(z, "P01t")) as fh:
        for l in fh:
            if municipios is not None and l[0:5] not in municipios:
                continue
            via = l[160:165].strip()
            if via in (b"", b"00000"):
                via = l[25:30].strip()
                via = (b"P" + via) if via not in (b"", b"00000") else b""
            d, h = l[48:52].strip(), l[53:57].strip()
            yield (l[0:10].decode(), l[0:5].decode(), via.decode(), chr(l[47]),
                   int(d) if d.isdigit() else 0, int(h) if h.isdigit() else 9999, l[135:160].decode("latin-1").strip(), l[13:20].decode())


def leer_nombres(z: zipfile.ZipFile, municipios: set[str]) -> dict[tuple[str, str], tuple[str, str]]:
    nombres = {}
    with z.open(nombre_fichero(z, "P01v")) as fh:
        for l in fh:
            m = l[0:5].decode()
            if m in municipios:
                nombres[(m, l[5:10].decode())] = (l[27:32].decode("latin-1").strip(), l[33:73].decode("latin-1").strip())
    with z.open(nombre_fichero(z, "P01p")) as fh:
        for l in fh:
            m = l[0:5].decode()
            if m in municipios:
                nombres[(m, "P" + l[5:10].decode().strip())] = ("", l[27:77].decode("latin-1").strip())
    return nombres


def fundir(rangos: list[list[int]]) -> list[list[int]]:
    """Une rangos [par, desde, hasta, distrito] contiguos o solapados del mismo distrito y paridad (menos bytes, mismo significado)."""
    salida: list[list[int]] = []
    for p, a, b, d in sorted(rangos):
        if salida and salida[-1][0] == p and salida[-1][3] == d and a <= salida[-1][2] + 2:
            salida[-1][2] = max(salida[-1][2], b)
        else:
            salida.append([p, a, b, d])
    return salida


def construir(zip_ruta: Path, raiz: Path, salida: Path, epoca: str = "2023-06-30", con_codigos: bool = False) -> dict:
    if sha256_fichero(zip_ruta) != ZIP_SHA256[epoca]:
        raise SystemExit("ZIP_SHA256_NO_COINCIDE: no es el callejero oficial de " + epoca)
    secc, huellas = composicion_publicada(raiz)
    por_mun: dict[str, set[int]] = collections.defaultdict(set)
    for s, (_, d) in secc.items():
        por_mun[s[:5]].add(d)
    repartidos = {m for m, ds in por_mun.items() if len(ds) > 1}
    z = zipfile.ZipFile(zip_ruta)
    nombres = leer_nombres(z, repartidos)
    nombres_mun = {}
    with open(raiz / "datos" / "distritos" / "municipios_ine_2025.csv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            nombres_mun[r["codigo_ine"]] = r["nombre_ine"]

    tramos = sin_distrito = sin_via = 0
    vias: dict[str, dict[str, list[list[int]]]] = collections.defaultdict(lambda: collections.defaultdict(list))
    locs: dict[tuple[str, str], str] = {}
    for cusec, mun, via, tipo, desde, hasta, loc, unidad in leer_tramos(z, {m.encode() for m in repartidos}):
        tramos += 1
        td = secc.get(cusec)
        if td is None:
            sin_distrito += 1
            continue
        if not via:
            sin_via += 1
            continue
        nm = nombres.get((mun, via))
        if not nm:
            sin_via += 1
            continue
        par = {"1": 1, "2": 2}.get(tipo, 0)
        clave = via + "-" + unidad  # la misma vía puede repetirse en varias unidades poblacionales (pedanías) con números que se pisan
        locs.setdefault((mun, clave), loc)
        vias[mun][clave].append([par, desde if par else 0, hasta if par else 0, td[1]])

    salida.mkdir(parents=True, exist_ok=True)
    piezas, lista = {}, []
    for mun in sorted(repartidos):
        ent = []
        repetidos = collections.Counter(nombres[(mun, v.split("-")[0])] for v in vias.get(mun, {}))
        for via, rangos in sorted(vias.get(mun, {}).items()):
            tipo, nombre = nombres[(mun, via.split("-")[0])]
            ds = {r[3] for r in rangos}
            e = [tipo, nombre, next(iter(ds)) if len(ds) == 1 else fundir(rangos)]
            if con_codigos:  # solo para pruebas: código de vía y unidad poblacional, para casar cada tramo con su entrada
                e += [locs.get((mun, via), ""), via]
            elif repetidos[(tipo, nombre)] > 1 and locs.get((mun, via)):
                e.append(locs[(mun, via)])  # misma calle repetida en el municipio: la localidad la distingue
            ent.append(e)
        datos = json.dumps({"m": mun, "v": ent}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        (salida / f"{mun}.json").write_bytes(datos)
        piezas[f"{mun}.json"] = {"sha256": sha256_bytes(datos), "bytes": len(datos), "gzip": len(gzip.compress(datos, 9)), "vias": len(ent)}
        prov = next(secc[s][0] for s in secc if s[:5] == mun)
        lista.append([mun, NOMBRES_ES.get(mun, nombres_mun.get(mun, mun)), prov, sorted(por_mun[mun])[-1]])
    lista_b = json.dumps(lista, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    (salida / "municipios.json").write_bytes(lista_b)
    piezas["municipios.json"] = {"sha256": sha256_bytes(lista_b), "bytes": len(lista_b), "gzip": len(gzip.compress(lista_b, 9))}
    total_gz = sum(p["gzip"] for p in piezas.values())
    mayor = max(piezas.items(), key=lambda kv: kv[1]["gzip"])
    resumen = {
        "schema": "ddd.indice-calles/1.0", "epoca_callejero": epoca, "fuente": URL_ZIP[epoca], "sha256_zip": ZIP_SHA256[epoca],
        "atribucion": ATRIBUCION.format(epoca="30-06-2023"), "municipios_repartidos": len(repartidos),
        "tramos": tramos, "tramos_sin_distrito": sin_distrito, "tramos_sin_via_con_nombre": sin_via,
        "cobertura_tramos_con_distrito": round(1 - sin_distrito / tramos, 6) if tramos else None,
        "gzip_total": total_gz, "gzip_mayor": [mayor[0], mayor[1]["gzip"]], "composiciones": huellas, "ficheros": piezas,
    }
    (salida / "MANIFEST.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    if tramos and sin_distrito / tramos > SIN_DISTRITO_MAX:
        raise SystemExit(f"COBERTURA_BAJA: {sin_distrito}/{tramos} tramos sin distrito (tope {SIN_DISTRITO_MAX:.1%})")
    if not con_codigos and (mayor[1]["gzip"] > MAX_FICHERO_GZ or total_gz > MAX_TOTAL_GZ):
        raise SystemExit(f"PESO_SUPERADO: total {total_gz} B, mayor {mayor[0]} {mayor[1]['gzip']} B")
    return resumen


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--zip", required=True, type=Path)
    ap.add_argument("--salida", required=True, type=Path)
    ap.add_argument("--raiz", type=Path, default=RAIZ)
    a = ap.parse_args(argv)
    r = construir(a.zip, a.raiz, a.salida)
    print(json.dumps({k: v for k, v in r.items() if k not in ("ficheros", "composiciones")}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
