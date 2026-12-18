#!/usr/bin/env python3
"""Cifras vivas del artículo: genera `cifras.json` desde las fuentes del repositorio y las compara con `paper.md`.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Cifras del artículo generadas, no escritas
FECHA: 2026-12-18
ESTADO: candidato
CAMBIOS: 1.0.0 (auditoría 18-12-2026, M-A9GOB-11): fichero nuevo.
MOTIVO: `paper.md` llevaba «49 provincial scenarios … 325 districts» cuando `datos/abiertos/INDEX.json` da 52 territorios y 407
  distritos: una cifra escrita a mano envejece sin que nada avise. Aquí las cifras salen de las fuentes y un test las compara.
ANTERIOR: ninguna (fichero nuevo)
QUÉ HACE: solo biblioteca estándar, sin red y sin escribir fuera de `--salida`.
  `generar` escribe `documentacion/ARTICULO_JOSS/cifras.json` con dos grupos:
  - `exactas` (deben coincidir siempre con la fuente): territorios y distritos (suma de `n_distritos` de `datos/abiertos/INDEX.json`;
    falla si algún territorio declara un `n_distritos` distinto de su lista `distritos`), módulos del motor (`motor/modulos/NN_*.py`,
    numeración contigua desde 01), perfil general de límites (`defaults` de `politica_generacion_territorial_2025.yaml`),
    y versiones de GerryChain y NetworkX (`operacion/requirements-gerrychain-m05.lock`).
  - `aproximadas` (cambian en casi cada PR; el test admite hasta un 10 %): líneas de código del motor (no vacías de los `.py` de
    `motor/`, sin `motor/territorios/` ni `motor/inputs/`) y nº de tests (`def test*` de `pruebas/tests/test_*.py`).
  `comprobar` falla (rc 1) si `cifras.json` ya no es lo que generaría el repositorio o si `paper.md` cita una cifra distinta.
  Qué cifras del artículo se vigilan y con qué frase: `PATRONES`. Las secciones que escribe el autor (impacto, IA, financiación)
  no se redactan aquí: solo se comparan los números que citan.
Uso: python motor/herramientas/cifras_articulo.py generar [--raiz RUTA] [--salida RUTA]
     python motor/herramientas/cifras_articulo.py comprobar [--raiz RUTA]
Salida: 0 si pasa; 1 con una línea «::error» por fallo.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CIFRAS = "documentacion/ARTICULO_JOSS/cifras.json"
PAPER = "documentacion/ARTICULO_JOSS/paper.md"
INDEX = "datos/abiertos/INDEX.json"
POLITICA = "motor/configuracion/politica_generacion_territorial_2025.yaml"
LOCK_GERRYCHAIN = "operacion/requirements-gerrychain-m05.lock"
ESQUEMA = "ddd.cifras-articulo/1"
EXCLUIDOS_LOC = ("motor/territorios", "motor/inputs")
TOLERANCIA_APROXIMADAS = 0.10  # las cifras de tamaño del código se regeneran cuando se alejan más de un 10 % del recuento vivo
PALABRAS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
            "eleven": 11, "twelve": 12}
_NUM = r"(\d[\d.,]*)"
# (cifra, expresión sobre el texto del artículo, ¿la frase es obligatoria?). Cada coincidencia debe valer lo que dice cifras.json.
PATRONES = (
    ("territorios", rf"{_NUM}\s+provincial\s+scenarios", True),
    ("territorios", rf"{_NUM}\s+escenarios\s+provinciales", False),
    ("distritos", rf"{_NUM}\s+districts\s+in\s+total", True),
    ("distritos", rf"escenarios\s+provinciales\s+y\s+{_NUM}\s+distritos", False),
    ("modulos", r"\b(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\d+)\s+modules\b", False),
    ("limites_perfil_general", r"general\s+profile\s+(\d\.\d+\s*/\s*\d\.\d+\s*/\s*\d\.\d+)", False),
    ("gerrychain", r"GerryChain\s+(\d+\.\d+\.\d+)", False),
    ("networkx", r"NetworkX\s+(\d+\.\d+\.\d+)", False),
    ("lineas_codigo_motor", rf"{_NUM}\s+lines\s+of\s+(?:Python\s+|engine\s+)?code", False),
    ("tests", rf"{_NUM}\s+(?:automated\s+)?tests\b", False),
)


class ErrorCifras(Exception):
    """Una fuente falta, está mal formada o se contradice."""


def _texto(raiz: Path, ruta: str) -> str:
    try:
        return (raiz / ruta).read_text(encoding="utf-8")
    except OSError as e:
        raise ErrorCifras(f"no se puede leer {ruta}: {e}") from e


def territorios_y_distritos(raiz: Path) -> tuple[int, int]:
    """Nº de territorios y suma de `n_distritos` de INDEX.json; cada territorio debe listar tantos distritos como declara."""
    try:
        ter = json.loads(_texto(raiz, INDEX))["territorios"]
    except (ValueError, KeyError, TypeError) as e:
        raise ErrorCifras(f"{INDEX} sin «territorios» legible: {e}") from e
    if not isinstance(ter, dict) or not ter:
        raise ErrorCifras(f"{INDEX}: «territorios» vacío")
    total = 0
    for tid in sorted(ter):
        n = ter[tid].get("n_distritos")
        lista = ter[tid].get("distritos")
        if not isinstance(n, int) or isinstance(n, bool) or not isinstance(lista, list) or n != len(lista):
            raise ErrorCifras(f"{INDEX}: {tid} declara n_distritos={n!r} y lista {len(lista) if isinstance(lista, list) else lista!r}")
        total += n
    return len(ter), total


def modulos_del_motor(raiz: Path) -> int:
    """Módulos `motor/modulos/NN_*.py`: la numeración debe ser contigua desde 01 (si no, se declara y falla)."""
    numeros = sorted(int(m.group(1)) for f in (raiz / "motor/modulos").glob("*.py") if (m := re.match(r"^(\d\d)_", f.name)))
    if not numeros or numeros != list(range(1, len(numeros) + 1)):
        raise ErrorCifras(f"motor/modulos: numeración no contigua desde 01: {numeros}")
    return len(numeros)


def limites_perfil_general(raiz: Path) -> str:
    """«suelo / techo / tolerancia» del bloque `defaults` de la política, tal como se escriben en ella."""
    texto = _texto(raiz, POLITICA)
    m = re.search(r"(?ms)^defaults:\s*\n(.*?)^\S", texto + "\nx")
    bloque = m.group(1) if m else ""
    valores = []
    for clave in ("population_floor_ratio", "population_cap_ratio", "target_tolerance_ratio"):
        v = re.search(rf"(?m)^\s+{clave}:\s*([0-9]+\.[0-9]+)\s*$", bloque)
        if not v:
            raise ErrorCifras(f"{POLITICA}: defaults sin {clave}")
        valores.append(v.group(1))
    return " / ".join(valores)


def version_del_lock(raiz: Path, paquete: str) -> str:
    m = re.search(rf"(?mi)^{re.escape(paquete)}==(\d+\.\d+\.\d+)\s*$", _texto(raiz, LOCK_GERRYCHAIN))
    if not m:
        raise ErrorCifras(f"{LOCK_GERRYCHAIN}: sin {paquete}==X.Y.Z")
    return m.group(1)


def lineas_codigo_motor(raiz: Path) -> int:
    """Líneas no vacías de los `.py` de `motor/` salvo `motor/territorios/` y `motor/inputs/`."""
    total = 0
    for dirpath, dirnames, ficheros in os.walk(raiz / "motor"):
        rel = Path(dirpath).relative_to(raiz).as_posix()
        dirnames[:] = sorted(d for d in dirnames if d != "__pycache__" and f"{rel}/{d}" not in EXCLUIDOS_LOC)
        for nombre in sorted(ficheros):
            if nombre.endswith(".py"):
                with open(Path(dirpath) / nombre, encoding="utf-8", errors="replace") as fh:
                    total += sum(1 for linea in fh if linea.strip())
    return total


def numero_de_tests(raiz: Path) -> tuple[int, int]:
    """(módulos de prueba, métodos `def test*` con sangría) de `pruebas/tests/test_*.py`."""
    modulos = sorted((raiz / "pruebas/tests").glob("test_*.py"))
    patron = re.compile(r"^[ \t]+def test\w*\(", re.M)
    return len(modulos), sum(len(patron.findall(f.read_text(encoding="utf-8", errors="replace"))) for f in modulos)


def calcular(raiz: Path = ROOT) -> dict:
    raiz = Path(raiz)
    territorios, distritos = territorios_y_distritos(raiz)
    modulos_prueba, tests = numero_de_tests(raiz)
    return {
        "esquema": ESQUEMA,
        "nota": "Generado por motor/herramientas/cifras_articulo.py; no editar a mano (test_articulo_cifras lo comprueba).",
        "fuentes": {
            "territorios y distritos": INDEX, "modulos": "motor/modulos/NN_*.py", "limites_perfil_general": POLITICA + " (defaults)",
            "gerrychain y networkx": LOCK_GERRYCHAIN,
            "lineas_codigo_motor": "líneas no vacías de motor/**/*.py sin motor/territorios/ ni motor/inputs/",
            "tests": "métodos `def test*` de pruebas/tests/test_*.py",
        },
        "exactas": {
            "territorios": territorios, "distritos": distritos, "modulos": modulos_del_motor(raiz),
            "limites_perfil_general": limites_perfil_general(raiz),
            "gerrychain": version_del_lock(raiz, "gerrychain"), "networkx": version_del_lock(raiz, "networkx"),
        },
        "aproximadas": {"lineas_codigo_motor": lineas_codigo_motor(raiz), "tests": tests, "modulos_de_prueba": modulos_prueba},
    }


def serializar(cifras: dict) -> str:
    return json.dumps(cifras, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def generar(raiz: Path = ROOT, salida: Path | None = None) -> Path:
    salida = Path(salida) if salida else Path(raiz) / CIFRAS
    salida.parent.mkdir(parents=True, exist_ok=True)
    tmp = salida.with_name(salida.name + ".tmp")
    tmp.write_text(serializar(calcular(raiz)), encoding="utf-8")
    os.replace(tmp, salida)
    return salida


def _entero(texto: str) -> int | None:
    limpio = re.sub(r"[.,]", "", texto)
    return int(limpio) if limpio.isdigit() else None


def cifras_citadas(texto: str) -> list[tuple[str, str, int]]:
    """(cifra, valor citado, línea) de cada frase de PATRONES que aparece en el texto del artículo."""
    citadas = []
    for clave, patron, _ in PATRONES:
        for m in re.finditer(patron, texto, re.I if clave == "modulos" else 0):
            citadas.append((clave, re.sub(r"\s+", " ", m.group(1)), texto.count("\n", 0, m.start()) + 1))
    return citadas


def discrepancias(texto_paper: str, cifras: dict) -> list[str]:
    """Una línea por cifra del artículo que no coincide con `cifras.json`, o por frase obligatoria que ya no está."""
    errores = []
    exactas, aprox = cifras["exactas"], cifras["aproximadas"]
    vistas = set()
    for clave, valor, linea in cifras_citadas(texto_paper):
        vistas.add(clave)
        if clave in ("lineas_codigo_motor", "tests"):
            ok, esperado = _entero(valor) == aprox[clave], str(aprox[clave])
        elif clave == "modulos":
            ok, esperado = (PALABRAS.get(valor.lower()) or _entero(valor)) == exactas["modulos"], str(exactas["modulos"])
        elif clave in ("territorios", "distritos"):
            ok, esperado = _entero(valor) == exactas[clave], str(exactas[clave])
        else:
            ok, esperado = valor == exactas[clave], str(exactas[clave])
        if not ok:
            errores.append(f"{PAPER}:{linea}: «{valor}» ({clave}) ≠ {esperado} de cifras.json")
    for clave, _, obligatoria in PATRONES:
        if obligatoria and clave not in vistas:
            errores.append(f"{PAPER}: ya no cita «{clave}» con la frase vigilada de PATRONES (si se reescribió, actualiza PATRONES)")
    return errores


def desvio_de_aproximadas(cifras: dict, vivas: dict) -> list[str]:
    errores = []
    for clave in ("lineas_codigo_motor", "tests"):
        guardada, viva = cifras["aproximadas"][clave], vivas["aproximadas"][clave]
        if abs(guardada - viva) > TOLERANCIA_APROXIMADAS * viva:
            errores.append(f"{CIFRAS}: {clave}={guardada} se aleja más del {TOLERANCIA_APROXIMADAS:.0%} del recuento vivo ({viva}); regenera con `generar`")
    return errores


def comprobar(raiz: Path = ROOT) -> list[str]:
    raiz = Path(raiz)
    try:
        guardadas = json.loads(_texto(raiz, CIFRAS))
        vivas = calcular(raiz)
    except (ErrorCifras, ValueError) as e:
        return [str(e)]
    errores = []
    if guardadas.get("exactas") != vivas["exactas"]:
        errores.append(f"{CIFRAS}: las cifras exactas no son las que da el repositorio ({guardadas.get('exactas')} ≠ {vivas['exactas']}); regenera con `generar`")
    errores += desvio_de_aproximadas(guardadas, vivas)
    return errores + discrepancias(_texto(raiz, PAPER), guardadas)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("orden", choices=["generar", "comprobar"])
    p.add_argument("--raiz", type=Path, default=ROOT)
    p.add_argument("--salida", type=Path, default=None)
    a = p.parse_args(argv)
    try:
        if a.orden == "generar":
            print(f"escrito {generar(a.raiz, a.salida)}")
            return 0
        errores = comprobar(a.raiz)
    except ErrorCifras as e:
        errores = [str(e)]
    for e in errores:
        print(f"::error::{e}", file=sys.stderr)
    if not errores:
        print("cifras del artículo coherentes")
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
