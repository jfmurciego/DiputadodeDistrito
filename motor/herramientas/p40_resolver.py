#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Resolutor de P40 Publicación (T-372, D-134): de los códigos de territorio a los runs de la 00 que se publican.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.5.0
CAMBIOS: 1.5.0 (M-A6-11; con las correcciones de la revisión R7: `leer_http` convierte también `http.client.HTTPException` en OSError, y un `viewer-results.json` público sin `results` o con filas sin `id`/`sha256` es 47): subcomando `consistencia` (solo lectura, sin credenciales): antes de «Solo el sitio» o «Territorios», comprueba que lo público (el `data/viewer-results.json` del sitio y el del índice de R2 `actual.json`) no trae productos (id + sha256) que el registro de `main` no tenga. Si los trae, la persistencia del registro no terminó (salida 48 de `publicar`) o se revirtió sin retirar el sitio, y reconstruir desde ese registro retiraría en silencio lo publicado: PARA con `P40_REGISTRO_RETRASADO` (salida 46). Lo público que no se puede leer, o un índice de R2 que no corresponde a su fichero, PARA con `P40_PUBLICO_SIN_COMPROBAR` (salida 47). Un sitio por detrás del registro (faltan productos) pasa: es lo que «Solo el sitio» repara. El subcomando `territorios` y el resto, idénticos.
MOTIVO 1.5.0: H-A6-11 de la auditoría del 18-12-2026: la publicación toca Pages, el registro y R2 sin atomicidad y nada impedía una reconstrucción desde un registro retrasado.
ANTERIOR: archivo/legacy/herramientas/p40_resolver_v1.4.0_20261218.py
CAMBIOS: 1.4.0 (puerta 04 de P40, opción A del propietario): un aut cuya 00 más nueva tiene M06 validado y no tiene puerta 04 se acepta SI sus votos reagregados por P77 son de ESE run (misma regla `p75.votos_aut`: run_m08, sha256 de la composición, cuadre ok), aunque el cuadre vaya marcado `sin_cuadre_oficial`. Publica solo el mapa con esos votos (sin M08, camino «solo el mapa» de P40); el resultado lleva `votos_p77` y `sin_cuadre_oficial` (con su motivo). Sin votos del run, de otro run o con cuadre no ok: sigue parando con `P40_PUERTA_04_PENDIENTE`. Nac y demás territorios, sin cambios.
ANTERIOR (1.3.0): archivo/legacy/herramientas/p40_resolver_v1.3.0_20261207.py
CAMBIOS: 1.3.0 (T-758, D-292): un territorio aut solo se resuelve si sus votos reagregados (datos/resultados/doble_vuelta_autonomicas/<aut>/<AAAAMM>/MANIFEST.json) son del run que se publica: misma regla que `p75_doble_vuelta_r2.votos_aut` (run_m08 y sha256 de la composición del run). Sin votos: `P40_VOTOS_SIN_RUN`; de otro run o sha: `P40_VOTOS_OTRO_RUN`; un MANIFEST ilegible también falla cerrado. Corre en este resolutor, el primer paso de P40, antes de tocar R2 o el visor; lo ya publicado no se toca.
CAMBIOS: 1.2.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
NOMBRE DE VERSIÓN: Resolutor de P40 Publicación
FECHA: 2026-12-18
ESTADO: candidato
CAMBIOS 1.1.0 (T-379 3c-ii, opción A del Planificador del 20-11): cada territorio busca SOLO su registro del run
  (`resolver(root, run, territorio)`); en una campaña de P00 todos los territorios comparten run y su M08 lleva el espacio
  `campaign-<run>-<intento>--<hueco>--<territorio>`: el lote da entonces el par `<run>:<espacio>` (uno por territorio). Una 00 sin
  espacio da el run a secas, como en la 1.0.0.
