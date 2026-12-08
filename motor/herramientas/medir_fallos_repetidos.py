#!/usr/bin/env python3
"""Medición de fallos repetidos de las ejecuciones (T-491, «A la primera»).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.3
CAMBIOS: 1.0.3 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
NOMBRE DE VERSIÓN: Fallos repetidos por causa, territorio y run
FECHA: 2026-12-07
ESTADO: candidato
MOTIVO: T-491 (D-214, bloque K de la auditoría): medir cuántos runs de la 00 y de P10-P40 fallan, por qué y cuántas
  veces se repite la misma causa en un territorio, para decidir dónde poner la comprobación previa.
CAMBIOS 1.0.2: revisor de #1191: el territorio de un run de campaña es el tercer campo de su run-name («P00 Campaña · campaña ·
  {territorios} · {elección} · {modo}»; varios, separados por comas, se reparten) y no cuentan «Solo comprobar» ni «prueba de humo».
CAMBIOS 1.0.1: T-633 (D-243): la 00 son solo las ejecuciones de p00-campana.yml; fuera la 00 borrada.
ANTERIOR: archivo/legacy/herramientas/medir_fallos_repetidos_v1.0.1_20261202.py (1.0.1 = T-633; antes, 1.0.0 en archivo/legacy/herramientas/medir_fallos_repetidos_v1.0.0_20261202.py)
QUÉ HACE: con la API REST de Actions (`gh api`, con reintentos y caché en disco; GraphQL no funciona) baja los runs
  terminales desde una fecha, y de cada run fallido el job y el paso que fallan y su anotación de error. Identifica
  el territorio de cada run por la evidencia `motor/territorios/*/evidencia/ejecuciones_completas/<run>.json` o por la línea
  `TERRITORY:` del job «Planificar» (nunca por el orden de los runs). Clasifica cada fallo con el catálogo de causas
  (`CAUSAS`: job, paso y mensaje; lo no reconocido queda en `sin_clasificar`) y escribe un informe en Markdown con:
  % de territorios a la primera, minutos en runs fallidos, causas por frecuencia (con run de ejemplo) y territorios
  con la misma causa repetida.
NO HACE: lanzar, publicar ni escribir nada fuera de --salida y --cache. No usa modelos.
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)

ROOT = Path(__file__).resolve().parents[2]
REPO = "jfmurciego/DiputadodeDistrito"
# La 00 (con su nombre actual y el anterior) y las fases P10-P40; P20 y P30 también salen de la 00 encadenada.
WORKFLOWS_00 = ("p00-campana.yml",)
WORKFLOWS_FASES = ("p10-fuentes.yml", "p20-distritos.yml", "p30-resultados-electorales.yml", "p40-publicacion.yml")
WORKFLOWS_GESTOR = ("gestor-campanas.yml",)
TERMINALES = ("success", "failure")
RUN_NAME_CAMPANA = re.compile(r"^P00 Campaña · campaña · (.+?) · (.+) · (Solo comprobar|Comprobar y lanzar)$")
LINEA_TERRITORIO = re.compile(r"TERRITORY:\s*(\S+)")
REINTENTOS = 5

# Catálogo (causa_id → regla). Cada regla busca en «job | paso | mensaje»; gana la primera que coincide.
# Los ids de causa coinciden con `.claude/agent-memory/forense/MEMORY.md` cuando existen allí; el resto son
# familias de la medición (prefijo `fam_`) que aún no tienen causa raíz cerrada.
CAUSAS = [
    ("certificacion_territorial_bloqueada", re.compile(r"Certificaci[oó]n territorial bloqueada", re.I)),
    ("manifiesto_durable_no_conservado", re.compile(r"No se pudo conservar el manifiesto durable", re.I)),
    ("producto_territorial_no_registrado", re.compile(r"No se pudo registrar el producto territorial", re.I)),
    ("persistencia_pending_no_registrada", re.compile(r"no qued[oó] persistido su estado PENDING", re.I)),
    ("par_activacion_fallida", re.compile(r"La activaci[oó]n del par termin", re.I)),
    ("clasificacion_03_tecnica", re.compile(r"03 fall[oó] t[eé]cnicamente", re.I)),
    ("poblacion_bajo_limite", re.compile(r"distritos bajo l[ií]mite poblacional", re.I)),
    ("zip_secciones_no_coinciden", re.compile(r"secciones del ZIP sin distrito", re.I)),
    ("artefacto_no_disponible", re.compile(r"Artefacto requerido no disponible", re.I)),
    ("espejo_es_html", re.compile(r"ESPEJO_ES_HTML", re.I)),
    ("producto_territorial_ausente", re.compile(r"No existe un producto territorial certificado", re.I)),
    ("informe_sha256_distinto", re.compile(r"INFORME_SHA256_DISTINTO", re.I)),
    ("id_fuera_de_rango", re.compile(r"ID_FUERA_DE_RANGO", re.I)),
    ("pages_despliegue", re.compile(r"deploy-pages|github-pages", re.I)),
    ("par_incompatible", re.compile(r"TERRITORIAL_READY_PAIR_INCOMPATIBLE", re.I)),
    ("replan_receipt_antiguo", re.compile(r"TERRITORIAL_REPLAN_BLOCK", re.I)),
    ("m08_no_descargado_linaje", re.compile(r"DURABLE_LINEAGE_INCOMPATIBLE", re.I)),
    ("infoelectoral_bloquea_runners", re.compile(r"curl: \(22\)|curl 22", re.I)),
    ("cabecera_authorization_duplicada", re.compile(r"Duplicate header", re.I)),
    ("ruleset_rechaza_robot", re.compile(r"GH013", re.I)),
    ("marcas_conflicto_registro", re.compile(r"<<<<<<<|marcas de conflicto", re.I)),
    ("fam_puerta_certificacion_02", re.compile(r"02 Generar.*Aplicar puerta de certificaci", re.I)),
    ("fam_registro_manifiesto", re.compile(r"Registrar manifiesto de ejecuci|Conservar manifiesto durable", re.I)),
    # Log de 12 runs: «No se pudo persistir el estado operativo compartido tras N regeneraciones» (push rechazado a main).
    ("estado_operativo_push_rechazado", re.compile(r"Actualizar estado operativo|Regenerar README y dashboard", re.I)),
    ("fam_planificar", re.compile(r"Planificar ejecuci.*Resolver fases", re.I)),
    ("fam_persistencia_registro", re.compile(r"Exigir registro cuando la persistencia|Registrar (?:fuentes|preparaci)", re.I)),
    ("fam_encadenado", re.compile(r"Encadenar par de fuentes|Clasificar resultado de la rama", re.I)),
    ("fam_puerta_habilitacion", re.compile(r"Acreditar habilitaci|Aplicar puerta de preparaci", re.I)),
    ("fam_puerta_validacion", re.compile(r"Puerta de validaci", re.I)),
    ("fam_04_electoral", re.compile(r"04 Incorporar resultados|Generar producto electoral|Archivo en origen", re.I)),
    ("fam_gestor_e2e", re.compile(r"E2E sint|Gestor.*(?:Plan|Lanzar)", re.I)),
]


def gh_api(ruta: str, texto: bool = False):
    """GET con reintentos; None si el recurso no existe tras los reintentos."""
    ultimo = ""
    for i in range(REINTENTOS):
        p = subprocess.run(["gh", "api", ruta], capture_output=True, text=True)
        if p.returncode == 0:
            return p.stdout if texto else json.loads(p.stdout)
        ultimo = p.stderr
        if "404" in ultimo or "410" in ultimo:
            return None
        time.sleep(2 * (i + 1))
    print(f"aviso: {ruta}: {ultimo.strip()[:120]}", file=sys.stderr)
    return None


def es_intento_campana(titulo: str | None) -> bool:
    """Un run de P00 Campaña es un intento si lanza («Comprobar y lanzar»); «Solo comprobar» y la prueba de humo no."""
    titulo = titulo or ""
    return not (titulo.endswith(" · Solo comprobar") or "prueba de humo" in titulo)


def territorios_de_titulo(titulo: str | None) -> str | None:
    m = RUN_NAME_CAMPANA.match(titulo or "")
    return ", ".join(sorted(x.strip() for x in m.group(1).split(",") if x.strip())) if m else None


def bajar_runs(workflow: str, desde: str) -> list[dict]:
    runs: list[dict] = []
    for pagina in range(1, 11):
        d = gh_api(f"repos/{REPO}/actions/workflows/{workflow}/runs?per_page=100&page={pagina}"
                   f"&created=>={desde}&exclude_pull_requests=true")
        lote = (d or {}).get("workflow_runs", [])
        for r in lote:
            if r.get("conclusion") in TERMINALES and (workflow != "p00-campana.yml" or es_intento_campana(r.get("display_title"))):
                runs.append({"id": r["id"], "workflow": workflow, "titulo": r.get("display_title"),
                             "concl": r["conclusion"], "creado": r["created_at"], "inicio": r["run_started_at"],
                             "fin": r["updated_at"], "sha": r.get("head_sha"), "actor": (r.get("actor") or {}).get("login")})
        if len(lote) < 100:
            break
    return runs


def minutos(run: dict) -> float:
    f = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00"))
    return (f(run["fin"]) - f(run["inicio"])).total_seconds() / 60


def evidencia_territorios(raiz: Path = ROOT) -> dict[str, str]:
    """run id → territorio, de las evidencias que la propia 00 conserva."""
    salida = {}
    for f in glob.glob(str(raiz_motor(raiz) / "territorios" / "*" / "evidencia" / "ejecuciones_completas" / "*.json")):
        salida[os.path.basename(f)[:-5]] = f.replace("\\", "/").split("/territorios/")[1].split("/")[0]
    return salida


def detalle_fallo(run_id: int, cache: dict) -> list[dict]:
    """Jobs fallidos del run con su paso fallido y el mensaje de la anotación (caché por run)."""
    clave = str(run_id)
    if clave in cache.get("fallos", {}):
        return cache["fallos"][clave]
    d = gh_api(f"repos/{REPO}/actions/runs/{run_id}/jobs?per_page=100&filter=latest")
    if d is None:
        return []
    salida = []
    for j in d["jobs"]:
        pasos = [s["name"] for s in j["steps"] if s["conclusion"] == "failure"]
        if j["conclusion"] != "failure":
            continue
        ann = gh_api(f"repos/{REPO}/check-runs/{j['id']}/annotations") or []
        mensajes = [a.get("message", "") for a in ann if a.get("annotation_level") == "failure"]
        salida.append({"job_id": j["id"], "job": j["name"], "pasos": pasos, "mensajes": mensajes,
                       "fin": j.get("completed_at") or ""})
    cache.setdefault("fallos", {})[clave] = salida
    return salida


def territorio_de_run(run: dict, jobs_planificar: dict, evidencia: dict, cache: dict) -> str | None:
    clave = str(run["id"])
    if clave in evidencia:
        return evidencia[clave]
    if clave in cache.setdefault("territorio", {}):
        return cache["territorio"][clave]
    t = territorios_de_titulo(run.get("titulo"))
    if t is None and run["workflow"] in WORKFLOWS_00:
        d = gh_api(f"repos/{REPO}/actions/runs/{run['id']}/jobs?per_page=100&filter=latest") or {"jobs": []}
        pl = [j for j in d["jobs"] if j["name"].startswith("Planificar")]
        if pl:
            log = gh_api(f"repos/{REPO}/actions/jobs/{pl[0]['id']}/logs", texto=True) or ""
            m = LINEA_TERRITORIO.search(log)
            t = m.group(1) if m else None
    cache["territorio"][clave] = t
    return t


def clasificar(job: str, pasos: list[str], mensajes: list[str]) -> str:
    """causa_id de un job fallido; `sin_clasificar` si ninguna regla del catálogo coincide."""
    texto = " | ".join([job, *pasos, *mensajes])
    for causa, patron in CAUSAS:
        if patron.search(texto):
            return causa
    return "sin_clasificar"


def primaria(r: dict) -> str:
    """Causa primaria de un run fallido: la del primer job que falla; el resto son derivados del mismo run."""
    return r["causas"][0] if r["causas"] else "sin_clasificar"


def resumir(runs: list[dict]) -> dict:
    """Resumen puro: runs con `territorio` y `causas` (causa_id por job fallido, el primero en fallar delante)."""
    por_territorio = collections.defaultdict(list)
    for r in sorted(runs, key=lambda r: r["creado"]):
        if r["workflow"] in WORKFLOWS_00 and r.get("territorio"):
            for t in r["territorio"].split(", "):
                por_territorio[t].append(r)
    con_exito = a_la_primera = 0
    repetidos = []
    for t, lista in por_territorio.items():
        sec = [r["concl"] for r in lista]
        if "success" in sec:
            con_exito += 1
            a_la_primera += sec[0] == "success"
        fallos = [r for r in lista if r["concl"] == "failure"]
        for c, n in collections.Counter(primaria(r) for r in fallos).items():
            if n >= 2:
                mismas = [r for r in fallos if primaria(r) == c]
                # Relanzado con el mismo HEAD tras fallar por la misma causa (cota inferior: otro commit no
                # relacionado ya cuenta como cambio).
                igual = sum(1 for x, y in zip(mismas, mismas[1:]) if x.get("sha") and x.get("sha") == y.get("sha"))
                repetidos.append({"territorio": t, "causa": c, "veces": n, "mismo_head": igual})
    total = sum(minutos(r) for r in runs)
    fallidos = sum(minutos(r) for r in runs if r["concl"] == "failure")
    causas = collections.defaultdict(lambda: {"runs": 0, "minutos": 0.0, "territorios": set(), "ejemplo": None,
                                              "derivados": 0, "ultimo": ""})
    for r in runs:
        if r["concl"] != "failure":
            continue
        e = causas[primaria(r)]
        e["runs"] += 1
        e["minutos"] += minutos(r)
        e["derivados"] += max(len(r["causas"]) - 1, 0)
        if r.get("territorio"):
            e["territorios"].add(r["territorio"])
        e["ejemplo"] = e["ejemplo"] or r["id"]
        e["ultimo"] = max(e["ultimo"], r["creado"][:10])
    return {
        "runs": len(runs), "fallidos": sum(r["concl"] == "failure" for r in runs),
        "minutos_totales": round(total), "minutos_fallidos": round(fallidos),
        "pct_minutos_fallidos": round(100 * fallidos / total, 1) if total else 0.0,
        "territorios_00": len(por_territorio), "con_exito": con_exito, "a_la_primera": a_la_primera,
        "pct_a_la_primera": round(100 * a_la_primera / con_exito, 1) if con_exito else 0.0,
        "runs_00_sin_territorio": sum(1 for r in runs if r["workflow"] in WORKFLOWS_00 and not r.get("territorio")),
        "causas": sorted(({"causa": c, "runs": e["runs"], "minutos": round(e["minutos"]),
                           "territorios": len(e["territorios"]), "derivados": e["derivados"], "ultimo": e["ultimo"],
                           "ejemplo": e["ejemplo"]}
                          for c, e in causas.items()), key=lambda x: -x["minutos"]),
        "repetidos": sorted(repetidos, key=lambda x: (-x["veces"], x["territorio"])),
    }


def informe(res: dict, desde: str) -> str:
    L = [f"# Fallos repetidos de las ejecuciones desde {desde} (T-491)", "",
         f"- Runs terminales: {res['runs']}; fallidos: {res['fallidos']}.",
         f"- Minutos en runs fallidos: {res['minutos_fallidos']} de {res['minutos_totales']} "
         f"({res['pct_minutos_fallidos']} %). Meta: menos del 10 %.",
         f"- Territorios con 00 identificada: {res['territorios_00']}; con éxito: {res['con_exito']}; "
         f"a la primera: {res['a_la_primera']} ({res['pct_a_la_primera']} %). Meta: 90 %.",
         f"- Runs de la 00 sin territorio identificado: {res['runs_00_sin_territorio']}.", "",
         "## Causa primaria por minutos", "",
         "Un run cuenta una sola vez, por el primer job que falla; «Derivados» son los jobs que caen después en el "
         "mismo run.", "",
         "| Causa | Runs | Minutos | Territorios | Derivados | Último | Run de ejemplo |", "|---|---|---|---|---|---|---|"]
    L += [f"| `{c['causa']}` | {c['runs']} | {c['minutos']} | {c['territorios']} | {c['derivados']} | {c['ultimo']} | {c['ejemplo']} |"
          for c in res["causas"]]
    L += ["", "## Misma causa primaria repetida en un territorio", "",
          "«Mismo HEAD»: relanzados sin que `main` cambiase entre un fallo y el siguiente.", "",
          "| Territorio | Causa | Veces | Mismo HEAD |", "|---|---|---|---|"]
    L += [f"| {r['territorio']} | `{r['causa']}` | {r['veces']} | {r['mismo_head']} |" for r in res["repetidos"]]
    return "\n".join(L) + "\n"


def medir(desde: str, cache: dict) -> list[dict]:
    evidencia = evidencia_territorios()
    runs = []
    for w in WORKFLOWS_00 + WORKFLOWS_FASES + WORKFLOWS_GESTOR:
        runs += bajar_runs(w, desde)
    for r in runs:
        r["territorio"] = territorio_de_run(r, {}, evidencia, cache)
        r["causas"] = []
        if r["concl"] == "failure":
            # En orden de fin: la primera es la causa primaria; el resto, fallos derivados del mismo run.
            jobs = sorted(detalle_fallo(r["id"], cache), key=lambda j: j.get("fin", ""))
            r["causas"] = [clasificar(j["job"], j["pasos"], j["mensajes"]) for j in jobs]
    return runs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--desde", default="2026-11-01", help="fecha ISO de creación mínima de los runs")
    ap.add_argument("--cache", default=str(Path(os.environ.get("TMPDIR", "/tmp")) / "ddd_fallos_cache.json"))
    ap.add_argument("--salida", default="-", help="fichero Markdown (- = pantalla)")
    a = ap.parse_args(argv)
    cache = json.load(open(a.cache)) if os.path.exists(a.cache) else {}
    try:
        runs = medir(a.desde, cache)
    finally:
        json.dump(cache, open(a.cache, "w"))
    texto = informe(resumir(runs), a.desde)
    if a.salida == "-":
        print(texto)
    else:
        Path(a.salida).write_text(texto, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
