#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reagregación del histórico de generales 2011-2023 a los distritos vigentes (T-83, paso B).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.4.0 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS: 1.4.0 (M-A5-06, auditoría 18-12-2026, H-A5-06): sale con código 2 si queda alguna sigla sin homologar (`sin_hom`: sin regla en la tabla T-97/D-20) y con `::error`; antes solo
  la anotaba en `siglas_sin_homologar.json` y devolvía 0 (un alias omitido degradaba el ganador homologado en silencio). 1 sigue siendo cuadre fuera de tolerancia (prevalece). `cerrar()` lo decide.
CAMBIOS: 1.3.2 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
CAMBIOS: 1.3.0 (T-113): `--elecciones CLAVE…` limita las elecciones procesadas (Gestor 2.0, histórico por elección);
  sin él, todas las del espejo. Las geometrías de los seccionados de todos los años se siguen cargando
  (completar_geometrias), así que el resultado de una elección es idéntico al de la pasada completa. 1.2.0 (T-110): `--lote DIR` procesa las provincias con M06 (zip del blob, sha256 de datos/abiertos/INDEX.json o de DIR/EXTRA.json) cargando
  una vez los seccionados, y escribe `rotacion/<t>.csv` con el ganador homologado (T-97 + D-20: se suman las siglas de
  la misma familia antes de elegir ganador) y `siglas_sin_homologar.json`. 1.1.0 (T-83 A): `--paquete DIR` escribe además, por elección, el paquete M07 sobre la sección vigente
  (votos enteros por mayor resto partido a partido, diccionario de partidos y contrato electoral long_csv; la
  oficial parcial queda como referencia), que consume motor/herramientas/historico_m07m08.py. 1.0.0: fichero nuevo.
MOTIVO: decisiones D-9, D-10, D-12 y D-13 del propietario: los votos de cada general 2011-2023 se trasladan a los
  distritos vigentes (sin redibujar por elección) con la equivalencia de seccionados de T-85 (peso = población).
CAMBIOS 1.3.1 (T-220): ids de territorio nuevos de la tabla maestra (aut01…nac52, D-61); el id viejo se lee vía ddd_core.territorio_ids.
ANTERIOR: archivo/legacy/herramientas/reagregacion_historico_v1.3.2_20261218.py
ANTERIOR (1.3.2): archivo/legacy/herramientas/reagregacion_historico_v1.3.0_20261112.py
QUÉ HACE: fuera de línea (no lanza ni publica). Por territorio (provincia) y elección: (1) asigna cada sección del
  seccionado INE 2025 al distrito M06 de mayor solape; (2) lleva los votos, censo y votantes de cada sección histórica
  del espejo T-89 a las secciones vigentes con `equivalencia_seccionados.equivalencia` y el peso de población (D-13);
  (3) redondea por el método del mayor resto, partido a partido, para que el total provincial no cambie;
  (4) escribe ganador y votos por partido por distrito en datos/resultados/historico/<elección>/ y el manifiesto con
  la huella (sha256) de cada fuente; (5) cuadre: el total por partido de los distritos más lo perdido es el del espejo
  (exacto) y el total del espejo frente a la fuente oficial (Infoelectoral/BOE, donde hay) con tolerancia explícita:
  el espejo suma las secciones y no incluye el voto CERA (residentes en el extranjero), así que nunca debe superar a la
  oficial y su defecto es el CERA. Votos perdidos (sin geometría, sin sección vigente o fuera de los distritos) se
  informan, nunca se reparten.
Uso: python motor/herramientas/reagregacion_historico.py --espejo DIR --historicos DIR --seccionado ZIP --padron ZIP
       (--lote DIR [--solo T ...] | --territorio nac22 --provincia 22 --distritos M06.geojson) [--salida datos/resultados/historico]
       [--tolerancia 0.10] [--paquete DIR] [--elecciones 201911 …]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(ROOT / "motor"))
import equivalencia_seccionados as eqs  # noqa: E402
import fuente_nazioenbehatokia as fnb  # noqa: E402
import sys as _sys_t220  # noqa: E402
from pathlib import Path as _Path_t220  # noqa: E402
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)
if str(_Path_t220(__file__).resolve().parents[1]) not in _sys_t220.path:
    _sys_t220.path.insert(0, str(_Path_t220(__file__).resolve().parents[1]))
