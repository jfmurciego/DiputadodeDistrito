#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Integridad (fixity) de R2, solo lectura: baja en streaming lo que los índices del repositorio dicen que R2 guarda y recalcula su sha256.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Verificación de integridad de R2 (fixity)
FECHA: 2026-12-18
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 (M-A9GOB-06): fichero nuevo.
MOTIVO: la auditoría (a9, H-A9GOB-14) halló 5.131 objetos y 35,1 GB en un solo bucket, sin ningún trabajo que descargue y recalcule el sha256 de lo
  guardado: el P74 diario lista tamaño y ETag (el ETag multiparte no es md5) y solo `podar_r2.py` verifica, y solo antes de borrar. Sin fixity, un objeto
  corrupto o desaparecido se descubre el día que hace falta. Y los objetos de «única copia» (`arc-p/m06/` sin copia en Release) no tienen respaldo.
QUÉ HACE: (1) lee los índices que atan clave de R2 y sha256: `motor/orchestracion/archivo_r2.json` (`artefactos`), `motor/orchestracion/fuentes_r2.json`
  (`fuentes` con clave y sha256) y `motor/configuracion/doble_vuelta_publicada.json` (informe fijado); dos índices que dan sha256 distinto a una misma
  clave se señalan; (2) elige qué verificar: `--modo muestra` = la cubeta de esta semana de un ciclo de `--ciclo` semanas (por hash de la clave, estable
  si el índice crece; tras `--ciclo` semanas seguidas se ha visto todo), `--modo completo` = todo, `--modo auto` = completo los días 1 a 7 del mes
  (el lunes de cada mes) y muestra el resto; (3) descarga cada objeto en streaming (`aws s3 cp s3://… -`, trozos de 1 MiB, nunca entero en memoria),
  recalcula sha256 y bytes y los compara con el índice; (4) lista los objetos de «única copia» con la regla de `clasificar_r2.py` (`arc-p/m06/` sin
  copia en Release anotada en `almacen_m06_r2.json`); (5) escribe el informe JSON (`--informe`) y anotaciones `::error::` por objeto.
SALIDA: 0 = todo lo verificado coincide; 1 = evidencia positiva de fallo (sha256 distinto = corrupto, objeto ausente, bytes distintos con sha256 igual,
  entrada del índice sin sha256 o dos índices en contradicción); 3 = hubo objetos que no se pudieron leer (red, permisos, tiempo) y ninguno falló con
  evidencia: NO se da por bueno; 2 = uso o configuración (falta R2_BUCKET/R2_ACCOUNT_ID, índice ilegible). El 1 manda sobre el 3.
SIMULAR: `--simular` no abre R2 ni la red: toma el listado del inventario versionado de T-760 (`--inventario`) y describe el plan (objetos y bytes de la muestra
  y del mes), las claves del índice que el inventario no tiene y los objetos de única copia (clave y bytes) con su total.
NO HACE: escribir, copiar, mover ni borrar en R2 (solo `list-objects-v2` y `s3 cp … -` hacia la salida estándar); guardar credenciales (las toma del
  entorno: R2_BUCKET, R2_ACCOUNT_ID y AWS_ACCESS_KEY_ID/AWS_SECRET_ACCESS_KEY que lee la CLI aws); decidir qué hacer con los objetos de única copia.
USO: python motor/herramientas/verificar_integridad_r2.py [--modo auto|muestra|completo] [--fecha AAAA-MM-DD] [--ciclo 4] [--hilos 4] [--informe RUTA.json]
     python motor/herramientas/verificar_integridad_r2.py --simular [--inventario RUTA.csv] [--modo …] [--fecha …]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Callable, Iterable, Iterator

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import clasificar_r2 as cl  # noqa: E402  (la regla de «única copia» es la del clasificador, no una copia)
import listar_r2  # noqa: E402

