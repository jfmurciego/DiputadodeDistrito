#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Inventario de aproximaciones por elección y provincia: votos reubicados por mayoría (M07) o por donante (época) (M-A5-14).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Inventario de aproximaciones de los votos reubicados
FECHA: 2026-12-18
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 (M-A5-14): fichero nuevo.
MOTIVO: H-A5-14 de la auditoría del 18-12-2026: M07 reubica sin repartir (una sección «partida» va ENTERA al distrito con más población:
  `apply_section_equivalence`) y el camino por época mueve los votos de secciones sin geometría a la sucesora del donante más cercano
  (`votos_sin_geometria`, T-780). Es una aproximación geográfica que queda medida en informes internos; el paquete público de datos abiertos no decía
  cuántos votos se reubican, en qué elección ni en qué provincia.
QUÉ HACE: lee las evidencias ya escritas (`<raiz>/datos/resultados/historico/<AAAAMM>/<territorio>/reconciliacion.json`, o la carpeta que se indique) y
  escribe `aproximaciones.json` (esquema `ddd.aproximaciones/1.0`) junto a `INDEX.json`: por elección, el recuento y los votos reubicados; por provincia y elección,
  lo que su evidencia declara (con su ruta y sha256). Dos clases, tal como las miden las evidencias y sin recalcular nada:
  `mayoria` = bloque `section_equivalence` de M07 (`votes_assigned_by_majority_across_districts`; su suma sale de `majority_assignments`, y si el total declarado no es
  esa suma, falla cerrado) y `donante` = bloque `votos_sin_geometria` (`votos_reasignados`, suma de `reasignados`; los `no_resueltos` NO son votos reubicados: se anotan
  aparte, siguen siendo pérdida declarada). Una clase que la evidencia no declara queda `null` (no se supone cero: «sin declarar» no es «sin reubicación»), también en los
  totales de la elección: `votos_reubicados`, `por_mayoria`, `por_donante` y `votos_fuente` suman solo lo que declaran las provincias que lo declaran y son `null` si ninguna lo declara
  (`provincias_que_declaran` cuenta las provincias con evidencia que declaran alguna clase; 0 es una medida, no un «sin declarar»); un
  `section_equivalence` con `status` NOT_DECLARED (contrato sin tabla de equivalencia) cuenta 0 declarado. Las provincias del universo (claves de INDEX.json)
  sin ninguna evidencia en la carpeta van a `sin_evidencia` por elección. Solo biblioteca estándar y sin red; no toca motor, contratos, política ni huellas.
  `resumen_indice` da el bloque que `generar_datos_abiertos.py` incorpora a INDEX.json si `aproximaciones.json` existe (ruta, sha256 y totales por elección).
USO: python motor/herramientas/inventario_aproximaciones.py generar|comprobar [--raiz DIR] [--evidencias DIR] [--salida DIR]
  `generar` escribe `<salida>/aproximaciones.json` (por defecto `datos/abiertos/`); `comprobar` sale con 1 si el fichero versionado no es el que salen de las evidencias
  (o si el bloque `aproximaciones` de INDEX.json no coincide con él).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "ddd.aproximaciones/1.0"
EVIDENCIAS = "datos/resultados/historico"
SALIDA = "datos/abiertos"
FICHERO = "aproximaciones.json"
RE_ELECCION = re.compile(r"^(\d{4})-?(\d{2})$")
ESTADOS_M07 = {"CONSUMED", "NOT_DECLARED"}
DESCRIPCION = ("Votos reubicados (no repartidos) al llevar los resultados de una elección a los distritos vigentes: `mayoria` = sección partida que va entera al distrito con más "
               "población (M07); `donante` = sección sin geometría que pasa a su sucesora según el seccionado más cercano (mapa por época). `null` = la evidencia no lo declara "
               "(en los totales de una elección, ninguna de sus provincias lo declara); un total suma solo las provincias que lo declaran.")


class ErrorInventario(ValueError):
    """Evidencia incoherente o ilegible: se falla cerrado, nunca se publica una cifra supuesta."""


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _suma(a: int | None, b: int | None) -> int | None:
    """Suma de totales con «sin declarar»: None solo si ninguno de los dos se declara (un 0 declarado cuenta)."""
    return b if a is None else a if b is None else a + b


def _entero(valor, donde: str) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < 0:
        raise ErrorInventario(f"APROX_VOTOS_NO_VALIDOS {donde}: {valor!r}")
    return valor


