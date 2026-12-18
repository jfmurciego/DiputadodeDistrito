#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Puerta geométrica de la publicación: valida un GeoJSON público de distritos (M-A6-01).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: auditoría del 17-12-2026 (H-A6-02, M-A6-01). La publicación (P40) solo comprobaba existencia, sintaxis y recuento de distritos:
  un cambio en M06 o en `geojson_publico` que produjera polígonos inválidos, vacíos, fuera de rango o con ids rotos se publicaba con la
  puerta en verde, y con `expected_districts` ausente o 0 el recuento ni siquiera se comprobaba. Hoy la salida pasa todo (407/407 válidos):
  el riesgo es de regresión, y esta herramienta lo cierra.
QUÉ HACE: para un GeoJSON de distritos (derivado público: propiedad `distrito` 1..K) comprueba, y FALLA (salida 1) si:
  1. el JSON no se lee o no es una FeatureCollection con al menos un distrito;
  2. `expected_districts` (K) falta, no es entero o es ≤ 0 (obligatorio: antes un 0 pasaba), o los distritos no son K;
  3. alguna geometría no es Polygon/MultiPolygon, está vacía, tiene un anillo sin cerrar o con menos de 4 posiciones, o NO es válida
     (`shapely.is_valid`; el motivo es el de `explain_validity`: auto-intersección, anillo cruzado…);
  4. alguna coordenada no es finita (NaN, infinito) o está fuera de WGS84 (lon −180..180, lat −90..90);
  5. los ids de distrito no son EXACTAMENTE 1..K (sin huecos, repetidos, ausentes o no enteros);
  6. el SOLAPE entre distritos supera el tope documentado (abajo).
  Solo AVISA (no falla): solapes dentro del tope (ruido de coma flotante entre secciones vecinas), huecos entre distritos (micro-huecos de
  secciones y enclaves reales como Treviño) y la ausencia de shapely (ver más abajo).
TOPE DE SOLAPE (no inventado: LÍNEA BASE MEDIDA): en los 52 GeoJSON públicos reales (nac01…nac52, 407 distritos; sus sha256 son los de
  datos/abiertos/INDEX.json) la auditoría midió 79 pares de distritos con solape y ≈27 m² en total (3,1e-9 grados²); esta herramienta, con su
  conversión a m², mide 79 pares y 29,84 m² en los 52 ficheros juntos y, como mucho, 19 pares y 6,9 m² en un solo fichero. Los topes por defecto
  son esos totales (`TOPE_SOLAPE_PARES` = 79, `TOPE_SOLAPE_M2` = 30, redondeo hacia arriba) y se aplican a CADA fichero: cota holgada sobre
  lo real, y muy por debajo de una regresión (la versión simplificada de la doble vuelta tiene 84 de 407 polígonos inválidos y solapes de
  km²). Se pueden cambiar con `--tope-solape-pares` y `--tope-solape-m2`. Los m² son aproximados (esfera de radio medio, escala cos(lat)
  en el centroide de cada solape). Un distrito inválido se cuenta como inválido y, para medir solapes y huecos, se repara con `buffer(0)`.
SHAPELY: es la única dependencia fuera de la biblioteca estándar y se importa al usarla. Si no está instalado y no se exige, la herramienta
  hace las comprobaciones que no lo necesitan (1, 2, 4 y 5, y la estructura de 3) y AVISA de que validez, vacíos, solapes y huecos no se han
  comprobado; con `--exigir-shapely` (o la variable `DDD_EXIGIR_GEOMETRIA=1`) su ausencia es un fallo. La P40 todavía no instala shapely en el
  job `publicar`: hasta que lo haga, la puerta corre degradada allí (la CI de pruebas y cualquier entorno con `operacion/requirements.lock` la
  corren completa).
SALIDA: JSON por la salida estándar (`ok`, `errores`, `avisos`, `invalidos`, `solapes`, `huecos`, `shapely`…) y líneas `::error::`/`::warning::`
  por la estándar de error. Salida 0 si no hay errores (aunque haya avisos), 1 si hay alguno, 2 si los argumentos son incorrectos.
USO: python motor/herramientas/validar_geojson_publico.py FICHERO.geojson --esperados K [--propiedad-id distrito] [--base-id 1] [--exigir-shapely]
     python motor/herramientas/validar_geojson_publico.py --paquete DIR [--exigir-shapely]    (DIR/INDEX.json manda: K = n_distritos de cada territorio)
     como función: validar_geojson(datos, expected_districts, ...) -> dict; validar_fichero(ruta, K, ...); validar_paquete(raiz, ...)
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