VERSION = "1.0.0"
ARCHIVO_R2 = "motor/orchestracion/archivo_r2.json"
FUENTES_R2 = "motor/orchestracion/fuentes_r2.json"
DOBLE_VUELTA = "motor/configuracion/doble_vuelta_publicada.json"
ALMACEN_M06 = "motor/orchestracion/almacen_m06_r2.json"
INVENTARIO_VERSIONADO = "archivo/docs/ESTUDIOS/T760_PODA_R2/inventario_r2_20261212.csv"
CICLO = 4                   # semanas: tras CICLO semanas seguidas la muestra ha cubierto todo
TROZO = 1024 * 1024         # bytes por lectura: el objeto nunca entra entero en memoria
HILOS = 4
REINTENTOS = 2              # solo ante error de lectura (red, tiempo); nunca ante sha256 distinto ni 404
ESPERAS_S = (5.0, 15.0)
TOPE_OBJETO_S = 900.0       # tiempo máximo de la descarga de UN objeto
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
AUSENTE_RE = re.compile(r"\b404\b|NoSuchKey|Not Found|does not exist", re.I)
ORIGEN = {"archivo": "archivo_r2.json", "fuentes": "fuentes_r2.json", "doble_vuelta": "doble_vuelta_publicada.json"}


class ObjetoAusente(Exception):
    """R2 contesta que la clave no existe (evidencia positiva)."""


class ErrorLectura(Exception):
    """No se pudo leer el objeto (red, permisos, tiempo): no prueba nada sobre su contenido."""


