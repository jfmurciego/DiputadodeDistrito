#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Respaldo de R2 para la descarga de P40 Publicación cuando el run vigente ya caducó en Actions (T-709).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.1
CAMBIOS: 1.1.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
NOMBRE DE VERSIÓN: Respaldo de R2 de P40 Publicación
FECHA: 2026-12-07
ESTADO: candidato
ANTERIOR: archivo/legacy/herramientas/p40_respaldo_r2_v1.0.0_20261204.py
CAMBIOS 1.1.0: T-733: `--campana <espacio>` para la descarga de una campaña (`<run>:<espacio>`): si el `ddd-state-<run>-M06-<espacio>` caducó
  en Actions (la API lo da por nombre: 404/410 del run, ninguno con ese nombre o todos caducados), restaura `ddd-minimo-<run>-M06-<espacio>`
  de `motor/orchestracion/archivo_r2.json` y lo comprueba entero antes de escribir nada: sha256 del índice; territorio y `artefacto_origen` del índice;
  `sha256_estado_original` igual en el índice, en MANIFEST_MINIMO y en el `artifact_digest` del manifiesto de la campaña en git
  (`motor/territorios/<t>/evidencia/ejecuciones_completas/<run>.json`); los miembros del ZIP son exactamente los de MANIFEST_MINIMO y cada sha256
  coincide. Deja `estado/` en `ddd-state-<run>-M06-<espacio>/` y la auditoría (`extra/.ddd-m06-audit/`, la que sube P20) en
  `ddd-audit-<run>-<espacio>/`, las mismas carpetas que deja `gh run download`. Sin M08: solo el mapa. Cualquier desajuste: rc 44
  P40_PRODUCTO_CADUCADO y la raíz vacía. Sin `--campana`, idéntico a la 1.0.0.
CAMBIOS 1.0.0: fichero nuevo (T-709).
MOTIVO: la P40 de Ceuta y Melilla (run 47074766323) dio LOTE_RECHAZADO: el resolver elige la última 00 con la puerta 04 en verde
  (43755466122 y 43755885850, de hace semanas) y sus artefactos de Actions habían caducado (404). El producto sigue archivado en R2
  (`ddd-minimo-<run>-M08`, D-179) y la descarga no lo miraba si fallaba la completa.
QUÉ HACE: `p40_respaldo_r2.py <run> <raíz> [--root .]` (o `--territorio <run>`: imprime el territorio). (1) Comprueba por la API (sin descargar) que el run caducó: 404/410 al listar sus
  artefactos o ninguno vivo; en otro caso (artefactos vivos, 5xx, red) sale 75 sin tocar nada: no es una caducidad y el llamador conserva
  su error de siempre. (2) Si caducó, busca `ddd-minimo-<run>-M08` en `motor/orchestracion/archivo_r2.json`, lo baja de R2, verifica su sha256 contra
  ese registro y lo extrae en `<raíz>/ddd-state-<run>-M08/` (`restaurar_estado_r2.restaurar`). Que el paquete traiga lo que leen los pasos siguientes
  lo decide `lista_completa` del workflow, la misma que con Actions (una sola definición; no hay lista aparte para R2). (3) Si no está en R2 o no se puede usar, PARA con
  `::error::P40_PRODUCTO_CADUCADO` (nombra territorio y run, rc 44): nunca elige otro run en silencio.
  Con `--campana <espacio>` (T-733), lo mismo para el M06 de un territorio de campaña: ver CAMBIOS 1.1.0.
SALIDAS: 0 restaurado; 44 P40_PRODUCTO_CADUCADO; 75 el run no está caducado (o no se pudo saber).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import restaurar_estado_r2 as r2  # noqa: E402
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)

RC_CADUCADO = 44
RC_NO_CADUCADO = 75


def consultar_artefactos(run: str, nombre: str | None = None) -> tuple[int, list[dict]]:
    """(código HTTP, artefactos) de `actions/runs/<run>/artifacts` (con `nombre`, solo los de ese nombre) con `gh api`; código 0 = fallo de red o de la herramienta."""
    repo = os.environ.get("GITHUB_REPOSITORY", "jfmurciego/DiputadodeDistrito")
    filtro = f"name={quote(nombre, safe='')}&" if nombre else ""
    p = subprocess.run(["gh", "api", f"repos/{repo}/actions/runs/{run}/artifacts?{filtro}per_page=100"], capture_output=True, text=True)
    if p.returncode == 0:
        try:
            return 200, list(json.loads(p.stdout).get("artifacts") or [])
        except (ValueError, AttributeError):
            return 0, []
    for codigo in (404, 410):
        if f"HTTP {codigo}" in p.stderr:
            return codigo, []
    return 0, []


def caducado(run: str, consulta=consultar_artefactos) -> bool:
    codigo, arts = consulta(run)
    if codigo in (404, 410):
        return True
    return codigo == 200 and all(a.get("expired") for a in arts)  # sin artefactos o todos caducados; con alguno vivo, no


