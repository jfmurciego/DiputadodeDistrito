#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reagregación de las autonómicas de Cataluña desde el fichero OFICIAL de resultados definitivos por mesa de la Generalitat (T-651, D-259).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.0 · FECHA: 2026-12-08 · ESTADO: candidato
CAMBIOS: 1.1.0 (T-773): el seccionado INE se baja con `ra.bajar_seccionado_ine` (R2 primero con sha de fuentes_r2.json; el sitio solo con ese sha256), no con `ra.bajar` sin huella.
CAMBIOS: 1.0.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: archivo/legacy/herramientas/reagregacion_autonomicas_gencat_v1.0.1_20261208.py
MOTIVO: T-651 (D-259). Los votos por sección de aut09 salían del Observatorio (`rol: secundaria`) aunque la declaración
  motor/territorios/aut09/config/elecciones/cataluna_parlament_2024_vigente.yaml fija como fuente el CSV `epc_2024.csv` (espejo de GitHub
  fijado a commit, `expected_sha256`). D-259: el espejo cuenta como oficial si su huella es la del original; el original lo publica la
  Generalitat en https://www.gencat.cat/eleccions/resultatsparlament2024/descarregues/epc_2024.csv («Resultados definitivos» de su página
  de descargas; ruta tomada de su getConfig.json).
QUÉ HACE: fuera de línea (no lanza ni publica). Como `reagregacion_autonomicas.py --mapa-vigente` (mismo seccionado histórico, misma
  equivalencia a las secciones vigentes, peso por población, composición del run M08 vigente y mayor resto) pero con los votos del CSV
  por mesa: (1) baja el original de la Generalitat y el espejo declarado; exige que ambos tengan la misma huella sha256 y la del
  `expected_sha256` de la declaración (si no, HUELLA_ORIGINAL_DISTINTA y no escribe nada); (2) filas `ME` (mesa) → sección (provincia +
  municipio + distrito + sección); las de municipio 998 (voto CERA) se excluyen como en el total autonómico sin CERA; (3) comprueba los
  controles oficiales de la declaración (`verification`: votantes, votos a candidaturas, mesas, secciones, CERA y total por partido);
  (4) el cuadre final es `cuadre_autonomico`: Σ distritos + perdido = Σ fuente exacto y fuente frente al total oficial declarado sin CERA
  dentro de TOPE_D17 (0,005); (5) escribe `<salida>/aut09/<AAAAMM>/` y el MANIFEST con `procedencia: "oficial"`.
  Siglas: las de la tabla aprobada de T-421 (SIGLAS: «CAT-JUNTS+» → «JUNTS+», «F.N.C» → «F.N.C.»); el resto, tal cual.
