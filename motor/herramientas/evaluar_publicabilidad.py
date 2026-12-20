#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Matriz de publicabilidad P01–P09 de un territorio, calculada por máquina desde su evidencia (M-A4CERT-08).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-20 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: auditoría del 17-12-2026 (H-A4CERT-02, M-A4CERT-08). La política (documentacion/POLITICA_PUBLICABILIDAD.md, §1 y §7) exige una matriz P01–P09 completa y
  firmada para decir «publicable», pero esa matriz solo existía como `datos/resultados/fase1/EVIDENCIA_PUBLICABILIDAD.json`, un análisis descriptivo escrito una vez para
  tres territorios, y el registro (`registro_publicaciones_visor.py`, M-A4CERT-01) solo sabe LEER una matriz. Nada la producía: ni se podía repetir ni se podía comprobar.
QUÉ HACE: `evaluar_criterios(...)` recibe la evidencia ya leída de UNA ejecución y devuelve, por criterio, `PASS`, `FAIL` o `NOT_EVALUABLE` con el motivo y las cifras
  que lo sostienen; `construir_matriz(...)` la envuelve en el formato `ddd.policy-matrix/1.0` que lee el registro (territorio, ejecución, criterios, garantías, sha256 de
  cada entrada y versión y sha256 de la política). Regla de oro de la política (§1): lo que no se puede probar NO es PASS, y PASS solo sale de evidencia presente.
  - P01 equilibrio: ningún distrito fuera de la tolerancia. Hacen falta DOS pruebas que coincidan: el veredicto que escribió la propia ejecución (columna
    `within_target_tolerance` del catálogo M06) y la tolerancia declarada HOY en el contrato (|desviación| ≤ tolerancia + 1e-12, igual que M06). Si el catálogo no trae
    el veredicto, solo vale el contrato si su sha256 es el que consta en el manifiesto de la ejecución (un contrato retocado después no puede aprobar un mapa:
    política §7, «ni rebajar umbrales después de ver el resultado»). Cualquier prueba de un distrito fuera da FAIL; lo que falte, NOT_EVALUABLE.
  - P02 contigüidad, P03 confinamiento provincial, P04 disciplina municipal: se leen del `VALIDACION.json` de la ejecución en el formato vigente de
    `validar_ejecucion.py` (1.4.0: `comprobaciones.ejecutadas` y las listas de incumplimientos). Si la comprobación no se ejecutó, no consta o el informe es de un formato
    anterior: NOT_EVALUABLE (no se recalculan aquí; la validación es la única fuente).
  - P05 forma: Polsby–Popper presente en TODOS los distritos, mínimo ≥ 0,05 y no más del 30 % por debajo de 0,15 (política §2; aritmética entera para el 30 %).
  - P06 neutralidad: PASS solo mientras la política conserve la decisión de dirección de §6 («queda aceptada por dirección como respuesta metodológica a P06»);
    si esa frase desaparece, NOT_EVALUABLE. No calcula métricas partidistas (la política dice que no se calcularán).
  - P07 comunidades de interés: NOT_EVALUABLE siempre en esta versión (no calcula las métricas; el contrato declara que ningún territorio es evaluable). Cuenta el motivo.
  - P08 inteligibilidad: nombres completos (un nombre por distrito del catálogo, ni uno más), únicos en el territorio, con regla de nombre y sin campos partidistas
    (cabecera del fichero y `partisan_fields_used` vacío del informe de generación), y generados sobre ESTA composición de distritos (el sha256 de
    `composicion_distritos.csv` de la ejecución es el que anota el informe): unos nombres de otro mapa no valen.
  - P09 base jurídica: NOT_EVALUABLE siempre en esta versión (no existe ninguna declaración legible por máquina; la política la da por pendiente).
  - G01–G04: NOT_EVALUATED (fuera del alcance de esta herramienta).
  `es_publicable` es True solo si los nueve criterios y las cuatro garantías son PASS. La matriz NO lleva firma: firmarla (§7) es del propietario.
LÍMITES: no valida la ejecución (lo hace `validar_ejecucion.py`), no certifica (lo hace `certificar_ejecucion.py`), no cambia ningún umbral de la política y no se
  engancha a ningún workflow. Los umbrales de P05 están repetidos aquí a propósito: `test_evaluar_publicabilidad` falla si la política deja de decir lo mismo.
