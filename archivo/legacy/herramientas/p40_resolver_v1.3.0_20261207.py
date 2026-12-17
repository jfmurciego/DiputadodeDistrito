#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Resolutor de P40 Publicación (T-372, D-134): de los códigos de territorio a los runs de la 00 que se publican.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.3.0
CAMBIOS: 1.3.0 (T-758, D-292): un territorio aut solo se resuelve si sus votos reagregados (datos/resultados/doble_vuelta_autonomicas/<aut>/<AAAAMM>/MANIFEST.json) son del run que se publica: misma regla que `p75_doble_vuelta_r2.votos_aut` (run_m08 y sha256 de la composición del run). Sin votos: `P40_VOTOS_SIN_RUN`; de otro run o sha: `P40_VOTOS_OTRO_RUN`; un MANIFEST ilegible también falla cerrado. Corre en este resolutor, el primer paso de P40, antes de tocar R2 o el visor; lo ya publicado no se toca.
CAMBIOS: 1.2.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
NOMBRE DE VERSIÓN: Resolutor de P40 Publicación
FECHA: 2026-12-07
ESTADO: candidato
CAMBIOS 1.1.0 (T-379 3c-ii, opción A del Planificador del 20-11): cada territorio busca SOLO su registro del run
  (`resolver(root, run, territorio)`); en una campaña de P00 todos los territorios comparten run y su M08 lleva el espacio
  `campaign-<run>-<intento>--<hueco>--<territorio>`: el lote da entonces el par `<run>:<espacio>` (uno por territorio). Una 00 sin
  espacio da el run a secas, como en la 1.0.0.
CAMBIOS 1.2.0 (T-708): si un run MÁS NUEVO que el elegido es una 00 con mapa (M06 validado, cualquiera que sea su status) pero sin puerta 04, el resolutor PARA con
  `P40_PUERTA_04_PENDIENTE` y nombra el run, en vez de caer en uno más viejo y publicar mapas antiguos en silencio (simulación 47072121129).
  Los runs más nuevos sin M06 validado siguen saltándose como descartadas.
MOTIVO 1.2.0: T-708, aprobado por el propietario.
ANTERIOR (1.2.1): archivo/legacy/herramientas/p40_resolver_v1.2.1_20261207.py
ANTERIOR (1.1.0): archivo/legacy/herramientas/p40_resolver_v1.1.0_20261203.py
ANTERIOR (1.0.0): archivo/legacy/herramientas/p40_resolver_v1.0.0_20261121.py
CAMBIOS 1.0.0: fichero nuevo (T-372).
QUÉ HACE: `territorios --territorios aut01,nac42 [--root .]` toma, de cada territorio, la ÚLTIMA 00 completa (status SUCCESS) cuya puerta 04 está en
  verde en `motor/territorios/<id>/evidencia/ejecuciones_completas/<run>.json` (misma validación que `resolver_cadena_publicacion.py`; si fue «Reutilizar»
  se publica el run origen de la 04). Imprime un JSON con `production_run_ids` (separados por espacios; todo o nada: un territorio sin run válido
  rechaza el lote) y el detalle; `descartadas` lista, por territorio, las 00 más recientes que la elegida y se saltaron (con su motivo). Los errores salen por stderr (`::error::P40_…`) con rc 1; stdout solo lleva el resultado.
  No descarga ni exige artefactos de Actions: el M06 sale del blob del registro (D-133).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor"))
sys.path.insert(0, str(ROOT / "motor/herramientas"))

_TERR = re.compile(r"^[a-z0-9_]+$")
_CAMPANA = re.compile(r"^campaign-(?P<run>[0-9]+)-[1-9][0-9]*--(?P<hueco>[0-9]{2})--(?P<t>[a-z0-9_]+)$")


def elemento_lote(r: dict, territorio: str) -> str:
    """`<run>` (00 de siempre) o `<run>:<espacio>` si el M08 es de una campaña (espacio del mismo run y territorio)."""
    run, art = str(r["publish_run_id"]), str(r.get("m08_artifact") or "")
    base = f"ddd-state-{run}-M08-"
    ns = art[len(base):] if art.startswith(base) else ""
    m = _CAMPANA.match(ns)
    if not m:
        return run  # 00 de siempre: el run a secas, como en la 1.0.0
    if m.group("run") != run or m.group("t") != territorio or m.group("hueco") == "00":
        raise ValueError(f"P40_ESPACIO_DE_CAMPANA_AJENO: {territorio}: {art}")
    return f"{run}:{ns}"


def _candidatos(root: Path, territorio: str) -> list[str]:
    d = raiz_motor(root) / "territorios" / territorio / "evidencia" / "ejecuciones_completas"
    return sorted((p.stem for p in d.glob("*.json") if p.stem.isdigit()), key=int, reverse=True)


