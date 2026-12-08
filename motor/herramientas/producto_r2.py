#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Producto territorial en R2 con identidad canónica (T-598b, D-256): P10, P20, P30 y la cadena de P00 sin artefactos de Actions.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.2
CAMBIOS: 1.0.2 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
NOMBRE DE VERSIÓN: Producto territorial en R2
FECHA: 2026-12-07
ESTADO: candidato
ANTERIOR: archivo/legacy/herramientas/producto_r2_v1.0.0_20261202.py (fichero nuevo)
CAMBIOS: 1.0.1 (T-739): `conservar` copia con `s3api copy-object` (una parte) y los metadatos explícitos, y `CONSERVAR_COPIA_DISTINTA` nombra el campo que difiere (identidad / ContentLength). 1.0.0: fichero nuevo.
MOTIVO: D-233/D-242/D-253 y D-256. La puerta 02 certificaba el producto por el digest del ZIP de Actions; sin artefacto no había
  identidad. D-256 (propietario vía Planificador, 02-12): la identidad es el sha256 de un ÍNDICE CANÓNICO (una línea
  «<sha256>  <ruta>» por fichero, ordenada por ruta en bytes UTF-8, con «\\n» final); no depende de la compresión ni del orden del
  tar, y se escribe en R2 al generarse el producto.
QUÉ HACE:
  `identidad DIR`: imprime la identidad de un directorio (en seco: no usa la red).
  `subir --nombre N --dir D` (o `--base B RUTA…`): empaqueta en tar.gz, sube `ci-productos/territorial/<run>/<N>.tar.gz` con el
    metadato `identidad` y su índice al lado (`.indice`), comprueba con `head-object` e imprime `PRODUCTO_R2 clave=… identidad=…`.
    Sin el intento en la clave (como T-598a): repetir un job pisa su propio producto. Escribe `identidad` y `clave` en GITHUB_OUTPUT.
  `bajar --nombre N --destino D [--run R] [--identidad X] [--respaldo-actions]`: baja el tar.gz y su índice, comprueba que el índice
    es el de la identidad del metadato (y de `--identidad`), lo extrae y vuelve a calcular el índice de lo extraído: si algo no
    coincide, sale con 45 y no deja nada usable. Si la clave no existe: con `--identidad`, la copia de `conservar`
    (`arc-p/m06/<N>_<id12>.tar.gz`); con `--respaldo-actions`, el artefacto de Actions de un run anterior a T-598b
    (`descargar_artefacto`, solo lectura; su identidad se calcula igual sobre lo extraído). Ausente en todos = 44.
    Escribe `identidad` y `origen` (r2, conservado o actions) en GITHUB_OUTPUT.
  `bajar --prefijo P --destino D [--run R]`: todos los productos del run cuyo nombre empieza por P, cada uno en `D/<nombre>/`.
  `subir --fijo F` / `bajar --fijo F`: lo que se lee «el último» sin saber el run (snapshot de EleccionesDB, hoja de imágenes para
    reanudar): el producto, inmutable, en `ci-productos/fijos/<F>/<identidad>.tar.gz` y el puntero `ci-productos/fijos/<F>.json`
    (un solo objeto, escrito al final); misma identidad y comprobaciones. Tras mover el puntero quedan como mucho dos copias (la
    nueva y la anterior): el resto de `fijos/<F>/` de más de 60 minutos se borra (tope de R2), releyendo antes el puntero.
  `subir` no reescribe una clave que ya tiene esa identidad; `--meta clave=valor` añade metadatos (p. ej. el territorio).
  `existe --nombre N [--run R] [--identidad X] [--ficha]`: 0 e imprime la identidad si está en R2 (con `--identidad`, también la
    copia conservada; con `--ficha`, un JSON con la forma de un
    artefacto de la API de Actions: `id` = los 13 primeros hex de la identidad, `digest` = «sha256:<identidad>», `size_in_bytes`,
    `expired: false`, `workflow_run_id`); 44 si no.
  `conservar --estado N --auditoria M`: copia en R2 (sin bajar) el estado y la auditoría de este run a `arc-p/m06/<N>_<id12>.tar.gz`
    con su índice y deja el manifiesto `arc-p/m06/<N>_<id12>.json` que ata los dos (con las claves `artifact_name` y `sha256` del
    manifiesto 1.0, que lee localizar_artefacto_durable) (sustituye la lectura de Actions del job
    `conservar` de la cadena, T-628).
