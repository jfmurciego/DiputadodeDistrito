#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reagregación del histórico AUTONÓMICO a los distritos autonómicos vigentes (T-121, paso 3).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.7.1 · FECHA: 2026-12-09 · ESTADO: candidato
CAMBIOS: 1.7.1 (T-787): `composicion_ruta` del MANIFEST relativa a motor/ (raiz_motor), como la leen p75 y la declaración de T-426; con `relative_to(ROOT)` salía `motor/datos/…` y P77 dejó 10 MANIFEST que p75 apartaba como VOTOS_DE_OTRO_MAPA (run 48423683789). El resto, idéntico.
CAMBIOS: 1.7.0 (T-773): `bajar_seccionado_ine(año, destino)`: el seccionado INE que falta en caché se baja de R2 (clave y sha256 de fuentes_r2.json) antes que de www.ine.es (TLS sin intermedio FNMT; nunca se desactiva la verificación) y solo vale el sitio con ese sha256; sin huella en el índice o sin copia válida, ESPEJO_SIN_COPIA_VALIDA con URL y clave. Lo usa `main` y el script de Cataluña.
CAMBIOS: 1.6.0 (T-771): control de provincia de cada `sekzioa/<cca>-<AAAAMM>/<cpro>.json` (sea de la caché fijada de R2 o del sitio) con `historico_autonomico.comprobar_provincia_obs`
  (prefijo INE solo a ids de 10 cifras, pseudo-secciones declaradas): un fichero de otra provincia o ilegible falla cerrado (FICHERO_DE_OTRA_PROVINCIA / FICHERO_ESPEJO_ILEGIBLE) antes de
  reagregar. Sin cambio de huellas, rutas ni workflows; esta herramienta mide las huellas, no las fija.
CAMBIOS: 1.5.2 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
CAMBIOS: 1.5.1 (T-747d): `homologacion()` normaliza la comunidad de cada fila de la tabla de siglas al id nuevo (`ddd_core.territorio_ids.resolver_id`: acepta `castilla_y_leon` o `aut07`): la tabla de T-121 usa los nombres viejos y `procesar` busca con `aut07`, así que NINGUNA sigla casaba y toda elección salía «sin homologar» (siglas_sin_homologar.json, P77 47662933638). (2, D-198) con `DDD_OBS_SOLO_CACHE=1` (lo pone `reagregar_votos_aut.py`) `bajar` NO descarga del Observatorio: un fichero que no esté ya en la copia fijada es `OBSERVATORIO_FUERA_DE_LA_COPIA_FIJADA`. Sin la variable, igual que antes.
CAMBIOS: 1.5.0 (T-689b): el seccionado histórico del INE (`seccionado_<año>.zip`, bajado o en caché) se comprueba contra el sha256 de `motor/orchestracion/fuentes_r2.json`; sin huella medida (null) o distinta = SECCIONADO_SIN_HUELLA / SECCIONADO_HUELLA_DISTINTA y para. Los ficheros del Observatorio no cambian (fuente secundaria, sha256 en el MANIFEST).
CAMBIOS: 1.4.0 (T-651, D-259): guarda `comunidades_oficiales`: una comunidad cuyo MANIFEST en el DESTINO (`<salida>/<aut>/`) ya declara `procedencia: "oficial"` (aut09, aut12: la regeneran reagregacion_autonomicas_gencat.py / _oficial.py desde su fuente oficial) se OMITE y se avisa; este generador, que solo lee del Observatorio, nunca la reescribe como `secundaria`. La guarda está en `procesar` (la función que escribe: vale llamándola directamente o con cualquier `--salida`, también con otra ruta que apunte a la vigente) y, antes de descargar nada, en `main` con `--mapa-vigente`.
CAMBIOS: 1.3.0 (T-649, D-259): el MANIFEST lleva `procedencia: "secundaria"` (los votos por sección salen del Observatorio Electoral de las Naciones, `rol: secundaria` en motor/orchestracion/fuente_nazioenbehatokia.json); P40 (publicar_doble_vuelta) falla cerrado sin ese campo.
CAMBIOS: 1.2.0 (T-427, D-179): `--mapa-vigente`: solo la elección vigente del calendario (columna `vigente`) y la composición del run
  M08 VIGENTE del visor (motor/datos/composicion/runs/<aut>_<run>.csv, MANIFEST_RUNS.json; el run debe ser el canonical_m08 vigente de
  motor/orchestracion/publicaciones_visor.json) en vez de motor/datos/composicion/<comunidad>.csv (mapa anterior); salida por defecto
  datos/resultados/doble_vuelta_autonomicas/<aut>/<AAAAMM>/ con el id nuevo y MANIFEST con `run_m08` y la ruta y el sha256 de la
  composición. Es la entrada de votos de P75 para los `aut`. Sin `--mapa-vigente` nada cambia.