from ddd_core.territorio_ids import fichero_por_id  # noqa: E402  (T-220: id viejo o nuevo)

SCHEMA = "ddd.reagregacion-historico/1.0"
TOLERANCIA = fnb.UMBRAL_DEFECTO
CAMPOS = ("censo", "votantes", "votos_candidaturas")
FECHAS = {"201111": "2011-11-20", "201512": "2015-12-20", "201606": "2016-06-26", "201904": "2019-04-28",
          "201911": "2019-11-10", "202307": "2023-07-23"}


def asignar_distritos(vig: dict, distritos: dict) -> tuple[dict, list]:
    """{cusec vigente: id de distrito de mayor solape}; devuelve también las secciones sin solape con ningún distrito."""
    from shapely.strtree import STRtree
    ids = list(distritos)
    arbol = STRtree([distritos[d] for d in ids])
    asign, fuera = {}, []
    for v, g in sorted(vig.items()):
        mejor, area = None, 0.0
        for i in arbol.query(g):
            a = g.intersection(distritos[ids[i]]).area
            if a > area:
                mejor, area = ids[i], a
        if mejor is None:
            fuera.append(v)
        else:
            asign[v] = mejor
    return asign, fuera


def reagregar(votos: dict, eq: dict, asign: dict, peso: str = "poblacion") -> dict:
    """votos = {cusec_hist: {censo, votantes, votos_candidaturas, votos: {sigla: n}}} (lector T-89).
    Devuelve {"distritos": {d: {campo: x, "votos": {sigla: x}}}, "perdido": {"sin_geometria"|"sin_vigente"|
    "fuera_de_distritos": {"votos_candidaturas": x, "votos": {sigla: x}}}} con valores fraccionarios."""
    dist: dict = {}
    perdido = {k: {"votos_candidaturas": 0.0, "votos": Counter()}
               for k in ("sin_geometria", "sin_vigente", "fuera_de_distritos")}

    def perder(causa, s, w=1.0):
        perdido[causa]["votos_candidaturas"] += s["votos_candidaturas"] * w
        for p, x in s["votos"].items():
            perdido[causa]["votos"][p] += x * w

    for h, s in votos.items():
        e = eq.get(h)
        if e is None:
            perder("sin_geometria", s)
            continue
        if e["tipo"] == "sin_vigente":
            perder("sin_vigente", s)
            continue
        for v, w in e[peso].items():
            d = asign.get(v)
            if d is None:
                perder("fuera_de_distritos", s, w)
                continue
            r = dist.setdefault(d, {**{c: 0.0 for c in CAMPOS}, "votos": Counter()})
            for c in CAMPOS:
                r[c] += s[c] * w
            for p, x in s["votos"].items():
                r["votos"][p] += x * w
    return {"distritos": dist, "perdido": perdido}


def reagregar_secciones(votos: dict, eq: dict, peso: str = "poblacion") -> dict:
    """Como `reagregar`, pero se queda en la sección vigente (sin distritos): {"secciones": {cusec vigente: ...},
    "perdido": {...}}. La asignación a distritos la hace M07 con la composición del M06."""
    return reagregar(votos, eq, _Identidad(), peso)


class _Identidad(dict):
    """Asignación sección→sí misma para reutilizar `reagregar` a escala de sección."""
    def get(self, k, default=None):
        return k


