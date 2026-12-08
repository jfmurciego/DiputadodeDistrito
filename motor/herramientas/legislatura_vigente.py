#!/usr/bin/env python3
"""Legislatura vigente: configuración y plan por ámbito (el lanzamiento es «Comprobar y lanzar» de P00 Campaña).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.8.1 · FECHA: 2026-12-01 · ESTADO: candidato
CAMBIOS: 1.8.1 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/herramientas/legislatura_vigente_v1.8.0_20261207.py
CAMBIOS 1.8.0: T-591a-3c: la 00 (`ejecucion-completa-proyecto.yml`) se retira y con ella `lanzar`, que solo ejecutaba el Gestor
  (retirado en T-591a-2): su sustituto es «Comprobar y lanzar» de P00 Campaña. Fuera `Territorio`, `run_campaign`, el
  relevo, `dispatch`, `registro_00` y la consulta de 00 en curso (`running_00`): `plan` ya no busca ejecuciones de la 00
  (no puede haber ninguna) y `--sin-api` se acepta sin efecto. `generar` y `plan`, idénticos.
ANTERIOR (1.7.1): archivo/legacy/herramientas/legislatura_vigente_v1.7.1_20261201.py
CAMBIOS 1.7.1: T-614: la 00 antigua pasa a llamarse «_P00 en retirada · 00 antigua»; TITLE_00 nuevo y los dos títulos anteriores siguen contando como en curso. El nombre nuevo contiene « · », así que `running_00` ya no parte el título: busca el prefijo. El resto, idéntico.
ANTERIOR (1.7.0): archivo/legacy/herramientas/legislatura_vigente_v1.7.0_20261201.py
CAMBIOS 1.7.0: T-591a-2: el Gestor (gestor-campanas.yml) se retira. Sin él no hay relevo `continuar`: al llegar al límite
  del job, `_relay` ya no lanza nada; anota los territorios sin terminar como «FALLO_SIN_RELEVO» (salida 1) para que el
  Operador los relance con la P00 nueva. Se retira `WF_GESTOR`. El resto, idéntico.
ANTERIOR (1.6.0): archivo/legacy/herramientas/legislatura_vigente_v1.6.0_20261130.py
CAMBIOS 1.6.0: T-594 (D-237), estado «datos oficiales pendientes»: `generar` copia del registro electoral `datos_oficiales: PENDIENTES`
  a la fila; `build_plan` da a esas filas el estado PENDIENTE_DATOS_OFICIALES y una única acción, `solo_mapas`, con publicar en «no»
  (ni `reutilizar`, ni `publicar`, ni incorporar resultados, aunque se pida publicar o forzar). `solo_mapas` lanza la 00 con
  `publication_mode=territorial_only`, `publish_result=false`, sin cadena electoral y «Ejecutar desde el principio»: la fuente
  territorial cambia de año (2025) y ni «Reutilizar» ni la fuente acreditada del catálogo (2023) sirven (D-236).
ANTERIOR (1.5.3): archivo/legacy/herramientas/legislatura_vigente_v1.5.3_20261130.py
CAMBIOS 1.5.3: T-586, un manifiesto de la 00 sin `election_date` cuenta siempre como de la elección por defecto (2023-07-23), no como de la fila: con
  una vigente en otra fecha (nacional 2026, autonómica con fecha propia) ya no da COMPLETO_SIN_PUBLICAR ni «publicar» (caso Huesca, run 43783149315).
ANTERIOR (1.5.2): archivo/legacy/herramientas/legislatura_vigente_v1.5.2_20261130.py
CAMBIOS 1.5.2: T-576, `territory_state` filtra los manifiestos de la 00 (COMPLETO_SIN_PUBLICAR/CADUCADO) por la elección (`election_date` del manifiesto = `fecha` de la fila);
  sin `election_date` (manifiestos anteriores) no se filtra. Un manifiesto 2023 ya no da «publicar» con la vigente 2026.
ANTERIOR (1.5.1): archivo/legacy/herramientas/legislatura_vigente_v1.5.1_20261130.py
CAMBIOS 1.5.1: T-572, `build_plan` pasa a `territory_state` la fecha vigente de cada territorio nacional (`fecha` de la fila), no la 2023-07-23 por
  defecto: con el registro en 2026 un M08 de 2023 ya no marca PUBLICADO. El M06 territorial de la elección por defecto (población 2023) cuenta también
  para la vigente (TERRITORIAL_CERTIFICADO → «reutilizar», que incorpora la electoral). Autonómicas y gemelos: igual que antes (M08 sin `election_date` = 2023).
ANTERIOR (1.5.0): archivo/legacy/herramientas/legislatura_vigente_v1.5.0_20261116.py
CAMBIOS 1.5.0: T-377 (D-138, D-139): se retira el ensemble del Gestor: sin WF_06 (`generar-alternativas-territoriales.yml`, a legacy sin sustituto), sin lanzar
  ni seguir la 06 (fases `cola_06`/`06`) y sin la columna «Ensemble» del plan; `build_plan` ya no acepta `ensemble`. Lo demás, idéntico.
ANTERIOR (1.4.0): archivo/legacy/herramientas/legislatura_vigente_v1.4.0_20261116.py
CAMBIOS 1.4.0: T-372 (D-134), WF_05 es p40-publicacion.yml («P40 Publicación»): el Gestor la lanza con `que_publicar=Territorios`, `territorios=<id>` y `simular=false` (P40 toma la última 00 válida del registro) y lista los runs del fichero nuevo.
CAMBIOS 1.3.0: T-234 (relevo formal, D-82): la 00 del Gestor se lanza con `motor=motor2` (Deslinde 1.0) de forma explícita
  (`motor_00`; con `--estrategia` GerryChain, la ruta retirada m05, como el modo matriz del Gestor).
CAMBIOS 1.2.3: T-215 (corte 5.0.0, paso 4), la 00 se llama «P00 Campaña»: TITLE_00 nuevo; los runs en curso con el
  título viejo («00 Ejecución Completa del Proyecto · …») siguen contando como en curso y `Campaign.poll` los sigue.
CAMBIOS 1.2.2: T-201, `territory_state(..., eleccion)`: el M08 publicado cuenta por (territorio, elección), por defecto 2023-07-23; un M08
  de otra elección no marca PUBLICADO ni pisa el run; tampoco su M06 marca TERRITORIAL_CERTIFICADO.
CAMBIOS 1.2.1: T-130, el Gestor da por resultado de la 00 el de la que lanzó él (la primera, p. ej. la de prueba), no el de la
  hija «Reutilizar» que encadena el bot (run 42637133308: seguía la 42651881625 en vez de la 42637193077). Una hija
  fallida solo cuenta si hay que publicar (el eslabón electoral es el que se publica).
CAMBIOS 1.2.0: T-105 (Gestor 2.0, D-22): `build_plan` admite inicio (reutilizar/aprovechar fuentes/desde el principio),
  publicar sí/no por fila y ensemble de 10 (06 `ensemble_10`) tras la publicación; una sola 06 del Gestor a la vez;
  el relevo `continuar` pasa las entradas 2.0 y marca con «@auto» los territorios ya iniciados (no se rehacen).
CAMBIOS 1.1.0: T-102, ámbito «congreso 350» (49 gemelos `congreso350_*`, K = escaños reales de 2023);
  «legislatura completa» y «nacional» no los incluyen salvo que se pidan por territory_id (relevo `continuar`).
  Los gemelos nunca publican (D-18): 00 con publish_result=false y sin 05; «COMPLETO_SIN_PUBLICAR» → `nada`.
CAMBIOS 1.3.1 (T-220): ids de territorio nuevos de la tabla maestra (aut01…nac52, D-61); el id viejo se lee vía ddd_core.territorio_ids.
ANTERIOR (1.8.0): archivo/legacy/herramientas/legislatura_vigente_v1.3.1_20261116.py
QUÉ HACE: T-86.
  - `generar` escribe `motor/configuracion/legislatura_vigente.yaml` desde los ficheros con fuente del repo
    (registro electoral, preparación de la legislatura y escaños oficiales del BOE), con su sha256; nada de memoria.
    `--comprobar` falla si el fichero versionado no coincide con lo generado.
  - `plan` lista, por ámbito, los territorios con su clave T-03, estado actual y acción: `nada` (M08 publicado),
    `publicar` (00 completa sin publicar), `reutilizar`, `desde_el_principio` o `esperar` (00 en curso).
  - `lanzar` se retiró en T-591a-3c (solo lo ejecutaba el Gestor, retirado en T-591a-2).
NO HACE: aprobar el entorno `produccion` (el clic es del propietario, una vez por campaña) ni reintentar fallos.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import clave_eleccion as ce  # noqa: E402
import resultados_ligeros as rl  # noqa: E402
import sys as _sys_t220  # noqa: E402
from pathlib import Path as _Path_t220  # noqa: E402
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)
if str(_Path_t220(__file__).resolve().parents[1]) not in _sys_t220.path:
    _sys_t220.path.insert(0, str(_Path_t220(__file__).resolve().parents[1]))
from ddd_core.territorio_ids import mismo_territorio, carpeta_de  # noqa: E402  (T-220: id viejo o nuevo)

CONFIG = Path("motor/configuracion/legislatura_vigente.yaml")
REGISTRY = Path("configuracion/registro_electoral.yaml")
PREPARATION = Path("configuracion/preparacion_legislatura_vigente.yaml")
SEATS_2023 = Path("configuracion/resultados_oficiales_congreso_2023.json")
VIEWER = Path("orchestracion/publicaciones_visor.json")

ARTIFACT_DAYS = 12  # margen bajo los 14 días de los artefactos M06/M08 de la 00
AMBITOS = ["legislatura completa", "nacional", "autonómicas", "comunidad", "provincias", "congreso 350"]
VARIANT = "congreso_350"
MODES = {
    "reutilizar": "Reutilizar progreso existente",
    "desde_el_principio": "Ejecutar desde el principio",
    "aprovechar_fuentes": "Generar desde fuente territorial acreditada",
}
INICIOS = ("auto", "aprovechar_fuentes", "desde_el_principio")
PENDIENTE = "PENDIENTE_DATOS_OFICIALES"  # T-594: elección registrada, datos oficiales pendientes


class GestorError(ValueError):
    pass


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# --------------------------------------------------------------------------- configuración

def build_config(root: Path = Path(".")) -> dict:
    """Legislatura vigente derivada solo de ficheros con fuente del repositorio."""
    units = ce.load_units(root)
    errors = ce.validate(units)
    if errors:
        raise GestorError("; ".join(errors))
    prep = {str(t["territory_id"]): t for t in (yaml.safe_load((raiz_motor(root) / PREPARATION).read_text(encoding="utf-8"))
                                                  or {}).get("territories") or []}
    seats = json.loads((raiz_motor(root) / SEATS_2023).read_text(encoding="utf-8"))
    registro = (yaml.safe_load((raiz_motor(root) / REGISTRY).read_text(encoding="utf-8")) or {}).get("territories") or {}
    territories = []
    for u in sorted(units, key=lambda u: (u["scope"] != "NAC", u["code"])):
        p = prep.get(u["territory_id"]) or {}
        source = str((p.get("electoral") or {}).get("source") or "").strip()
        if p and str(p.get("election_date")) != u["election_date"]:
            raise GestorError(f"Fecha distinta en registro y preparación: {u['territory_id']}")
        territories.append({
            "territory_id": u["territory_id"],
            "ambito": VARIANT if u.get("variant") == VARIANT else "nacional" if u["scope"] == "NAC" else "autonómica",
            "codigo": u["code"], "nombre": u["name"], "selector_00": u["dispatch_name"],
            "election_id": u["election_id"], "fecha": u["election_date"], "clave": u["key"],
            "fuente_resultados": source or "sin fuente",
        })
        if str((registro.get(u["territory_id"]) or {}).get("datos_oficiales") or "").upper() == "PENDIENTES":
            territories[-1]["datos_oficiales"] = "PENDIENTES"  # T-594
    nac_dates = sorted({t["fecha"] for t in territories if t["ambito"] == "nacional"})
    return {
        "schema": "ddd-legislatura-vigente/1.0",
        "generado_por": "herramientas/legislatura_vigente.py generar",
        "fuentes": {
            str(REGISTRY): _sha(raiz_motor(root) / REGISTRY),
            str(PREPARATION): _sha(raiz_motor(root) / PREPARATION),
            str(SEATS_2023): _sha(raiz_motor(root) / SEATS_2023),
        },
        "nacional": {
            "fechas": nac_dates, "claves": [f"ES-NAC-{d.replace('-', '')}" for d in nac_dates],
            "escanos_oficiales": {"boe": seats.get("boe"), "fichero": "configuracion/resultados_oficiales_congreso_2023.csv",
                                  "sha256": seats.get("sha256_csv")},
        },
        "totales": {"nacional": sum(t["ambito"] == "nacional" for t in territories),
                    "autonómica": sum(t["ambito"] == "autonómica" for t in territories),
                    VARIANT: sum(t["ambito"] == VARIANT for t in territories),
                    "total": len(territories)},
        "territorios": territories,
    }


def dump_config(cfg: dict) -> str:
    head = ("# PROYECTO: Diputado de Distrito\n# FICHERO: legislatura_vigente.yaml (GENERADO, no editar a mano)\n"
            "# QUÉ ES: elección vigente de cada territorio (Congreso por provincia y autonómicas) para el Gestor de\n"
            "#   Campañas (T-86). Se regenera con `python herramientas/legislatura_vigente.py generar`; la CI comprueba\n"
            "#   que coincide con las fuentes (sha256 en `fuentes`).\n")
    return head + yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False, width=200)


def load_config(root: Path = Path(".")) -> dict:
    return yaml.safe_load((raiz_motor(root) / "configuracion/legislatura_vigente.yaml").read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- selección y estado

def select(cfg: dict, ambito: str, tokens: list[str]) -> list[dict]:
    rows = cfg["territorios"]
    if ambito not in AMBITOS:
        raise GestorError(f"Ámbito desconocido: {ambito}")
    if ambito == "legislatura completa" and not tokens:
        rows = [r for r in rows if r["ambito"] != VARIANT]
    elif ambito == "nacional":
        rows = [r for r in rows if r["ambito"] == "nacional"]
    elif ambito == "congreso 350":
        rows = [r for r in rows if r["ambito"] == VARIANT]
    elif ambito in ("autonómicas", "comunidad"):
        rows = [r for r in rows if r["ambito"] == "autonómica"]
    elif ambito == "provincias":
        rows = [r for r in rows if r["ambito"] == "nacional"]
    if ambito in ("comunidad", "provincias") and not tokens:
        raise GestorError(f"El ámbito «{ambito}» necesita territorios")
    if ambito == "comunidad" and len(tokens) != 1:
        raise GestorError("El ámbito «comunidad» admite una sola comunidad")
    if not tokens:
        return rows
    units = {u["territory_id"]: u for u in ce.load_units()}

    def hit(r: dict, t: str) -> bool:
        if t == r["territory_id"]:
            return True
        if ambito == "congreso 350":
            # «Soria», «42» o «congreso350_soria»: la provincia del gemelo.
            n = ce.normalize(t)
            return n in {r["codigo"][1:], ce.normalize(r["nombre"]).removeprefix("CONGRESO-350-")} or \
                (n.isdigit() and n.zfill(2) == r["codigo"][1:])
        return ambito in ("comunidad", "provincias") and ce._matches_filter(units[r["territory_id"]], t)

    unknown = [t for t in tokens if not any(hit(r, t) for r in rows)]
    if unknown:
        raise GestorError(f"Fuera del ámbito «{ambito}»: {', '.join(unknown)}")
    return [r for r in rows if any(hit(r, t) for t in tokens)]


def territory_state(root: Path, tid: str, viewer: dict, today, eleccion: str = rl.ELECCION_POR_DEFECTO,
                    eleccion_00: str | None = None) -> dict:
    """Estado según el repo: M08 publicado, 00 completa sin publicar, producto territorial o nada.
    `eleccion_00` (T-576): elección que deben llevar los manifiestos de la 00 (`election_date`); por defecto, `eleccion`.
    T-586: un manifiesto sin `election_date` (anterior a T-576) es de la elección por defecto (2023-07-23), nunca de otra."""
    m08 = [p for p in viewer.get("products") or [] if mismo_territorio(str(p.get("territory_id") or ""), str(tid)) and p.get("kind") == "canonical_m08"
           and rl.eleccion_de(p) == eleccion]
    if m08:
        return {"estado": "PUBLICADO", "run_id": str(max(m08, key=lambda p: int(p.get("run_id") or 0)).get("run_id"))}
    manifests = []
    for f in (raiz_motor(root) / "territorios" / carpeta_de(raiz_motor(root), tid) / "evidencia" / "ejecuciones_completas").glob("*.json"):
        try:
            manifests.append(json.loads(f.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    manifests.sort(key=lambda m: int(m.get("workflow_run_id") or 0))
    e00 = eleccion_00 or eleccion
    complete = [m for m in manifests if m.get("status") == "SUCCESS" and m.get("electoral_status") == "COMPLETE"
                and str(m.get("election_date") or rl.ELECCION_POR_DEFECTO) == e00]  # T-576: una 00 de otra elección no está «completa» para esta
    if complete:
        last = complete[-1]
        try:
            age = (today - datetime.fromisoformat(str(last.get("generated_at"))[:10]).date()).days
        except ValueError:
            age = ARTIFACT_DAYS + 1
        # Con los artefactos de la 00 caducados, la 05 no puede promover el run: se rehace con «Reutilizar».
        return {"estado": "COMPLETO_SIN_PUBLICAR" if age <= ARTIFACT_DAYS else "COMPLETO_CADUCADO",
                "run_id": str(last["workflow_run_id"])}
    # T-572: el M06 es territorial (población 2023): el de la elección por defecto vale también para la vigente.
    m06 = any(mismo_territorio(str(p.get("territory_id") or ""), str(tid)) and p.get("kind") == "canonical_m06"
                and rl.eleccion_de(p) in (eleccion, rl.ELECCION_POR_DEFECTO) for p in viewer.get("products") or [])
    if m06 or any(str(m.get("territorial_status") or "").startswith("CERTIFIED") for m in manifests):
        return {"estado": "TERRITORIAL_CERTIFICADO", "run_id": ""}
    return {"estado": "SIN_PRODUCTO", "run_id": ""}


def build_plan(cfg: dict, ambito: str, tokens: list[str], forzar: bool, running: dict[str, str],
               root: Path = Path("."), today=None, inicio: str | dict = "auto", publicar: bool | None = None) -> dict:
    """`inicio`: uno de INICIOS, o un dict territory_id → inicio (relevo); `publicar=None` = por ámbito (D-18)."""
    viewer = json.loads((raiz_motor(root) / VIEWER).read_text(encoding="utf-8")) if (raiz_motor(root) / VIEWER).is_file() else {}
    rows = []
    for r in select(cfg, ambito, tokens):
        vigente = r["fecha"] if r["ambito"] == "nacional" else rl.ELECCION_POR_DEFECTO  # T-572
        st = territory_state(root, r["territory_id"], viewer, today or datetime.now(timezone.utc).date(), vigente,
                             eleccion_00=r["fecha"])
        modo = inicio.get(r["territory_id"], "auto") if isinstance(inicio, dict) else inicio
        if forzar:
            modo = "desde_el_principio"
        if modo not in INICIOS:
            raise GestorError(f"Inicio desconocido: {modo}")
        publica = (r["ambito"] != VARIANT) if publicar is None else bool(publicar)
        pendiente = r.get("datos_oficiales") == "PENDIENTES"
        if pendiente:  # T-594: solo los mapas, sin publicar; el estado del visor (2023) no cuenta para esta elección
            st, publica = {"estado": PENDIENTE, "run_id": ""}, False
        if r["selector_00"] in running:
            st = {"estado": "EN_CURSO", "run_id": running[r["selector_00"]]}
            accion = "esperar"
        elif pendiente:
            accion = "solo_mapas"
        elif modo != "auto":
            accion = modo
        else:
            accion = {"PUBLICADO": "nada",
                      "COMPLETO_SIN_PUBLICAR": "publicar" if publica else "nada",
                      "COMPLETO_CADUCADO": "reutilizar",
                      "TERRITORIAL_CERTIFICADO": "reutilizar", "SIN_PRODUCTO": "desde_el_principio"}[st["estado"]]
        rows.append({**{k: r[k] for k in ("territory_id", "nombre", "ambito", "selector_00", "clave", "fecha")},
                     "estado": st["estado"], "run_id": st["run_id"], "accion": accion, "publicar": publica})
    counts = {}
    for row in rows:
        counts[row["accion"]] = counts.get(row["accion"], 0) + 1
    return {"ambito": ambito, "forzar": forzar, "count": len(rows), "acciones": counts, "territorios": rows}


def plan_markdown(plan: dict) -> str:
    acc = ", ".join(f"{k} {v}" for k, v in sorted(plan["acciones"].items()))
    out = [f"### Gestor · plan · {plan['ambito']} · {plan['count']} territorios ({acc})", "",
           "| # | Clave | Territorio | Estado | Run | Acción | Publicar |", "|---|---|---|---|---|---|---|"]
    for i, r in enumerate(plan["territorios"], 1):
        pub = "sí" if r.get("publicar", r.get("ambito") != VARIANT) else "no"
        out.append(f"| {i} | {r['clave']} | {r['selector_00']} | {r['estado']} | {r['run_id']} | {r['accion']} | {pub} |")
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("accion", choices=["generar", "plan"])
    ap.add_argument("--comprobar", action="store_true")
    ap.add_argument("--ambito", default="legislatura completa")
    ap.add_argument("--territorios", default="")
    ap.add_argument("--forzar", default="false")
    ap.add_argument("--sin-api", action="store_true", help="sin efecto desde T-591a-3c (antes: no consultar 00 en curso)")
    ap.add_argument("--salida", type=Path, default=Path("plan.json"))
    ap.add_argument("--resumen", type=Path)
    a = ap.parse_args(argv)
    try:
        if a.accion == "generar":
            text = dump_config(build_config())
            if a.comprobar:
                if not CONFIG.is_file() or CONFIG.read_text(encoding="utf-8") != text:
                    print(f"::error::{CONFIG} no coincide con sus fuentes; regenérelo.", file=sys.stderr)
                    return 1
                print(f"{CONFIG} coincide con sus fuentes.")
                return 0
            CONFIG.write_text(text, encoding="utf-8")
            return 0
        if a.accion == "plan":
            tokens = [t.strip() for t in a.territorios.split(",") if t.strip()]
            running: dict[str, str] = {}  # T-591a-3c: sin la 00 no hay ejecuciones en curso que esperar
            plan = build_plan(load_config(), a.ambito, tokens, a.forzar.lower() == "true", running)
            a.salida.write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
            md = plan_markdown(plan)
            if a.resumen:
                a.resumen.write_text(md, encoding="utf-8")
            print(md)
            return 0
        raise GestorError("acción desconocida")
    except (GestorError, OSError, KeyError) as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
