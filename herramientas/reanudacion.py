#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reanudar por clave y huella (T-541a, D-262): qué etapas M01-M06 de un territorio se pueden saltar.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Reanudación por clave y huella
FECHA: 2026-12-02
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: D-217 / T-509 (apartado 4, T-541): «no hay que acordarse de qué modo usar». Criterio: relanzar sin cambios ejecuta
  0 etapas; cambiar un byte de M02 invalida M02 en adelante y no M01.
DISEÑO:
  - Identidad: la de T-598b (herramientas/producto_r2.py, D-256): sha256 del ÍNDICE CANÓNICO, una línea
    «<sha256>  <ruta>\\n» por fichero, ordenada por la ruta en bytes UTF-8. Se reimplementa aquí (misma fórmula, fijada por
    test con un literal) para no depender de #1205 ni modificarlo.
  - Huella del contrato: identidad del índice del fichero `territorios/<t>/config/<t>_<edición>.yaml`.
  - Huella de la etapa Mxx (encadenada): identidad del índice de su código (`modulos/0x_*.py` y su cierre de imports
    `ddd_core`, como `huella_checkpoint_m05.engine_files`) más dos líneas virtuales: `@contrato` (huella del contrato) y
    `@previa` (huella de la etapa anterior; vacía en M01). Cambiar M02 cambia la huella de M02 a M06 y no la de M01.
  - Clave: `ci-productos/reanudacion/<territorio>/<edición>/<huella_contrato[:12]>/<etapa>/<huella_etapa>.json`.
  - Regla: una etapa se salta si su clave está en el almacén; la primera que falta y todas las siguientes se ejecutan.
  - Almacén: cualquier objeto con `existe(clave) -> str | None` (identidad del producto o None). Aquí, en memoria y en un
    fichero JSON {clave: identidad}; el de R2 y el enganche a P20 / P00-cadena son T-541b (tras T-598b).
QUÉ HACE: `plan --territorio T --edicion E [--hechas F.json] [--json]`: plan en seco (sin red): cada etapa con su clave,
  su huella y «saltar» o «ejecutar».
NO HACE: ejecutar etapas, leer ni escribir R2, ni decidir el modo de la 00 actual.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from herramientas.huella_checkpoint_m05 import engine_files  # noqa: E402

ESQUEMA = "ddd.reanudacion/1.0"
RAIZ = "ci-productos/reanudacion"
ETAPAS = {
    "M01": "modulos/01_preparar_base_territorial.py",
    "M02": "modulos/02_construir_adyacencias.py",
    "M03": "modulos/03_construir_grafo.py",
    "M04": "modulos/04_generar_semillas.py",
    "M05": "modulos/05_optimizar_distritos.py",
    "M06": "modulos/06_consolidar_distritos.py",
}
SALTAR, EJECUTAR = "saltar", "ejecutar"


def _sha_fichero(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def indice(lineas: dict[str, str]) -> str:
    """Índice canónico de {ruta: sha256}: «<sha256>  <ruta>\\n», orden por la ruta en bytes UTF-8 (= producto_r2.indice)."""
    for r in lineas:
        if "\n" in r or "\r" in r:
            raise ValueError(f"REANUDACION_RUTA_INVALIDA: {r!r}")
    return "".join(f"{lineas[r]}  {r}\n" for r in sorted(lineas, key=lambda r: r.encode("utf-8")))


def identidad(lineas: dict[str, str]) -> str:
    return hashlib.sha256(indice(lineas).encode("utf-8")).hexdigest()


def ruta_contrato(territorio: str, edicion: str) -> str:
    return f"territorios/{territorio}/config/{territorio}_{edicion}.yaml"


def huella_contrato(root: Path, territorio: str, edicion: str) -> str:
    rel = ruta_contrato(territorio, edicion)
    return identidad({rel: _sha_fichero(Path(root) / rel)})


def ficheros_etapa(root: Path, etapa: str) -> tuple[str, ...]:
    return engine_files(Path(root), ETAPAS[etapa])


def huella_etapa(root: Path, etapa: str, contrato: str, previa: str) -> str:
    root = Path(root)
    lineas = {rel: _sha_fichero(root / rel) for rel in ficheros_etapa(root, etapa)}
    lineas["@contrato"] = contrato
    lineas["@previa"] = previa
    return identidad(lineas)


def clave(territorio: str, edicion: str, contrato: str, etapa: str, huella: str) -> str:
    for nombre, valor in (("territorio", territorio), ("edicion", edicion)):
        if not valor or "/" in valor or ".." in valor:
            raise ValueError(f"REANUDACION_{nombre.upper()}_INVALIDO: {valor!r}")
    if etapa not in ETAPAS:
        raise ValueError(f"REANUDACION_ETAPA_INVALIDA: {etapa!r}")
    return f"{RAIZ}/{territorio}/{edicion}/{contrato[:12]}/{etapa}/{huella}.json"


class AlmacenMemoria:
    def __init__(self, hechas: dict[str, str] | None = None):
        self.hechas = dict(hechas or {})

    def existe(self, k: str) -> str | None:
        return self.hechas.get(k)

    def registrar(self, k: str, ident: str) -> None:
        self.hechas[k] = ident


class AlmacenFichero(AlmacenMemoria):
    """{clave: identidad del producto} en un JSON local (plan en seco con lo que se sabe hecho)."""

    def __init__(self, ruta: Path):
        ruta = Path(ruta)
        super().__init__(json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() else {})


def plan(root: Path, territorio: str, edicion: str, almacen) -> dict:
    root = Path(root)
    contrato = huella_contrato(root, territorio, edicion)
    previa, pendiente, etapas = "", False, []
    for etapa in ETAPAS:
        h = huella_etapa(root, etapa, contrato, previa)
        k = clave(territorio, edicion, contrato, etapa, h)
        ident = None if pendiente else almacen.existe(k)
        pendiente = pendiente or ident is None
        etapas.append({"etapa": etapa, "clave": k, "huella": h, "accion": EJECUTAR if pendiente else SALTAR,
                       "identidad_producto": ident})
        previa = h
    return {"schema": ESQUEMA, "territorio": territorio, "edicion": edicion,
            "contrato": ruta_contrato(territorio, edicion), "huella_contrato": contrato, "etapas": etapas,
            "a_ejecutar": sum(e["accion"] == EJECUTAR for e in etapas)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    p = sub.add_parser("plan", help="plan en seco (sin red)")
    p.add_argument("--territorio", required=True)
    p.add_argument("--edicion", required=True)
    p.add_argument("--hechas", help="JSON {clave: identidad} con lo que ya está hecho")
    p.add_argument("--root", default=str(ROOT))
    p.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    almacen = AlmacenFichero(Path(a.hechas)) if a.hechas else AlmacenMemoria()
    r = plan(Path(a.root), a.territorio, a.edicion, almacen)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print(f"REANUDACION {r['territorio']} {r['edicion']} contrato={r['huella_contrato']} a_ejecutar={r['a_ejecutar']}")
        for e in r["etapas"]:
            print(f"  {e['etapa']}  {e['accion']:<8}  {e['clave']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
