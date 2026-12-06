#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regenera los votos de una autonómica vigente sobre el run M08 vigente, con las fuentes del INE bajadas de R2 por sha256 (T-747a).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.4 · FECHA: 2026-12-06 · ESTADO: candidato
CAMBIOS: 1.0.4 (T-747d, D-198): la vía del Observatorio (aut02, aut07) NO rehace huellas con la copia viva: baja de R2 por sha256 la copia FIJADA (los ficheros `hauteskundea/` y `sekzioa/` que lista `fuentes.observatorio` del MANIFEST vigente, en `fuentes/nazioenbehatokia/data/autonomikoak/<ruta>`) y la reagregación se ejecuta en modo solo-caché (`DDD_OBS_SOLO_CACHE=1`: un fichero fuera de la copia fijada es error, no descarga). Sin esas huellas en el MANIFEST, sin la copia en R2 o con otro sha256: `OBSERVATORIO_COPIA_NO_FIJADA`, fallo cerrado de ese par (el caso va al Planificador: no se usa la copia viva).
CAMBIOS: 1.0.3 (T-747b): P77 ya NO es todo o nada (también ante una excepción inesperada de un par: `ERROR_INESPERADO`, se cuenta y se sigue): cada par sale con su resultado y se instala si cuadra (instalación atómica por par: sustitución limpia con restauración del `.viejo`); el rc de `main` es 1 si falla alguno, sin bloquear a los demás. Se retiran `conservar` y `revertir`.
CAMBIOS: 1.0.2 (T-747a 2/2, revisor de #1412): `aut:run` se valida estricto en ASCII (`aut[0-9]{2}:[0-9]+`; `isdigit()` aceptaba dígitos Unicode).
CAMBIOS: 1.0.1 (T-747a 2/2, menores del revisor de #1411): `instalar` restaura el `.<aut>.viejo` si falta el destino antes de borrar nada (muerte del proceso entre los dos renames); `procesar` hace rollback de las comunidades ya instaladas si falla la instalación de otra (TODO O NADA también en la instalación).
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: legacy/herramientas/reagregar_votos_aut_v1.0.3_20261206.py
MOTIVO: tras cada P00 que cambia el run M08 vigente de una autonómica, los votos de `datos/resultados/doble_vuelta_autonomicas/<aut>/` quedan
  sobre el mapa anterior (`VOTOS_DE_OTRO_MAPA`, T-746). Reagregar exige el seccionado INE (2025 y el de la elección) y el padrón 65034, que la nube
  no puede bajar del INE (falta el intermedio FNMT): salen de R2 con el sha256 de `orchestracion/fuentes_r2.json`, nunca del INE directo.
QUÉ HACE: por cada `aut:run` (1) baja de R2 (`fuente_r2.bajar`, sha256 verificado) el seccionado de cada año necesario, el de 2025 y el padrón;
  (2) ejecuta `reagregacion_autonomicas.py --mapa-vigente` (Observatorio, procedencia secundaria) o `reagregacion_autonomicas_oficial.py` (aut12,
  Xunta) en una carpeta temporal; (3) FALLA CERRADO si el MANIFEST de la elección no trae `cuadre.ok` verdadero o su `run_m08` no es el pedido, o si
  aparecen siglas sin homologar: no copia nada; (4) cada par sale con su resultado: si cuadra, sustituye su `<aut>/` de `datos/resultados/doble_vuelta_autonomicas/` por la salida (copia a un directorio de paso y renombra: un fichero viejo no sobrevive, un fallo no deja mezcla y se restaura el `.viejo` si murió entre los renames); un par que falla no bloquea a los demás y el rc es 1. No fuerza el cuadre
  (D-17/D-274), no escribe en R2 y no publica. Una comunidad con procedencia oficial distinta de aut12 (Interior, SADEI, gencat…) no tiene vía aquí.
USO: python herramientas/reagregar_votos_aut.py --items aut02:47557396352 aut07:47557396352 aut12:47557396352 --trabajo DIR
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "herramientas"))
SALIDA = "datos/resultados/doble_vuelta_autonomicas"
FUENTES = "orchestracion/fuentes_r2.json"
INDICE_OBSERVATORIO = "fuentes/observatorio_autonomicas/index.json"
CALENDARIO = "configuracion/calendario_autonomicas.csv"
OFICIALES = {"aut12": "herramientas/reagregacion_autonomicas_oficial.py"}  # vías oficiales con adaptador propio aquí
OBSERVATORIO = "herramientas/reagregacion_autonomicas.py"
PREFIJO_OBS_R2 = "fuentes/nazioenbehatokia/data/autonomikoak/"  # copia fijada del Observatorio en R2: prefijo `copia_r2_prefijo` de orchestracion/fuente_nazioenbehatokia.json + ruta del sitio


