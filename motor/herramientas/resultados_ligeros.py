#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Resultados electorales ligeros por territorio, versionados en git (T-53).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.6.1 · FECHA: 2026-12-05 · ESTADO: candidato
CAMBIOS: 1.6.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
CAMBIOS 1.6.0 (T-599 PR 3b, diseño T-395 C15): `generar(..., kind="historico_m08")` y `--kind historico`: resultados ligeros de una elección
  histórica desde los `historico_m08` del registro, con salida propia datos/resultados/epoca/<AAAA-MM>/ (nunca pisa lo vigente); una elección sin
  entradas falla cerrado (RESULTADOS_SIN_ENTRADAS). Sin `--kind`, idéntico a 1.5.0.
ANTERIOR (1.5.0): archivo/legacy/herramientas/resultados_ligeros_v1.5.0_20261114.py
CAMBIOS 1.5.0 (T-291, D-65): `generar(..., eleccion)` y `--eleccion`; con una elección distinta de la por defecto la
  salida es datos/resultados/<elección>/ (salvo --salida explícita): nunca pisa la de 2023.
ANTERIOR: archivo/legacy/herramientas/resultados_ligeros_v1.4.2_20261114.py
CAMBIOS: 1.4.1: T-203, la constante viene de eleccion_por_defecto (ligero), no del registro (pyproj).
CAMBIOS 1.4.2 (T-220): ids de territorio nuevos de la tabla maestra (aut01…nac52, D-61); el id viejo se lee vía ddd_core.territorio_ids.
ANTERIOR: archivo/legacy/herramientas/resultados_ligeros_v1.4.1_20261112.py
CAMBIOS: 1.4.0: T-203, ELECCION_POR_DEFECTO se importa de registro_publicaciones_visor en vez de repetir el literal.
ANTERIOR: archivo/legacy/herramientas/resultados_ligeros_v1.3.0_20261110.py
CAMBIOS: 1.3.0: T-201, `vigentes(registro, eleccion)` y `vigente_por_eleccion`: la vigente es la de (territorio, elección), nunca solo el run_id
  mayor; sin elección explícita, 2023-07-23 (entradas sin `election_date` incluidas). Salida idéntica si el registro no trae elecciones.
ANTERIOR: archivo/legacy/herramientas/resultados_ligeros_v1.2.0_20261110.py
CAMBIOS: 1.2.0: conserva todas las claves ajenas del MANIFEST (p. ej. «partidos_runs») y solo borra los CSV de territorios
  que su MANIFEST anterior listaba (no contraste_2023.csv ni otros ficheros ajenos) (T-114).
CAMBIOS: 1.1.0: conserva la clave «partidos» del MANIFEST y no borra <territorio>_partidos.csv (T-67).
MOTIVO: los votos por partido los escribe motor/herramientas/resultados_partidos.py en el mismo directorio.
ANTERIOR: archivo/legacy/herramientas/resultados_ligeros_v1.1.0_20261108.py
QUÉ HACE: por cada territorio con canonical_m08 vigente (el run más reciente) en motor/orchestracion/publicaciones_visor.json,
  lee el M08 (blob inmutable de git, verificado con su sha256) y escribe datos/resultados/<territorio>.csv con una fila por
  distrito: distrito, poblacion, votos_totales, ganador, votos_ganador, porcentaje_ganador (el M08 solo trae el ganador, no
  los votos de cada partido). Escribe también datos/resultados/MANIFEST.json (run, blob_sha y sha256 de origen, sha256 de
  cada CSV). Salida determinista: dos ejecuciones dan los mismos bytes; un CSV que no cambia no se reescribe.
Uso: python motor/herramientas/resultados_ligeros.py [--salida DIR] [--cache DIR] [--m08-dir DIR] [--registro JSON]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTRO_VISOR = ROOT / "motor/orchestracion/publicaciones_visor.json"
SALIDA = ROOT / "datos/resultados"
REPO = "jfmurciego/DiputadodeDistrito"
CABECERA = ["distrito", "poblacion", "votos_totales", "ganador", "votos_ganador", "porcentaje_ganador"]


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


if str(ROOT / "motor") not in sys.path:
    sys.path.insert(0, str(ROOT / "motor"))
