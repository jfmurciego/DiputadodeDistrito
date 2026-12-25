#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Votos por época de una comunidad autónoma: M07/M08 y puerta sobre el M06 de su época (piloto: Castilla y León 2019-11).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-17 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: histórico de autonómicas del ciclo anterior (propietario): tras M01-M06 por época (`materializar_epoca_autonomica.py`) faltan los
  votos de la autonómica vigente en esa época, agregados a los distritos de la época (como `contrato_historico_epoca.electoral` en las generales).
QUÉ HACE: `electoral` toma las secciones de la autonómica del contrato por época (`votos.sekzioa`, una por provincia; R2 antes que el sitio,
  con el sha256 del MANIFEST del paso B, como `historico_autonomico._bajar_obs`), reparte con los donantes de la época los votos de secciones
  que no están en el seccionado de la época (T-780), escribe el paquete M07 autonómico (`historico_autonomico.escribir_paquete`), ejecuta
  M07 y M08 sobre el M06 de la época y emite la PUERTA: M07 PASS (votos sin asignar ≤ 0,1 %) y tantos distritos en M08 como K oficial.
NO HACE: publicar, escribir en R2 ni en el repositorio; no contrasta con el BOE (no existe para autonómicas): el contraste es K y la
  reconciliación de M07. Solo comunidades LISTA del contrato por época.
Uso: python motor/herramientas/electoral_epoca_autonomica.py --epoca 2019-11 --comunidad aut07 --fuentes DIR --salida DIR
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
sys.path.insert(0, str(ROOT / "motor"))
import contrato_epoca_autonomica as cea  # noqa: E402
import contrato_historico_epoca as ch  # noqa: E402
import materializar_epoca_autonomica as mea  # noqa: E402
from herramientas.rutas_logicas import raiz_motor  # noqa: E402

ErrorContrato = ch.ErrorContrato
PASS = {"PASS", "PASS_WITH_DECLARED_EXCEPTIONS"}
MAX_PERDIDOS = 0.001  # ficha 2026-11-14: votos sin asignar ≤ 0,1 % (como historico_campana.MAX_PERDIDOS)


def manifiesto_del_paso_b(ele: str, rutas: list[str], root: Path = ROOT) -> dict:
    """MANIFEST del paso B de la elección `ele` (AAAAMM) que fija el sha256 de TODAS las rutas sekzioa pedidas."""
    base = root / "datos/resultados/historico/autonomicas"
    for f in sorted(base.glob(f"*/{ele}/MANIFEST.json")):
        m = json.loads(f.read_text(encoding="utf-8"))
        obs = m.get("fuentes", {}).get("observatorio", {})
        if rutas and all(r in obs for r in rutas):
            return m
    raise ErrorContrato(f"SIN_MANIFEST_PASO_B {ele}: ningún MANIFEST fija {rutas[:2]}…")


def puerta(com: str, epoca: str, k: int, rec: dict, distritos_m08: int) -> dict:
    perdidos, fuente = rec.get("ddd_unassigned_votes"), rec.get("source_votes")
    pct = perdidos / fuente if isinstance(perdidos, int) and isinstance(fuente, int) and fuente > 0 else None
    m07_ok = rec.get("status") in PASS and pct is not None and pct <= MAX_PERDIDOS
    out = {"comunidad": com, "epoca": epoca, "mapa": "epoca", "m07": rec.get("status"), "perdidos": perdidos,
           "perdidos_pct": pct, "tope_perdidos": MAX_PERDIDOS, "K_oficial": k, "distritos_m08": distritos_m08,
           "escanos_ok": distritos_m08 == k}
    return {**out, "estado": "PASS" if m07_ok and out["escanos_ok"] else "FAIL"}