class VotosError(Exception):
    pass


def _procedencia_vigente(aut: str, raiz: Path) -> str | None:
    for f in sorted((raiz / SALIDA / aut).glob("[0-9]*/MANIFEST.json")):
        return json.loads(f.read_text(encoding="utf-8")).get("procedencia")
    return None


def _años(aut: str, raiz: Path) -> list[int]:
    """Años de seccionado histórico de la elección vigente de `aut` (como los calcula reagregacion_autonomicas)."""
    import csv
    indice = json.loads((raiz / INDICE_OBSERVATORIO).read_text(encoding="utf-8"))["sekzioak"]
    with open(raiz / CALENDARIO, encoding="utf-8", newline="") as f:
        filas = [r for r in csv.DictReader(f) if r["en_alcance"] == "si" and r["comunidad"] == aut and r.get("vigente") == "si"]
    años = sorted({y for r in filas if (y := indice.get(f"{r['cod_ine']}-{r['mes'].replace('-', '')}"))})
    if not años:
        raise VotosError(f"SIN_ANIO {aut}: sin seccionado histórico declarado para su elección vigente")
    return [int(y) for y in años]


def _bajar_r2(nombre: str, destino: Path) -> int:
    import fuente_r2
    destino.parent.mkdir(parents=True, exist_ok=True)
    return fuente_r2.bajar(nombre, destino)


def _correr(cmd: list[str]) -> int:
    return subprocess.run(cmd, cwd=ROOT).returncode


def _huellas_observatorio(aut: str, raiz: Path) -> dict[str, str]:
    """{ruta: sha256} de los ficheros del Observatorio que usó la reagregación vigente de `aut` (su MANIFEST de elección, `fuentes.observatorio`)."""
    for f in sorted((raiz / SALIDA / aut).glob("[0-9]*/MANIFEST.json")):
        obs = ((json.loads(f.read_text(encoding="utf-8")).get("fuentes") or {}).get("observatorio")) or {}
        if obs:
            return dict(obs)
    raise VotosError(f"OBSERVATORIO_COPIA_NO_FIJADA {aut}: el MANIFEST vigente no lista los ficheros del Observatorio con su sha256; no se usa la copia viva (D-198)")


def _bajar_obs_r2(ruta: str, destino: Path) -> int:
    """Copia fijada del Observatorio en R2 (sin descargar del sitio): 0 si bajó, 3 si no hay objeto o credenciales."""
    import aws_r2
    destino.parent.mkdir(parents=True, exist_ok=True)
    bucket = os.environ.get("R2_BUCKET")
    cuenta = os.environ.get("R2_ACCOUNT_ID")
    if not bucket or not cuenta:
        return 3
    p = aws_r2.ejecutar(["s3", "cp", f"s3://{bucket}/{PREFIJO_OBS_R2}{ruta}", str(destino), "--endpoint-url", f"https://{cuenta}.r2.cloudflarestorage.com", "--only-show-errors"])
    return 0 if p.returncode == 0 and destino.is_file() else 3


def _fijar_observatorio(aut: str, tr: Path, raiz: Path, bajar_obs) -> None:
    """Trae de R2 TODOS los ficheros fijados del MANIFEST y comprueba su sha256; cualquier falta o diferencia es fallo cerrado (D-198)."""
    for ruta, sha in _huellas_observatorio(aut, raiz).items():
        destino = tr / "obs" / ruta
        try:
            rc = bajar_obs(ruta, destino)
        except Exception as exc:  # noqa: BLE001
            raise VotosError(f"OBSERVATORIO_COPIA_NO_FIJADA {aut}: la bajada de {ruta} lanzó {type(exc).__name__}") from exc
        if rc != 0 or not destino.is_file():
            raise VotosError(f"OBSERVATORIO_COPIA_NO_FIJADA {aut}: {ruta} no está en R2 ({PREFIJO_OBS_R2}{ruta}); no se usa la copia viva (D-198): decide el Planificador")
        real = hashlib.sha256(destino.read_bytes()).hexdigest()
        if real != sha:
            destino.unlink(missing_ok=True)
            raise VotosError(f"OBSERVATORIO_COPIA_NO_FIJADA {aut}: {ruta} en R2 tiene sha256 {real} y el MANIFEST fija {sha}; no se usa (D-198)")


