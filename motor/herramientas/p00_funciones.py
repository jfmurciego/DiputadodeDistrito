"""Funciones de la 00 antigua que pasan a la cadena de P00 Campaña (p00-cadena.yml).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.0
FECHA: 2026-12-08
ESTADO: candidato
ANTERIOR: archivo/legacy/herramientas/p00_funciones_v1.0.0_20261201.py
CAMBIOS 1.1.0: T-744: con «Regenerar desde la fuente acreditada» (`catalog_source`) el plan marca `acreditar` y
  `pre_m04_accreditation_planned` en true. Solo cambia CUÁNDO se planifica la acreditación existente; no toca la
  acreditación, el motor ni las huellas. «Desde el principio» y «Reutilizar» planifican igual que en la 1.0.0.
MOTIVO 1.1.0: el plan se hace antes de P11 y lee main, donde la evidencia M03U seguía válida → `acreditar=false`; P11
  registra después una evaluación PENDING en la campaña y P20 caía siempre en CAP_PRE_M04_EVIDENCE (aut02, aut07, aut12).
MOTIVO: T-613 (D-245): antes de retirar la 00 (`ejecucion-completa-proyecto.yml`), lo que su job «Planificar» decidía
  y la cadena no hace pasa aquí, sin cambiar el «Plan del territorio» de la cadena:
  - alcance (`territorial_only` de la 00): «territorial» = solo P11 → P20; «completo» = P11 → P12 → P20 → P30, que es
    la `cadena_electoral` de la 00 dentro de un solo run (sin relanzar nada por la API);
  - replanificación (`replan_generation_for_incompatible_product`): con «Reutilizar», si el producto geométrico previo
    existe pero no es reutilizable, P20 genera desde la fuente acreditada en lugar de reutilizar el progreso;
  - FROM_START_CONTRACT_BLOCK: «Desde el principio» no puede omitir fases obligatorias ni consumir fuentes preparadas.
QUÉ HACE: `plan` lee el plan.json del «Plan del territorio» y escribe en la salida estándar las líneas `clave=valor`
  para `$GITHUB_OUTPUT`: alcance, electoral, replan, modo_p20 y acreditar (estos dos, iguales a los del plan salvo
  replanificación). Código 2 con FROM_START_CONTRACT_BLOCK o TERRITORIAL_REPLAN_BLOCK.
NO HACE: escribir nada fuera de la salida; la recuperación del producto electoral es de P70 (P72) y el par de la
  Legislatura, del job `par` de la cadena.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # se llama como script desde la cadena

ALCANCES = ("completo", "territorial")
MODO_P20 = {"reuse": "Reutilizar progreso existente", "catalog_source": "Ejecutar desde el principio",
            "from_start": "Ejecutar desde el principio"}


class BloqueoPlan(ValueError):
    """Bloqueo con código impreso (FROM_START_CONTRACT_BLOCK, TERRITORIAL_REPLAN_BLOCK)."""


def contrato_desde_el_principio(plan: dict, *, electoral: bool, reutilizar: bool) -> None:
    """La misma regla que la 00 (job «Planificar»): from_start ejecuta 01, la acreditación y 02, y además 03 y 04 si
    hay parte electoral que ejecutar; y no consume fuentes preparadas previas (en la cadena, `reutilizar` false)."""
    if plan.get("execution_mode") != "from_start":
        return
    requeridas = ["run_prepare_territorial", "pre_m04_accreditation_planned", "run_generate"]
    if electoral and (plan.get("electoral_activation") or {}).get("execution") == "EXECUTE":
        requeridas += ["run_prepare_electoral", "run_incorporate"]
    faltan = [k for k in requeridas if plan.get(k) is not True]
    if faltan:
        raise BloqueoPlan("FROM_START_CONTRACT_BLOCK: el plan intentó omitir fases obligatorias: " + ", ".join(faltan))
    if reutilizar:
        raise BloqueoPlan("FROM_START_CONTRACT_BLOCK: from_start no puede consumir fuentes preparadas previas")


def replanificar(plan: dict, territorial: dict | None, *, root_dir: Path) -> bool:
    """Con «Reutilizar» y un producto geométrico previo NO reutilizable, replanifica la generación como la 00
    (la fuente territorial elegida es la del recibo y debe coincidir con el catálogo). Sin recibo, sin producto previo
    o con producto compatible no cambia nada (la cadena ya reutiliza el progreso en P20)."""
    if plan.get("execution_mode") != "reuse" or not territorial:
        return False
    reuse = territorial.get("geometric_reuse") or {}
    if reuse.get("available") is not True:
        return False
    if plan.get("optimization_algorithm") == "Canónico" and reuse.get("compatible") is True:
        return False
    from herramientas.resolver_ejecucion_completa import replan_generation_for_incompatible_product
    t = territorial["territorial_source"]
    plan.setdefault("existing", {})["territorial_source"] = {
        **(plan["existing"].get("territorial_source") or {}),
        **{k: t.get(k) for k in ("run_id", "artifact_name", "artifact_sha256", "package_sha256", "source_commit",
                                  "source_declaration", "territorial_identity_sha256")},
        "decision": "VALIDADO",
    }
    try:
        replan_generation_for_incompatible_product(plan, root_dir=root_dir)
    except ValueError as exc:
        raise BloqueoPlan(str(exc)) from exc
    return True


def producto_previo(plan: dict) -> bool:
    """¿El plan conoce un producto territorial (M06) previo del que reutilizar?"""
    return bool(str(((plan.get("existing") or {}).get("territorial_product") or {}).get("run_id") or "").strip())


def recibo_territorial(plan: dict, *, root_dir: Path) -> dict | None:
    """Recibo territorial acreditado (resolve-territorial de la 00). Sin producto previo no hay nada que replanificar y
    un recibo ausente devuelve None (la cadena sigue como hoy). CON producto previo, un recibo ausente, ilegible o
    contradictorio es TERRITORIAL_REPLAN_BLOCK: sin él no se sabe si el producto es reutilizable (fallo cerrado)."""
    if plan.get("execution_mode") != "reuse":
        return None
    from herramientas.consumir_par_fuentes_legislatura import resolve_territorial_source
    try:
        return resolve_territorial_source(root_dir=root_dir, territory=str(plan["territory_name"]),
                                          edition=str(plan["edition"]))
    except (Exception, SystemExit) as exc:  # noqa: BLE001 — el catálogo avisa con SystemExit; solo se respalda sin producto previo
        if producto_previo(plan):
            raise BloqueoPlan("TERRITORIAL_REPLAN_BLOCK: recibo territorial no legible con producto previo "
                              f"{plan['existing']['territorial_product']['run_id']}: {type(exc).__name__}: {exc}") from exc
        print(f"Sin producto previo ni recibo territorial: no hay nada que replanificar ({exc})", file=sys.stderr)
        return None


def plan_funciones(plan: dict, *, alcance: str, reutilizar: bool, modo_p20: str, acreditar: bool, root_dir: Path,
                   territorial: dict | None = None) -> dict:
    if alcance not in ALCANCES:
        raise BloqueoPlan(f"ALCANCE_NO_VALIDO: {alcance!r} ({', '.join(ALCANCES)})")
    electoral = alcance == "completo"
    contrato_desde_el_principio(plan, electoral=electoral, reutilizar=reutilizar)
    replan = replanificar(plan, territorial, root_dir=root_dir)
    if replan:
        modo_p20 = MODO_P20["catalog_source"]
        acreditar = plan.get("pre_m04_accreditation_planned") is True
    if plan.get("execution_mode") == "catalog_source":  # T-744: Regenerar acredita siempre dentro de la campaña
        plan["pre_m04_accreditation_planned"] = True
        acreditar = True
    return {"alcance": alcance, "electoral": electoral, "replan": replan, "modo_p20": modo_p20, "acreditar": acreditar}


def _salida(d: dict) -> str:
    return "".join(f"{k}={str(v).lower() if isinstance(v, bool) else v}\n" for k, v in d.items())


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    p = sub.add_parser("plan", help="alcance, replanificación y contrato de «Desde el principio»")
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--alcance", default="completo")
    p.add_argument("--reutilizar", choices=["true", "false"], required=True)
    p.add_argument("--modo-p20", required=True)
    p.add_argument("--acreditar", choices=["true", "false"], required=True)
    p.add_argument("--root-dir", type=Path, default=Path("."))
    ns = ap.parse_args(argv)
    plan = json.loads(ns.plan.read_text(encoding="utf-8"))
    try:
        r = plan_funciones(plan, alcance=ns.alcance, reutilizar=ns.reutilizar == "true", modo_p20=ns.modo_p20,
                           acreditar=ns.acreditar == "true", root_dir=ns.root_dir,
                           territorial=recibo_territorial(plan, root_dir=ns.root_dir))
    except BloqueoPlan as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return 2
    sys.stdout.write(_salida(r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
