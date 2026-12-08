#!/usr/bin/env python3
"""Alinea el contrato de generación del runner con el paquete de fuentes que P21 va a consumir.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.1
CAMBIOS: 1.0.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
NOMBRE DE VERSIÓN: Contrato M01 desde el paquete de fuentes
FECHA: 2026-12-07
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: T-629. Tarragona cayó cinco veces en P21 (run 46695828840, job 142861387643) con «Fuentes aprobadas no
  llegaron a rutas M01: motor/inputs/seccionado_2023.zip». D-236 pasó la declaración de las 52 provincias a 2025, pero
  `motor/territorios/nacNN/config/nacNN_2025.yaml` sigue en 2023. En una campaña, P11 rematerializa el contrato con el
  paquete de 2025 en el registro de ensayo, que solo llega a `main` en el cierre; P20 hace checkout de `main` y
  lee el contrato de 2023: rutas (`seccionado_2023.zip`), filtro `year_value: 2023` y `POP_2023`.
QUÉ HACE: en cada job de módulo de P20, con el paquete durable ya en `.ddd-source-package`:
  0. para (PAQUETE_OTRO_TERRITORIO / PAQUETE_OTRA_EDICION) solo si el manifiesto del paquete trae territorio o edición y no
     son los del contrato (un id legacy del mismo territorio vale; una clave ausente no para);
  1. lee los años del paquete (`resolved_source_contract.temporal`, o el manifiesto);
  2. si el contrato ya declara esos años (`meta.source_population_year`, `meta.source_section_year`), no toca nada;
  3. si no, lo rematerializa en el runner con `materializar_contrato_generacion.materialize` (lo mismo que hace P11
     al registrar) y comprueba que escribió el mismo `--params`;
  4. con `--comprobar-rutas` (M01), falla si alguna ruta de `io.input` no existe, con el mensaje de siempre.
NO HACE: commit ni push; el contrato de `main` lo actualiza el cierre de la campaña, como hasta ahora.
SALIDAS: 0 bien (imprime JSON); 1 rutas que faltan o paquete/contrato incoherentes.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
import sys as _sys_t754  # noqa: E402
from pathlib import Path as _Path_t754  # noqa: E402
if str(_Path_t754(__file__).resolve().parents[1]) not in _sys_t754.path:  # T-754: los paquetes viven en motor/
    _sys_t754.path.insert(0, str(_Path_t754(__file__).resolve().parents[1]))
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "motor") not in sys.path:
    sys.path.insert(0, str(ROOT / "motor"))

from herramientas.materializar_contrato_generacion import materialize, resolved_source_contract  # noqa: E402
from ddd_core.territorio_ids import mismo_territorio  # noqa: E402


def _yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def anios_paquete(package: Path) -> tuple[int, int]:
    resolved = resolved_source_contract(package) or {}
    temporal = resolved.get("temporal") or {}
    if temporal.get("population_year") and temporal.get("section_year"):
        return int(temporal["population_year"]), int(temporal["section_year"])
    manifest = json.loads((package / "manifest.json").read_text(encoding="utf-8"))
    return int(manifest["population_year"]), int(manifest["section_year"])


def anios_contrato(cfg: dict[str, Any]) -> tuple[int | None, int | None]:
    meta = cfg.get("meta") or {}
    pop, sec = meta.get("source_population_year"), meta.get("source_section_year")
    return (int(pop) if pop not in (None, "") else None, int(sec) if sec not in (None, "") else None)


def comprobar_identidad(package: Path, meta: dict[str, Any]) -> None:
    """El paquete ha de ser del territorio y la edición del contrato; si no, se para sin tocar el contrato."""
    manifest = json.loads((package / "manifest.json").read_text(encoding="utf-8"))
    tid, edition = str(meta.get("territory_id") or ""), str(meta.get("year") or "")
    ptid, pedition = str(manifest.get("territory_id") or ""), str(manifest.get("edition") or "")
    # Solo para con evidencia positiva: una clave ausente en uno de los dos no para (paquetes antiguos); un id legacy
    # del mismo territorio (congreso_guipuzcoa ~ nac20) tampoco.
    if ptid and tid and not mismo_territorio(ptid, tid):
        raise SystemExit(f"PAQUETE_OTRO_TERRITORIO: el paquete es de {ptid} y el contrato de {tid}")
    if pedition and edition and pedition != edition:
        raise SystemExit(f"PAQUETE_OTRA_EDICION: el paquete es de {pedition} y el contrato de {edition}")


def rutas_m01_faltantes(root: Path, params: Path) -> list[str]:
    io_in = ((_yaml(params).get("io") or {}).get("input") or {})
    paths = [(io_in.get("seccionado") or {}).get("path")]
    paths.extend((io_in.get("population_cip") or {}).get("paths") or [])
    return [p for p in paths if p and not (raiz_motor(root) / p).is_file()]


def alinear(root: Path, params: Path, package: Path) -> dict[str, Any]:
    params = (root / params) if not params.is_absolute() else params
    cfg = _yaml(params)
    meta = cfg.get("meta") or {}
    comprobar_identidad(package, meta)
    pedidos = anios_paquete(package)
    actuales = anios_contrato(cfg)
    if actuales == pedidos:
        return {"decision": "SIN_CAMBIOS", "anios": list(pedidos), "params": str(params.relative_to(root))}
    territory_id = str(meta.get("territory_id") or "")
    edition = str(meta.get("year") or "")
    if not territory_id or not edition:
        raise SystemExit(f"Contrato sin meta.territory_id o meta.year: {params}")
    result = materialize(root, territory_id, edition, package,
                         population_year=str(pedidos[0]), section_year=str(pedidos[1]))
    if (raiz_motor(root) / result["contract_path"]).resolve() != params.resolve():
        raise SystemExit(f"La rematerialización escribió {result['contract_path']}, no {params}")
    return {"decision": "REMATERIALIZADO", "desde": list(actuales), "anios": list(pedidos),
            "params": result["contract_path"], "contract_sha256": result.get("contract_sha256")}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root-dir", default=".")
    ap.add_argument("--params", required=True)
    ap.add_argument("--package", required=True)
    ap.add_argument("--comprobar-rutas", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.root_dir).resolve()
    report = alinear(root, Path(args.params), Path(args.package).resolve())
    print(json.dumps(report, ensure_ascii=False))
    if args.comprobar_rutas:
        missing = rutas_m01_faltantes(root, root / args.params)
        if missing:
            raise SystemExit("Fuentes aprobadas no llegaron a rutas M01: " + ", ".join(missing))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