VERSION = "1.0.0"
PROPIEDAD_ID = "distrito"  # propiedad con el número público del distrito (1..K)
BASE_ID = 1  # primer id: los distritos públicos se numeran de 1 a K (T-135)
LON_MAX, LAT_MAX = 180.0, 90.0  # WGS84
M_POR_GRADO = 111_194.93  # metros por grado de círculo máximo en la esfera de radio medio (6.371.008,8 m)
# Línea base medida en los 52 GeoJSON públicos reales (ver «TOPE DE SOLAPE» arriba); se aplica a cada fichero.
TOPE_SOLAPE_PARES = 79
TOPE_SOLAPE_M2 = 30.0
ENV_EXIGIR = "DDD_EXIGIR_GEOMETRIA"
EJEMPLOS = 5  # ejemplos por categoría en los mensajes de error; el detalle completo va en el JSON
TIPOS = ("Polygon", "MultiPolygon")


def _cargar_shapely():
    """(shapely, shape, explain_validity, unary_union) o None si shapely no está instalado."""
    try:
        import shapely
        from shapely.geometry import shape
        from shapely.ops import unary_union
        from shapely.validation import explain_validity
    except ImportError:
        return None
    return shapely, shape, explain_validity, unary_union


def _exigir(valor) -> bool:
    return bool(valor) if valor is not None else os.environ.get(ENV_EXIGIR, "").strip().lower() in ("1", "true", "si", "sí", "yes")


def _es_numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _anillos(geom: dict) -> list:
    """Anillos (listas de posiciones) de un Polygon o MultiPolygon bien formado; lanza TypeError/ValueError si no lo está."""
    c = geom["coordinates"]
    poligonos = [c] if geom["type"] == "Polygon" else c
    return [anillo for poligono in poligonos for anillo in poligono]


def _revisar_estructura(geom: dict) -> tuple[list[str], int, int, list]:
    """(problemas de estructura, nº de coordenadas no finitas, nº fuera de rango, ejemplos fuera de rango) de una geometría."""
    problemas: list[str] = []
    no_finitas = fuera = 0
    ejemplos: list = []
    try:
        anillos = _anillos(geom)
    except (KeyError, TypeError, ValueError):
        return ["coordenadas mal formadas"], 0, 0, []
    if not anillos:
        return ["geometría vacía (sin anillos)"], 0, 0, []
    for anillo in anillos:
        if not isinstance(anillo, (list, tuple)) or len(anillo) < 4:
            problemas.append("anillo con menos de 4 posiciones")
            continue
        malas = False
        for p in anillo:
            if not isinstance(p, (list, tuple)) or len(p) < 2 or not (_es_numero(p[0]) and _es_numero(p[1])):
                malas = True
                break
            if not (math.isfinite(p[0]) and math.isfinite(p[1])):
                no_finitas += 1
            elif abs(p[0]) > LON_MAX or abs(p[1]) > LAT_MAX:
                fuera += 1
                if len(ejemplos) < EJEMPLOS:
                    ejemplos.append([p[0], p[1]])
        if malas:
            problemas.append("posición que no es un par de números")
        elif list(anillo[0][:2]) != list(anillo[-1][:2]):
            problemas.append("anillo sin cerrar")
    return problemas, no_finitas, fuera, ejemplos


def _m2(area_grados2: float, lat: float) -> float:
    """Área en m² aproximada de una superficie en grados² a la latitud `lat` (esfera de radio medio, escala cos(lat))."""
    return area_grados2 * M_POR_GRADO * M_POR_GRADO * math.cos(math.radians(lat))


def _solapes(items: list) -> list[tuple]:
    """Pares (id_a, id_b, m²) de distritos válidos cuya intersección tiene área > 0. Discriminación previa por caja envolvente."""
    pares = []
    for i in range(len(items)):
        a, ga = items[i]
        ba = ga.bounds
        for j in range(i + 1, len(items)):
            b, gb = items[j]
            bb = gb.bounds
            if ba[2] < bb[0] or bb[2] < ba[0] or ba[3] < bb[1] or bb[3] < ba[1]:
                continue
            inter = ga.intersection(gb)
            if inter.area > 0:
                pares.append((a, b, _m2(inter.area, inter.centroid.y)))
    return pares


