#!/usr/bin/env python3
# PROYECTO: Diputado de Distrito
# FICHERO: motor/herramientas/p80_linea_base.py
# VERSIÓN: 1.0.1
# CAMBIOS: 1.0.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
# ANTERIOR: ninguna (fichero nuevo, T-697)
# FECHA: 2026-12-07
# ESTADO: candidato
# NOTA: sin unzip ni bc (la imagen no los trae): el sha256 se calcula con zipfile; un fichero vacío da P80_HUELLA_VACIA y una herramienta ausente P80_HERRAMIENTA_AUSENTE.
# QUÉ HACE: criterio 2 de T-697 (D-284): P80 MIDE las huellas de nac06 y nac36 en la imagen de producción y las compara con LINEA_BASE.json
#   (las de CPython 3.11.13, T-685; con 3.13 salen otras). Misma receta que la línea base (archivo/docs/ESTUDIOS/T666_DESLINDE_FORMACION_GLOBAL/comparacion):
#   entradas con el contrato `_2026` por la ruta de la batería (`entradas2026.py`) y `formacion_y_optimizacion.sh` (M04 y M05 con PYTHONHASHSEED=0;
#   huella = sha256[:16] del GeoJSON descomprimido). Sin red salvo R2 (copias nacionales verificadas por sha256).
#   preparar <salida>  bajar las copias nacionales y calcular las entradas M01-M03 de los territorios de la línea base
#   formar <salida>    M04 y M05 de cada territorio (escribe <salida>/formacion/resumen.txt)
#   comparar <resumen> compara con LINEA_BASE.json; sale con 5 y `P80_HUELLA_DISTINTA_DE_LINEA_BASE` (o `P80_LINEA_BASE_NO_CALCULADA`) si no coincide
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "motor"))
from ddd_core.territorio_ids import carpeta_de  # noqa: E402  (como la batería)
ESTUDIO = RAIZ / "archivo/docs/ESTUDIOS/T666_DESLINDE_FORMACION_GLOBAL/comparacion"
LINEA_BASE = ESTUDIO / "LINEA_BASE.json"
TERRITORIOS = ("nac06", "nac36")  # los dos que cambian con Python 3.13 (T-685)
SALIDA_DISTINTA = 5
SALIDA_HERRAMIENTA = 6
HUELLA_VACIA = hashlib.sha256(b"").hexdigest()[:16]  # e3b0c44298fc1c14: lo que daba `unzip … | sha256sum` sin unzip
MODULOS = ("motor/modulos/04_generar_semillas.py", "motor/modulos/05_optimizar_distritos.py")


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
            if m[clave] == HUELLA_VACIA:
                errores.append(f"P80_HUELLA_VACIA: {t} {clave} es el sha256 de un fichero vacío ({HUELLA_VACIA}): no se leyó el GeoJSON")
            elif m[clave] != esperadas[t][clave]:
                errores.append(f"P80_HUELLA_DISTINTA_DE_LINEA_BASE: {t} {clave} {m[clave]} ≠ {esperadas[t][clave]} (LINEA_BASE, CPython 3.11.13)")
    return errores


def herramientas_ausentes(raiz: Path = RAIZ) -> list[str]:
    """Todo lo que `formar` necesita está en el repositorio y en el intérprete (sin unzip ni bc: la imagen solo trae git y jq)."""
    return [f for f in MODULOS if not (raiz / f).is_file()]


def huella_zip(ruta: Path) -> str:
    """sha256[:16] del contenido descomprimido del zip (todas sus entradas en orden, como `unzip -p`), con la biblioteca estándar.
    Zip ausente = cadena vacía; contenido vacío = HUELLA_VACIA (la rechaza `comparar`)."""
    if not ruta.is_file():
        return ""
    h = hashlib.sha256()
    with zipfile.ZipFile(ruta) as z:
        for n in z.namelist():
            if not n.endswith("/"):
                h.update(z.read(n))
    return h.hexdigest()[:16]


def preparar(salida: Path, b=None) -> int:
    import argparse
    if b is None:
        import herramientas.bateria_motor as b
    b.contrato = lambda t: b.ROOT / "motor/territorios" / b.carpeta_de(raiz_motor(b.ROOT), t) / "config" / f"{t}_2026.yaml"  # como entradas2026.py (T-666)
    b.nacionales(argparse.Namespace())
    nac = json.loads((b.NACIONAL / "NACIONALES.json").read_text(encoding="utf-8"))["ficheros"]
    rc = 0
    for t in TERRITORIOS:
        r = b.entradas_uno(t, salida, nac)
        print(t, r.get("estado"), r.get("tiempos"), flush=True)
        rc |= 0 if r.get("estado") == "OK" else 1
    return rc


def formar(salida: Path, raiz: Path = RAIZ, territorios=TERRITORIOS) -> int:
    """M04 y M05 de cada territorio (como formacion_y_optimizacion.sh) y `resumen.txt`; las huellas se calculan en Python."""
    faltan = herramientas_ausentes(raiz)
    if faltan:
        print(f"::error::P80_HERRAMIENTA_AUSENTE: faltan {faltan}")
        return SALIDA_HERRAMIENTA
    destino = salida / "formacion"
    destino.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONHASHSEED": "0"}
    for t in territorios:
        carpeta = raiz_motor(raiz) / "territorios" / carpeta_de(raiz_motor(raiz), t)
        params = carpeta / "config" / f"{t}_2026.yaml"
        cache = carpeta / ".cache" / "ddd" / "preparacion" / f"{t}_2026"
        r4 = r5 = "NA"
        for etapa, modulo in (("m04", MODULOS[0]), ("m05", MODULOS[1])):
            if etapa == "m05" and r4 != "0":
                break
            with open(destino / f"{t}.{etapa}.log", "w", encoding="utf-8") as log:
                rc = subprocess.run([sys.executable, modulo, "--params", str(params)], cwd=raiz, stdout=log, stderr=subprocess.STDOUT, env=env).returncode
            if etapa == "m04":
                r4 = str(rc)
            else:
                r5 = str(rc)
        h4 = huella_zip(cache / f"{t}_2026_m04_semillas.geojson.zip") if r4 == "0" else ""
        h5 = huella_zip(cache / f"{t}_2026_m05_distritos_optimizados.geojson.zip") if r5 == "0" else ""
        with open(destino / "resumen.txt", "a", encoding="utf-8") as fh:
            fh.write(f"{t} r4={r4} r5={r5} h4={h4} h5={h5}\n")
    return 0


def main(argv: list[str]) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Huellas de nac06 y nac36 en la imagen de producción frente a LINEA_BASE.json (T-697)")
    ap.add_argument("orden", choices=("preparar", "formar", "comparar"))
    ap.add_argument("ruta", help="preparar/formar: carpeta de salida; comparar: resumen.txt")
    args = ap.parse_args(argv[1:])
    if args.orden == "preparar":
        return preparar(Path(args.ruta))
    if args.orden == "formar":
        return formar(Path(args.ruta))
    ruta = Path(args.ruta)
    errores = comparar(leer_resumen(ruta.read_text(encoding="utf-8")) if ruta.is_file() else {}, huellas_esperadas())
    for e in errores:
        print(f"::error::{e}")
    if errores:
        return SALIDA_DISTINTA
    print("huellas de nac06 y nac36 = LINEA_BASE (CPython 3.11.13)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