def _mayoria(se: dict, donde: str) -> dict:
    estado = se.get("status")
    if estado not in ESTADOS_M07:
        raise ErrorInventario(f"APROX_ESTADO_M07_DESCONOCIDO {donde}: {estado!r}")
    if estado == "NOT_DECLARED":  # el contrato no trae tabla de equivalencia: M07 no reubica nada por mayoría
        return {"votos": 0, "secciones": 0, "max_cuota_segundo": 0.0}
    asignaciones = se.get("majority_assignments") or []
    votos = sum(_entero(a.get("votes"), f"{donde} majority_assignments") for a in asignaciones)
    if _entero(se.get("votes_assigned_by_majority_across_districts"), donde) != votos:
        raise ErrorInventario(f"APROX_MAYORIA_INCOHERENTE {donde}: declara {se.get('votes_assigned_by_majority_across_districts')} y las asignaciones suman {votos}")
    if se.get("sections_assigned_by_majority_across_districts") != len(asignaciones):
        raise ErrorInventario(f"APROX_MAYORIA_INCOHERENTE {donde}: secciones declaradas {se.get('sections_assigned_by_majority_across_districts')} y {len(asignaciones)} asignaciones")
    return {"votos": votos, "secciones": len(asignaciones), "max_cuota_segundo": se.get("max_runner_up_population_share")}


def _donante(vsg: dict, donde: str) -> dict:
    reasignados, no_resueltos = vsg.get("reasignados") or [], vsg.get("no_resueltos") or []
    votos = sum(_entero(f.get("votos"), f"{donde} reasignados") for f in reasignados)
    sin = sum(_entero(f.get("votos"), f"{donde} no_resueltos") for f in no_resueltos)
    if _entero(vsg.get("votos_reasignados"), donde) != votos or _entero(vsg.get("votos_no_resueltos"), donde) != sin:
        raise ErrorInventario(f"APROX_DONANTE_INCOHERENTE {donde}: declara {vsg.get('votos_reasignados')}/{vsg.get('votos_no_resueltos')} y las filas suman {votos}/{sin}")
    return {"votos": votos, "secciones": len(reasignados), "donantes": sorted({int(f["donante_anio"]) for f in reasignados if f.get("donante_anio") is not None}),
            "no_resueltos_votos": sin, "no_resueltos_secciones": len(no_resueltos)}


def leer_evidencia(ruta: Path, donde: str = "") -> dict:
    """De un `reconciliacion.json`: {mayoria|None, donante|None, votos_fuente|None}. Sin cálculo propio: solo lo que declara y que su total cuadre con sus filas."""
    try:
        d = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ErrorInventario(f"APROX_EVIDENCIA_ILEGIBLE {ruta}: {exc}") from exc
    donde = donde or ruta.as_posix()
    se, vsg = d.get("section_equivalence"), d.get("votos_sin_geometria")
    fuente = d.get("source_votes")
    return {"mayoria": _mayoria(se, donde) if isinstance(se, dict) else None, "donante": _donante(vsg, donde) if isinstance(vsg, dict) else None,
            "votos_fuente": fuente if isinstance(fuente, int) and not isinstance(fuente, bool) and fuente >= 0 else None}


def _territorio(nombre: str) -> str:
    if str(ROOT / "motor") not in sys.path:
        sys.path.insert(0, str(ROOT / "motor"))
    try:
        from ddd_core import territorio_ids as ids
        return ids.resolver_id(nombre)
    except Exception:  # noqa: BLE001 - un nombre que la tabla maestra no conoce se conserva tal cual
        return nombre


def _universo(raiz: Path, salida: Path) -> list[str]:
    for p in (salida / "INDEX.json", raiz / SALIDA / "INDEX.json"):
        if p.is_file():
            return sorted(json.loads(p.read_text(encoding="utf-8")).get("territorios") or {})
    return []


