#!/usr/bin/env python3
"""Vigente del Congreso → elección general del 29-11-2026 (T-568, D-225 opción A).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.1 · FECHA: 2026-11-30 · ESTADO: candidato
CAMBIOS: 1.1.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
CAMBIOS 1.1.0 (T-586, vía b): opción `--solo-filas`: escribe las 104 filas y la legislatura vigente sin exigir los
  contratos 2026 (la parte electoral sigue sin poder prepararse hasta que existan); `--escribir` sigue fallando sin ellos.
  T-594: `--solo-filas` marca las 52 filas del registro con `datos_oficiales: PENDIENTES`; `--escribir` (con contratos) la quita
  en el mismo cambio (marca y contrato a la vez son un error).
ANTERIOR: archivo/legacy/herramientas/vigente_congreso_2026_v1.0.0_20261130.py
QUÉ HACE: reescribe las 52 filas nacNN de `motor/configuracion/registro_electoral.yaml` y las 52 de
  `motor/configuracion/preparacion_legislatura_vigente.yaml` (104 filas: election_id, election_date, título y fuente electoral)
  con los datos de `motor/configuracion/elecciones_generales_2026.yaml` (BOE-A-2026-20742, con sha256), y regenera
  `motor/configuracion/legislatura_vigente.yaml`. Nada de memoria.
  - `comprobar` (por defecto): dice cuántas filas cambiarían y si faltan contratos 2026; no escribe.
  - `--escribir`: aplica, sube la cabecera de la preparación (copia en archivo/legacy/) y regenera la legislatura vigente.
    Exige los 52 contratos 2026 (election_id de `elecciones_generales_2026.yaml`) en `motor/configuracion/contratos_infoelectoral.yaml` (T-564, con el
    ZIP real); sin ellos sale con código 3 y no toca nada.
NO HACE: tocar los gemelos `congreso350_*` (K de 2023), las autonómicas, lo territorial (M06 vigentes) ni el visor.
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path
import sys as _sys_t754  # noqa: E402
from pathlib import Path as _Path_t754  # noqa: E402
if str(_Path_t754(__file__).resolve().parents[1]) not in _sys_t754.path:  # T-754: los paquetes viven en motor/
    _sys_t754.path.insert(0, str(_Path_t754(__file__).resolve().parents[1]))
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)

import yaml

ROOT = Path(__file__).resolve().parents[2]
UNIVERSO = Path("configuracion/elecciones_generales_2026.yaml")
REGISTRO = Path("configuracion/registro_electoral.yaml")
PREPARACION = Path("configuracion/preparacion_legislatura_vigente.yaml")
CONTRATOS = Path("configuracion/contratos_infoelectoral.yaml")
VIGENTE = Path("configuracion/legislatura_vigente.yaml")
FECHA = "2026-11-29"
FUENTE = "'Ministerio del Interior — Infoelectoral, resultados por mesa, Congreso 29-11-2026'"
NAC = re.compile(r"^nac\d{2}$")


class VigenteError(ValueError):
    pass


def universo(root: Path = ROOT) -> dict[str, dict]:
    data = yaml.safe_load((raiz_motor(root) / UNIVERSO).read_text(encoding="utf-8")) or {}
    filas = {str(c["territory_id"]): {"election_id": str(c["election_id"]), "election_date": str(data["election_date"])}
             for c in data.get("circunscripciones") or [] if NAC.match(str(c.get("territory_id")))}
    if len(filas) != 52:
        raise VigenteError(f"{UNIVERSO}: se esperaban 52 circunscripciones nacNN y hay {len(filas)}")
    return filas


def transformar_registro(texto: str, filas: dict[str, dict], pendiente: bool | None = None) -> tuple[str, int]:
    """Filas `  nacNN: {…}` del registro: election_id, election_date y año del título.
    `pendiente` (T-594): True añade `datos_oficiales: PENDIENTES`, False la quita, None no la toca."""
    out, n = [], 0
    for linea in texto.splitlines(keepends=True):
        m = re.match(r"^  (nac\d{2}): \{", linea)
        if m and m.group(1) in filas:
            f = filas[m.group(1)]
            nueva = re.sub(r"election_id: [^,}]+", f"election_id: {f['election_id']}", linea, count=1)
            nueva = re.sub(r"election_date: '[^']*'", f"election_date: '{f['election_date']}'", nueva, count=1)
            nueva = re.sub(r"(title: Congreso de los Diputados )\d{4}", r"\g<1>" + f["election_date"][:4], nueva, count=1)
            if pendiente is not None:
                nueva = nueva.replace(", datos_oficiales: PENDIENTES}", "}")
                if pendiente:
                    nueva = re.sub(r"\}(\s*)$", r", datos_oficiales: PENDIENTES}\1", nueva, count=1)
            n += nueva != linea
            linea = nueva
        out.append(linea)
    return "".join(out), n


def transformar_preparacion(texto: str, filas: dict[str, dict]) -> tuple[str, int]:
    """Bloques `- territory_id: nacNN` de la preparación: election_id, election_date y fuente electoral."""
    out, n, actual, cambiado = [], 0, None, False
    for linea in texto.splitlines(keepends=True):
        m = re.match(r"^  - territory_id: (\S+)", linea)
        if m:
            n += cambiado
            actual, cambiado = (m.group(1) if m.group(1) in filas else None), False
        elif actual:
            f = filas[actual]
            nueva = linea
            if linea.startswith("    election_id: "):
                nueva = f"    election_id: {f['election_id']}\n"
            elif linea.startswith("    election_date: "):
                nueva = f"    election_date: '{f['election_date']}'\n"
            elif linea.startswith("    electoral: {source: "):
                nueva = re.sub(r"source: '[^']*'", f"source: {FUENTE}", linea, count=1)
            cambiado |= nueva != linea
            linea = nueva
        out.append(linea)
    return "".join(out), n + cambiado


def contratos_ausentes(root: Path, filas: dict[str, dict]) -> list[str]:
    ruta = raiz_motor(root) / CONTRATOS
    texto = ruta.read_text(encoding="utf-8") if ruta.is_file() else ""
    return sorted(f["election_id"] for f in filas.values()
                  if not re.search(rf"^  {re.escape(f['election_id'])}:", texto, re.M))


def _cabecera_preparacion(texto: str, legacy_rel: str, solo_filas: bool = False) -> str:
    m = re.search(r"^# VERSIÓN: (\d+)\.(\d+)\.(\d+)", texto, re.M)
    if not m:
        raise VigenteError(f"{PREPARACION}: sin cabecera VERSIÓN")
    nueva = f"{m.group(1)}.{int(m.group(2)) + 1}.0"
    texto = texto.replace(m.group(0), f"# VERSIÓN: {nueva}", 1)
    texto = re.sub(r"^# VERSIÓN: (.*)— .*$", rf"# VERSIÓN: \1— Congreso: elección general del 29-11-2026", texto, count=1, flags=re.M)
    texto = re.sub(r"^# FECHA: [^;\n]*", f"# FECHA: {FECHA}", texto, count=1, flags=re.M)
    texto = re.sub(
        r"^# ANTERIOR: .*$",
        f"# CAMBIOS {nueva} (T-568, D-225 opción A): las 52 provincias del Congreso pasan a la elección del 29-11-2026\n"
        "#   (election_id, election_date y fuente electoral) con herramientas/vigente_congreso_2026.py"
        + (" --solo-filas (sin contratos 2026).\n" if solo_filas else "; lo territorial no cambia.\n")
        +
        f"# ANTERIOR: {legacy_rel}",
        texto, count=1, flags=re.M,
    )
    return texto


def aplicar(root: Path = ROOT, *, escribir: bool = False, solo_filas: bool = False) -> dict:
    filas = universo(root)
    reg, n_reg = transformar_registro((raiz_motor(root) / REGISTRO).read_text(encoding="utf-8"), filas, pendiente=not escribir)
    prep_txt = (raiz_motor(root) / PREPARACION).read_text(encoding="utf-8")
    prep, n_prep = transformar_preparacion(prep_txt, filas)
    faltan = contratos_ausentes(root, filas)
    res = {"registro": n_reg, "preparacion": n_prep, "contratos_ausentes": len(faltan), "escrito": False}
    if not (escribir or solo_filas) or (n_reg == 0 and n_prep == 0):
        return res
    if faltan and not solo_filas:
        raise VigenteError(f"faltan {len(faltan)} contratos 2026 en {CONTRATOS} (p. ej. {faltan[0]}): genera antes con T-564")
    m = re.search(r"^# VERSIÓN: (\d+\.\d+\.\d+)", prep_txt, re.M)
    legacy_rel = f"archivo/legacy/configuracion/preparacion_legislatura_vigente_v{m.group(1) if m else 'x'}_{FECHA.replace('-', '')}.yaml"
    if n_prep:
        (root / legacy_rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(raiz_motor(root) / PREPARACION, root / legacy_rel)
        prep = _cabecera_preparacion(prep, legacy_rel, solo_filas)
    (raiz_motor(root) / REGISTRO).write_text(reg, encoding="utf-8")
    (raiz_motor(root) / PREPARACION).write_text(prep, encoding="utf-8")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import legislatura_vigente as lv  # noqa: E402

    (raiz_motor(root) / VIGENTE).write_text(lv.dump_config(lv.build_config(root)), encoding="utf-8")
    res["escrito"] = True
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("accion", nargs="?", default="comprobar", choices=["comprobar"])
    ap.add_argument("--escribir", action="store_true", help="aplica las 104 filas y regenera la legislatura vigente")
    ap.add_argument("--solo-filas", action="store_true",
                    help="aplica las 104 filas y la legislatura vigente sin exigir contratos 2026 (T-586, vía b)")
    ap.add_argument("--root-dir", type=Path, default=ROOT)
    a = ap.parse_args(argv)
    if a.escribir and a.solo_filas:
        ap.error("--escribir y --solo-filas son excluyentes")
    try:
        res = aplicar(a.root_dir, escribir=a.escribir, solo_filas=a.solo_filas)
    except VigenteError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3
    print(f"registro: {res['registro']} filas · preparación: {res['preparacion']} filas · "
          f"contratos 2026 ausentes: {res['contratos_ausentes']} · escrito: {'sí' if res['escrito'] else 'no'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