def escribir_paquete(carpeta: Path, territorio: str, clave: str, secciones: dict, oficial: dict | None,
                     fuente: dict) -> dict:
    """Paquete M07 de una elección: secciones.csv (long sección/partido/votos), participacion.csv por sección,
    diccionario de partidos y contrato electoral (ddd-election 1.0.0). Devuelve las huellas."""
    from ddd_core.electoral_contract import party_key
    carpeta.mkdir(parents=True, exist_ok=True)
    sv, sp, dic, con = (carpeta / n for n in ("secciones.csv", "participacion.csv", "partidos.json",
                                              "contrato.json"))
    with open(sv, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["section_id", "party", "votes"])
        for v in sorted(secciones):
            for p, n in sorted(secciones[v]["votos"].items()):
                w.writerow([v, p, n])
    with open(sp, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["section_id", *CAMPOS])
        for v in sorted(secciones):
            w.writerow([v, *(secciones[v][c] for c in CAMPOS)])
    siglas = sorted({p for r in secciones.values() for p in r["votos"]})
    vistos: dict = {}
    for p in siglas:
        k = party_key(p)
        if k in vistos:
            raise SystemExit(f"SIGLAS_AMBIGUAS {clave} {vistos[k]!r} {p!r}")
        vistos[k] = p
    dic.write_text(json.dumps({"schema_family": "ddd-party-dictionary", "schema_version": "1.0.0",
                               "unknown_party_policy": "reject",
                               "parties": [{"canonical_id": p, "display_name": p} for p in siglas]},
                              ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    # La oficial versionada (BOE) solo trae las candidaturas con escaño: no es el total de candidaturas, así que no
    # se declara `official_candidate_votes`; el contraste partido a partido está en el MANIFEST del paso B.
    verif = {"secondary_source": fuente, "official_party_votes_partial": dict(sorted(oficial.items())) if oficial
             else None, "official_source": fnb.OFICIALES.get(clave),
             "note": "el espejo suma secciones y excluye el voto CERA: el hueco frente a la oficial es de la fuente"}
    contrato = {
        "schema_family": "ddd-election", "schema_version": "1.0.0",
        "election_id": f"{territorio}_{FECHAS[clave]}", "territory_id": territorio,
        "title": f"Congreso de los Diputados {FECHAS[clave][:4]} — histórico reagregado (T-83)",
        "election_date": FECHAS[clave], "input_mode": "verifiable_file", "boundary_independence": True,
        "sources": [{"publisher": "Diputado de Distrito (T-83) sobre el espejo T-89 (nazioenbehatokia.eus)",
                     "source_url": "https://nazioenbehatokia.eus/", "retrieved_at": FECHAS[clave],
                     "path": str(sv), "sha256": eqs.sha256(sv),
                     "adapter": {"kind": "long_csv", "separator": ",", "section_field": "section_id",
                                 "party_field": "party", "votes_field": "votes"}}],
        "party_dictionary": {"path": str(dic), "sha256": eqs.sha256(dic)},
        "source_verification": {k: x for k, x in verif.items() if x is not None},
        "reconciliation": {"kind": "accepted_source_ddd_loss_budget"},
    }
    con.write_text(json.dumps(contrato, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {n.name: eqs.sha256(n) for n in (sv, sp, dic, con)}


def mayor_resto(valores: dict, objetivo: int | None = None) -> dict:
    """Redondea {clave: x} a enteros conservando la suma (método del mayor resto; desempate por clave)."""
    total = round(sum(valores.values())) if objetivo is None else objetivo
    base = {k: int(x) for k, x in valores.items()}
    faltan = total - sum(base.values())
    orden = sorted(valores, key=lambda k: (-(valores[k] - base[k]), str(k)))
    for k in orden[:max(faltan, 0)]:
        base[k] += 1
    return base


def redondear(res: dict) -> dict:
    """Pasa los valores de `reagregar` a enteros: por campo y por partido, a lo largo de los distritos."""
    dist = res["distritos"]
    out = {d: {"votos": {}} for d in dist}
    for c in CAMPOS:
        for d, x in mayor_resto({d: r[c] for d, r in dist.items()}).items():
            out[d][c] = x
    for p in sorted({p for r in dist.values() for p in r["votos"]}):
        for d, x in mayor_resto({d: r["votos"].get(p, 0.0) for d, r in dist.items()}).items():
            if x:
                out[d]["votos"][p] = x
    return out


def ganador(votos: dict) -> tuple[str, int]:
    if not votos:
        return "", 0
    p = min(votos, key=lambda k: (-votos[k], k))
    return p, votos[p]


def cuadre(votos: dict, res: dict, redondeado: dict, oficial: dict | None, tolerancia: float) -> dict:
    """Cuadre del total provincial. `exacto`: Σ distritos + perdido = Σ espejo, partido a partido (tras redondear,
    diferencia máxima en votos). `oficial`: espejo frente a la fuente oficial (sin CERA) con la tolerancia dada."""
    origen = Counter()
    for s in votos.values():
        origen.update(s["votos"])
    perdido = Counter()
    for v in res["perdido"].values():
        perdido.update(v["votos"])
    final = Counter()
    for r in redondeado.values():
        final.update(r["votos"])
    dif = max((abs(origen[p] - final[p] - round(perdido[p])) for p in origen), default=0)
    out = {"votos_espejo": sum(origen.values()), "votos_distritos": sum(final.values()),
           "votos_perdidos": round(sum(perdido.values()), 3), "dif_max_partido": dif}
    if oficial is None:
        out["oficial"] = "sin fuente oficial local: AVISO"
    else:
        c = fnb.contrastar_provincia(dict(origen), oficial, tolerancia)
        tot_of = sum(oficial[p] for p in c["comparaciones"])
        tot_es = sum(x["secundaria"] for x in c["comparaciones"].values())
        out["oficial"] = {"partidos_comparados": len(c["comparaciones"]), "sin_homologar": c["sin_homologar"],
                          "defecto_total": round((tot_of - tot_es) / tot_of, 5) if tot_of else 0.0,
                          "defecto_max_partido": max([x["defecto"] for x in c["comparaciones"].values()] or [0.0]),
                          "tolerancia": tolerancia, "errores": c["errores"], "avisos": c["avisos"],
                          "explicacion": "el espejo suma secciones y excluye el voto CERA"}
    out["ok"] = dif == 0 and (oficial is None or not out["oficial"]["errores"])
    return out


def escribir(carpeta: Path, territorio: str, redondeado: dict) -> list[Path]:
    carpeta.mkdir(parents=True, exist_ok=True)
    p1, p2 = carpeta / f"{territorio}.csv", carpeta / f"{territorio}_partidos.csv"
    with open(p1, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["distrito", "censo", "votantes", "votos_candidaturas", "ganador", "votos_ganador",
                    "porcentaje_ganador"])
        for d in sorted(redondeado, key=int):
            r = redondeado[d]
            g, n = ganador(r["votos"])
            pct = round(100 * n / r["votos_candidaturas"], 4) if r["votos_candidaturas"] else 0.0
            w.writerow([d, r["censo"], r["votantes"], r["votos_candidaturas"], g, n, pct])
    with open(p2, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["distrito", "partido", "votos", "porcentaje"])
        for d in sorted(redondeado, key=int):
            r = redondeado[d]
            for p, n in sorted(r["votos"].items(), key=lambda kv: (-kv[1], kv[0])):
                w.writerow([d, p, n, round(100 * n / r["votos_candidaturas"], 4) if r["votos_candidaturas"] else 0.0])
    return [p1, p2]


def leer_oficial(clave: str, cpro: str) -> dict | None:
    rel = fnb.OFICIALES.get(clave)
    if not rel:
        return None
    of: dict = {}
    with open(ROOT / rel, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["codigo"] == cpro:
                of[r["partido"]] = int(r["votos"])
    return of or None


def leer_distritos(geojson: Path) -> dict:
    """{id: geometría} en EPSG:25830 de un GeoJSON M06 (CRS84)."""
    import geopandas as gpd
    gdf = gpd.read_file(geojson).to_crs(25830)
    return {str(i): (g if g.is_valid else g.buffer(0)) for i, g in zip(gdf["district_id"], gdf.geometry)}


def cargar_homologacion(ruta: Path | None = None) -> dict:
    """{(elección, provincia, sigla_fuente): partido_homologado} de T-97 con D-20 (`datos/homologacion_siglas/`)."""
    ruta = ruta or ROOT / "datos/homologacion_siglas/homologacion_siglas_generales.csv"
    with open(ruta, encoding="utf-8", newline="") as f:
        return {(r["eleccion"], r["provincia"], r["sigla_fuente"]): r["partido_homologado"]
                for r in csv.DictReader(f)}


def ganador_homologado(votos: dict, hom: dict, clave: str, cpro: str, sin_homologar: set) -> str:
    """Ganador del distrito tras sumar las siglas de la misma familia (las que no constan quedan tal cual y se anotan)."""
    agr: Counter = Counter()
    for sigla, n in votos.items():
        h = hom.get((clave, cpro, sigla))
        if h is None:
            sin_homologar.add((clave, cpro, sigla))
            h = sigla
        agr[h] += n
    return ganador(dict(agr))[0]


def escribir_rotacion(path: Path, ganadores: dict) -> None:
    """ganadores = {elección: {distrito: ganador homologado}}; cambios = nº de cambios entre elecciones consecutivas."""
    claves = sorted(ganadores)
    distritos = sorted({d for g in ganadores.values() for d in g}, key=int)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["district_id", *claves, "cambios"])
        for d in distritos:
            serie = [ganadores[k].get(d, "") for k in claves]
            w.writerow([d, *serie, sum(1 for a, b in zip(serie, serie[1:]) if a and b and a != b)])


def procesar(t: str, c: str, distritos_path: Path, a, espejo: dict, vig: dict, pob: dict, todos: dict,
             hom: dict, sin_hom: set) -> tuple[dict, dict]:
    """Un territorio: escribe resultados por elección y devuelve (entrada del manifiesto, ganadores homologados)."""
    distritos = leer_distritos(distritos_path)
    asign, fuera = asignar_distritos(vig, distritos)
    todos_c = {y: z.get(c, {}) for y, z in todos.items()}
    huellas, informe, ganadores = {}, {}, {}
    for e in espejo["elecciones"]:
        if a.elecciones and e["clave"] not in a.elecciones:
            continue
        clave, año = e["clave"], e["seccionado"]
        ruta = f"data/{clave}/sekzioa/{c}.json"
        if eqs.sha256(a.espejo / ruta) != espejo["ficheros"][ruta]["sha256"]:
            raise SystemExit(f"HUELLA_ESPEJO_DISTINTA {ruta}")
        huellas[ruta] = espejo["ficheros"][ruta]["sha256"]
        votos = fnb.leer_provincia(json.loads((a.espejo / ruta).read_text(encoding="utf-8")))
        hist, _ = eqs.completar_geometrias(votos, año, todos_c)
        dx, dy = eqs.desplazamiento_sistematico(hist, vig)
        if dx or dy:
            from shapely.affinity import translate
            hist = {k: translate(g, dx, dy) for k, g in hist.items()}
        eq = eqs.equivalencia(hist, vig, pob)
        res = reagregar(votos, eq, asign)
        red = redondear(res)
        informe[clave] = cuadre(votos, res, red, leer_oficial(clave, c), a.tolerancia)
        informe[clave]["distritos"] = len(red)
        escribir(a.salida / clave, t, red)
        ganadores[clave] = {d: ganador_homologado(r["votos"], hom, clave, c, sin_hom) for d, r in red.items()}
        if a.paquete:
            sec = redondear({"distritos": reagregar_secciones(votos, eq)["distritos"]})
            escribir_paquete(a.paquete / clave / t, t, clave, sec, leer_oficial(clave, c),
                             {"path": ruta, "sha256": huellas[ruta], "manifest": eqs.MANIFIESTO_ESPEJO})
        print(t, clave, informe[clave]["ok"], informe[clave]["votos_perdidos"], flush=True)
    return {"provincia": c, "secciones_vigentes_sin_distrito": fuera,
            "fuentes": {"seccionado_2025": eqs.sha256(a.seccionado), "padron_65034": eqs.sha256(a.padron),
                        "distritos_m06": eqs.sha256(distritos_path), "espejo": huellas,
                        "historicos": {str(y): eqs.sha256(a.historicos / f"seccionado_{y}.zip") for y in todos}},
            "cuadre": informe}, ganadores


def cerrar(salida: Path, ok: bool, sin_hom: set) -> int:
    """Código de salida de la reagregación: 1 si el cuadre falla; 2 si queda alguna sigla sin homologar (fallo cerrado, M-A5-06: se anota
    en `siglas_sin_homologar.json` y se avisa con `::error`); 0 si todo cuadra y toda sigla tiene regla."""
    if sin_hom:
        (salida / "siglas_sin_homologar.json").write_text(json.dumps(
            sorted(sin_hom), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"::error title=SIGLAS_SIN_HOMOLOGAR::{len(sin_hom)} siglas sin regla de homologación (elección, provincia, sigla): "
              + ", ".join("/".join(x) for x in sorted(sin_hom)[:5]), file=sys.stderr)
    if not ok:
        return 1
    return 2 if sin_hom else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--espejo", type=Path, required=True)
    ap.add_argument("--historicos", type=Path, required=True)
    ap.add_argument("--seccionado", type=Path, required=True)
    ap.add_argument("--padron", type=Path, required=True)
    ap.add_argument("--territorio", help="p. ej. nac22 (con --provincia y --distritos)")
    ap.add_argument("--provincia", help="código INE de dos cifras")
    ap.add_argument("--distritos", type=Path, help="GeoJSON M06 del territorio")
    ap.add_argument("--lote", type=Path, help="carpeta con <territorio>.zip (blob M06, sha256 de datos/abiertos/INDEX.json): "
                    "procesa todos y escribe la rotación homologada de España")
    ap.add_argument("--solo", nargs="*", help="con --lote: limita a estos territorios")
    ap.add_argument("--salida", type=Path, default=ROOT / "datos/resultados/historico")
    ap.add_argument("--tolerancia", type=float, default=TOLERANCIA)
    ap.add_argument("--paquete", type=Path, help="carpeta del paquete M07 (T-83 A): <DIR>/<elección>/<territorio>/")
    ap.add_argument("--elecciones", nargs="*", help="claves del espejo (p. ej. 201911); por defecto, todas")
    a = ap.parse_args(argv)
    espejo = json.loads((raiz_motor(ROOT) / eqs.MANIFIESTO_ESPEJO).read_text(encoding="utf-8"))
    claves = {e["clave"] for e in espejo["elecciones"]}
    if a.elecciones and not set(a.elecciones) <= claves:
        raise SystemExit(f"ELECCION_DESCONOCIDA {sorted(set(a.elecciones) - claves)}; espejo: {sorted(claves)}")
    vig_all = eqs.leer_seccionado(a.seccionado)
    pob = eqs.leer_padron(a.padron)
    todos = {e["seccionado"]: eqs.leer_seccionado(a.historicos / f"seccionado_{e['seccionado']}.zip")
             for e in espejo["elecciones"]}
    hom, sin_hom = cargar_homologacion(), set()
    if a.lote:
        indice = json.loads((ROOT / "datos/abiertos/INDEX.json").read_text(encoding="utf-8"))["territorios"]
        extra = a.lote / "EXTRA.json"  # territorios fuera de datos_abiertos: {t: {provincia, sha256, run_id}}
        indice = {**indice, **(json.loads(extra.read_text(encoding="utf-8")) if extra.exists() else {})}
        trabajo = [(t, None, a.lote / f"{t}.zip") for t in sorted(indice) if not a.solo or t in a.solo]
        for t, _, z in trabajo:
            if eqs.sha256(z) != indice[t].get("sha256_origen", indice[t].get("sha256")):
                raise SystemExit(f"HUELLA_M06_DISTINTA {t}")
    else:
        trabajo = [(a.territorio, a.provincia, a.distritos)]
    mp = a.salida / "MANIFEST.json"
    man = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {"schema": SCHEMA, "territorios": {}}
    man["peso"] = "poblacion (D-13)"
    man["tolerancia_cuadre"] = a.tolerancia
    ok = True
    for t, c, ruta in trabajo:
        if c is None and a.lote and len(str(indice[t].get("provincia", ""))) == 2:  # EXTRA.json trae el código
            c = indice[t]["provincia"]
        if c is None:  # provincia = las dos primeras cifras de la composición vigente
            with open(fichero_por_id(ROOT / "motor/datos/composicion", "{}.csv", t), encoding="utf-8", newline="") as f:
                c = next(csv.DictReader(f))["seccion"][:2]
        entrada, ganadores = procesar(t, c, ruta, a, espejo, vig_all[c], pob, todos, hom, sin_hom)
        man["territorios"][t] = entrada
        escribir_rotacion(a.salida / "rotacion" / f"{t}.csv", ganadores)
        ok &= all(x["ok"] for x in entrada["cuadre"].values())
        mp.write_text(json.dumps(man, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return cerrar(a.salida, ok, sin_hom)


if __name__ == "__main__":
    sys.exit(main())
