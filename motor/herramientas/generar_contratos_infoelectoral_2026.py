#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generador de los 52 contratos Infoelectoral de las generales del 29-11-2026 (T-564, T-90 paso 3).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.2 · FECHA: 2026-11-30 · ESTADO: candidato
CAMBIOS: 1.0.2 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
CAMBIOS 1.0.1 (T-594): `verificar` resuelve el contrato sintético sin consultar el registro electoral (no es una carga).
ANTERIOR (1.0.0): archivo/legacy/herramientas/generar_contratos_infoelectoral_2026_v1.0.0_20261130.py
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: con el ZIP nacional por mesa de Interior ya espejado en un release, dar de alta los 52 contratos de
  `motor/configuracion/contratos_infoelectoral.yaml` (uno por circunscripción de `elecciones_generales_2026.yaml`) sin
  escribir ninguna cifra a mano: los totales `expected` salen del propio ZIP y se confrontan con el lector de la 03
  (`fuente_infoelectoral_mesas.convert`). `generar_provincias_congreso.py` NO sirve para 2026: lleva la fecha, el prefijo
  y los nombres de fichero de 2023 fijos y exige la huella del ZIP de 2023.
QUÉ HACE: lee `mesas` (09), `candidaturas_mesa` (10) y `candidaturas` (03) del ZIP con el prefijo de la elección
  (`02AAAAMM`; los ficheros son `09`/`10`/`03` + `02` + `AAMM` + `.DAT`), calcula los totales por provincia, fabrica
  los 52 contratos (URL y release que da el propietario, sha256 y bytes calculados), y los valida con
  `fuente_infoelectoral_mesas.resolve` y `.convert` (totales, CERA, CCAA). `siglas` además pasa
  `homologacion_candidaturas_2026.exigir_siglas_zip` por provincia (fail-closed). `--escribir` añade los 52 bloques al
  YAML (sube VERSIÓN y deja copia en archivo/legacy/) solo si todo lo anterior pasó.
FORMATO PROVISIONAL (D-118): la disposición de columnas del ZIP 2026 se supone igual a la de 2023. Si no encaja, falla
  cerrado con el motivo (nunca se rellena ni se adivina) y se para: ver `archivo/docs/NOCHE_29-11_HOJA_OPERADOR.md`.
NO HACE: descargar nada (el ZIP lo baja el propietario), publicar, lanzar workflows ni tocar el motor.
Uso:
  python motor/herramientas/generar_contratos_infoelectoral_2026.py generar --zip Z --source-url URL [--escribir]
  python motor/herramientas/generar_contratos_infoelectoral_2026.py siglas  --zip Z --source-url URL
