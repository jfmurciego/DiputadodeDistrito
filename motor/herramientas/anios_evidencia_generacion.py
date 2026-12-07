#!/usr/bin/env python3
"""Detecta que la evidencia que habilita la generación no es del año del producto que se va a generar.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.1
CAMBIOS: 1.0.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
NOMBRE DE VERSIÓN: Años de la evidencia de generación
FECHA: 2026-12-07
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: T-632 (b). La puerta de generación de P20 («Validar puerta efectiva antes de Formación inicial») acredita con
  la `preparation_evidence` y la evidencia pre-M04 del catálogo de `main`. En campaña, P11 y la puerta 01 validan el
  paquete de 2025, pero el catálogo de `main` sigue con la evidencia de 2023 hasta el cierre (nac43: run 43788811870,
  2023/2023, paquete 39e68085…). La puerta pasa con una evidencia de otro año.
QUÉ HACE: compara los años (población, seccionado) de la evidencia del catálogo con los de la declaración de fuentes
  efectiva del territorio (la del catálogo o `motor/territorios/<t>/config/fuentes_oficiales.yaml`). Si difieren, devuelve
  GENERATION_EVIDENCE_YEAR_MISMATCH con los dos pares. En el workflow sale como `::warning::` y no bloquea.
NO HACE: acreditar con la evidencia de 2025. Eso exige que la P20 de la cadena reciba la evidencia pre-M04 que produce
  el job de acreditación en el ensayo (hoy no se le pasa `generation_preflight_artifact_name`) y que el plan pida esa
  acreditación cuando los años no coinciden (T-632 b, acotado en documentacion/registro/2026-12-01_t632-p27-puerta-2025.md).
SALIDAS: 0 siempre en modo aviso (imprime JSON); con `--estricto`, 3 si hay desajuste (la puerta sale con 3). Cualquier
  otro fallo de la propia comprobación (YAML ilegible) solo avisa en la puerta.
PENDIENTE: tests/test_t632_p27_puerta_2025.py::EvidenciaDelAnioDelProducto (expectedFailure, datos sintéticos) rompe el
  día que la puerta pase a `--estricto`.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import yaml
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "motor") not in sys.path:
    sys.path.insert(0, str(ROOT / "motor"))



def _anios(d: dict[str, Any]) -> tuple[int | None, int | None]:
    def num(v: Any) -> int | None:
        return int(v) if v not in (None, "") else None
    return num(d.get("population_year")), num(d.get("section_year"))


def desajuste(root: Path, territory_id: str, edition: str) -> dict[str, Any] | None:
    catalog = yaml.safe_load((raiz_motor(root) / "configuracion/catalogo_preparacion.yaml").read_text(encoding="utf-8")) or {}
    # Igualdad exacta, como la puerta de P20 (`r.get("territory_id") == territory_id`): se mira la misma fila que acredita.
    rows = [r for r in catalog.get("territories") or [] if r.get("territory_id") == territory_id]
    if len(rows) != 1:
        return None
    state = ((rows[0].get("editions") or {}).get(str(edition)) or {})
    evidencia = _anios(state.get("preparation_evidence") or {})
    rel = state.get("territorial_source_declaration") or f"territorios/{territory_id}/config/fuentes_oficiales.yaml"
    path = raiz_motor(root) / rel
    if not path.is_file():
        return None
    territory = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("territory") or {}
    source_year = territory.get("source_year")
    declarados = _anios({
        "population_year": territory.get("population_year", source_year),
        "section_year": territory.get("section_year", source_year),
    })
    if None in evidencia or None in declarados or evidencia == declarados:
        return None
    return {
        "code": "GENERATION_EVIDENCE_YEAR_MISMATCH",
        "territory_id": territory_id,
        "edition": str(edition),
        "evidence_years": list(evidencia),
        "product_years": list(declarados),
        "evidence_run_id": (state.get("preparation_evidence") or {}).get("run_id"),
        "declaration": str(rel),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root-dir", default=".")
    ap.add_argument("--territory-id", required=True)
    ap.add_argument("--edition", required=True)
    ap.add_argument("--estricto", action="store_true")
    args = ap.parse_args(argv)
    found = desajuste(Path(args.root_dir), args.territory_id, args.edition)
    print(json.dumps(found or {"code": "OK"}, ensure_ascii=False))
    if found:
        print(f"::warning title=GENERATION_EVIDENCE_YEAR_MISMATCH::la puerta de generación acredita con evidencia "
              f"{found['evidence_years']} (run {found['evidence_run_id']}) y el producto es {found['product_years']}")
        return 3 if args.estricto else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