def territorio(root: Path, run: str) -> str:
    """Territorio del run: su registro durable en git; si no, el del archivo de R2; si no, `desconocido`."""
    for p in sorted((raiz_motor(root) / "territorios").glob(f"*/evidencia/ejecuciones_completas/{run}.json")):
        return p.parents[2].name
    man = raiz_motor(root) / "orchestracion" / "archivo_r2.json"
    try:
        for e in json.loads(man.read_text(encoding="utf-8")).get("artefactos", {}).values():
            if str(e.get("run_id")) == str(run) and e.get("territorio"):
                return str(e["territorio"])
    except (OSError, ValueError):
        pass
    return "desconocido"


def _parar(t: str, run: str, motivo: str) -> int:
    print(f"::error::P40_PRODUCTO_CADUCADO: {t}: el run {run} caducó en Actions y {motivo}; no se elige otro run", file=sys.stderr)
    return RC_CADUCADO


def respaldar(run: str, destino: Path, root: Path = ROOT, consulta=consultar_artefactos, cp=r2.fuente_r2._cp,
              manifiesto: Path | None = None) -> int:
    t = territorio(root, run)
    if not caducado(run, consulta):
        print(f"P40_RESPALDO_R2: {t}: el run {run} no figura como caducado en Actions; no se usa R2", file=sys.stderr)
        return RC_NO_CADUCADO
    man = manifiesto or raiz_motor(root) / "orchestracion" / "archivo_r2.json"
    datos = json.loads(man.read_text(encoding="utf-8")) if man.is_file() else {}
    if r2.buscar(run, "M08", datos) is None:
        return _parar(t, run, f"no hay ddd-minimo-{run}-M08 en R2 (motor/orchestracion/archivo_r2.json)")
    rc = r2.restaurar(run, destino, estados=("M08",), manifiesto=man, cp=cp)
    if rc != 0:
        return _parar(t, run, f"el respaldo de R2 no se pudo usar (restaurar_estado_r2 rc={rc}; motivo en las líneas anteriores)")
    print(f"P40_RESPALDO_R2: {t}: run {run} restaurado desde R2 (ddd-minimo-{run}-M08, sha256 verificado)")
    return 0


# --- T-733: M06 de un territorio de campaña -------------------------------------------------------

AUDITORIA_EXTRA = ".ddd-m06-audit"  # `--extra .ddd-m06-audit` del paso «Archivo en origen» de P20: la auditoría del M06


def caducado_artefacto(run: str, nombre: str, consulta=consultar_artefactos) -> bool:
    """El artefacto `nombre` del run ya no está en Actions (el run compartido de la campaña puede tener otros vivos)."""
    codigo, arts = consulta(run, nombre)
    if codigo in (404, 410):
        return True
    return codigo == 200 and all(a.get("expired") for a in arts if a.get("name", nombre) == nombre)


