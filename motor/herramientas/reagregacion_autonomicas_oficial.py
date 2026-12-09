#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reagregación de una autonómica vigente desde su fuente OFICIAL por mesa (T-651, D-259): Galicia (Xunta).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.2 · FECHA: 2026-12-09 · ESTADO: candidato
CAMBIOS: 1.0.2 (T-787): la huella del calendario del MANIFEST se calcula contra motor/ (huella_calendario); antes `ROOT / configuracion/…` no existía y aut12 caía con FileNotFoundError (run 48423683789). `composicion_ruta` del MANIFEST relativa a motor/ (como p75). El resto, idéntico.
CAMBIOS: 1.0.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: archivo/legacy/herramientas/reagregacion_autonomicas_oficial_v1.0.1_20261202.py
MOTIVO: T-651 (D-259). Los votos por sección de aut12 salían del Observatorio (`rol: secundaria`) aunque la declaración
  motor/territorios/aut12/config/elecciones/galicia_parlamento_vigente.yaml fija la fuente oficial (4 CSV por mesa de abertos.xunta.gal).
QUÉ HACE: fuera de línea (no lanza ni publica). Como `reagregacion_autonomicas.py --mapa-vigente` (mismo seccionado histórico,
  misma equivalencia a las secciones vigentes, mismo peso por población, composición del run M08 vigente y redondeo por mayor
  resto) pero con los votos de los CSV oficiales por mesa:
  (1) cada CSV se verifica contra la huella sha256 de la descarga original (manifest.json del paquete de la F10: misma URL que la
  declaración) y se para (HUELLA_DISTINTA) si no coincide; (2) mesa → sección (Cód Cir + Cód Con + distrito + sección de la mesa);
  las mesas «Residentes ausentes» (Cód Con 990, voto CERA) se excluyen como en el total autonómico sin CERA; (3) el bloque se cuadra
  con la fila «Total» de cada provincia del propio CSV oficial (partido a partido, exacto) y el cuadre final de los distritos es
  `cuadre_autonomico` (Σ distritos + perdido = Σ fuente exacto; fuente frente al total oficial sin CERA dentro de TOPE_D17 = 0,005);
  (4) escribe `<salida>/<aut>/<AAAAMM>/` (CSV por distrito y por partido, MANIFEST con `procedencia: "oficial"`) y el MANIFEST de comunidad.
Uso: python motor/herramientas/reagregacion_autonomicas_oficial.py --comunidad aut12 --trabajo DIR [--fuente DIR_PAQUETE]
       (DIR cacheará el seccionado histórico; --fuente por defecto el paquete de la F10 con raw/ y manifest.json)
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(ROOT / "motor"))
import equivalencia_seccionados as eqs  # noqa: E402
import reagregacion_autonomicas as ra  # noqa: E402
import reagregacion_historico as rh  # noqa: E402
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)

PAQUETE = "archivo/docs/AUDITORIAS/F10_RECIBOS_ELECTORALES_ASTURIAS_GALICIA_20261026/paquetes/galicia"
MESA = re.compile(r"^(?P<d>\d{2})-(?P<s>\d{3})-[A-Z0-9]+$")
CERA_MUNICIPIO = "990"  # «Residentes ausentes-<provincia>»: voto CERA, sin sección censal


def declaracion(aut: str, raiz: Path = ROOT) -> dict:
    import yaml
    (p,) = sorted((raiz_motor(raiz) / "territorios" / aut / "config" / "elecciones").glob("*_vigente.yaml"))
    return yaml.safe_load(p.read_text(encoding="utf-8")) | {"_ruta": str(p.relative_to(raiz))}


def verificar_fuentes(decl: dict, paquete: Path) -> dict:
    """{id: {url, sha256, bytes, publisher, fichero}}: cada fuente declarada con su CSV en `<paquete>/raw/NNN_<id>.csv`, cuya huella
    debe ser la de su descarga original (`<paquete>/manifest.json`, misma URL). Si no, HUELLA_DISTINTA."""
    man = json.loads((paquete / "manifest.json").read_text(encoding="utf-8"))["selected_source"]["sources"]
    out = {}
    for i, s in enumerate(decl["sources"]):
        orig = [m for m in man if m["url"] == s["url"]]
        if len(orig) != 1:
            raise SystemExit(f"FUENTE_SIN_HUELLA_ORIGINAL {s['id']}: {s['url']}")
        f = paquete / "raw" / f"{i:03d}_{s['id']}.csv"
        if eqs.sha256(f) != orig[0]["sha256"]:
            raise SystemExit(f"HUELLA_DISTINTA {f}: {eqs.sha256(f)} != {orig[0]['sha256']}")
        out[s["id"]] = {"url": s["url"], "publisher": s["publisher"], "sha256": orig[0]["sha256"], "bytes": orig[0]["bytes"],
                        "fichero": str(f.relative_to(ROOT)) if f.is_relative_to(ROOT) else f.name}
    return out