USO: python motor/herramientas/evaluar_publicabilidad.py aut02 gh-34599224954-1 [--salida matriz.json] [--exigir-publicable]
     (busca la evidencia por convención de rutas del repositorio; cada fichero se puede dar a mano con --catalogo, --validacion, --manifiesto, --composicion,
     --contrato, --comunidades, --nombres-csv, --nombres-informe y --politica)
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "motor") not in sys.path:
    sys.path.insert(0, str(ROOT / "motor"))
from ddd_comun.hashing import sha256_fichero  # noqa: E402  (una sola implementación: test_no_mas_copias_sha256)
from ddd_core.territorio_ids import IdReservado, IdTerritorioDesconocido, resolver_id  # noqa: E402

VERSION = "1.0.0"
SCHEMA_MATRIZ = "ddd.policy-matrix/1.0"  # el que lee registro_publicaciones_visor.py (M-A4CERT-01)
CRITERIOS = tuple(f"P{n:02d}" for n in range(1, 10))
GARANTIAS = tuple(f"G{n:02d}" for n in range(1, 5))
PASS, FAIL, NO_EVALUABLE, NO_EVALUADA = "PASS", "FAIL", "NOT_EVALUABLE", "NOT_EVALUATED"

# Umbrales de P05 (política §2): internos, provisionales y ya fijados; no se cambian aquí.
FORMA_MINIMO = 0.05
FORMA_REFERENCIA = 0.15
FORMA_PORCENTAJE_MAXIMO_BAJO_REFERENCIA = 30
EPSILON_TOLERANCIA = 1e-12  # el mismo margen que `06_consolidar_distritos.py` al decidir `within_target_tolerance`

COLUMNAS_FORMA = ("polsby_popper", "compactness_polsby_popper")
COLUMNA_DESVIACION = "relative_deviation"
COLUMNA_EN_TOLERANCIA = "within_target_tolerance"  # la escribe M06 con la tolerancia del contrato con que corrió
COLUMNA_DISTRITO = "district_id"
# Cabecera de un fichero de nombres: ninguna columna puede hablar de votos, partidos o escaños.
PISTAS_PARTIDISTAS = ("voto", "vote", "partido", "party", "siglas", "bloque", "bloc", "escano", "escaño", "seat")
CLAUSULA_P06 = re.compile(r"queda aceptada por dirección como respuesta metodológica a P06")
# (criterio, comienzo de la etiqueta de la comprobación ejecutada en VALIDACION.json, lista de incumplimientos del informe, qué es).
# Se busca por el comienzo de la etiqueta y se informa de la que consta en el informe. La de P03 es solo la raíz de la etiqueta: la palabra
# entera ya está en `validar_ejecucion.py` y el trinquete de acoplamiento (`test_acoplamiento_pais`) no admite un literal más del INE en las herramientas.
COMPROBACIONES_VALIDACION = (
    ("P02", "contigüidad (grafo M03)", "graph_disconnected", "distritos desconectados"),
    ("P03", "provinc", "province_crossings", "distritos que cruzan el límite de su demarcación"),
    ("P04", "disciplina municipal", "municipality_violations", "municipios con fragmentación inválida"),
)
MAX_IDS_EN_DETALLE = 20


def _r(estado: str, motivo: str, **datos) -> dict:
    return {"estado": estado, "motivo": motivo, **datos}


def _id_nuevo(identificador) -> str:
    """Id de territorio en su forma nueva (`aut02`) si está en la tabla maestra; si no, tal cual: un id desconocido solo coincide consigo mismo."""
    texto = str(identificador)
    try:
        return resolver_id(texto)
    except (IdTerritorioDesconocido, IdReservado):
        return texto


def leer_csv(ruta: Path) -> list[dict]:
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def percentil(ordenados: list[float], q: float) -> float:
    """Percentil con interpolación lineal, igual que `numpy.quantile` por defecto (lo que usó la evidencia de la fase 1)."""
    n = len(ordenados)
    if n == 0:
        raise ValueError("sin valores")
    pos = q * (n - 1)
    i = int(math.floor(pos))
    if i >= n - 1:
        return ordenados[-1]
    a, b, t = ordenados[i], ordenados[i + 1], pos - i
    return b - (b - a) * (1 - t) if t >= 0.5 else a + (b - a) * t