def construir(raiz: Path = ROOT, evidencias: Path | None = None, salida: Path | None = None) -> dict:
    ev = evidencias or raiz / EVIDENCIAS
    salida = salida or raiz / SALIDA
    provincias: dict[str, dict] = {}
    for carpeta in sorted(p for p in ev.iterdir() if p.is_dir() and RE_ELECCION.match(p.name)) if ev.is_dir() else []:
        m = RE_ELECCION.match(carpeta.name)
        eleccion = f"{m.group(1)}-{m.group(2)}"
        for fich in sorted(carpeta.glob("*/reconciliacion.json")):
            t = _territorio(fich.parent.name)
            rel = fich.relative_to(raiz).as_posix() if fich.is_relative_to(raiz) else fich.as_posix()
            lectura = leer_evidencia(fich, f"{eleccion} {t}")
            declarados = [b["votos"] for b in (lectura["mayoria"], lectura["donante"]) if b]
            reubicados = sum(declarados) if declarados else None  # sin ninguna clase declarada no hay cifra (no se supone 0)
            fuente = lectura["votos_fuente"]
            fila = {"evidencia": {"ruta": rel, "sha256": sha256(fich)}, "mayoria": lectura["mayoria"], "donante": lectura["donante"],
                    "votos_reubicados": reubicados, "votos_fuente": fuente,
                    "pct_reubicado": round(100 * reubicados / fuente, 4) if reubicados is not None and fuente else None}
            if eleccion in provincias.setdefault(t, {}):
                raise ErrorInventario(f"APROX_EVIDENCIA_DUPLICADA {eleccion} {t}")
            provincias[t][eleccion] = fila
    universo = _universo(raiz, salida)
    elecciones: dict[str, dict] = {}
    for t, por in provincias.items():
        for e, f in por.items():
            # None = ninguna provincia de la elección lo declara (no 0): «sin declarar» no es «sin reubicación» (R7, M-A5-14)
            r = elecciones.setdefault(e, {"provincias_con_evidencia": 0, "provincias_que_declaran": 0, "votos_reubicados": None, "por_mayoria": None, "por_donante": None,
                                          "votos_fuente": None, "sin_evidencia": []})
            r["provincias_con_evidencia"] += 1
            r["provincias_que_declaran"] += 1 if (f["mayoria"] or f["donante"]) else 0
            r["votos_reubicados"] = _suma(r["votos_reubicados"], f["votos_reubicados"])
            r["por_mayoria"] = _suma(r["por_mayoria"], (f["mayoria"] or {}).get("votos"))
            r["por_donante"] = _suma(r["por_donante"], (f["donante"] or {}).get("votos"))
            r["votos_fuente"] = _suma(r["votos_fuente"], f["votos_fuente"])
    for e, r in elecciones.items():
        r["sin_evidencia"] = [t for t in universo if e not in provincias.get(t, {})]
    return {"schema": SCHEMA, "descripcion": DESCRIPCION, "elecciones": dict(sorted(elecciones.items())), "provincias": dict(sorted(provincias.items()))}


def texto(inv: dict) -> str:
    return json.dumps(inv, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def resumen_indice(ruta: Path) -> dict:
    """Bloque `aproximaciones` de INDEX.json: ruta, sha256 y totales por elección de `aproximaciones.json` (lo que `generar_datos_abiertos.py` incorpora si existe)."""
    inv = json.loads(ruta.read_text(encoding="utf-8"))
    if inv.get("schema") != SCHEMA:
        raise ErrorInventario(f"APROX_ESQUEMA_DESCONOCIDO {ruta}: {inv.get('schema')!r}")
    return {"ruta": ruta.name, "sha256": sha256(ruta), "esquema": SCHEMA,
            "elecciones": {e: {k: r[k] for k in ("provincias_con_evidencia", "provincias_que_declaran", "votos_reubicados", "por_mayoria", "por_donante")}
                           for e, r in inv["elecciones"].items()}}


def comprobar(raiz: Path = ROOT, evidencias: Path | None = None, salida: Path | None = None) -> list[str]:
    salida = salida or raiz / SALIDA
    fich = salida / FICHERO
    if not fich.is_file():
        return [f"{FICHERO}: no existe en {salida}"]
    err = []
    if fich.read_text(encoding="utf-8") != texto(construir(raiz, evidencias, salida)):
        err.append(f"{FICHERO}: no es el que salen de las evidencias; regenéralo con inventario_aproximaciones.py generar")
    idx = salida / "INDEX.json"
    if idx.is_file():
        bloque = json.loads(idx.read_text(encoding="utf-8")).get("aproximaciones")
        if bloque != resumen_indice(fich):
            err.append("INDEX.json: el bloque `aproximaciones` falta o no coincide con aproximaciones.json; regenera datos/abiertos/")
    return err


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("orden", choices=("generar", "comprobar"))
    ap.add_argument("--raiz", type=Path, default=ROOT)
    ap.add_argument("--evidencias", type=Path, help=f"carpeta de evidencias (por defecto <raiz>/{EVIDENCIAS})")
    ap.add_argument("--salida", type=Path, help=f"carpeta de aproximaciones.json (por defecto <raiz>/{SALIDA})")
    a = ap.parse_args(argv)
    try:
        if a.orden == "comprobar":
            err = comprobar(a.raiz, a.evidencias, a.salida)
            print("\n".join(err) or "aproximaciones al día")
            return 1 if err else 0
        inv = construir(a.raiz, a.evidencias, a.salida)
        destino = (a.salida or a.raiz / SALIDA) / FICHERO
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(texto(inv), encoding="utf-8")
        print(f"{FICHERO}: {len(inv['elecciones'])} elecciones, {sum(len(v) for v in inv['provincias'].values())} evidencias en {destino}")
        return 0
    except ErrorInventario as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