def _huecos(items: list, unary_union, shape) -> dict:
    """Huecos interiores de la unión de los distritos (secciones sin asignar o enclaves): n, área total y mayor, en m²."""
    union = unary_union([g for _, g in items])
    partes = [union] if union.geom_type == "Polygon" else list(getattr(union, "geoms", []))
    areas = []
    for parte in partes:
        for anillo in getattr(parte, "interiors", []):
            hueco = shape({"type": "Polygon", "coordinates": [list(anillo.coords)]})
            areas.append(_m2(hueco.area, hueco.centroid.y))
    return {"n": len(areas), "area_m2": round(sum(areas), 3), "mayor_m2": round(max(areas), 3) if areas else 0.0}


def _ids(features: list, propiedad_id: str) -> tuple[list, list[str]]:
    """(ids enteros de los distritos con id válido, problemas con el id). Un id ausente o no entero no entra en la lista."""
    ids, problemas = [], []
    for i, f in enumerate(features):
        props = f.get("properties") if isinstance(f, dict) else None
        v = props.get(propiedad_id) if isinstance(props, dict) else None
        if isinstance(v, int) and not isinstance(v, bool):
            ids.append(v)
        else:
            problemas.append(f"#{i}: id «{propiedad_id}» ausente o no entero ({v!r})")
    return ids, problemas


def _validar(datos, k, propiedad_id, base_id, tope_pares, tope_m2, exigir_shapely, con_huecos, res: dict) -> None:
    errores, avisos = res["errores"], res["avisos"]
    # 1. JSON y estructura de la colección
    if isinstance(datos, (bytes, str)):
        try:
            gj = json.loads(datos)
        except ValueError as exc:
            errores.append(f"JSON no válido: {exc}")
            return
    else:
        gj = datos
    # 2. K obligatorio
    k_valido = isinstance(k, int) and not isinstance(k, bool) and k > 0
    if not k_valido:
        errores.append(f"expected_districts es obligatorio y debe ser un entero > 0 (recibido: {k!r})")
    if not isinstance(gj, dict) or gj.get("type") != "FeatureCollection":
        errores.append(f"no es una FeatureCollection (type={gj.get('type') if isinstance(gj, dict) else type(gj).__name__!r})")
        return
    features = gj.get("features")
    if not isinstance(features, list) or not features:
        errores.append("FeatureCollection sin distritos (features vacío o ausente)")
        return
    res["distritos"] = len(features)
    if k_valido and len(features) != k:
        errores.append(f"número de distritos {len(features)} distinto de expected_districts {k}")
    # 5. ids exactamente base..base+K-1
    ids, problemas_id = _ids(features, propiedad_id)
    if problemas_id:
        errores.append(f"{len(problemas_id)} distritos sin id válido: " + "; ".join(problemas_id[:EJEMPLOS]))
    if k_valido and not problemas_id:
        esperados = list(range(base_id, base_id + k))
        if sorted(ids) != esperados:  # mismo texto que la comprobación previa de paquete_datos_abiertos.validar (para no duplicar la línea)
            errores.append(f"distritos del GeoJSON {sorted(ids)} distintos de {base_id}..{base_id + k - 1}")
            res["ids"] = {"repetidos": sorted({i for i in ids if ids.count(i) > 1}), "faltan": sorted(set(esperados) - set(ids)),
                          "sobran": sorted(set(ids) - set(esperados))}
    # 3 y 4. estructura, coordenadas y validez de cada geometría
    sh = _cargar_shapely()
    res["shapely"] = sh[0].__version__ if sh else None
    items = []  # (id, geometría shapely) de los distritos sin problemas de estructura
    reparados = []  # los inválidos, reparados con buffer(0), solo para medir solapes y huecos
    estruct, no_fin, fuera, ej_fuera = [], 0, 0, []
    for i, f in enumerate(features):
        etiqueta = _etiqueta(f, propiedad_id, i)
        g = f.get("geometry") if isinstance(f, dict) else None
        if not isinstance(g, dict) or g.get("type") not in TIPOS or not g.get("coordinates"):
            estruct.append(f"{etiqueta}: geometría ausente, vacía o de tipo no admitido ({g.get('type') if isinstance(g, dict) else g!r})")
            continue
        problemas, nf, fu, ej = _revisar_estructura(g)
        no_fin += nf
        fuera += fu
        ej_fuera += ej[: max(0, EJEMPLOS - len(ej_fuera))]
        estruct += [f"{etiqueta}: {p}" for p in problemas]
        if problemas or nf or fu or sh is None:
            continue
        try:
            geom = sh[1](g)
        except Exception as exc:  # noqa: BLE001 - shapely rechaza lo que no sabe construir
            estruct.append(f"{etiqueta}: geometría no construible ({type(exc).__name__}: {exc})")
            continue
        if geom.is_empty:
            estruct.append(f"{etiqueta}: geometría vacía")
        elif not geom.is_valid:
            res["invalidos"].append({"distrito": etiqueta, "motivo": sh[2](geom)})
            arreglada = geom.buffer(0)
            if not arreglada.is_empty:
                reparados.append((etiqueta, arreglada))
        else:
            items.append((etiqueta, geom))
    if estruct:
        errores.append(f"{len(estruct)} problemas de estructura: " + "; ".join(estruct[:EJEMPLOS]) + (" …" if len(estruct) > EJEMPLOS else ""))
    if no_fin:
        errores.append(f"{no_fin} coordenadas no finitas (NaN o infinito)")
    if fuera:
        errores.append(f"{fuera} coordenadas fuera de rango WGS84 (lon ±{LON_MAX:g}, lat ±{LAT_MAX:g}), p. ej. {ej_fuera}")
    inval = res["invalidos"]
    if inval:
        errores.append(f"{len(inval)} distritos con geometría no válida: "
                       + "; ".join(f"{x['distrito']}: {x['motivo']}" for x in inval[:EJEMPLOS]) + (" …" if len(inval) > EJEMPLOS else ""))
    # 6. solapes y huecos (necesitan shapely)
    if sh is None:
        if exigir_shapely:
            errores.append("shapely no está instalado y se exige: validez, vacíos, solapes y huecos NO se han comprobado")
        else:
            avisos.append("shapely no está instalado: validez, vacíos, solapes y huecos NO se han comprobado")
        return
    medibles = items + reparados
    pares = _solapes(medibles)
    area = sum(p[2] for p in pares)
    res["solapes"] = {"pares": len(pares), "area_m2": round(area, 3), "max_m2": round(max((p[2] for p in pares), default=0.0), 3),
                      "tope_pares": tope_pares, "tope_m2": tope_m2, "inválidos_reparados": len(reparados),
                      "lista": [{"a": a, "b": b, "m2": round(m, 3)} for a, b, m in sorted(pares, key=lambda p: -p[2])[:10]]}
    if len(pares) > tope_pares or area > tope_m2:
        errores.append(f"solape entre distritos por encima del tope: {len(pares)} pares (tope {tope_pares}) y ≈{area:.3f} m² (tope {tope_m2:g})")
    elif pares:
        avisos.append(f"solape menor entre distritos: {len(pares)} {'par' if len(pares) == 1 else 'pares'}, ≈{area:.3f} m² "
                      f"(dentro del tope: {tope_pares} pares y {tope_m2:g} m²)")
    if con_huecos and medibles:
        res["huecos"] = _huecos(medibles, sh[3], sh[1])
        if res["huecos"]["n"]:
            h = res["huecos"]
            avisos.append(f"{h['n']} {'hueco' if h['n'] == 1 else 'huecos'} entre distritos (≈{h['area_m2']:.2f} m² en total, el mayor ≈{h['mayor_m2']:.2f} m²): secciones sin asignar o enclaves")