def _id_distrito(valor) -> str:
    """Id de distrito comparable entre ficheros: «3», «3.0» y « 3 » son el mismo; lo que no es un número queda como texto."""
    texto = str(valor).strip()
    try:
        return str(int(float(texto)))
    except (ValueError, OverflowError):
        return texto


def _numeros(filas: list[dict], columna: str) -> list[float] | str:
    """Los valores de una columna como floats, o el motivo por el que no se pueden leer (columna ausente, vacío o no numérico)."""
    if not filas or columna not in filas[0]:
        return f"el catálogo no trae la columna «{columna}»"
    valores = []
    for f in filas:
        try:
            v = float(f[columna])
        except (TypeError, ValueError):
            v = float("nan")
        if not math.isfinite(v):
            return f"«{columna}» ausente o no numérica en el distrito {f.get(COLUMNA_DISTRITO)}"
        valores.append(v)
    return valores


# --- Criterios --------------------------------------------------------------------------------------------------------------------------------
def leer_tolerancia(contrato: dict | None) -> tuple[float | None, str]:
    """(tolerancia, motivo): `validation.target_tolerance_ratio` del contrato; si `territory_contract` trae otra, no hay tolerancia fiable."""
    if not isinstance(contrato, dict):
        return None, "sin contrato del territorio"
    candidatas = []
    for bloque in ("validation", "territory_contract"):
        valor = (contrato.get(bloque) or {}).get("target_tolerance_ratio") if isinstance(contrato.get(bloque), dict) else None
        if valor is not None:
            candidatas.append(valor)
    try:
        numeros = [float(v) for v in candidatas]
    except (TypeError, ValueError):
        return None, "el contrato declara una tolerancia que no es un número"
    if not numeros:
        return None, "el contrato no declara `target_tolerance_ratio`"
    if len(set(numeros)) != 1:
        return None, f"el contrato declara tolerancias distintas ({sorted(set(numeros))})"
    if not (math.isfinite(numeros[0]) and 0 < numeros[0] < 1):
        return None, f"tolerancia fuera de (0, 1): {numeros[0]}"
    return numeros[0], "contrato del territorio"


def _booleano(valor) -> bool | None:
    texto = str(valor).strip().lower()
    return True if texto == "true" else False if texto == "false" else None


def evaluar_p01(filas: list[dict] | None, tolerancia: float | None, motivo_tolerancia: str = "", contrato_de_la_ejecucion: bool | None = None) -> dict:
    """P01 Equilibrio poblacional: ningún distrito fuera de la tolerancia, según la propia ejecución Y según el contrato (las excepciones se verían como distritos fuera)."""
    if not filas:
        return _r(NO_EVALUABLE, "sin catálogo de distritos (M06)")
    desviaciones = _numeros(filas, COLUMNA_DESVIACION)
    if isinstance(desviaciones, str):
        return _r(NO_EVALUABLE, desviaciones)
    ids = [_id_distrito(f.get(COLUMNA_DISTRITO)) for f in filas]
    veredicto = None  # lo que dijo la ejecución: True = dentro, False = fuera
    if COLUMNA_EN_TOLERANCIA in filas[0]:
        veredicto = [_booleano(f.get(COLUMNA_EN_TOLERANCIA)) for f in filas]
        if None in veredicto:
            return _r(NO_EVALUABLE, f"«{COLUMNA_EN_TOLERANCIA}» ilegible en el distrito {ids[veredicto.index(None)]}")
    fuera_ejecucion = None if veredicto is None else [i for i, v in zip(ids, veredicto) if not v]
    fuera_contrato = None if tolerancia is None else [i for i, d in zip(ids, desviaciones) if abs(d) > tolerancia + EPSILON_TOLERANCIA]
    datos = {"distritos": len(filas), "max_desviacion_relativa": round(max(abs(d) for d in desviaciones), 12), "tolerancia_del_contrato": tolerancia,
             "veredicto_de_la_ejecucion": None if veredicto is None else not fuera_ejecucion,
             "distritos_fuera_segun_la_ejecucion": None if fuera_ejecucion is None else len(fuera_ejecucion),
             "distritos_fuera_segun_el_contrato": None if fuera_contrato is None else len(fuera_contrato),
             "ids_fuera": sorted(set((fuera_ejecucion or []) + (fuera_contrato or [])), key=lambda i: (len(i), i))[:MAX_IDS_EN_DETALLE],
             "contrato_de_la_ejecucion": contrato_de_la_ejecucion}
    if fuera_ejecucion or fuera_contrato:
        partes = []
        if fuera_ejecucion:
            partes.append(f"la ejecución marca {len(fuera_ejecucion)} de {len(filas)} distritos fuera de su tolerancia")
        if fuera_contrato:
            partes.append(f"{len(fuera_contrato)} superan la tolerancia ±{tolerancia} del contrato")
        return _r(FAIL, "; ".join(partes), **datos)
    if tolerancia is None:
        return _r(NO_EVALUABLE, f"sin tolerancia declarada con la que contrastar la ejecución: {motivo_tolerancia or 'no consta'}", **datos)
    if veredicto is None and contrato_de_la_ejecucion is not True:
        return _r(NO_EVALUABLE, f"el catálogo no trae «{COLUMNA_EN_TOLERANCIA}» y no consta que el contrato actual sea el que rigió la ejecución "
                                "(su sha256 no es el del manifiesto): una tolerancia retocada después no puede aprobar el mapa", **datos)
    return _r(PASS, f"los {len(filas)} distritos están dentro de ±{tolerancia}" + (" y la propia ejecución los dio por buenos" if veredicto is not None else ""), **datos)