from herramientas.eleccion_por_defecto import ELECCION_POR_DEFECTO  # noqa: E402,F401
from ddd_core import territorio_ids  # noqa: E402  (T-220: lectura con id viejo o nuevo)


def eleccion_de(p: dict) -> str:
    return str(p.get("election_date") or ELECCION_POR_DEFECTO)


def _ambito(territorio: str) -> str | None:
    try:
        return territorio_ids.ambito(territorio)
    except (territorio_ids.IdTerritorioDesconocido, territorio_ids.IdReservado):
        return None


def vigente_por_eleccion(products: list[dict], kind: str, eleccion: str = ELECCION_POR_DEFECTO,
                         ambito: str | None = None) -> dict[str, dict]:
    """territorio → producto `kind` de la elección dada con el run_id mayor (T-201: nunca el mayor entre elecciones).

    T-220: el id viejo y el nuevo son el mismo territorio (ddd_core.territorio_ids.resolver_id); la clave es el
    territory_id del producto vigente. `ambito` (AUT | NAC) filtra por el resolutor, nunca por prefijo.
    """
    prods: dict[str, dict] = {}
    for p in products:
        tid = str(p.get("territory_id", ""))
        if p.get("kind") != kind or eleccion_de(p) != eleccion or (ambito is not None and _ambito(tid) != ambito):
            continue
        try:
            t = territorio_ids.resolver_id(tid)
        except (territorio_ids.IdTerritorioDesconocido, territorio_ids.IdReservado):
            t = tid
        if t not in prods or int(p["run_id"]) > int(prods[t]["run_id"]):
            prods[t] = p
    return {p["territory_id"]: p for p in prods.values()}


def vigentes(registro: Path = REGISTRO_VISOR, eleccion: str = ELECCION_POR_DEFECTO, kind: str = "canonical_m08") -> dict[str, dict]:
    """territorio → producto `kind` (canonical_m08 o historico_m08) de la elección dada (por defecto 2023) con el run más reciente."""
    prods = vigente_por_eleccion(json.loads(registro.read_text(encoding="utf-8"))["products"], kind, eleccion)
    return dict(sorted(prods.items()))


def filas_m08(datos: bytes) -> list[list]:
    z = zipfile.ZipFile(io.BytesIO(datos))
    gj = json.loads(z.read(next(n for n in sorted(z.namelist()) if n.endswith(".geojson"))))
    filas = []
    for f in sorted(gj["features"], key=lambda f: int(f["properties"]["district_id"])):
        p = f["properties"]
        pct = p.get("winner_share")
        filas.append([int(p["district_id"]), p.get("district_pop", ""), p.get("total_votes", ""),
                      p.get("winner_party") or "", p.get("winner_votes", ""),
                      "" if pct is None else f"{pct * 100:.4f}"])
    return filas


def csv_bytes(filas: list[list]) -> bytes:
    s = io.StringIO()
    w = csv.writer(s, lineterminator="\n")
    w.writerow(CABECERA)
    w.writerows(filas)
    return s.getvalue().encode("utf-8")


def bajar_blob(p: dict) -> bytes:
    r = subprocess.run(["gh", "api", f"repos/{REPO}/git/blobs/{p['blob_sha']}", "-H", "Accept: application/vnd.github.raw"],
                       capture_output=True)
    if r.returncode:
        raise RuntimeError(f"blob {p['blob_sha']}: {r.stderr.decode(errors='replace')[:200]}")
    return r.stdout


def salida_de(eleccion: str, salida: Path | None = None, kind: str = "canonical_m08") -> Path:
    """La elección por defecto escribe en datos/resultados; cualquier otra, en datos/resultados/<elección>/;
    una elección histórica (`historico_m08`), en datos/resultados/epoca/<AAAA-MM>/."""
    if salida is not None:
        return salida
    if kind == "historico_m08":
        return SALIDA / "epoca" / str(eleccion)[:7]
    return SALIDA if eleccion == ELECCION_POR_DEFECTO else SALIDA / eleccion