CÓDIGOS: 0 bien; 2 configuración (sin claves de R2, sin CLI aws, nombre inválido); 44 ausente; 45 identidad distinta; 75 cuota de
  Actions (transitorio, solo en el respaldo); 1 otro fallo.
CLAVES DE ENTORNO: AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, R2_ACCOUNT_ID, R2_BUCKET (las del repositorio, D-242), GITHUB_RUN_ID;
  GH_TOKEN y GITHUB_REPOSITORY solo para `--respaldo-actions`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "motor") not in sys.path:
    sys.path.insert(0, str(ROOT / "motor"))
from herramientas.producto_ci_r2 import ProductoError, _aws, _config, _extraer, _resumen, sha256_de  # noqa: E402

RAIZ = "ci-productos/territorial"
RAIZ_FIJOS = "ci-productos/fijos"
PREFIJO_CONSERVADO = "arc-p/m06/"
SCHEMA_CONSERVADO = "ddd.producto-conservado/2.0"
AUSENTE, DISTINTA, CONFIG, CUOTA = 44, 45, 2, 75
_NOMBRE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_HEX = re.compile(r"^[0-9a-f]{64}$")


# ---------------------------------------------------------------- identidad (sin red)

def ficheros(raiz: Path, rutas: list[str] | None = None) -> list[str]:
    """Rutas relativas (posix) de todos los ficheros bajo `raiz` (o bajo cada `rutas`, relativas a ella). Sin enlaces."""
    raiz = Path(raiz)
    salida: set[str] = set()
    bases = [raiz / r for r in rutas] if rutas else [raiz]
    for b in bases:
        if b.is_symlink():
            raise ProductoError(1, f"PRODUCTO_ENLACE: {b} es un enlace simbólico; no se admite")
        if b.is_file():
            salida.add(b.relative_to(raiz).as_posix())
            continue
        for d, subdirs, fs in os.walk(b):
            for n in list(subdirs) + fs:
                p = Path(d) / n
                if p.is_symlink():
                    raise ProductoError(1, f"PRODUCTO_ENLACE: {p} es un enlace simbólico; no se admite")
            for n in fs:
                salida.add((Path(d) / n).relative_to(raiz).as_posix())
    return sorted(salida, key=lambda r: r.encode("utf-8"))


def indice(raiz: Path, rutas: list[str] | None = None) -> str:
    """Índice canónico: «<sha256>  <ruta>\\n» por fichero, ordenado por la ruta en bytes UTF-8."""
    raiz = Path(raiz)
    lineas = []
    for r in ficheros(raiz, rutas):
        if "\n" in r or "\r" in r:
            raise ProductoError(1, f"PRODUCTO_RUTA_INVALIDA: salto de línea en {r!r}")
        lineas.append(f"{sha256_de(raiz / r)}  {r}\n")
    return "".join(lineas)


