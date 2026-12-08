#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Nombres lógicos de los ficheros del motor (T-754, D-295): la huella depende del nombre y del contenido, no de la ruta.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.3.0
NOMBRE DE VERSIÓN: Mapa nombre lógico → ruta física · cerrado
FECHA: 2026-12-08
ESTADO: candidato
ANTERIOR: archivo/legacy/herramientas/rutas_logicas_v1.2.0_20261208.py
ANTERIOR (1.2.0): archivo/legacy/herramientas/rutas_logicas_v1.1.0_20261208.py
ANTERIOR (1.1.0): archivo/legacy/herramientas/rutas_logicas_v1.0.0_20261207.py
CAMBIOS: 1.3.0 (T-762 4/4): `legacy` → `../archivo/legacy` (las copias archivadas viven en archivo/legacy; el nombre lógico no
  cambia y ninguna huella tampoco).
  1.2.0 (T-762, D-293 fase 3): `tests` → `../pruebas/tests` (los tests viven en pruebas/tests; el nombre
  lógico no cambia y ninguna huella tampoco).
  1.1.0 (T-754 paso 2, condiciones del Coordinador): (1) falla CERRADO: un nombre lógico cuyo prefijo no está en
  el mapa es RUTA_LOGICA_NO_MAPEADA (antes se resolvía a sí mismo); (2) `comprobar_mapa` rechaza también que un nombre
  lógico coincida con el destino físico de OTRA entrada (RUTAS_LOGICAS_CRUCE); (3) el destino físico puede salir de la
  raíz con `../` (lo que queda fuera de motor/), nunca el nombre lógico; (4) `glob_logico` recorre también las entradas
  mapeadas por debajo del tramo fijo del patrón (`docs/ESTUDIOS/T64_*/…` cuando T64 vive en otro sitio); (5) el mapa
  enumera todo lo que leen las huellas y el verificador N08. Con la disposición de hoy, todos los destinos son la
  identidad: ninguna huella cambia.
  1.0.0: fichero nuevo.
MOTIVO: D-293 / D-295. Las huellas M04, M05, motor2, la reanudación y el verificador N08 usaban como clave la ruta
  relativa de cada fichero: mover una carpeta cambiaba todas las huellas e invalidaba los checkpoints de R2. Con este
  mapa la clave es el NOMBRE LÓGICO (la ruta de siempre, relativa a la raíz del motor) y solo se resuelve a ruta física
  para leer el fichero.
DISEÑO:
  - MAPA: prefijo lógico (una o más carpetas completas) → destino físico, relativo a la RAÍZ DEL MOTOR (la que reciben
    las herramientas de huella como `root`). Paso 2 (D-295): el motor entero va a motor/ conservando posiciones
    relativas, así que dentro todo es identidad y solo lo que queda fuera (operacion, legacy, tests) lleva `../`.
  - Gana el prefijo más largo. Sin prefijo, error. El mapa debe ser invertible (`comprobar_mapa`, al importar).
  - Este fichero NO entra en ninguna huella: cambiar el mapa no cambia ninguna (siempre que el contenido sea el mismo).
QUÉ HACE: `fisica`/`ruta` (lógico → físico), `logico` (físico → lógico) y `glob_logico` (glob con patrón lógico que
  devuelve nombres lógicos). `raiz_motor(root)`: raíz del motor bajo una raíz de repositorio (para resolver las rutas
  que guardan los datos).
