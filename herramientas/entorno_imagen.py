#!/usr/bin/env python3
# PROYECTO: Diputado de Distrito
# FICHERO: herramientas/entorno_imagen.py
# VERSIÓN: 1.1.0
# CAMBIOS 1.1.0: T-704B: sirve también a P26 de P20 (la competición y la verificación). `DDD_ETAPA` (P80 por defecto; P26) da el prefijo de
#   los códigos de fallo (`P26_INTERPRETE_DISTINTO`…) y el mensaje nombra la etapa; las comprobaciones son las mismas. Sin DDD_ETAPA, igual que la 1.0.0.
# ANTERIOR: legacy/herramientas/entorno_imagen_v1.0.0_20261204.py
# FECHA: 2026-12-03
# ESTADO: candidato
# QUÉ HACE: falla cerrada si el entorno donde corre P80 no es el que produce los mapas (D-284). Comprueba tres cosas y sale con código 3
#   y el motivo impreso (`P80_...`) si alguna no coincide:
#   1. el CPython que ejecuta esto es EXACTAMENTE el de `FROM python:X.Y.Z-…` del Dockerfile (la imagen ddd-production de P20);
#   2. ese mismo Python es el de LINEA_BASE.json (las huellas buenas, T-685: con 3.13 cambian nac06 y nac36);
#   3. la imagen que usa P80 (`DDD_IMAGEN`) es la que construye P20 (`ddd-production:${{ github.sha }}`; esta comparación solo vigila que nadie
#      cambie la etiqueta en P80: que la imagen sea de ESTE árbol lo comprueba `p80_en_imagen.sh arrancar` con el sha256 de Dockerfile y requirements.lock de dentro);
#   4. las dependencias instaladas son exactamente las de `requirements.lock` (`P80_DEPENDENCIAS_DISTINTAS`).
# USO: dentro de la imagen, `python herramientas/entorno_imagen.py comprobar`. Sin dependencias (solo la biblioteca estándar).
from __future__ import annotations

import importlib.metadata
import json
import os
import platform
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
LINEA_BASE = RAIZ / "docs/ESTUDIOS/T666_DESLINDE_FORMACION_GLOBAL/comparacion/LINEA_BASE.json"
P20 = RAIZ / ".github/workflows/p20-distritos.yml"
LOCK = RAIZ / "requirements.lock"
SALIDA_DISTINTO = 3


def _cod(nombre: str) -> str:
    """Código de fallo con el prefijo de la etapa (`DDD_ETAPA`: P80 por defecto, P26 en la competición de P20)."""
    return f"{os.environ.get('DDD_ETAPA') or 'P80'}_{nombre}"


class EntornoDistinto(Exception):
    def __init__(self, codigo: str, motivo: str):
        super().__init__(f"{codigo}: {motivo}")
        self.codigo = codigo


def python_de_la_imagen(dockerfile: Path = RAIZ / "Dockerfile") -> str:
    m = re.search(r"(?m)^FROM\s+python:(\d+\.\d+\.\d+)(?:[-\s]|$)", dockerfile.read_text(encoding="utf-8"))
    if not m:
        raise EntornoDistinto(_cod("DOCKERFILE_ILEGIBLE"), "el Dockerfile no fija `FROM python:X.Y.Z` exacto")
    return m.group(1)


def python_de_la_linea_base(ruta: Path = LINEA_BASE) -> str:
    return str(json.loads(ruta.read_text(encoding="utf-8"))["entorno"]["python"])


def etiqueta_de_p20(sha: str, ruta: Path = P20) -> str:
    etiquetas = set(re.findall(r"(?m)^\s*tags:\s*(ddd-production:.+?)\s*$", ruta.read_text(encoding="utf-8")))
    if len(etiquetas) != 1:
        raise EntornoDistinto(_cod("IMAGEN_P20_ILEGIBLE"), f"P20 no construye una única etiqueta ddd-production (hay {sorted(etiquetas)})")
    return etiquetas.pop().replace("${{ github.sha }}", sha)


def pines_del_lock(ruta: Path = LOCK) -> dict[str, str]:
    return {k.lower(): v for k, v in re.findall(r"(?im)^([A-Za-z0-9_.-]+)==(\S+)", ruta.read_text(encoding="utf-8"))}


def dependencias_distintas(lock: Path = LOCK, version_de=importlib.metadata.version) -> list[str]:
    """Paquetes de `requirements.lock` cuya versión instalada no es la fijada (o que faltan). Vacío = el entorno es el del lock."""
    pines = pines_del_lock(lock)
    if not pines:
        return [f"{lock.name}: sin pines (no se puede comprobar el entorno)"]
    malos = []
    for nombre, esperado in sorted(pines.items()):
        try:
            instalado = version_de(nombre)
        except importlib.metadata.PackageNotFoundError:
            instalado = None
        if instalado != esperado:
            malos.append(f"{nombre} {instalado or 'ausente'} ≠ {esperado}")
    return malos


def comprobar(python_actual: str | None = None, imagen: str | None = None, sha: str | None = None,
              dockerfile: Path = RAIZ / "Dockerfile", linea_base: Path = LINEA_BASE, p20: Path = P20,
              lock: Path = LOCK, version_de=importlib.metadata.version) -> None:
    """Lanza EntornoDistinto con el motivo si P80 no corre en el mismo intérprete e imagen que P20."""
    actual = python_actual if python_actual is not None else platform.python_version()
    esperado = python_de_la_imagen(dockerfile)
    if actual != esperado:
        raise EntornoDistinto(_cod("INTERPRETE_DISTINTO"),
                              f"CPython {actual} no es el de la imagen de producción ({esperado}, Dockerfile); las huellas cambian con el Python "
                              "(T-685: nac06 y nac36). El motor de " + (os.environ.get("DDD_ETAPA") or "P80") + " solo corre dentro de la imagen ddd-production.")
    base = python_de_la_linea_base(linea_base)
    if base != esperado:
        raise EntornoDistinto(_cod("LINEA_BASE_DISTINTA"),
                              f"LINEA_BASE.json se midió con CPython {base} y la imagen de producción lleva {esperado}: remide la línea base")
    sha = sha if sha is not None else os.environ.get("GITHUB_SHA", "")
    imagen = imagen if imagen is not None else os.environ.get("DDD_IMAGEN", "")
    if not sha or not imagen:
        raise EntornoDistinto(_cod("IMAGEN_DISTINTA"), "faltan GITHUB_SHA o DDD_IMAGEN: no se sabe qué imagen ejecuta el motor")
    de_p20 = etiqueta_de_p20(sha, p20)
    if imagen != de_p20:
        raise EntornoDistinto(_cod("IMAGEN_DISTINTA"), f"{os.environ.get('DDD_ETAPA') or 'P80'} usa la imagen {imagen} y P20 construye {de_p20}")
    malas = dependencias_distintas(lock, version_de)
    if malas:
        raise EntornoDistinto(_cod("DEPENDENCIAS_DISTINTAS"),
                              f"el entorno no es el de requirements.lock ({len(malas)}): " + "; ".join(malas[:8]))


def main(argv: list[str]) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Falla cerrada si el entorno de P80 no es el de la imagen de producción (T-697)")
    ap.add_argument("orden", choices=("comprobar",))
    ap.parse_args(argv[1:])
    try:
        comprobar()
    except EntornoDistinto as e:
        print(f"::error::{e}")
        return SALIDA_DISTINTO
    print(f"entorno OK: CPython {platform.python_version()}, imagen {os.environ.get('DDD_IMAGEN')} (la de P20 y LINEA_BASE)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