def identidad_de_indice(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def identidad(raiz: Path, rutas: list[str] | None = None) -> str:
    return identidad_de_indice(indice(raiz, rutas))


def id_producto(ident: str) -> int:
    """Id numérico del producto en R2 (los manifiestos y recibos exigen `artifact_id` > 0): los 13 primeros hex de la identidad
    (52 bits: exacto en jq y JSON). Depende solo del contenido; dos productos distintos no comparten identidad."""
    return int(normalizar(ident)[:13], 16) or 1


def normalizar(valor: str | None) -> str:
    v = (valor or "").strip().lower().removeprefix("sha256:")
    if v and not _HEX.match(v):
        raise ProductoError(CONFIG, f"PRODUCTO_IDENTIDAD_INVALIDA: {valor!r}")
    return v


# ---------------------------------------------------------------- claves

def clave(run: str, nombre: str) -> str:
    if not _NOMBRE.match(nombre or "") or ".." in nombre:
        raise ProductoError(CONFIG, f"PRODUCTO_NOMBRE_INVALIDO: {nombre!r}")
    if not re.fullmatch(r"[0-9]+", str(run or "")):
        raise ProductoError(CONFIG, f"PRODUCTO_RUN_INVALIDO: {run!r}")
    return f"{RAIZ}/{run}/{nombre}.tar.gz"


def clave_fija(nombre: str) -> str:
    """Puntero de un producto sin run propio que se lee «el último» (snapshot de EleccionesDB, hoja de imágenes para reanudar):
    `fijos/<F>.json` = {"identidad", "clave"}; el producto está en `fijos/<F>/<identidad>.tar.gz`, que no se reescribe."""
    clave("0", nombre)  # valida el nombre
    return f"{RAIZ_FIJOS}/{nombre}.json"


def _clave_de(args) -> str:
    return clave_fija(args.fijo) if getattr(args, "fijo", None) else clave(_run(args), args.nombre)


def clave_conservada(nombre: str, ident: str) -> str:
    clave("0", nombre)  # valida el nombre
    return f"{PREFIJO_CONSERVADO}{nombre}_{ident[:12]}.tar.gz"


def _run(args) -> str:
    run = str(args.run or os.environ.get("GITHUB_RUN_ID", ""))
    if not run:
        raise ProductoError(CONFIG, "PRODUCTO_SIN_RUN: falta --run o GITHUB_RUN_ID")
    return run


def _salida(**valores: str) -> None:
    destino = os.environ.get("GITHUB_OUTPUT")
    if destino:
        with open(destino, "a", encoding="utf-8") as f:
            for k, v in valores.items():
                f.write(f"{k}={v}\n")


# ---------------------------------------------------------------- R2

def _cabecera(cfg: dict, k: str) -> dict | None:
    """Metadatos del objeto, o None si no existe. Cualquier otro error de R2 se propaga."""
    p = _aws(["s3api", "head-object", "--bucket", cfg["bucket"], "--key", k], cfg, check=False)
    if p.returncode == 0:
        return json.loads(p.stdout or "{}")
    err = (p.stderr or "")
    if "404" in err or "Not Found" in err or "NoSuchKey" in err:
        return None
    raise ProductoError(1, f"PRODUCTO_R2_FALLO: head-object {k} rc={p.returncode}: {err.strip()[:300]}")


def subir(args) -> int:
    if not args.fijo:
        _run(args)
    base = Path(args.base or args.dir or ".")
    rutas = [r for r in (args.rutas or []) if (base / r).exists()] if args.base else None
    if args.dir and base.is_file():  # `path:` de un solo fichero: queda en la raíz del producto, como en upload-artifact
        base, rutas = base.parent, [base.name]
        args.base = str(base)
    if args.base and not rutas:
        lista: list[str] = []
    else:
        lista = ficheros(base, rutas) if base.exists() else []
    if not lista:
        msg = f"PRODUCTO_VACIO: nada que guardar en {base} ({args.nombre})."
        if args.si_vacio == "error":
            raise ProductoError(1, msg)
        if args.si_vacio == "aviso":
            print(f"::warning::{msg}")
        _salida(identidad="", clave="")
        return 0
    cfg = _config()
    texto = indice(base, rutas)
    ident = identidad_de_indice(texto)
    # Claves fijas: inmutables por identidad (`fijos/<F>/<identidad>.tar.gz`) y un puntero de un solo objeto (`fijos/<F>.json`)
    # que se escribe al final: quien lee nunca ve un índice nuevo con un tar viejo.
    k = f"{RAIZ_FIJOS}/{args.fijo}/{ident}.tar.gz" if args.fijo else _clave_de(args)
    meta = ",".join([f"identidad={ident}", *[m for m in (args.meta or []) if m]])
    previo = _cabecera(cfg, k)
    if previo is not None and normalizar((previo.get("Metadata") or {}).get("identidad")) == ident:
        print(f"PRODUCTO_R2 clave={k} identidad={ident} ya estaba (no se reescribe)")
        tam = int(previo.get("ContentLength") or 0)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            tar = Path(tmp) / "p.tar.gz"
            with tarfile.open(tar, "w:gz") as t:
                for r in lista:
                    t.add(base / r, arcname=r, recursive=False)
            lado = Path(tmp) / "p.indice"
            lado.write_text(texto, encoding="utf-8")
            tam = tar.stat().st_size
            # Primero el índice y al final el tar: quien lee empieza por la cabecera del tar, así que un tar presente implica
            # un producto completo. Si algo falla, se borra solo lo que subió este intento (un tar o un índice que ya estuvieran
            # y no se llegaron a tocar se quedan).
            subidos: list[str] = []
            try:
                _aws(["s3", "cp", str(lado), f"s3://{cfg['bucket']}/{k}.indice", "--metadata", meta, "--only-show-errors"], cfg)
                subidos.append(f"{k}.indice")
                _aws(["s3", "cp", str(tar), f"s3://{cfg['bucket']}/{k}", "--metadata", meta, "--only-show-errors"], cfg)
                subidos.append(k)
                cab = _cabecera(cfg, k) or {}
                if cab.get("ContentLength") != tam or (cab.get("Metadata") or {}).get("identidad") != ident:
                    raise ProductoError(DISTINTA, f"PRODUCTO_R2_NO_COINCIDE: {k} en R2 no tiene el tamaño o la identidad subidos.")
            except ProductoError:
                for x in subidos:
                    _aws(["s3", "rm", f"s3://{cfg['bucket']}/{x}", "--only-show-errors"], cfg, check=False)
                raise
        print(f"PRODUCTO_R2 clave={k} identidad={ident} bytes={tam} ficheros={len(lista)}")
    if args.fijo:
        kp = clave_fija(args.fijo)
        cab_ant = _cabecera(cfg, kp)
        anterior = normalizar((cab_ant.get("Metadata") or {}).get("identidad")) if cab_ant else ""
        with tempfile.TemporaryDirectory() as tmp:
            puntero = Path(tmp) / "p.json"
            puntero.write_text(json.dumps({"identidad": ident, "clave": k}) + "\n", encoding="utf-8")
            _aws(["s3", "cp", str(puntero), f"s3://{cfg['bucket']}/{kp}", "--metadata", f"identidad={ident}",
                  "--content-type", "application/json", "--only-show-errors"], cfg)
        print(f"PRODUCTO_R2_PUNTERO {kp} -> {k}")
        if anterior != ident:  # el puntero ya apuntaba aquí: nada cambia, no se poda (la anterior sigue siendo la que era)
            _podar_fijo(cfg, args.fijo, {ident, anterior})
    _resumen(f"- Producto en R2 `{k}` · identidad `{ident}` · {len(lista)} ficheros")
    _salida(identidad=ident, clave=k)
    return 0


PODA_MINUTOS = 60


def _podar_fijo(cfg: dict, fijo: str, conservar: set[str]) -> None:
    """Tras mover el puntero, en `fijos/<F>/` quedan la nueva y la anterior (tope de R2, ≤ 8 GB). Con otra escritura del mismo
    `--fijo` a la vez, el puntero puede haber cambiado: se relee justo antes de cada borrado y su destino se conserva; además
    solo se borran copias de más de PODA_MINUTOS (una subida en curso de otro nunca tiene esa edad). Un fallo solo avisa."""
    import datetime as dt
    pre = f"{RAIZ_FIJOS}/{fijo}/"
    p = _aws(["s3api", "list-objects-v2", "--bucket", cfg["bucket"], "--prefix", pre, "--query", "Contents[].[Key,LastModified]",
              "--output", "json"], cfg, check=False)
    if p.returncode != 0:
        print(f"::warning::PRODUCTO_PODA_FIJO: no se pudo listar {pre}; no se poda.")
        return
    limite = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=PODA_MINUTOS)
    for k, modificado in sorted(json.loads(p.stdout or "null") or []):
        ident = k[len(pre):].split(".", 1)[0]
        try:
            viejo = dt.datetime.fromisoformat(str(modificado).replace("Z", "+00:00")) < limite
        except ValueError:
            viejo = False
        if ident in conservar or not viejo:
            continue
        actual = _cabecera(cfg, clave_fija(fijo))  # releer: otra escritura pudo mover el puntero tras la nuestra
        if actual is None or normalizar((actual.get("Metadata") or {}).get("identidad")) == ident:
            continue
        r = _aws(["s3", "rm", f"s3://{cfg['bucket']}/{k}", "--only-show-errors"], cfg, check=False)
        print(f"PRODUCTO_R2_PODADO {k}" if r.returncode == 0 else f"::warning::PRODUCTO_PODA_FIJO: no se pudo borrar {k}")