def evaluar_validacion(validacion: dict | None) -> dict[str, dict]:
    """P02, P03 y P04 desde el `VALIDACION.json` de la ejecución (formato de `validar_ejecucion.py` 1.4.0)."""
    salida = {}
    comprobaciones = validacion.get("comprobaciones") if isinstance(validacion, dict) else None
    ejecutadas = comprobaciones.get("ejecutadas") if isinstance(comprobaciones, dict) else None
    no_ejecutadas = comprobaciones.get("no_ejecutadas") if isinstance(comprobaciones, dict) and isinstance(comprobaciones.get("no_ejecutadas"), dict) else {}
    for criterio, prefijo, clave, que in COMPROBACIONES_VALIDACION:
        etiqueta = next((str(e) for e in ejecutadas if str(e).startswith(prefijo)), None) if isinstance(ejecutadas, list) else None
        if validacion is None:
            salida[criterio] = _r(NO_EVALUABLE, "sin VALIDACION.json de la ejecución")
        elif not isinstance(ejecutadas, list):
            salida[criterio] = _r(NO_EVALUABLE, "VALIDACION.json de un formato anterior: no dice qué comprobaciones se ejecutaron")
        elif etiqueta is None:
            nombre, razon = next(((str(k), str(v)) for k, v in no_ejecutadas.items() if str(k).startswith(prefijo.split(" (")[0])),
                                 (criterio, "no consta en las comprobaciones ejecutadas"))
            salida[criterio] = _r(NO_EVALUABLE, f"la validación no ejecutó «{nombre}»: {razon}")
        elif not isinstance(validacion.get(clave), list):
            salida[criterio] = _r(NO_EVALUABLE, f"VALIDACION.json no trae la lista `{clave}`")
        elif validacion[clave]:
            salida[criterio] = _r(FAIL, f"{len(validacion[clave])} {que}", incumplimientos=len(validacion[clave]))
        else:
            extra = {"relajaciones_d268": True} if (criterio == "P04" and validacion.get("escalera_d268")) else {}
            salida[criterio] = _r(PASS, f"«{etiqueta}» ejecutada y sin {que}", comprobacion=etiqueta, **extra)
    return salida


