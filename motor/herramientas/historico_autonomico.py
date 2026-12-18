#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Histórico AUTONÓMICO en el Gestor 2.0: plan y paso A (M07/M08) por comunidad y elección, con puerta (T-133).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.2.1 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS: 1.2.1 (M-A5-04): la puerta acepta también PASS_WITH_UNDECLARED_LOSS de M07 (mismo criterio que PASS_WITH_DECLARED_EXCEPTIONS; solo cambia la etiqueta de M07).
CAMBIOS: 1.2.0 (T-773): los seccionados INE del paso A (`seccionado_<año>.zip`) se bajan con `historico_campana._bajar_seccionado`: R2 (clave y sha256 de fuentes_r2.json) ANTES que www.ine.es, cuyo TLS desde runners y nube no trae el intermedio FNMT (nunca se desactiva la verificación); el sitio solo vale con el sha256 del MANIFEST del paso B; sin copia válida, ESPEJO_SIN_COPIA_VALIDA con URL y clave. Blob de GitHub y Observatorio, idénticos.
CAMBIOS: 1.1.0 (T-771): los ficheros `sekzioa/<cca>-<AAAAMM>/<cpro>.json` del Observatorio se toman de la copia fijada en R2 (`fuentes/nazioenbehatokia/data/autonomikoak/<ruta>`)
  ANTES que del sitio vivo (`_bajar_obs`): un objeto de R2 con otro sha256 que el MANIFEST falla cerrado (OBSERVATORIO_R2_HUELLA_DISTINTA) sin probar el sitio; sin objeto
  o sin credenciales sigue el sitio, que solo vale con el sha256 del MANIFEST (OBSERVATORIO_SIN_COPIA_VALIDA si no cuadra). Control de provincia (`comprobar_provincia_obs`, variante de la de T-769: exige el prefijo INE solo a los ids de
  sección de 10 cifras y declara la lista fija de pseudo-secciones admitidas, `PSEUDO_SECCIONES`; medido sobre los 186 sekzioa de los MANIFEST, 186/186 con prefijo = cpro y sin claves que no sean de 10 cifras) antes de usar el fichero. Ningún sha ni workflow cambia. Hoy solo 16 de las 240 rutas están en R2.
CAMBIOS: 1.0.3 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
CAMBIOS: 1.0.1 (T-134): el plan (`elecciones`, `requisitos`, `plan`) solo usa la biblioteca estándar: el job «Legislatura
  vigente» del Gestor solo instala PyYAML y fallaba con `No module named 'shapely'` (run 42705439861) al importar este
  módulo. `reagregacion_autonomicas` (shapely, geopandas) se importa de forma perezosa solo en `ejecutar`.
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: orden del propietario (09-11): el Gestor lanza TODO el histórico, también las autonómicas desde 2011, cada
  comunidad con sus propias fechas (motor/configuracion/calendario_autonomicas.csv, sin calendario común). Reproduce para
  las comunidades el paso A de las generales (historico_campana.py + historico_m07m08.py).
CAMBIOS 1.0.2 (T-220): ids de territorio nuevos de la tabla maestra (aut01…nac52, D-61); el id viejo se lee vía ddd_core.territorio_ids.
ANTERIOR: archivo/legacy/herramientas/historico_autonomico_v1.2.0_20261218.py
ANTERIOR (1.2.0): archivo/legacy/herramientas/historico_autonomico_v1.1.0_20261208.py
  historico_m07m08.py sin modificarlas)
QUÉ HACE: `plan(comunidades, explicito)` devuelve, por comunidad, las elecciones del calendario (en alcance, no vigentes,
  con dato por sección en el Observatorio) y lo que falta (M06 publicado en motor/orchestracion/publicaciones_visor.json con
  la misma huella que la composición, composición en motor/datos/composicion/, paso B versionado en
  datos/resultados/historico/autonomicas/); lo pedido y no soportado falla con NoDisponible, con «todas» se omite.
  `ejecutar` (una comunidad, en el runner) reconstruye seccionado 2025 y padrón, baja el M06 del blob (sha256 de la
  composición), los ficheros del Observatorio y los seccionados INE (sha256 del MANIFEST del paso B), reagrega a la
  sección vigente, escribe el paquete M07 de cada elección, ejecuta M07 y M08 tal cual y compara con el paso B.
  Puerta: código 0 solo si el cuadre del paso B es exacto (`ok`), M07 da PASS y el ganador coincide con B en cada
  distrito.