def _bajar_r2(cfg: dict, k: str, destino: Path, esperada: str) -> str | None:
    cab = _cabecera(cfg, k)
    if cab is None:
        return None
    meta = normalizar((cab.get("Metadata") or {}).get("identidad"))
    with tempfile.TemporaryDirectory() as tmp:
        tar, lado = Path(tmp) / "p.tar.gz", Path(tmp) / "p.indice"
        _aws(["s3", "cp", f"s3://{cfg['bucket']}/{k}", str(tar), "--only-show-errors"], cfg)
        _aws(["s3", "cp", f"s3://{cfg['bucket']}/{k}.indice", str(lado), "--only-show-errors"], cfg)
        texto = lado.read_text(encoding="utf-8")
        ident = identidad_de_indice(texto)
        if ident != meta or (esperada and ident != esperada):
            raise ProductoError(DISTINTA, f"PRODUCTO_IDENTIDAD_DISTINTA: {k}: índice {ident}, metadato {meta or '-'}, esperada {esperada or '-'}; no se usa.")
        extraido = Path(tmp) / "x"
        _extraer(tar, extraido)
        if indice(extraido) != texto:
            raise ProductoError(DISTINTA, f"PRODUCTO_IDENTIDAD_DISTINTA: {k}: lo extraído no es lo del índice ({identidad(extraido)} ≠ {ident}); no se usa.")
        _extraer(tar, destino)
    return ident