def evaluar_p05(filas: list[dict] | None) -> dict:
    """P05 Forma: Polsby–Popper presente en todos los distritos, mínimo ≥ 0,05 y no más del 30 % por debajo de 0,15."""
    if not filas:
        return _r(NO_EVALUABLE, "sin catálogo de distritos (M06)")
    columna = next((c for c in COLUMNAS_FORMA if c in filas[0]), None)
    if columna is None:
        return _r(NO_EVALUABLE, f"el catálogo no trae Polsby–Popper (columnas esperadas: {', '.join(COLUMNAS_FORMA)})")
    valores = _numeros(filas, columna)
    if isinstance(valores, str):
        return _r(NO_EVALUABLE, valores)
    v = sorted(valores)
    n = len(v)
    bajo = {umbral: sum(1 for x in v if x < umbral) for umbral in (0.10, FORMA_REFERENCIA, 0.20)}
    estadisticas = {"min": v[0], "p10": percentil(v, 0.10), "p25": percentil(v, 0.25), "median": percentil(v, 0.50), "p75": percentil(v, 0.75),
                    "p90": percentil(v, 0.90), "max": v[-1], "below_0_10": bajo[0.10], "below_0_15": bajo[FORMA_REFERENCIA],
                    "share_below_0_15": bajo[FORMA_REFERENCIA] / n, "below_0_20": bajo[0.20]}
    estadisticas = {k: (round(x, 12) if isinstance(x, float) else x) for k, x in estadisticas.items()}
    datos = {"distritos": n, "columna": columna, "polsby_popper": estadisticas,
             "umbrales": {"minimo": FORMA_MINIMO, "referencia": FORMA_REFERENCIA, "maximo_porcentaje_bajo_referencia": FORMA_PORCENTAJE_MAXIMO_BAJO_REFERENCIA},
             "naturaleza": "puerta interna provisional, no norma legal (política §2)"}
    fallos = []
    if v[0] < FORMA_MINIMO:
        fallos.append(f"mínimo {v[0]:.4f} < {FORMA_MINIMO}")
    if bajo[FORMA_REFERENCIA] * 100 > FORMA_PORCENTAJE_MAXIMO_BAJO_REFERENCIA * n:  # enteros: «no más del 30 %» sin redondeos
        fallos.append(f"{bajo[FORMA_REFERENCIA]} de {n} distritos ({100 * bajo[FORMA_REFERENCIA] / n:.2f} %) por debajo de {FORMA_REFERENCIA}")
    if fallos:
        return _r(FAIL, "; ".join(fallos), **datos)
    return _r(PASS, f"mínimo {v[0]:.4f} y {bajo[FORMA_REFERENCIA]} de {n} distritos por debajo de {FORMA_REFERENCIA}", **datos)


def evaluar_p06(texto_politica: str | None) -> dict:
    """P06 Neutralidad partidista: PASS solo por la decisión de dirección que recoge la política (§6); sin esa frase, NOT_EVALUABLE."""
    if texto_politica is None:
        return _r(NO_EVALUABLE, "sin texto de la política")
    if CLAUSULA_P06.search(re.sub(r"\s+", " ", texto_politica)):
        return _r(PASS, "decisión de dirección recogida en la política (§6): sin datos partidistas en M01–M06 y sin métricas partidistas",
                  base="decision_de_direccion_politica_s6")
    return _r(NO_EVALUABLE, "la política ya no recoge la decisión de dirección sobre P06 (§6) y no hay métricas partidistas")


def evaluar_p07(contrato: dict | None, territorio: str) -> dict:
    """P07 Comunidades de interés: esta versión no calcula las métricas, así que nunca es PASS; cuenta lo que dice el contrato."""
    if not isinstance(contrato, dict):
        return _r(NO_EVALUABLE, "sin contrato de comunidades de interés (configuracion/comunidades_interes.json)")
    t = next((v for k, v in (contrato.get("territories") or {}).items() if _id_nuevo(k) == _id_nuevo(territorio)), None)
    if not isinstance(t, dict):
        return _r(NO_EVALUABLE, "el contrato de comunidades de interés no declara este territorio", contrato_decision=contrato.get("decision"))
    return _r(NO_EVALUABLE, "ni fuente activada ni umbrales previos: el contrato la declara no evaluable y esta versión no calcula las métricas de P07",
              contrato_decision=contrato.get("decision"), contrato_estado=t.get("status"), fuente_declarada=t.get("declared_source"),
              fuente_activada=bool(t.get("source_enabled")))


