#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verificador independiente desde `datos/abiertos`: ganador y doble vuelta reproducidos por un tercero (M-A5-11, parte verificable).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: H-A5-09 de la auditoría del 18-12-2026: un tercero no podía reconstruir ganador ni doble vuelta desde `datos/abiertos` solo, ni saber si lo publicado coincide con M08.
ANTERIOR: ninguna (fichero nuevo)
QUÉ HACE: recalcula, solo con la biblioteca estándar y SIN importar nada del motor (es una segunda implementación escrita desde la regla documentada), lo que `datos/abiertos` dice de la elección de 2023:
  1. Coherencia interna: `INDEX.json` ↔ `<nac>/resultados.csv` (sha256, distritos 1..K, ganador y población de cada distrito, `porcentaje_ganador` = 100 · votos_ganador / votos_totales).
  2. Ganador por distrito: el partido con más votos de `votos/votos_partido_distrito.csv` (M07: ganador = máximo de la suma de votos por partido; empate exacto = «empate técnico», el publicado debe ser uno de
     los empatados) y sus votos, comparados con `resultados.csv`. Un voto publicado MENOR que el de los partidos es una brecha (H-A5-02): se declara en `INDEX.json` (`conservacion`, M-A5-05) o es discrepancia;
     MAYOR siempre es discrepancia.
  3. M08: `datos/resultados/<nac>.csv` (hoja de ganadores, ids internos 0..K-1 = público − 1) igual a `resultados.csv` y con el sha256 de `fuente_sha256`; `<nac>_partidos.csv` igual a los votos del paquete.
  4. Doble vuelta (README «Doble vuelta» y método público: >50 % de los votos a candidaturas gana en primera vuelta; si no, pasan los dos más votados y cada candidatura eliminada transfiere todos sus votos
     al finalista de su bloque, o se abstiene; empate: orden alfabético con `empate=true`) en los tres escenarios (dv_base, dv_A «tres bloques», dv_B «dos bloques»), con la tabla de bloques y los alias, y
     comparada con la salida de doble vuelta que se indique (por defecto `doble_vuelta.csv` junto a los votos).
  Salida: tabla por territorio, cobertura («N de M distritos») y lo que NO se puede comprobar. Falla cerrado: código 1 con alguna discrepancia; 2 si falta algo necesario (votos por partido, M08, referencia de doble
  vuelta, un fichero) o no se ha comprobado ningún distrito; 0 solo si todo lo comprobable coincide. No escribe nada.
  No cubre (se imprime siempre): el mapa (los GeoJSON no se leen), la fuente oficial de los votos (lo hace el contraste con el BOE), la doble vuelta publicada en R2 (P75), ni otras elecciones; la tabla de bloques y los
  alias se leen de `motor/configuracion/` porque `datos/abiertos` no los publica.
USO: python motor/herramientas/verificar_desde_abiertos.py [--abiertos datos/abiertos] [--votos DIR] [--m08 datos/resultados] [--bloques CSV] [--alias CSV] [--doble-vuelta CSV]
     [--territorio nacNN ...] [--sin-referencias] [--detalle]
  `--votos`: carpeta con `votos_partido_distrito.csv` (por defecto `<abiertos>/votos/`; el paquete de la P40 la trae, el árbol no). `--sin-referencias`: no compara con M08 ni con una doble vuelta publicada.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ELECCION = "202307"
F_VOTOS = "votos_partido_distrito.csv"
F_DV = "doble_vuelta.csv"
COLUMNAS_VOTOS = ("territorio", "eleccion", "distrito", "partido", "votos")
COLUMNAS_RESULTADOS = ("distrito", "poblacion", "votos_totales", "ganador", "votos_ganador", "porcentaje_ganador")
BLOQUES = ("Izquierdas", "Nacionalistas", "Derecha nacional")
ESCENARIOS = {"dv_base": frozenset(), "dv_A": frozenset(BLOQUES), "dv_B": frozenset({"Izquierdas", "Derecha nacional"})}  # sin coaliciones / tres bloques / dos bloques
CAMPOS_DV = ("vuelta_decisiva", "candidatura_ganadora", "bloque_ganador", "votos_1v", "finalista_a", "finalista_b", "votos_a_2v", "votos_b_2v", "votos_abstencion", "empate")
TOPE_SIN_CASAR_PCT = 0.5  # mismo valor que `MAX_SIN_CASAR_PCT_DEFECTO` de doble_vuelta.py 1.7.1 (M-A5-06): copia, no criterio nuevo
TOLERANCIA_PORCENTAJE = 0.00006  # `porcentaje_ganador` se escribe con 4 decimales: media unidad del último + margen de coma flotante
NO_CUBRE = (
    "el mapa: los GeoJSON no se leen, así que no se comprueba que cada sección esté en el distrito que dicen los votos",
    "que los votos por partido sean los de la fuente oficial: eso lo contrasta con el BOE `contraste_boe_historico.py`, no este verificador",
    "la doble vuelta publicada en R2 (P75, `motor/configuracion/doble_vuelta_publicada.json`): no hay copia en el árbol; solo se compara con la salida que se indique",
    "otras elecciones: `resultados.csv` solo trae el ganador de 2023; las filas de otras elecciones del paquete de votos se ignoran",
    "la tabla de bloques y los alias de partidos no están en `datos/abiertos`: se leen de los ficheros indicados (sha256 impreso) y su contenido es decisión del propietario",
)