def _etiqueta(f, propiedad_id: str, i: int) -> str:
    """Etiqueta de un distrito para los mensajes: `d<id>` o `#<posición>` si no tiene id entero."""
    props = f.get("properties") if isinstance(f, dict) else None
    v = props.get(propiedad_id) if isinstance(props, dict) else None
    return f"d{v}" if isinstance(v, int) and not isinstance(v, bool) else f"#{i}"


def validar_geojson(datos, expected_districts, *, propiedad_id: str = PROPIEDAD_ID, base_id: int = BASE_ID,
                    tope_solape_pares: int = TOPE_SOLAPE_PARES, tope_solape_m2: float = TOPE_SOLAPE_M2,
                    exigir_shapely: bool | None = None, huecos: bool = True) -> dict:
    """Valida un GeoJSON de distritos (bytes, str o dict ya leído). FALLA CERRADO: cualquier excepción interna es un error.

    Devuelve un dict serializable: `ok` (sin errores; los avisos no cuentan), `errores`, `avisos`, `distritos`, `esperados`, `invalidos`,
    `solapes` (pares, área en m², tope y los 10 mayores), `huecos` y `shapely` (versión o None).
    `exigir_shapely=None` lee `DDD_EXIGIR_GEOMETRIA`; con True, que shapely no esté instalado es un error.
    """
    res: dict = {"ok": False, "esperados": expected_districts, "distritos": 0, "errores": [], "avisos": [], "invalidos": [],
                 "solapes": None, "huecos": None, "shapely": None, "ids": None}
    try:
        _validar(datos, expected_districts, propiedad_id, base_id, tope_solape_pares, tope_solape_m2, _exigir(exigir_shapely), huecos, res)
    except Exception as exc:  # noqa: BLE001 - una puerta que se rompe no deja pasar
        res["errores"].append(f"validación interrumpida: {type(exc).__name__}: {exc}")
    res["ok"] = not res["errores"]
    return res