def _bajar_actions(run: str, nombre: str, destino: Path, esperada: str) -> str | None:
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    with tempfile.TemporaryDirectory() as tmp:
        x = Path(tmp) / "x"
        # Un run anterior a T-598b acreditaba el digest del ZIP de Actions: los bytes del ZIP se comparan con `--identidad` o, sin
        # ella, con el digest que registró GitHub, antes de extraerlos (verificar_bytes_paquete, T-625).
        p = subprocess.run([sys.executable, "-m", "herramientas.verificar_bytes_paquete", "--expected", esperada, "--repo", repo,
                            "--run-id", str(run), "--name", nombre, "--dir", str(x)], cwd=ROOT, capture_output=True, text=True)
        sys.stderr.write(p.stderr or "")
        if p.returncode == AUSENTE:
            return None
        if p.returncode == CUOTA:
            raise ProductoError(CUOTA, f"PRODUCTO_CUOTA_ACTIONS: {nombre} (run {run}); transitorio.")
        if p.returncode == 52:
            raise ProductoError(DISTINTA, f"PRODUCTO_IDENTIDAD_DISTINTA: el ZIP de Actions de {nombre} (run {run}) no tiene el digest {esperada}; no se usa.")
        if p.returncode != 0:
            raise ProductoError(1, f"PRODUCTO_ACTIONS_FALLO: {nombre} (run {run}) rc={p.returncode}")
        ident = identidad(x)
        if esperada:
            print(f"::notice::PRODUCTO_DE_ACTIONS: {nombre} (run {run}) es anterior a T-598b; digest de Actions {esperada}, identidad {ident}.",
                  file=sys.stderr)
        destino.mkdir(parents=True, exist_ok=True)
        subprocess.run(["cp", "-a", f"{x}/.", str(destino)], check=True)
    # Con `--identidad` acreditada como digest de Actions (run anterior a T-598b), se devuelve ese digest: es el que ya consta.
    return esperada or ident