def _mapa_sin_puerta_04(root: Path, run: str, territorio: str) -> bool:
    """00 (SUCCESS o no) con M06 validado y sin puerta 04 validada: un producto más nuevo que aún no se puede publicar."""
    from resolver_cadena_publicacion import _fase, _validada
    try:
        rec = json.loads((raiz_motor(root) / "territorios" / territorio / "evidencia" / "ejecuciones_completas" / f"{run}.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    return _validada(_fase(rec, "02")) and not _validada(_fase(rec, "04"))  # sea cual sea el status: si hay mapa nuevo, no se cae al viejo


def ultima_valida(root: Path, territorio: str) -> dict:
    from resolver_cadena_publicacion import resolver
    vistos: list[str] = []
    descartadas: list[dict] = []
    for run in _candidatos(root, territorio):
        r = resolver(root, run, territorio)
        if r["status"] == "READY":
            r["descartadas"] = descartadas  # las 00 MÁS RECIENTES que la elegida y se saltaron (no se publican en silencio)
            return r
        if _mapa_sin_puerta_04(root, run, territorio):
            raise ValueError(f"P40_PUERTA_04_PENDIENTE: {territorio}: la 00 {run} es más nueva que la última con puerta 04 y su mapa"
                             f" no tiene resultados electorales; ejecuta la 03/04 sobre ese run antes de publicar")
        vistos.append(f"{run}:{'+'.join(r['reasons'])}")
        descartadas.append({"run": run, "motivo": "+".join(r["reasons"])})
    raise ValueError(f"P40_SIN_00_VALIDA: {territorio} no tiene ninguna 00 completa con la puerta 04 en verde"
                     + (f" (vistas: {', '.join(vistos[:3])})" if vistos else ""))


def comprobar_votos_aut(root: Path, t: str, run: str, politica: str = "error") -> str:
    """T-758 (D-292): '' si los votos del aut son del run `run` (o el territorio no es aut / no tiene autonómica vigente / no aplica); si no, el código del problema.
    Con `politica` «error» lanza ValueError (fallo cerrado); con «aviso» solo devuelve el código (la P40 lo publicaría sin doble vuelta, como en T-682)."""
    from ddd_core import territorio_ids as ids
    if ids.ambito(t) != "AUT":
        return ""
    import p75_doble_vuelta_r2 as p75
    if t in p75.NO_APLICA:
        return ""
    try:
        ele = p75.eleccion_vigente_aut(root, t)
        estado = p75.votos_aut(root, t, run, ele)[2] if ele else ""
    except (ValueError, KeyError, OSError, TypeError) as exc:  # MANIFEST, calendario o MANIFEST_RUNS ilegibles: fallo cerrado, nunca un valor por defecto
        estado = f"ILEGIBLE ({type(exc).__name__})"
    codigo = {"": "", "CUADRE_NO_OK": "", "SIN_VOTOS_AUTONOMICOS": "P40_VOTOS_SIN_RUN", "VOTOS_DE_OTRO_MAPA": "P40_VOTOS_OTRO_RUN"}.get(estado, "P40_VOTOS_ILEGIBLES")
    if codigo and politica == "error":
        raise ValueError(f"{codigo}: {t}: los votos reagregados no son del run {run} ({estado}); relanza P77 con ese run antes de publicar")
    return codigo


def territorios(root: Path, texto: str, politica_votos: str = "error") -> dict:
    from ddd_core import territorio_ids as ids
    pedido = [x for x in re.split(r"[,\s]+", (texto or "").strip().lower()) if x]
    if not pedido:
        raise ValueError("P40_TERRITORIOS_VACIO: indica códigos (p. ej. aut01,nac42)")
    sel: dict[str, dict] = {}
    for x in pedido:
        if not _TERR.match(x):
            raise ValueError(f"P40_TERRITORIO_INVALIDO: «{x}»")
        try:
            t = ids.resolver_id(x)
        except (ids.IdTerritorioDesconocido, ids.IdReservado) as exc:
            raise ValueError(f"P40_TERRITORIO_DESCONOCIDO: {x} ({exc})") from exc
        if ids.es_variante_350(t):
            raise ValueError(f"P40_VARIANTE_350_NO_SE_PUBLICA: {t}")
        sel[t] = ultima_valida(root, t)
        comprobar_votos_aut(root, t, str(sel[t]["publish_run_id"]), politica_votos)
    runs: list[str] = []
    for t, r in sel.items():
        e = elemento_lote(r, t)
        if e not in runs:
            runs.append(e)
    return {
        "production_run_ids": " ".join(runs),
        "territorios": [{"territory_id": t, "run_00": r["requested_run_id"], "publish_run_id": r["publish_run_id"],
                         "m08_artifact": r["m08_artifact"], "descartadas": r["descartadas"]}
                        for t, r in sorted(sel.items())],
    }


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("territorios", help="últimos runs 00 válidos de los territorios")
    t.add_argument("--root", default=".")
    t.add_argument("--territorios", required=True)
    a = ap.parse_args(argv)
    try:
        print(json.dumps(territorios(Path(a.root), a.territorios), ensure_ascii=False, sort_keys=True))
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
