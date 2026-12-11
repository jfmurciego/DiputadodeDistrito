#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: Módulo 04 — entrada condicional de la formación global de Deslinde 1.4
VERSIÓN: 1.4.1
NOMBRE DE VERSIÓN: Formación global condicional · entradas con código · componentes · escalera D-268 con certificado
FECHA: 2026-12-11
ESTADO: candidato (T-687)
CAMBIOS: 1.4.1 (T-784) — validar_entradas respeta la acreditación de municipio no conexo (`validation.topology_accreditation`, T-405): un municipio
  cuyos componentes del grafo coinciden EXACTAMENTE con los declarados no para con ENTRADA_MUNICIPIO_NO_CONEXO (Alicante 2011-11: [248, 1]); la
  acreditación sigue validándose después por el motor (binding y evidencia). Sin acreditación o con otros componentes, como 1.4.0.
  1.4.0 (T-687) — si la escalera llega a un plan válido usando solo los peldaños ②, ③ o ④, ese plan ES la
  salida de M04 y el certificado se escribe junto a ella (`*_m04_certificado_escalera.json`, ddd_core.escalera_d268,
  ligado al plan sección → distrito); M05, M06 y el validador aceptan esas relajaciones con él, y solo en sus
  municipios. Con el peldaño ① (o un plan que no cumple) M04 para como en 1.3.0. Cada ejecución borra antes un
  certificado anterior. Sin escalera, como 1.3.0.
  1.3.0 (T-666b, PR-3) — la formación global sube la escalera D-268 (Deslinde 1.7) cuando da un certificado.
  Si llega a un plan con algún peldaño, ese plan NO es la salida de M04 (M05, M06 y el validador aún no conocen las
  relajaciones): se guarda aparte (`*_m04_plan_escalera.geojson.zip` y su informe) y M04 para con
  FORMACION_GLOBAL_CERTIFICADO, el certificado y los peldaños usados (clase, unidad, certificado previo). Sin
  peldaños, como 1.2.0.
  1.2.0 (T-666b, PR-2) — las islas ya entran (Deslinde 1.6): el informe de la formación global lleva
  `componentes` (deslinde.componentes): componentes físicos (grafo terrestre + enlaces declarados, aunque la
  provincia no esté partida), cada uno con su clase y certificado («isla menor que un distrito», «entre suelo y
  techo», «indivisible mayor que el techo»), reparto exacto de K entre ellos y qué exenciones declaradas quedan
  probadas. Lo declarado (province_districts) que no suma K o no cabe en los componentes de su partición para con
  COMPONENTES_DECLARADO_SUMA_K o COMPONENTES_DECLARADO_FUERA. FORMACION_GLOBAL_NO_APLICA ya no sale por las islas.
  1.1.0 (T-666b) — validar_entradas: antes de la formación rápida, la geometría M01 y el grafo M03 se validan con
  deslinde.entradas (ENTRADA_POBLACION_FALTA, ENTRADA_SIN_GEOMETRIA, ENTRADA_MUNICIPIO_NO_CONEXO); un defecto para con
  su código. _cargar ya no da población 0 a un nodo sin `pop` (lo para la validación). Lo que hoy pasa no cambia.
  Una entrada M01 (tabla geográfica) sin columna de geometría para con ENTRADA_SIN_GEOMETRIA; solo la composición
  certificada (tabla sin tipo geográfico ni columna de geometría) pasa sin comprobar la geometría, con aviso (T-666d).
  1.0.0 — fichero nuevo.
MOTIVO: 1.1.0 — T-666b (D-266 punto 1): cada defecto de entrada con su código, nunca un relleno silencioso.
  1.0.0 — T-666 (D-265, D-267): cuando la formación por etapas se atasca, decide a la vez el reparto de los municipios
  partidos y la agrupación de sus vecinos con el modelo exacto de Deslinde (paquetes/deslinde/src/deslinde/formacion.py)
  o se para con un certificado de infactibilidad, en vez de pedir una excepción por territorio.
