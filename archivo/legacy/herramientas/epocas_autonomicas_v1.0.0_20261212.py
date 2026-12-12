#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Épocas del histórico autonómico: qué elección autonómica rige en cada época del histórico nacional.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-12 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: tema «histórico de autonómicas del ciclo anterior» (propietario, 12-12): las mismas cinco épocas que las generales
  (D-125: distritos con los datos de cada época). Antes de generar mapas hay que fijar, por comunidad y época, qué elección
  rige y si tiene voto por sección (D-113).
QUÉ HACE: lee `calendario_autonomicas.csv` y las fechas de `historico_epoca/contrato_AAAA_MM.json` y escribe
  `motor/configuracion/historico_epoca/epocas_autonomicas.csv`: por comunidad y época, la última elección con mes <= mes de la
  época (si coincide el mes, `coincide_mes=si`). `aplicable=si` solo con elección en alcance y voto por sección o por mesa
  (D-113: municipal o provincial = «sin datos por sección», nunca se reparten votos). No inventa fechas ni datos.
NO HACE: generar mapas, bajar fuentes ni publicar.
Uso: python motor/herramientas/epocas_autonomicas.py generar | comprobar
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CALENDARIO = ROOT / "motor/configuracion/calendario_autonomicas.csv"
EPOCAS = ROOT / "motor/configuracion/historico_epoca"
SALIDA = EPOCAS / "epocas_autonomicas.csv"
CAMPOS = ["epoca", "fecha_epoca", "comunidad", "eleccion", "en_alcance", "granularidad", "completitud",
          "coincide_mes", "aplicable", "motivo"]
POR_SECCION = {"por sección", "por mesa"}


def epocas() -> list[tuple[str, str]]:
    out = []
    for f in sorted(EPOCAS.glob("contrato_*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        out.append((d["eleccion"], d["fecha"]))
    return out


def construir() -> list[dict]:
    with CALENDARIO.open(encoding="utf-8") as fh:
        cal = list(csv.DictReader(fh))
    filas = []
    for epoca, fecha in epocas():
        for c in sorted({r["comunidad"] for r in cal}):
            previas = [r for r in cal if r["comunidad"] == c and r["mes"] <= epoca]
            if not previas:
                filas.append(dict(epoca=epoca, fecha_epoca=fecha, comunidad=c, eleccion="", en_alcance="", granularidad="",
                                  completitud="", coincide_mes="no", aplicable="no", motivo="sin elección anterior en el calendario"))
                continue
            r = max(previas, key=lambda x: x["mes"])
            alcance = r["en_alcance"].startswith("si")
            seccion = r["granularidad"] in POR_SECCION and r["completitud"] == "completos"
            motivo = ("" if alcance and seccion else
                      "fuera de alcance (previa a 2011)" if not alcance else
                      f"sin datos por sección ({r['granularidad']}, {r['completitud']}; D-113)")
            filas.append(dict(epoca=epoca, fecha_epoca=fecha, comunidad=c, eleccion=r["mes"],
                              en_alcance="si" if alcance else "no", granularidad=r["granularidad"],
                              completitud=r["completitud"], coincide_mes="si" if r["mes"] == epoca else "no",
                              aplicable="si" if alcance and seccion else "no", motivo=motivo))
    return filas


def texto(filas: list[dict]) -> str:
    import io
    b = io.StringIO()
    w = csv.DictWriter(b, CAMPOS, lineterminator="\n")
    w.writeheader()
    w.writerows(filas)
    return b.getvalue()


def main(argv: list[str]) -> int:
    modo = argv[1] if len(argv) > 1 else ""
    t = texto(construir())
    if modo == "generar":
        SALIDA.write_text(t, encoding="utf-8")
        print(f"escrito {SALIDA.relative_to(ROOT)}")
        return 0
    if modo == "comprobar":
        ok = SALIDA.exists() and SALIDA.read_text(encoding="utf-8") == t
        print("OK" if ok else "DESACTUALIZADO: ejecuta generar")
        return 0 if ok else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