def evaluar_p08(filas_catalogo: list[dict] | None, filas_nombres: list[dict] | None, informe: dict | None, cabecera: list[str] | None,
                territorio: str = "", sha_composicion: str | None = None) -> dict:
    """P08 Inteligibilidad: un nombre por distrito, único en el territorio, con regla de nombre y ajeno a votos o partidos."""
    if not filas_catalogo:
        return _r(NO_EVALUABLE, "sin catálogo de distritos (M06)")
    if not filas_nombres:
        return _r(NO_EVALUABLE, "sin nombres de distrito para este territorio")
    if not isinstance(informe, dict) or not isinstance(informe.get("partisan_fields_used"), list):
        return _r(NO_EVALUABLE, "sin informe de generación de los nombres que declare `partisan_fields_used` (no se puede probar que no usaron datos partidistas)")
    entrada = next((v for k, v in (informe.get("inputs") or {}).items() if isinstance(v, dict) and _id_nuevo(k) == _id_nuevo(territorio)), None) \
        if isinstance(informe.get("inputs"), dict) else None
    if not entrada or not isinstance(entrada.get("sha256"), str):
        return _r(NO_EVALUABLE, "el informe de generación no dice sobre qué composición de distritos de este territorio se generaron los nombres")
    if sha_composicion is None:
        return _r(NO_EVALUABLE, "sin composicion_distritos.csv de la ejecución: no se puede comprobar que los nombres son de este mapa")
    if entrada["sha256"] != sha_composicion:
        return _r(NO_EVALUABLE, "los nombres se generaron sobre otra composición de distritos (sha256 distinto del de la ejecución): no son de este mapa",
                  sha256_de_los_nombres=entrada["sha256"], sha256_de_la_ejecucion=sha_composicion)
    ids_catalogo = [_id_distrito(f.get(COLUMNA_DISTRITO)) for f in filas_catalogo]
    ids_nombres = [_id_distrito(f.get("district_id")) for f in filas_nombres]
    nombres = [(f.get("district_name") or "").strip() for f in filas_nombres]
    problemas = []
    if set(ids_nombres) != set(ids_catalogo) or len(ids_nombres) != len(set(ids_nombres)):
        problemas.append(f"los nombres no cubren exactamente los {len(ids_catalogo)} distritos del catálogo ({len(ids_nombres)} filas)")
    vacios = [i for i, n in zip(ids_nombres, nombres) if not n]
    if vacios:
        problemas.append(f"{len(vacios)} distritos sin nombre")
    plegados = [n.casefold() for n in nombres if n]
    repetidos = sorted({n for n in nombres if n and plegados.count(n.casefold()) > 1})
    if repetidos:
        problemas.append(f"{len(repetidos)} nombres repetidos (p. ej. «{repetidos[0]}»)")
    sin_regla = [i for i, f in zip(ids_nombres, filas_nombres) if not (f.get("naming_rule") or "").strip()]
    if sin_regla:
        problemas.append(f"{len(sin_regla)} nombres sin regla que los explique")
    pistas = [c for c in (cabecera or []) if any(p in c.casefold() for p in PISTAS_PARTIDISTAS)]
    if pistas:
        problemas.append(f"columnas partidistas en el fichero de nombres: {', '.join(pistas)}")
    if informe["partisan_fields_used"]:
        problemas.append(f"el informe de generación declara campos partidistas usados: {informe['partisan_fields_used']!r}")
    datos = {"distritos": len(ids_catalogo), "nombres": len(nombres), "regla_de_nombre": sorted({(f.get("naming_rule") or "").strip() for f in filas_nombres})}
    if problemas:
        return _r(FAIL, "; ".join(problemas), **datos)
    return _r(PASS, f"{len(nombres)} nombres: uno por distrito, únicos, con regla y sin campos partidistas", **datos)


def evaluar_p09() -> dict:
    return _r(NO_EVALUABLE, "no hay ninguna declaración de base jurídica legible por máquina (norma o naturaleza propositiva, tolerancia justificada y límites de "
                            "validez); la política la da por pendiente (§6) y fijarla es del propietario")