ANTERIOR: archivo/legacy/ddd_core/m04_formacion_global_v1.4.0_20261203.py
QUÉ HACE (decidir): lo que hoy pasa no cambia, por construcción.
  1. La formación rápida termina y su salida cumple el núcleo de reglas de Deslinde → nada cambia.
  2. Termina pero su salida no cumple: se sondea la optimización canónica (modulos/05 sobre una copia temporal, sin
     tocar las salidas del run). Si la sonda llega a un mapa que cumple → nada cambia (Álava, Murcia).
  3. Si la formación rápida se para, o la sonda tampoco cumple → formación global. Con plan, escribe la salida de la
     formación con el formato de hoy (district_id, ddd_unit_id <prov>:<mun>:M|U<i>|R, ddd_closed_urban) y el informe
     con `formation.method = "deslinde_global"`. Con certificado, lo escribe junto al informe
     (`*_m04_certificado_infactibilidad.json`) y para con FORMACION_GLOBAL_CERTIFICADO y su lectura en una línea. Sin
     solución en el presupuesto (FORMACION_GLOBAL_SIN_SOLUCION, no es un certificado) o si no aplica (islas con
     exenciones por partición: FORMACION_GLOBAL_NO_APLICA): si la rápida terminó, se conserva como hoy; si se paró,
     para con su causa. Si la salida no es evaluable con el núcleo, se conserva la rápida.
  El contrato puede pedirla siempre con `modulos.modulo_04_generar_semillas.formation: global` (ninguno la pide).