CAMBIOS: 1.1.0 (T-131): excluye el voto CERA que La Rioja trae como pseudo-sección; secciones sin censo (Canarias 2011) cuentan 0 y se declaran. 1.0.0: fichero nuevo.
MOTIVO: orden del propietario (09-11): reproducir para las comunidades el paso B de las generales (T-83): votos de cada
  autonómica → distritos vigentes con la equivalencia de seccionados de T-85 y peso por población (D-13).
CAMBIOS 1.1.1 (T-220): ids de territorio nuevos de la tabla maestra (aut01…nac52, D-61); el id viejo se lee vía ddd_core.territorio_ids.
ANTERIOR: archivo/legacy/herramientas/reagregacion_autonomicas_v1.7.0_20261208.py
QUÉ HACE: fuera de línea (no lanza ni publica). Por comunidad y elección en alcance de motor/configuracion/calendario_autonomicas.csv:
  (1) descarga del Observatorio data/autonomikoak/sekzioa/<cca>-<AAAAMM>/<provincia>.json y data/autonomikoak/hauteskundea/
  <cca>-<AAAAMM>.json (sha256 en el MANIFEST; la fuente no publica huellas previas); (2) lleva las secciones históricas
  (seccionado INE del año que declara el Observatorio) a las vigentes y de ahí al distrito con `motor/datos/composicion/<c>.csv`
  (peso de población); (3) redondea por mayor resto partido a partido; (4) cuadre: Σ distritos + perdido = Σ fuente
  (exacto) y fuente por sección frente al total autonómico del Observatorio sin voto CERA (tope D-17 0,5 %);
  (5) escribe `<salida>/<comunidad>/<aaaamm>/` (CSV por distrito y por partido, MANIFEST.json) y
  `<salida>/<comunidad>/rotacion.csv` (ganador por distrito y elección; homologado si existe
  datos/homologacion_siglas/homologacion_siglas_autonomicas.csv, D-20; si no, la sigla de la fuente).
  Elecciones sin dato por sección (solo municipio) se listan en `huecos` del MANIFEST de la comunidad, no se inventan.
Uso: python motor/herramientas/reagregacion_autonomicas.py --comunidad aut12 aut13 --trabajo DIR [--salida datos/resultados/historico/autonomicas]
       (DIR cacheará seccionados históricos y ficheros del Observatorio; --seccionado/--padron por defecto motor/inputs/…zip)
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
import time
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(ROOT / "motor"))
import equivalencia_seccionados as eqs  # noqa: E402
import fuente_nazioenbehatokia as fnb  # noqa: E402
import reagregacion_historico as rh  # noqa: E402
import sys as _sys_t220  # noqa: E402
from pathlib import Path as _Path_t220  # noqa: E402
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)
if str(_Path_t220(__file__).resolve().parents[1]) not in _sys_t220.path:
    _sys_t220.path.insert(0, str(_Path_t220(__file__).resolve().parents[1]))
from ddd_core.territorio_ids import fichero_por_id, resolver_id  # noqa: E402  (T-220: id viejo o nuevo)

