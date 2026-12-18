#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
NÚCLEO: Lector único de geodatos (M02, M03 y M06)
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Un solo lector con registro del lector usado y comprobación cruzada opcional
FECHA: 2026-12-18
QUÉ HACE: `leer_geodatos(origen, capa=None)` abre un fichero de geodatos (ruta o buffer en memoria) y devuelve un GeoDataFrame.
  Prueba primero `pyogrio.read_dataframe` y, si falla, `geopandas.read_file` con su motor por defecto. En cada lectura escribe UNA línea
  en el registro de la ejecución (por defecto, la salida de errores) con el lector que abrió el fichero y, si el primero cayó, por qué.
  Con la comprobación cruzada activada (parámetro `comprobar_cruzado=True` o variable de entorno `DDD_LECTOR_GEODATOS_CRUZADO=1`) lee con
  los dos lectores y falla con `LectoresDiscordantesError` si difieren en columnas, tipos, CRS, número de filas, índice, `attrs`, valores
  (también la clase del valor ausente: `None` frente a `NaN`, que `Series.equals` da por iguales) o geometrías (byte a byte en WKB). Apagada
  por defecto: duplicaría el coste de cada lectura.
POR QUÉ EXISTE: M02, M03 y M06 llevaban cada uno su copia de `_gpd_read_file` (pyogrio → geopandas con pyogrio → geopandas) con
  `except Exception: pass`: si pyogrio fallaba, otro lector abría el fichero sin dejar rastro y una divergencia de lector (tipo de una
  columna, CRS) pasaba inadvertida (auditoría 18-12, H-A8-11). Aquí hay una sola copia, con el lector y el motivo del salto en el registro.
  El paso intermedio `geopandas.read_file(engine="pyogrio")` desaparece: con geopandas ≥ 1.0 llama a la misma `pyogrio.read_dataframe` con
  los mismos argumentos, así que solo repetía el primer intento (comprobado en `_read_file_pyogrio` de geopandas 1.1.1).
  Un buffer en memoria se entrega a cada lector como un `io.BytesIO` propio y entero: el primer lector ya no lo deja agotado para el segundo.
ESTADO: candidato — auditoría (M-A8-18).
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: M-A8-18 de la auditoría del 18-12: «un solo lector de geodatos con registro del lector usado» en M02/M03/M06. Lo que devuelve la
  lectura es lo mismo que antes (mismo lector, mismos argumentos); solo se añade el registro y la comprobación opcional.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import io
import os
import sys
from typing import Callable, Optional

VARIABLE_COMPROBACION_CRUZADA = "DDD_LECTOR_GEODATOS_CRUZADO"
PREFIJO_REGISTRO = "[lector_geodatos]"
_VALORES_ACTIVOS = frozenset({"1", "true", "si", "sí", "yes", "on"})


class LectoresDiscordantesError(RuntimeError):
    """Los dos lectores (pyogrio y geopandas) no devolvieron lo mismo para el mismo origen, o uno no pudo abrirlo."""


def _registro_por_defecto(linea: str) -> None:
    print(linea, file=sys.stderr, flush=True)


def comprobacion_cruzada_activa(comprobar_cruzado: Optional[bool] = None) -> bool:
    """Un parámetro explícito (True/False) manda; sin él decide `DDD_LECTOR_GEODATOS_CRUZADO` (1, true, si, yes, on)."""
    if comprobar_cruzado is not None:
        return bool(comprobar_cruzado)
    return os.environ.get(VARIABLE_COMPROBACION_CRUZADA, "").strip().lower() in _VALORES_ACTIVOS


def _leer_con_pyogrio(origen, capa):
    import pyogrio

    return pyogrio.read_dataframe(origen, layer=capa)


def _leer_con_geopandas(origen, capa):
    import geopandas as gpd

    return gpd.read_file(origen, layer=capa)


def _motivo(exc: BaseException) -> str:
    texto = " ".join(str(exc).split())
    if len(texto) > 300:
        texto = texto[:297] + "..."
    return f"{type(exc).__name__}: {texto}" if texto else type(exc).__name__