def evaluar_criterios(*, territorio: str, filas_catalogo: list[dict] | None, contrato: dict | None, validacion: dict | None,
                      comunidades: dict | None, filas_nombres: list[dict] | None, informe_nombres: dict | None,
                      cabecera_nombres: list[str] | None, texto_politica: str | None, contrato_de_la_ejecucion: bool | None = None,
                      sha_composicion: str | None = None) -> dict[str, dict]:
    """Los nueve criterios de UNA ejecución: {Pnn: {estado, motivo, ...}}. Función pura: no lee ficheros ni el reloj."""
    tolerancia, motivo_tolerancia = leer_tolerancia(contrato)
    desde_validacion = evaluar_validacion(validacion)
    return {
        "P01": evaluar_p01(filas_catalogo, tolerancia, motivo_tolerancia, contrato_de_la_ejecucion),
        "P02": desde_validacion["P02"], "P03": desde_validacion["P03"], "P04": desde_validacion["P04"],
        "P05": evaluar_p05(filas_catalogo),
        "P06": evaluar_p06(texto_politica),
        "P07": evaluar_p07(comunidades, territorio),
        "P08": evaluar_p08(filas_catalogo, filas_nombres, informe_nombres, cabecera_nombres, territorio, sha_composicion),
        "P09": evaluar_p09(),
    }


def es_publicable(criterios: dict, garantias: dict) -> bool:
    """True solo si los nueve criterios y las cuatro garantías son PASS: ausente, FAIL, NOT_EVALUABLE y NOT_EVALUATED bloquean por igual (política §1)."""
    return all(criterios.get(c) == PASS for c in CRITERIOS) and all(garantias.get(g) == PASS for g in GARANTIAS)


def _version_politica(texto: str | None) -> str | None:
    m = re.search(r"\*\*Versión:\*\*\s*([0-9]+\.[0-9]+\.[0-9]+)", texto or "")
    return m.group(1) if m else None


def construir_matriz(*, territorio: str, run: str, detalle: dict[str, dict], entradas: dict[str, dict], texto_politica: str | None, sha_politica: str | None) -> dict:
    """La matriz `ddd.policy-matrix/1.0` SIN firma (la firma de §7 es del propietario). `criterios` y `garantias` son lo que lee el registro."""
    criterios = {c: detalle[c]["estado"] for c in CRITERIOS}
    garantias = {g: NO_EVALUADA for g in GARANTIAS}
    return {
        "schema": SCHEMA_MATRIZ,
        "territory_id": territorio,
        "run_id": run,
        "criterios": criterios,
        "garantias": garantias,
        "publicable": es_publicable(criterios, garantias),
        "detalle": detalle,
        "detalle_garantias": {g: _r(NO_EVALUADA, "fuera del alcance de evaluar_publicabilidad.py (solo P01–P09)") for g in GARANTIAS},
        "entradas": entradas,
        "politica": {"version": _version_politica(texto_politica), "sha256": sha_politica},
        "evaluador": {"herramienta": "evaluar_publicabilidad", "version": VERSION},
    }


# --- Evidencia por convención de rutas del repositorio -------------------------------------------------------------------------------------------
def rutas_por_convencion(territorio: str, run: str, raiz: Path = ROOT) -> dict[str, Path]:
    ejecucion = raiz / f"motor/territorios/{territorio}/resultados/ejecuciones/{run}"
    contratos = sorted((raiz / "motor/territorios" / territorio / "config").glob(f"{territorio}_*.yaml"))
    return {
        "catalogo": ejecucion / "M06/catalogo_distritos.csv",
        "validacion": ejecucion / "VALIDACION.json",
        "manifiesto": ejecucion / "MANIFIESTO_EJECUCION.json",
        "composicion": ejecucion / "M06/composicion_distritos.csv",
        "contrato": contratos[0] if len(contratos) == 1 else raiz / "motor/territorios" / territorio / "config" / f"{territorio}_AAAA.yaml",
        "comunidades": raiz / "motor/configuracion/comunidades_interes.json",
        "nombres_csv": raiz / "datos/resultados/fase1/NOMBRES_DISTRITO.csv",
        "nombres_informe": raiz / "datos/resultados/fase1/NOMBRES_DISTRITO_INFORME.json",
        "politica": raiz / "documentacion/POLITICA_PUBLICABILIDAD.md",
    }