def electoral(epoca: str, com: str, fuentes: Path, salida: Path, root: Path = ROOT) -> int:
    import equivalencia_seccionados as eqs
    import fuente_nazioenbehatokia as fnb
    import historico_autonomico as ha
    import historico_m07m08 as hm
    import reagregacion_historico as rh
    from ddd_core.config import load_params_yaml
    aut_c = json.loads((cea.SALIDA_DIR / f"contrato_{epoca.replace('-', '_')}.json").read_text(encoding="utf-8"))
    aut = aut_c["comunidades"].get(com)
    if aut is None or aut["estado"] != "LISTA":
        raise ErrorContrato(f"COMUNIDAD_NO_LISTA {com} {epoca}: {(aut or {}).get('estado')}")
    ele = aut["eleccion_autonomica"].replace("-", "")
    rutas = list(aut["votos"]["sekzioa"])
    man = manifiesto_del_paso_b(ele, rutas, root)
    fecha = next(e["fecha"] for e in ha.elecciones(com, root) if e["eleccion"] == ele)
    nac = json.loads((raiz_motor(root) / ch.DIR_CONTRATOS / f"contrato_{epoca.replace('-', '_')}.json").read_text(encoding="utf-8"))
    rn = mea.run_name(com, epoca)
    params = raiz_motor(root) / f"territorios/{com}/config/{rn}.yaml"
    m06 = load_params_yaml(str(params))["modulos"]["modulo_06_consolidar_distritos"]
    trabajo = raiz_motor(root) / f"territorios/{com}/.cache/ddd/historico_epoca/{rn}/m07"
    trabajo.mkdir(parents=True, exist_ok=True)
    provs = sorted(aut["cuota"])
    sec, huellas = {}, {}
    for ruta in rutas:
        f = ha._bajar_obs(ruta, trabajo / "obs" / ruta, man["fuentes"]["observatorio"][ruta])
        huellas[ruta] = eqs.sha256(f)
        v = fnb.leer_provincia(json.loads(f.read_text(encoding="utf-8")))
        sec.update({s: {"votos": r["votos"], **{k: int(r[k]) for k in rh.CAMPOS}} for s, r in v.items()})
    with open(m06["out_composition_csv"], encoding="utf-8", newline="") as fh:
        filas = list(csv.DictReader(fh))
    campo_s = next(k for k in filas[0] if k in (m06["id_field"], "CUSEC_KEY", "section_id"))
    asign = {r[campo_s]: str(r[m06["district_field"]]) for r in filas}
    informe_votos = None
    candidatas = sorted(s for s, r in sec.items() if s.isdigit() and s[:2] in provs and s not in asign and sum(r["votos"].values()) > 0)
    if candidatas:  # secciones con votos que no están en el seccionado de la época: donantes más cercanos (T-780)
        secc = ch._fuente(fuentes, nac["seccionado"]["fichero"], nac["seccionado"]["sha256"])
        candidatas = [s for s in candidatas if s not in ch._secciones_seccionado(secc, None)]
        if candidatas:
            don = ch._donantes_del_dir(epoca, fuentes, root)
            donantes = [(d["anio"], (lambda ruta=d["ruta"]: ch._geometrias_plano(ruta))) for d in don]
            sec, informe_votos = ch.repartir_votos_sin_geometria(sec, candidatas, ch._geometrias_plano(secc), donantes, set(asign),
                                                                 {d["anio"]: d["sha256"] for d in don}, tuple(rh.CAMPOS))
    paq = trabajo / "paquete"
    ha.escribir_paquete(paq, com, ele, fecha, {s: r for s, r in sec.items() if s.isdigit()},
                        {"observatorio": huellas, "calendario": eqs.sha256(raiz_motor(root) / ha.CALENDARIO)})
    pm = ch._m07_params(com, trabajo, m06, paq / "contrato.json")
    hm.ejecutar("07_agregar_resultados_electorales.py", pm)
    hm.ejecutar("08_integrar_resultados.py", pm)
    rec = json.loads((trabajo / "m07_reconciliacion.json").read_text(encoding="utf-8"))
    resumen = hm.leer_resumen(trabajo / "m07_resumen_electoral.csv")
    pu = puerta(com, epoca, int(aut["K"]), rec, len(resumen))
    dest = salida / epoca / com
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy(trabajo / "m07_resumen_electoral.csv", dest / "resumen_electoral.csv")
    shutil.copy(trabajo / "m07_resultados_partido.csv", dest / "resultados_partido.csv")
    (dest / "reconciliacion.json").write_text(json.dumps(
        {**{k: rec.get(k) for k in ("status", "source_votes", "incorporated_votes", "ddd_unassigned_votes", "ddd_loss_ratio", "errors", "warnings")},
         **({"votos_sin_geometria": informe_votos} if informe_votos else {})}, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    ch.escribir_json(salida / f"PUERTA_{com}_{epoca.replace('-', '_')}.json", pu)
    ch.escribir_json(dest / "MANIFEST.json", {
        "schema": "ddd.historico-epoca-autonomica/1.0", "comunidad": com, "epoca": epoca, "eleccion_autonomica": aut["eleccion_autonomica"],
        "K": aut["K"], "observatorio": huellas, "m06_distritos_sha256": ch.sha256(Path(m06["out_district_geojson"])),
        "ganadores": {d: r["winner_party"] for d, r in sorted(resumen.items())}, "puerta": pu["estado"]})
    print(json.dumps(pu, ensure_ascii=False), flush=True)
    return 0 if pu["estado"] == "PASS" else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--epoca", required=True)
    ap.add_argument("--comunidad", required=True)
    ap.add_argument("--fuentes", type=Path, required=True)
    ap.add_argument("--salida", type=Path, required=True)
    a = ap.parse_args(argv)
    return electoral(a.epoca, a.comunidad, a.fuentes, a.salida)


if __name__ == "__main__":
    sys.exit(main())
