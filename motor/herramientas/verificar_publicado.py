#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verificador de terceros del producto público de UN territorio (M-A4CERT-09, fase 1).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Verificador de terceros de lo publicado, fase 1 (solo biblioteca estándar)
FECHA: 2026-12-18
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: la auditoría (H-A4CERT-10) no encontró ningún verificador que un tercero pueda ejecutar sobre lo publicado: el
  verificador independiente existente (`verificar_independiente_m03_m06.py`) lee el grafo del productor, cubre 3 territorios y
  no mira `datos/abiertos/`. Este script comprueba un territorio publicado con SOLO Python estándar, sin importar nada del
  motor, sin red y sin escribir ficheros: es lo que un tercero ejecutaría en un directorio limpio.
QUÉ HACE: dado el directorio del paquete público (el que contiene `INDEX.json`, esquema `ddd.datos-abiertos/1.x`) y un
  territorio, comprueba con los datos públicos (veredicto `PASS`/`FAIL`/`NO VERIFICABLE` por comprobación y global):
  (i) los ficheros del INDEX existen y su sha256 coincide (y las fichas de distrito existen);
  (ii) K coincide en todas las fuentes y la composición sección→distrito asigna cada sección a exactamente un distrito;
  (iii) la población por distrito, recalculada desde la composición, coincide con la publicada y cae dentro del suelo y el
        techo que el propio producto declara (propiedades `population_floor`/`population_cap` del GeoJSON; opcionalmente
        contrastados con el contrato público `--contrato` o con `--suelo/--techo`): nunca se inventan límites;
  (iv) cada distrito es contiguo según la adyacencia pública (si no hay adyacencia publicada: «no verificable: adyacencias no
        publicadas», nunca se omite en silencio);
  (v) los resultados por distrito (CSV y fichas) son coherentes y suman los votos que el producto publica.
  Código de salida: 0 = PASS, 1 = FAIL (alguna comprobación falla), 2 = no verificable (nada falla, algo no se puede
  comprobar con lo publicado), 3 = uso incorrecto. Falla cerrado: cualquier error inesperado de una comprobación es FAIL.
NO HACE: no usa red, no importa módulos del motor, no escribe nada, no juzga criterios del motor (solo recalcula lo publicado)
  ni el fundamento de las exenciones (se listan como «no verificable»). Fase 2 (requiere publicar más datos y es decisión del
  propietario): adyacencias, votos por partido y por sección, y su suma contra el dato oficial.
Uso: python verificar_publicado.py DIRECTORIO --territorio nac01 [--composicion CSV] [--manifiesto-composicion JSON]
         [--adyacencias CSV|JSON] [--contrato YAML | --suelo R --techo R] [--sin-geojson] [--sha256-indice HEX] [--json]
  La composición (`motor/datos/composicion/runs/<territorio>_<run_id>.csv`, columnas seccion,distrito,poblacion) y su
  manifiesto (`MANIFEST_RUNS.json`) están en el repositorio público; hoy no van dentro del paquete `datos/abiertos/`.
  Documentación: documentacion/VERIFICAR_PUBLICADO.md
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import re
import sys
from collections import defaultdict, deque
from pathlib import Path

VERSION = "1.0.0"
ESQUEMA_SALIDA = "ddd.verificar-publicado/1.0"
PASS, FAIL, NV = "PASS", "FAIL", "NO_VERIFICABLE"
RC = {PASS: 0, FAIL: 1, NV: 2}
ETIQUETA = {PASS: "PASS", FAIL: "FAIL", NV: "NO VERIFICABLE"}
RC_USO = 3
COLUMNAS_RESULTADOS = ("distrito", "poblacion", "votos_totales", "ganador", "votos_ganador", "porcentaje_ganador")
FASE_2 = (
    "adyacencias de secciones (CSV con sha256) para contigüidad sin ficheros del productor",
    "votos por partido y por sección: suma por distrito = votos_totales y suma de distritos = suma de secciones = dato oficial",
    "fundamento de las exenciones de suelo/techo (el INDEX no las declara; el contrato sí)",
)


class Informe:
    def __init__(self, territorio: str):
        self.territorio, self.filas = territorio, []

    def anadir(self, id_: str, titulo: str, estado: str, detalle=()):
        self.filas.append({"id": id_, "comprobacion": titulo, "estado": estado, "detalle": [str(d) for d in detalle]})

    def correr(self, id_: str, titulo: str, funcion, *args):
        """Ejecuta una comprobación; una excepción es FAIL (falla cerrado), nunca PASS."""
        try:
            estado, detalle = funcion(*args)
        except Exception as exc:  # noqa: BLE001 - cualquier fallo inesperado debe cerrar
            estado, detalle = FAIL, [f"error al comprobar: {type(exc).__name__}: {exc}"]
        self.anadir(id_, titulo, estado, detalle)
        return estado

    def global_(self) -> str:
        estados = {f["estado"] for f in self.filas}
        return FAIL if FAIL in estados or not estados else NV if NV in estados else PASS

    def como_dict(self) -> dict:
        g = self.global_()
        cuenta = {e: sum(1 for f in self.filas if f["estado"] == e) for e in (PASS, FAIL, NV)}
        return {"schema": ESQUEMA_SALIDA, "herramienta": "verificar_publicado.py", "version": VERSION,
                "territorio": self.territorio, "resultado": g, "rc": RC[g], "recuento": cuenta,
                "comprobaciones": self.filas, "fuera_de_alcance_fase_1": list(FASE_2)}