def _crs_iguales(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return a == b


def _nombre_geometria(frame):
    """Nombre de la columna de geometría activa, o None si el resultado no es espacial (un DataFrame corriente)."""
    try:
        return frame.geometry.name
    except AttributeError:
        return None


def _resumen_indice(indice) -> str:
    """Clase, primer y último valor y longitud de un índice: lo justo para ver en qué base numera cada lector."""
    n = len(indice)
    return f"{type(indice).__name__}(vacío)" if n == 0 else f"{type(indice).__name__}({indice[0]}..{indice[-1]}, {n})"


def _clases_de_ausentes(serie) -> dict:
    """Cuántos valores ausentes de cada clase tiene una columna (`NoneType`, `float` por NaN, `NAType`, `NaTType`...)."""
    cuenta: dict = {}
    for v in serie[serie.isna()]:
        nombre = type(v).__name__
        cuenta[nombre] = cuenta.get(nombre, 0) + 1
    return cuenta


def comparar_lecturas(a, b) -> list:
    """Diferencias (texto legible, vacío si no hay) entre dos GeoDataFrame leídos del mismo origen: columnas y su orden, tipo de cada
    columna, CRS, número de filas, índice, `attrs`, valores de las columnas que no son la geometría (y la clase de sus ausentes, porque
    `Series.equals` da por iguales `None` y `NaN`) y geometría fila a fila (WKB exacto, sin tolerancia)."""
    difs = []
    columnas_a, columnas_b = list(a.columns), list(b.columns)
    if columnas_a != columnas_b:
        difs.append(f"columnas distintas: pyogrio={columnas_a} geopandas={columnas_b}")
    else:
        for c in columnas_a:
            if str(a[c].dtype) != str(b[c].dtype):
                difs.append(f"tipo distinto en la columna {c!r}: pyogrio={a[c].dtype} geopandas={b[c].dtype}")
    nombre_a, nombre_b = _nombre_geometria(a), _nombre_geometria(b)
    if nombre_a != nombre_b:
        difs.append(f"columna de geometría distinta: pyogrio={nombre_a!r} geopandas={nombre_b!r}")
    crs_a, crs_b = getattr(a, "crs", None), getattr(b, "crs", None)
    if not _crs_iguales(crs_a, crs_b):
        difs.append(f"CRS distinto: pyogrio={crs_a} geopandas={crs_b}")
    if len(a) != len(b):
        difs.append(f"número de filas distinto: pyogrio={len(a)} geopandas={len(b)}")
        return difs
    if not a.index.equals(b.index):
        difs.append(f"índice distinto: pyogrio={_resumen_indice(a.index)} geopandas={_resumen_indice(b.index)}")
    atributos_a, atributos_b = dict(getattr(a, "attrs", None) or {}), dict(getattr(b, "attrs", None) or {})
    if atributos_a != atributos_b:
        difs.append(f"attrs distintos: pyogrio={atributos_a} geopandas={atributos_b}")
    if columnas_a == columnas_b:
        for c in columnas_a:
            if c == nombre_a:
                continue
            if not a[c].reset_index(drop=True).equals(b[c].reset_index(drop=True)):
                difs.append(f"valores distintos en la columna {c!r}")
            else:
                ausentes_a, ausentes_b = _clases_de_ausentes(a[c]), _clases_de_ausentes(b[c])
                if ausentes_a != ausentes_b:
                    difs.append(f"valores ausentes de otra clase en la columna {c!r}: pyogrio={ausentes_a} geopandas={ausentes_b}")
    if nombre_a is not None and nombre_a == nombre_b:
        wkb_a = list(a.geometry.to_wkb())
        wkb_b = list(b.geometry.to_wkb())
        if wkb_a != wkb_b:
            n = sum(1 for x, y in zip(wkb_a, wkb_b) if x != y)
            primera = next(i for i, (x, y) in enumerate(zip(wkb_a, wkb_b)) if x != y)
            difs.append(f"geometrías distintas en {n} de {len(wkb_a)} filas (la primera, la fila {primera})")
    return difs


def leer_geodatos(origen, capa=None, *, comprobar_cruzado: Optional[bool] = None, etiqueta: Optional[str] = None,
                  registro: Optional[Callable[[str], None]] = None):
    """Lee `origen` (ruta, o `bytes`/buffer con `read()` con el contenido del fichero) y devuelve un GeoDataFrame.

    `capa`: capa del fichero (None = la única o la primera). `etiqueta`: nombre que sale en el registro (por defecto el nombre del fichero,
    o «<memoria>» para un buffer). `registro(linea)`: destino de la línea de registro (por defecto la salida de errores).
    Orden: pyogrio; si falla (cualquier excepción), geopandas con su motor por defecto; si también falla, se relanza la excepción de geopandas
    (la de pyogrio queda en el registro y como contexto). Con comprobación cruzada se leen los dos y deben coincidir (ver `comparar_lecturas`);
    el resultado es entonces el de pyogrio. Un lector que no abre el origen cuando se pide la comprobación cruzada también es una discrepancia.
    """
    emitir = registro or _registro_por_defecto
    if isinstance(origen, (bytes, bytearray, memoryview)):
        datos = bytes(origen)
    elif hasattr(origen, "read"):
        datos = origen.read()
    else:
        datos = None
    if datos is None:
        ruta = os.fspath(origen)
        nombre = etiqueta or os.path.basename(ruta)

        def abrir():
            return ruta
    else:
        nombre = etiqueta or "<memoria>"

        def abrir():
            return io.BytesIO(datos)

    if comprobacion_cruzada_activa(comprobar_cruzado):
        return _leer_con_comprobacion_cruzada(abrir, capa, nombre, emitir)

    try:
        frame = _leer_con_pyogrio(abrir(), capa)
    except Exception as primero:
        motivo = _motivo(primero)
        try:
            frame = _leer_con_geopandas(abrir(), capa)
        except Exception as segundo:
            emitir(f"{PREFIJO_REGISTRO} {nombre}: ningún lector pudo abrirlo; pyogrio: {motivo}; geopandas: {_motivo(segundo)}")
            raise
        emitir(f"{PREFIJO_REGISTRO} {nombre}: leído con geopandas (filas={len(frame)}); pyogrio no pudo abrirlo: {motivo}")
        return frame
    emitir(f"{PREFIJO_REGISTRO} {nombre}: leído con pyogrio (filas={len(frame)})")
    return frame


def _leer_con_comprobacion_cruzada(abrir, capa, nombre, emitir):
    resultados, errores = {}, {}
    for lector, leer in (("pyogrio", _leer_con_pyogrio), ("geopandas", _leer_con_geopandas)):
        try:
            resultados[lector] = leer(abrir(), capa)
        except Exception as exc:
            errores[lector] = exc
    if len(errores) == 2:
        emitir(f"{PREFIJO_REGISTRO} {nombre}: ningún lector pudo abrirlo; pyogrio: {_motivo(errores['pyogrio'])}; "
               f"geopandas: {_motivo(errores['geopandas'])}")
        raise errores["geopandas"]
    if errores:
        fallo, motivo = next(iter(errores.items()))
        mensaje = f"comprobación cruzada: {fallo} no pudo abrir {nombre} y el otro lector sí: {_motivo(motivo)}"
        emitir(f"{PREFIJO_REGISTRO} {nombre}: {mensaje}")
        raise LectoresDiscordantesError(f"{nombre}: {mensaje}") from motivo
    difs = comparar_lecturas(resultados["pyogrio"], resultados["geopandas"])
    if difs:
        mensaje = "; ".join(difs)
        emitir(f"{PREFIJO_REGISTRO} {nombre}: comprobación cruzada FALLIDA: {mensaje}")
        raise LectoresDiscordantesError(f"{nombre}: pyogrio y geopandas no leen lo mismo: {mensaje}")
    frame = resultados["pyogrio"]
    emitir(f"{PREFIJO_REGISTRO} {nombre}: leído con pyogrio y comprobado con geopandas (filas={len(frame)}, "
           f"columnas={len(frame.columns)}): mismo esquema, mismos valores y mismas geometrías")
    return frame