def bajar_prefijo(args) -> int:
    """Todos los productos del run cuyo nombre empieza por `--prefijo`, cada uno en `<destino>/<nombre>/` (como `--pattern`)."""
    run = _run(args)
    cfg = _config()
    base = clave(run, "x")[: -len("x.tar.gz")]
    p = _aws(["s3api", "list-objects-v2", "--bucket", cfg["bucket"], "--prefix", base + args.prefijo, "--query", "Contents[].Key",
              "--output", "json"], cfg)
    claves = sorted(k for k in (json.loads(p.stdout or "null") or []) if k.endswith(".tar.gz"))
    if not claves:
        raise ProductoError(AUSENTE, f"PRODUCTO_AUSENTE: ningún {args.prefijo}* del run {run} en R2.")
    for k in claves:
        nombre = k[len(base):-len(".tar.gz")]
        ident = _bajar_r2(cfg, k, Path(args.destino) / nombre, "")
        print(f"PRODUCTO_R2_RECIBIDO nombre={nombre} run={run} origen=r2 identidad={ident}")
    return 0


def bajar(args) -> int:
    if args.prefijo:
        return bajar_prefijo(args)
    if args.fijo:
        cfg = _config()
        kp = clave_fija(args.fijo)
        if _cabecera(cfg, kp) is None:
            raise ProductoError(AUSENTE, f"PRODUCTO_AUSENTE: {args.fijo} no está en R2 ({kp}).")
        with tempfile.TemporaryDirectory() as tmp:
            _aws(["s3", "cp", f"s3://{cfg['bucket']}/{kp}", str(Path(tmp) / "p.json"), "--only-show-errors"], cfg)
            try:
                puntero = json.loads((Path(tmp) / "p.json").read_text(encoding="utf-8"))
                kd, ip = str(puntero["clave"]), normalizar(puntero["identidad"])
            except (ValueError, KeyError) as exc:
                raise ProductoError(DISTINTA, f"PRODUCTO_PUNTERO_ILEGIBLE: {kp}: {exc}") from None
        if not kd.startswith(f"{RAIZ_FIJOS}/{args.fijo}/") or ".." in kd:
            raise ProductoError(DISTINTA, f"PRODUCTO_PUNTERO_INVALIDO: {kp} -> {kd}")
        esperada = normalizar(args.identidad)
        if esperada and ip != esperada:
            raise ProductoError(DISTINTA, f"PRODUCTO_IDENTIDAD_DISTINTA: {args.fijo}: puntero {ip}, esperada {esperada}")
        ident = _bajar_r2(cfg, kd, Path(args.destino), ip)
        if ident is None:
            raise ProductoError(DISTINTA, f"PRODUCTO_PUNTERO_ROTO: {kp} apunta a {kd}, que no está.")
        print(f"PRODUCTO_R2_RECIBIDO nombre={args.fijo} origen=r2 identidad={ident}")
        _salida(identidad=ident, origen="r2")
        return 0
    run = _run(args)
    destino = Path(args.destino)
    esperada = normalizar(args.identidad)
    origen, ident = "", None
    try:
        cfg = _config()
    except ProductoError:
        if not args.respaldo_actions:
            raise
        cfg = None
    if cfg is not None:
        k = clave(run, args.nombre)
        ident = _bajar_r2(cfg, k, destino, esperada)
        origen = "r2" if ident else ""
        if ident is None and esperada:
            kc = clave_conservada(args.nombre, esperada)
            ident = _bajar_r2(cfg, kc, destino, esperada)
            origen = "conservado" if ident else ""
    if ident is None and args.respaldo_actions:
        ident = _bajar_actions(run, args.nombre, destino, esperada)
        origen = "actions" if ident else ""
    if ident is None:
        raise ProductoError(AUSENTE, f"PRODUCTO_AUSENTE: {args.nombre} (run {run}) no está en R2"
                            + (" ni en Actions" if args.respaldo_actions else "") + ".")
    print(f"PRODUCTO_R2_RECIBIDO nombre={args.nombre} run={run} origen={origen} identidad={ident}")
    _salida(identidad=ident, origen=origen)
    return 0


