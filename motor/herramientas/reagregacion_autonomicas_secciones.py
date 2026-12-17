#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reagregación de una autonómica vigente desde su fuente OFICIAL ya convertida a secciones (aut01, aut04, aut06, aut10, aut15, aut16).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.1 · FECHA: 2026-12-12 · ESTADO: candidato
CAMBIOS: 1.0.1 (T-785): suma aut01 (SIEL, vía `siel_a_secciones.py`) y `--seccionado-historico` (año del seccionado de la época; por defecto el de la elección; el de aut01 es 2024, el que declara el Observatorio).
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: archivo/legacy/herramientas/reagregacion_autonomicas_secciones_v1.0.0_20261212.py
MOTIVO: `adaptador_oficial_autonomicas.py` (T-747h) lee la fuente oficial por mesa de cinco comunidades y deja `secciones.csv` +
  `MANIFEST.json`, pero ninguna vía llevaba esos votos al distrito del mapa vigente: los cinco MANIFEST de doble vuelta siguen en
  `procedencia: secundaria` (Observatorio). Esta herramienta es la pieza que falta, gemela de `reagregacion_autonomicas_oficial.py` (aut12).
QUÉ HACE: fuera de línea (no lanza ni publica). (1) Lee `<fuente>/secciones.csv` y `<fuente>/MANIFEST.json` del adaptador y PARA si el
  MANIFEST no es `ddd-oficial-autonomicas/1.0`, si es de otra comunidad o elección, si le falta el sha256 de la fuente o si los votos de
  `secciones.csv` no suman los del MANIFEST (partido a partido); (2) con el mismo seccionado de la época, la misma equivalencia a las
  secciones vigentes, el mismo peso por población y el mismo redondeo que `reagregacion_autonomicas_oficial.py`, reparte a los distritos
  de la composición del run M08 vigente; (3) cuadre `cuadre_autonomico`: Σ distritos + perdido = Σ fuente exacto; el total oficial es el
  del MANIFEST (la fuente ya cuadró contra sus propios totales al convertirla, y el voto exterior va aparte);
  (4) escribe `<salida>/<aut>/<AAAAMM>/` y el MANIFEST de comunidad, con `procedencia: "oficial"` y el sha256 de la fuente.
  Censo y votantes: el adaptador no los lee; salen a 0 y el MANIFEST lo declara en `campos_sin_dato_a_cero`.
NO HACE: descargar la fuente oficial (la baja el Operador a un release `fuente-<organismo>-<id>`; ver SUBIR_RELEASES.sh), engancharse a la P77
  (`reagregar_votos_aut.OFICIALES`: tarea aparte, fichero compartido) ni tocar el motor.
Uso: python motor/herramientas/reagregacion_autonomicas_secciones.py --comunidad aut16 --fuente DIR_ADAPTADOR --trabajo DIR [--salida DIR]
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
import reagregacion_autonomicas as ra  # noqa: E402
import reagregacion_historico as rh  # noqa: E402

SCHEMA_FUENTE = "ddd-oficial-autonomicas/1.0"
COMUNIDADES = ("aut01", "aut04", "aut06", "aut10", "aut15", "aut16")


class FuenteError(ValueError):
    """La salida del adaptador no sirve como fuente oficial (falla cerrado)."""