NO HACE: publicar, ni escribir en datos/resultados/historico/ del repositorio (el resultado va al artefacto del run).
Uso: python motor/herramientas/historico_autonomico.py ejecutar --comunidad aut12 --salida DIR [--trabajo DIR]
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
from pathlib import Path
import sys as _sys_t220  # noqa: E402
from pathlib import Path as _Path_t220  # noqa: E402
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)
if str(_Path_t220(__file__).resolve().parents[1]) not in _sys_t220.path:
    _sys_t220.path.insert(0, str(_Path_t220(__file__).resolve().parents[1]))
from ddd_core.territorio_ids import mismo_territorio, fichero_por_id, en_mapa  # noqa: E402  (T-220: id viejo o nuevo)

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
sys.path.insert(0, str(ROOT / "motor"))

CALENDARIO = "configuracion/calendario_autonomicas.csv"
INDICE = "datos/fuentes/observatorio_autonomicas/index.json"

PUBLICACIONES = "orchestracion/publicaciones_visor.json"
COMPOSICION_MANIFEST = "datos/composicion/MANIFEST.json"
B = "datos/resultados/historico/autonomicas"
DESDE = "2011"
PASS = {"PASS", "PASS_WITH_DECLARED_EXCEPTIONS", "PASS_WITH_UNDECLARED_LOSS"}


class NoDisponible(ValueError):
    """Histórico autonómico pedido que todavía no se puede lanzar."""


def _json(root: Path, rel: str) -> dict:
    return json.loads((root / rel).read_text(encoding="utf-8"))