def ficha(run: str, nombre: str, cab: dict) -> dict:
    """El producto con la forma de un artefacto de la API de Actions (lo que leen manifiestos, par y recibos)."""
    ident = normalizar((cab.get("Metadata") or {}).get("identidad"))
    if not ident:
        raise ProductoError(DISTINTA, f"PRODUCTO_SIN_IDENTIDAD: {clave(run, nombre)}")
    return {"id": id_producto(ident), "name": nombre, "digest": f"sha256:{ident}", "size_in_bytes": int(cab.get("ContentLength") or 0),
            "expired": False, "workflow_run_id": int(run), "workflow_run": {"id": int(run)}, "origen": "r2", "clave": clave(run, nombre),
            "metadatos": dict(cab.get("Metadata") or {})}


def existe(args) -> int:
    run = _run(args)
    cfg = _config()
    cab = _cabecera(cfg, clave(run, args.nombre))
    esperada = normalizar(args.identidad)
    if cab is None and esperada:  # la copia de `conservar` (arc-p/m06/<N>_<id12>.tar.gz)
        cab = _cabecera(cfg, clave_conservada(args.nombre, esperada))
        if cab is not None and normalizar((cab.get("Metadata") or {}).get("identidad")) != esperada:
            raise ProductoError(DISTINTA, f"PRODUCTO_IDENTIDAD_DISTINTA: copia conservada de {args.nombre}")
    if cab is None:
        print(f"PRODUCTO_AUSENTE: {args.nombre}")
        return AUSENTE
    f = ficha(run, args.nombre, cab)
    print(json.dumps(f, sort_keys=True) if args.ficha else f["digest"].removeprefix("sha256:"))
    _salida(identidad=f["digest"].removeprefix("sha256:"))
    return 0


def _copiar(cfg: dict, origen: str, destino: str, cab: dict | None = None) -> None:
    """Copia un objeto de R2 a otra clave sin bajarlo, con `copy-object` (una sola parte, hasta 5 GB) y los metadatos del origen
    escritos de forma explícita. T-739 (aut03, run 47528751282): `aws s3 cp` copia en multiparte por encima de 8 MB y la copia
    no traía `identidad`. Comprueba después la identidad y el tamaño y dice qué campo difiere."""
    cab = cab or _cabecera(cfg, origen)
    if cab is None:
        raise ProductoError(AUSENTE, f"CONSERVAR_SIN_PRODUCTO: {origen} no está en R2")
    meta = dict(cab.get("Metadata") or {})
    orden = ["s3api", "copy-object", "--bucket", cfg["bucket"], "--key", destino, "--copy-source", f"{cfg['bucket']}/{origen}",
             "--metadata-directive", "REPLACE", "--metadata", json.dumps(meta, sort_keys=True)]
    if cab.get("ContentType"):
        orden += ["--content-type", cab["ContentType"]]
    _aws(orden, cfg)
    cab2 = _cabecera(cfg, destino) or {}
    meta2 = cab2.get("Metadata") or {}
    difiere = []
    if normalizar(meta2.get("identidad")) != normalizar(meta.get("identidad")):
        difiere.append(f"identidad (origen {meta.get('identidad')!r}, copia {meta2.get('identidad')!r})")
    if cab2.get("ContentLength") != cab.get("ContentLength"):
        difiere.append(f"ContentLength (origen {cab.get('ContentLength')}, copia {cab2.get('ContentLength')})")
    if difiere:
        raise ProductoError(DISTINTA, f"CONSERVAR_COPIA_DISTINTA: {destino} difiere en {' y '.join(difiere)}")