def generar(salida: Path = SALIDA, registro: Path = REGISTRO_VISOR, cache: Path | None = None,
            m08_dir: Path | None = None, eleccion: str = ELECCION_POR_DEFECTO, kind: str = "canonical_m08") -> dict:
    if kind not in {"canonical_m08", "historico_m08"}:
        raise ValueError(f"kind no soportado: {kind}")
    elegidas = vigentes(registro, eleccion, kind)
    if kind == "historico_m08" and not elegidas:
        raise ValueError(f"RESULTADOS_SIN_ENTRADAS: el registro no trae historico_m08 de la elección {eleccion}")
    salida.mkdir(parents=True, exist_ok=True)
    anterior = {}
    if (salida / "MANIFEST.json").exists():
        anterior = json.loads((salida / "MANIFEST.json").read_text(encoding="utf-8"))
    previo = anterior.get("territorios", {})
    ajenas = {k: v for k, v in anterior.items() if k not in {"schema", "origen", "territorios"}}
    terr = {}
    for t, p in elegidas.items():
        ant = previo.get(t)
        csv_ruta = salida / f"{t}.csv"
        if ant and ant["blob_sha"] == p["blob_sha"] and csv_ruta.exists() and sha256(csv_ruta.read_bytes()) == ant["sha256_csv"]:
            terr[t] = ant  # sin cambio: no se baja el blob
            continue
        f = (m08_dir or cache or Path("/nonexistent")) / f"{t}_{p['run_id']}.zip"
        datos = f.read_bytes() if f.exists() else (None if m08_dir else bajar_blob(p))
        if datos is None:
            continue
        if sha256(datos) != p["sha256"]:
            raise ValueError(f"SHA-256 del M08 de {t} no coincide con el registro")
        cuerpo = csv_bytes(filas_m08(datos))
        if not csv_ruta.exists() or csv_ruta.read_bytes() != cuerpo:
            csv_ruta.write_bytes(cuerpo)
        terr[t] = {"run_id": p["run_id"], "blob_sha": p["blob_sha"], "sha256_origen": p["sha256"],
                   "distritos": cuerpo.count(b"\n") - 1, "sha256_csv": sha256(cuerpo)}
    man = {"schema": "ddd.resultados-ligeros/1.0", "origen": f"orchestracion/publicaciones_visor.json ({kind})",
           "territorios": dict(sorted(terr.items()))}
    man.update(ajenas)  # «partidos», «partidos_runs»…: las escriben otras herramientas
    texto = json.dumps(man, ensure_ascii=False, indent=1) + "\n"
    ruta = salida / "MANIFEST.json"
    if not ruta.exists() or ruta.read_text(encoding="utf-8") != texto:
        ruta.write_text(texto, encoding="utf-8")
    for t in previo:  # territorios que ya no están vigentes (solo los CSV que este MANIFEST listaba)
        if t not in terr and (salida / f"{t}.csv").exists():
            (salida / f"{t}.csv").unlink()
    return man


def ganadores(salida: Path, territorio: str, producto: dict) -> list[str] | None:
    """Ganadores por distrito desde el CSV, si el manifiesto acredita el blob vigente y el sha256 del CSV; si no, None."""
    try:
        m = json.loads((salida / "MANIFEST.json").read_text(encoding="utf-8"))["territorios"][territorio]
        datos = (salida / f"{territorio}.csv").read_bytes()
    except (OSError, KeyError, ValueError):
        return None
    if m["blob_sha"] != producto["blob_sha"] or sha256(datos) != m["sha256_csv"]:
        return None
    return [r["ganador"] for r in csv.DictReader(io.StringIO(datos.decode("utf-8")))]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--salida", type=Path, default=None)
    ap.add_argument("--registro", type=Path, default=REGISTRO_VISOR)
    ap.add_argument("--cache", type=Path)
    ap.add_argument("--m08-dir", type=Path, help="ZIP <territorio>_<run>.zip ya descargados (sin red)")
    ap.add_argument("--eleccion", default=ELECCION_POR_DEFECTO, help="AAAA-MM-DD (por defecto la legislatura vigente)")
    ap.add_argument("--kind", choices=["canonical", "historico"], default="canonical",
                    help="canonical (por defecto: lo vigente) o historico (los mapas por época, T-599)")
    a = ap.parse_args(argv)
    kind = "historico_m08" if a.kind == "historico" else "canonical_m08"
    salida = salida_de(a.eleccion, a.salida, kind)
    man = generar(salida, a.registro, a.cache, a.m08_dir, eleccion=a.eleccion, kind=kind)
    print(f"{len(man['territorios'])} territorios en {salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
