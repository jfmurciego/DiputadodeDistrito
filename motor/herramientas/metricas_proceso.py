#!/usr/bin/env python3
"""Métricas del proceso (T-65): 00 a la primera, minutos de Actions, PR y CI, coste de agentes.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.3.0
CAMBIOS: 1.3.0 (M-A7-14): definición única de «éxito a la primera» de P00. Clave = (territorios del lanzamiento, elección); numerador = claves cuyo PRIMER run de
  «Comprobar y lanzar» desde `main` acaba en éxito; fuera los ensayos («Solo comprobar», «Ensayo en seco de la época»), la prueba de humo, las ramas que no son `main`
  (entre ellas `claude/medicion-*`) y los runs cancelados u omitidos. Se publican también el éxito eventual (alguna vez) y el éxito por run. `ejecuciones_00` pasa a ser esa
  medida (con los campos que ya lee `web/dashboard/metricas.html`); la serie anterior (T-65, T-633) se conserva sin cambios en `ejecuciones_00_serie_antigua`. El resto, idéntico.
MOTIVO 1.3.0: auditoría del 18-12-2026 (M-A7-14): 18,3 % (propia) frente a 32 % y 44 % según la definición; mezclaba ensayos y ramas de medición, y la meta del 60 % no era auditable.
ANTERIOR: archivo/legacy/herramientas/metricas_proceso_v1.2.5_20261218.py
NOMBRE DE VERSIÓN: Métricas del proceso con definición única de «éxito a la primera» de P00
FECHA: 2026-12-18
ESTADO: candidato
CAMBIOS 1.2.5 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR (1.2.5): archivo/legacy/herramientas/metricas_proceso_v1.2.4_20261207.py
CAMBIOS 1.2.3: T-633 (D-243): «00 a la primera» se mide con las ejecuciones de p00-campana.yml («P00 Campaña»), no con la 00 borrada
  (ejecucion-completa-proyecto.yml). Filtro extraído a `runs_de_00`. El resto, idéntico.
ANTERIOR (1.2.3): archivo/legacy/herramientas/metricas_proceso_v1.2.3_20261202.py
  (1.2.3 = T-633; antes, 1.2.2: archivo/legacy/herramientas/metricas_proceso_v1.2.2_20261202.py)
  1.2.4 (revisor de #1191): el territorio del run de campaña es el tercer campo del run-name («P00 Campaña · campaña · {territorios} ·
  {elección} · {modo}»; varios, separados por comas, se reparten); `runs_de_00` excluye «Solo comprobar» y «prueba de humo».
CAMBIOS 1.2.2: T-614: RUN_NAME acepta también el run-name nuevo de la 00 antigua («_P00 en retirada · 00 antigua · …»). El resto, idéntico.
ANTERIOR (1.2.1): archivo/legacy/herramientas/metricas_proceso_v1.2.1_20261201.py
CAMBIOS 1.2.0: T-538 (medida viva de la tubería). (1) `motor_por_territorio`: de cada run de la 00, P10, P20 y P30 con territorio, minutos de
  job, de motor (pasos «Ejecutar módulo» y «P26 rehacer M06») y de entorno (preparar imagen, dependencias, checkout) y su
  porcentaje. (2) Presupuesto de tiempo (--presupuesto-min, 14): al agotarse se guarda lo hecho con la caché y `completo`=false;
  la semana siguiente continúa. (3) Los runs «skipped» no consultan jobs (0 min). Causa de la medida parada desde el 9-11:
  el job semanal (timeout 20 min) hacía >1.000 consultas de jobs, casi todas de runs omitidos de la fusión automática, y moría
  cancelado (run 45211273880, 23-11) antes de empujar; la caché solo se guardaba al terminar, así que cada semana empezaba de cero.
CAMBIOS 1.1.2: T-366, el run de CI pasa a llamarse «P90 Automático» (p90-automatico.yml); se aceptan los dos nombres.
CAMBIOS 1.1.1: T-215 (corte 5.0.0, paso 4), el run-name de la 00 empieza por «P00 Campaña»; se acepta también el viejo
  («00 Ejecución Completa del Proyecto») para el histórico.
CAMBIOS: runs por ventanas de fechas (bisecta si una ventana llega al tope de 1.000), reintentos con espera en la API,
  minutos de Actions = suma de la duración real de los jobs (caché por run), no el reloj del run (T-161).
MOTIVO: T-155 (#615): con una sola consulta topada a 1.000 daba 5.920 min frente a 46.284 reales (27-10 → 10-11).
ANTERIOR (1.2.4): archivo/legacy/herramientas/metricas_proceso_v1.2.0_20261201.py
CAMBIOS 1.2.1: T-596 (D-239), el run de CI pasa a llamarse «PAUT Automáticos» (mismo p90-automatico.yml); se aceptan los tres nombres.
ANTERIOR (1.2.0): archivo/legacy/herramientas/metricas_proceso_v1.1.2_20261130.py
QUÉ HACE: con la API REST de GitHub (stdlib; token de GH_TOKEN/GITHUB_TOKEN, o `gh api` si no hay) y los ficheros del
  repo escribe motor/orchestracion/metricas_proceso.json (y un espejo opcional para el dashboard):
  - «Éxito a la primera» de P00 (`ejecuciones_00`, M-A7-14): clave = (territorios del lanzamiento, elección); a la primera = el primer run de
    «Comprobar y lanzar» desde `main` acaba en éxito; también el éxito eventual y el éxito por run (ver `calcular_exito_primera`).
  - Serie anterior (`ejecuciones_00_serie_antigua`): 00 por territorio, intentos hasta el primer éxito y % que pasan a la primera, por semana. El territorio sale de
    (1) el run-name, (2) motor/territorios/*/evidencia/ejecuciones_completas/<run>.json, (3) la línea `TERRITORY:` del job
    «Planificar» (máximo --max-logs descargas por ejecución; lo resuelto se conserva en `cache`). Cuentan también los
    runs encadenados de github-actions[bot]; cancelados y omitidos no son intentos.
  - minutos de Actions por workflow (reloj de cada run) y por territorio (suma de jobs de cada 00).
  - PR fusionadas por día, horas de PR abierta a fusionada, duración de `pruebas` (run «Pruebas de la Plataforma»).
  - fallos de CI en PR por causa (job y paso fallidos; máximo --max-detalle consultas por ejecución).
  - coste de agentes desde los LIBRO_DE_COSTES*.md (filas de tabla y tokens citados en las notas).
NO HACE: lanzar ni publicar nada; no usa modelos. Solo lee.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys as _sys_t754  # noqa: E402
from pathlib import Path as _Path_t754  # noqa: E402
if str(_Path_t754(__file__).resolve().parents[1]) not in _sys_t754.path:  # T-754: los paquetes viven en motor/
    _sys_t754.path.insert(0, str(_Path_t754(__file__).resolve().parents[1]))
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "ddd.metricas-proceso/1"
SALIDA = "motor/orchestracion/metricas_proceso.json"
WF_00 = "p00-campana.yml"
NOMBRE_PRUEBAS = "Pruebas de la Plataforma"  # nombre anterior a T-366
NOMBRES_PRUEBAS = (NOMBRE_PRUEBAS, "P90 Automático", "PAUT Automáticos")  # T-366; el tercero desde T-596
OBJETIVO_PRIMERA = 60.0
TERMINALES = {"success", "failure", "timed_out", "startup_failure"}
EVENTOS_NO_00 = {"pull_request", "pull_request_target", "push"}
RUN_NAME = re.compile(r"^(?:_P00 en retirada · 00 antigua|P00 Campaña|00 Ejecución Completa del Proyecto) · (.+?) · (.+)$")
# Los runs de p00-campana.yml («P00 Campaña · campaña · …») se tratan antes con RUN_NAME_CAMPANA; el genérico queda para P10/P20/P30.
# P00 Campaña (p00-campana.yml): «P00 Campaña · campaña · {territorios} · {elección} · {modo}» o «… · prueba de humo».
RUN_NAME_CAMPANA = re.compile(r"^P00 Campaña · campaña · (.+?) · (.+) · (Solo comprobar|Comprobar y lanzar)$")
PRUEBA_DE_HUMO = "prueba de humo"
REINTENTOS = 5
TOPE_SEMANAL_MIN = 15000  # D-46 (propietario): aviso al 70 % y al 100 %, sin corte automático
AVISOS_PCT = (70, 100)
TOPE_CONSULTA = 1000  # la API de runs no devuelve más de 1.000 resultados por consulta filtrada
LINEA_TERRITORIO = re.compile(r"TERRITORY:\s*(.+?)\s*$")
# T-538: tubería de un territorio (la 00 y las fases que encadena) y clasificación de pasos por el nombre.
WF_TUBERIA = (WF_00, "p20-distritos.yml", "p10-fuentes.yml", "p30-resultados-electorales.yml")
JOBS_PLANIFICAR = ("Planificar", "P20 Territorio y modo", "P20 Preparar contrato")
PASO_MOTOR = re.compile(r"^(Ejecutar módulo|P26 rehacer M06)", re.I)
PASO_ENTORNO = re.compile(r"(Preparar entorno|entorno del motor|dependencias|setup-buildx|setup-python|checkout|Set up job|Obtener código)", re.I)
PRESUPUESTO_MIN = 14  # el job semanal tiene timeout de 20 min


def ts(valor):
    return datetime.fromisoformat(valor.replace("Z", "+00:00")) if valor else None


def semana(valor):
    y, w, _ = ts(valor).isocalendar()
    return f"{y}-W{w:02d}"


def minutos(ini, fin):
    a, b = ts(ini), ts(fin)
    return max(0.0, (b - a).total_seconds() / 60) if a and b else 0.0


def mediana(xs):
    return round(statistics.median(xs), 2) if xs else None


def p90(xs):
    if not xs:
        return None
    xs = sorted(xs)
    return round(xs[min(len(xs) - 1, int(0.9 * len(xs)))], 2)


# ---------------------------------------------------------------- cliente REST
class Cliente:
    """GET sobre la API REST. `get` devuelve JSON; `texto` sigue la redirección de los logs sin reenviar el token."""

    def __init__(self, repo, token=None):
        self.repo = repo
        self.token = token or os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")

    def _url(self, ruta, params):
        q = ("?" + urllib.parse.urlencode(params)) if params else ""
        return f"https://api.github.com/repos/{self.repo}/{ruta}{q}"

    def _cab(self):
        h = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "ddd-metricas"}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    def get(self, ruta, params=None):
        """GET con reintentos y espera exponencial (la API resetea conexiones en lotes largos, y limita en 403/429/5xx)."""
        for intento in range(REINTENTOS):
            try:
                if not self.token:
                    out = subprocess.run(["gh", "api", f"repos/{self.repo}/{ruta}", "-X", "GET",
                                          *sum((["-f", f"{k}={v}"] for k, v in (params or {}).items()), [])],
                                         capture_output=True, text=True, check=True)
                    return json.loads(out.stdout)
                with urllib.request.urlopen(urllib.request.Request(self._url(ruta, params), headers=self._cab()), timeout=60) as r:
                    return json.load(r)
            except urllib.error.HTTPError as e:
                if e.code not in (403, 429, 500, 502, 503, 504) or intento == REINTENTOS - 1:
                    raise
            except (OSError, subprocess.CalledProcessError, ValueError):
                if intento == REINTENTOS - 1:
                    raise
            time.sleep(2 ** (intento + 1))

    def texto(self, ruta):
        if not self.token:
            return subprocess.run(["gh", "api", f"repos/{self.repo}/{ruta}"], capture_output=True, text=True, check=True).stdout

        class _Sin(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k):
                return None

        op = urllib.request.build_opener(_Sin)
        try:
            op.open(urllib.request.Request(self._url(ruta, None), headers=self._cab()), timeout=60)
        except urllib.error.HTTPError as e:
            if e.code not in (301, 302, 303, 307, 308):
                raise
            with urllib.request.urlopen(e.headers["Location"], timeout=120) as r:
                return r.read().decode("utf-8", "replace")
        return ""


def paginar(api, ruta, params, clave, parar=None, max_paginas=60):
    """Lista todas las páginas; `parar(item)` True corta (listas ordenadas por fecha)."""
    out = []
    for pagina in range(1, max_paginas + 1):
        datos = api.get(ruta, {**params, "per_page": 100, "page": pagina})
        items = datos[clave] if clave else datos
        for it in items:
            if parar and parar(it):
                return out
            out.append(it)
        if len(items) < 100:
            break
    return out


def _iso(d):
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def runs_por_ventanas(api, desde, hasta, horas=6, params=None):
    """Todos los runs creados en [desde, hasta]: ventanas de `horas`; si una llega al tope de la API se parte por la mitad."""
    vistos = {}

    def ventana(a, b):
        items = paginar(api, "actions/runs", {**(params or {}), "created": f"{_iso(a)}..{_iso(b)}"}, "workflow_runs")
        if len(items) >= TOPE_CONSULTA and (b - a) > timedelta(seconds=1):
            m = a + (b - a) / 2
            ventana(a, m.replace(microsecond=0))
            ventana(m.replace(microsecond=0) + timedelta(seconds=1), b)
            return
        if len(items) >= TOPE_CONSULTA:
            print(f"AVISO: ≥{TOPE_CONSULTA} runs en un solo segundo ({_iso(a)}); resultado incompleto", file=sys.stderr)
        for it in items:
            vistos[it["id"]] = it

    paso = timedelta(hours=horas)
    a = desde
    while a < hasta:
        b = min(a + paso, hasta)
        ventana(a, b)
        a = b + timedelta(seconds=1)
    return list(vistos.values())


# ------------------------------------------------------------------- territorio
def cargar_evidencia(raiz):
    """run_id -> territory_id y nombre -> id, desde las evidencias de ejecución completa."""
    por_run, por_nombre = {}, {}
    for f in glob.glob(str(raiz_motor(Path(raiz)) / "territorios/*/evidencia/ejecuciones_completas/*.json")):
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        tid = d.get("territory_id")
        if not tid:
            continue
        if d.get("workflow_run_id"):
            por_run[str(d["workflow_run_id"])] = tid
        if d.get("territory_name"):
            por_nombre[d["territory_name"]] = tid
    return por_run, por_nombre


def territorio_de_log(api, run_id):
    jobs = api.get(f"actions/runs/{run_id}/jobs", {"per_page": 100})["jobs"]
    plan = next((j for j in jobs if j["name"].startswith(JOBS_PLANIFICAR)), None)
    if not plan:
        return None
    for linea in api.texto(f"actions/jobs/{plan['id']}/logs").splitlines():
        m = LINEA_TERRITORIO.search(linea)
        if m:
            return m.group(1)
    return None


def resolver_territorios(api, runs_00, evidencia, cache, max_logs, limite=None):
    por_run, por_nombre = evidencia
    res, descargas = {}, 0
    for r in sorted(runs_00, key=lambda x: x["created_at"], reverse=True):
        rid = str(r["id"])
        titulo = r.get("display_title") or ""
        mc = RUN_NAME_CAMPANA.match(titulo)
        m = None if mc else RUN_NAME.match(titulo)
        if mc:
            t = ", ".join(sorted(x.strip() for x in mc.group(1).split(",") if x.strip())) or None
        elif m:
            t = m.group(1)
        elif rid in por_run:
            t = por_run[rid]
        elif rid in cache:
            t = cache[rid]
        elif descargas < max_logs and not agotado(limite):
            descargas += 1
            try:
                t = territorio_de_log(api, rid)
            except (OSError, subprocess.CalledProcessError, KeyError, ValueError):
                t = None
            if t:
                t = por_nombre.get(t, t)
                cache[rid] = t
        else:
            t = None
        if t and mc:
            res[rid] = ", ".join(por_nombre.get(x, x) for x in t.split(", "))
        else:
            res[rid] = por_nombre.get(t, t) if t else None
    return res


# ---------------------------------------------------------------------- cálculos
def runs_de_00(runs):
    """Runs de P00 Campaña (T-633): los que miden «00 a la primera»."""
    def cuenta(r):
        titulo = r.get("display_title") or ""
        return not (titulo.endswith(" · Solo comprobar") or PRUEBA_DE_HUMO in titulo)  # no son intentos de lanzamiento

    return [r for r in runs if (r.get("path") or "").endswith(WF_00) and r.get("event") not in EVENTOS_NO_00 and cuenta(r)]


def mc_multi(t):
    return isinstance(t, str) and ", " in t


def calcular_00(runs_00, territorios):
    """Intentos hasta el primer éxito por territorio y % a la primera por semana."""
    por_t = defaultdict(list)
    cancelados = sin_territorio = 0
    por_actor = defaultdict(int)
    for r in sorted(runs_00, key=lambda x: x["created_at"]):
        if r.get("conclusion") not in TERMINALES:
            cancelados += 1
            continue
        por_actor[(r.get("actor") or {}).get("login", "?")] += 1
        t = territorios.get(str(r["id"]))
        if not t:
            sin_territorio += 1
            continue
        for x in (t.split(", ") if mc_multi(t) else [t]):
            por_t[x].append(r)
    filas, semanas = [], defaultdict(lambda: {"territorios": 0, "primera": 0, "runs": 0, "runs_ok": 0})
    for t, rs in sorted(por_t.items()):
        ok = next((i for i, r in enumerate(rs) if r["conclusion"] == "success"), None)
        s = semana(rs[0]["created_at"])
        filas.append({"territorio": t, "semana_inicio": s, "runs": len(rs),
                      "intentos_hasta_exito": None if ok is None else ok + 1,
                      "a_la_primera": ok == 0, "con_exito": ok is not None})
        semanas[s]["territorios"] += 1
        semanas[s]["primera"] += int(ok == 0)
        for r in rs:
            sr = semana(r["created_at"])
            semanas[sr]["runs"] += 1
            semanas[sr]["runs_ok"] += int(r["conclusion"] == "success")
    por_semana = [{"semana": s, **v,
                   "pct_a_la_primera": round(100 * v["primera"] / v["territorios"], 1) if v["territorios"] else None,
                   "pct_runs_ok": round(100 * v["runs_ok"] / v["runs"], 1) if v["runs"] else None}
                  for s, v in sorted(semanas.items())]
    n = len(filas)
    con_exito = [f for f in filas if f["con_exito"]]
    return {
        "objetivo_pct_a_la_primera": OBJETIVO_PRIMERA,
        "territorios": n,
        "con_exito": len(con_exito),
        "a_la_primera": sum(f["a_la_primera"] for f in filas),
        "pct_a_la_primera": round(100 * sum(f["a_la_primera"] for f in filas) / n, 1) if n else None,
        "intentos_medianos_hasta_exito": mediana([f["intentos_hasta_exito"] for f in con_exito]),
        "runs_cancelados_u_omitidos": cancelados,
        "runs_sin_territorio": sin_territorio,
        "runs_por_actor": dict(sorted(por_actor.items())),
        "por_semana": por_semana,
        "por_territorio": filas,
    }


# M-A7-14: definición única de «éxito a la primera» de P00. Ejemplo de título:
# «P00 Campaña · campaña · aut02, aut07 · legislatura vigente · Comprobar y lanzar» (los modos son los tres de la «Qué hacer» de p00-campana.yml).
RUN_NAME_LANZAMIENTO = re.compile(r"^P00 Campaña · campaña · (.+?) · (.+) · (Solo comprobar|Comprobar y lanzar|Ensayo en seco de la época)$")
MODO_LANZAMIENTO = "Comprobar y lanzar"
RAMA_LANZAMIENTO = "main"
PREFIJO_RAMA_MEDICION = "claude/medicion-"
DEFINICION_EXITO = ("clave = (territorios del lanzamiento, elección); a la primera = el primer run de «Comprobar y lanzar» desde main "
                    "acaba en éxito; fuera ensayos, prueba de humo, ramas distintas de main y runs cancelados u omitidos")


def clave_lanzamiento(titulo):
    """(territorios ordenados, elección, modo) del run-name de P00 Campaña; None si el título no es de una campaña."""
    m = RUN_NAME_LANZAMIENTO.match(titulo or "")
    if not m:
        return None
    territorios = ", ".join(sorted({x.strip() for x in m.group(1).split(",") if x.strip()}))
    return territorios, m.group(2), m.group(3)


def _pct(a, b):
    return round(100 * a / b, 1) if b else None


def calcular_exito_primera(runs):
    """Definición única de «éxito a la primera» de P00 (M-A7-14). Clave = (territorios del lanzamiento, elección): el lote tal como
    se lanzó, ordenado; numerador = claves cuyo primer run de «Comprobar y lanzar» desde `main` acaba en éxito (un run relanzado,
    `run_attempt` > 1, no es a la primera). Excluye ensayos, prueba de humo, ramas distintas de `main` (incluidas
    `claude/medicion-*`), runs no terminales (cancelados, omitidos) y títulos que no son de campaña. Publica también el éxito
    eventual (alguna vez) y el éxito por run."""
    por_clave, excluidos = defaultdict(list), defaultdict(int)
    for r in sorted(runs, key=lambda x: (x["created_at"], x["id"])):
        if not (r.get("path") or "").endswith(WF_00) or r.get("event") in EVENTOS_NO_00:
            continue  # otro workflow, o la prueba de humo (pull_request): no es un lanzamiento
        k = clave_lanzamiento(r.get("display_title"))
        if k is None:
            excluidos["sin_clave"] += 1
        elif k[2] != MODO_LANZAMIENTO:
            excluidos["ensayos"] += 1
        elif (r.get("head_branch") or "") != RAMA_LANZAMIENTO:
            excluidos["rama_de_medicion" if (r.get("head_branch") or "").startswith(PREFIJO_RAMA_MEDICION) else "otra_rama"] += 1
        elif r.get("conclusion") not in TERMINALES:
            excluidos["cancelados_u_omitidos"] += 1
        else:
            por_clave[(k[0], k[1])].append(r)
    filas, semanas = [], defaultdict(lambda: {"claves": 0, "primera": 0, "runs": 0, "runs_ok": 0})
    for (territorios, eleccion), rs in sorted(por_clave.items()):
        ok = next((i for i, r in enumerate(rs) if r["conclusion"] == "success"), None)
        intentos = None if ok is None else sum(r.get("run_attempt") or 1 for r in rs[:ok + 1])  # un relanzamiento del mismo run es otro intento
        s = semana(rs[0]["created_at"])
        filas.append({"territorios": territorios, "eleccion": eleccion, "semana_inicio": s, "runs": len(rs),
                      "intentos_hasta_exito": intentos, "a_la_primera": intentos == 1, "con_exito": ok is not None})
        semanas[s]["claves"] += 1
        semanas[s]["primera"] += int(intentos == 1)
        for r in rs:
            sr = semana(r["created_at"])
            semanas[sr]["runs"] += 1
            semanas[sr]["runs_ok"] += int(r["conclusion"] == "success")
    n = len(filas)
    a_la_primera = sum(f["a_la_primera"] for f in filas)
    con_exito = [f for f in filas if f["con_exito"]]
    n_runs = sum(f["runs"] for f in filas)
    runs_ok = sum(v["runs_ok"] for v in semanas.values())
    por_semana = [{"semana": s, "claves": v["claves"], "territorios": v["claves"], "primera": v["primera"],
                   "pct_a_la_primera": _pct(v["primera"], v["claves"]), "runs": v["runs"], "runs_ok": v["runs_ok"],
                   "pct_runs_ok": _pct(v["runs_ok"], v["runs"])} for s, v in sorted(semanas.items())]
    return {
        "definicion": DEFINICION_EXITO,
        "objetivo_pct_a_la_primera": OBJETIVO_PRIMERA,
        "claves": n,
        "territorios": n,  # nombre que lee web/dashboard/metricas.html: aquí es el número de claves
        "a_la_primera": a_la_primera,
        "con_exito": len(con_exito),
        "pct_a_la_primera": _pct(a_la_primera, n),
        "pct_eventual": _pct(len(con_exito), n),
        "runs": n_runs,
        "runs_ok": runs_ok,
        "pct_por_run": _pct(runs_ok, n_runs),
        "intentos_medianos_hasta_exito": mediana([f["intentos_hasta_exito"] for f in con_exito]),
        "excluidos": dict(sorted(excluidos.items())),
        "por_semana": por_semana,
        "por_clave": filas,
    }


def desglose_de_jobs(jobs):
    """[minutos de pasos, de motor, de entorno] de un run (suma de pasos; los jobs saltados no cuentan)."""
    tot = mot = ent = 0.0
    for j in jobs:
        for p in j.get("steps") or []:
            d = minutos(p.get("started_at"), p.get("completed_at"))
            tot += d
            if PASO_MOTOR.search(p.get("name") or ""):
                mot += d
            elif PASO_ENTORNO.search(p.get("name") or ""):
                ent += d
    return [round(tot, 3), round(mot, 3), round(ent, 3)]


def minutos_de_jobs(api, rid, cache_min, cache_desg=None, forzar=False):
    """Duración real: suma de (completed_at - started_at) de todos los jobs del run (el /timing da 0 en repo público).
    Con `cache_desg` guarda también el desglose motor/entorno (T-538); `forzar` repite la consulta si falta ese desglose."""
    if rid not in cache_min or (forzar and cache_desg is not None and rid not in cache_desg):
        jobs = paginar(api, f"actions/runs/{rid}/jobs", {"filter": "all"}, "jobs")
        cache_min[rid] = round(sum(minutos(j.get("started_at"), j.get("completed_at")) for j in jobs), 3) if jobs else None
        if cache_desg is not None and jobs:
            cache_desg[rid] = desglose_de_jobs(jobs)
    return cache_min[rid]


def agotado(limite):
    """True si ya pasó el instante `limite` (time.monotonic) del presupuesto de tiempo; None = sin límite."""
    return limite is not None and time.monotonic() >= limite


def minutos_de_runs(api, runs, cache_min, max_detalle, cache_desg=None, con_desglose=(), limite=None):
    """run_id -> minutos. Jobs reales (con caché); sin jobs, pasado el tope de consultas o el presupuesto de tiempo, reloj
    del run (los «skipped» valen 0 sin consultar). Primero los runs de `con_desglose`. Devuelve (minutos, nº reloj)."""
    res, consultas, reloj = {}, 0, 0
    orden = sorted(runs, key=lambda x: x["created_at"], reverse=True)
    orden.sort(key=lambda x: str(x["id"]) not in con_desglose)
    for r in orden:
        if r.get("conclusion") is None:
            continue
        rid = str(r["id"])
        if r.get("conclusion") == "skipped":
            res[rid] = 0.0
            continue
        m = cache_min.get(rid)
        falta = rid not in cache_min or (rid in con_desglose and cache_desg is not None and rid not in cache_desg)
        if falta and consultas < max_detalle and not agotado(limite):
            consultas += 1
            try:
                m = minutos_de_jobs(api, rid, cache_min, cache_desg, forzar=rid in con_desglose)
            except (OSError, subprocess.CalledProcessError, KeyError, ValueError):
                m = None
        if m is None:
            reloj += 1
            m = minutos(r.get("run_started_at") or r.get("created_at"), r.get("updated_at"))
        res[rid] = m
    return res, reloj


def minutos_por_workflow(runs, por_run=None):
    acc = defaultdict(lambda: {"runs": 0, "minutos": 0.0})
    for r in runs:
        if r.get("conclusion") is None:
            continue
        a = acc[r.get("name") or r.get("path") or "?"]
        a["runs"] += 1
        a["minutos"] += (por_run or {}).get(str(r["id"])) if por_run and str(r["id"]) in por_run else \
            minutos(r.get("run_started_at") or r.get("created_at"), r.get("updated_at"))
    filas = [{"workflow": k, "runs": v["runs"], "minutos": round(v["minutos"], 1)} for k, v in acc.items()]
    return sorted(filas, key=lambda f: -f["minutos"])


def gasto_semanal(runs, por_run, tope=TOPE_SEMANAL_MIN):
    """Minutos de jobs por semana ISO (fecha de creación del run) frente al tope; `aviso` = mayor umbral cruzado (70/100) o None."""
    acc = defaultdict(float)
    for r in runs:
        if str(r["id"]) in por_run:
            acc[semana(r["created_at"])] += por_run[str(r["id"])]
    filas = []
    for sem, m in sorted(acc.items()):
        pct = 100 * m / tope
        cruzados = [u for u in AVISOS_PCT if pct >= u]
        filas.append({"semana": sem, "minutos": round(m, 1), "pct_tope": round(pct, 1), "aviso": max(cruzados) if cruzados else None})
    return {"tope_minutos": tope, "avisos_pct": list(AVISOS_PCT), "corte_automatico": False, "por_semana": filas,
            "aviso_semana_actual": filas[-1]["aviso"] if filas else None}


def minutos_por_territorio(runs_00, territorios, por_run):
    acc = defaultdict(float)
    for r in runs_00:
        rid = str(r["id"])
        if rid in por_run:
            acc[territorios.get(rid) or "(sin territorio)"] += por_run[rid]
    return sorted(({"territorio": t, "minutos": round(m, 1)} for t, m in acc.items()), key=lambda f: -f["minutos"])


def calcular_motor(runs, territorios, desglose):
    """T-538: por territorio, minutos de pasos, de motor y de entorno de los runs de la tubería, y su porcentaje.
    Cada run se identifica por su territorio (`TERRITORY:`/run-name/evidencia), nunca por el orden de los runs."""
    acc = defaultdict(lambda: [0, 0.0, 0.0, 0.0])
    sin_territorio = sin_desglose = 0
    for r in runs:
        rid = str(r["id"])
        if r.get("conclusion") is None:
            continue
        t = territorios.get(rid)
        if not t:
            sin_territorio += 1
            continue
        d = desglose.get(rid)
        if not d:
            sin_desglose += 1
            continue
        a = acc[t]
        a[0] += 1
        for i in range(3):
            a[i + 1] += d[i]
    filas = [{"territorio": t, "runs": a[0], "minutos_pasos": round(a[1], 1), "minutos_motor": round(a[2], 1),
              "minutos_entorno": round(a[3], 1),
              "pct_motor": round(100 * a[2] / a[1], 1) if a[1] else None,
              "pct_entorno": round(100 * a[3] / a[1], 1) if a[1] else None} for t, a in sorted(acc.items())]
    pcts = [f["pct_motor"] for f in filas if f["pct_motor"] is not None]
    return {"territorios": len(filas), "pct_motor_mediano": mediana(pcts),
            "runs_sin_territorio": sin_territorio, "runs_sin_desglose": sin_desglose,
            "nota": "pasos «Ejecutar módulo» y «P26 rehacer M06» = motor; entorno = imagen, dependencias, checkout; "
                    "porcentajes sobre la suma de pasos de los jobs",
            "por_territorio": filas}


def calcular_prs(prs, desde):
    fusionadas = [p for p in prs if p.get("merged_at") and ts(p["merged_at"]) >= desde]
    por_dia = defaultdict(int)
    horas = []
    for p in fusionadas:
        por_dia[p["merged_at"][:10]] += 1
        horas.append(minutos(p["created_at"], p["merged_at"]) / 60)
    return {"fusionadas": len(fusionadas), "fusionadas_por_dia": dict(sorted(por_dia.items())),
            "horas_abierta_mediana": mediana(horas), "horas_abierta_p90": p90(horas)}


def calcular_pruebas(runs):
    ok = [minutos(r.get("run_started_at") or r["created_at"], r["updated_at"]) for r in runs
          if r.get("name") in NOMBRES_PRUEBAS and r.get("event") == "pull_request" and r.get("conclusion") == "success"]
    return {"runs_ok": len(ok), "minutos_mediana": mediana(ok), "minutos_p90": p90(ok)}


def causa_de_jobs(jobs):
    for j in jobs:
        if j.get("conclusion") == "failure":
            paso = next((s["name"] for s in j.get("steps") or [] if s.get("conclusion") == "failure"), "(sin paso)")
            return f"{j['name']} · {paso}"
    return "(sin job fallido)"


def fallos_ci(api, runs, cache_causas, max_detalle, limite=None):
    fallidos = [r for r in runs if r.get("event") == "pull_request" and r.get("conclusion") == "failure"]
    consultas, cuenta = 0, defaultdict(int)
    for r in sorted(fallidos, key=lambda x: x["created_at"], reverse=True):
        rid = str(r["id"])
        if rid not in cache_causas:
            if consultas >= max_detalle or agotado(limite):
                cuenta["(sin clasificar)"] += 1
                continue
            consultas += 1
            try:
                cache_causas[rid] = f"{r.get('name', '?')} / " + causa_de_jobs(api.get(f"actions/runs/{rid}/jobs", {"per_page": 100})["jobs"])
            except (OSError, subprocess.CalledProcessError, KeyError, ValueError):
                cuenta["(sin clasificar)"] += 1
                continue
        cuenta[cache_causas[rid]] += 1
    return {"total": len(fallidos), "por_causa": dict(sorted(cuenta.items(), key=lambda kv: -kv[1]))}


NUM = r"(\d[\d.,]*)"


def a_entero(s):
    return int(re.sub(r"[.,]", "", s))


def leer_costes(raiz):
    filas, notas = [], []
    for f in sorted(glob.glob(str(Path(raiz) / "**/LIBRO_DE_COSTES*.md"), recursive=True)):
        rel = str(Path(f).relative_to(raiz))
        if rel.startswith("archivo/legacy/"):
            continue
        for linea in Path(f).read_text(encoding="utf-8").splitlines():
            if linea.startswith("|"):
                c = [x.strip() for x in linea.strip().strip("|").split("|")]
                if len(c) >= 9 and re.match(r"\d{4}-\d{2}-\d{2}", c[0]):
                    filas.append({"fecha": c[0], "agente": c[1], "modelo": c[2], "etiqueta": c[3], "casos": c[4],
                                  "tokens": a_entero(c[7]) if re.fullmatch(NUM, c[7]) else 0, "a_la_primera": c[8]})
            else:
                m = re.match(r"- (\d{4}-\d{2}-\d{2}) · ([^·]+) · ", linea)
                t = re.search(NUM + r" tokens", linea)
                if m and t:
                    notas.append({"fecha": m.group(1), "agente": m.group(2).strip(), "tokens": a_entero(t.group(1)), "fuente": rel})
    return {"filas_tabla": filas, "notas_con_tokens": notas,
            "tokens_total": sum(f["tokens"] for f in filas) + sum(n["tokens"] for n in notas),
            "nota": "tokens de la tabla + primera cifra «N tokens» de cada nota; aproximado"}


# ------------------------------------------------------------------------ main
def generar(api, raiz, dias, max_logs, max_detalle, ahora=None, previo=None, ventana_horas=6, limite=None):
    ahora = ahora or datetime.now(timezone.utc)
    desde = ahora - timedelta(days=dias)
    cache = (previo or {}).get("cache", {})
    c_terr, c_min, c_causas, c_desg = (dict(cache.get(k, {})) for k in
                                       ("territorio_por_run", "minutos_por_run", "causa_por_run", "desglose_por_run"))
    runs = runs_por_ventanas(api, desde, ahora, ventana_horas, {"status": "completed"})
    runs_00 = runs_de_00(runs)
    runs_tub = [r for r in runs if (r.get("path") or "").endswith(WF_TUBERIA) and r.get("event") not in EVENTOS_NO_00
                and r.get("conclusion") != "skipped"]
    terr = resolver_territorios(api, runs_tub, cargar_evidencia(raiz), c_terr, max_logs, limite)
    p00_antigua = calcular_00(runs_00, terr)  # serie anterior (T-65, T-633), sin cambios
    p00 = calcular_exito_primera(runs)  # M-A7-14: definición única de «éxito a la primera»
    con_desglose = {str(r["id"]) for r in runs_tub if terr.get(str(r["id"]))}
    min_run, runs_reloj = minutos_de_runs(api, runs, c_min, max_detalle, c_desg, con_desglose, limite)
    motor = calcular_motor(runs_tub, terr, c_desg)
    por_terr = minutos_por_territorio(runs_00, terr, min_run)
    prs = paginar(api, "pulls", {"state": "closed", "sort": "updated", "direction": "desc"}, None,
                  parar=lambda p: ts(p["updated_at"]) < desde)
    costes = leer_costes(raiz)
    por_wf = minutos_por_workflow(runs, min_run)
    min_total = round(sum(f["minutos"] for f in por_wf), 1)
    cerradas = p00_antigua["con_exito"]  # territorios con éxito de la serie anterior (el coste por territorio no cambia de unidad)
    vivos = {str(r["id"]) for r in runs}
    pendientes = sum(1 for r in runs_tub if str(r["id"]) in con_desglose and str(r["id"]) not in c_desg)
    return {
        "schema": SCHEMA,
        "generado": ahora.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repo": api.repo, "ventana": {"desde": desde.strftime("%Y-%m-%d"), "dias": dias},
        "completo": not agotado(limite) and pendientes == 0,
        "runs_tuberia_sin_desglose": pendientes,
        "ejecuciones_00": p00,
        "ejecuciones_00_serie_antigua": {**p00_antigua, "nota": "serie anterior (T-65, T-633), conservada para comparar; la definición vigente es `ejecuciones_00`"},
        "minutos_actions": {"total": min_total, "runs": len(min_run), "runs_con_reloj_en_vez_de_jobs": runs_reloj,
                            "por_workflow": por_wf, "por_territorio_00": por_terr,
                            "gasto_semanal": gasto_semanal(runs, min_run)},
        "pr": {**calcular_prs(prs, desde), "pruebas": calcular_pruebas(runs)},
        "motor_por_territorio": motor,
        "fallos_ci_pr": fallos_ci(api, runs, c_causas, max_detalle, limite),
        "coste_agentes": costes,
        "coste_por_territorio_cerrado": {
            "territorios_con_exito_00": cerradas,
            "minutos_actions_por_territorio": round(min_total / cerradas, 1) if cerradas else None,
            "tokens_agentes_por_territorio": round(costes["tokens_total"] / cerradas) if cerradas else None},
        "cache": {"territorio_por_run": {k: v for k, v in c_terr.items() if k in vivos},
                  "minutos_por_run": {k: v for k, v in c_min.items() if k in vivos},
                  "causa_por_run": {k: v for k, v in c_causas.items() if k in vivos},
                  "desglose_por_run": {k: v for k, v in c_desg.items() if k in vivos}},
    }


def sin_fecha(d):
    return {k: v for k, v in d.items() if k != "generado"}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", "jfmurciego/diputadodedistrito"))
    ap.add_argument("--dias", type=int, default=42)
    ap.add_argument("--max-logs", type=int, default=40, help="descargas de log de «Planificar» por ejecución")
    ap.add_argument("--max-detalle", type=int, default=1500, help="consultas de jobs por ejecución (minutos y causas de CI)")
    ap.add_argument("--ventana-horas", type=int, default=6, help="tamaño de las ventanas de fechas (tope de 1.000 por consulta)")
    ap.add_argument("--presupuesto-min", type=float, default=PRESUPUESTO_MIN,
                    help="tiempo máximo de consultas; al agotarse se guarda lo hecho y la semana siguiente continúa")
    ap.add_argument("--salida", default=SALIDA)
    ap.add_argument("--espejo", help="copia adicional para el dashboard (p. ej. web/dashboard/metricas_proceso.json)")
    a = ap.parse_args(argv)
    out = ROOT / a.salida
    previo = json.loads(out.read_text(encoding="utf-8")) if out.exists() else None
    datos = generar(Cliente(a.repo), ROOT, a.dias, a.max_logs, a.max_detalle, previo=previo, ventana_horas=a.ventana_horas,
                    limite=time.monotonic() + 60 * a.presupuesto_min)
    if previo and sin_fecha(previo) == sin_fecha(datos):
        datos["generado"] = previo["generado"]
    texto = json.dumps(datos, ensure_ascii=False, indent=1, sort_keys=False) + "\n"
    for destino in filter(None, [a.salida, a.espejo]):
        p = ROOT / destino
        p.parent.mkdir(parents=True, exist_ok=True)
        if not p.exists() or p.read_text(encoding="utf-8") != texto:
            p.write_text(texto, encoding="utf-8")
    p0 = datos["ejecuciones_00"]
    print(f"00: {p0['claves']} claves (territorios, elección), {p0['pct_a_la_primera']} % a la primera, {p0['pct_eventual']} % eventual, "
          f"{p0['pct_por_run']} % por run (objetivo {OBJETIVO_PRIMERA}); "
          f"minutos Actions {datos['minutos_actions']['total']}; PR fusionadas {datos['pr']['fusionadas']}; "
          f"fallos CI en PR {datos['fallos_ci_pr']['total']}; tokens agentes {datos['coste_agentes']['tokens_total']}")
    m = datos["motor_por_territorio"]
    print(f"Motor: {m['territorios']} territorios, mediana {m['pct_motor_mediano']} % de motor; completo={datos['completo']} "
          f"(runs sin desglose {datos['runs_tuberia_sin_desglose']}, sin territorio {m['runs_sin_territorio']})")
    g = datos["minutos_actions"]["gasto_semanal"]
    if g["por_semana"]:
        u = g["por_semana"][-1]
        marca = f" · AVISO {u['aviso']} % del tope" if u["aviso"] else ""
        print(f"Gasto {u['semana']}: {u['minutos']} de {g['tope_minutos']} min ({u['pct_tope']} %){marca}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