def conservar(args) -> int:
    run = _run(args)
    cfg = _config()
    entradas: dict[str, dict] = {}
    for papel, nombre in (("estado", args.estado), ("auditoria", args.auditoria)):
        k = clave(run, nombre)
        cab = _cabecera(cfg, k)
        if cab is None:
            raise ProductoError(AUSENTE, f"CONSERVAR_SIN_PRODUCTO: {k} no está en R2")
        ident = normalizar((cab.get("Metadata") or {}).get("identidad"))
        if not ident:
            raise ProductoError(DISTINTA, f"CONSERVAR_SIN_IDENTIDAD: {k} no lleva el metadato identidad")
        destino = clave_conservada(nombre, ident)
        previo = _cabecera(cfg, destino)
        if previo is not None and normalizar((previo.get("Metadata") or {}).get("identidad")) != ident:
            raise ProductoError(DISTINTA, f"CONSERVAR_CLAVE_OCUPADA: {destino} ya existe con otra identidad")
        for suf in ("", ".indice"):
            _copiar(cfg, k + suf, destino + suf, cab if not suf else None)
        # `artifact_name` y `sha256`: las claves que lee localizar_artefacto_durable (manifiesto 1.0, T-573); aquí sha256 = identidad.
        entradas[papel] = {"nombre": nombre, "clave": destino, "origen": k, "identidad": ident, "artifact_name": nombre, "sha256": ident}
        print(f"CONSERVADO {papel} clave={destino} identidad={ident}")
    man = {"schema": SCHEMA_CONSERVADO, "run_id": int(run), "territorio": args.territorio, "edicion": args.edicion,
           "commit": args.commit, **entradas}
    km = f"{PREFIJO_CONSERVADO}{args.estado}_{entradas['estado']['identidad'][:12]}.json"
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "m.json"
        f.write_text(json.dumps(man, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        _aws(["s3", "cp", str(f), f"s3://{cfg['bucket']}/{km}", "--content-type", "application/json", "--only-show-errors"], cfg)
    print(f"CONSERVADO manifiesto={km}")
    _resumen(f"- Conservado en R2 `{km}` (estado `{entradas['estado']['identidad']}`, auditoría `{entradas['auditoria']['identidad']}`)")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    i = sub.add_parser("identidad")
    i.add_argument("dir")
    i.set_defaults(fn=lambda a: (print(identidad(Path(a.dir))), 0)[1])
    s = sub.add_parser("subir")
    gs = s.add_mutually_exclusive_group(required=True)
    gs.add_argument("--nombre")
    gs.add_argument("--fijo", help="clave fija ci-productos/fijos/<FIJO>.tar.gz (se pisa: «el último»)")
    s.add_argument("--run", default="")
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--dir", help="directorio cuyo contenido es el producto (como `path:` de upload-artifact)")
    g.add_argument("--base", help="raíz común de RUTAS (como el antecesor común de varias `path:`)")
    s.add_argument("--si-vacio", choices=("error", "aviso", "ignorar"), default="error")
    s.add_argument("--meta", action="append", default=[], help="metadato extra clave=valor del objeto (p. ej. territorio=nac43)")
    s.add_argument("rutas", nargs="*")
    s.set_defaults(fn=subir)
    b = sub.add_parser("bajar")
    gb = b.add_mutually_exclusive_group(required=True)
    gb.add_argument("--nombre")
    gb.add_argument("--prefijo", help="todos los productos del run con ese prefijo, cada uno en su carpeta")
    gb.add_argument("--fijo", help="la clave fija ci-productos/fijos/<FIJO>.tar.gz")
    b.add_argument("--run", default="")
    b.add_argument("--destino", required=True)
    b.add_argument("--identidad", default="")
    b.add_argument("--respaldo-actions", action="store_true")
    b.set_defaults(fn=bajar)
    e = sub.add_parser("existe")
    e.add_argument("--nombre", required=True)
    e.add_argument("--run", default="")
    e.add_argument("--identidad", default="", help="si no está en ci-productos/, mira la copia conservada con esta identidad")
    e.add_argument("--ficha", action="store_true", help="imprime el producto como un artefacto de la API de Actions (JSON)")
    e.set_defaults(fn=existe)
    c = sub.add_parser("conservar")
    c.add_argument("--estado", required=True)
    c.add_argument("--auditoria", required=True)
    c.add_argument("--run", default="")
    c.add_argument("--territorio", default="")
    c.add_argument("--edicion", default="")
    c.add_argument("--commit", default="")
    c.set_defaults(fn=conservar)
    args = ap.parse_args(argv)
    for k in ("fijo", "prefijo"):
        if not hasattr(args, k):
            setattr(args, k, None)
    if args.orden == "subir" and args.base is None and args.rutas:
        ap.error("RUTAS solo con --base")
    try:
        return args.fn(args)
    except ProductoError as e:
        print(f"::error::{e}", file=sys.stderr)
        return e.codigo


if __name__ == "__main__":
    sys.exit(main())