"""
from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import sys
import tempfile
import zipfile
from collections import defaultdict
from pathlib import Path
import sys as _sys_t754  # noqa: E402
from pathlib import Path as _Path_t754  # noqa: E402
if str(_Path_t754(__file__).resolve().parents[1]) not in _sys_t754.path:  # T-754: los paquetes viven en motor/
    _sys_t754.path.insert(0, str(_Path_t754(__file__).resolve().parents[1]))
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)

import yaml

ROOT = Path(__file__).resolve().parents[2]
for _p in (str(ROOT), str(ROOT / "motor/herramientas")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import fuente_infoelectoral_mesas as fim  # noqa: E402
import homologacion_candidaturas_2026 as hc  # noqa: E402

FECHA = "2026-11-29"
PREFIJO = "02202611"
UNIVERSO = Path("configuracion/elecciones_generales_2026.yaml")
CONTRATOS = Path("configuracion/contratos_infoelectoral.yaml")
PLANTILLA = "congreso_huesca_2023-07-23"
CERA = "999"
OFICIAL = ("Ministerio del Interior — Infoelectoral, ZIP por mesa del 29-11-2026 "
           "(la Resolución de la JEC con totales con CERA se añade cuando se publique en el BOE)")


class FormatoNoEncaja(ValueError):
    """El ZIP no tiene la disposición supuesta (D-118): se para, no se adivina."""


def ficheros(prefijo: str) -> dict[str, str]:
    """`09022611.DAT` para el prefijo `02202611` (tipo `02` + `2611` = año y mes)."""
    if not re.fullmatch(r"\d{8}", prefijo):
        raise FormatoNoEncaja(f"prefijo {prefijo!r}: se esperan 8 dígitos (02AAAAMM)")
    sufijo = prefijo[:2] + prefijo[4:]
    return {"mesas": f"09{sufijo}.DAT", "candidaturas_mesa": f"10{sufijo}.DAT", "candidaturas": f"03{sufijo}.DAT"}


def circunscripciones(root: Path = ROOT) -> list[dict]:
    uni = yaml.safe_load((raiz_motor(root) / UNIVERSO).read_text(encoding="utf-8"))
    if uni["election_date"] != FECHA or len(uni["circunscripciones"]) != 52:
        raise ValueError(f"{UNIVERSO}: se esperan 52 circunscripciones del {FECHA}")
    return uni["circunscripciones"]


def _lineas(archivo: zipfile.ZipFile, miembro: str):
    try:
        fh = archivo.open(miembro)
    except KeyError:
        raise FormatoNoEncaja(f"el ZIP no contiene {miembro} (miembros: {sorted(archivo.namelist())[:8]})") from None
    with fh:
        for raw in fh:
            linea = raw.decode("iso-8859-1").rstrip("\r\n")
            if linea:
                yield linea


def _entero(linea: str, ini: int, fin: int) -> int:
    """Campo de ancho fijo con posiciones 1-basadas (como el lector de la 03)."""
    return int(linea[ini - 1:fin].strip() or "0")


def totales(zip_path: Path, prefijo: str = PREFIJO) -> dict[str, dict]:
    """Totales por provincia sin CERA (municipio 999), leídos con un lector propio, independiente de `convert`."""
    nombres = ficheros(prefijo)
    st: dict[str, dict] = defaultdict(lambda: {"sec": set(), "mesas": 0, "cand": 0, "blanc": 0, "nulos": 0,
                                               "partidos": set(), "cera": 0, "ccaa": set()})
    try:
        with zipfile.ZipFile(zip_path) as z:
            for linea in _lineas(z, nombres["mesas"]):
                if not linea.startswith(prefijo):
                    continue
                s = st[linea[11:13]]
                if linea[13:16] == CERA:
                    s["cera"] += 1
                    continue
                s["mesas"] += 1
                s["sec"].add((linea[13:16], linea[16:18], linea[18:22].strip()))
                s["ccaa"].add(linea[9:11])
                s["blanc"] += _entero(linea, 66, 72)
                s["nulos"] += _entero(linea, 73, 79)
                s["cand"] += _entero(linea, 80, 86)
            for linea in _lineas(z, nombres["candidaturas_mesa"]):
                if linea.startswith(prefijo) and linea[13:16] != CERA:
                    st[linea[11:13]]["partidos"].add(linea[23:29])
    except zipfile.BadZipFile:
        raise FormatoNoEncaja(f"{zip_path.name} no es un ZIP válido") from None
    if not st:
        raise FormatoNoEncaja(f"ninguna línea de {nombres['mesas']} empieza por el prefijo {prefijo}: "
                              "¿otro prefijo (--prefix) o disposición distinta?")
    out = {}
    for prov, s in st.items():
        if s["mesas"] == 0:  # códigos sin mesas en el 09 (p. ej. 99, totales): no son circunscripciones
            continue
        if len(s["ccaa"]) != 1:
            raise FormatoNoEncaja(f"provincia {prov}: CCAA {sorted(s['ccaa'])} (se espera exactamente 1)")
        out[prov] = {"ccaa": next(iter(s["ccaa"])), "sections": len(s["sec"]), "polling_stations": s["mesas"],
                     "parties": len(s["partidos"]), "candidate_votes": s["cand"], "blank_votes": s["blanc"],
                     "null_votes": s["nulos"], "voters": s["cand"] + s["blanc"] + s["nulos"], "cera_records": s["cera"]}
    return out


def contratos(zip_path: Path, *, source_url: str, prefijo: str = PREFIJO, release_tag: str | None = None,
              fecha: str = FECHA, circ: list[dict] | None = None, root: Path = ROOT) -> dict[str, dict]:
    """election_id → contrato, uno por circunscripción. Nada se toma de memoria: solo ZIP, universo y plantilla 2023."""
    if not re.fullmatch(r"https://\S+", source_url):
        raise ValueError("--source-url: se espera la URL https oficial del ZIP (la da el propietario)")
    if source_url.rsplit("/", 1)[-1] != zip_path.name:
        raise ValueError(f"el nombre del ZIP ({zip_path.name}) debe ser el último tramo de la URL ({source_url})")
    plantilla = yaml.safe_load((raiz_motor(root) / CONTRATOS).read_text(encoding="utf-8"))["contracts"][PLANTILLA]
    tot = totales(zip_path, prefijo)
    sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    out: dict[str, dict] = {}
    for c in circ if circ is not None else circunscripciones(root):
        if c["codigo"] not in tot:
            raise FormatoNoEncaja(f"la provincia {c['codigo']} ({c['territory_id']}) no está en el ZIP")
        out[c["election_id"]] = {
            "territory_id": c["territory_id"], "election_date": fecha,
            "publisher": plantilla["publisher"], "license": plantilla["license"],
            "source_url": source_url, "source_sha256": sha, "source_bytes": zip_path.stat().st_size,
            "mirror": {"release_tag": release_tag or f"fuente-infoelectoral-{prefijo}", "asset": zip_path.name},
            "election_prefix": prefijo, "files": ficheros(prefijo), "province": c["codigo"],
            "expected": tot[c["codigo"]], "official_totals": {"publisher": OFICIAL},
        }
    return out


def bloque_yaml(cs: dict[str, dict]) -> str:
    """Mismo formato textual que los bloques 2023 del YAML (sangrado de 2)."""
    out = []
    for eid, c in cs.items():
        e = c["expected"]
        out.append(f"""  {eid}:
    territory_id: {c['territory_id']}
    election_date: '{c['election_date']}'
    publisher: {c['publisher']}
    license: '{c['license']}'
    source_url: {c['source_url']}
    source_sha256: {c['source_sha256']}
    source_bytes: {c['source_bytes']}
    mirror: {{release_tag: {c['mirror']['release_tag']}, asset: {c['mirror']['asset']}}}
    election_prefix: '{c['election_prefix']}'
    files:
      mesas: {c['files']['mesas']}
      candidaturas_mesa: {c['files']['candidaturas_mesa']}
      candidaturas: {c['files']['candidaturas']}
    province: '{c['province']}'
    expected:
      ccaa: '{e['ccaa']}'
      sections: {e['sections']}
      polling_stations: {e['polling_stations']}
      parties: {e['parties']}
      candidate_votes: {e['candidate_votes']}
      blank_votes: {e['blank_votes']}
      null_votes: {e['null_votes']}
      voters: {e['voters']}
      cera_records: {e['cera_records']}
    official_totals:
      publisher: '{c['official_totals']['publisher']}'""")
    return "\n".join(out) + "\n"


def verificar(zip_path: Path, cs: dict[str, dict], *, con_siglas: bool = False, root: Path = ROOT,
              eleccion: str = hc.ELECCION) -> dict[str, list[str]]:
    """resolve + convert por contrato (lector de la 03). Con `con_siglas`, devuelve las siglas sin regla por código."""
    sin_regla: dict[str, list[str]] = {}
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        (d / "c.yaml").write_text(yaml.safe_dump({"schema": "ddd-infoelectoral-contracts/1.0", "contracts": cs},
                                                  allow_unicode=True, sort_keys=False), encoding="utf-8")
        for eid, c in cs.items():
            ct = fim.resolve(election_id=eid, territory_id=c["territory_id"], election_date=c["election_date"],
                             root_dir=d, contract_path=Path("c.yaml"), comprobar_registro=False)
            resumen = fim.convert(zip_path, ct, d / "m.csv")
            if con_siglas:
                import csv
                with (d / "m.csv").open(encoding="utf-8", newline="") as fh:
                    siglas = {r["partido"] for r in csv.DictReader(fh)}
                malas = hc.siglas_sin_regla(siglas, c["province"], eleccion, root)
                if malas:
                    sin_regla[c["province"]] = malas
            assert resumen["province"] == c["province"]
    return sin_regla


def sugerencias(siglas: list[str], codigo: str, root: Path = ROOT) -> dict[str, str]:
    """Para cada sigla sin regla, la candidatura BOE 2026 de la provincia de nombre más parecido (solo orientación)."""
    import difflib
    boe = sorted(hc.candidaturas_boe(root).get(codigo, set()))
    out = {}
    for s in siglas:
        cerca = difflib.get_close_matches(s, boe, n=1, cutoff=0.75)
        if cerca:
            out[s] = cerca[0]
    return out


def escribir(cs: dict[str, dict], root: Path = ROOT, hoy: str = FECHA) -> Path:
    """Añade los bloques al YAML con VERSIÓN nueva y copia del anterior en archivo/legacy/. No pisa: falla si ya hay 2026."""
    ruta = raiz_motor(root) / CONTRATOS
    texto = ruta.read_text(encoding="utf-8")
    ya = [k for k in cs if re.search(rf"(?m)^  {re.escape(k)}:", texto)]
    if ya:
        raise ValueError(f"ya hay contratos 2026 en {CONTRATOS} ({len(ya)}, p. ej. {ya[0]}): no se pisan")
    m = re.search(r"(?m)^# VERSIÓN: (\d+)\.(\d+)\.(\d+) · FECHA: (\d{4})-(\d\d)-(\d\d)", texto)
    if not m:
        raise ValueError("cabecera VERSIÓN/FECHA no reconocida en el YAML de contratos")
    v_ant = f"{m[1]}.{m[2]}.{m[3]}"
    v_nueva = f"{m[1]}.{int(m[2]) + 1}.0"
    f_ant = f"{m[4]}{m[5]}{m[6]}"
    legacy = f"archivo/legacy/configuracion/contratos_infoelectoral_v{v_ant}_{f_ant}.yaml"
    (root / legacy).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ruta, root / legacy)
    nuevo = re.sub(r"(?m)^# VERSIÓN: .*$", f"# VERSIÓN: {v_nueva} · FECHA: {hoy} · ESTADO: candidato", texto, count=1)
    nuevo = re.sub(r"(?m)^# ANTERIOR: .*$",
                   f"# CAMBIOS {v_nueva} (T-564): alta de los 52 contratos de las generales del 29-11-2026 "
                   f"(motor/herramientas/generar_contratos_infoelectoral_2026.py; totales calculados del ZIP de Interior).\n"
                   f"# ANTERIOR: {legacy}", nuevo, count=1)
    ruta.write_text(nuevo.rstrip("\n") + "\n" + bloque_yaml(cs), encoding="utf-8")
    return root / legacy


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("orden", choices=("generar", "siglas"))
    ap.add_argument("--zip", type=Path, required=True)
    ap.add_argument("--source-url", required=True, help="URL oficial del ZIP (la da el propietario; nunca de memoria)")
    ap.add_argument("--prefix", default=PREFIJO, help="prefijo de línea del ZIP (por defecto 02202611)")
    ap.add_argument("--release-tag", help="release espejo (por defecto fuente-infoelectoral-<prefijo>)")
    ap.add_argument("--root-dir", type=Path, default=ROOT)
    ap.add_argument("--escribir", action="store_true", help="solo con «generar»: añade los 52 bloques al YAML")
    a = ap.parse_args(argv)
    try:
        cs = contratos(a.zip, source_url=a.source_url, prefijo=a.prefix, release_tag=a.release_tag, root=a.root_dir)
        sin = verificar(a.zip, cs, con_siglas=a.orden == "siglas", root=a.root_dir)
    except FormatoNoEncaja as e:
        print(f"FORMATO_NO_ENCAJA (D-118): {e}")
        return 5
    except ValueError as e:
        print(f"ERROR: {e}")
        return 1
    print(f"{len(cs)} contratos válidos para {FECHA} (resolve + convert de la 03, totales y CERA cuadran)")
    if a.orden == "siglas":
        for cod, siglas in sorted(sin.items()):
            print(f"SIGLAS_SIN_REGLA provincia {cod}: {siglas}")
            for sigla, parecida in sugerencias(siglas, cod, a.root_dir).items():
                print(f"  PROPUESTA (decide el propietario) {sigla!r} ~ candidatura BOE {parecida!r}")
        print("siglas: " + ("FALLA (arriba; las reglas son del propietario)" if sin else "todas con regla o candidatura BOE"))
        return 4 if sin else 0
    if a.escribir:
        print(f"escrito en {CONTRATOS}; copia anterior en {escribir(cs, a.root_dir)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