def leer_mesas(ficheros: list[Path]) -> dict:
    """Lee los CSV por mesa de la Xunta (latin-1, «;», columnas de partido tras «Votos Candidaturas», fila «Total» por provincia).
    Devuelve {votos: {cusec: {censo, votantes, votos_candidaturas, votos}}, cera: {partido: n}, total: {partido: n}}.
    `total` es la suma de las filas «Total» (oficial, con CERA); falla si Σ mesas (con CERA) ≠ «Total» de su provincia, partido a partido."""
    votos: dict = {}
    cera: Counter = Counter()
    total: Counter = Counter()
    for f in ficheros:
        with open(f, encoding="latin-1", newline="") as fh:
            lector = csv.DictReader(fh, delimiter=";")
            campos = lector.fieldnames
            partidos = campos[campos.index("Votos Candidaturas") + 1:]
            suma: Counter = Counter()
            fila_total = None
            for r in lector:
                if r["Cód Cir"] == "Total":
                    if r["Cód Con"] or r["Mesa"] or fila_total is not None:
                        raise ValueError(f"fila Total mal formada en {f.name}")
                    fila_total = {p: int(r[p] or 0) for p in partidos}
                    continue
                m = MESA.match(r["Mesa"])
                if not m:
                    raise ValueError(f"mesa no identificable en {f.name}: {r['Mesa']!r}")
                v = {p: int(r[p] or 0) for p in partidos}
                cand = int(r["Votos Candidaturas"])
                if sum(v.values()) != cand:
                    raise ValueError(f"votos por candidatura no cuadran en {f.name} mesa {r['Mesa']}: {sum(v.values())} != {cand}")
                suma.update(v)
                if r["Cód Con"] == CERA_MUNICIPIO:
                    cera.update(v)
                    continue
                cusec = r["Cód Cir"].zfill(2) + r["Cód Con"].zfill(3) + m["d"] + m["s"]
                s = votos.setdefault(cusec, {"censo": 0, "votantes": 0, "votos_candidaturas": 0, "votos": Counter()})
                s["censo"] += int(r["Censo"])
                s["votantes"] += int(r["Votos Totais"])
                s["votos_candidaturas"] += cand
                s["votos"].update({p: n for p, n in v.items() if n})
            if fila_total is None:
                raise ValueError(f"sin fila Total en {f.name}")
            dif = {p: (suma[p], n) for p, n in fila_total.items() if suma[p] != n}
            if dif:
                raise ValueError(f"Σ mesas ≠ Total de la provincia en {f.name}: {dif}")
            total.update(fila_total)
    for s in votos.values():
        s["votos"] = dict(s["votos"])
    return {"votos": votos, "cera": dict(cera), "total": dict(total)}


def huella_calendario(raiz: Path = ROOT) -> str:
    """sha256 del calendario autonómico, que vive bajo motor/ (D-295, T-787)."""
    return eqs.sha256(raiz_motor(raiz) / ra.CALENDARIO)


def procesar(aut: str, a) -> dict:
    decl = declaracion(aut)
    ele = decl["election_date"][:7].replace("-", "")
    año = int(ele[:4])
    fuentes = verificar_fuentes(decl, a.fuente)
    datos = leer_mesas([a.fuente / "raw" / f"{i:03d}_{s['id']}.csv" for i, s in enumerate(decl["sources"])])
    votos = datos["votos"]
    oficial = {p: n - datos["cera"].get(p, 0) for p, n in datos["total"].items()}  # total oficial sin CERA
    total = {"votos_candidaturas": sum(oficial.values()), "votos": oficial}
    cal = [f for f in ra.leer_calendario()[aut] if f["mes"].replace("-", "") == ele]
    if len(cal) != 1 or cal[0].get("vigente") != "si":
        raise SystemExit(f"ELECCION_NO_VIGENTE {aut} {ele}")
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
    c["oficial"] = {"fuente": "fila «Total» de cada provincia de los CSV de la Xunta (Σ mesas = Total, exacto) menos las mesas «Residentes ausentes» (voto CERA)",
                    "votos_total_oficial_con_cera": sum(datos["total"].values()), "votos_cera_excluidos": sum(datos["cera"].values()),
                    "votos_total_oficial_sin_cera": total["votos_candidaturas"], "tolerancia": ra.TOPE_D17}
    c["distritos"] = len(red)
    c["cera_excluido"] = []
    c["campos_sin_dato_a_cero"] = {}
    c["aproximado_en_distrito"] = bool(geom_asignadas)
    c["nivel"] = "seccion"
    salida = a.salida / aut
    rh.escribir(salida / ele, aut, red)
    paquete_rel = str(a.fuente.relative_to(ROOT)) if a.fuente.is_relative_to(ROOT) else a.fuente.name
    man = {"schema": ra.SCHEMA, "comunidad": aut, "eleccion": ele, "territorio": aut, "run_m08": run,
           "composicion_ruta": ra.ruta_composicion(ruta_comp), "seccionado_historico": año, "peso": "poblacion (D-13)",
           "procedencia": "oficial",
           "fuentes": {"oficial": fuentes, "declaracion": {"ruta": decl["_ruta"], "sha256": eqs.sha256(ROOT / decl["_ruta"])},
                       "huellas_de_descarga": {"ruta": f"{paquete_rel}/manifest.json", "sha256": eqs.sha256(a.fuente / "manifest.json")},
                       "seccionado_2025": eqs.sha256(a.seccionado), "padron_65034": eqs.sha256(a.padron),
                       "composicion": eqs.sha256(ruta_comp),
                       "asignacion_por_geometria": {
                           "secciones": len(geom_asignadas), "habitantes": sum(pob.get(s, 0) for s, _ in geom_asignadas),
                           "metodo": "sección vigente ausente de la composición M06 → distrito de la unión de secciones conocidas más próxima; empate: mayor contacto"},
                       "calendario": huella_calendario(), "historicos": {str(año): eqs.sha256(z)}},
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
    ap.add_argument("--comunidad", required=True)
    ap.add_argument("--trabajo", type=Path, required=True)
    ap.add_argument("--fuente", type=Path, default=ROOT / PAQUETE)
    ap.add_argument("--seccionado", type=Path, default=ROOT / "motor/inputs/seccionado_2025.zip")
    ap.add_argument("--padron", type=Path, default=ROOT / "motor/inputs/65034.csv.zip")
    ap.add_argument("--salida", type=Path, default=ROOT / ra.SALIDA_VIGENTE)
    a = ap.parse_args(argv)
    return 0 if procesar(a.comunidad, a)["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