class EntradaInvalida(ValueError):
    """Un fichero de entrada no tiene el formato esperado (no se puede ni comparar): el verificador sale con 2."""


def sha256_de(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def leer_csv(ruta: Path, columnas: tuple[str, ...] = ()) -> list[dict]:
    with open(ruta, encoding="utf-8", newline="") as f:
        lector = csv.DictReader(f)
        falta = [c for c in columnas if c not in (lector.fieldnames or [])]
        if falta:
            raise EntradaInvalida(f"{ruta.name}: faltan las columnas {', '.join(falta)}")
        return list(lector)


def entero(texto, donde: str) -> int:
    t = (texto or "").strip()
    if not re.fullmatch(r"[0-9]+", t):
        raise EntradaInvalida(f"{donde}: «{texto}» no es un entero sin signo")
    return int(t)


def problema(codigo: str, territorio: str | None, distrito: int | None, detalle: str) -> dict:
    return {"codigo": codigo, "territorio": territorio, "distrito": distrito, "detalle": detalle}


# --- la cuenta, escrita aparte del motor ------------------------------------------------------------------------------
def lideres(votos: dict[str, int]) -> tuple[list[str], int, int]:
    """(partidos con el máximo en orden alfabético, votos del máximo, suma de votos) de un distrito; solo cuentan los partidos con votos > 0."""
    vivos = {p: v for p, v in votos.items() if v > 0}
    if not vivos:
        return [], 0, 0
    top = max(vivos.values())
    return sorted(p for p, v in vivos.items() if v == top), top, sum(vivos.values())


def doble_vuelta(votos: dict[str, int], bloque_de: dict[str, str], unidos: frozenset) -> dict[str, str]:
    """Resuelve un distrito en un escenario (`unidos` = bloques coaligados) con la regla pública; devuelve los `CAMPOS_DV` como texto."""
    cand: dict[str, int] = defaultdict(int)
    bloque: dict[str, str] = {}
    for p, v in votos.items():
        if v <= 0:
            continue
        b = bloque_de.get(p, "")
        k = "bloque:" + b if b and b in unidos else p
        cand[k] += v
        bloque[k] = b
    vacio = {c: "" for c in CAMPOS_DV}
    total = sum(cand.values())
    if total == 0:
        return {**vacio, "votos_1v": "0", "votos_abstencion": "0", "empate": "false"}
    orden = sorted(cand, key=lambda k: (-cand[k], k))  # más votos primero; empate: orden alfabético de la clave
    primero = orden[0]
    if 2 * cand[primero] > total or len(orden) == 1:  # «supera la mitad»: la mitad exacta no basta
        return {**vacio, "vuelta_decisiva": "1", "candidatura_ganadora": primero, "bloque_ganador": bloque[primero], "votos_1v": str(cand[primero]),
                "votos_abstencion": "0", "empate": "false"}
    a, b = orden[0], orden[1]
    final = {a: cand[a], b: cand[b]}
    abstencion = 0
    for k in orden[2:]:
        hermanos = [f for f in (a, b) if bloque[k] and bloque[f] == bloque[k]]
        if not hermanos:
            abstencion += cand[k]  # sin bloque o sin finalista de su bloque
        else:  # con dos finalistas de su bloque, al más votado en primera vuelta (empate: alfabético)
            final[sorted(hermanos, key=lambda f: (-cand[f], f))[0]] += cand[k]
    gana = sorted(final, key=lambda k: (-final[k], k))[0]
    empate = final[a] == final[b] or (len(orden) > 2 and cand[orden[1]] == cand[orden[2]])
    return {"vuelta_decisiva": "2", "candidatura_ganadora": gana, "bloque_ganador": bloque[gana], "votos_1v": str(cand[primero]), "finalista_a": a, "finalista_b": b,
            "votos_a_2v": str(final[a]), "votos_b_2v": str(final[b]), "votos_abstencion": str(abstencion), "empate": "true" if empate else "false"}


# --- entradas -----------------------------------------------------------------------------------------------------------
def votos_del_paquete(ruta: Path) -> tuple[dict[str, dict[int, dict[str, int]]], list[dict], int]:
    """(nac → distrito público → partido → votos de ELECCION, problemas de filas, filas de otras elecciones ignoradas)."""
    out: dict[str, dict[int, dict[str, int]]] = defaultdict(lambda: defaultdict(dict))
    malos, ignoradas = [], 0
    for n, r in enumerate(leer_csv(ruta, COLUMNAS_VOTOS), 2):
        if r["eleccion"] != ELECCION:
            ignoradas += 1
            continue
        d = entero(r["distrito"], f"{ruta.name}:{n} distrito")
        v = entero(r["votos"], f"{ruta.name}:{n} votos")
        if r["partido"] in out[r["territorio"]][d]:
            malos.append(problema("FILA_DUPLICADA", r["territorio"], d, f"{ruta.name}:{n}: «{r['partido']}» aparece dos veces en el distrito"))
            continue
        out[r["territorio"]][d][r["partido"]] = v
    return out, malos, ignoradas


def cargar_bloques(ruta: Path, eleccion: str) -> dict[str, str]:
    """siglas → bloque ('' = sin bloque) de la elección AAAAMM, de la tabla `bloques_partidos_*.csv` (columnas eleccion = AAAA-MM, siglas, bloque_propuesto)."""
    e = f"{eleccion[:4]}-{eleccion[4:]}"
    out: dict[str, str] = {}
    for r in leer_csv(ruta, ("eleccion", "siglas", "bloque_propuesto")):
        if r["eleccion"] != e:
            continue
        b = r["bloque_propuesto"].strip()
        if b and b not in BLOQUES:
            raise EntradaInvalida(f"{ruta.name}: bloque desconocido «{b}» para {r['siglas']}")
        if out.get(r["siglas"], b) != b:
            raise EntradaInvalida(f"{ruta.name}: {r['siglas']} en dos bloques en {e}")
        out[r["siglas"]] = b
    if not out:
        raise EntradaInvalida(f"{ruta.name}: sin filas de la elección {e}")
    return out


def cargar_alias(ruta: Path, eleccion: str) -> dict[str, str]:
    """id de la fuente → partido homologado de la elección AAAAMM (columnas eleccion, id_fuente, partido_homologado)."""
    out = {r["id_fuente"]: r["partido_homologado"] for r in leer_csv(ruta, ("eleccion", "id_fuente", "partido_homologado")) if r["eleccion"] == eleccion}
    if not out:
        raise EntradaInvalida(f"{ruta.name}: sin alias de la elección {eleccion}")
    return out


# --- verificación -------------------------------------------------------------------------------------------------------
def _leer_resultados(ruta: Path, k: int, nac: str, malos: list) -> dict[int, dict] | None:
    """Filas de `resultados.csv` por distrito (1..K), o None si no se puede comparar (el motivo va a `malos`)."""
    try:
        filas = leer_csv(ruta, COLUMNAS_RESULTADOS)
    except EntradaInvalida as ex:
        malos.append(problema("FORMATO", nac, None, str(ex)))
        return None
    por_d = {}
    for r in filas:
        try:
            for c in ("distrito", "poblacion", "votos_totales", "votos_ganador"):
                entero(r[c], f"{ruta.name} {c}")
            por_d[int(r["distrito"])] = r
        except (ValueError, EntradaInvalida) as ex:
            malos.append(problema("FORMATO", nac, None, f"{ruta.name}: {ex}"))
            return None
    if sorted(por_d) != list(range(1, k + 1)) or len(filas) != k:
        malos.append(problema("DISTRITOS_NO_1K", nac, None, f"los distritos de resultados.csv son {sorted(por_d)[:6]}… y INDEX.json declara 1..{k}"))
        return None
    return por_d


def _comprobar_votos(nac, d, pub, votos_d, malos, chk, acum) -> None:
    """Ganador y votos de un distrito publicado frente a los votos por partido."""
    empatados, top, total = lideres(votos_d)
    ganador, vg, vt = pub["ganador"], int(pub["votos_ganador"]), int(pub["votos_totales"])
    if not empatados:  # sin votos de ningún partido
        ok = ganador == "" and vg == 0 and vt == 0
        chk["ganador"][d] = chk["votos"][d] = ok
        if not ok:
            malos.append(problema("GANADOR_DISTINTO", nac, d, f"los votos por partido son 0 y resultados.csv publica «{ganador}» con {vg} de {vt} votos"))
        return
    if len(empatados) > 1:
        acum["empates"] += 1
    chk["ganador"][d] = ganador in empatados
    if not chk["ganador"][d]:
        malos.append(problema("GANADOR_DISTINTO", nac, d, f"publicado «{ganador}»; por votos {'/'.join(empatados)} con {top}"))
    chk["votos"][d] = True
    if vt > total or vg > top:
        chk["votos"][d] = False
        malos.append(problema("EXCESO_VOTOS", nac, d, f"publicado {vg} del ganador y {vt} en total; los partidos suman {top} y {total}"))
    elif vt < total:  # brecha: votos que los partidos tienen y el producto no (H-A5-02)
        chk["votos"][d] = False
        acum["brecha"] += total - vt
        acum["brecha_distritos"].append((d, total - vt, vt, total))
    elif vg != top:
        chk["votos"][d] = False
        malos.append(problema("VOTOS_GANADOR_DISTINTO", nac, d, f"publicado {vg}; por votos {top}"))
    if vt > 0:
        try:
            pct = float(pub["porcentaje_ganador"])
        except ValueError:  # vacío o con letras: no coincide con nada
            pct = float("nan")
        if not abs(pct - 100 * vg / vt) <= TOLERANCIA_PORCENTAJE:
            chk["votos"][d] = False
            malos.append(problema("PORCENTAJE_DISTINTO", nac, d, f"porcentaje_ganador «{pub['porcentaje_ganador']}» ≠ 100·{vg}/{vt}"))


def _conservacion(nac, e, acum, votos_nac, publicados, malos) -> bool:
    """La brecha observada frente a lo que declara INDEX.json (`conservacion`, M-A5-05): sin declarar, o declarada con otras cifras, es discrepancia. True = declarada y cuadra."""
    c = e.get("conservacion")
    if not isinstance(c, dict):
        for d, falta, vt, total in acum["brecha_distritos"]:
            malos.append(problema("BRECHA_NO_DECLARADA", nac, d, f"resultados.csv tiene {vt} votos y los partidos {total} (faltan {falta}); INDEX.json no declara `conservacion`"))
        return False
    esperado = {"votos_fuente": sum(sum(v.values()) for v in votos_nac.values()), "votos_incorporados": sum(int(r["votos_totales"]) for r in publicados.values()),
                "votos_no_asignados": acum["brecha"]}
    cuadra = True
    for campo, valor in esperado.items():
        if c.get(campo) != valor:
            cuadra = False
            malos.append(problema("CONSERVACION_DISTINTA", nac, None, f"INDEX.json declara {campo}={c.get(campo)} y lo observado es {valor}"))
    return cuadra and bool(acum["brecha"])


def _comprobar_m08(nac, e, m08: Path, publicados, votos_nac, k, malos, faltan, chk) -> None:
    """`resultados.csv` y los votos del paquete frente a la hoja de ganadores y la de partidos de M08 (ids internos 0..K-1 = público − 1)."""
    hoja, partidos = m08 / f"{nac}.csv", m08 / f"{nac}_partidos.csv"
    if not hoja.is_file() or not partidos.is_file():
        faltan.append(problema("M08_FALTA", nac, None, f"falta {hoja if not hoja.is_file() else partidos}"))
        return
    if sha256_de(hoja) != e["resultados"].get("fuente_sha256"):
        malos.append(problema("M08_SHA", nac, None, f"sha256 de {hoja.name} distinto de resultados.fuente_sha256 de INDEX.json"))
    try:
        interno = {int(r["distrito"]) + 1: r for r in leer_csv(hoja, COLUMNAS_RESULTADOS)}
        m08_votos: dict[int, dict[str, int]] = defaultdict(dict)
        for r in leer_csv(partidos, ("distrito", "partido", "votos")):
            if int(r["votos"]) > 0:
                m08_votos[int(r["distrito"]) + 1][r["partido"]] = int(r["votos"])
    except (ValueError, EntradaInvalida) as ex:
        malos.append(problema("FORMATO", nac, None, f"M08 {nac}: {ex}"))
        return
    for d in range(1, k + 1):
        dif = [c for c in COLUMNAS_RESULTADOS[1:] if (interno.get(d) or {}).get(c) != publicados[d][c]]
        mios = {p: v for p, v in votos_nac.get(d, {}).items() if v > 0}
        chk["m08"][d] = not dif and mios == m08_votos.get(d, {})
        if dif:
            malos.append(problema("M08_DISTINTO", nac, d, f"la hoja de M08 difiere de resultados.csv en {', '.join(dif)}"))
        if mios != m08_votos.get(d, {}):
            malos.append(problema("M08_PARTIDOS_DISTINTO", nac, d, "los votos por partido del paquete no son los de M08"))


def verificar(abiertos: Path, votos_dir: Path | None = None, m08: Path | None = None, bloques: Path | None = None, alias: Path | None = None,
              doble_vuelta_ref: Path | None = None, territorios: list[str] | None = None, con_referencias: bool = True) -> dict:
    """Informe de la verificación (ver `imprimir`): `faltan` y `discrepancias` (listas de problemas), `territorios`, `cobertura`, `escanos` y `entradas` (sha256 de lo leído)."""
    abiertos = Path(abiertos)
    inf: dict = {"faltan": [], "discrepancias": [], "territorios": {}, "entradas": {}, "escanos": {}, "no_cubre": list(NO_CUBRE), "ignoradas": 0}
    faltan, malos = inf["faltan"], inf["discrepancias"]
    if not (abiertos / "INDEX.json").is_file():
        faltan.append(problema("INDEX_FALTA", None, None, f"no existe {abiertos / 'INDEX.json'}"))
        return inf
    indice = json.loads((abiertos / "INDEX.json").read_text(encoding="utf-8"))
    inf["entradas"]["INDEX.json"] = sha256_de(abiertos / "INDEX.json")
    ids = sorted(indice.get("territorios", {}))
    if territorios:
        sobran = [t for t in territorios if t not in ids]
        faltan += [problema("TERRITORIO_DESCONOCIDO", t, None, "no está en INDEX.json") for t in sobran]
        ids = [t for t in ids if t in territorios]
    if not ids:
        faltan.append(problema("SIN_TERRITORIOS", None, None, "INDEX.json no declara ningún territorio que verificar"))
    # votos por partido
    votos_dir = Path(votos_dir) if votos_dir else (abiertos / "votos" if (abiertos / "votos").is_dir() else None)
    votos: dict = {}
    if votos_dir is None or not (votos_dir / F_VOTOS).is_file():
        faltan.append(problema("VOTOS_FALTAN", None, None, f"no hay {F_VOTOS}: `{abiertos}/votos/` no existe (el paquete con los votos por partido solo se genera en la P40); pase --votos DIR"))
    else:
        votos, filas_malas, inf["ignoradas"] = votos_del_paquete(votos_dir / F_VOTOS)
        malos += filas_malas
        inf["entradas"][F_VOTOS] = sha256_de(votos_dir / F_VOTOS)
        registrado = (((indice.get("votos") or {}).get("ficheros") or {}).get(F_VOTOS) or {}).get("sha256")
        if registrado and registrado != inf["entradas"][F_VOTOS]:
            malos.append(problema("VOTOS_SHA", None, None, f"sha256 de {F_VOTOS} distinto del que registra INDEX.json (votos.ficheros)"))
    # M08 y doble vuelta de referencia
    m08 = Path(m08) if m08 else ROOT / "datos/resultados"
    if con_referencias and not m08.is_dir():
        faltan.append(problema("M08_FALTA", None, None, f"no existe {m08}: sin M08 no se compara; use --sin-referencias para omitirlo"))
        con_m08 = False
    else:
        con_m08 = con_referencias
    ref_dv = None
    if con_referencias:
        dv_ref = Path(doble_vuelta_ref) if doble_vuelta_ref else (votos_dir / F_DV if votos_dir else None)
        if dv_ref is None or not dv_ref.is_file():
            faltan.append(problema("DV_SIN_REFERENCIA", None, None, f"no hay una doble vuelta con la que comparar ({dv_ref or F_DV}); pase --doble-vuelta CSV o --sin-referencias"))
        else:
            ref_dv = {(r["territorio"], int(r["district_id"]), r["escenario"]): r for r in leer_csv(dv_ref, ("territorio", "eleccion", "district_id", "escenario") + CAMPOS_DV)
                      if r["eleccion"] == ELECCION}
            inf["entradas"][dv_ref.name] = sha256_de(dv_ref)
    # bloques y alias de la doble vuelta
    bloques = Path(bloques) if bloques else ROOT / "motor/configuracion/bloques_partidos_2026-11-25.csv"
    alias = Path(alias) if alias else ROOT / "motor/configuracion/alias_partidos_generales.csv"
    bloque_de = tabla = alias_de = None
    for f in (bloques, alias):
        if not f.is_file():
            faltan.append(problema("DV_TABLA_FALTA", None, None, f"no existe {f}"))
    if bloques.is_file() and alias.is_file() and votos:
        tabla, alias_de = cargar_bloques(bloques, ELECCION), cargar_alias(alias, ELECCION)
        bloque_de = {p: b for p, b in tabla.items() if b}
        inf["entradas"][bloques.name], inf["entradas"][alias.name] = sha256_de(bloques), sha256_de(alias)
    if con_m08 and (m08 / "MANIFEST.json").is_file():  # el universo de M08 y el de INDEX.json deben ser el mismo
        en_m08 = sorted(t for t in json.loads((m08 / "MANIFEST.json").read_text(encoding="utf-8")).get("partidos", {}) if t.startswith("nac"))
        if not territorios:
            faltan += [problema("TERRITORIO_SIN_PUBLICAR", t, None, "está en M08 (datos/resultados/MANIFEST.json) y no en INDEX.json") for t in en_m08 if t not in indice["territorios"]]
    escanos = {"mayoria_simple": Counter(), **{e: Counter() for e in ESCENARIOS}}
    sin_casar = 0
    total_votos_dv = 0
    for nac in ids:
        e = indice["territorios"][nac]
        k = int(e["n_distritos"])
        t = {"provincia": e.get("provincia", ""), "distritos": k, "ok": {c: 0 for c in ("ganador", "votos", "m08", "dv")}, "comprobados": {c: 0 for c in ("ganador", "votos", "m08", "dv")},
             "brecha": 0, "brecha_distritos": 0, "brecha_declarada": False, "empates": 0, "problemas": 0}
        inf["territorios"][nac] = t
        mt, ft = [], []
        chk: dict[str, dict[int, bool]] = {c: {} for c in ("ganador", "votos", "m08", "dv")}
        acum = {"empates": 0, "brecha": 0, "brecha_distritos": []}
        ruta = abiertos / e["resultados"]["ruta"]
        if not ruta.is_file():
            ft.append(problema("RESULTADOS_FALTA", nac, None, f"no existe {ruta}"))
        else:
            if sha256_de(ruta) != e["resultados"].get("sha256"):
                mt.append(problema("SHA_RESULTADOS", nac, None, "sha256 de resultados.csv distinto del de INDEX.json"))
            publicados = _leer_resultados(ruta, k, nac, mt)
            if publicados is not None:
                del_indice = {x["distrito"]: x for x in e.get("distritos", [])}
                if sorted(del_indice) != list(range(1, k + 1)):
                    mt.append(problema("INDEX_CSV_DISTINTO", nac, None, f"INDEX.json lista los distritos {sorted(del_indice)[:6]}… y n_distritos es {k}"))
                for d, fila in del_indice.items():
                    pub = publicados.get(d)
                    if pub is not None and (fila["ganador"] != pub["ganador"] or str(fila["poblacion"]) != pub["poblacion"]):
                        mt.append(problema("INDEX_CSV_DISTINTO", nac, d, f"INDEX.json dice «{fila['ganador']}» ({fila['poblacion']}) y resultados.csv «{pub['ganador']}» ({pub['poblacion']})"))
                if nac not in votos:
                    if votos:
                        ft.append(problema("VOTOS_SIN_TERRITORIO", nac, None, f"{F_VOTOS} no trae filas de {nac} en {ELECCION}"))
                else:
                    for d in range(1, k + 1):
                        _comprobar_votos(nac, d, publicados[d], votos[nac].get(d, {}), mt, chk, acum)
                        if publicados[d]["ganador"]:  # un distrito sin votos no da escaño
                            escanos["mayoria_simple"][publicados[d]["ganador"]] += 1
                    t["brecha_declarada"] = _conservacion(nac, e, acum, votos[nac], publicados, mt)
                    if con_m08 and m08.is_dir():
                        _comprobar_m08(nac, e, m08, publicados, votos[nac], k, mt, ft, chk)
                    if bloque_de is not None:
                        for d in range(1, k + 1):
                            v = defaultdict(int)
                            for p, n in votos[nac].get(d, {}).items():
                                v[alias_de.get(p, p)] += n
                            total_votos_dv += sum(v.values())
                            sin_casar += sum(n for p, n in v.items() if p not in tabla)
                            ok = True
                            for esc, unidos in ESCENARIOS.items():
                                fila = doble_vuelta(v, bloque_de, unidos)
                                escanos[esc][fila["bloque_ganador"] or ("sin votos" if not fila["candidatura_ganadora"] else "sin bloque")] += 1
                                if ref_dv is not None:
                                    r = ref_dv.get((nac, d, esc))
                                    dif = [c for c in CAMPOS_DV if r is None or r[c] != fila[c]]
                                    if dif:
                                        ok = False
                                        mt.append(problema("DV_DISTINTA", nac, d, f"{esc}: {'falta la fila' if r is None else ', '.join(f'{c} {r[c]!r} ≠ {fila[c]!r}' for c in dif)}"))
                            if ref_dv is not None:
                                chk["dv"][d] = ok
        t["brecha"], t["brecha_distritos"], t["empates"] = acum["brecha"], len(acum["brecha_distritos"]), acum["empates"]
        for c in chk:
            t["comprobados"][c], t["ok"][c] = len(chk[c]), sum(chk[c].values())
        t["problemas"] = len(mt) + len(ft)
        malos += mt
        faltan += ft
    if sin_casar * 100 > TOPE_SIN_CASAR_PCT * total_votos_dv > 0:
        malos.append(problema("SIN_CASAR_EXCEDIDO", None, None, f"{sin_casar} votos ({100 * sin_casar / total_votos_dv:.2f} %) de partidos que no están en la tabla de bloques: más del {TOPE_SIN_CASAR_PCT} %"))
    inf["sin_casar"] = sin_casar
    inf["escanos"] = escanos
    inf["cobertura"] = {
        "territorios": len(ids), "distritos": sum(t["distritos"] for t in inf["territorios"].values()),
        "territorios_indice": len(indice.get("territorios", {})), "distritos_indice": sum(int(x["n_distritos"]) for x in indice.get("territorios", {}).values()),
        **{c: sum(t["ok"][c] for t in inf["territorios"].values()) for c in ("ganador", "votos", "m08", "dv")},
        **{f"{c}_comprobados": sum(t["comprobados"][c] for t in inf["territorios"].values()) for c in ("ganador", "votos", "m08", "dv")},
        "brecha_distritos": sum(t["brecha_distritos"] for t in inf["territorios"].values()), "brecha_votos": sum(t["brecha"] for t in inf["territorios"].values()),
        "brecha_declarada_distritos": sum(t["brecha_distritos"] for t in inf["territorios"].values() if t["brecha_declarada"]),
        "empates": sum(t["empates"] for t in inf["territorios"].values()),
    }
    if inf["cobertura"]["ganador_comprobados"] == 0 and not faltan:
        faltan.append(problema("NADA_COMPROBADO", None, None, "no se ha comprobado ningún distrito"))
    return inf


def codigo_de_salida(inf: dict) -> int:
    """1 con alguna discrepancia; 2 si falta algo necesario o no se comprobó ningún distrito; 0 si todo coincide."""
    if inf["discrepancias"]:
        return 1
    return 2 if inf["faltan"] or inf["cobertura"]["ganador_comprobados"] == 0 else 0


def imprimir(inf: dict, detalle: bool = False, salida=None) -> None:
    p = lambda *a: print(*a, file=salida or sys.stdout)  # noqa: E731
    cob = inf.get("cobertura")
    if cob:
        p(f"{'territorio':<8} {'provincia':<22} {'distritos':>9} {'ganador':>8} {'votos':>8} {'M08':>8} {'doble v.':>9} {'problemas':>9}")
        for nac, t in inf["territorios"].items():
            celda = lambda c: (f"{t['ok'][c]}/{t['distritos']}" + ("*" if c == "votos" and t["brecha_declarada"] else "")) if t["comprobados"][c] else "-"  # noqa: E731
            p(f"{nac:<8} {t['provincia']:<22} {t['distritos']:>9} {celda('ganador'):>8} {celda('votos'):>8} {celda('m08'):>8} {celda('dv'):>9} {t['problemas']:>9}")
        n = cob["distritos"]
        p(f"\nCOBERTURA: {cob['territorios']} de {cob['territorios_indice']} territorios y {n} de {cob['distritos_indice']} distritos de INDEX.json")
        p(f"  ganador reproducido desde los votos por partido: {cob['ganador']} de {n} (comprobados {cob['ganador_comprobados']}); empates técnicos: {cob['empates']}")
        p(f"  votos exactos (votos_totales y votos_ganador): {cob['votos']} de {n}; con brecha: {cob['brecha_distritos']} distritos, {cob['brecha_votos']} votos menos que la suma de los partidos "
          f"(declarada en INDEX.json, marcada *: {cob['brecha_declarada_distritos']} distritos)")
        p(f"  M08 (hoja de ganadores y votos por partido): {cob['m08']} de {n} (comprobados {cob['m08_comprobados']})")
        p(f"  doble vuelta calculada en {len(ESCENARIOS)} escenarios; coincide con la referencia en {cob['dv']} de {n} distritos (comprobados {cob['dv_comprobados']})")
        for esc, c in inf["escanos"].items():
            if not c:
                continue
            esc = "mayoría simple" if esc == "mayoria_simple" else esc
            top = ", ".join(f"{k or 'sin bloque'} {v}" for k, v in sorted(c.items(), key=lambda a: (-a[1], a[0]))[:8])
            p(f"  escaños (distritos ganados) {esc}: {top}")
        p(f"  votos sin casar con la tabla de bloques (se abstienen en la doble vuelta): {inf['sin_casar']}")
        p("  entradas leídas (sha256): " + "; ".join(f"{k} {v[:12]}" for k, v in inf["entradas"].items()))
    p("\nNO SE PUEDE COMPROBAR con lo que hay en el árbol:")
    for x in inf["no_cubre"]:
        p(f"  - {x}")
    for titulo, lista in (("FALTA (salida 2)", inf["faltan"]), ("DISCREPANCIA (salida 1)", inf["discrepancias"])):
        if lista:
            por_codigo = Counter(x["codigo"] for x in lista)
            p(f"\n{titulo}: {len(lista)} ({', '.join(f'{c} {n}' for c, n in sorted(por_codigo.items()))})")
            for x in lista if detalle else lista[:25]:
                p(f"  {x['codigo']} {x['territorio'] or ''}{' distrito ' + str(x['distrito']) if x['distrito'] else ''}: {x['detalle']}")
            if not detalle and len(lista) > 25:
                p(f"  … y {len(lista) - 25} más (--detalle las muestra todas)")
    p(f"\nRESULTADO: {'COINCIDE' if codigo_de_salida(inf) == 0 else 'NO COINCIDE' if inf['discrepancias'] else 'INCOMPLETO'}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--abiertos", type=Path, default=ROOT / "datos/abiertos")
    ap.add_argument("--votos", type=Path, default=None, help="carpeta con votos_partido_distrito.csv (por defecto <abiertos>/votos/)")
    ap.add_argument("--m08", type=Path, default=None, help="carpeta de M08 versionado (por defecto datos/resultados)")
    ap.add_argument("--bloques", type=Path, default=None)
    ap.add_argument("--alias", type=Path, default=None)
    ap.add_argument("--doble-vuelta", type=Path, default=None, help="doble vuelta con la que comparar (por defecto doble_vuelta.csv junto a los votos)")
    ap.add_argument("--territorio", action="append", default=None, help="solo este territorio (nacNN); repetible")
    ap.add_argument("--sin-referencias", action="store_true", help="no compara con M08 ni con una doble vuelta publicada")
    ap.add_argument("--detalle", action="store_true")
    a = ap.parse_args(argv)
    try:
        inf = verificar(a.abiertos, a.votos, a.m08, a.bloques, a.alias, a.doble_vuelta, a.territorio, not a.sin_referencias)
    except (EntradaInvalida, OSError, ValueError, KeyError) as ex:
        print(f"[verificar_desde_abiertos] ENTRADA INVÁLIDA: {type(ex).__name__}: {ex}", file=sys.stderr)
        return 2
    imprimir(inf, a.detalle)
    return codigo_de_salida(inf)


if __name__ == "__main__":
    sys.exit(main())