SCHEMA = "ddd.reagregacion-autonomicas/1.0"
BASE = "https://nazioenbehatokia.eus/data/autonomikoak/"
INE = "https://www.ine.es/prodyser/cartografia/seccionado_{}.zip"
TOPE_D17 = 0.005
CALENDARIO = "configuracion/calendario_autonomicas.csv"
HOMOLOGACION = "datos/homologacion_siglas/homologacion_siglas_autonomicas.csv"
INDICE = "datos/fuentes/observatorio_autonomicas/index.json"
COMPOSICION_RUNS = "datos/composicion/MANIFEST_RUNS.json"
PUBLICACIONES = "orchestracion/publicaciones_visor.json"
SALIDA_VIGENTE = "datos/resultados/doble_vuelta_autonomicas"



def ruta_composicion(ruta_comp: Path, raiz: Path = ROOT) -> str:
    """`composicion_ruta` del MANIFEST: relativa a motor/ (la lee p75 con raiz_motor), p. ej. datos/composicion/runs/aut12_<run>.csv (T-787)."""
    return str(Path(ruta_comp).relative_to(raiz_motor(raiz)))


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def bajar(url: str, destino: Path) -> bytes:
    """Descarga con reintentos y caché; devuelve los bytes."""
    if destino.exists():
        return destino.read_bytes()
    if os.environ.get("DDD_OBS_SOLO_CACHE") == "1" and "nazioenbehatokia" in url:  # T-747d (D-198): solo la copia fijada, nunca el sitio vivo
        raise SystemExit(f"OBSERVATORIO_FUERA_DE_LA_COPIA_FIJADA {url}: no está en la copia fijada de R2; no se descarga del sitio vivo (D-198)")
    for i in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ddd-historico-autonomicas"})
            with urllib.request.urlopen(req, timeout=120) as r:
                datos = r.read()
            break
        except OSError as exc:
            if i == 4:
                raise SystemExit(f"DESCARGA_FALLIDA {url}: {exc}")
            time.sleep(2 ** (i + 1))
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(datos)
    return datos


def verificar_seccionado_ine(año, ruta: Path, fuentes: dict | None = None) -> None:
    """T-689b: el ZIP de seccionado del INE debe tener el sha256 medido en `motor/orchestracion/fuentes_r2.json`; sin huella o distinta, SystemExit."""
    if fuentes is None:
        fuentes = json.loads((ROOT / "motor/orchestracion/fuentes_r2.json").read_text(encoding="utf-8"))["fuentes"]
    esperado = (fuentes.get(f"seccionado_{año}.zip") or {}).get("sha256")
    if not esperado:
        raise SystemExit(f"SECCIONADO_SIN_HUELLA seccionado_{año}.zip: sin sha256 en motor/orchestracion/fuentes_r2.json; ninguna fuente del INE entra sin huella")
    real = sha(ruta.read_bytes())
    if real != esperado:
        raise SystemExit(f"SECCIONADO_HUELLA_DISTINTA seccionado_{año}.zip: {real} != {esperado}")


def bajar_seccionado_ine(año, destino: Path, cp=None, indice: Path | None = None) -> Path:
    """T-773: `seccionado_<año>.zip` con el sha256 de fuentes_r2.json: R2 primero, el sitio solo con ese sha256; sin huella, falla cerrado."""
    import historico_campana as hc
    fuentes = json.loads((indice or ROOT / "motor/orchestracion/fuentes_r2.json").read_text(encoding="utf-8"))["fuentes"]
    ficha = fuentes.get(f"seccionado_{año}.zip") or {}
    if not ficha.get("sha256"):
        raise SystemExit(f"ESPEJO_SIN_COPIA_VALIDA seccionado_{año}.zip: sin sha256 ni copia medida en R2 (clave {ficha.get('clave')}, URL {INE.format(año)}); "
                         "no se baja del sitio sin huella (T-356 pendiente)")
    return hc._bajar_seccionado(str(año), destino, ficha["sha256"], cp, indice)


def comunidades_oficiales(comunidades: list[str], salida: Path) -> list[str]:
    """T-651 (D-259): las `comunidades` cuyos MANIFEST por elección bajo `salida/<aut>/` declaran `procedencia: "oficial"`."""
    out = []
    for c in comunidades:
        for f in sorted((salida / c).glob("[0-9]*/MANIFEST.json")):
            if json.loads(f.read_text(encoding="utf-8")).get("procedencia") == "oficial":
                out.append(c)
                break
    return out