# ----------------------------------------------------------------------------------------------- índices
def _json(root: Path, rel: str) -> dict:
    try:
        return json.loads((root / rel).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError(f"INTEGRIDAD_R2_INDICE_ILEGIBLE {rel}: {exc}") from exc


def cargar_esperados(root: Path = ROOT) -> tuple[dict[str, dict], list[dict], list[dict]]:
    """Devuelve (esperados por clave, entradas sin sha256 válido, contradicciones entre índices).
    Cada esperado: {clave, sha256, bytes (None si el índice no lo declara), origen}."""
    esperados: dict[str, dict] = {}
    invalidos: list[dict] = []
    contradicciones: list[dict] = []

    def anotar(clave, sha, tam, origen):
        if not clave:
            return
        if not isinstance(sha, str) or not SHA256_RE.fullmatch(sha):
            invalidos.append({"clave": clave, "origen": origen, "motivo": "sha256 ausente o no válido en el índice"})
            return
        previo = esperados.get(clave)
        if previo and previo["sha256"] != sha:
            contradicciones.append({"clave": clave, "origenes": [previo["origen"], origen], "sha256": [previo["sha256"], sha]})
            return
        if previo:
            previo["bytes"] = previo["bytes"] if previo["bytes"] is not None else tam
            return
        esperados[clave] = {"clave": clave, "sha256": sha, "bytes": int(tam) if tam is not None else None, "origen": origen}

    for clave, e in (_json(root, ARCHIVO_R2).get("artefactos") or {}).items():
        anotar(clave, e.get("sha256"), e.get("tamano_bytes"), ORIGEN["archivo"])
    for e in (_json(root, FUENTES_R2).get("fuentes") or {}).values():
        if e.get("clave"):  # sin clave = nada que esperar en R2 (fuente aún sin subir)
            anotar(e["clave"], e.get("sha256"), e.get("bytes"), ORIGEN["fuentes"])
    dv = _json(root, DOBLE_VUELTA)
    for bloque in (dv, dv.get("autonomicas") or {}):
        if bloque.get("informe_clave"):
            anotar(bloque["informe_clave"], bloque.get("informe_sha256"), None, ORIGEN["doble_vuelta"])
    return esperados, invalidos, contradicciones


# ----------------------------------------------------------------------------------------------- selección
def numero_semana(hoy: date) -> int:
    """Semanas completas desde el lunes 1970-01-05: continuo entre años (la semana ISO 53 → 1 repetiría cubeta)."""
    return (hoy - date(1970, 1, 5)).days // 7


def cubeta(clave: str, ciclo: int) -> int:
    return int(hashlib.sha256(clave.encode("utf-8")).hexdigest()[:8], 16) % ciclo


def modo_efectivo(modo: str, hoy: date) -> str:
    if modo == "auto":
        return "completo" if hoy.day <= 7 else "muestra"
    return modo


def seleccionar(esperados: Iterable[dict], modo: str, hoy: date, ciclo: int = CICLO) -> list[dict]:
    """Objetos a verificar hoy, por clave. `muestra`: los de la cubeta de la semana; `completo`: todos."""
    modo = modo_efectivo(modo, hoy)
    todos = sorted(esperados, key=lambda e: e["clave"])
    if modo == "completo":
        return todos
    semana = numero_semana(hoy) % ciclo
    return [e for e in todos if cubeta(e["clave"], ciclo) == semana]


# ----------------------------------------------------------------------------------------------- clientes de R2
class ClienteAws:
    """R2 por la CLI `aws` (la que ya usa el repositorio): solo `list-objects-v2` y `s3 cp s3://… -`. Credenciales en el entorno."""

    def __init__(self, bucket: str, cuenta: str, *, popen=subprocess.Popen, tope_s: float = TOPE_OBJETO_S):
        self.bucket, self.endpoint, self.popen, self.tope_s = bucket, f"https://{cuenta}.r2.cloudflarestorage.com", popen, tope_s
        self.cuenta = cuenta

    def listar(self) -> list[dict]:
        try:
            filas = listar_r2.listar(self.bucket, self.cuenta)
        except (RuntimeError, ValueError, OSError) as exc:
            raise ErrorLectura(f"listado de R2: {exc}") from exc
        return [{"clave": str(o["Key"]), "bytes": int(o["Size"]), "mod": str(o["LastModified"]), "etag": str(o["ETag"])} for o in filas]

    def leer(self, clave: str) -> Iterator[bytes]:
        argv = ["aws", "s3", "cp", f"s3://{self.bucket}/{clave}", "-", "--endpoint-url", self.endpoint, "--only-show-errors",
                "--cli-connect-timeout", "20", "--cli-read-timeout", "60"]
        with tempfile.TemporaryFile() as err:
            try:
                proc = self.popen(argv, stdout=subprocess.PIPE, stderr=err, start_new_session=True)
            except FileNotFoundError:
                raise ErrorLectura("AWS_SIN_CLI: el runner no trae la CLI aws") from None
            agotado = threading.Event()

            def matar():
                agotado.set()
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    proc.kill()

            reloj = threading.Timer(self.tope_s, matar)
            reloj.start()
            try:
                while True:
                    trozo = proc.stdout.read(TROZO)
                    if not trozo:
                        break
                    yield trozo
                rc = proc.wait()
            finally:
                reloj.cancel()
                if proc.poll() is None:  # el consumidor abandonó la lectura
                    matar()
                    proc.wait()
                proc.stdout.close()
            if agotado.is_set():
                raise ErrorLectura(f"tiempo agotado ({self.tope_s:g} s) leyendo {clave}")
            if rc != 0:
                err.seek(0)
                texto = err.read().decode("utf-8", "replace").strip()[:300]
                if AUSENTE_RE.search(texto):
                    raise ObjetoAusente(clave)
                raise ErrorLectura(f"aws s3 cp rc={rc}: {texto}")


class ClienteInventario:
    """Solo para `--simular`: lista un inventario CSV de `listar_r2.py --inventario` y no lee nada."""

    def __init__(self, ruta: Path):
        self.filas = cl.leer_inventario(ruta)

    def listar(self) -> list[dict]:
        return self.filas


# ----------------------------------------------------------------------------------------------- verificación
def verificar_objeto(esperado: dict, cliente, reintentos: int = REINTENTOS, dormir: Callable[[float], None] = time.sleep) -> dict:
    """Una fila de resultado: estado ok | corrupto | ausente | tamano_distinto | error_lectura."""
    base = {"clave": esperado["clave"], "origen": esperado["origen"]}
    ultimo = ""
    for intento in range(reintentos + 1):
        h, n = hashlib.sha256(), 0
        try:
            for trozo in cliente.leer(esperado["clave"]):
                h.update(trozo)
                n += len(trozo)
        except ObjetoAusente:
            return {**base, "estado": "ausente"}
        except Exception as exc:  # ErrorLectura o un fallo inesperado: no prueba nada sobre el objeto, nunca un falso correcto
            ultimo = (str(exc) if isinstance(exc, ErrorLectura) else f"{type(exc).__name__}: {exc}")[:300]
            if intento < reintentos:
                dormir(ESPERAS_S[min(intento, len(ESPERAS_S) - 1)])
            continue
        digest = h.hexdigest()
        if digest != esperado["sha256"]:
            return {**base, "estado": "corrupto", "sha256_esperado": esperado["sha256"], "sha256_calculado": digest,
                    "bytes_esperados": esperado["bytes"], "bytes_leidos": n}
        if esperado["bytes"] is not None and n != esperado["bytes"]:
            return {**base, "estado": "tamano_distinto", "bytes_esperados": esperado["bytes"], "bytes_leidos": n}
        return {**base, "estado": "ok", "bytes_leidos": n}
    return {**base, "estado": "error_lectura", "motivo": ultimo}


def verificar(seleccion: list[dict], cliente, hilos: int = HILOS, reintentos: int = REINTENTOS,
              dormir: Callable[[float], None] = time.sleep) -> list[dict]:
    with ThreadPoolExecutor(max_workers=max(1, hilos)) as pool:
        filas = list(pool.map(lambda e: verificar_objeto(e, cliente, reintentos, dormir), seleccion))
    return sorted(filas, key=lambda f: f["clave"])


# ----------------------------------------------------------------------------------------------- única copia
def unica_copia(inventario: list[dict], almacen: dict) -> dict:
    """Objetos de `arc-p/m06/` sin copia en Release del mismo tamaño y con sha256 (la regla `m06_unica` de clasificar_r2.py)."""
    filas = cl.clasificar(inventario, set(), set(), set(), almacen, datetime.now(timezone.utc), 14)
    objs = sorted(({"clave": f["clave"], "bytes": f["bytes"]} for f in filas if f["regla"] == "m06_unica"), key=lambda o: o["clave"])
    return {"objetos": len(objs), "bytes": sum(o["bytes"] for o in objs), "claves": objs}


def gb(b: int) -> str:
    return f"{b / 10**9:.3f}".replace(".", ",") + " GB"


def miles(n: int) -> str:
    return f"{n:,}".replace(",", ".")


# ----------------------------------------------------------------------------------------------- orquestación
def resumir(filas: list[dict]) -> dict:
    por = {e: [f for f in filas if f["estado"] == e] for e in ("ok", "corrupto", "ausente", "tamano_distinto", "error_lectura")}
    return {"ok": len(por["ok"]), "bytes_leidos": sum(f.get("bytes_leidos", 0) for f in filas),
            "corruptos": por["corrupto"], "ausentes": por["ausente"], "tamano_distinto": por["tamano_distinto"], "errores_lectura": por["error_lectura"]}


def codigo_salida(r: dict) -> int:
    if r["corruptos"] or r["ausentes"] or r["tamano_distinto"] or r["indice_invalido"] or r["contradicciones"]:
        return 1
    return 3 if r["errores_lectura"] else 0


def anotaciones(r: dict) -> list[str]:
    out = [f"::error::INTEGRIDAD_R2_CORRUPTO {f['clave']} ({f['origen']}): sha256 {f['sha256_calculado']} != índice {f['sha256_esperado']} "
           f"({f['bytes_leidos']} bytes leídos)" for f in r["corruptos"]]
    out += [f"::error::INTEGRIDAD_R2_AUSENTE {f['clave']} ({f['origen']}): el índice la da y R2 no la tiene" for f in r["ausentes"]]
    out += [f"::error::INTEGRIDAD_R2_TAMANO {f['clave']} ({f['origen']}): sha256 igual pero {f['bytes_leidos']} bytes y el índice dice {f['bytes_esperados']}"
            for f in r["tamano_distinto"]]
    out += [f"::error::INTEGRIDAD_R2_INDICE {f['clave']} ({f['origen']}): {f['motivo']}" for f in r["indice_invalido"]]
    out += [f"::error::INTEGRIDAD_R2_CONTRADICCION {f['clave']}: {' y '.join(f['origenes'])} dan sha256 distinto" for f in r["contradicciones"]]
    out += [f"::error::INTEGRIDAD_R2_SIN_LEER {f['clave']} ({f['origen']}): {f['motivo']}" for f in r["errores_lectura"]]
    return out


def ejecutar(root: Path, cliente, *, modo: str, hoy: date, ciclo: int, hilos: int, reintentos: int,
             dormir: Callable[[float], None] = time.sleep) -> dict:
    esperados, invalidos, contradicciones = cargar_esperados(root)
    seleccion = seleccionar(esperados.values(), modo, hoy, ciclo)
    r = {"version": VERSION, "fecha": hoy.isoformat(), "modo": modo_efectivo(modo, hoy), "semana": numero_semana(hoy), "ciclo": ciclo,
         "esperados_total": len(esperados), "seleccionados": len(seleccion), "indice_invalido": invalidos, "contradicciones": contradicciones}
    r.update(resumir(verificar(seleccion, cliente, hilos, reintentos, dormir)))
    try:
        alm = _json(root, ALMACEN_M06)
        r["unica_copia"] = unica_copia(cliente.listar(), alm)
    except (ErrorLectura, RuntimeError) as exc:
        r["errores_lectura"].append({"clave": "(listado de R2)", "origen": "unica_copia", "motivo": str(exc)[:300], "estado": "error_lectura"})
    return r


def simular(root: Path, inventario: Path, *, modo: str, hoy: date, ciclo: int, salida=print) -> int:
    esperados, invalidos, contradicciones = cargar_esperados(root)
    inv = ClienteInventario(inventario).listar()
    tam_inv = {o["clave"]: o["bytes"] for o in inv}
    peso = lambda es: sum(e["bytes"] if e["bytes"] is not None else tam_inv.get(e["clave"], 0) for e in es)  # noqa: E731
    efectivo = modo_efectivo(modo, hoy)
    muestra, todo = seleccionar(esperados.values(), "muestra", hoy, ciclo), seleccionar(esperados.values(), "completo", hoy, ciclo)
    por_origen = {o: sum(1 for e in esperados.values() if e["origen"] == o) for o in ORIGEN.values()}
    salida(f"SIMULAR (sin R2 ni red): inventario {inventario} con {miles(len(inv))} objetos, {gb(sum(o['bytes'] for o in inv))}.")
    salida("Índices: " + " · ".join(f"{o} {n}" for o, n in por_origen.items()) + f" → {miles(len(esperados))} objetos esperados, {gb(peso(todo))}.")
    salida(f"Plan {hoy.isoformat()} (modo {modo} → {efectivo}, semana {numero_semana(hoy)}, ciclo {ciclo}): "
           f"muestra de la semana {miles(len(muestra))} objetos, {gb(peso(muestra))}; mes completo {miles(len(todo))} objetos, {gb(peso(todo))}.")
    sin_objeto = sorted(c for c in esperados if c not in tam_inv)
    dist = sorted(c for c, e in esperados.items() if c in tam_inv and e["bytes"] is not None and e["bytes"] != tam_inv[c])
    salida(f"Claves del índice sin objeto en el inventario: {len(sin_objeto)}" + "".join(f"\n  - {c}" for c in sin_objeto)
           + f"\nClaves con bytes distintos de los del inventario (puede ser posterior al inventario): {len(dist)}" + "".join(f"\n  - {c}" for c in dist))
    uc = unica_copia(inv, _json(root, ALMACEN_M06))
    salida(f"ÚNICA COPIA (arc-p/m06/ sin copia en Release): {uc['objetos']} objetos, {miles(uc['bytes'])} bytes ({gb(uc['bytes'])}).")
    for o in uc["claves"]:
        salida(f"  {o['bytes']:>12}  {o['clave']}")
    if invalidos or contradicciones:
        salida(f"AVISO: {len(invalidos)} entradas sin sha256 válido y {len(contradicciones)} contradicciones entre índices.")
    return 0


def main(argv: list[str] | None = None, *, cliente=None, root: Path = ROOT, dormir: Callable[[float], None] = time.sleep) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--modo", choices=("auto", "muestra", "completo"), default="auto")
    ap.add_argument("--fecha", help="AAAA-MM-DD de referencia (por defecto, hoy en UTC)")
    ap.add_argument("--ciclo", type=int, default=CICLO)
    ap.add_argument("--hilos", type=int, default=HILOS)
    ap.add_argument("--reintentos", type=int, default=REINTENTOS)
    ap.add_argument("--informe", type=Path, help="JSON con el resultado completo")
    ap.add_argument("--simular", action="store_true", help="sin R2 ni red: plan y objetos de única copia desde el inventario versionado")
    ap.add_argument("--inventario", type=Path, help="CSV de listar_r2.py --inventario para --simular (por defecto el de T-760)")
    a = ap.parse_args(argv)
    if a.ciclo < 1 or a.hilos < 1 or a.reintentos < 0:
        print("::error::INTEGRIDAD_R2_USO: --ciclo y --hilos deben ser ≥ 1 y --reintentos ≥ 0", file=sys.stderr)
        return 2
    try:
        hoy = date.fromisoformat(a.fecha) if a.fecha else datetime.now(timezone.utc).date()
    except ValueError:
        print(f"::error::INTEGRIDAD_R2_USO: --fecha {a.fecha!r} no es AAAA-MM-DD", file=sys.stderr)
        return 2
    try:
        if a.simular:
            return simular(root, a.inventario or (root / INVENTARIO_VERSIONADO), modo=a.modo, hoy=hoy, ciclo=a.ciclo)
        if cliente is None:
            falta = [v for v in ("R2_BUCKET", "R2_ACCOUNT_ID") if not os.environ.get(v)]
            if falta:
                print(f"::error::INTEGRIDAD_R2_SIN_CREDENCIALES: faltan {', '.join(falta)} en el entorno (y AWS_ACCESS_KEY_ID/AWS_SECRET_ACCESS_KEY para la CLI)", file=sys.stderr)
                return 2
            cliente = ClienteAws(os.environ["R2_BUCKET"], os.environ["R2_ACCOUNT_ID"])
        r = ejecutar(root, cliente, modo=a.modo, hoy=hoy, ciclo=a.ciclo, hilos=a.hilos, reintentos=a.reintentos, dormir=dormir)
    except (RuntimeError, OSError, ValueError) as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return 2
    rc = codigo_salida(r)
    r["salida"] = rc
    if a.informe:
        a.informe.parent.mkdir(parents=True, exist_ok=True)
        a.informe.write_text(json.dumps(r, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Integridad de R2 ({r['modo']}, semana {r['semana']}, ciclo {r['ciclo']}): {r['seleccionados']} de {r['esperados_total']} objetos del índice; "
          f"{r['ok']} correctos, {len(r['corruptos'])} corruptos, {len(r['ausentes'])} ausentes, {len(r['tamano_distinto'])} con bytes distintos, "
          f"{len(r['errores_lectura'])} sin poder leer; {miles(r['bytes_leidos'])} bytes leídos.")
    uc = r.get("unica_copia")
    if uc:
        print(f"Única copia (arc-p/m06/ sin copia en Release): {uc['objetos']} objetos, {miles(uc['bytes'])} bytes ({gb(uc['bytes'])}).")
    for linea in anotaciones(r):
        print(linea)
    return rc


if __name__ == "__main__":
    sys.exit(main())