CAMBIOS 1.2.0 (T-708): si un run MÁS NUEVO que el elegido es una 00 con mapa (M06 validado, cualquiera que sea su status) pero sin puerta 04, el resolutor PARA con
  `P40_PUERTA_04_PENDIENTE` y nombra el run, en vez de caer en uno más viejo y publicar mapas antiguos en silencio (simulación 47072121129).
  Los runs más nuevos sin M06 validado siguen saltándose como descartadas.
MOTIVO 1.2.0: T-708, aprobado por el propietario.
ANTERIOR (1.2.1): archivo/legacy/herramientas/p40_resolver_v1.2.1_20261207.py
ANTERIOR (1.1.0): archivo/legacy/herramientas/p40_resolver_v1.1.0_20261203.py
ANTERIOR (1.0.0): archivo/legacy/herramientas/p40_resolver_v1.0.0_20261121.py
CAMBIOS 1.0.0: fichero nuevo (T-372).
QUÉ HACE: `territorios --territorios aut01,nac42 [--root .]` toma, de cada territorio, la ÚLTIMA 00 completa (status SUCCESS) cuya puerta 04 está en
  verde en `motor/territorios/<id>/evidencia/ejecuciones_completas/<run>.json` (misma validación que `resolver_cadena_publicacion.py`; si fue «Reutilizar»
  se publica el run origen de la 04). Imprime un JSON con `production_run_ids` (separados por espacios; todo o nada: un territorio sin run válido
  rechaza el lote) y el detalle; `descartadas` lista, por territorio, las 00 más recientes que la elegida y se saltaron (con su motivo). Los errores salen por stderr (`::error::P40_…`) con rc 1; stdout solo lleva el resultado.
  No descarga ni exige artefactos de Actions: el M06 sale del blob del registro (D-133).
  `consistencia --url <web> [--r2-actual <actual.json>|--sin-r2] [--registro RUTA] [--root .]` (M-A6-11, solo lectura): GET de `<web>/data/viewer-results.json` y del
  `data/viewer-results.json` que cuelga del índice de R2 (por defecto el `actual` de `web/visor/v4/mapa/datos.json`) y comparación, por id y sha256, con los productos del registro
  de `main`. Salidas: 0 al día (o un sitio por detrás del registro, que «Solo el sitio» repara; o sin publicación previa: `version.json` 404), 46 `P40_REGISTRO_RETRASADO` (lo público
  trae productos que el registro no tiene), 47 `P40_PUBLICO_SIN_COMPROBAR` (lo público no se puede leer —red, 5xx, 403, respuesta cortada o que no es HTTP—, un `viewer-results.json` sin `results` o con filas sin `id` o `sha256`, o el índice de R2 no corresponde a su fichero; solo el 404 de `version.json` o de `actual.json` es «aún no publicado»). Imprime el informe en JSON.
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor"))
sys.path.insert(0, str(ROOT / "motor/herramientas"))

REGISTRO = "motor/orchestracion/publicaciones_visor.json"
DATOS_ACTUAL = "web/visor/v4/mapa/datos.json"  # {"actual": "<…/web/actual/actual.json>"} (T-604)
VIEWER_RESULTS = "data/viewer-results.json"
RC_REGISTRO_RETRASADO = 46    # lo público trae productos que el registro de main no tiene (salidas ya usadas en p40-publicacion.yml: 42-45, 48, 49, 51-55, 58)
RC_PUBLICO_SIN_COMPROBAR = 47  # lo público no se puede leer o está mal formado, o el índice de R2 no corresponde a su fichero

_TERR = re.compile(r"^[a-z0-9_]+$")
_CAMPANA = re.compile(r"^campaign-(?P<run>[0-9]+)-[1-9][0-9]*--(?P<hueco>[0-9]{2})--(?P<t>[a-z0-9_]+)$")