def validar_fichero(ruta, expected_districts, **opciones) -> dict:
    """`validar_geojson` sobre un fichero; si no se puede leer, devuelve el error (no lanza)."""
    try:
        datos = Path(ruta).read_bytes()
    except OSError as exc:
        return {"ok": False, "esperados": expected_districts, "distritos": 0, "errores": [f"no se puede leer {ruta}: {exc}"],
                "avisos": [], "invalidos": [], "solapes": None, "huecos": None, "shapely": None, "ids": None}
    return validar_geojson(datos, expected_districts, **opciones)


def validar_paquete(raiz, **opciones) -> dict:
    """Valida el GeoJSON de cada territorio de `raiz/INDEX.json` con K = `n_distritos` de ese territorio (ausente o 0: error).

    Un fichero que falta se omite aquí (de eso se ocupa la validación del paquete, que ya lo señala).
    """
    t0 = time.monotonic()
    raiz = Path(raiz)
    idx = json.loads((raiz / "INDEX.json").read_text(encoding="utf-8"))
    resultados = {}
    for t, e in idx["territorios"].items():
        f = raiz / e["geojson"]["ruta"]
        if f.is_file():
            resultados[t] = validar_fichero(f, e.get("n_distritos"), **opciones)
    return {"ok": all(r["ok"] for r in resultados.values()), "ficheros": len(resultados), "distritos": sum(r["distritos"] for r in resultados.values()),
            "invalidos": sum(len(r["invalidos"]) for r in resultados.values()),
            "pares_solapados": sum((r["solapes"] or {}).get("pares", 0) for r in resultados.values()),
            "area_solape_m2": round(sum((r["solapes"] or {}).get("area_m2", 0.0) for r in resultados.values()), 3),
            "huecos": sum((r["huecos"] or {}).get("n", 0) for r in resultados.values()),
            "segundos": round(time.monotonic() - t0, 1), "resultados": resultados}


def _anotaciones(resultado: dict, prefijo: str = "") -> None:
    for m in resultado["errores"]:
        print(f"::error::{prefijo}{m}", file=sys.stderr)
    for m in resultado["avisos"]:
        print(f"::warning::{prefijo}{m}", file=sys.stderr)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("fichero", nargs="?", type=Path, help="GeoJSON de distritos")
    ap.add_argument("--esperados", type=int, help="K: número de distritos esperado (obligatorio y > 0 con FICHERO)")
    ap.add_argument("--paquete", type=Path, help="directorio con INDEX.json y los GeoJSON de cada territorio")
    ap.add_argument("--propiedad-id", default=PROPIEDAD_ID)
    ap.add_argument("--base-id", type=int, default=BASE_ID)
    ap.add_argument("--tope-solape-pares", type=int, default=TOPE_SOLAPE_PARES)
    ap.add_argument("--tope-solape-m2", type=float, default=TOPE_SOLAPE_M2)
    ap.add_argument("--exigir-shapely", action="store_true", help=f"sin shapely es un error (también {ENV_EXIGIR}=1)")
    a = ap.parse_args(argv)
    if bool(a.fichero) == bool(a.paquete):
        ap.error("indica un FICHERO (con --esperados) o --paquete DIR, no ambos ni ninguno")
    op = dict(propiedad_id=a.propiedad_id, base_id=a.base_id, tope_solape_pares=a.tope_solape_pares, tope_solape_m2=a.tope_solape_m2,
              exigir_shapely=True if a.exigir_shapely else None)
    if a.paquete:
        res = validar_paquete(a.paquete, **op)
        for t, r in res["resultados"].items():
            _anotaciones(r, f"{t}: ")
    else:
        res = validar_fichero(a.fichero, a.esperados, **op)
        _anotaciones(res)
    res = {"herramienta": "validar_geojson_publico", "version": VERSION, **res}
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
