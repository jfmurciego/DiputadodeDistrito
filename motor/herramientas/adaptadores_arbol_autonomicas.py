#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Vía de ÁRBOL de la P77 para aut03 (Asturias), aut08 (Castilla-La Mancha) y aut14 (Murcia): votos de la doble vuelta desde fuentes versionadas.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-12 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: T-785. aut03, aut08 y aut14 tienen adaptador (SADEI, copia archivada de la Junta, CREM) y fuente versionada en `datos/fuentes/`, pero la P77 no
  sabía regenerarlas sobre un run nuevo (`VIA_NO_SOPORTADA`); sus MANIFEST se habían compuesto a mano en varios pasos (adaptador → `doble_vuelta_votos_aut`
  → `procedencia`, total oficial y excepción del CERA editados). Aquí es una sola función, sin editar nada a mano.
QUÉ HACE: `construir(aut, run, salida, raiz)` ejecuta el adaptador de la comunidad sobre su fuente (sha256 verificado), lleva sus votos a los distritos de la
  composición del run con `doble_vuelta_votos_aut.construir` (mismo reparto, mismo mayor resto) y escribe `<salida>/<aut>/202305/` y, solo si la elección pasa `evaluar_eleccion`,
  el MANIFEST de comunidad (`manifest_comunidad`; aut08 y aut14 llevan además `cuadre.sin_cuadre_oficial` {motivo} (decisión del propietario 11-12, opción A: se publican marcadas con su hueco, sin relajar D-17); aut08 y aut14 no lo pasan hoy: sin total oficial independiente, y en aut14 2,2 % sin desglosar). `procedencia` es oficial (SADEI, CREM) o archivo (aut08, D-257 a); en aut03 el total oficial sale de la fila ASTURIAS
  de SADEI y la excepción del CERA cita la decisión del propietario del 05-12.
NO HACE: descargar, lanzar ni publicar. aut09 (Generalitat) y aut11 (sin fuente) no están aquí.
Uso: python motor/herramientas/adaptadores_arbol_autonomicas.py --aut aut03 --run 47542153579 --salida DIR
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(ROOT / "motor"))
import adaptador_clm_2023 as clm  # noqa: E402
import adaptador_crem_murcia_2023 as crem  # noqa: E402
import adaptador_sadei_asturias_2023 as sadei  # noqa: E402
import doble_vuelta_votos_aut as dvv  # noqa: E402

ELECCION = "202305"
ARBOL = ("aut03", "aut08", "aut14")
SADEI_CSV = "datos/fuentes/sadei_asturias_2023/190426_votos_2023.csv"
CREM_DIR = "datos/fuentes/crem_murcia_2023"
EXCEPCION_CERA_ASTURIAS = {
    "condiciones": ["exclusion_documentada", "no_negativo", "participacion_menor_que_mesas"],
    "referencia": "decisión del propietario 05-12, aceptar Asturias sin la evidencia del CERA (documentacion/registro/2026-12-05_coordinador-estado-lecciones.md, PR #1349)"}


def _adaptar(aut: str, tmp: Path, raiz: Path) -> tuple[Path, str, dict]:
    """(entrada, nivel, MANIFEST del adaptador) de la comunidad."""
    if aut == "aut03":
        m = sadei.construir(raiz / SADEI_CSV, tmp, raiz)
        return tmp / "municipios.csv", "municipio", m
    if aut == "aut14":
        m = crem.construir(raiz / CREM_DIR / "sec54.csv", raiz / CREM_DIR / "sec55.csv", tmp, raiz)
        return tmp / "secciones.csv", "seccion", m
    if aut == "aut08":
        m = clm.construir(tmp, raiz)
        return tmp / "municipios.csv", "municipio", m
    raise ValueError(f"COMUNIDAD_SIN_VIA_DE_ARBOL {aut}: solo {', '.join(ARBOL)}")


def _miles(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _sin_cuadre_oficial(aut: str, m: dict) -> dict | None:
    """Hueco declarado de las comunidades que no pasan `evaluar_eleccion` (decisión del propietario, opción A): motivo con cifras del propio MANIFEST."""
    f = m["cuadre"]["fuera_de_distritos"]
    if aut == "aut14":
        otros, total = f["otros_votos"], f["votos_a_candidaturas"]
        pct = f"{100 * otros / total:.1f}".replace(".", ",")
        return {"motivo": f"{pct} % de los votos ({_miles(otros)} de {_miles(total)}) sin desglosar en la fuente oficial", "votos_sin_desglosar": otros}
    if aut == "aut08":
        return {"motivo": "sin total oficial independiente con el que contrastar los votos (copia de archivo del fichero de la Junta)"}
    return None


def construir(aut: str, run: str, salida: Path, raiz: Path = ROOT) -> dict:
    """Escribe `<salida>/<aut>/202305/` y su MANIFEST de comunidad; devuelve el MANIFEST de la elección. Falla (ValueError) si la fuente no cuadra."""
    with tempfile.TemporaryDirectory() as t:
        entrada, nivel, j = _adaptar(aut, Path(t), raiz)
        fu = j.get("fuentes") or ({"fuente": j["fuente"]} if "fuente" in j else None)
        fuera = {k: j[k] for k in ("otros_votos", "cera_votos_a_candidaturas_excluidos", "votos_ausentes_no_repartidos", "votos_a_candidaturas") if k in j}
        carpeta = salida / aut / ELECCION
        m = dvv.construir(aut, ELECCION, str(run), entrada, nivel, carpeta, fu, fuera, raiz)
    m["procedencia"] = "archivo" if aut == "aut08" else "oficial"
    sc = _sin_cuadre_oficial(aut, m)
    if sc:
        m["cuadre"]["sin_cuadre_oficial"] = sc
    if aut == "aut03":
        m["cuadre"]["total_oficial"] = sum(j["total_oficial"].values())
        m["cuadre"]["total_oficial_fuente"] = {"fichero": SADEI_CSV, "sha256": j["fuente"]["sha256"]}
        m["cuadre"]["excepcion_cera"] = EXCEPCION_CERA_ASTURIAS
    (carpeta / "MANIFEST.json").write_text(json.dumps(m, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    com = dvv.manifest_comunidad(salida / aut, raiz)
    if not com["no_cuadran"]:  # como lo publicado: sin MANIFEST de comunidad mientras la elección no pase `evaluar_eleccion` (D-17/D-274); no se fuerza
        (salida / aut / "MANIFEST.json").write_text(json.dumps(com, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return m


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--aut", required=True, choices=ARBOL)
    ap.add_argument("--run", required=True)
    ap.add_argument("--salida", required=True, type=Path)
    a = ap.parse_args(argv)
    m = construir(a.aut, a.run, a.salida)
    print(a.aut, m["cuadre"]["ok"], m["cuadre"]["votos_salida"])
    return 0 if m["cuadre"]["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