def elemento_lote(r: dict, territorio: str) -> str:
    """`<run>` (00 de siempre) o `<run>:<espacio>` si el M08 es de una campaña (espacio del mismo run y territorio)."""
    run, art = str(r["publish_run_id"]), str(r.get("m08_artifact") or "")
    base = f"ddd-state-{run}-M08-"
    ns = art[len(base):] if art.startswith(base) else ""
    m = _CAMPANA.match(ns)
    if not m:
        return run  # 00 de siempre: el run a secas, como en la 1.0.0
    if m.group("run") != run or m.group("t") != territorio or m.group("hueco") == "00":
        raise ValueError(f"P40_ESPACIO_DE_CAMPANA_AJENO: {territorio}: {art}")
    return f"{run}:{ns}"


def _candidatos(root: Path, territorio: str) -> list[str]:
    d = raiz_motor(root) / "territorios" / territorio / "evidencia" / "ejecuciones_completas"
    return sorted((p.stem for p in d.glob("*.json") if p.stem.isdigit()), key=int, reverse=True)


def _mapa_sin_puerta_04(root: Path, run: str, territorio: str) -> bool:
    """00 (SUCCESS o no) con M06 validado y sin puerta 04 validada: un producto más nuevo que aún no se puede publicar."""
    from resolver_cadena_publicacion import _fase, _validada
    try:
        rec = json.loads((raiz_motor(root) / "territorios" / territorio / "evidencia" / "ejecuciones_completas" / f"{run}.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    return _validada(_fase(rec, "02")) and not _validada(_fase(rec, "04"))  # sea cual sea el status: si hay mapa nuevo, no se cae al viejo


def _votos_p77(root: Path, territorio: str, run: str) -> dict | None:
    """Votos P77 válidos del `run` (cuadre ok, aunque `sin_cuadre_oficial`) de un aut con autonómica vigente; None si no los hay.
    Misma regla que `p75.votos_aut` (run_m08, sha256 de la composición, cuadre ok), pero la composición de una 00 de campaña sin 04 solo está
    en `datos/composicion/MANIFEST.json` (`<aut>/<run>`): `MANIFEST_RUNS.json` lo escribe la P50/P40 al publicar, después de este resolutor."""
    from ddd_core import territorio_ids as ids
    if ids.ambito(territorio) != "AUT":
        return None
    import p75_doble_vuelta_r2 as p75
    import doble_vuelta_votos_aut as dv
    if territorio in p75.NO_APLICA:
        return None
    try:
        ele = p75.eleccion_vigente_aut(root, territorio)
        if not ele:
            return None
        carpeta = root / p75.VOTOS_AUT / territorio / ele.replace("-", "")
        if not (carpeta / f"{territorio}_partidos.csv").is_file():
            return None
        man = json.loads((carpeta / "MANIFEST.json").read_text(encoding="utf-8"))
        sha_m = (man.get("fuentes") or {}).get("composicion") or man.get("composicion_sha256")
        comp = raiz_motor(root) / "datos/composicion/MANIFEST.json"
        ent = (json.loads(comp.read_text(encoding="utf-8")).get("runs") or {}).get(f"{territorio}/{run}") if comp.is_file() else None
        fich = raiz_motor(root) / "datos/composicion/runs" / f"{territorio}_{run}.csv"
        cu = man.get("cuadre") or {}
        if str(man.get("run_m08")) != run or not ent or str(ent.get("run_id")) != run or ent.get("territorio") != territorio \
                or not sha_m or ent.get("sha256_csv") != sha_m or not fich.is_file() or dv.sha256(fich) != sha_m \
                or not (cu.get("ok") or cu.get("exacto")):
            return None
    except (ValueError, KeyError, OSError, TypeError, AttributeError):
        return None
    return {"sin_cuadre_oficial": cu.get("sin_cuadre_oficial")}


def _lectura_sin_04(root: Path, run: str, territorio: str, votos: dict) -> dict:
    """Resultado tipo `resolver` para una 00 SUCCESS con M06 validado, sin puerta 04 y con votos P77 del run: se publica el mapa (sin M08)."""
    from resolver_cadena_publicacion import _fase
    rec = json.loads((raiz_motor(root) / "territorios" / territorio / "evidencia" / "ejecuciones_completas" / f"{run}.json").read_text(encoding="utf-8"))
    f02 = _fase(rec, "02")
    m06 = str(f02["artifact"])
    return {"requested_run_id": run, "status": "READY", "reasons": [], "territory_id": territorio, "publish_run_id": run,
            "m08_artifact": m06.replace(f"ddd-state-{run}-M06", f"ddd-state-{run}-M08", 1), "m06_run_id": str(f02["run_id"]), "m06_artifact": m06,
            "reused": False, "votos_p77": True, "sin_cuadre_oficial": votos["sin_cuadre_oficial"]}


def ultima_valida(root: Path, territorio: str) -> dict:
    from resolver_cadena_publicacion import resolver
    vistos: list[str] = []
    descartadas: list[dict] = []
    for run in _candidatos(root, territorio):
        r = resolver(root, run, territorio)
        if r["status"] == "READY":
            r["descartadas"] = descartadas  # las 00 MÁS RECIENTES que la elegida y se saltaron (no se publican en silencio)
            return r
        if _mapa_sin_puerta_04(root, run, territorio):
            if r["reasons"] == ["PUERTA_04_NO_VALIDADA"]:  # SUCCESS con M06 validado: ¿hay votos P77 de este run?
                votos = _votos_p77(root, territorio, run)
                if votos is not None:
                    r = _lectura_sin_04(root, run, territorio, votos)
                    r["descartadas"] = descartadas
                    return r
            raise ValueError(f"P40_PUERTA_04_PENDIENTE: {territorio}: la 00 {run} es más nueva que la última con puerta 04 y su mapa"
                             f" no tiene resultados electorales; ejecuta la 03/04 sobre ese run antes de publicar")
        vistos.append(f"{run}:{'+'.join(r['reasons'])}")
        descartadas.append({"run": run, "motivo": "+".join(r["reasons"])})
    raise ValueError(f"P40_SIN_00_VALIDA: {territorio} no tiene ninguna 00 completa con la puerta 04 en verde"
                     + (f" (vistas: {', '.join(vistos[:3])})" if vistos else ""))


def comprobar_votos_aut(root: Path, t: str, run: str, politica: str = "error") -> str:
    """T-758 (D-292): '' si los votos del aut son del run `run` (o el territorio no es aut / no tiene autonómica vigente / no aplica); si no, el código del problema.
    Con `politica` «error» lanza ValueError (fallo cerrado); con «aviso» solo devuelve el código (la P40 lo publicaría sin doble vuelta, como en T-682)."""
    from ddd_core import territorio_ids as ids
    if ids.ambito(t) != "AUT":
        return ""
    import p75_doble_vuelta_r2 as p75
    if t in p75.NO_APLICA:
        return ""
    try:
        ele = p75.eleccion_vigente_aut(root, t)
        estado = p75.votos_aut(root, t, run, ele)[2] if ele else ""
    except (ValueError, KeyError, OSError, TypeError) as exc:  # MANIFEST, calendario o MANIFEST_RUNS ilegibles: fallo cerrado, nunca un valor por defecto
        estado = f"ILEGIBLE ({type(exc).__name__})"
    codigo = {"": "", "CUADRE_NO_OK": "", "SIN_VOTOS_AUTONOMICOS": "P40_VOTOS_SIN_RUN", "VOTOS_DE_OTRO_MAPA": "P40_VOTOS_OTRO_RUN"}.get(estado, "P40_VOTOS_ILEGIBLES")
    if codigo and politica == "error":
        raise ValueError(f"{codigo}: {t}: los votos reagregados no son del run {run} ({estado}); relanza P77 con ese run antes de publicar")
    return codigo


def territorios(root: Path, texto: str, politica_votos: str = "error") -> dict:
    from ddd_core import territorio_ids as ids
    pedido = [x for x in re.split(r"[,\s]+", (texto or "").strip().lower()) if x]
    if not pedido:
        raise ValueError("P40_TERRITORIOS_VACIO: indica códigos (p. ej. aut01,nac42)")
    sel: dict[str, dict] = {}
    for x in pedido:
        if not _TERR.match(x):
            raise ValueError(f"P40_TERRITORIO_INVALIDO: «{x}»")
        try:
            t = ids.resolver_id(x)
        except (ids.IdTerritorioDesconocido, ids.IdReservado) as exc:
            raise ValueError(f"P40_TERRITORIO_DESCONOCIDO: {x} ({exc})") from exc
        if ids.es_variante_350(t):
            raise ValueError(f"P40_VARIANTE_350_NO_SE_PUBLICA: {t}")
        sel[t] = ultima_valida(root, t)
        if not sel[t].get("votos_p77"):  # los de la puerta 04 ausente ya se comprobaron en `_votos_p77`
            comprobar_votos_aut(root, t, str(sel[t]["publish_run_id"]), politica_votos)
    runs: list[str] = []
    for t, r in sel.items():
        e = elemento_lote(r, t)
        if e not in runs:
            runs.append(e)
    return {
        "production_run_ids": " ".join(runs),
        "territorios": [{"territory_id": t, "run_00": r["requested_run_id"], "publish_run_id": r["publish_run_id"],
                         "m08_artifact": r["m08_artifact"], "descartadas": r["descartadas"],
                         **({"votos_p77": True, "sin_cuadre_oficial": r["sin_cuadre_oficial"]} if r.get("votos_p77") else {})}
                        for t, r in sorted(sel.items())],
    }


class ErrorConsistencia(ValueError):
    """La guardia de consistencia para: `codigo` es la salida del proceso y el mensaje empieza por su causa (`P40_…`)."""

    def __init__(self, codigo: int, mensaje: str):
        super().__init__(mensaje)
        self.codigo = codigo


def leer_http(url: str, tope_s: float = 30.0) -> bytes | None:
    """GET de solo lectura sin caché. None = 404 (no existe); cualquier otro fallo (red, 5xx, 403, respuesta cortada o que no es HTTP) lanza OSError: no es «no existe»."""
    url = f"{url}{'&' if '?' in url else '?'}r={int(time.time())}"
    pet = urllib.request.Request(url, headers={"User-Agent": "ddd-p40-consistencia", "Cache-Control": "no-cache"}, method="GET")
    try:
        with urllib.request.urlopen(pet, timeout=tope_s) as r:
            return r.read()
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise OSError(f"HTTP {exc.code} en {url}") from exc
    except (urllib.error.URLError, OSError, http.client.HTTPException) as exc:  # `IncompleteRead` y `BadStatusLine` son HTTPException, no OSError (R7: antes salían con traceback y rc 1)
        raise OSError(f"{type(exc).__name__} en {url}") from exc


def _json(datos: bytes, donde: str) -> dict:
    try:
        d = json.loads(datos.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise ErrorConsistencia(RC_PUBLICO_SIN_COMPROBAR, f"P40_PUBLICO_SIN_COMPROBAR: {donde} no es JSON ({exc})") from exc
    if not isinstance(d, dict):
        raise ErrorConsistencia(RC_PUBLICO_SIN_COMPROBAR, f"P40_PUBLICO_SIN_COMPROBAR: {donde} no es un objeto JSON")
    return d


def _productos(filas: list, donde: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for f in filas:
        if isinstance(f, dict) and isinstance(f.get("id"), str) and isinstance(f.get("sha256"), str):  # los candidatos de ensemble no llevan `sha256`
            out[f["id"]] = f["sha256"]
    return out


def _productos_publicos(doc: dict, donde: str) -> dict[str, str]:
    """`id -> sha256` de un `viewer-results.json` PÚBLICO. Un JSON mal formado no es «al día» (R7): sin la lista `results`, o con una fila que no es un candidato de
    ensemble y no trae `id` y `sha256` (cada fila de producto es copia de su entrada del registro), no se puede comprobar: salida 47. Una lista vacía es válida (sitio por detrás)."""
    filas = doc.get("results")
    if not isinstance(filas, list):
        raise ErrorConsistencia(RC_PUBLICO_SIN_COMPROBAR, f"P40_PUBLICO_SIN_COMPROBAR: {donde} no trae la lista `results`: no se puede comprobar contra el registro")
    malas = [k for k, f in enumerate(filas) if not (isinstance(f, dict) and (f.get("kind") == "ensemble_candidate"
                                                                               or (isinstance(f.get("id"), str) and isinstance(f.get("sha256"), str) and f["sha256"])))]
    if malas:
        raise ErrorConsistencia(RC_PUBLICO_SIN_COMPROBAR, f"P40_PUBLICO_SIN_COMPROBAR: {donde} trae {len(malas)} fila(s) de `results` sin `id` o sin `sha256` que no son "
                                                         f"candidatos de ensemble (la nº {malas[0]}, p. ej.): no se pueden comprobar contra el registro")
    return _productos(filas, donde)


def _traer(leer: Callable[[str], bytes | None], url: str) -> bytes | None:
    try:
        return leer(url)
    except OSError as exc:
        raise ErrorConsistencia(RC_PUBLICO_SIN_COMPROBAR, f"P40_PUBLICO_SIN_COMPROBAR: no se pudo leer {url} ({exc}); reintenta antes de publicar") from exc


def _contra_registro(esperado: dict[str, str], publico: dict[str, str], donde: str) -> None:
    adelantados = sorted(i for i, sha in publico.items() if esperado.get(i) != sha)
    if adelantados:
        raise ErrorConsistencia(RC_REGISTRO_RETRASADO, (
            f"P40_REGISTRO_RETRASADO: {donde} trae {len(adelantados)} producto(s) que el registro de main no tiene o tiene con otro sha256 (p. ej. {', '.join(adelantados[:3])}): "
            "la persistencia del registro no terminó (salida 48 de «Desplegar página seleccionada») o se revirtió sin retirar lo publicado; "
            "reconstruir desde ese registro lo retiraría en silencio: no lances «Solo el sitio». Ese commit de registro no se puede reponer: repite P40 «Territorios» con los mismos territorios "
            "(reconstruye y persiste la entrada) o, para retirar el producto, «Volver a la anterior» (una versión por ejecución) y revierte su commit de registro; si esta guardia ya está en el workflow "
            "bloquea también «Territorios» y no tiene anulación: antes, «Volver a la anterior» hasta una versión sin ese producto (.claude/rules/ejecucion-00-visor.md)"))


def comprobar_consistencia(registro: dict, url_sitio: str, url_actual: str = "", leer: Callable[[str], bytes | None] = leer_http) -> dict:
    """Guardia de M-A6-11: lo público (sitio y R2) no puede traer productos que el registro de `main` no tenga. Un sitio por detrás del registro pasa (lo repara «Solo el sitio»).
    Devuelve el informe; lanza ErrorConsistencia con la salida 46 (registro retrasado) o 47 (no se puede comprobar)."""
    esperado = _productos(registro.get("products") or [], "registro")
    base = url_sitio.rstrip("/")
    informe: dict = {"productos_registro": len(esperado), "sitio": {"url": base}, "r2": None}
    version = _traer(leer, f"{base}/version.json")
    if version is None:  # primera publicación: nada que proteger
        informe["sitio"]["estado"] = "SIN_PUBLICACION"
    else:
        v = _json(version, "version.json público")
        informe["sitio"]["run"] = f"{v.get('run')}.{v.get('intento')}"
        vr = _traer(leer, f"{base}/{VIEWER_RESULTS}")
        if vr is None:
            raise ErrorConsistencia(RC_PUBLICO_SIN_COMPROBAR, f"P40_PUBLICO_SIN_COMPROBAR: el sitio público tiene version.json pero no {VIEWER_RESULTS}")
        publico = _productos_publicos(_json(vr, f"{VIEWER_RESULTS} público"), f"{VIEWER_RESULTS} público")
        _contra_registro(esperado, publico, "el sitio público")
        informe["sitio"].update(estado="AL_DIA" if set(publico) == set(esperado) else "POR_DETRAS", productos=len(publico),
                                sin_publicar=len(set(esperado) - set(publico)))
    if url_actual:
        actual = _traer(leer, url_actual)
        if actual is None:  # `actual.json` 404 = R2 aún sin índice (primera publicación; la fase de R2 es opcional): nada que comparar, rc 0. Es lo ÚNICO que se toma por «aún no
            # publicado»: un 5xx, un 403 o un corte de red en `actual.json` lanzan OSError y salen con 47 (test_actual_json_404_*).
            informe["r2"] = {"estado": "SIN_INDICE"}
        else:
            idx = _json(actual, "actual.json de R2")
            esperado_sha = ((idx.get("comunes") or {}).get("ficheros") or {}).get(VIEWER_RESULTS)
            fichero = _traer(leer, f"{url_actual.rsplit('/', 1)[0]}/{VIEWER_RESULTS}")
            if not esperado_sha or fichero is None or hashlib.sha256(fichero).hexdigest() != esperado_sha:
                raise ErrorConsistencia(RC_PUBLICO_SIN_COMPROBAR, f"P40_PUBLICO_SIN_COMPROBAR: el índice de R2 ({url_actual}) no corresponde a su {VIEWER_RESULTS} "
                                                                  "(subida a medias o índice sin ese fichero); espera a que termine la subida o repítela")
            publico_r2 = _productos_publicos(_json(fichero, f"{VIEWER_RESULTS} de R2"), f"{VIEWER_RESULTS} de R2")
            _contra_registro(esperado, publico_r2, "el índice de R2")
            informe["r2"] = {"estado": "AL_DIA" if set(publico_r2) == set(esperado) else "POR_DETRAS", "p40_run": idx.get("p40_run"), "productos": len(publico_r2),
                             "sin_publicar": len(set(esperado) - set(publico_r2))}
    return informe


def main_consistencia(a, leer: Callable[[str], bytes | None] = leer_http) -> int:
    root = Path(a.root)
    try:
        registro = json.loads(Path(a.registro or root / REGISTRO).read_text(encoding="utf-8"))
        actual = "" if a.sin_r2 else (a.r2_actual if a.r2_actual is not None else str(json.loads((root / DATOS_ACTUAL).read_text(encoding="utf-8")).get("actual") or ""))
        informe = comprobar_consistencia(registro, a.url, actual, leer)
    except ErrorConsistencia as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return exc.codigo
    except (OSError, ValueError, AttributeError) as exc:  # registro o `datos.json` ilegibles: no se puede comprobar, falla cerrado
        print(f"::error::P40_PUBLICO_SIN_COMPROBAR: registro o datos.json ilegibles ({type(exc).__name__}: {exc})", file=sys.stderr)
        return RC_PUBLICO_SIN_COMPROBAR
    print(json.dumps(informe, ensure_ascii=False, sort_keys=True))
    return 0


def main(argv: list[str], leer: Callable[[str], bytes | None] = leer_http) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("territorios", help="últimos runs 00 válidos de los territorios")
    t.add_argument("--root", default=".")
    t.add_argument("--territorios", required=True)
    c = sub.add_parser("consistencia", help="el sitio público y R2 no traen productos que el registro de main no tenga (M-A6-11, solo lectura)")
    c.add_argument("--root", default=".")
    c.add_argument("--url", required=True, help="dirección pública del sitio (Pages)")
    c.add_argument("--r2-actual", default=None, help="URL del actual.json de R2 (por defecto, el de web/visor/v4/mapa/datos.json)")
    c.add_argument("--sin-r2", action="store_true", help="no comprueba R2")
    c.add_argument("--registro", default=None, help="registro de main (por defecto <root>/motor/orchestracion/publicaciones_visor.json)")
    a = ap.parse_args(argv)
    if a.cmd == "consistencia":
        return main_consistencia(a, leer)
    try:
        print(json.dumps(territorios(Path(a.root), a.territorios), ensure_ascii=False, sort_keys=True))
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
