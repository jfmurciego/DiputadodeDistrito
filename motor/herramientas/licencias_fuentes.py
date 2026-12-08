#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Licencia de cada fuente del índice de ARC-E (E-8, T-530).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.1 · FECHA: 2026-12-01 · ESTADO: candidato
CAMBIOS: 1.1.1 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/herramientas/licencias_fuentes_v1.1.0_20261207.py
CAMBIOS: 1.1.0 (T-605): regla del Callejero del Censo Electoral del INE (aviso legal: reutilización citando la fuente), acreditada en archivo/docs/ESTUDIOS/T482_BUSCA_TU_DISTRITO/LICENCIA_INE.md. 1.0.0: fichero nuevo.
MOTIVO: las 651 fuentes de motor/orchestracion/fuentes_r2.json no llevaban licencia. Una licencia no se escribe de memoria:
  cada regla cita el fichero del repositorio donde consta y la frase que lo prueba; si esa frase ya no está en el fichero,
  la comprobación falla. Lo que ninguna regla acredita queda «sin acreditar» (y se cuenta aparte), nunca se rellena.
ANTERIOR (1.1.0): archivo/legacy/herramientas/licencias_fuentes_v1.0.0_20261201.py
QUÉ HACE: asigna a cada entrada de `fuentes` el campo `licencia` = {estado, texto, fuente} (acreditada) o
  {estado: «sin acreditar», motivo}. Reglas por origen_url:
  - Ministerio del Interior (Infoelectoral): `license` de motor/configuracion/contratos_infoelectoral.yaml.
  - INE, cartografía de secciones (`seccionado_<año>.zip`): tabla de licencias de datos/fuentes/observatorio_autonomicas/iturriak.html.
  - Xunta de Galicia (abertos.xunta.gal): fila «Comunidades autónomas» de esa misma tabla.
  - Todo lo demás (625 piezas del Observatorio, tablas estadísticas del INE): sin acreditar.
  No consulta la red: acredita lo que consta en el repositorio, no lo que diga hoy el proveedor (eso lo cubre el inventario).
USO: python motor/herramientas/licencias_fuentes.py [--comprobar] [--indice RUTA] [--raiz DIR]
  sin opciones: escribe `licencia` en el índice; --comprobar: sale con 1 si el índice no coincide o una frase de acreditación ya no consta.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
import sys as _sys_t754  # noqa: E402
from pathlib import Path as _Path_t754  # noqa: E402
if str(_Path_t754(__file__).resolve().parents[1]) not in _sys_t754.path:  # T-754: los paquetes viven en motor/
    _sys_t754.path.insert(0, str(_Path_t754(__file__).resolve().parents[1]))
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)

ROOT = Path(__file__).resolve().parents[2]
INDICE = "motor/orchestracion/fuentes_r2.json"
TABLA = "datos/fuentes/observatorio_autonomicas/iturriak.html"
CONTRATOS = "configuracion/contratos_infoelectoral.yaml"
SIN_ACREDITAR = "sin acreditar"
ACREDITADA = "acreditada"

# (patrón de origen_url, texto de la licencia, fichero que la acredita, frases que deben constar en él)
REGLAS = (
    (r"^https://infoelectoral\.interior\.gob\.es/",
     "CC BY 4.0 (datos.gob.es); cita obligatoria: «Origen de los datos: Ministerio del Interior»", CONTRATOS,
     ("license: 'CC BY 4.0 (datos.gob.es); cita obligatoria: «Origen de los datos: Ministerio del Interior»'",)),
    (r"^https://www\.ine\.es/prodyser/cartografia/seccionado_\d{4}\.zip$",
     "CC BY 4.0", TABLA, ("Cartografía digitalizada de secciones censales", "CC BY 4.0")),
    (r"^https://www\.ine\.es/prodyser/callejero/caj_esp/caj_esp_\d{6}\.zip$",
     "Reutilización citando la fuente: «Elaboración propia con datos extraídos del sitio web del INE: www.ine.es» (aviso legal del INE)",
     "archivo/docs/ESTUDIOS/T482_BUSCA_TU_DISTRITO/LICENCIA_INE.md",
     ("Elaboración propia con datos extraídos del sitio web del INE: www.ine.es", "Debe citarse la fuente de la información objeto de reutilización")),
    (r"^https://abertos\.xunta\.gal/",
     "Reutilización citando la fuente (datos abiertos de cada comunidad)", TABLA,
     ("Comunidades autónomas", "Reutilización citando la fuente (datos abiertos de cada comunidad)")),
)
MOTIVO = "no consta licencia en el repositorio; pedirla al proveedor (el inventario no la inventa)"


def licencia_de(origen_url: str) -> dict:
    for patron, texto, fuente, _ in REGLAS:
        if re.search(patron, origen_url or ""):
            return {"estado": ACREDITADA, "texto": texto, "fuente": fuente}
    return {"estado": SIN_ACREDITAR, "motivo": MOTIVO}


def aplicar(datos: dict) -> dict:
    for ficha in datos["fuentes"].values():
        ficha["licencia"] = licencia_de(ficha.get("origen_url"))
    return datos


def resumen(datos: dict) -> dict:
    est = [f.get("licencia", {}).get("estado") for f in datos["fuentes"].values()]
    return {"fuentes": len(est), "acreditadas": est.count(ACREDITADA), "sin_acreditar": est.count(SIN_ACREDITAR),
            "sin_campo": len(est) - est.count(ACREDITADA) - est.count(SIN_ACREDITAR)}


def evidencias(raiz: Path) -> list[str]:
    """Reglas cuya frase de acreditación ya no consta en su fichero."""
    fallos = []
    for _, _, fuente, frases in REGLAS:
        ruta = (raiz_motor(raiz) if fuente == CONTRATOS else raiz) / fuente  # T-754: CONTRATOS vive en motor/
        texto = ruta.read_text(encoding="utf-8") if ruta.exists() else ""
        for f in frases:
            if f not in texto:
                fallos.append(f"{fuente}: ya no consta «{f}»")
    return fallos


def serializar(datos: dict) -> str:
    return json.dumps(datos, ensure_ascii=False, indent=2) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raiz", type=Path, default=ROOT)
    ap.add_argument("--indice", default=INDICE)
    ap.add_argument("--comprobar", action="store_true")
    a = ap.parse_args(argv)
    ruta = a.raiz / a.indice
    actual = ruta.read_text(encoding="utf-8")
    nuevo = serializar(aplicar(json.loads(actual)))
    r = resumen(json.loads(nuevo))
    print(f"licencias: {r['acreditadas']} acreditadas, {r['sin_acreditar']} sin acreditar, de {r['fuentes']} fuentes")
    if a.comprobar:
        fallos = evidencias(a.raiz)
        if actual != nuevo:
            fallos.append(f"{a.indice} sin licencias al día: python motor/herramientas/licencias_fuentes.py")
        for f in fallos:
            print(f"::error::{f}", file=sys.stderr)
        return 1 if fallos else 0
    ruta.write_text(nuevo, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