# ---------------------------------------------------------------- utilidades
def sha256_de(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def ruta_segura(base: Path, rel: str) -> Path:
    """Una ruta del INDEX nunca puede salir del directorio del producto."""
    if not isinstance(rel, str) or not rel or Path(rel).is_absolute():
        raise ValueError(f"ruta no válida en el INDEX: {rel!r}")
    p = (base / rel).resolve()
    if not p.is_relative_to(base.resolve()):
        raise ValueError(f"ruta fuera del directorio del producto: {rel}")
    return p


def leer_csv(ruta: Path) -> tuple[list[str], list[dict]]:
    with ruta.open(encoding="utf-8-sig", newline="") as f:
        lector = csv.DictReader(f)
        return list(lector.fieldnames or []), list(lector)


def entero(valor, nombre: str) -> int:
    if isinstance(valor, bool) or not re.fullmatch(r"\d+", str(valor).strip()):
        raise ValueError(f"{nombre}: «{valor}» no es un entero no negativo")
    return int(str(valor).strip())


def alias(columnas, *nombres) -> str:
    for n in nombres:
        if n in columnas:
            return n
    raise ValueError(f"falta una columna de {nombres[0]} (cabecera: {list(columnas)})")


def contrato_claves(texto: str, bloque: str, claves) -> dict:
    """Lee claves escalares hijas directas de un bloque de primer nivel de un contrato YAML sin dependencias."""
    salida, actual = {}, None
    for linea in texto.splitlines():
        m0 = re.match(r"^([A-Za-z_]\w*):", linea)
        if m0:
            actual = m0.group(1)
            continue
        m = re.match(r"^  ([A-Za-z_]\w*):\s*([^#\s][^#]*?)\s*(?:#.*)?$", linea)
        if actual == bloque and m and m.group(1) in claves:
            salida[m.group(1)] = m.group(2).strip("'\"")
    return salida


def contrato_declara_exenciones(texto: str) -> bool:
    """¿Declara el bloque `validation` algún mecanismo de exención (suelo, techo o escalera D-268)? No las evalúa."""
    lineas, dentro = texto.splitlines(), False
    for i, linea in enumerate(lineas):
        if re.match(r"^[A-Za-z_]\w*:", linea):
            dentro = linea.startswith("validation:")
            continue
        m = re.match(r"^  (\w*(?:exempt|exemption|escalera)\w*):\s*(.*?)\s*(?:#.*)?$", linea)
        if dentro and m:
            if m.group(2) not in ("", "[]", "{}", "null", "~", "''", '""'):
                return True
            if m.group(2) == "" and i + 1 < len(lineas) and re.match(r"^(  - |    \S)", lineas[i + 1]):
                return True
    return False


def celda(texto: str, etiqueta: str):
    m = re.search(r'<th scope="row">' + re.escape(etiqueta) + r"</th><td>(.*?)</td>", texto, re.S)
    return html.unescape(m.group(1)).strip() if m else None


def cerca(a: float, b: float, rel: float = 1e-6) -> bool:
    return abs(a - b) <= rel * max(1.0, abs(a), abs(b))


# ---------------------------------------------------------------- contexto
def cargar(base: Path, territorio: str, a: dict, informe: Informe) -> dict:
    """Carga lo que existe; lo que falta queda a None y cada comprobación decide (nunca se asume)."""
    ctx = {"base": base, "t": territorio, "a": a, "ent": None, "gj": None, "res": None, "fichas": {}, "comp": None,
           "ady": None, "contrato": None, "rutas": {}, "geojson_ausente": False}
    ruta_indice = base / "INDEX.json"
    estado, det = PASS, []
    try:
        indice = json.loads(ruta_indice.read_text(encoding="utf-8"))
        if a.get("sha256_indice") and sha256_de(ruta_indice) != a["sha256_indice"].lower():
            estado, det = FAIL, ["INDEX.json no coincide con el sha256 fijado con --sha256-indice"]
        elif not str(indice.get("schema", "")).startswith("ddd.datos-abiertos/"):
            estado, det = FAIL, [f"esquema del INDEX desconocido: {indice.get('schema')!r}"]
        elif territorio not in indice.get("territorios", {}):
            estado, det = FAIL, [f"el territorio {territorio} no está en el INDEX (hay {len(indice.get('territorios', {}))})"]
        elif not isinstance(indice["territorios"][territorio], dict):
            estado, det = FAIL, [f"la entrada de {territorio} en el INDEX no es un objeto"]
        else:
            ctx["ent"] = indice["territorios"][territorio]
            det = [f"esquema {indice['schema']}, territorio {territorio}, run {ctx['ent'].get('run_id')}"
                   + (", sha256 del INDEX fijado" if a.get("sha256_indice") else "")]
    except Exception as exc:  # noqa: BLE001 - un INDEX mal formado es FAIL, no una traza
        estado, det = FAIL, [f"INDEX.json ilegible, ausente o mal formado en {base}: {type(exc).__name__}: {exc}"]
    informe.anadir("indice", "INDEX.json legible, esquema conocido y territorio presente", estado, det)
    if ctx["ent"] is None:
        return ctx
    ent = ctx["ent"]
    for clave in ("geojson", "resultados", "composicion", "adyacencias"):
        if isinstance(ent.get(clave), dict) and ent[clave].get("ruta"):
            try:
                ctx["rutas"][clave] = ruta_segura(base, ent[clave]["ruta"])
            except ValueError as exc:
                ctx["rutas"][clave] = exc
    if a.get("composicion"):
        ctx["rutas"]["composicion"] = Path(a["composicion"])
    if a.get("adyacencias"):
        ctx["rutas"]["adyacencias"] = Path(a["adyacencias"])
    return ctx


def existe(ctx, clave) -> bool:
    r = ctx["rutas"].get(clave)
    return isinstance(r, Path) and r.is_file()


def cargar_datos(ctx: dict) -> None:
    """Lectura tolerante: un fichero ilegible queda a None y lo informa la comprobación (i)/(v)."""
    t, base, ent = ctx["t"], ctx["base"], ctx["ent"]
    if existe(ctx, "geojson"):
        try:
            ctx["gj"] = json.loads(ctx["rutas"]["geojson"].read_text(encoding="utf-8"))
        except (OSError, ValueError):
            ctx["gj"] = None
    if existe(ctx, "resultados"):
        try:
            ctx["res"] = leer_csv(ctx["rutas"]["resultados"])
        except (OSError, ValueError, csv.Error):
            ctx["res"] = None
    for fila in ent.get("distritos", []) or []:
        f = base / t / f"distrito-{fila.get('distrito')}.html"
        if f.is_file():
            ctx["fichas"][fila["distrito"]] = f.read_text(encoding="utf-8")


# ---------------------------------------------------------------- comprobaciones
def c_ficheros(ctx):
    """(i) Existencia y sha256 de los ficheros del INDEX; fichas de distrito presentes."""
    ent, a, det, estado = ctx["ent"], ctx["a"], [], PASS
    for clave in ("geojson", "resultados", "composicion", "adyacencias"):
        decl = ent.get(clave)
        if not isinstance(decl, dict) or "sha256" not in decl:
            continue
        r = ctx["rutas"].get(clave)
        if isinstance(r, Exception):
            estado = FAIL
            det.append(f"{decl.get('ruta')}: {r}")
        elif not isinstance(r, Path) or not r.is_file():
            if clave == "geojson" and a.get("sin_geojson"):
                ctx["geojson_ausente"] = True
                estado = FAIL if estado == FAIL else NV
                det.append(f"{decl['ruta']}: ausente (en el repositorio no se versiona; con --sin-geojson es no verificable)")
            else:
                estado = FAIL
                det.append(f"{decl['ruta']}: ausente")
        elif sha256_de(r) != decl["sha256"]:
            estado = FAIL
            det.append(f"{decl['ruta']}: sha256 distinto del INDEX (obtenido {sha256_de(r)[:12]}…, declarado {decl['sha256'][:12]}…)")
        else:
            det.append(f"{decl['ruta']}: existe y su sha256 coincide con el INDEX")
    if not ctx["rutas"].get("geojson") or "sha256" not in ent.get("geojson", {}):
        estado = FAIL
        det.append("el INDEX no declara geojson con sha256")
    if not ctx["rutas"].get("resultados") or "sha256" not in ent.get("resultados", {}):
        estado = FAIL
        det.append("el INDEX no declara resultados con sha256")
    faltan = [d["distrito"] for d in ent.get("distritos", []) if d["distrito"] not in ctx["fichas"]]
    if faltan or not (ctx["base"] / ctx["t"] / "index.html").is_file():
        estado = FAIL
        det.append(f"fichas ausentes: distritos {faltan}" + ("" if (ctx["base"] / ctx["t"] / "index.html").is_file() else " e index.html"))
    else:
        det.append(f"{len(ctx['fichas'])} fichas de distrito e index.html presentes")
    return estado, det


def c_composicion_sha(ctx):
    a, ent = ctx["a"], ctx["ent"]
    r = ctx["rutas"].get("composicion")
    if a.get("composicion") and not Path(a["composicion"]).is_file():
        return FAIL, [f"--composicion {a['composicion']}: el fichero no existe"]
    if not isinstance(r, Path) or not r.is_file():
        return NV, ["composición no aportada: use --composicion motor/datos/composicion/runs/<territorio>_<run_id>.csv (no va en el paquete)"]
    if isinstance(ent.get("composicion"), dict) and "sha256" in ent["composicion"]:
        return PASS, ["la composición va declarada en el INDEX y su sha256 se comprobó en (i)"]
    man = a.get("manifiesto_composicion")
    if not man:
        return NV, [f"{r.name}: sin manifiesto (--manifiesto-composicion MANIFEST_RUNS.json) no se puede comprobar su sha256"]
    ficheros = json.loads(Path(man).read_text(encoding="utf-8")).get("ficheros", {})
    run = str(ent.get("run_id"))
    esperados = [v["sha256_csv"] for v in ficheros.values() if v.get("territorio") == ctx["t"] and str(v.get("run_id")) == run]
    if not esperados:
        return FAIL, [f"el manifiesto no tiene composición del run {run} de {ctx['t']}: la composición no corresponde al INDEX"]
    obtenido = sha256_de(r)
    if obtenido not in esperados:
        return FAIL, [f"{r.name}: sha256 {obtenido[:12]}… distinto del manifiesto ({esperados[0][:12]}…)"]
    return PASS, [f"{r.name}: sha256 coincide con el manifiesto para el run {run}"]


def leer_composicion(ruta: Path) -> dict:
    cols, filas = leer_csv(ruta)
    cs, cd, cp = alias(cols, "seccion", "CUSEC_KEY", "CUSEC"), alias(cols, "distrito", "district_id"), \
        alias(cols, "poblacion", "section_pop", "POP_2025", "POP_2023")
    secciones, problemas, vistos, dupl = {}, [], set(), []
    for n, f in enumerate(filas, start=2):
        s = str(f[cs]).strip()
        if not re.fullmatch(r"\d{10}", s):
            problemas.append(f"línea {n}: identificador de sección no válido {s!r}")
            continue
        if s in vistos:
            dupl.append(s)
        vistos.add(s)
        try:
            secciones.setdefault(s, []).append((entero(f[cd], "distrito"), entero(f[cp], "población")))
        except ValueError as exc:
            problemas.append(f"línea {n} ({s}): {exc}")
    return {"secciones": secciones, "problemas": problemas, "duplicadas": sorted(set(dupl)), "filas": len(filas)}


def preparar_composicion(ctx):
    """Composición con los distritos en numeración pública (1..K), o None si no se aportó."""
    r = ctx["rutas"].get("composicion")
    if not isinstance(r, Path) or not r.is_file():
        return None
    c = leer_composicion(r)
    ids = {d for lst in c["secciones"].values() for d, _ in lst}
    c["interna"] = 0 in ids
    c["distritos"] = defaultdict(dict)
    for s, lst in c["secciones"].items():
        if len(lst) == 1:
            d, p = lst[0]
            c["distritos"][d + 1 if c["interna"] else d][s] = p
    return c


def c_k(ctx):
    """(ii) K igual en todas las fuentes públicas y distritos numerados de 1 a K."""
    ent, a = ctx["ent"], ctx["a"]
    k = ent.get("n_distritos")
    fuentes = {"INDEX n_distritos": k, "INDEX filas de distritos": len(ent.get("distritos", []))}
    if ctx["res"]:
        fuentes["resultados.csv filas"] = len(ctx["res"][1])
    if isinstance(ctx["gj"], dict):
        fuentes["distritos.geojson features"] = len(ctx["gj"].get("features", []))
    if ctx["comp"]:
        fuentes["composición distritos"] = len(ctx["comp"]["distritos"])
    if a.get("contrato"):
        ck = contrato_claves(Path(a["contrato"]).read_text(encoding="utf-8"), "territory_contract", ("k_districts",))
        if "k_districts" not in ck:
            return FAIL, ["el contrato no declara territory_contract.k_districts"]
        fuentes["contrato k_districts"] = int(ck["k_districts"])
    ks = {f["distrito"] for f in ent.get("distritos", [])}
    ks_fichas = {int(m.group(2)) for t in ctx["fichas"].values() for m in [re.search(r"distrito (\d+) de (\d+)", t)] if m}
    if ks_fichas:
        fuentes["fichas «distrito N de K»"] = ks_fichas.pop() if len(ks_fichas) == 1 else sorted(ks_fichas)
    det = [f"{n}: {v}" for n, v in fuentes.items()]
    if not isinstance(k, int) or isinstance(k, bool) or k < 1:
        return FAIL, det + [f"n_distritos no válido: {k!r}"]
    malos = [n for n, v in fuentes.items() if v != k]
    if malos:
        return FAIL, det + [f"K difiere de {k} en: {', '.join(malos)}"]
    if ks != set(range(1, k + 1)) or len(ent.get("distritos", [])) != k:
        return FAIL, det + [f"los distritos del INDEX no son 1..{k}: {sorted(ks)}"]
    return PASS, det + [f"K = {k}, distritos 1..{k}"]


def c_composicion(ctx):
    """(ii) Cada sección en exactamente un distrito; recuentos y provincia frente al INDEX."""
    c, ent = ctx["comp"], ctx["ent"]
    if not c:
        return NV, ["composición no aportada: no se puede comprobar que cada sección esté en un distrito (use --composicion)"]
    k, det, mal = ent["n_distritos"], [], []
    if c["problemas"]:
        mal += c["problemas"][:5]
    if c["duplicadas"]:
        mal.append(f"{len(c['duplicadas'])} sección(es) repetida(s), p. ej. {c['duplicadas'][0]}: no están en exactamente un distrito")
    ids = set(c["distritos"])
    if ids != set(range(1, k + 1)):
        mal.append(f"los distritos de la composición son {sorted(ids)[:6]}…, se esperaba 1..{k}")
    n_sec = sum(len(v) for v in c["distritos"].values())
    por_distrito = {f["distrito"]: f for f in ent["distritos"]}
    for d, secs in sorted(c["distritos"].items()):
        f = por_distrito.get(d)
        if f is None:
            continue
        if f.get("secciones") is not None and f["secciones"] != len(secs):
            mal.append(f"distrito {d}: {len(secs)} secciones en la composición, {f['secciones']} en el INDEX")
        muni = {s[:5] for s in secs}
        if f.get("municipios") is not None and f["municipios"] != len(muni):
            mal.append(f"distrito {d}: {len(muni)} municipios en la composición, {f['municipios']} en el INDEX")
        if len({s[:2] for s in secs}) != 1:
            mal.append(f"distrito {d} cruza provincias: {sorted({s[:2] for s in secs})}")
    total_idx = sum(f.get("secciones") or 0 for f in ent["distritos"])
    if total_idx and total_idx != n_sec:
        mal.append(f"{n_sec} secciones en la composición, {total_idx} sumando el INDEX")
    det.append(f"{c['filas']} filas, {n_sec} secciones únicas, {len(ids)} distritos"
               + (" (numeración interna 0..K-1 convertida a pública)" if c["interna"] else ""))
    return (FAIL, det + mal) if mal else (PASS, det)


def poblaciones(ctx) -> dict:
    ent, out = ctx["ent"], {}
    out["INDEX"] = {f["distrito"]: f.get("poblacion") for f in ent["distritos"]}
    if ctx["res"]:
        out["resultados.csv"] = {int(r["distrito"]): int(r["poblacion"]) for r in ctx["res"][1]}
    if isinstance(ctx["gj"], dict):
        out["distritos.geojson"] = {int(f["properties"]["distrito"]): f["properties"].get("district_pop")
                                    for f in ctx["gj"].get("features", [])}
    if ctx["fichas"]:
        out["fichas"] = {d: int(celda(t, "Población") or -1) for d, t in ctx["fichas"].items()}
    if ctx["comp"]:
        out["recalculada (composición)"] = {d: sum(s.values()) for d, s in ctx["comp"]["distritos"].items()}
    return out


def c_poblacion(ctx):
    """(iii) Población por distrito recalculada de las secciones frente a la publicada en cada fichero."""
    pobl = poblaciones(ctx)
    base = "recalculada (composición)" if "recalculada (composición)" in pobl else "INDEX"
    ref, det, mal = pobl[base], [], []
    for nombre, valores in pobl.items():
        if nombre == base:
            continue
        for d in sorted(set(ref) | set(valores)):
            if valores.get(d) is None:
                continue
            if ref.get(d) != valores.get(d):
                mal.append(f"distrito {d}: {nombre} = {valores.get(d)}, {base} = {ref.get(d)}")
    det.append(f"población de referencia: {base}; total {sum(v for v in ref.values() if v is not None)}")
    if base == "INDEX":
        det.append("sin composición no se recalcula desde las secciones: solo se contrastan los ficheros públicos entre sí")
    return (FAIL, det + mal[:8]) if mal else (PASS if base != "INDEX" else NV, det)


def limites(ctx):
    """Suelo y techo por distrito: lo que declara el producto; el contrato (o --suelo/--techo) solo los contrasta."""
    a, props = ctx["a"], {}
    if isinstance(ctx["gj"], dict):
        props = {int(f["properties"]["distrito"]): f["properties"] for f in ctx["gj"].get("features", [])}
    ratio_s, ratio_t, exenc = a.get("suelo"), a.get("techo"), False
    if a.get("contrato"):
        txt = Path(a["contrato"]).read_text(encoding="utf-8")
        v = contrato_claves(txt, "validation", ("population_floor_ratio", "population_cap_ratio"))
        if len(v) < 2:
            raise ValueError("el contrato no declara validation.population_floor_ratio y population_cap_ratio")
        ratio_s, ratio_t, exenc = float(v["population_floor_ratio"]), float(v["population_cap_ratio"]), contrato_declara_exenciones(txt)
    return props, ratio_s, ratio_t, exenc


def c_limites(ctx):
    """(iii) Población recalculada dentro del suelo y el techo declarados; exenciones listadas, no juzgadas."""
    ent = ctx["ent"]
    pobl = poblaciones(ctx)
    ref = pobl.get("recalculada (composición)") or pobl["INDEX"]
    props, ratio_s, ratio_t, exenc = limites(ctx)
    declara = any(p.get("population_floor") is not None or p.get("population_cap") is not None for p in props.values())
    if not declara and ratio_s is None:
        if ctx.get("geojson_ausente"):
            return NV, ["distritos.geojson ausente: no se pueden leer los límites que declara el producto (o use --contrato/--suelo/--techo)"]
        return NV, ["el producto no declara límites de población y no se aportó --contrato ni --suelo/--techo: no se inventan"]
    k, total = ent["n_distritos"], sum(ref.values())
    objetivo, det, mal, exentos, desvio = total / k, [], [], [], {"objetivo": [], "techo": [], "suelo": []}
    det.append(f"objetivo recalculado = {total}/{k} = {objetivo:.2f}"
               + (f"; contraste con razones suelo {ratio_s}, techo {ratio_t}" if ratio_s is not None else ""))

    def decl(p, clave):
        return None if p.get(clave) is None else float(p[clave])

    for d in range(1, k + 1):
        p, pop = props.get(d, {}), ref.get(d)
        suelo_p, techo_p = decl(p, "population_floor"), decl(p, "population_cap")
        suelo = suelo_p if suelo_p is not None else None if ratio_s is None else ratio_s * objetivo
        techo = techo_p if techo_p is not None else None if ratio_t is None else ratio_t * objetivo
        if p.get("target") is not None and not cerca(float(p["target"]), objetivo):
            desvio["objetivo"].append(d)
        if ratio_s is not None and techo_p is not None and not cerca(techo_p, ratio_t * objetivo):
            desvio["techo"].append(d)
        if ratio_s is not None and suelo_p not in (None, 0.0) and not cerca(suelo_p, ratio_s * objetivo):
            desvio["suelo"].append(d)
        sin_techo = bool(p.get("population_cap_exempt"))
        if pop is None:
            mal.append(f"distrito {d}: sin población publicada ni recalculada")
            continue
        if suelo_p == 0.0 and (ratio_s is None or pop < ratio_s * objetivo):
            exentos.append(f"distrito {d}: suelo declarado 0 por el producto con población {pop}")
        if sin_techo and (ratio_t is None or pop > ratio_t * objetivo):
            exentos.append(f"distrito {d}: techo exento declarado por el producto con población {pop}")
        fuera = []
        if suelo is not None and pop < suelo:
            fuera.append((f"población {pop} bajo el suelo {suelo:.2f}", suelo_p is not None))
        if techo is not None and not sin_techo and pop > techo:
            fuera.append((f"población {pop} sobre el techo {techo:.2f}", techo_p is not None))
        for texto_, declarado in fuera:
            if not declarado and exenc:  # límite sacado de las razones del contrato, que declara exenciones que no se evalúan
                exentos.append(f"distrito {d}: {texto_} (razón del contrato; el contrato declara exenciones que la fase 1 no evalúa)")
            else:
                mal.append(f"distrito {d}: {texto_}")
    for clave, texto_ in (("objetivo", "objetivo declarado ≠ población total / K recalculada"),
                          ("techo", "techo declarado ≠ razón de techo del contrato × objetivo recalculado"),
                          ("suelo", "suelo declarado (distinto de 0) ≠ razón de suelo del contrato × objetivo recalculado")):
        if desvio[clave]:
            mal.insert(0, f"{texto_} en los distritos {desvio[clave]}")
    origen = "declarados por el producto" if declara else "del contrato/razones aportadas"
    det.append(f"límites {origen}")
    fuera_tol = [d for d, p in sorted(props.items()) if p.get("within_target_tolerance") is False]
    if fuera_tol:
        det.append(f"informativo: distritos {fuera_tol} fuera de la tolerancia objetivo según el producto (criterio del propietario: no se juzga aquí)")
    if mal:
        return FAIL, det + mal[:8]
    if exentos:
        return NV, det + exentos + ["exención no verificable en la fase 1: su fundamento está en el contrato, no en el producto"]
    return PASS, det


def leer_adyacencias(ruta: Path):
    if ruta.suffix.lower() == ".json":
        g = json.loads(ruta.read_text(encoding="utf-8"))
        nodos = {str(n["id"]): n.get("pop") for n in g["nodes"]}
        return nodos, {(str(e["u"]), str(e["v"])) for e in g["edges"]}
    cols, filas = leer_csv(ruta)
    ca, cb = alias(cols, "seccion_a", "u", "a"), alias(cols, "seccion_b", "v", "b")
    return None, {(str(f[ca]).strip(), str(f[cb]).strip()) for f in filas}


def c_contiguidad(ctx):
    """(iv) Cada distrito es un componente conexo del grafo de adyacencias públicas."""
    c, r = ctx["comp"], ctx["rutas"].get("adyacencias")
    if ctx["a"].get("adyacencias") and not Path(ctx["a"]["adyacencias"]).is_file():
        return FAIL, [f"--adyacencias {ctx['a']['adyacencias']}: el fichero no existe"]
    if not isinstance(r, Path) or not r.is_file():
        return NV, ["no verificable: adyacencias no publicadas (ni --adyacencias; fase 2 publicará las adyacencias con sha256)"]
    if not c:
        return NV, ["no verificable: sin composición (--composicion) no se sabe qué secciones forman cada distrito"]
    nodos, aristas = leer_adyacencias(r)
    secciones = {s for d in c["distritos"].values() for s in d}
    ext = {x for e in aristas for x in e}
    mal = []
    if nodos is not None and set(nodos) != secciones:
        mal.append(f"el grafo y la composición no tienen las mismas secciones ({len(set(nodos) ^ secciones)} de diferencia)")
    if not ext <= secciones:
        mal.append(f"{len(ext - secciones)} sección(es) de la adyacencia no están en la composición, p. ej. {sorted(ext - secciones)[0]}")
    if nodos is not None and not mal:
        dif = [s for d in c["distritos"].values() for s, p in d.items() if nodos[s] is not None and int(nodos[s]) != p]
        if dif:
            mal.append(f"{len(dif)} sección(es) con población distinta en el grafo, p. ej. {dif[0]}")
    vecinos = defaultdict(set)
    for u, v in aristas:
        vecinos[u].add(v)
        vecinos[v].add(u)
    inconexos = []
    for d, secs in sorted(c["distritos"].items()):
        pendientes, tamanos = set(secs), []
        while pendientes:
            cola, n = deque([pendientes.pop()]), 1
            while cola:
                for w in vecinos[cola.popleft()] & pendientes:
                    pendientes.discard(w)
                    cola.append(w)
                    n += 1
            tamanos.append(n)
        if len(tamanos) > 1:
            inconexos.append(f"distrito {d} no es contiguo: {len(tamanos)} componentes de {sorted(tamanos, reverse=True)} secciones")
    det = [f"{len(aristas)} adyacencias entre {len(secciones)} secciones; {len(c['distritos'])} distritos comprobados por BFS"]
    return (FAIL, det + mal + inconexos) if (mal or inconexos) else (PASS, det)


def c_resultados(ctx):
    """(v) Resultados por distrito: coherentes con el INDEX y las fichas y suman los votos publicados."""
    ent, res = ctx["ent"], ctx["res"]
    if not res:
        return FAIL, ["resultados.csv ausente o ilegible"]
    cols, filas = res
    faltan = [c for c in COLUMNAS_RESULTADOS if c not in cols]
    if faltan:
        return FAIL, [f"resultados.csv sin columnas {faltan}"]
    k, mal, tot_csv = ent["n_distritos"], [], 0
    nums = [entero(f["distrito"], "distrito") for f in filas]
    if sorted(nums) != list(range(1, k + 1)):
        mal.append(f"distritos de resultados.csv {sorted(nums)[:6]}…, se esperaba 1..{k} (no existe el distrito 0)")
    por_distrito = {f["distrito"]: f for f in ent["distritos"]}
    for f in filas:
        d = entero(f["distrito"], "distrito")
        vt, vg = entero(f["votos_totales"], "votos_totales"), entero(f["votos_ganador"], "votos_ganador")
        tot_csv += vt
        if vg > vt:
            mal.append(f"distrito {d}: votos del ganador ({vg}) superan los votos totales ({vt})")
        pct = float(f["porcentaje_ganador"]) if str(f["porcentaje_ganador"]).strip() else None
        if vt and (pct is None or abs(100.0 * vg / vt - pct) > 6e-5):
            mal.append(f"distrito {d}: porcentaje {f['porcentaje_ganador']} ≠ 100·{vg}/{vt}")
        i = por_distrito.get(d)
        if i is not None and (i.get("ganador") or "") != f["ganador"]:
            mal.append(f"distrito {d}: ganador del INDEX «{i.get('ganador')}» ≠ resultados.csv «{f['ganador']}»")
        ficha = ctx["fichas"].get(d)
        if ficha is not None:
            if celda(ficha, "Votos totales") != str(vt):
                mal.append(f"distrito {d}: la ficha dice Votos totales = {celda(ficha, 'Votos totales')}, resultados.csv {vt}")
    tot_fichas = [celda(t, "Votos totales") for t in ctx["fichas"].values()]
    if tot_fichas and all(x and x.isdigit() for x in tot_fichas) and sum(int(x) for x in tot_fichas) != tot_csv:
        mal.append(f"la suma de votos de las fichas ({sum(int(x) for x in tot_fichas)}) ≠ suma de resultados.csv ({tot_csv})")
    det = [f"{len(filas)} distritos; suma de votos_totales = {tot_csv}"]
    return (FAIL, det + mal[:8]) if mal else (PASS, det)


def c_geojson(ctx):
    """El GeoJSON publicado: un distrito por entidad, numerado 1..K, con geometría y con las cifras del INDEX."""
    gj, ent = ctx["gj"], ctx["ent"]
    if ctx.get("geojson_ausente"):
        return NV, ["distritos.geojson ausente (--sin-geojson): no se comprueban sus entidades ni los límites que declara"]
    if not isinstance(gj, dict) or gj.get("type") != "FeatureCollection":
        return FAIL, ["distritos.geojson ausente, ilegible o no es una FeatureCollection"]
    mal, nums = [], []
    por_distrito = {f["distrito"]: f for f in ent["distritos"]}
    for f in gj.get("features", []):
        p, g = f.get("properties") or {}, f.get("geometry") or {}
        d = p.get("distrito")
        nums.append(d)
        if g.get("type") not in ("Polygon", "MultiPolygon") or not g.get("coordinates"):
            mal.append(f"distrito {d}: geometría vacía o de tipo {g.get('type')!r}")
        i = por_distrito.get(d)
        for prop, clave in (("section_count", "secciones"), ("municipality_count", "municipios")):
            if i and prop in p and i.get(clave) is not None and p[prop] != i[clave]:
                mal.append(f"distrito {d}: {prop} = {p[prop]} en el GeoJSON, {i[clave]} en el INDEX")
    if sorted(n for n in nums if isinstance(n, int)) != list(range(1, ent["n_distritos"] + 1)) or len(nums) != ent["n_distritos"]:
        mal.append(f"numeración del GeoJSON {nums[:6]}…: se esperaba 1..{ent['n_distritos']} sin repetir")
    return (FAIL, mal[:8]) if mal else (PASS, [f"{len(nums)} distritos con geometría, numerados 1..{ent['n_distritos']}"])


# ---------------------------------------------------------------- orquestación
def verificar(directorio, territorio: str, *, composicion=None, manifiesto_composicion=None, adyacencias=None,
              contrato=None, suelo=None, techo=None, sin_geojson=False, sha256_indice=None) -> dict:
    a = {"composicion": composicion, "manifiesto_composicion": manifiesto_composicion, "adyacencias": adyacencias,
         "contrato": contrato, "suelo": suelo, "techo": techo, "sin_geojson": sin_geojson, "sha256_indice": sha256_indice}
    informe = Informe(territorio)
    try:
        _verificar(Path(directorio), territorio, a, informe)
    except Exception as exc:  # noqa: BLE001 - red de seguridad: un error interno nunca sale como PASS ni como traza
        informe.anadir("interno", "Error interno del verificador", FAIL, [f"{type(exc).__name__}: {exc}"])
    return informe.como_dict()


def _verificar(base: Path, territorio: str, a: dict, informe: Informe) -> None:
    ctx = cargar(base, territorio, a, informe)
    if ctx["ent"] is None:
        return
    try:
        cargar_datos(ctx)
    except Exception as exc:  # noqa: BLE001
        informe.anadir("lectura", "Lectura de los ficheros publicados", FAIL, [f"{type(exc).__name__}: {exc}"])
    informe.correr("ficheros", "(i) Ficheros del INDEX existen y su sha256 coincide", c_ficheros, ctx)
    try:
        ctx["comp"] = preparar_composicion(ctx)
    except Exception as exc:  # noqa: BLE001
        ctx["comp"] = None
        informe.anadir("composicion_lectura", "Lectura de la composición", FAIL, [f"{type(exc).__name__}: {exc}"])
    informe.correr("composicion_sha256", "(i) Composición: sha256 frente al manifiesto del repositorio", c_composicion_sha, ctx)
    informe.correr("geojson", "GeoJSON: un distrito por entidad, 1..K, con geometría", c_geojson, ctx)
    informe.correr("k", "(ii) K coincide en INDEX, CSV, GeoJSON, composición, fichas y contrato", c_k, ctx)
    informe.correr("composicion", "(ii) Cada sección está en exactamente un distrito", c_composicion, ctx)
    informe.correr("poblacion", "(iii) Población por distrito recalculada = publicada", c_poblacion, ctx)
    informe.correr("limites", "(iii) Población dentro del suelo y el techo declarados", c_limites, ctx)
    informe.correr("contiguidad", "(iv) Cada distrito es contiguo (adyacencias públicas)", c_contiguidad, ctx)
    informe.correr("resultados", "(v) Resultados por distrito coherentes y suman los votos publicados", c_resultados, ctx)


def texto(r: dict) -> str:
    out = [f"verificar_publicado {r['version']} · territorio {r['territorio']}"]
    for f in r["comprobaciones"]:
        out.append(f"[{ETIQUETA[f['estado']]}] {f['comprobacion']}")
        out += [f"    - {d}" for d in f["detalle"]]
    c = r["recuento"]
    out.append(f"RESULTADO: {ETIQUETA[r['resultado']]} (rc {r['rc']}) · PASS {c[PASS]} · FAIL {c[FAIL]} · NO VERIFICABLE {c[NV]}")
    out.append("Fuera de alcance de la fase 1 (no publicado hoy; no cuenta en el veredicto):")
    out += [f"    - {x}" for x in r["fuera_de_alcance_fase_1"]]
    return "\n".join(out)


class _Parser(argparse.ArgumentParser):
    def error(self, mensaje):  # argparse usa rc 2; aquí 2 significa «no verificable»
        self.print_usage(sys.stderr)
        sys.stderr.write(f"{self.prog}: error: {mensaje}\n")
        raise SystemExit(RC_USO)


def main(argv=None) -> int:
    for flujo in (sys.stdout, sys.stderr):  # consolas o redirecciones que no son UTF-8 (p. ej. cp1252): no abortar al imprimir «≠» o «→»
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8", errors="replace")
    ap = _Parser(description=__doc__.splitlines()[0])
    ap.add_argument("directorio", type=Path, help="directorio del paquete público (contiene INDEX.json)")
    ap.add_argument("--territorio", required=True, help="id del territorio en el INDEX, p. ej. nac01")
    ap.add_argument("--composicion", type=Path, help="CSV sección→distrito (motor/datos/composicion/runs/<t>_<run>.csv)")
    ap.add_argument("--manifiesto-composicion", type=Path, help="MANIFEST_RUNS.json del repositorio (sha256 de la composición)")
    ap.add_argument("--adyacencias", type=Path, help="adyacencias: CSV seccion_a,seccion_b o grafo.json de M03")
    ap.add_argument("--contrato", type=Path, help="contrato público del territorio (YAML); contrasta K, suelo y techo")
    ap.add_argument("--suelo", type=float, help="razón de suelo (alternativa a --contrato)")
    ap.add_argument("--techo", type=float, help="razón de techo (alternativa a --contrato)")
    ap.add_argument("--sin-geojson", action="store_true", help="el GeoJSON ausente es «no verificable» (el repositorio no lo versiona)")
    ap.add_argument("--sha256-indice", help="sha256 esperado de INDEX.json (ancla de confianza)")
    ap.add_argument("--json", action="store_true", help="salida JSON")
    a = ap.parse_args(argv)
    if (a.suelo is None) != (a.techo is None):
        ap.error("--suelo y --techo van juntos")
    r = verificar(a.directorio, a.territorio, composicion=a.composicion, manifiesto_composicion=a.manifiesto_composicion,
                  adyacencias=a.adyacencias, contrato=a.contrato, suelo=a.suelo, techo=a.techo, sin_geojson=a.sin_geojson,
                  sha256_indice=a.sha256_indice)
    print(json.dumps(r, ensure_ascii=False, indent=2) if a.json else texto(r))
    return r["rc"]


if __name__ == "__main__":
    sys.exit(main())