def leer_fuente(aut: str, carpeta: Path) -> dict:
    """{manifest, votos: {cusec: {censo, votantes, votos_candidaturas, votos: {sigla: n}}}, total: {sigla: n}} de la salida del adaptador."""
    if aut not in COMUNIDADES:
        raise FuenteError(f"COMUNIDAD_SIN_ADAPTADOR {aut}: solo {', '.join(COMUNIDADES)}")
    man = json.loads((carpeta / "MANIFEST.json").read_text(encoding="utf-8"))
    if man.get("schema") != SCHEMA_FUENTE:
        raise FuenteError(f"SCHEMA_DISTINTO {aut}: {man.get('schema')!r}, se esperaba {SCHEMA_FUENTE!r}")
    if man.get("territory_id") != aut:
        raise FuenteError(f"COMUNIDAD_DISTINTA: el MANIFEST es de {man.get('territory_id')!r}, se pidió {aut}")
    huellas = (man.get("fuente") or {}).get("huellas") or {}
    if not huellas or not all(isinstance(h, str) and len(h) == 64 for h in huellas.values()):
        raise FuenteError(f"FUENTE_SIN_SHA256 {aut}: el MANIFEST no lleva el sha256 de cada fichero de la fuente")
    if not man.get("control"):
        raise FuenteError(f"SIN_CONTROL {aut}: el MANIFEST no declara el control contra los totales de la fuente")
    votos: dict = {}
    with (carpeta / "secciones.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            s = r["section_id"]
            if len(s) != 10 or not s.isdigit():
                raise FuenteError(f"SECCION_NO_CUSEC {aut}: {s!r}")
            n = int(r["votes"])
            if n < 0:
                raise FuenteError(f"VOTOS_NEGATIVOS {aut}: {s} {r['party']}")
            x = votos.setdefault(s, {"censo": 0, "votantes": 0, "votos_candidaturas": 0, "votos": Counter()})
            x["votos"][r["party"]] += n
            x["votos_candidaturas"] += n
    total: Counter = Counter()
    for x in votos.values():
        x["votos"] = dict(x["votos"])
        total.update(x["votos"])
    if dict(total) != {p: n for p, n in man["votos_por_partido"].items() if n}:
        dif = {p: (total.get(p, 0), man["votos_por_partido"].get(p, 0)) for p in set(total) | set(man["votos_por_partido"])
               if total.get(p, 0) != man["votos_por_partido"].get(p, 0)}
        raise FuenteError(f"SECCIONES_NO_SUMAN_EL_MANIFEST {aut}: {dict(list(dif.items())[:5])}")
    if sum(total.values()) != man["votos_a_candidaturas"]:
        raise FuenteError(f"TOTAL_DISTINTO {aut}: {sum(total.values())} != {man['votos_a_candidaturas']}")
    return {"manifest": man, "votos": votos, "total": dict(total)}


def procesar(aut: str, a) -> dict:
    datos = leer_fuente(aut, a.fuente)
    man_f = datos["manifest"]
    votos = datos["votos"]
    ele = man_f["election_date"][:7].replace("-", "")
    año = int(getattr(a, "seccionado_historico", None) or ele[:4])
    cal = [f for f in ra.leer_calendario()[aut] if f["mes"].replace("-", "") == ele]
    if len(cal) != 1 or cal[0].get("vigente") != "si":
        raise SystemExit(f"ELECCION_NO_VIGENTE {aut} {ele}")
    total = {"votos_candidaturas": sum(datos["total"].values()), "votos": datos["total"]}
    z = a.trabajo / "historicos" / f"seccionado_{año}.zip"
    if not z.exists():
        ra.bajar(ra.INE.format(año), z)
    todos = {año: eqs.leer_seccionado(z)}
    vig_all, pob = eqs.leer_seccionado(a.seccionado), eqs.leer_padron(a.padron)
    ruta_comp, run = ra.composicion_vigente(aut)
    with open(ruta_comp, encoding="utf-8", newline="") as f:
        comp = {r["seccion"]: r["distrito"] for r in csv.DictReader(f)}
    provincias = sorted({s[:2] for s in comp})
    geom_asignadas = []
    for c in provincias:
        comp, asg = ra.completar_composicion(comp, vig_all[c])
        geom_asignadas += asg
    eq = {}
    for c in provincias:
        v = {k: x for k, x in votos.items() if k[:2] == c}
        por_año = {y: zz.get(c, {}) for y, zz in todos.items()}
        por_año.setdefault(2025, vig_all[c])  # respaldo: secciones posteriores al seccionado de la elección
        hist, _ = eqs.completar_geometrias(v, año, por_año)
        dx, dy = eqs.desplazamiento_sistematico(hist, vig_all[c])
        if dx or dy:
            from shapely.affinity import translate
            hist = {k: translate(g, dx, dy) for k, g in hist.items()}
        eq.update(eqs.equivalencia(hist, vig_all[c], pob))
    res = rh.reagregar(votos, eq, comp)
    red = rh.redondear(res)
    c = ra.cuadre_autonomico(votos, res, red, total)
    c["oficial"] = {"fuente": f"{man_f['fuente']['organismo']}: {man_f['control']}",
                    "votos_total_oficial_sin_cera": total["votos_candidaturas"],
                    "votos_exterior_excluidos": man_f.get("votos_exterior_excluidos"), "tolerancia": ra.TOPE_D17}
    c["distritos"] = len(red)
    c["cera_excluido"] = []
    c["campos_sin_dato_a_cero"] = {"censo": len(votos), "votantes": len(votos)}
    c["aproximado_en_distrito"] = bool(geom_asignadas)
    c["nivel"] = "seccion"
    salida = a.salida / aut
    rh.escribir(salida / ele, aut, red)
    man = {"schema": ra.SCHEMA, "comunidad": aut, "eleccion": ele, "territorio": aut, "run_m08": run,
           "composicion_ruta": ra.ruta_composicion(ruta_comp), "seccionado_historico": año, "peso": "poblacion (D-13)",
           "procedencia": "oficial",
           "fuentes": {"oficial": {"url": man_f["fuente"]["url"], "organismo": man_f["fuente"]["organismo"],
                                   "sha256": man_f["fuente"]["huellas"],
                                   "secciones_csv": eqs.sha256(a.fuente / "secciones.csv"),
                                   "manifest_adaptador": eqs.sha256(a.fuente / "MANIFEST.json")},
                       "seccionado_2025": eqs.sha256(a.seccionado), "padron_65034": eqs.sha256(a.padron),
                       "composicion": eqs.sha256(ruta_comp),
                       "asignacion_por_geometria": {
                           "secciones": len(geom_asignadas), "habitantes": sum(pob.get(s, 0) for s, _ in geom_asignadas),
                           "metodo": "sección vigente ausente de la composición M06 → distrito de la unión de secciones conocidas más próxima; empate: mayor contacto"},
                       "calendario": eqs.sha256(ROOT / "motor" / ra.CALENDARIO), "historicos": {str(año): eqs.sha256(z)}},
           "cuadre": c}
    (salida / ele / "MANIFEST.json").write_text(json.dumps(man, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    (salida / "MANIFEST.json").write_text(json.dumps({
        "schema": ra.SCHEMA, "comunidad": aut, "elecciones": {ele: {
            "ok": c["ok"], "defecto_frente_total": c["defecto_frente_total"], "votos_perdidos": c["votos_perdidos"],
            "perdida_frente_fuente": c["perdida_frente_fuente"], "cera_excluido": c["cera_excluido"],
            "campos_sin_dato_a_cero": c["campos_sin_dato_a_cero"], "aproximado_en_distrito": c["aproximado_en_distrito"],
            "nivel": c["nivel"], "perdidos_por_causa": c["perdidos_por_causa"]}},
        "huecos": [], "no_cuadran": [] if c["ok"] else [ele]}, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(aut, ele, c["ok"], c["votos_perdidos"], c["defecto_frente_total"], flush=True)
    return c


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--comunidad", required=True, choices=COMUNIDADES)
    ap.add_argument("--fuente", required=True, type=Path, help="carpeta con secciones.csv y MANIFEST.json del adaptador")
    ap.add_argument("--trabajo", type=Path, required=True)
    ap.add_argument("--seccionado-historico", type=int, default=None, help="año del seccionado de la época (por defecto, el de la elección)")
    ap.add_argument("--seccionado", type=Path, default=ROOT / "motor/inputs/seccionado_2025.zip")
    ap.add_argument("--padron", type=Path, default=ROOT / "motor/inputs/65034.csv.zip")
    ap.add_argument("--salida", type=Path, default=ROOT / ra.SALIDA_VIGENTE)
    a = ap.parse_args(argv)
    return 0 if procesar(a.comunidad, a)["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