NO HACE: mover ficheros (herramientas/mudanza.py, T-750) ni decidir qué entra en cada huella.
"""
from __future__ import annotations

import fnmatch
from pathlib import Path, PurePosixPath

# Prefijo lógico → destino físico relativo a la raíz del motor (motor/ desde el paso 2 de T-754: dentro, identidad).
MAPA: dict[str, str] = {
    "modulos": "modulos",
    "ddd_core": "ddd_core",
    "ddd_motor2": "ddd_motor2",
    "ddd_ensemble": "ddd_ensemble",
    "paquetes": "paquetes",
    "configuracion": "configuracion",
    "territorios": "territorios",
    "orchestracion": "orchestracion",
    "inputs": "inputs",
    "herramientas": "herramientas",
    "datos/composicion": "datos/composicion",
    "datos/movilidad": "datos/movilidad",
    "datos/naturalidad": "datos/naturalidad",
    "docs/ESTUDIOS/T64_comarcas_partidos": "docs/ESTUDIOS/T64_comarcas_partidos",
    "docs/ESTUDIOS/N08_TOPOLOGIA_NACIONAL_20251012": "docs/ESTUDIOS/N08_TOPOLOGIA_NACIONAL_20251012",
    "docs/ESTUDIOS/N08_CACERES_20261012": "docs/ESTUDIOS/N08_CACERES_20261012",
    "docs/ESTUDIOS/N08_CIERRE_NACIONAL_20261013": "docs/ESTUDIOS/N08_CIERRE_NACIONAL_20261013",
    "operacion": "../operacion",
    "legacy": "../archivo/legacy",  # T-762 4/4
    "tests": "../pruebas/tests",  # T-762
}


class RutaLogicaError(ValueError):
    pass


def _partes(ruta: str, *, fisica_: bool = False) -> tuple[str, ...]:
    p = PurePosixPath(str(ruta).replace("\\", "/"))
    partes = tuple(x for x in p.parts if x != ".")
    if p.is_absolute():
        raise RutaLogicaError(f"RUTA_LOGICA_INVALIDA: {ruta!r} (relativa a la raíz)")
    if fisica_:  # un destino físico puede subir con `../` al principio, nunca en medio
        n = 0
        while n < len(partes) and partes[n] == "..":
            n += 1
        if ".." in partes[n:]:
            raise RutaLogicaError(f"RUTA_FISICA_INVALIDA: {ruta!r}")
    elif ".." in partes:
        raise RutaLogicaError(f"RUTA_LOGICA_INVALIDA: {ruta!r} (sin '..')")
    return partes


def _prefijo(partes: tuple[str, ...], claves) -> int:
    """Longitud del prefijo más largo de `partes` que está en `claves` (0 si ninguno)."""
    for n in range(len(partes), 0, -1):
        if "/".join(partes[:n]) in claves:
            return n
    return 0


def fisica(logico_: str, mapa: dict[str, str] | None = None) -> str:
    """Ruta física (relativa a la raíz del motor) del nombre lógico. Sin prefijo mapeado: RUTA_LOGICA_NO_MAPEADA."""
    mapa = MAPA if mapa is None else mapa
    partes = _partes(logico_)
    n = _prefijo(partes, mapa)
    if not n:
        raise RutaLogicaError(f"RUTA_LOGICA_NO_MAPEADA: {logico_!r} (ningún prefijo de herramientas/rutas_logicas.MAPA)")
    return "/".join((*_partes(mapa["/".join(partes[:n])], fisica_=True), *partes[n:]))


def logico(fisica_: str, mapa: dict[str, str] | None = None) -> str:
    """Nombre lógico de una ruta física (relativa a la raíz del motor). Sin destino mapeado: RUTA_FISICA_NO_MAPEADA."""
    mapa = MAPA if mapa is None else mapa
    inverso = {"/".join(_partes(v, fisica_=True)): k for k, v in mapa.items()}
    partes = _partes(fisica_, fisica_=True)
    n = _prefijo(partes, inverso)
    if not n:
        raise RutaLogicaError(f"RUTA_FISICA_NO_MAPEADA: {fisica_!r}")
    return "/".join((inverso["/".join(partes[:n])], *partes[n:]))


def comprobar_mapa(mapa: dict[str, str] = MAPA) -> None:
    """Falla si el mapa no es invertible o es ambiguo: destinos repetidos, un destino dentro de otro sin el mismo
    anidamiento lógico, o un nombre lógico igual al destino físico de OTRA entrada."""
    if not mapa:
        raise RutaLogicaError("RUTAS_LOGICAS_VACIO")
    claves = {"/".join(_partes(k)): k for k in mapa}
    destinos = {"/".join(_partes(v, fisica_=True)): "/".join(_partes(k)) for k, v in mapa.items()}
    if len(destinos) != len(mapa) or len(claves) != len(mapa):
        raise RutaLogicaError("RUTAS_LOGICAS_DESTINO_REPETIDO")
    for d, k in destinos.items():
        if d in claves and claves[d] != k and "/".join(_partes(claves[d])) != k:
            raise RutaLogicaError(f"RUTAS_LOGICAS_CRUCE: el nombre lógico {d!r} es el destino físico de {k!r}")
        for d2, k2 in destinos.items():
            if d != d2 and d.startswith(d2 + "/") and not k.startswith(k2 + "/"):
                raise RutaLogicaError(f"RUTAS_LOGICAS_AMBIGUO: {k}→{d} queda dentro de {k2}→{d2}")
    for k in claves:  # la ida y la vuelta deben ser la identidad
        if logico(fisica(k + "/x", mapa), mapa) != k + "/x":
            raise RutaLogicaError(f"RUTAS_LOGICAS_NO_INVERTIBLE: {k}")


def raiz_motor(root: Path) -> Path:
    """Raíz del motor bajo `root` (la del repositorio o una copia): `root/motor` si existe, si no `root` (árboles anteriores
    al paso 2 o copias de prueba planas). Las rutas que guardan los datos del motor (contratos, catálogos, evidencias) son
    relativas a ella (project_root `../../..` del contrato)."""
    root = Path(root)
    return root / "motor" if (root / "motor").is_dir() else root


def ruta(root: Path, logico_: str, mapa: dict[str, str] | None = None) -> Path:
    """Path físico (bajo `root`, la raíz del motor) del nombre lógico."""
    return Path(root) / fisica(logico_, mapa)


def _encaja(componentes: tuple[str, ...], patron: tuple[str, ...]) -> tuple[str, ...] | None:
    """Si los `componentes` (carpeta lógica bajo el tramo fijo) encajan con el principio del `patron`, el resto del
    patrón que hay que aplicar dentro de esa carpeta; si no, None. Un `**` encaja con cualquier profundidad."""
    for i, c in enumerate(componentes):
        if i >= len(patron):
            return None
        if patron[i] == "**":
            return patron[i:]
        if not fnmatch.fnmatchcase(c, patron[i]):
            return None
    resto = patron[len(componentes):]
    return resto or None


def glob_logico(root: Path, patron: str, mapa: dict[str, str] | None = None, *, recursivo: bool = False) -> list[str]:
    """Nombres lógicos de los ficheros que casan con el patrón lógico. El tramo inicial sin comodines se traduce con el
    mapa; si hay entradas mapeadas por debajo de ese tramo, se recorren también (cada una en su destino). Sin orden
    garantizado (ordena el llamador como antes). `recursivo=True` equivale a `rglob(último tramo)` bajo la carpeta lógica
    del resto del patrón."""
    mapa = MAPA if mapa is None else mapa
    root = Path(root)
    partes = _partes(patron)
    n = 0
    while n < len(partes) and not any(c in partes[n] for c in "*?["):
        n += 1
    if n == len(partes) and not recursivo:
        return [patron] if ruta(root, patron, mapa).is_file() else []
    if recursivo:
        n = min(n, len(partes) - 1)
    base = partes[:n]
    resto = partes[n:]
    bases: list[tuple[str, tuple[str, ...]]] = []  # (carpeta lógica, patrón dentro de ella)
    if _prefijo(base, mapa):
        bases.append(("/".join(base), resto))
    for k in mapa:
        kp = _partes(k)
        if len(kp) > len(base) and kp[:len(base)] == base and not recursivo:
            dentro = _encaja(kp[len(base):], resto)
            if dentro is not None:
                bases.append((k, dentro))
    if not bases:
        raise RutaLogicaError(f"RUTA_LOGICA_NO_MAPEADA: {patron!r} (ningún prefijo de herramientas/rutas_logicas.MAPA)")
    salida: set[str] = set()
    for base_logica, dentro in bases:
        base_fisica = ruta(root, base_logica, mapa)
        sub = "/".join(dentro)
        for p in (base_fisica.rglob(sub) if recursivo else base_fisica.glob(sub)):
            if p.is_file():
                nombre = f"{base_logica}/{p.relative_to(base_fisica).as_posix()}"
                if fisica(nombre, mapa) == "/".join(_partes((Path(fisica(base_logica, mapa)) / p.relative_to(base_fisica)).as_posix(), fisica_=True)):
                    salida.add(nombre)  # descarta lo que, por nombre lógico, pertenece a otra entrada del mapa
    return list(salida)


comprobar_mapa()
