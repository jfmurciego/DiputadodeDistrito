#!/usr/bin/env python3
# PROYECTO: Diputado de Distrito
# FICHERO: herramientas/p80_linea_base.py
# VERSIÓN: 1.0.0
# ANTERIOR: ninguna (fichero nuevo, T-697)
# FECHA: 2026-12-03
# ESTADO: candidato
# QUÉ HACE: criterio 2 de T-697 (D-284): P80 MIDE las huellas de nac06 y nac36 en la imagen de producción y las compara con LINEA_BASE.json
#   (las de CPython 3.11.13, T-685; con 3.13 salen otras). Misma receta que la línea base (docs/ESTUDIOS/T666_DESLINDE_FORMACION_GLOBAL/comparacion):
#   entradas con el contrato `_2026` por la ruta de la batería (`entradas2026.py`) y `formacion_y_optimizacion.sh` (M04 y M05 con PYTHONHASHSEED=0;
#   huella = sha256[:16] del GeoJSON descomprimido). Sin red salvo R2 (copias nacionales verificadas por sha256).
#   preparar <salida>  bajar las copias nacionales y calcular las entradas M01-M03 de los territorios de la línea base
#   formar <salida>    M04 y M05 de cada territorio (escribe <salida>/formacion/resumen.txt)
#   comparar <resumen> compara con LINEA_BASE.json; sale con 5 y `P80_HUELLA_DISTINTA_DE_LINEA_BASE` (o `P80_LINEA_BASE_NO_CALCULADA`) si no coincide
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ESTUDIO = RAIZ / "docs/ESTUDIOS/T666_DESLINDE_FORMACION_GLOBAL/comparacion"
LINEA_BASE = ESTUDIO / "LINEA_BASE.json"
TERRITORIOS = ("nac06", "nac36")  # los dos que cambian con Python 3.13 (T-685)
SALIDA_DISTINTA = 5


def huellas_esperadas(ruta: Path = LINEA_BASE) -> dict:
    return json.loads(ruta.read_text(encoding="utf-8"))["huellas"]


def leer_resumen(texto: str) -> dict:
    """Líneas de formacion_y_optimizacion.sh: `<t> r4=<rc> r5=<rc|NA> h4=<huella> h5=<huella> …`."""
    r = {}
    for m in re.finditer(r"(?m)^(\w+) r4=(\S+) r5=(\S+) h4=(\S*) h5=(\S*)", texto):
        r[m.group(1)] = {"r4": m.group(2), "r5": m.group(3), "formacion": m.group(4), "optimizacion": m.group(5)}
    return r


def comparar(resumen: dict, esperadas: dict, territorios=TERRITORIOS) -> list[str]:
    """Lista de errores (vacía = las huellas son las de la línea base). Falla cerrada: territorio sin medir o con módulo fallido = error."""
    if not territorios:
        return ["P80_LINEA_BASE_NO_CALCULADA: lista de territorios vacía"]
    errores = []
    for t in territorios:
        if t not in esperadas:
            errores.append(f"P80_LINEA_BASE_NO_CALCULADA: {t} no está en LINEA_BASE.json")
            continue
        m = resumen.get(t)
        if m is None or m["r4"] != "0" or m["r5"] != "0":
            errores.append(f"P80_LINEA_BASE_NO_CALCULADA: {t} sin huella (M04 rc={m and m['r4']}, M05 rc={m and m['r5']})")
            continue
        for clave in ("formacion", "optimizacion"):
            if m[clave] != esperadas[t][clave]:
                errores.append(f"P80_HUELLA_DISTINTA_DE_LINEA_BASE: {t} {clave} {m[clave]} ≠ {esperadas[t][clave]} (LINEA_BASE, CPython 3.11.13)")
    return errores


def preparar(salida: Path) -> int:
    sys.path.insert(0, str(RAIZ))
    import argparse
    import herramientas.bateria_motor as b
    b.contrato = lambda t: b.ROOT / "territorios" / b.carpeta_de(b.ROOT, t) / "config" / f"{t}_2026.yaml"  # como entradas2026.py (T-666)
    b.nacionales(argparse.Namespace())
    nac = json.loads((b.NACIONAL / "NACIONALES.json").read_text(encoding="utf-8"))["ficheros"]
    rc = 0
    for t in TERRITORIOS:
        r = b.entradas_uno(t, salida, nac)
        print(t, r.get("estado"), r.get("tiempos"), flush=True)
        rc |= 0 if r.get("estado") == "OK" else 1
    return rc


def formar(salida: Path) -> int:
    destino = salida / "formacion"
    destino.mkdir(parents=True, exist_ok=True)
    for t in TERRITORIOS:
        subprocess.run(["bash", str(ESTUDIO / "formacion_y_optimizacion.sh"), str(RAIZ), str(destino), t], check=False)
    return 0


def main(argv: list[str]) -> int:
    if len(argv) != 3 or argv[1] not in ("preparar", "formar", "comparar"):
        print("uso: p80_linea_base.py preparar|formar <salida> | comparar <resumen.txt>", file=sys.stderr)
        return 2
    if argv[1] == "preparar":
        return preparar(Path(argv[2]))
    if argv[1] == "formar":
        return formar(Path(argv[2]))
    ruta = Path(argv[2])
    errores = comparar(leer_resumen(ruta.read_text(encoding="utf-8")) if ruta.is_file() else {}, huellas_esperadas())
    for e in errores:
        print(f"::error::{e}")
    if errores:
        return SALIDA_DISTINTA
    print("huellas de nac06 y nac36 = LINEA_BASE (CPython 3.11.13)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