def leer_calendario(raiz: Path = ROOT) -> dict[str, list[dict]]:
    """{comunidad: [filas en alcance, ordenadas]}."""
    out: dict[str, list[dict]] = {}
    with open(raiz_motor(raiz) / CALENDARIO, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["en_alcance"] == "si":
                out.setdefault(r["comunidad"], []).append(r)
    return out


def leer_composicion(comunidad: str, raiz: Path = ROOT) -> dict[str, str]:
    """{cusec vigente: distrito} de motor/datos/composicion/<comunidad>.csv."""
    with open(fichero_por_id(raiz_motor(raiz) / "datos/composicion", "{}.csv", comunidad), encoding="utf-8", newline="") as f:
        return {r["seccion"]: r["distrito"] for r in csv.DictReader(f)}


def composicion_vigente(aut: str, raiz: Path = ROOT) -> tuple[Path, str]:
    """(CSV de composición, run) del canonical_m08 VIGENTE (2023-07) de `aut` en el visor; falla si no hay exactamente una
    composición de ese run en MANIFEST_RUNS.json o si su sha256 no cuadra (nunca se cae al mapa anterior)."""
    import resultados_ligeros as rl
    from ddd_core import territorio_ids as ti
    prods = json.loads((raiz_motor(raiz) / PUBLICACIONES).read_text(encoding="utf-8"))["products"]
    vig = {ti.resolver_id(t): str(p["run_id"]) for t, p in rl.vigente_por_eleccion(prods, "canonical_m08", ambito="AUT").items()}
    run = vig.get(aut)
    if not run:
        raise SystemExit(f"SIN_M08_VIGENTE {aut}")
    fich = json.loads((raiz_motor(raiz) / COMPOSICION_RUNS).read_text(encoding="utf-8"))["ficheros"]
    c = [k for k, v in fich.items() if v["territorio"] == aut and str(v["run_id"]) == run]
    if len(c) != 1:
        raise SystemExit(f"SIN_COMPOSICION_DEL_RUN {aut} run {run}: {c}")
    ruta = raiz_motor(raiz) / "datos/composicion" / c[0]
    if eqs.sha256(ruta) != fich[c[0]]["sha256_csv"]:
        raise SystemExit(f"COMPOSICION_SHA_DISTINTO {ruta}")
    return ruta, run


def completar_composicion(comp: dict, vig_prov: dict) -> tuple[dict, list]:
    """Secciones vigentes (INE 2025) ausentes de la composición M06 (el M06 se generó con otra versión del seccionado)
    se asignan por geometría al distrito cuya unión de secciones conocidas queda más cerca; en empate, al de mayor
    contacto. Devuelve (composición completa, [(sección, distrito)]); el MANIFEST lo declara."""
    from shapely.ops import unary_union
    faltan = sorted(set(vig_prov) - set(comp))
    if not faltan:
        return comp, []
    por_d: dict = {}
    for sec, d in comp.items():
        if sec in vig_prov:
            por_d.setdefault(d, []).append(vig_prov[sec])
    poligonos = {d: unary_union(gs) for d, gs in por_d.items()}
    nueva, asignadas = dict(comp), []
    for sec in faltan:
        g = vig_prov[sec]
        orden = sorted(poligonos, key=lambda d: (round(g.distance(poligonos[d]), 3),
                                                  -g.buffer(1).intersection(poligonos[d]).area, str(d)))
        nueva[sec] = orden[0]
        asignadas.append((sec, orden[0]))
    return nueva, asignadas


def cera_en_secciones(votos: dict, hist: dict, cera: int) -> list[str]:
    """El Observatorio de La Rioja mete el voto CERA como una pseudo-sección (sin geometría) cuyos votos a candidaturas
    son exactamente los del CERA del total autonómico. Se identifica así (única sección sin geometría con ese total) y se
    excluye: el total autonómico no incluye CERA. Cualquier otra sección sin geometría sigue siendo pérdida."""
    if not cera:
        return []
    c = [s for s, x in votos.items() if s not in hist and x["votos_candidaturas"] == cera]
    return c if len(c) == 1 else []


def total_autonomico(doc: dict) -> dict:
    """Total de la comunidad del fichero hauteskundea (sin voto CERA): votos por sigla y a candidaturas."""
    siglas = doc["s"]
    _, _, cand, partidos = doc["autonomia"]
    return {"votos_candidaturas": cand, "votos": {siglas[i]: n for i, n in partidos}}


def cuadre_autonomico(votos: dict, res: dict, red: dict, total: dict) -> dict:
    """Σ distritos + perdido = Σ fuente exacto, y fuente por sección frente al total autonómico (D-17)."""
    c = rh.cuadre(votos, res, red, None, TOPE_D17)
    suma_fuente = c["votos_espejo"]
    of = sum(total["votos"].values())
    c["total_autonomico"] = of
    c["defecto_frente_total"] = round((of - suma_fuente) / of, 6) if of else 0.0
    c["dentro_tope_d17"] = abs(c["defecto_frente_total"]) <= TOPE_D17
    c["perdida_frente_fuente"] = round(c["votos_perdidos"] / suma_fuente, 6) if suma_fuente else 0.0
    c["perdida_dentro_tope"] = c["perdida_frente_fuente"] <= TOPE_D17
    c["perdidos_por_causa"] = {k: round(sum(v["votos"].values()), 1) for k, v in res["perdido"].items() if v["votos"]}
    c["ok"] = c["dif_max_partido"] == 0 and c["dentro_tope_d17"] and c["perdida_dentro_tope"]
    return c


def _id_nuevo(comunidad: str) -> str:
    """T-747d: id nuevo (`aut07`) de una comunidad dada con el nombre viejo (`castilla_y_leon`) o el nuevo; lo desconocido se deja tal cual."""
    try:
        return resolver_id(comunidad)
    except Exception:  # noqa: BLE001 - id fuera de la tabla maestra: se conserva (no casará con ningún `aut`)
        return comunidad


def homologacion(raiz: Path = ROOT) -> dict:
    """{(id nuevo de la comunidad, elección AAAAMM, sigla_fuente): partido_homologado} si existe la tabla (PR de siglas)."""
    p = raiz / HOMOLOGACION
    if not p.exists():
        return {}
    with open(p, encoding="utf-8", newline="") as f:
        return {(_id_nuevo(r["comunidad"]), r["eleccion"], r["sigla_fuente"]): r["partido_homologado"] for r in csv.DictReader(f)}


def ganador_h(votos: dict, hom: dict, com: str, ele: str, sin: set) -> str:
    agr: Counter = Counter()
    for s, n in votos.items():
        h = hom.get((com, ele, s))
        if h is None and hom:
            sin.add((com, ele, s))
        agr[h or s] += n
    return rh.ganador(dict(agr))[0]


def escribir_rotacion(path: Path, ganadores: dict) -> None:
    """ganadores = {AAAAMM: {distrito: ganador}}; columna `cambios` = veces que cambia entre elecciones consecutivas."""
    rh.escribir_rotacion(path, ganadores)


def procesar(com: str, filas: list[dict], a, indice: dict, vig_all: dict, pob: dict, todos: dict, hom: dict,
             sin: set, mapa: tuple[Path, str] | None = None) -> tuple[dict, dict, list]:
    if comunidades_oficiales([com], a.salida):  # T-651: nunca se reescribe como `secundaria` lo que ya viene de su fuente oficial
        print(f"OMITIDA {com}: procedencia oficial (la regenera su adaptador de fuente oficial, no el Observatorio)", flush=True)
        return {}, {}, []
    if mapa:
        with open(mapa[0], encoding="utf-8", newline="") as f:
            comp = {r["seccion"]: r["distrito"] for r in csv.DictReader(f)}
        ruta_comp = mapa[0]
    else:
        comp = leer_composicion(com)
        ruta_comp = fichero_por_id(ROOT / "motor/datos/composicion", "{}.csv", com)
    provincias = sorted({s[:2] for s in comp})
    geom_asignadas = []
    for c in provincias:
        comp, asg = completar_composicion(comp, vig_all[c])
        geom_asignadas += asg
    salida_c = a.salida / com
    ganadores, huecos, elecciones = {}, [], {}
    cca = filas[0]["cod_ine"]
    for fila in filas:
        ele = fila["mes"].replace("-", "")
        clave = f"{cca}-{ele}"
        año = indice["sekzioak"].get(clave)
        if año is None:
            huecos.append({"eleccion": ele, "motivo": f"sin datos por sección en el Observatorio ({fila['granularidad']}, {fila['completitud']})"})
            continue
        huellas, votos, eq, sin_censo, cera_excl = {}, {}, {}, [], []
        ruta_t = f"hauteskundea/{clave}.json"
        crudo_t = bajar(BASE + ruta_t, a.trabajo / "obs" / ruta_t)
        huellas[ruta_t] = sha(crudo_t)
        doc_t = json.loads(crudo_t)
        total = total_autonomico(doc_t)
        cera_prov = {c: v[4] for c, v in (doc_t.get("cera") or {}).items()}  # votos a candidaturas del voto CERA
        for c in provincias:
            ruta = f"sekzioa/{clave}/{c}.json"
            crudo = bajar(BASE + ruta, a.trabajo / "obs" / ruta)
            import historico_autonomico as ha  # T-771: control de provincia sobre los mismos bytes (`crudo`, caché fijada o sitio) que se reagregan
            ha.comprobar_provincia_obs(crudo, ruta)
            huellas[ruta] = sha(crudo)
            v = fnb.leer_provincia(json.loads(crudo))
            for x in v.values():  # el Observatorio deja sin censo algunas secciones (Canarias 2011): cuenta 0, se declara
                for k in rh.CAMPOS:
                    if x[k] is None:
                        x[k] = 0
                        sin_censo.append(k)
            por_año = {y: z.get(c, {}) for y, z in todos.items()}
            por_año.setdefault(2025, vig_all[c])  # respaldo: secciones posteriores al seccionado de la elección
            hist, _ = eqs.completar_geometrias(v, año, por_año)
            dx, dy = eqs.desplazamiento_sistematico(hist, vig_all[c])
            if dx or dy:
                from shapely.affinity import translate
                hist = {k: translate(g, dx, dy) for k, g in hist.items()}
            eq.update(eqs.equivalencia(hist, vig_all[c], pob))
            votos.update(v)
            cera_excl += [(c, s_) for s_ in cera_en_secciones(v, hist, cera_prov.get(c, 0))]
        for _c, sec in cera_excl:
            votos.pop(sec)
        res = rh.reagregar(votos, eq, comp)
        red = rh.redondear(res)
        c = cuadre_autonomico(votos, res, red, total)
        c["distritos"] = len(red)
        c["cera_excluido"] = [{"provincia": pv, "seccion": sc} for pv, sc in cera_excl]
        c["campos_sin_dato_a_cero"] = dict(Counter(sin_censo))
        c["aproximado_en_distrito"] = bool(geom_asignadas)
        c["nivel"] = "seccion"
        rh.escribir(salida_c / ele, com, red)
        extra = {"territorio": com, "run_m08": mapa[1], "composicion_ruta": ruta_composicion(ruta_comp)} if mapa else {}
        (salida_c / ele / "MANIFEST.json").write_text(json.dumps({
            "schema": SCHEMA, "comunidad": com, "eleccion": ele, **extra, "seccionado_historico": año, "peso": "poblacion (D-13)", "procedencia": "secundaria",
            "fuentes": {"observatorio": huellas, "seccionado_2025": eqs.sha256(a.seccionado), "padron_65034": eqs.sha256(a.padron),
                        "composicion": eqs.sha256(ruta_comp),
                        "asignacion_por_geometria": {
                            "secciones": len(geom_asignadas), "habitantes": sum(pob.get(s, 0) for s, _ in geom_asignadas),
                            "metodo": "sección vigente ausente de la composición M06 → distrito de la unión de secciones conocidas más próxima; empate: mayor contacto"},
                        "calendario": eqs.sha256(raiz_motor(ROOT) / CALENDARIO),
                        "historicos": {str(y): eqs.sha256(a.trabajo / "historicos" / f"seccionado_{y}.zip") for y in todos}},
            "cuadre": c}, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        ganadores[ele] = {d: ganador_h(r["votos"], hom, com, ele, sin) for d, r in red.items()}
        elecciones[ele] = c
        print(com, ele, c["ok"], c["votos_perdidos"], c["defecto_frente_total"], flush=True)
    if ganadores:
        escribir_rotacion(salida_c / "rotacion.csv", ganadores)
    (salida_c / "MANIFEST.json").write_text(json.dumps({
        "schema": SCHEMA, "comunidad": com, "elecciones": {e: {"ok": c["ok"], "defecto_frente_total": c["defecto_frente_total"],
                                                                "votos_perdidos": c["votos_perdidos"], "perdida_frente_fuente": c["perdida_frente_fuente"],
                                                                "cera_excluido": c["cera_excluido"], "campos_sin_dato_a_cero": c["campos_sin_dato_a_cero"],
                                                                "aproximado_en_distrito": c["aproximado_en_distrito"], "nivel": c["nivel"],
                                                                "perdidos_por_causa": c["perdidos_por_causa"]} for e, c in elecciones.items()},
        "huecos": huecos, "no_cuadran": sorted(e for e, c in elecciones.items() if not c["ok"])},
        ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return elecciones, ganadores, huecos


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--comunidad", nargs="+", required=True)
    ap.add_argument("--trabajo", type=Path, required=True)
    ap.add_argument("--seccionado", type=Path, default=ROOT / "motor/inputs/seccionado_2025.zip")
    ap.add_argument("--padron", type=Path, default=ROOT / "motor/inputs/65034.csv.zip")
    ap.add_argument("--salida", type=Path, default=None,
                    help=f"por defecto datos/resultados/historico/autonomicas ({SALIDA_VIGENTE} con --mapa-vigente)")
    ap.add_argument("--mapa-vigente", action="store_true",
                    help="solo la elección vigente, sobre la composición del run M08 vigente del visor (T-427)")
    a = ap.parse_args(argv)
    if a.salida is None:
        a.salida = ROOT / (SALIDA_VIGENTE if a.mapa_vigente else "datos/resultados/historico/autonomicas")
    if a.mapa_vigente:  # T-651: no reescribir como `secundaria` lo que ya viene de su fuente oficial
        oficiales = comunidades_oficiales(a.comunidad, a.salida)
        for c in oficiales:
            print(f"OMITIDA {c}: procedencia oficial (la regenera su adaptador de fuente oficial, no el Observatorio)", flush=True)
        a.comunidad = [c for c in a.comunidad if c not in oficiales]
        if not a.comunidad:
            return 0
    cal = leer_calendario()
    if a.mapa_vigente:
        cal = {c: [f for f in fs if f.get("vigente") == "si"] for c, fs in cal.items()}
    desconocidas = [c for c in a.comunidad if c not in cal]
    if desconocidas:
        raise SystemExit(f"COMUNIDAD_SIN_CALENDARIO {desconocidas}")
    indice = json.loads((ROOT / INDICE).read_text(encoding="utf-8"))
    años = sorted({y for com in a.comunidad for f in cal[com]
                   if (y := indice["sekzioak"].get(f"{f['cod_ine']}-{f['mes'].replace('-', '')}"))})
    todos = {}
    for y in años:
        z = a.trabajo / "historicos" / f"seccionado_{y}.zip"
        if not z.exists():
            bajar_seccionado_ine(y, z)
        verificar_seccionado_ine(y, z)
        todos[y] = eqs.leer_seccionado(z)
    vig_all, pob = eqs.leer_seccionado(a.seccionado), eqs.leer_padron(a.padron)
    hom, sin, ok = homologacion(), set(), True
    for com in a.comunidad:
        mapa = composicion_vigente(com) if a.mapa_vigente else None
        el, _, _ = procesar(com, cal[com], a, indice, vig_all, pob, todos, hom, sin, mapa)
        ok &= all(c["ok"] for c in el.values())
    if sin:
        a.salida.mkdir(parents=True, exist_ok=True)
        (a.salida / "siglas_sin_homologar.json").write_text(json.dumps(sorted(sin), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