def preparar(aut: str, run: str, trabajo: Path, raiz: Path = ROOT, bajar=_bajar_r2, correr=_correr, bajar_obs=None) -> dict:
    """Reagrega `aut` sobre `run` en la carpeta de trabajo y comprueba; NO toca `raiz`. Devuelve {aut, run, eleccion, procedencia, origen}."""
    proc = _procedencia_vigente(aut, raiz)
    if proc == "oficial" and aut not in OFICIALES:
        raise VotosError(f"VIA_NO_SOPORTADA {aut}: procedencia oficial sin adaptador en esta herramienta")
    herramienta = OFICIALES.get(aut, OBSERVATORIO)
    tr = trabajo / aut
    fuentes = [(f"seccionado_{año}.zip", tr / "historicos" / f"seccionado_{año}.zip") for año in _años(aut, raiz)]
    fuentes += [("seccionado_2025.zip", tr / "seccionado_2025.zip"), ("65034.csv.zip", tr / "65034.csv.zip")]
    for nombre, destino in fuentes:
        try:
            rc = bajar(nombre, destino)
        except Exception as exc:  # noqa: BLE001 - sin red o sin llaves: cualquier fallo de la bajada es fallo cerrado
            raise VotosError(f"FUENTE_R2 {nombre}: la bajada lanzó {type(exc).__name__}") from exc
        if rc != 0:
            raise VotosError(f"FUENTE_R2 {nombre}: sin copia verificada en R2 (rc {rc}{'; sha256 distinto' if rc == 53 else ''})")
    if aut not in OFICIALES:  # vía del Observatorio: copia FIJADA de R2 (D-198), nunca la viva
        _fijar_observatorio(aut, tr, raiz, bajar_obs or _bajar_obs_r2)
    salida = tr / "salida"
    shutil.rmtree(salida, ignore_errors=True)
    salida.mkdir(parents=True)
    cmd = [sys.executable, str(raiz / herramienta), "--comunidad", aut, "--trabajo", str(tr), "--seccionado", str(tr / "seccionado_2025.zip"),
           "--padron", str(tr / "65034.csv.zip"), "--salida", str(salida)]
    if aut not in OFICIALES:
        cmd.append("--mapa-vigente")
    previo = os.environ.get("DDD_OBS_SOLO_CACHE")
    if aut not in OFICIALES:
        os.environ["DDD_OBS_SOLO_CACHE"] = "1"  # la reagregación no descarga del Observatorio: un fichero fuera de la copia fijada es error
    try:
        rc = correr(cmd)
    except Exception as exc:  # noqa: BLE001
        raise VotosError(f"CUADRE_NO_OK {aut}: la reagregación lanzó {type(exc).__name__}") from exc
    finally:
        if previo is None:
            os.environ.pop("DDD_OBS_SOLO_CACHE", None)
        else:
            os.environ["DDD_OBS_SOLO_CACHE"] = previo
    if rc != 0:
        raise VotosError(f"CUADRE_NO_OK {aut}: la reagregación terminó con error o el cuadre no es válido (no se fuerza)")
    if (salida / "siglas_sin_homologar.json").exists():
        raise VotosError(f"SIGLAS_SIN_HOMOLOGAR {aut}: hay siglas sin homologar; no se copia nada")
    mans = sorted((salida / aut).glob("[0-9]*/MANIFEST.json"))
    if len(mans) != 1:
        raise VotosError(f"SIN_ELECCION_VIGENTE {aut}: {len(mans)} MANIFEST de elección en la salida (debe haber 1)")
    m = json.loads(mans[0].read_text(encoding="utf-8"))
    if str(m.get("run_m08")) != str(run):
        raise VotosError(f"RUN_NO_ES_EL_VIGENTE {aut}: la reagregación usó el run {m.get('run_m08')} y se pidió {run}")
    if m.get("cuadre", {}).get("ok") is not True:
        raise VotosError(f"CUADRE_NO_OK {aut}: cuadre.ok no es verdadero")
    return {"aut": aut, "run": str(run), "eleccion": mans[0].parent.name, "procedencia": m.get("procedencia"), "origen": salida / aut}


