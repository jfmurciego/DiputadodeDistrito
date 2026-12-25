#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Genera la entrada de la auditoría de K (`auditoria_reparto_k.json`) desde el catálogo y la tabla INE 65034.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Auditoría de K generada, no escrita a mano
FECHA: 2026-12-18
ESTADO: vigente
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — fichero nuevo (M-A2-12 de la auditoría del 18-12-2026).
MOTIVO: `motor/configuracion/auditoria_reparto_k.json` (entrada de `auditar_sesgo_reparto_k.py`) estaba escrito a mano para 3
  territorios y no había forma de reproducirlo desde las fuentes ni de ver que una edición lo desviaba.
QUÉ HACE: para cada territorio AUT/NAC del catálogo cuyo reparto por provincias es Hamilton (`partition_mode:
  province_hamilton` en la política), toma K del catálogo y la población provincial de la tabla 65034 versionada
  (`contraste_poblacion_seccion_2025_rd1117.csv`, suma de secciones 2025) y reparte con `hamilton` de
  `materializar_contrato_generacion` (enteros exactos). Anota el sha256 de las tres fuentes. `--comprobar` compara un JSON
  existente con lo generado (K, provincias, población y distritos) y sale con 1 si difiere.
NO HACE: cambiar K, el reparto ni ningún criterio; los territorios con reparto por componentes físicos (Baleares, Canarias y
  las provincias insulares del Congreso) no se auditan por provincia y quedan listados en `no_auditados`; tampoco escribe
  `auditoria_reparto_k.json` salvo que se le pase `--salida`.

Uso: python motor/herramientas/generar_auditoria_reparto_k.py --salida RUTA.json
     python motor/herramientas/generar_auditoria_reparto_k.py --comprobar motor/configuracion/auditoria_reparto_k.json
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

import yaml

_AQUI = Path(__file__).resolve().parent
if str(_AQUI.parent) not in sys.path:  # motor/: como materializar_contrato_generacion, para ejecutarlo como script
    sys.path.insert(0, str(_AQUI.parent))

from herramientas.materializar_contrato_generacion import hamilton  # noqa: E402

VERSION = "1.0.0"
CONFIG = _AQUI.parent / "configuracion"
CATALOGO = CONFIG / "catalogo_territorios_espana_2025.yaml"
POBLACION = CONFIG / "contraste_poblacion_seccion_2025_rd1117.csv"
POLITICA = CONFIG / "politica_generacion_territorial_2025.yaml"
FUENTE = (
    "configuracion/catalogo_territorios_espana_2025.yaml + "
    "configuracion/contraste_poblacion_seccion_2025_rd1117.csv (INE 65034, suma de secciones 2025); Hamilton exacto"
)


def _sha256(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def leer_poblacion(ruta: Path = POBLACION) -> dict[str, int]:
    """Código de provincia -> suma de secciones 65034 de 2025 (las líneas `#` son cabecera)."""
    filas = [linea for linea in ruta.read_text(encoding="utf-8").splitlines() if not linea.startswith("#")]
    return {f["codigo"]: int(f["poblacion_65034_suma_secciones_2025"]) for f in csv.DictReader(filas)}


def construir(catalogo: Path = CATALOGO, poblacion: Path = POBLACION, politica: Path = POLITICA) -> dict:
    cat = yaml.safe_load(catalogo.read_text(encoding="utf-8"))
    modos = {
        tid: (entrada or {}).get("partition_mode")
        for tid, entrada in yaml.safe_load(politica.read_text(encoding="utf-8"))["territories"].items()
    }
    habitantes = leer_poblacion(poblacion)
    territorios, no_auditados = [], []
    for t in cat["territories"] + cat["pilot_territories"]:
        tid = t["territory_id"]
        if tid[:3] not in ("aut", "nac"):
            continue  # los gemelos congreso350_* no entran en los 71 territorios
        if modos.get(tid) != "province_hamilton":
            no_auditados.append({
                "territory_id": tid,
                "motivo": f"partition_mode {modos.get(tid)}: el reparto es por componentes físicos, no por provincias",
            })
            continue
        provincias = [str(cp) for cp in t["province_codes"]]
        k = int(t["k_districts"])
        reparto = hamilton({cp: habitantes[cp] for cp in provincias}, k)
        territorios.append({
            "territory_id": tid,
            "status": t["status"],
            "k_districts": k,
            "source": FUENTE,
            "provinces": {cp: {"population": habitantes[cp], "districts": reparto[cp]} for cp in sorted(provincias)},
        })
    return {
        "schema_version": "1.0.0",
        "method": "provincial_population_per_district_vs_territory_mean",
        "generated_by": f"motor/herramientas/generar_auditoria_reparto_k.py {VERSION}",
        "generated_from": {
            "catalogo": {"ruta": "configuracion/" + catalogo.name, "sha256": _sha256(catalogo)},
            "poblacion_65034": {"ruta": "configuracion/" + poblacion.name, "sha256": _sha256(poblacion)},
            "politica": {"ruta": "configuracion/" + politica.name, "sha256": _sha256(politica)},
        },
        "territories": territorios,
        "no_auditados": no_auditados,
    }


def comprobar(existente: dict, generado: dict | None = None) -> list[str]:
    """Diferencias entre un JSON de auditoría y lo generado desde las fuentes (lista vacía = coincide).

    Compara, por territorio presente en `existente`, K y, por provincia, población y distritos. `status` y `source` son
    procedencia (estado de la ejecución de la que se midió) y no se derivan de las fuentes.
    """
    generado = generado if generado is not None else construir()
    esperado = {t["territory_id"]: t for t in generado["territories"]}
    difs: list[str] = []
    for t in existente["territories"]:
        tid = t["territory_id"]
        ref = esperado.get(tid)
        if ref is None:
            difs.append(f"{tid}: no es un territorio auditable por provincia del catálogo")
            continue
        if int(t["k_districts"]) != ref["k_districts"]:
            difs.append(f"{tid}: K {t['k_districts']} != {ref['k_districts']}")
        if set(t["provinces"]) != set(ref["provinces"]):
            difs.append(f"{tid}: provincias {sorted(t['provinces'])} != {sorted(ref['provinces'])}")
            continue
        for cp, valores in sorted(t["provinces"].items()):
            for campo in ("population", "districts"):
                if int(valores[campo]) != ref["provinces"][cp][campo]:
                    difs.append(f"{tid}/{cp}: {campo} {valores[campo]} != {ref['provinces'][cp][campo]}")
    return difs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    grupo = ap.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--salida", type=Path, help="escribe el JSON generado")
    grupo.add_argument("--comprobar", type=Path, help="compara un JSON existente con lo generado")
    args = ap.parse_args(argv)
    generado = construir()
    if args.comprobar:
        difs = comprobar(json.loads(args.comprobar.read_text(encoding="utf-8")), generado)
        for d in difs:
            print(f"DIFERENCIA {d}")
        print(f"{args.comprobar}: {'coincide con lo generado' if not difs else f'{len(difs)} diferencias'}")
        return 1 if difs else 0
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    args.salida.write_text(json.dumps(generado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{args.salida}: {len(generado['territories'])} territorios, {len(generado['no_auditados'])} sin auditar por provincia")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