"""
from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
_DESLINDE = ROOT / "paquetes" / "deslinde" / "src"
if str(_DESLINDE) not in sys.path:
    sys.path.insert(0, str(_DESLINDE))

from ddd_core.config import load_params_yaml, module_cfg, require  # noqa: E402

VERSION = "1.4.0"
PELDANOS_ACEPTADOS = frozenset({2, 3, 4})  # T-687: los que M05, M06 y el validador aceptan con certificado
CODIGO_CERTIFICADO = "FORMACION_GLOBAL_CERTIFICADO"
CODIGO_SIN_SOLUCION = "FORMACION_GLOBAL_SIN_SOLUCION"
CODIGO_NO_APLICA = "FORMACION_GLOBAL_NO_APLICA"
TOPE_SONDA = 1800  # segundos de reloj para la sonda de la optimización; agotarlo = sonda fallida (como hoy).
# Depende de la máquina: en un runner lento puede conservarse la rápida donde en otro entraría la global; nunca da
# un certificado ni otro plan distinto del que da la global sin tope.
# Paradas de la formación rápida que son ATASCO de la búsqueda (la global puede decidir). Las de datos o contrato
# (columnas, vínculos administrativos, particiones, municipio no conexo en el grafo…) salen como hoy.
ATASCO = ("crecimiento conexo", "SEQUENTIAL_PARTITION_SEARCH_EXHAUSTED", "INSUFFICIENT_ATOMIC_UNITS",
          "INVALID_PARTITION_CARDINALITY", "sin cardinalidad factible", "no admiten need=", "> unidades abiertas=",
          "no quedan distritos abiertos", "núcleos cerrados=", "fuera de suelo/techo",
          "conjunto a particionar no conexo", "desconectado antes de exportar")


def es_atasco(mensaje: str | None) -> bool:
    return bool(mensaje) and any(p in str(mensaje) for p in ATASCO)


def _paso4(cfg):
    return module_cfg(cfg, "modulo_04_generar_semillas", "step4_seed_districts")


def _cargador(load_geo=None):
    if load_geo is not None:
        return load_geo
    from ddd_core.m04_seed_engine_v7411 import load_geo as lg  # noqa: PLC0415
    return lg


def _cargar(cfg, load_geo=None):
    """Secciones, aristas y nombres desde la geometría M01 y el grafo M03 que lee la formación."""
    from deslinde.formacion import Seccion  # noqa: PLC0415

    load_geo = _cargador(load_geo)

    s4 = _paso4(cfg)
    grafo = json.loads(Path(require(s4.get("in_graph_json"), "Falta M04 grafo")).read_text(encoding="utf-8"))
    g = load_geo(require(s4.get("in_geojson"), "Falta M04 geojson"))
    idf = require(s4.get("id_field"), "Falta id")
    provf, munf, nomf = s4.get("province_field", "CPRO"), s4.get("municipality_field", "CUMUN"), s4.get(
        "municipality_name_field", "NMUN")
    pop = {str(n["id"]): int(n["pop"]) for n in grafo["nodes"]}  # validada antes (validar_entradas)
    secs, nombres = [], {}
    for r in g.drop(columns=[c for c in ("geometry",) if c in g.columns]).to_dict("records"):
        sid = str(r[idf])
        if sid not in pop:
            continue
        mun = str(r[munf])
        secs.append(Seccion(sid, pop[sid], str(r[provf]).zfill(2), mun))
        if nomf in r and r[nomf] is not None:
            nombres.setdefault(mun, str(r[nomf]))
    aristas = [(str(e["u"]), str(e["v"]), e.get("shared_border_m")) for e in grafo["edges"]
               if str(e["u"]) in pop and str(e["v"]) in pop]
    return g, idf, secs, aristas, nombres


def _seccion(i, m, ok):
    from deslinde import entradas as E  # noqa: PLC0415
    return E.SeccionEntrada(i, m, ok)


def _municipios_acreditados(cfg, secs, aristas):
    """1.4.1 (T-784): un municipio acreditado como no conexo (`validation.topology_accreditation.administrative_components`) cuyos
    componentes del grafo coinciden exactamente con los declarados se valida por componente (cada uno, un «municipio»): no para con
    ENTRADA_MUNICIPIO_NO_CONEXO. Cualquier otra diferencia deja el municipio como está. El motor valida después el binding y la evidencia."""
    decl = ((cfg.get("validation") or {}).get("topology_accreditation") or {}).get("administrative_components") or []
    esperado = {}
    for d in decl:
        alcance = str(d.get("admin_scope", ""))
        if alcance.startswith("municipality:"):
            esperado[alcance.split(":", 1)[1]] = {frozenset(str(x) for x in c) for c in d.get("components") or []}
    if not esperado:
        return secs
    adj = defaultdict(set)
    for u, v in aristas:
        adj[u].add(v)
        adj[v].add(u)
    out = []
    por_mun = defaultdict(set)
    for s in secs:
        por_mun[s.municipio].add(s.id)
    renombre = {}
    for mun, ids in por_mun.items():
        if mun not in esperado:
            continue
        comps, vistos = [], set()
        for ini in sorted(ids):
            if ini in vistos:
                continue
            comp, pila = set(), [ini]
            while pila:
                x = pila.pop()
                if x in comp:
                    continue
                comp.add(x)
                pila.extend(y for y in adj[x] if y in ids and y not in comp)
            vistos |= comp
            comps.append(frozenset(comp))
        if len(comps) > 1 and set(comps) == esperado[mun]:
            for k, c in enumerate(sorted(comps, key=lambda c: min(c))):
                for i in c:
                    renombre[i] = f"{mun}#{k}"
    for s in secs:
        out.append(_seccion(s.id, renombre[s.id], s.geometria) if s.id in renombre else s)
    return out


def validar_entradas(cfg, load_geo=None) -> dict:
    """1.1.0 (T-666b): valida lo que recibe la formación (geometría M01 y grafo M03, con los enlaces declarados) con
    los códigos de Deslinde (deslinde.entradas) ANTES de la formación rápida. Un defecto para con su código; nunca se
    rellena. En las provincias que hoy pasan no hay ningún defecto: no cambia nada."""
    from deslinde import entradas as E  # noqa: PLC0415

    load_geo = _cargador(load_geo)
    s4 = _paso4(cfg)
    grafo = json.loads(Path(require(s4.get("in_graph_json"), "Falta M04 grafo")).read_text(encoding="utf-8"))
    g = load_geo(require(s4.get("in_geojson"), "Falta M04 geojson"))
    idf = require(s4.get("id_field"), "Falta id")
    munf = s4.get("municipality_field", "CUMUN")
    if munf not in g.columns:
        raise SystemExit(f"M04 {E.MUNICIPIO_NO_CONEXO}: la geometría no trae el campo de municipio {munf!r}")
    try:
        import geopandas as gpd  # noqa: PLC0415
        geografica = isinstance(g, gpd.GeoDataFrame)
    except ImportError:
        geografica = False
    if not geografica and "geometry" not in g.columns:
        # Ruta de la composición certificada (M06 certificada, sin geometría por diseño: una tabla sin tipo geográfico
        # ni columna de geometría). Se comprueban ids, población y municipios; la geometría no se puede comprobar y
        # no se rellena. La ruta normal (GeoJSON de M01) siempre llega como tabla geográfica: allí falta = para.
        llena = [True] * len(g)
        print("[Módulo 4] entrada sin geometría (composición certificada): no se comprueba ENTRADA_SIN_GEOMETRIA; "
              "ids, población y municipios sí")
    else:
        try:
            geom = g.geometry
        except AttributeError as exc:
            raise SystemExit(f"M04 {E.SIN_GEOMETRIA}: la entrada M01 no trae columna de geometría") from exc
        llena = ~(geom.isna() | geom.is_empty)
    secs = [E.SeccionEntrada(str(i), str(m), bool(ok)) for i, m, ok in zip(g[idf], g[munf], llena)]
    nodos = {str(n["id"]): n.get("pop") for n in grafo["nodes"]}
    aristas = [(str(e["u"]), str(e["v"])) for e in grafo["edges"]]
    secs = _municipios_acreditados(cfg, secs, aristas)
    try:
        informe = E.validar(secs, nodos, aristas)
    except E.ErrorEntrada as exc:
        raise SystemExit(f"M04 {exc}") from exc
    print(f"[Módulo 4] entradas válidas (Deslinde entradas {E.VERSION}): secciones={informe['secciones']} "
          f"municipios={informe['municipios']}")
    return informe


def violaciones_salida(cfg, ruta_geo, load_geo=None) -> list[str]:
    """Violaciones del núcleo de Deslinde (población, contigüidad, provincia, cuotas, disciplina municipal) de una
    salida de formación u optimización. Sin núcleos cerrados (los define la propia formación)."""
    from deslinde.reglas import Criterio, Problema, Reglas, Unidad, evaluar  # noqa: PLC0415

    load_geo = _cargador(load_geo)
    _, idf, secs, aristas, _ = _cargar(cfg, load_geo)
    g = load_geo(ruta_geo)
    asig = dict(zip(g[idf].astype(str), g["district_id"].astype(str)))
    # partición (isla) de cada sección: la necesitan las exenciones por partición (suelo y techo insulares)
    part = {}
    if "DDD_PARTITION" in g.columns:
        part = {str(k): (None if v is None or str(v).strip() in ("", "nan", "None") else str(v))
                for k, v in zip(g[idf].astype(str), g["DDD_PARTITION"])}
    us = tuple(Unidad(id=s.id, poblacion=s.poblacion, municipio=s.municipio, provincia=s.provincia,
                      particion=part.get(s.id)) for s in secs)
    pr = Problema(us, tuple((a, b) for a, b, _ in aristas))
    inf = evaluar(pr, Reglas.desde_contrato(cfg, Criterio()), asig)
    return [f"{v.regla}:{v.ambito} {v.detalle}".strip() for v in inf.violaciones]


def sondear_optimizacion(params_path: str, cfg, load_geo=None) -> list[str] | None:
    """Ejecuta la optimización canónica sobre una copia temporal y devuelve las violaciones de su salida. None si la
    sonda falla o agota su tope: entonces no se activa la global (se conserva el comportamiento de hoy)."""
    with tempfile.TemporaryDirectory(prefix="ddd_m04_sonda_") as td:
        td = Path(td)
        cfg2 = copy.deepcopy(load_params_yaml(params_path))
        s52 = module_cfg(cfg2, "modulo_05_optimizar_distritos", "step5_optimize_swaps")
        s52.update(out_geojson=str(td / "sonda_m05.geojson.zip"), out_report=str(td / "sonda_m05_informe.json"))
        cfg2.setdefault("modulos", {})["modulo_05_optimizar_distritos"] = s52
        tp = td / "params.yaml"
        tp.write_text(yaml.safe_dump(cfg2, sort_keys=False, allow_unicode=True), encoding="utf-8")
        env = dict(os.environ, PYTHONHASHSEED=os.environ.get("PYTHONHASHSEED", "0"))
        try:
            rc = subprocess.run([sys.executable, str(ROOT / "modulos" / "05_optimizar_distritos.py"), "--params",
                                 str(tp)], cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=TOPE_SONDA)
        except subprocess.TimeoutExpired:
            print(f"[Módulo 4] sonda de la optimización sin respuesta en {TOPE_SONDA} s")
            return None
        salida = td / "sonda_m05.geojson.zip"
        if rc.returncode != 0 or not salida.exists():
            print(f"[Módulo 4] sonda de la optimización fallida (rc={rc.returncode})")
            return None
        return violaciones_salida(cfg, salida)


def _escribir(cfg, g, idf, res, secs, informe_rapida: dict, out: str | None = None,
              report_path: str | None = None) -> dict:
    """Salida de formación con el formato de hoy y su informe (por defecto, las rutas de M04 del contrato)."""
    from ddd_core.m04_seed_engine_v7411 import write_geo  # noqa: PLC0415
    from ddd_core.m04_partition_contract import validate_and_annotate_partition  # noqa: PLC0415

    s4 = _paso4(cfg)
    out = out or require(s4.get("out_geojson"), "Falta salida M04")
    provf = s4.get("province_field", "CPRO")
    pop = {s.id: s.poblacion for s in secs}
    g = g.copy()
    g[idf] = g[idf].astype(str)
    g[provf] = g[provf].astype(str).str.zfill(2)
    g["district_id"] = g[idf].map(res.plan).astype("int64")
    g["ddd_unit_id"] = g[idf].map(res.unidad)
    g["ddd_closed_urban"] = g[idf].map(res.cerrada).fillna(False).astype(bool)
    g["district_pop_section"] = g[idf].map(pop).fillna(0).astype("int64")
    adj = defaultdict(set)
    grafo = json.loads(Path(require(s4.get("in_graph_json"), "Falta M04 grafo")).read_text(encoding="utf-8"))
    for e in grafo["edges"]:
        adj[str(e["u"])].add(str(e["v"]))
        adj[str(e["v"])].add(str(e["u"]))
    val = cfg.get("validation", {}) or {}
    quota = {str(k).zfill(2): int(v) for k, v in (val.get("province_districts") or {}).items()}
    rq = res.informe["reglas"]
    from fractions import Fraction  # noqa: PLC0415
    floor, cap, target = float(Fraction(rq["suelo"])), float(Fraction(rq["techo"])), float(Fraction(rq["objetivo"]))
    diag = validate_and_annotate_partition(g, id_field=idf, district_field="district_id", province_field=provf,
                                           expected_k=sum(quota.values()), province_quota=quota, adjacency=adj,
                                           floor=floor, cap=cap,
                                           floor_exempt_partitions={str(x) for x in (val.get(
                                               "population_floor_exempt_partitions") or [])})
    write_geo(g, out)
    pops = g.groupby("district_id")["district_pop_section"].sum()
    hard = diag["hard_population_violations"]
    from deslinde.formacion import VERSION as VF  # noqa: PLC0415
    rep = {"module": "04", "version": f"deslinde-formacion-{VF}", "K": int(sum(quota.values())),
           "total_pop": int(sum(pop.values())), "target": target, "floor": floor, "cap": cap,
           "municipality_atomicity_limit_ratio": float(s4.get("municipality_atomicity_limit_ratio",
                                                              val.get("population_cap_ratio"))),
           "municipality_atomicity_limit": float(Fraction(rq["limite_atomico"])),
           "min_pop": int(pops.min()), "max_pop": int(pops.max()),
           "hard_population_violations": hard, "districts_below_floor": diag["districts_below_floor"],
           "districts_above_ceiling": diag["districts_above_ceiling"],
           "population_districts": diag["population_districts"], "province_counts": diag["province_counts"],
           "assigned_missing": 0, "population_baseline_status": "PASS" if hard == 0 else "PASS_WITH_EXCEPTIONS",
           "formation": {"method": "deslinde_global", "entry": informe_rapida, "deslinde": res.informe}}
    report_path = s4.get("out_report", "") if report_path is None else report_path
    if report_path:
        Path(report_path).write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    return rep


def informe_componentes(secs, aristas, reglas, cfg) -> dict:
    """1.2.0: componentes FÍSICOS (grafo terrestre + enlaces declarados) de cada provincia o partición, cada uno con
    su clase y su certificado; reparto exacto de K entre ellos; lo declarado (province_districts) comprobado por
    partición: si no suma K o el K de una partición no se alcanza con los distritos permitidos de sus componentes (con
    las exenciones declaradas), falla cerrado con RepartoDeclaradoError. Qué exenciones por partición declaradas
    quedan probadas."""
    from deslinde import componentes as C  # noqa: PLC0415

    fis = C.componentes_fisicos([(s.id, s.poblacion, s.provincia, s.municipio) for s in secs], aristas)
    k = sum(c for _, c in reglas.cuotas)
    rg = (reglas.objetivo, reglas.suelo, reglas.techo, reglas.limite_atomico)
    comprobado = C.comprobar_declarado(fis, dict(reglas.cuotas), k, *rg,
                                       exentas_suelo=reglas.exentas_suelo_particion,
                                       exentas_techo=reglas.exentas_techo_particion,
                                       municipios_exentos_suelo=reglas.exentos_suelo)
    comps = [c for _, cs in sorted(fis.items()) for c in cs]
    exs, ext = set(reglas.exentas_suelo_particion), set(reglas.exentas_techo_particion)
    mex = {str(m)[:5] for m in reglas.exentos_suelo}
    permitidos = {c.id: C.permitidos_declarados(  # con las exenciones declaradas: lo declarado válido puede coincidir
        c, *rg, tope=k, exento_techo=p in ext,
        exento_suelo=p in exs or any(str(m)[:5] in mex for m, _ in c.municipios)) for p, cs in fis.items() for c in cs}
    inf = C.repartir(comps, k, *rg, permitidos=permitidos)
    particion = {c.id: p for p, cs in fis.items() for c in cs}
    agregado = defaultdict(int)
    for cid, kc in (inf.get("reparto") or {}).items():
        agregado[particion[cid]] += kc
    inf["declarado"] = {"reparto": dict(reglas.cuotas), "comprobado": comprobado["particiones"],
                        "coincide_con_exacto": bool(inf.get("reparto")) and dict(agregado) == dict(reglas.cuotas)}
    inf["no_conexas"] = {p: [c.poblacion for c in cs] for p, cs in sorted(fis.items()) if len(cs) > 1}
    if inf.get("reparto"):
        # por tipo: una exención de suelo solo la prueba un certificado de suelo, y una de techo uno de techo; la de
        # una partición, si la necesita alguno de sus componentes
        probadas = ({(particion[c], "suelo") for c in inf["exentos_suelo"]}
                    | {(particion[c], "techo") for c in inf["exentos_techo"]})
        declaradas = ({(p, "suelo") for p in reglas.exentas_suelo_particion}
                      | {(p, "techo") for p in reglas.exentas_techo_particion})
        fmt = lambda xs: [f"{p}:{t}" for p, t in sorted(xs)]  # noqa: E731
        inf["exenciones_por_particion"] = {"declaradas": fmt(declaradas), "con_certificado": fmt(declaradas & probadas),
                                           "sin_certificado": fmt(declaradas - probadas),
                                           "necesarias_no_declaradas": fmt(probadas - declaradas)}
    return inf


def particionador(reglas):
    """Reparto del resto de un municipio partido con el particionador de la formación de hoy (crecimiento +
    reequilibrio de m04_seed_engine_v7410); CP-SAT de Deslinde si falla y el resto es pequeño (≤ 400 secciones)."""
    from deslinde import formacion as F  # noqa: PLC0415
    from ddd_core import m04_seed_engine_v7410 as base  # noqa: PLC0415

    def particionar(nodos, j, adj, pesos, suelo, techo, exento):
        sub = {n: {v for v in adj[n] if v in nodos} for n in nodos}
        partes = None
        try:
            partes = base.hybrid_partition(set(nodos), j, sub, pesos, label="formacion_global")
            partes, _, _ = base.rebalance(partes, sub, pesos, float(reglas.objetivo), 0.0 if exento else float(suelo),
                                          float(techo), float(techo - reglas.objetivo), 30000)
        except SystemExit:
            partes = None
        if partes and all((exento or sum(pesos[n] for n in p) >= suelo) and sum(pesos[n] for n in p) <= techo
                          and F._conexo(p, sub) for p in partes):
            return [set(p) for p in partes]
        return F._particionar_cpsat(nodos, j, adj, pesos, suelo, techo, exento) if len(nodos) <= 400 else None

    return particionar


def formar_global(params_path: str, entrada: dict, rapida_ok: bool = False) -> str:
    """Ejecuta la formación global: escribe la salida («global») o para con el certificado (SystemExit). Si no aplica
    o agota el presupuesto y la formación rápida terminó, conserva la rápida como hoy («rapida_sin_global»)."""
    from deslinde import formacion as F  # noqa: PLC0415

    cfg = load_params_yaml(params_path)
    s4 = _paso4(cfg)
    try:
        g, idf, secs, aristas, nombres = _cargar(cfg)
        reglas = F.reglas_desde_contrato(cfg, sum(s.poblacion for s in secs), s4.get(
            "municipality_atomicity_limit_ratio", (cfg.get("validation") or {}).get("population_cap_ratio")))
    except (F.FormacionError, ValueError, KeyError) as exc:  # no aplica o datos incompletos: como hoy
        import traceback  # noqa: PLC0415
        traceback.print_exc()  # traza completa en el log antes del NO_APLICA (un defecto propio no queda oculto)
        if rapida_ok:
            print(f"[Módulo 4] {CODIGO_NO_APLICA}: {exc}; se conserva la formación rápida")
            return "rapida_sin_global"
        raise SystemExit(str(entrada.get("causa") or f"M04 {CODIGO_NO_APLICA}: {exc}")) from exc

    particionar = particionador(reglas)
    territorio = str((cfg.get("meta") or {}).get("territory_id") or "")
    from deslinde.componentes import RepartoDeclaradoError  # noqa: PLC0415
    try:
        componentes = informe_componentes(secs, aristas, reglas, cfg)
    except RepartoDeclaradoError as exc:  # lo declarado no cabe: falla cerrado con su código, nunca se rellena
        raise SystemExit(f"M04 {exc.codigo}: {exc.lectura}") from exc
    exp = componentes.get("exenciones_por_particion") or {}
    print(f"[Módulo 4] componentes (Deslinde componentes): reparto exacto={componentes.get('reparto')} "
          f"coincide con el declarado={(componentes.get('declarado') or {}).get('coincide_con_exacto')} "
          f"exenciones sin certificado={exp.get('sin_certificado')}", flush=True)
    res = F.formar(secs, aristas, reglas, nombres=nombres, particionar=particionar, territorio=territorio,
                   log=lambda x: print(x, flush=True), escalera=True)
    res.informe["componentes"] = componentes
    report_path = s4.get("out_report", "")
    escalera = res.informe.get("escalera") or []
    if res.estado == "PLAN" and escalera:
        return _plan_con_escalera(cfg, s4, g, idf, res, secs, aristas, entrada, componentes, escalera)
    if res.estado == "CERTIFICADO":
        if report_path:
            dest = Path(str(report_path).replace("_m04_informe.json", "_m04_certificado_infactibilidad.json"))
            if dest == Path(report_path):
                dest = Path(report_path).with_name(Path(report_path).stem + "_certificado.json")
            dest.write_text(json.dumps({**res.certificado, "entrada": entrada, "componentes": componentes},
                                       ensure_ascii=False, indent=2),
                            encoding="utf-8")
        raise SystemExit(f"M04 {CODIGO_CERTIFICADO}: {res.certificado['lectura']}")
    viol = F.validar(res, secs, aristas, cfg) if res.estado == "PLAN" else []
    if res.estado != "PLAN" or viol:
        motivo = res.motivo if res.estado != "PLAN" else f"el plan no cumple el núcleo: {viol[:5]}"
        if rapida_ok:
            print(f"[Módulo 4] {CODIGO_SIN_SOLUCION}: {motivo}; se conserva la formación rápida")
            return "rapida_sin_global"
        raise SystemExit(f"{entrada.get('causa', '')} | M04 {CODIGO_SIN_SOLUCION}: {motivo}")
    _escribir(cfg, g, idf, res, secs, entrada)
    print(f"[Módulo 4] formación global Deslinde {F.VERSION} (modelo {F.MODELO}) PLAN K={len(set(res.plan.values()))} "
          f"entrada={entrada.get('entrada')}")
    return "global"


def _plan_con_escalera(cfg, s4, g, idf, res, secs, aristas, entrada, componentes, escalera) -> str:
    """1.4.0: plan con peldaños de la escalera D-268. Si cumple el núcleo con sus relajaciones y solo usa ②–④, es la
    salida de M04 con su certificado al lado (T-687). Si no (peldaño ①, o el plan no cumple), se guarda aparte y M04
    para con el certificado, como en 1.3.0."""
    from deslinde import formacion as F  # noqa: PLC0415
    from ddd_core import escalera_d268  # noqa: PLC0415

    viol = F.validar(res, secs, aristas, cfg)
    out = str(require(s4.get("out_geojson"), "Falta salida M04"))
    if not viol and {int(u["peldaño"]) for u in escalera} <= PELDANOS_ACEPTADOS:
        _escribir(cfg, g, idf, res, secs, entrada)
        try:
            cert = escalera_d268.construir(escalera, out, idf, cfg=cfg,
                                           territorio=str((cfg.get("meta") or {}).get("territory_id") or ""),
                                           deslinde={"version": F.VERSION, "modelo": F.MODELO,
                                                     "certificado": F.ESQUEMA_CERTIFICADO})
        except escalera_d268.EscaleraError as exc:  # sin certificado válido el plan no puede seguir: falla cerrado
            raise SystemExit(f"M04 {CODIGO_CERTIFICADO}: certificado de escalera no admitido: {exc}") from exc
        escalera_d268.ruta_certificado(out).write_text(json.dumps(cert, ensure_ascii=False, indent=2), encoding="utf-8")
        rp = str(s4.get("out_report", "") or "")
        if rp and Path(rp).exists():
            rep = json.loads(Path(rp).read_text(encoding="utf-8"))
            rep["formation"]["escalera_d268"] = {"certificado": escalera_d268.ruta_certificado(out).name,
                                                 **escalera_d268.validar(cert).resumen()}
            Path(rp).write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
        pasos = "; ".join(f"peldaño {u['peldaño']} en {u['nombre']}" for u in escalera)
        print(f"[Módulo 4] formación global Deslinde {F.VERSION} (modelo {F.MODELO}) PLAN con la escalera D-268 "
              f"({pasos}); certificado {escalera_d268.ruta_certificado(out).name}")
        return "global"
    rp = str(s4.get("out_report", "") or "")
    plan_out = out.replace("_m04_semillas", "_m04_plan_escalera")
    if plan_out == out:
        plan_out = str(Path(out).with_name("plan_escalera_" + Path(out).name))
    plan_inf = rp.replace("_m04_informe.json", "_m04_plan_escalera_informe.json") if rp else ""
    if plan_inf == rp:
        plan_inf = str(Path(rp).with_name(Path(rp).stem + "_plan_escalera.json")) if rp else ""
    if not viol:
        _escribir(cfg, g, idf, res, secs, entrada, out=plan_out, report_path=plan_inf)
    pasos = "; ".join(f"peldaño {u['peldaño']} en {u['nombre']} (tras «{F.CLASES.get(u['certificado_previo']['clase'], '')}»)"
                      for u in escalera)
    cert = {"schema": F.ESQUEMA_CERTIFICADO, "clase": "escalera", "version": F.VERSION, "modelo": F.MODELO,
            "escalera": escalera, "plan_escalera": plan_out if not viol else None, "violaciones_plan": viol[:20],
            "entrada": entrada, "componentes": componentes,
            "lectura": (f"Con las reglas de hoy no hay mapa; con la escalera D-268 ({pasos}) "
                        + ("hay un plan válido, guardado aparte." if not viol else "el plan aún no cumple el núcleo."))}
    if rp:
        dest = Path(rp.replace("_m04_informe.json", "_m04_certificado_infactibilidad.json"))
        if dest == Path(rp):
            dest = Path(rp).with_name(Path(rp).stem + "_certificado.json")
        dest.write_text(json.dumps(cert, ensure_ascii=False, indent=2), encoding="utf-8")
    raise SystemExit(f"M04 {CODIGO_CERTIFICADO}: {cert['lectura']}")


def decidir(params_path: str, rapida_ok: bool, error_rapida: str | None, *, cfg=None, load_geo=None) -> str:
    """Punto de entrada condicional. Devuelve la vía: rapida | rapida_sondeada | rapida_no_evaluable |
    rapida_sonda_fallida | rapida_sin_global (no aplica o sin solución en el presupuesto: se conserva la rápida, como
  hoy) | global.
    `cfg` y `load_geo`: los del punto de entrada (el juicio lee lo mismo que la formación)."""
    cfg = cfg if cfg is not None else load_params_yaml(params_path)
    s4 = _paso4(cfg)
    if s4.get("out_geojson"):  # 1.4.0: un certificado de escalera solo vale para el plan que lo acompaña
        from ddd_core import escalera_d268  # noqa: PLC0415
        escalera_d268.ruta_certificado(str(s4["out_geojson"])).unlink(missing_ok=True)
    pedida = str(s4.get("formation") or "").strip().lower() == "global"
    if rapida_ok and not pedida:
        out = require(s4.get("out_geojson"), "Falta salida M04")
        try:
            viol = violaciones_salida(cfg, out, load_geo)
        except (ValueError, KeyError) as exc:  # ErrorDatos/ErrorContrato: no evaluable → como hoy
            print(f"[Módulo 4] formación rápida no evaluable con el núcleo de Deslinde ({exc}); se conserva")
            return "rapida_no_evaluable"
        if not viol:
            return "rapida"
        sonda = sondear_optimizacion(params_path, cfg)
        if sonda is None:
            return "rapida_sonda_fallida"
        if not sonda:
            print(f"[Módulo 4] formación rápida con {len(viol)} violaciones que la optimización repara: se conserva")
            return "rapida_sondeada"
        entrada = {"entrada": "optimizacion_no_repara", "causa": viol[:5], "sonda": sonda[:5]}
    elif pedida:
        entrada = {"entrada": "contrato", "causa": "formation: global"}
    else:
        entrada = {"entrada": "formacion_rapida_parada", "causa": str(error_rapida or "")[:500]}
    informe_previo = {}
    rp = s4.get("out_report", "")
    if rp and Path(rp).exists() and rapida_ok:
        try:
            informe_previo = json.loads(Path(rp).read_text(encoding="utf-8"))
        except ValueError:
            informe_previo = {}
    entrada["version_formacion_rapida"] = informe_previo.get("version")
    return formar_global(params_path, entrada, rapida_ok)