Uso: python motor/herramientas/reagregacion_autonomicas_gencat.py --trabajo DIR [--comunidad aut09]
"""
from __future__ import annotations

import argparse
import csv
import io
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
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)

ORIGINAL = "https://www.gencat.cat/eleccions/resultatsparlament2024/descarregues/epc_2024.csv"
SIGLAS = {"CAT-JUNTS+": "JUNTS+", "F.N.C": "F.N.C."}  # las de T-421 (alias y bloques aprobados); el resto coincide
CERA_MUNICIPIO = "998"
NO_PARTIDO = {"Vots nuls", "Vots en blanc", "Vots a candidatures", "Vots vàlids"}


def bajar_seccionado(año, z: Path, cp=None, indice: Path | None = None) -> Path:
    """T-773: seccionado INE de la elección (caché si ya está): R2 primero con el sha256 de fuentes_r2.json, el sitio solo con ese sha256."""
    if not z.exists():
        ra.bajar_seccionado_ine(año, z, cp, indice)
    return z


def declaracion(aut: str, raiz: Path = ROOT) -> dict:
    import yaml
    (p,) = sorted((raiz_motor(raiz) / "territorios" / aut / "config" / "elecciones").glob("*_vigente.yaml"))
    return yaml.safe_load(p.read_text(encoding="utf-8")) | {"_ruta": str(p.relative_to(raiz))}


def verificar_huellas(original: bytes, espejo: bytes, esperada: str) -> str:
    """sha256 común del original, del espejo y de `expected_sha256`; si no coinciden, HUELLA_ORIGINAL_DISTINTA."""
    o, e = ra.sha(original), ra.sha(espejo)
    if not (o == e == esperada):
        raise SystemExit(f"HUELLA_ORIGINAL_DISTINTA original={o} espejo={e} declarada={esperada}")
    return o


def _entero(x) -> int:
    x = (x or "").strip()
    return int(x) if x else 0


def leer_mesas(crudo: bytes, verificacion: dict | None = None) -> dict:
    """Lee epc_2024.csv («;», CRLF, UTF-8). Devuelve {votos: {cusec: {censo, votantes, votos_candidaturas, votos}}, cera: {partido: n},
    total: {partido: n} (con CERA), mesas, secciones, votantes, cera_filas}. Con `verificacion` (de la declaración) falla si algo no cuadra."""
    texto = crudo.decode("utf-8-sig")
    lector = csv.DictReader(io.StringIO(texto, newline=""), delimiter=";")
    campos = lector.fieldnames
    partidos = {c: c.strip()[len("Vots "):].strip() for c in campos if c.strip().startswith("Vots ") and c.strip() not in NO_PARTIDO}
    votos: dict = {}
    cera: Counter = Counter()
    total: Counter = Counter()
    mesas = votantes = cera_filas = 0
    for r in lector:
        if (r["Nivell"] or "").strip() != "ME":
            continue
        v = {p: _entero(r[c]) for c, p in partidos.items()}
        cand = _entero(r["Vots a candidatures"])
        if sum(v.values()) != cand:
            raise ValueError(f"votos por candidatura no cuadran en la mesa {r['Codi municipi']}/{r['Districte']}/{r['Secció']}/{r['Mesa']}")
        total.update(v)
        votantes += _entero(r["Votants"])
        if r["Codi municipi"].strip().zfill(3) == CERA_MUNICIPIO:
            cera.update(v)
            cera_filas += 1
            continue
        mesas += 1
        cusec = r["Codi circumscripció"].strip().zfill(2) + r["Codi municipi"].strip().zfill(3) + r["Districte"].strip().zfill(2) + r["Secció"].strip().zfill(3)
        if len(cusec) != 10:
            raise ValueError(f"CUSEC inválido: {cusec}")
        s = votos.setdefault(cusec, {"censo": 0, "votantes": 0, "votos_candidaturas": 0, "votos": Counter()})
        s["censo"] += _entero(r["Cens electoral"])
        s["votantes"] += _entero(r["Votants"])
        s["votos_candidaturas"] += cand
        s["votos"].update({p: n for p, n in v.items() if n})
    for s in votos.values():
        s["votos"] = dict(s["votos"])
    out = {"votos": votos, "cera": dict(cera), "total": dict(total), "mesas": mesas, "secciones": len(votos),
           "votantes": votantes, "cera_filas": cera_filas}
    if verificacion:
        controles = {
            "official_voters": votantes == int(verificacion["official_voters"]),
            "official_candidate_votes": sum(total.values()) == int(verificacion["official_candidate_votes"]),
            "expected_polling_stations": mesas == int(verificacion["expected_polling_stations"]),
            "expected_sections": len(votos) == int(verificacion["expected_sections"]),
            "expected_cera_rows": cera_filas == int(verificacion["expected_cera_rows"]),
            "expected_cera_candidate_votes": sum(cera.values()) == int(verificacion["expected_cera_candidate_votes"]),
            "official_party_totals": dict(total) == {str(k): int(x) for k, x in verificacion["official_party_totals"].items()},
        }
        if not all(controles.values()):
            raise ValueError(f"el CSV no reconcilia con los controles oficiales: {controles}")
    return out


def procesar(aut: str, a) -> dict:
    decl = declaracion(aut)
    ele = decl["election_date"][:7].replace("-", "")
    año = int(ele[:4])
    (fuente,) = decl["sources"]
    original = ra.bajar(ORIGINAL, a.trabajo / "oficial" / "epc_2024_gencat.csv")
    espejo = ra.bajar(fuente["url"], a.trabajo / "oficial" / "epc_2024_espejo.csv")
    huella = verificar_huellas(original, espejo, fuente["expected_sha256"])
    datos = leer_mesas(original, decl["verification"])
    votos = {k: {**s, "votos": {SIGLAS.get(p, p): n for p, n in s["votos"].items()}} for k, s in datos["votos"].items()}
    oficial = {}
    for p, n in datos["total"].items():
        oficial[SIGLAS.get(p, p)] = n - datos["cera"].get(p, 0)
    total = {"votos_candidaturas": sum(oficial.values()), "votos": oficial}
    cal = [f for f in ra.leer_calendario()[aut] if f["mes"].replace("-", "") == ele]
    if len(cal) != 1 or cal[0].get("vigente") != "si":
        raise SystemExit(f"ELECCION_NO_VIGENTE {aut} {ele}")
    z = a.trabajo / "historicos" / f"seccionado_{año}.zip"
    bajar_seccionado(año, z)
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
    c["oficial"] = {"fuente": "controles oficiales de la declaración (`verification.official_party_totals`, = Σ de todas las mesas del CSV oficial) menos las filas de municipio 998 (voto CERA)",
                    "votos_total_oficial_con_cera": sum(datos["total"].values()), "votos_cera_excluidos": sum(datos["cera"].values()),
                    "votos_total_oficial_sin_cera": total["votos_candidaturas"], "tolerancia": ra.TOPE_D17}
    c["distritos"] = len(red)
    c["cera_excluido"] = []
    c["campos_sin_dato_a_cero"] = {}
    c["aproximado_en_distrito"] = bool(geom_asignadas)
    c["nivel"] = "seccion"
    salida = a.salida / aut
    rh.escribir(salida / ele, aut, red)
    man = {"schema": ra.SCHEMA, "comunidad": aut, "eleccion": ele, "territorio": aut, "run_m08": run,
           "composicion_ruta": str(ruta_comp.relative_to(ROOT)), "seccionado_historico": año, "peso": "poblacion (D-13)",
           "procedencia": "oficial",
           "fuentes": {"oficial": {"epc_2024.csv": {"url": ORIGINAL, "publisher": "Generalitat de Catalunya", "sha256": huella, "bytes": len(original)}},
                       "espejo": {"epc_2024.csv": {"url": fuente["url"], "sha256": ra.sha(espejo), "igual_al_original": True}},
                       "declaracion": {"ruta": decl["_ruta"], "sha256": eqs.sha256(ROOT / decl["_ruta"])},
                       "siglas": SIGLAS,
                       "seccionado_2025": eqs.sha256(a.seccionado), "padron_65034": eqs.sha256(a.padron),
                       "composicion": eqs.sha256(ruta_comp),
                       "asignacion_por_geometria": {
                           "secciones": len(geom_asignadas), "habitantes": sum(pob.get(s, 0) for s, _ in geom_asignadas),
                           "metodo": "sección vigente ausente de la composición M06 → distrito de la unión de secciones conocidas más próxima; empate: mayor contacto"},
                       "calendario": eqs.sha256(ROOT / ra.CALENDARIO), "historicos": {str(año): eqs.sha256(z)}},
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
    ap.add_argument("--comunidad", default="aut09")
    ap.add_argument("--trabajo", type=Path, required=True)
    ap.add_argument("--seccionado", type=Path, default=ROOT / "motor/inputs/seccionado_2025.zip")
    ap.add_argument("--padron", type=Path, default=ROOT / "motor/inputs/65034.csv.zip")
    ap.add_argument("--salida", type=Path, default=ROOT / ra.SALIDA_VIGENTE)
    a = ap.parse_args(argv)
    return 0 if procesar(a.comunidad, a)["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