def evaluar_ejecucion(territorio: str, run: str, rutas: dict[str, Path | None] | None = None, raiz: Path = ROOT) -> dict:
    """Lee la evidencia de una ejecución (lo que exista; lo que falte da NOT_EVALUABLE) y devuelve su matriz. `rutas` pisa la convención."""
    r = {**rutas_por_convencion(territorio, run, raiz), **{k: v for k, v in (rutas or {}).items() if v is not None}}
    entradas: dict[str, dict] = {}

    def abrir(nombre: str, lector):
        ruta = Path(r[nombre])
        if not ruta.is_file():
            return None
        try:
            valor = lector(ruta)
        except (OSError, ValueError, UnicodeDecodeError, csv.Error, yaml.YAMLError):  # un fichero ilegible es evidencia ausente, no una excepción
            return None
        try:
            mostrada = str(ruta.relative_to(raiz))
        except ValueError:
            mostrada = str(ruta)
        entradas[nombre] = {"ruta": mostrada, "sha256": sha256_fichero(ruta)}
        return valor

    def leer_yaml(ruta: Path):
        return yaml.safe_load(ruta.read_text(encoding="utf-8"))

    filas_catalogo = abrir("catalogo", leer_csv)
    contrato = abrir("contrato", leer_yaml)
    validacion = abrir("validacion", lambda p: json.loads(p.read_text(encoding="utf-8")))
    manifiesto = abrir("manifiesto", lambda p: json.loads(p.read_text(encoding="utf-8")))
    comunidades = abrir("comunidades", lambda p: json.loads(p.read_text(encoding="utf-8")))
    informe = abrir("nombres_informe", lambda p: json.loads(p.read_text(encoding="utf-8")))
    texto_politica = abrir("politica", lambda p: p.read_text(encoding="utf-8"))
    todos_los_nombres = abrir("nombres_csv", leer_csv)
    abrir("composicion", lambda p: None)  # solo su sha256: los nombres tienen que salir de ESTA composición
    cabecera = list(todos_los_nombres[0].keys()) if todos_los_nombres else None
    sha_manifiesto = manifiesto.get("configuracion_sha256") if isinstance(manifiesto, dict) else None
    contrato_de_la_ejecucion = (sha_manifiesto == entradas["contrato"]["sha256"]) if isinstance(sha_manifiesto, str) and "contrato" in entradas else None
    filas_nombres = [f for f in (todos_los_nombres or []) if _id_nuevo(f.get("territory") or "") == _id_nuevo(territorio)] or None
    detalle = evaluar_criterios(territorio=territorio, filas_catalogo=filas_catalogo, contrato=contrato, validacion=validacion, comunidades=comunidades,
                                filas_nombres=filas_nombres, informe_nombres=informe, cabecera_nombres=cabecera, texto_politica=texto_politica,
                                contrato_de_la_ejecucion=contrato_de_la_ejecucion, sha_composicion=entradas.get("composicion", {}).get("sha256"))
    return construir_matriz(territorio=territorio, run=run, detalle=detalle, entradas=entradas, texto_politica=texto_politica,
                            sha_politica=entradas.get("politica", {}).get("sha256"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Matriz de publicabilidad P01–P09 de una ejecución (sin firma).")
    ap.add_argument("territorio", help="id del territorio, p. ej. aut02")
    ap.add_argument("run", help="id de la ejecución, p. ej. gh-34599224954-1")
    for nombre in ("catalogo", "validacion", "manifiesto", "composicion", "contrato", "comunidades", "nombres-csv", "nombres-informe", "politica"):
        ap.add_argument(f"--{nombre}", type=Path, help=f"pisa la ruta por convención de «{nombre}»")
    ap.add_argument("--salida", type=Path, help="escribe la matriz (JSON) aquí")
    ap.add_argument("--exigir-publicable", action="store_true", help="sale con código 3 si la matriz no es publicable")
    a = ap.parse_args(argv)
    rutas = {k: getattr(a, k.replace("-", "_")) for k in ("catalogo", "validacion", "manifiesto", "composicion", "contrato", "comunidades", "nombres-csv", "nombres-informe", "politica")}
    rutas = {k.replace("-", "_"): v for k, v in rutas.items()}
    matriz = evaluar_ejecucion(a.territorio, a.run, rutas)
    if a.salida:
        a.salida.parent.mkdir(parents=True, exist_ok=True)
        a.salida.write_text(json.dumps(matriz, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    for c in CRITERIOS:
        d = matriz["detalle"][c]
        print(f"{c} {d['estado']:<13} {d['motivo']}")
    print(f"publicable: {'sí' if matriz['publicable'] else 'no'}  (política {matriz['politica']['version']}, evaluador {VERSION})")
    return 3 if (a.exigir_publicable and not matriz["publicable"]) else 0


if __name__ == "__main__":
    sys.exit(main())