def instalar(aut: str, origen: Path, raiz: Path = ROOT) -> None:
    """Sustituye `<raiz>/<SALIDA>/<aut>/` por `origen` entero: copia a un directorio de paso del mismo disco, aparta el viejo, renombra y borra el viejo.
    Un fichero del destino anterior que `origen` ya no trae NO sobrevive; si la copia falla, el destino queda como estaba. Si una ejecución anterior murió
    entre los dos renames (hay `.<aut>.viejo` y falta el destino), restaura primero el viejo."""
    base = raiz / SALIDA
    destino, paso, viejo = base / aut, base / f".{aut}.nuevo", base / f".{aut}.viejo"
    if viejo.exists() and not destino.exists():
        viejo.rename(destino)
    shutil.rmtree(paso, ignore_errors=True)
    shutil.rmtree(viejo, ignore_errors=True)
    shutil.copytree(origen, paso)  # si falla aquí, el destino no se ha tocado
    try:
        if destino.exists():
            destino.rename(viejo)
        paso.rename(destino)
    except OSError:
        if viejo.exists() and not destino.exists():
            viejo.rename(destino)
        shutil.rmtree(paso, ignore_errors=True)
        raise
    shutil.rmtree(viejo, ignore_errors=True)


def regenerar(aut: str, run: str, trabajo: Path, raiz: Path = ROOT, bajar=_bajar_r2, correr=_correr, bajar_obs=None) -> dict:
    """Una comunidad: `preparar` + `instalar`. Lanza VotosError sin tocar `raiz` si algo no está en regla."""
    r = preparar(aut, run, trabajo, raiz, bajar, correr, bajar_obs)
    instalar(aut, r.pop("origen"), raiz)
    return r


def procesar(pares: list[tuple[str, str]], trabajo: Path, raiz: Path = ROOT, bajar=_bajar_r2, correr=_correr, bajar_obs=None) -> tuple[list[dict], list[str]]:
    """CADA PAR SU RESULTADO (T-747b): cada comunidad se prepara y, si cuadra, se instala (atómicamente: sustitución limpia con restauración del `.viejo`);
    un par que falla (cuadre, fuente, run, o cualquier excepción inesperada) no bloquea a los demás. Devuelve (instalados, fallos); el rc de `main` es 1 si hay algún fallo."""
    hechos, fallos = [], []
    for aut, run in pares:
        try:
            r = preparar(aut, run, trabajo, raiz, bajar, correr, bajar_obs)
            instalar(aut, r.pop("origen"), raiz)
            hechos.append(r)
        except VotosError as e:
            fallos.append(str(e))
        except OSError as exc:
            fallos.append(f"INSTALACION_FALLIDA {aut}: {type(exc).__name__}: {exc}")
        except Exception as exc:  # noqa: BLE001 - JSON o calendario ilegibles, clave ausente…: ese par falla y los siguientes se procesan
            fallos.append(f"ERROR_INESPERADO {aut}: {type(exc).__name__}: {exc}")
    return hechos, fallos


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--items", nargs="+", required=True, help="aut:run, p. ej. aut02:47557396352")
    ap.add_argument("--trabajo", type=Path, required=True)
    a = ap.parse_args(argv)
    pares = []
    for it in a.items:
        aut, _, run = it.partition(":")
        if not re.fullmatch(r"aut[0-9]{2}:[0-9]+", it):  # ASCII estricto (isdigit() acepta dígitos Unicode)
            ap.error(f"elemento no válido: {it!r} (aut:run)")
        pares.append((aut, run))
    hechos, fallos = procesar(pares, a.trabajo)
    for r in hechos:
        print(f"VOTOS_AUT {r['aut']} run={r['run']} eleccion={r['eleccion']} procedencia={r['procedencia']} ok")
    for f in fallos:
        print(f"::error::{f}")
    return 1 if fallos else 0

if __name__ == "__main__":
    raise SystemExit(main())