def leer_calendario(raiz: Path = ROOT) -> dict[str, list[dict]]:
    """{comunidad: [filas en alcance]} (como `reagregacion_autonomicas.leer_calendario`, sin sus dependencias)."""
    out: dict[str, list[dict]] = {}
    with open(raiz_motor(raiz) / CALENDARIO, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["en_alcance"] == "si":
                out.setdefault(r["comunidad"], []).append(r)
    return out


def _ra():
    """Módulo del paso B (shapely, geopandas): solo en el runner del histórico."""
    import reagregacion_autonomicas as ra
    return ra


def elecciones(comunidad: str, root: Path = ROOT) -> list[dict]:
    """Elecciones históricas de una comunidad: del calendario, en alcance, no vigentes, desde 2011 y con dato por sección."""
    filas = leer_calendario(root).get(comunidad, [])
    indice = _json(root, INDICE)["sekzioak"]
    return [{"eleccion": f["mes"].replace("-", ""), "fecha": f["fecha"] or f["mes"],
             "cod_ine": f["cod_ine"]} for f in filas
            if f["vigente"] != "si" and f["mes"] >= DESDE and f"{f['cod_ine']}-{f['mes'].replace('-', '')}" in indice]


def requisitos(comunidad: str, root: Path = ROOT) -> list[str]:
    """Lo que falta para el paso A de una comunidad (vacío si se puede ejecutar)."""
    falta = []
    comp = en_mapa(_json(raiz_motor(root), COMPOSICION_MANIFEST)["territorios"], comunidad)
    if comp is None or not fichero_por_id(raiz_motor(root) / "datos/composicion", "{}.csv", comunidad).is_file():
        falta.append("sin composición (motor/datos/composicion/)")
    elif not any(p.get("kind") == "canonical_m06" and mismo_territorio(str(p.get("territory_id") or ""), str(comunidad))
                 and p.get("blob_sha") == comp["blob_sha"] and p.get("sha256") == comp["sha256_m06"]
                 for p in _json(raiz_motor(root), PUBLICACIONES)["products"]):
        falta.append("sin M06 publicado con la huella de la composición")
    cal = leer_calendario(root)
    if comunidad not in cal:
        falta.append("sin calendario (motor/configuracion/calendario_autonomicas.csv)")
    els = elecciones(comunidad, root) if comunidad in cal else []
    if comunidad in cal and not els:
        falta.append("ninguna elección histórica con dato por sección")
    sin_b = [e["eleccion"] for e in els if not fichero_por_id(root / B, "{0}/" + e["eleccion"] + "/{0}.csv", comunidad).is_file()]
    if sin_b:
        falta.append("sin paso B versionado para " + ", ".join(sin_b))
    return falta


def plan(comunidades: list[str], explicito: bool, root: Path = ROOT) -> dict:
    """comunidades = territory_id de la legislatura vigente (autonómica). Matriz del paso A, una fila por comunidad
    con sus propias elecciones."""
    ok, omitidos = [], {}
    for c in comunidades:
        falta = requisitos(c, root)
        if falta:
            omitidos[c] = "; ".join(falta)
        else:
            ok.append({"comunidad": c, "elecciones": [e["eleccion"] for e in elecciones(c, root)]})
    if omitidos and explicito:
        raise NoDisponible("Histórico autonómico no disponible para: " + " · ".join(f"{t}: {m}" for t, m in omitidos.items()))
    if not ok:
        raise NoDisponible("Ninguna comunidad de la selección tiene lo necesario para el histórico autonómico.")
    return {"clave": "autonomicas", "eleccion": "autonómicas desde 2011", "prueba": ok[0], "include": ok,
            "omitidos": omitidos}


def plan_markdown(p: dict) -> str:
    lines = ["Histórico autonómico desde 2011, paso A por comunidad y con su propio calendario: reagregación a la sección "
             "vigente → M07/M08 sobre el M06 publicado. Puerta: cuadre del paso B exacto, M07 PASS y mismo ganador que B. "
             "Resultado en el artefacto del run; no publica.",
             f"Lote de prueba: {p['prueba']['comunidad']}.", "", "| Comunidad | Elecciones |", "|---|---|"]
    lines += [f"| {r['comunidad']} | {', '.join(r['elecciones'])} |" for r in p["include"]]
    if p["omitidos"]:
        lines += ["", "Omitidos (no soportados todavía):", ""]
        lines += [f"- {t}: {m}" for t, m in p["omitidos"].items()]
    return "\n".join(lines) + "\n"


# --- ejecución en el runner ---------------------------------------------------------------------------------------
def escribir_paquete(carpeta: Path, comunidad: str, ele: str, fecha: str, secciones: dict, fuente: dict) -> dict:
    """Paquete M07 de una autonómica: como `reagregacion_historico.escribir_paquete`, con contrato autonómico."""
    from ddd_core.electoral_contract import party_key
    import equivalencia_seccionados as eqs
    ra = _ra()
    carpeta.mkdir(parents=True, exist_ok=True)
    sv, sp, dic, con = (carpeta / n for n in ("secciones.csv", "participacion.csv", "partidos.json", "contrato.json"))
    with open(sv, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["section_id", "party", "votes"])
        for v in sorted(secciones):
            for p, n in sorted(secciones[v]["votos"].items()):
                w.writerow([v, p, n])
    with open(sp, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["section_id", *ra.rh.CAMPOS])
        for v in sorted(secciones):
            w.writerow([v, *(secciones[v][c] for c in ra.rh.CAMPOS)])
    siglas = sorted({p for r in secciones.values() for p in r["votos"]})
    vistos: dict = {}
    for p in siglas:
        k = party_key(p)
        if k in vistos:
            raise SystemExit(f"SIGLAS_AMBIGUAS {comunidad} {ele} {vistos[k]!r} {p!r}")
        vistos[k] = p
    dic.write_text(json.dumps({"schema_family": "ddd-party-dictionary", "schema_version": "1.0.0",
                               "unknown_party_policy": "reject",
                               "parties": [{"canonical_id": p, "display_name": p} for p in siglas]},
                              ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    contrato = {
        "schema_family": "ddd-election", "schema_version": "1.0.0",
        "election_id": f"{comunidad}_{ele}", "territory_id": comunidad,
        "title": f"Elecciones autonómicas {ele[:4]} ({comunidad}) — histórico reagregado (T-133)",
        "election_date": fecha if len(fecha) == 10 else f"{fecha}-01", "input_mode": "verifiable_file",
        "boundary_independence": True,
        "sources": [{"publisher": "Diputado de Distrito (T-133) sobre el Observatorio Electoral de las Naciones",
                     "source_url": "https://nazioenbehatokia.eus/", "retrieved_at": fecha if len(fecha) == 10 else f"{fecha}-01",
                     "path": str(sv), "sha256": eqs.sha256(sv),
                     "adapter": {"kind": "long_csv", "separator": ",", "section_field": "section_id",
                                 "party_field": "party", "votes_field": "votes"}}],
        "party_dictionary": {"path": str(dic), "sha256": eqs.sha256(dic)},
        "source_verification": {"secondary_source": fuente,
                                "note": "el Observatorio suma secciones y excluye el voto CERA: el hueco frente al total es de la fuente"},
        "reconciliation": {"kind": "accepted_source_ddd_loss_budget"},
    }
    con.write_text(json.dumps(contrato, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {n.name: eqs.sha256(n) for n in (sv, sp, dic, con)}


def _bajar_seccionado_ine(año, destino: Path, esperado: str | None, cp=None, indice: Path | None = None) -> Path:
    """T-773: seccionado INE del paso A: R2 primero (clave y sha de fuentes_r2.json), el sitio solo con el sha256 del MANIFEST."""
    import historico_campana as hc
    if esperado is None:
        raise SystemExit(f"SIN_HUELLA seccionado_{año}.zip")
    return hc._bajar_seccionado(str(año), destino, esperado, cp, indice)


def _bajar_verificado(url: str, destino: Path, esperado: str | None, headers: dict | None = None) -> Path:
    import historico_campana as hc
    if esperado is None:
        raise SystemExit(f"SIN_HUELLA {url}")
    return hc._bajar(url, destino, esperado, headers)


PSEUDO_SECCIONES = ("cera",)  # voto CERA que el Observatorio de La Rioja mete como pseudo-sección (T-131). Cualquier otra clave que no sea un id de 10 cifras falla cerrado.
# Para admitir otra pseudo-sección (p. ej. «exterior»): verificar antes el fichero real del Observatorio, añadirla aquí y dejarlo en el registro.


def comprobar_provincia_obs(datos, ruta: str):
    """T-771: `sekzioa/<cca>-<AAAAMM>/<cpro>.json` debe traer secciones de ESA provincia. El prefijo INE (dos primeras cifras) se exige solo a los ids
    de sección reales (10 cifras); las pseudo-secciones de `PSEUDO_SECCIONES` se ignoran; una clave desconocida, un fichero sin ninguna sección real o con
    secciones de otra provincia falla cerrado. `datos`: bytes del fichero o su ruta. Devuelve `datos`."""
    import hashlib
    import re
    crudo = datos if isinstance(datos, (bytes, bytearray)) else Path(datos).read_bytes()
    cpro = Path(ruta).stem
    try:
        claves = list(json.loads(crudo.decode("utf-8"))["r"])
    except (ValueError, KeyError, TypeError, OSError) as exc:
        raise SystemExit(f"FICHERO_ESPEJO_ILEGIBLE {ruta}: no es un fichero del Observatorio ({exc.__class__.__name__}: {exc}) [bytes={len(crudo)} primeros80={bytes(crudo[:80])!r}]")
    reales = [k for k in claves if re.fullmatch(r"\d{10}", k)]
    raras = sorted(k for k in claves if k not in reales and k not in PSEUDO_SECCIONES)
    if raras:
        raise SystemExit(f"FICHERO_CON_CLAVES_DESCONOCIDAS {ruta}: claves que no son sección de 10 cifras ni pseudo-sección declarada {list(PSEUDO_SECCIONES)}: {raras[:5]}")
    prefijos = sorted({k[:2] for k in reales})
    if not reales or prefijos != [cpro]:
        raise SystemExit(f"FICHERO_DE_OTRA_PROVINCIA {ruta}: provincia pedida {cpro}; prefijos de sección encontrados {prefijos[:5] or '(ninguno)'}"
                         f"{' …' if len(prefijos) > 5 else ''} en {len(reales)} secciones reales (sha256 {hashlib.sha256(crudo).hexdigest()}); no se usa")
    return datos


BASE_OBS = "https://nazioenbehatokia.eus/data/autonomikoak/"  # el mismo que reagregacion_autonomicas.BASE (que exige shapely)


def _bajar_r2_obs(ruta: str, destino: Path) -> int:
    """0 si bajó de la copia fijada de R2; 4 si el objeto no existe; 3 si no se puede saber (credenciales, 403, red)."""
    try:
        import reagregar_votos_aut as rva
        return rva._bajar_obs_r2(ruta, destino)
    except ImportError:
        return 3


def _bajar_obs(ruta: str, destino: Path, esperado: str | None, r2=_bajar_r2_obs) -> Path:
    """T-771: fichero del Observatorio autonómico. R2 (copia fijada) antes que el sitio vivo; sha256 siempre el del MANIFEST; control de provincia."""
    import hashlib
    import historico_campana as hc
    if esperado is None:
        raise SystemExit(f"SIN_HUELLA {ruta}")
    huella = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()  # noqa: E731
    if destino.exists() and huella(destino) == esperado:
        return comprobar_provincia_obs(destino, ruta)
    rc = r2(ruta, destino)
    if rc == 0:
        obtenido = huella(destino) if destino.is_file() else "(sin fichero)"
        if obtenido != esperado:
            destino.unlink(missing_ok=True)
            raise SystemExit(f"OBSERVATORIO_R2_HUELLA_DISTINTA {ruta} (R2 fuentes/nazioenbehatokia/data/autonomikoak/{ruta}): sha256 esperado "
                             f"{esperado}, obtenido {obtenido}; no se sustituye por el sitio vivo")
        return comprobar_provincia_obs(destino, ruta)
    destino.unlink(missing_ok=True)
    try:
        return comprobar_provincia_obs(hc._bajar(BASE_OBS + ruta, destino, esperado), ruta)
    except SystemExit as exc:
        if str(exc).startswith("FICHERO_"):
            raise
        raise SystemExit(f"OBSERVATORIO_SIN_COPIA_VALIDA {ruta}: R2 {'sin objeto' if rc == 4 else 'no disponible'} (rc {rc}) y el sitio vivo no "
                         f"cuadra con el sha256 esperado {esperado} ({exc})")


def _m06(comunidad: str, destino: Path) -> Path:
    import os
    comp = _json(raiz_motor(ROOT), COMPOSICION_MANIFEST)["territorios"][comunidad]
    repo = os.environ.get("GITHUB_REPOSITORY", "jfmurciego/diputadodedistrito")
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    h = {"Accept": "application/vnd.github.raw"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    return _bajar_verificado(f"https://api.github.com/repos/{repo}/git/blobs/{comp['blob_sha']}", destino,
                             comp["sha256_m06"], h)


def ejecutar(comunidad: str, trabajo: Path, salida: Path, solo: list[str] | None = None) -> int:
    import subprocess
    import equivalencia_seccionados as eqs
    ra = _ra()
    import fuente_nazioenbehatokia as fnb
    import historico_m07m08 as hm
    falta = requisitos(comunidad)
    if falta:
        raise SystemExit(f"NO_SOPORTADO {comunidad}: {'; '.join(falta)}")
    subprocess.run(["bash", str(ROOT / "motor/inputs/partes/reconstruir_fuentes.sh")], check=True)
    seccionado, padron = ROOT / "motor/inputs/seccionado_2025.zip", ROOT / "motor/inputs/65034.csv.zip"
    els = [e for e in elecciones(comunidad) if not solo or e["eleccion"] in solo]
    manifiestos = {e["eleccion"]: _json(ROOT, f"{B}/{comunidad}/{e['eleccion']}/MANIFEST.json") for e in els}
    m06 = _m06(comunidad, trabajo / f"{comunidad}_m06.zip")
    comp = ra.leer_composicion(comunidad)
    provincias = sorted({s[:2] for s in comp})
    vig_all, pob = eqs.leer_seccionado(seccionado), eqs.leer_padron(padron)
    años = sorted({manifiestos[e["eleccion"]]["seccionado_historico"] for e in els})
    todos = {}
    for y in años:  # huellas de los seccionados históricos: las del MANIFEST del paso B (fuente independiente)
        esperado = next(m["fuentes"]["historicos"].get(str(y)) for m in manifiestos.values()
                        if str(y) in m["fuentes"]["historicos"])
        z = _bajar_seccionado_ine(y, trabajo / "historicos" / f"seccionado_{y}.zip", esperado)
        todos[y] = eqs.leer_seccionado(z)
    composicion_m07 = hm.leer_composicion(fichero_por_id(ROOT / "motor/datos/composicion", "{}.csv", comunidad))
    secc, asign, _ = hm.secciones_m06(composicion_m07, seccionado, trabajo / "secciones_m06.geojson.zip", m06, pob)
    paquete = trabajo / "paquete"
    informe, ok = {}, True
    for e in els:
        ele, mb = e["eleccion"], manifiestos[e["eleccion"]]
        clave, año = f"{e['cod_ine']}-{ele}", mb["seccionado_historico"]
        votos, huellas, eq = {}, {}, {}
        for c in provincias:
            ruta = f"sekzioa/{clave}/{c}.json"
            f = _bajar_obs(ruta, trabajo / "obs" / ruta, mb["fuentes"]["observatorio"].get(ruta))
            huellas[ruta] = eqs.sha256(f)
            v = fnb.leer_provincia(json.loads(f.read_text(encoding="utf-8")))
            por_año = {y: z.get(c, {}) for y, z in todos.items()}
            por_año.setdefault(2025, vig_all[c])
            hist, _ = eqs.completar_geometrias(v, año, por_año)
            dx, dy = eqs.desplazamiento_sistematico(hist, vig_all[c])
            if dx or dy:
                from shapely.affinity import translate
                hist = {k: translate(g, dx, dy) for k, g in hist.items()}
            eq.update(eqs.equivalencia(hist, vig_all[c], pob))
            votos.update(v)
        sec = ra.rh.redondear({"distritos": ra.rh.reagregar_secciones(votos, eq)["distritos"]})
        escribir_paquete(paquete / ele / comunidad, comunidad, ele, e["fecha"], sec,
                         {"observatorio": huellas, "calendario": eqs.sha256(raiz_motor(ROOT) / CALENDARIO)})
        pq = paquete / ele / comunidad
        tr = trabajo / "m07" / ele
        tr.mkdir(parents=True, exist_ok=True)
        p = hm.params(comunidad, tr, secc, m06, pq / "contrato.json")
        hm.ejecutar("07_agregar_resultados_electorales.py", p)
        hm.ejecutar("08_integrar_resultados.py", p)
        rec = json.loads((tr / "m07_reconciliacion.json").read_text(encoding="utf-8"))
        dest = salida / ele / comunidad
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copy(tr / "m07_resumen_electoral.csv", dest / "resumen_electoral.csv")
        shutil.copy(tr / "m07_resultados_partido.csv", dest / "resultados_partido.csv")
        hm.escribir_participacion(dest / "participacion.csv", hm.participacion(pq / "participacion.csv", asign))
        resumen = hm.leer_resumen(dest / "resumen_electoral.csv")
        cb = _contraste(comunidad, ele, resumen)
        puerta = {"b_ok": bool(mb["cuadre"]["ok"]), "m07": rec.get("status"), "paso_b": cb}
        puerta["estado"] = "PASS" if (puerta["b_ok"] and rec.get("status") in PASS
                                      and not cb.get("ganador_distinto") and "estado" not in cb) else "FAIL"
        informe[ele] = puerta
        ok &= puerta["estado"] == "PASS"
        print(comunidad, ele, json.dumps(puerta, ensure_ascii=False), flush=True)
    res = {"comunidad": comunidad, "estado": "PASS" if ok else "FAIL", "elecciones": informe,
           "m06": eqs.sha256(m06)}
    (salida / f"PUERTA_{comunidad}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                                                    encoding="utf-8")
    return 0 if ok else 1


def _contraste(comunidad: str, ele: str, resumen: dict) -> dict:
    """Ganador por distrito del paso B versionado frente al de M07 (mismos nombres de sigla de la fuente)."""
    pb = fichero_por_id(ROOT / B, "{0}/" + ele + "/{0}.csv", comunidad)
    if not pb.exists():
        return {"estado": "sin paso B"}
    with open(pb, encoding="utf-8", newline="") as f:
        b = {r["distrito"]: r for r in csv.DictReader(f)}
    dif = {d: int(resumen[d]["total_votes"]) - int(b[d]["votos_candidaturas"]) for d in b if d in resumen}
    return {"distritos_b": len(b), "distritos_m07": len(resumen), "dif_total": sum(dif.values()),
            "dif_max_distrito": max((abs(x) for x in dif.values()), default=0),
            "ganador_distinto": sorted(d for d in b if d in resumen and b[d]["ganador"] != resumen[d]["winner_party"])}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("accion", choices=["ejecutar"])
    ap.add_argument("--comunidad", required=True)
    ap.add_argument("--elecciones", nargs="*", help="limita a estas elecciones AAAAMM (por defecto, todas)")
    ap.add_argument("--trabajo", type=Path, default=ROOT / ".cache/ddd/historico_autonomico")
    ap.add_argument("--salida", type=Path, default=ROOT / "salida_historico")
    a = ap.parse_args(argv)
    a.salida.mkdir(parents=True, exist_ok=True)
    return ejecutar(a.comunidad, a.trabajo / a.comunidad, a.salida, a.elecciones)


if __name__ == "__main__":
    sys.exit(main())