def _sha(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def _comprobar_minimo(zip_: Path, run: str, ns: str, e: dict, digest_git: str) -> tuple[dict[str, bytes] | None, str]:
    """(miembros {ruta: bytes}, '') si el paquete es íntegro y es el del run y espacio; (None, motivo) si no."""
    origen = f"ddd-state-{run}-M06-{ns}"
    try:
        with zipfile.ZipFile(zip_) as z:
            nombres = [i.filename for i in z.infolist() if not i.is_dir()]
            if len(nombres) != len(set(nombres)):
                return None, "el ZIP repite rutas"
            datos = {n: z.read(n) for n in nombres}
    except (zipfile.BadZipFile, OSError) as exc:
        return None, f"el ZIP no se puede leer ({exc})"
    try:
        man = json.loads(datos.pop("MANIFEST_MINIMO.json"))
    except (KeyError, ValueError):
        return None, "sin MANIFEST_MINIMO.json legible"
    if not isinstance(man, dict) or not isinstance(man.get("ficheros"), dict):
        return None, "MANIFEST_MINIMO sin `ficheros`"
    if man.get("artefacto_origen") != origen or str(man.get("run_id")) != str(run):
        return None, f"MANIFEST_MINIMO es de {man.get('artefacto_origen')} (run {man.get('run_id')}), no de {origen}"
    if not (man.get("sha256_estado_original") == e.get("sha256_estado_original") == digest_git):
        return None, ("sha256 del estado original distinto entre MANIFEST_MINIMO, el índice y el manifiesto de la campaña en git "
                      f"({man.get('sha256_estado_original')} / {e.get('sha256_estado_original')} / {digest_git or 'ausente'})")
    if set(datos) != set(man["ficheros"]):
        return None, f"los ficheros del ZIP no son los de MANIFEST_MINIMO (sobran {sorted(set(datos) - set(man['ficheros']))[:3]}, faltan {sorted(set(man['ficheros']) - set(datos))[:3]})"
    for ruta, b in datos.items():
        p = PurePosixPath(ruta)
        if p.is_absolute() or ".." in p.parts or len(p.parts) < 2:
            return None, f"ruta no admitida en el ZIP: {ruta}"
        if _sha(b) != man["ficheros"][ruta]:
            return None, f"sha256 de {ruta} distinto del de MANIFEST_MINIMO"
    return datos, ""


def respaldar_campana(run: str, ns: str, destino: Path, root: Path = ROOT, consulta=consultar_artefactos, cp=r2.fuente_r2._cp,
                      manifiesto: Path | None = None) -> int:
    t = ns.rsplit("--", 1)[-1]
    origen = f"ddd-state-{run}-M06-{ns}"
    if not caducado_artefacto(run, origen, consulta):
        print(f"P40_RESPALDO_R2: {t}: {origen} no figura como caducado en Actions; no se usa R2", file=sys.stderr)
        return RC_NO_CADUCADO
    man = manifiesto or raiz_motor(root) / "orchestracion" / "archivo_r2.json"
    try:
        indice = json.loads(man.read_text(encoding="utf-8")) if man.is_file() else {}
    except ValueError:
        indice = {}
    hallado = r2.buscar(run, f"M06-{ns}", indice)
    if hallado is None:
        return _parar(t, run, f"no hay ddd-minimo-{run}-M06-{ns} en R2 (motor/orchestracion/archivo_r2.json)")
    clave, e = hallado
    if e.get("territorio") != t or e.get("artefacto_origen") != origen:
        return _parar(t, run, f"la entrada {clave} del índice es de {e.get('territorio')}/{e.get('artefacto_origen')}, no de {t}/{origen}")
    git = raiz_motor(root) / "territorios" / t / "evidencia" / "ejecuciones_completas" / f"{run}.json"
    try:
        fases = json.loads(git.read_text(encoding="utf-8")).get("phases") or []
        digests = {str(f.get("artifact_digest") or "") for f in fases if isinstance(f, dict) and f.get("artifact") == origen}
    except (OSError, ValueError, AttributeError):
        digests = set()
    digest_git = next(iter(digests)).removeprefix("sha256:") if len(digests) == 1 else ""
    bucket = os.environ.get("R2_BUCKET")
    if not bucket or not os.environ.get("R2_ACCOUNT_ID"):
        return _parar(t, run, "faltan R2_BUCKET/R2_ACCOUNT_ID para bajar el mínimo de R2")
    with tempfile.TemporaryDirectory() as td:
        zip_ = Path(td) / "minimo.zip"
        try:
            clave = r2.fuente_r2.cp_primera(cp, bucket, r2.fuente_r2.claves({**e, "clave": clave}), str(zip_))
        except Exception as exc:  # noqa: BLE001 - sin objeto o sin red
            return _parar(t, run, f"el mínimo {clave} no se pudo bajar de R2 ({exc})")
        real = r2.fuente_r2.sha256(zip_)
        if real != e.get("sha256"):
            return _parar(t, run, f"el sha256 de {clave} ({real}) no es el del índice ({e.get('sha256')})")
        datos, motivo = _comprobar_minimo(zip_, run, ns, e, digest_git)
    if datos is None:
        return _parar(t, run, f"el mínimo {clave} no cuadra: {motivo}")
    destinos = {"estado": Path(destino) / origen, f"extra/{AUDITORIA_EXTRA}": Path(destino) / f"ddd-audit-{run}-{ns}"}
    n = 0
    for ruta, b in sorted(datos.items()):
        for pref, base in destinos.items():
            if ruta.startswith(pref + "/"):
                f = base.joinpath(*PurePosixPath(ruta[len(pref) + 1:]).parts)
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(b)
                n += 1
    if not (Path(destino) / origen).is_dir():
        shutil.rmtree(destino, ignore_errors=True)
        Path(destino).mkdir(parents=True, exist_ok=True)
        return _parar(t, run, f"el mínimo {clave} no trae estado/")
    print(f"P40_RESPALDO_R2: {t}: {origen} restaurado desde R2 ({clave}, sha256 del índice, MANIFEST_MINIMO y digest de git verificados; {n} ficheros; solo el mapa)")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("run")
    ap.add_argument("destino", nargs="?")
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--territorio", action="store_true", help="solo imprime el territorio del run")
    ap.add_argument("--campana", metavar="ESPACIO", help="T-733: M06 del territorio de campaña `campaign-<run>-<i>--<hueco>--<territorio>`")
    a = ap.parse_args(argv)
    if a.territorio:
        print(territorio(Path(a.root), str(a.run)))
        return 0
    if not a.destino:
        ap.error("falta <raíz>")
    if a.campana:
        return respaldar_campana(str(a.run), a.campana, Path(a.destino), Path(a.root))
    return respaldar(str(a.run), Path(a.destino), Path(a.root))


if __name__ == "__main__":
    raise SystemExit(main())
