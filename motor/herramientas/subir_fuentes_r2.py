#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Sube a R2 las fuentes del índice que faltan (T-670; D-126, D-198): el equivalente en Python del .ps1 del espejo, para P70.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.3.1
NOMBRE DE VERSIÓN: Subir a R2 las fuentes del índice que faltan
FECHA: 2026-12-07
ESTADO: candidato
ANTERIOR: legacy/herramientas/subir_fuentes_r2_v1.3.0_20261207.py
CAMBIOS: 1.3.1 (T-599, ensayo 47727356252, D-198): el release fuente-ine-padron-29005 solo tiene el asset `29005.csv`, SIN MANIFIESTO.json: `declara` daba None y P76 iba al INE (TLS no válido en el runner). Un asset de un release de una sola fuente (TAG_POR_ASSET) que está en el release se toma de él aunque no haya manifiesto (`en_release`); el sha256 y los bytes del ÍNDICE se comprueban igual tras bajarlo y, si no coinciden, NO se sube (FUENTES_RELEASE_HUELLA_DISTINTA, inmutable). El Censo 2011 sigue exigiendo manifiesto.
CAMBIOS: 1.3.0 (T-747c): (1) `65034.csv.zip` (padrón por sección del INE, tabla 65034) entra como pieza opcional del grupo `padron` y se toma PRIMERO del repositorio: las partes `motor/inputs/partes/<nombre>.part00…` se concatenan en orden y la unión debe tener el sha256 y los bytes del índice (cada parte se contrasta además con `MANIFEST_PARTES.sha256` si está, y falta alguna que el manifiesto liste: FUENTES_PARTE_AUSENTE); un 403 o error de red al mirar R2 o el release de una pieza deja fallida esa pieza y no corta las demás; solo si no hay partes se va al release de espejo y, al final, al INE (nunca con TLS desactivado). (2) Cada pieza con su resultado: una pieza que choca con D-198 (clave de R2 con otra huella o sin huella verificable, o release de espejo con otra huella que el índice) ya no PARA todo: esa pieza queda `fallida` (y nunca se pisa) y las demás se procesan; el código sigue siendo 3 si alguna es D-198, 1 si falla otra, 0 si ninguna. Los demás efectos, idénticos.
CAMBIOS: 1.2.0 (T-599): `29005.csv` (padrón municipal del INE, tabla de población de las generales por época) entra en el grupo `padron` y se toma de su propio release de espejo `fuente-ine-padron-29005`
  (`ReleasesEspejo` elige el release por asset; el del Censo 2011 sigue siendo `fuente-ine-censo2011-2011`). Mismas garantías que T-691 (D-198: huella distinta del índice PARA con código 3).
  1.1.0 (T-691): las dos piezas del Censo 2011 se toman primero del release `fuente-ine-censo2011-2011` (espejo hecho desde el ordenador del propietario con docs/ESTUDIOS/T691_ESPEJO_CENSO2011/espejo_*): si el MANIFIESTO.json
  del release, o el fichero bajado de él, no tiene el sha256 y los bytes del índice, PARA con código 3 (D-198): antes de subir nada si el manifiesto no cuadra, y en cuanto un fichero bajado del release no cuadra (las piezas siguientes quedan sin procesar); si el release no tiene la pieza, vuelve al INE como antes. 1.0.0: fichero nuevo (T-670).
MOTIVO: subir fuentes del índice (`motor/orchestracion/fuentes_r2.json`) solo se podía desde un ordenador con las claves de R2
  (`motor/herramientas/espejo_ine_observatorio_r2.ps1`, PowerShell). Ahora lo hace P70 con los secretos de R2 que ya usan sus jobs.
QUÉ HACE (grupo `padron`: tabla INE 30832, Censo 2011 por sección y cartografía del Censo 2011; mismo filtro de URL que el .ps1):
  1. Lee el índice y exige que la ficha de cada pieza traiga clave, sha256 y bytes (lo que no se puede verificar no se sube).
  2. Mira en R2 (head-object, sin bajar nada) el estado de cada clave del índice:
     - igual (metadato sha256 y bytes iguales a los del índice): se SALTA.
     - distinta (otro sha256 o otros bytes): PARA TODO antes de bajar o subir nada (D-198, fuentes inmutables); no se resube.
     - sin metadato sha256 (aunque los bytes coincidan): PARA TODO igual: no hay huella que comparar y un objeto del mismo tamaño
       podría ser otro contenido; se verifica a mano.
     - falta: se sube.
  3. Para cada pieza que falta: baja del INE, mide sha256 y bytes y los compara con el índice; si no coinciden NO sube y falla
     con la huella medida. Si coinciden, sube con la clave del índice y `--metadata sha256=<sha>` y comprueba en R2 que la
     huella y los bytes son los del índice.
  4. Imprime una línea `FUENTE_R2` por pieza y el resumen (subidas, saltadas, fallidas) en el log y en el resumen del job.
SALIDA: 0 = todo en R2; 1 = alguna pieza fallida; 2 = faltan claves o la CLI aws; 3 = D-198 (una clave existe con otra huella o sin huella verificable).
CLAVES DE ENTORNO: AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, R2_ACCOUNT_ID, R2_BUCKET (como los demás jobs de P70).
SALIDA ADICIONAL 3 (T-691): también cuando el release de espejo declara para una pieza otra huella que el índice.
USO: python motor/herramientas/subir_fuentes_r2.py [--indice motor/orchestracion/fuentes_r2.json] [--grupo padron] [--trabajo DIR]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
import sys as _sys_t754  # noqa: E402
from pathlib import Path as _Path_t754  # noqa: E402
if str(_Path_t754(__file__).resolve().parents[1]) not in _sys_t754.path:  # T-754: los paquetes viven en motor/
    _sys_t754.path.insert(0, str(_Path_t754(__file__).resolve().parents[1]))
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)
from typing import Callable

SALIDA_FALLO = 1
SALIDA_CONFIG = 2
SALIDA_INMUTABLE = 3
INDICE = "motor/orchestracion/fuentes_r2.json"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
PREFIJOS_CLAVE = ("fuentes/", "arc-e/fuentes/")
# Mismo filtro de URL que espejo_ine_observatorio_r2.ps1 (grupo padron: 3 piezas).
URLS_PADRON = (
    "https://www.ine.es/jaxiT3/files/t/es/csv_bdsc/30832.csv",
    "https://www.ine.es/censos2011_datos/indicadores_seccion_censal_csv.zip",
    "https://www.ine.es/censos2011_datos/cartografia_censo2011_nacional.zip",
)
# T-599: piezas que el grupo toma SI el índice las trae (no son obligatorias: un índice sin ellas sigue valiendo): el padrón municipal 29005 de la tabla de población por época.
URLS_PADRON_OPCIONALES = ("https://www.ine.es/jaxiT3/files/t/es/csv_bdsc/29005.csv", "https://www.ine.es/jaxiT3/files/t/csv_bdsc/65034.csv")  # T-747c: 65034 (padrón por sección, ZIP del repo)
GRUPOS = {"padron": URLS_PADRON}
OPCIONALES = {"padron": URLS_PADRON_OPCIONALES}
REPOSITORIO = "jfmurciego/DiputadodeDistrito"
RELEASE_TAG = "fuente-ine-censo2011-2011"  # espejo de las dos piezas del Censo 2011 (T-691); sus assets se llaman como el último tramo de la URL de origen
RELEASE_PADRON_29005 = "fuente-ine-padron-29005"  # espejo de 29005.csv (T-599): un release por fuente, como en T-683 y T-711
TAG_POR_ASSET = {"29005.csv": RELEASE_PADRON_29005}  # cualquier otro asset va al release del Censo 2011


def tag_de(asset: str) -> str:
    """Release de espejo de un asset (el último tramo de su URL de origen)."""
    return TAG_POR_ASSET.get(asset, RELEASE_TAG)


class FuentesError(Exception):
    def __init__(self, codigo: int, mensaje: str):
        super().__init__(mensaje)
        self.codigo = codigo


@dataclass
class Pieza:
    nombre: str
    clave: str
    sha256: str
    bytes: int
    url: str


@dataclass
class Resultado:
    pieza: str
    clave: str
    estado: str  # subida | saltada | fallida | no_procesada
    detalle: str = ""
    sha256: str = ""
    bytes: int = 0


@dataclass
class Informe:
    resultados: list[Resultado] = field(default_factory=list)
    codigo: int = 0

    def cuenta(self, *estados: str) -> int:
        return sum(1 for r in self.resultados if r.estado in estados)


# --- índice ---------------------------------------------------------------------------------------------------------------
def seleccionar_piezas(indice: dict, grupo: str = "padron") -> list[Pieza]:
    """Piezas del grupo según la URL de origen; falla cerrado si falta alguna o su ficha no se puede verificar."""
    if grupo not in GRUPOS:
        raise FuentesError(SALIDA_CONFIG, f"FUENTES_GRUPO_DESCONOCIDO: {grupo!r} (grupos: {', '.join(GRUPOS)})")
    urls = GRUPOS[grupo]
    admitidas = (*urls, *OPCIONALES.get(grupo, ()))
    piezas: list[Pieza] = []
    for nombre, ficha in (indice.get("fuentes") or {}).items():
        url = str(ficha.get("origen_url", ""))
        if url not in admitidas:
            continue
        clave, sha, nbytes = ficha.get("clave"), ficha.get("sha256"), ficha.get("bytes")
        if not (clave and sha and nbytes):
            raise FuentesError(SALIDA_CONFIG, f"FUENTES_FICHA_INCOMPLETA: {nombre} sin clave, sha256 o bytes en el índice; no se sube lo que no se puede verificar.")
        if not re.fullmatch(r"[0-9a-f]{64}", str(sha)):
            raise FuentesError(SALIDA_CONFIG, f"FUENTES_SHA_INVALIDO: {nombre}: {sha!r}")
        if not str(clave).startswith(PREFIJOS_CLAVE) or ".." in str(clave).split("/") or str(clave).startswith("/"):
            raise FuentesError(SALIDA_CONFIG, f"FUENTES_CLAVE_FUERA_DE_FUENTES: {nombre}: {clave!r} (prefijos válidos: {', '.join(PREFIJOS_CLAVE)})")
        piezas.append(Pieza(nombre, str(clave), str(sha), int(nbytes), url))
    if sorted(p.url for p in piezas if p.url in urls) != sorted(urls):
        raise FuentesError(SALIDA_CONFIG, f"FUENTES_PIEZAS_INCOMPLETAS: el índice trae {len(piezas)} de {len(urls)} piezas del grupo {grupo}; no se continúa.")
    return piezas


# --- R2 (CLI aws) y descarga ------------------------------------------------------------------------------------------------
class R2Aws:
    """R2 con la CLI `aws` del runner (como producto_ci_r2.py). Interfaz: head(clave) y put(ruta, clave, sha256)."""

    def __init__(self, bucket: str, endpoint: str):
        self.bucket, self.endpoint = bucket, endpoint

    @classmethod
    def desde_entorno(cls) -> "R2Aws":
        faltan = [n for n in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "R2_ACCOUNT_ID", "R2_BUCKET") if not os.environ.get(n)]
        if faltan:
            raise FuentesError(SALIDA_CONFIG, f"FUENTES_SIN_CLAVES_R2: faltan {', '.join(faltan)}; no se ha subido nada.")
        return cls(os.environ["R2_BUCKET"], f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com")

    def _aws(self, args: list[str]) -> subprocess.CompletedProcess:
        env = dict(os.environ, AWS_DEFAULT_REGION="auto", AWS_MAX_ATTEMPTS="5", AWS_RETRY_MODE="standard")
        try:
            return subprocess.run(["aws", *args, "--endpoint-url", self.endpoint], capture_output=True, text=True, env=env)
        except FileNotFoundError:
            raise FuentesError(SALIDA_CONFIG, "FUENTES_SIN_AWS_CLI: el runner no trae la CLI aws; no se ha subido nada.") from None

    def head(self, clave: str) -> dict | None:
        """None si no existe (404); si existe, {'bytes': int, 'sha256': str|None}. Otro error (403, red) se propaga."""
        p = self._aws(["s3api", "head-object", "--bucket", self.bucket, "--key", clave])
        if p.returncode != 0:
            err = (p.stderr or "") + (p.stdout or "")
            if re.search(r"(?i)\b404\b|not\s*found|NoSuchKey", err):
                return None
            raise FuentesError(SALIDA_FALLO, f"FUENTES_R2_HEAD_FALLO: {clave} rc={p.returncode}: {err.strip()[:300]}")
        try:
            j = json.loads(p.stdout)
        except ValueError:
            raise FuentesError(SALIDA_FALLO, f"FUENTES_R2_HEAD_ILEGIBLE: {clave}") from None
        meta = {str(k).lower(): v for k, v in (j.get("Metadata") or {}).items()}
        return {"bytes": int(j.get("ContentLength", -1)), "sha256": meta.get("sha256") or None}

    def put(self, ruta: Path, clave: str, sha256: str) -> None:
        p = self._aws(["s3", "cp", str(ruta), f"s3://{self.bucket}/{clave}", "--metadata", f"sha256={sha256}", "--only-show-errors"])
        if p.returncode != 0:
            raise FuentesError(SALIDA_FALLO, f"FUENTES_R2_SUBIDA_FALLO: {clave} rc={p.returncode}: {(p.stderr or '').strip()[:300]}")


def descargar_http(url: str, destino: Path, reintentos: int = 5) -> tuple[str, int]:
    """Baja a disco por bloques con reintentos ante 429/5xx/reset; devuelve (sha256, bytes) medidos."""
    for intento in range(1, reintentos + 1):
        h, n = hashlib.sha256(), 0
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=600) as r, destino.open("wb") as f:
                for bloque in iter(lambda: r.read(1 << 20), b""):
                    f.write(bloque)
                    h.update(bloque)
                    n += len(bloque)
            return h.hexdigest(), n
        except urllib.error.HTTPError as e:
            reintentable = e.code == 429 or e.code >= 500
            if not reintentable or intento == reintentos:
                raise FuentesError(SALIDA_FALLO, f"FUENTES_DESCARGA_HTTP_{e.code}: {url} (intento {intento})") from None
        except (urllib.error.URLError, OSError, TimeoutError) as e:
            if intento == reintentos:
                raise FuentesError(SALIDA_FALLO, f"FUENTES_DESCARGA_RED: {url}: {type(e).__name__}: {str(e)[:200]} (intento {intento})") from None
        time.sleep(10 * 2 ** (intento - 1))
    raise FuentesError(SALIDA_FALLO, f"FUENTES_DESCARGA_AGOTADA: {url}")  # inalcanzable


class ReleaseEspejo:
    """Espejo de las piezas del INE en un release público del repositorio (T-691). Interfaz: manifiesto() y bajar(asset, destino)."""

    def __init__(self, repo: str = REPOSITORIO, tag: str = RELEASE_TAG, abrir: Callable | None = None):
        self.repo, self.tag = repo, tag
        self._abrir = abrir or self._abrir_http
        self._assets: dict | None = None
        self._manifiesto: dict | None = None

    @staticmethod
    def _abrir_http(url: str, cabeceras: dict | None = None):
        h = {"User-Agent": "DiputadoDeDistrito-P76"}
        token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        if token and url.startswith("https://api.github.com/"):
            h["Authorization"] = f"Bearer {token}"
        h.update(cabeceras or {})
        return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=600)

    def _cargar(self) -> None:
        if self._assets is not None:
            return
        try:
            with self._abrir(f"https://api.github.com/repos/{self.repo}/releases/tags/{self.tag}") as r:
                rel = json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == 404:
                self._assets, self._manifiesto = {}, None
                return
            raise FuentesError(SALIDA_FALLO, f"FUENTES_RELEASE_ILEGIBLE: HTTP {e.code} al leer el release {self.tag}") from None
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise FuentesError(SALIDA_FALLO, f"FUENTES_RELEASE_ILEGIBLE: {type(e).__name__}: {str(e)[:200]}") from None
        self._assets = {a["name"]: a["browser_download_url"] for a in rel.get("assets", [])}
        self._manifiesto = None
        if "MANIFIESTO.json" in self._assets:
            try:
                with self._abrir(self._assets["MANIFIESTO.json"]) as r:
                    self._manifiesto = json.loads(r.read())
            except (urllib.error.URLError, OSError, ValueError) as e:
                raise FuentesError(SALIDA_FALLO, f"FUENTES_RELEASE_MANIFIESTO_ILEGIBLE: {type(e).__name__}: {str(e)[:200]}") from None

    def declara(self, asset: str) -> dict | None:
        """{'sha256','bytes'} que el MANIFIESTO declara para el asset; None si el release no lo tiene (o no tiene manifiesto)."""
        self._cargar()
        if asset not in self._assets or self._manifiesto is None:
            return None
        for pz in self._manifiesto.get("piezas", []):
            if pz.get("asset") == asset:
                return {"sha256": pz.get("sha256"), "bytes": pz.get("bytes")}
        return None

    def en_release(self, asset: str) -> bool:
        """True si el release (por tag) tiene el asset, con o sin manifiesto (T-599: los de una sola fuente no llevan MANIFIESTO.json)."""
        self._cargar()
        return asset in self._assets

    def bajar(self, asset: str, destino: Path) -> tuple[str, int]:
        self._cargar()
        h, n = hashlib.sha256(), 0
        try:
            with self._abrir(self._assets[asset]) as r, destino.open("wb") as f:
                for bloque in iter(lambda: r.read(1 << 20), b""):
                    f.write(bloque)
                    h.update(bloque)
                    n += len(bloque)
        except (urllib.error.URLError, OSError) as e:
            raise FuentesError(SALIDA_FALLO, f"FUENTES_RELEASE_DESCARGA: {asset}: {type(e).__name__}: {str(e)[:200]}") from None
        return h.hexdigest(), n


class ReleasesEspejo:
    """Varios releases de espejo (uno por fuente): `declara`, `bajar` y `tag_de` eligen el release del asset (T-599). Interfaz de `ReleaseEspejo`."""

    def __init__(self, repo: str = REPOSITORIO, abrir: Callable | None = None):
        self._por_tag: dict[str, ReleaseEspejo] = {}
        self._repo, self._abrir = repo, abrir

    def tag_de(self, asset: str) -> str:
        return tag_de(asset)

    def _de(self, asset: str) -> "ReleaseEspejo":
        t = tag_de(asset)
        if t not in self._por_tag:
            self._por_tag[t] = ReleaseEspejo(self._repo, t, self._abrir)
        return self._por_tag[t]

    def declara(self, asset: str) -> dict | None:
        return self._de(asset).declara(asset)

    def en_release(self, asset: str) -> bool:
        return self._de(asset).en_release(asset)

    def bajar(self, asset: str, destino: Path) -> tuple[str, int]:
        return self._de(asset).bajar(asset, destino)


# --- lógica ---------------------------------------------------------------------------------------------------------------
def _tag_del_release(release, p: "Pieza") -> str:
    return release.tag_de(_asset(p)) if hasattr(release, "tag_de") else RELEASE_TAG


def estado_en_r2(r2, p: Pieza) -> str:
    """falta | igual | distinta | sin_huella (la comparación que manda es la del índice; sin metadato sha256 no se salta)."""
    h = r2.head(p.clave)
    if h is None:
        return "falta"
    if h["sha256"] is None:
        return "sin_huella"  # no hay huella que comparar: mismos bytes no prueban mismo contenido
    return "igual" if (h["sha256"] == p.sha256 and h["bytes"] == p.bytes) else "distinta"


def _asset(p: Pieza) -> str:
    return p.url.rsplit("/", 1)[-1]


RAIZ = Path(__file__).resolve().parents[2]
PARTES_DIR = "inputs/partes"  # T-747c: fuentes del repositorio en partes de <100 MB (`<nombre>.part00…`, con MANIFEST_PARTES.sha256)


def partes_del_repo(nombre: str, raiz: Path = RAIZ) -> list[Path]:
    """Partes `<nombre>.partNN` de `motor/inputs/partes/` ordenadas; vacío si no hay."""
    return sorted((raiz_motor(raiz) / PARTES_DIR).glob(f"{nombre}.part[0-9][0-9]"))


def bajar_del_repo(p: "Pieza", destino: Path, raiz: Path = RAIZ) -> tuple[str, int] | None:
    """T-747c: une las partes del repositorio en `destino` (en orden) y devuelve (sha256, bytes) de la unión; None si el repo no trae partes de la pieza.
    Cada parte se contrasta con `MANIFEST_PARTES.sha256` si la lista: una parte alterada es FuentesError (código 1) y no se sube nada de esa pieza."""
    partes = partes_del_repo(p.nombre, raiz)
    if not partes:
        return None
    lista = {}
    manifiesto = raiz_motor(raiz) / PARTES_DIR / "MANIFEST_PARTES.sha256"
    if manifiesto.is_file():
        for linea in manifiesto.read_text(encoding="utf-8").splitlines():
            if linea.strip():
                huella, _, fichero = linea.partition("  ")
                lista[fichero.strip()] = huella.strip()
    esperadas = sorted(f for f in lista if f.startswith(f"{p.nombre}.part"))
    ausentes = [f for f in esperadas if f not in {x.name for x in partes}]
    if ausentes:
        raise FuentesError(SALIDA_FALLO, f"FUENTES_PARTE_AUSENTE: el manifiesto de partes lista {', '.join(ausentes)} y no están en {PARTES_DIR}; NO se sube.")
    h, n = hashlib.sha256(), 0
    with open(destino, "wb") as out:
        for parte in partes:
            datos = parte.read_bytes()
            esperado = lista.get(parte.name)
            if esperado is not None and hashlib.sha256(datos).hexdigest() != esperado:
                raise FuentesError(SALIDA_FALLO, f"FUENTES_PARTE_ALTERADA: {parte.name} no coincide con MANIFEST_PARTES.sha256; NO se sube.")
            out.write(datos)
            h.update(datos)
            n += len(datos)
    return h.hexdigest(), n


def subir_faltantes(piezas: list[Pieza], r2, trabajo: Path, bajar: Callable[[str, Path], tuple[str, int]] = descargar_http, log: Callable[[str], None] = print, release=None, raiz: Path = RAIZ) -> Informe:
    """Cada pieza con su resultado (T-747c): una pieza que choca con D-198 queda `fallida` (y no se pisa) y las demás se procesan; código 3 si alguna es D-198,
    1 si falla otra, 0 si ninguna. Orden de fuentes de una pieza que falta: partes del repositorio, release de espejo, INE."""
    inf = Informe()
    # Fase 1: solo head-object. Una clave con otra huella NO se toca (D-198), pero ya no bloquea a las demás piezas.
    estados: dict[str, str] = {}
    errores_previos: dict[str, str] = {}  # un 403/red al mirar R2 o el release de UNA pieza no corta las demás
    for p in piezas:
        try:
            estados[p.nombre] = estado_en_r2(r2, p)
        except FuentesError as ex:
            estados[p.nombre], errores_previos[p.nombre] = "error", str(ex)
        except Exception as ex:  # noqa: BLE001
            estados[p.nombre], errores_previos[p.nombre] = "error", f"FUENTES_ERROR_INESPERADO: {type(ex).__name__}: {ex}"
    # T-691: el release de espejo, si declara para una pieza que falta otra huella que el índice, también bloquea ESA pieza (D-198).
    bloqueo: dict[str, str] = {}
    for p in piezas:
        e = estados[p.nombre]
        if e == "sin_huella":
            bloqueo[p.nombre] = "objeto en R2 sin huella verificable: verificar a mano (D-198: no se salta ni se resube)"
        elif e == "distinta":
            bloqueo[p.nombre] = f"D-198: la clave ya existe en R2 con otro sha256 o bytes (índice: {p.sha256}, {p.bytes} bytes); fuentes inmutables, no se resube"
        elif release is not None and e == "falta":
            try:
                d = release.declara(_asset(p))
            except FuentesError as ex:
                errores_previos[p.nombre] = str(ex)
                continue
            if d is not None and (d["sha256"] != p.sha256 or d["bytes"] != p.bytes):
                bloqueo[p.nombre] = (f"D-198: el MANIFIESTO.json del release {_tag_del_release(release, p)} declara sha256={d['sha256']} bytes={d['bytes']} y el índice "
                                     f"sha256={p.sha256} bytes={p.bytes}; fuentes inmutables, no se sube")
    trabajo.mkdir(parents=True, exist_ok=True)
    inmutable = False
    for p in piezas:
        if p.nombre in bloqueo:
            inf.resultados.append(Resultado(p.nombre, p.clave, "fallida", bloqueo[p.nombre], p.sha256, p.bytes))
            inmutable = True
            continue
        if p.nombre in errores_previos:
            inf.resultados.append(Resultado(p.nombre, p.clave, "fallida", errores_previos[p.nombre], p.sha256, p.bytes))
            continue
        e = estados[p.nombre]
        if e == "igual":
            inf.resultados.append(Resultado(p.nombre, p.clave, "saltada", "ya en R2 con la misma huella", p.sha256, p.bytes))
            continue
        destino = trabajo / (p.nombre.replace("/", "_") + ".part")
        try:
            medido = bajar_del_repo(p, destino, raiz)
            if medido is not None:
                log(f"{p.nombre}: se toma de las partes del repositorio ({PARTES_DIR})")
                sha, n = medido
                if sha != p.sha256 or n != p.bytes:
                    raise FuentesError(SALIDA_FALLO, f"FUENTES_HUELLA_DISTINTA: la unión de las partes del repositorio de {p.nombre} no coincide con el índice; NO se sube. medido sha256={sha} bytes={n}; índice sha256={p.sha256} bytes={p.bytes}")
            elif release is not None and (release.declara(_asset(p)) is not None or (_asset(p) in TAG_POR_ASSET and getattr(release, "en_release", lambda _a: False)(_asset(p)))):
                log(f"{p.nombre}: se toma del release {_tag_del_release(release, p)}")
                sha, n = release.bajar(_asset(p), destino)
                if sha != p.sha256 or n != p.bytes:
                    inmutable = True
                    raise FuentesError(SALIDA_INMUTABLE, f"FUENTES_RELEASE_HUELLA_DISTINTA (D-198): el fichero del release no coincide con el índice; NO se sube. medido sha256={sha} bytes={n}; índice sha256={p.sha256} bytes={p.bytes}")
            else:
                sha, n = bajar(p.url, destino)
            if sha != p.sha256 or n != p.bytes:
                raise FuentesError(SALIDA_FALLO, f"FUENTES_HUELLA_DISTINTA: lo bajado de {p.url} no coincide con el índice; NO se sube. medido sha256={sha} bytes={n}; índice sha256={p.sha256} bytes={p.bytes}")
            r2.put(destino, p.clave, p.sha256)
            h = r2.head(p.clave)
            if h is None or h["bytes"] != p.bytes or h["sha256"] != p.sha256:
                raise FuentesError(SALIDA_FALLO, f"FUENTES_R2_NO_CUADRA: tras subir, R2 no tiene {p.clave} con el sha256 y los bytes del índice (R2: {h})")
            inf.resultados.append(Resultado(p.nombre, p.clave, "subida", "subida y comprobada en R2", p.sha256, p.bytes))
        except FuentesError as ex:
            inf.resultados.append(Resultado(p.nombre, p.clave, "fallida", str(ex), p.sha256, p.bytes))
        except Exception as ex:  # noqa: BLE001 - red, disco o aws: esa pieza falla y las demás siguen
            inf.resultados.append(Resultado(p.nombre, p.clave, "fallida", f"FUENTES_ERROR_INESPERADO: {type(ex).__name__}: {ex}", p.sha256, p.bytes))
        finally:
            destino.unlink(missing_ok=True)
    inf.codigo = SALIDA_INMUTABLE if inmutable else (SALIDA_FALLO if inf.cuenta("fallida") else 0)
    return inf


def resumen(inf: Informe) -> str:
    lineas = ["### P76 · subir a R2 las fuentes del índice que faltan", ""]
    lineas.append(f"Subidas: {inf.cuenta('subida')} · saltadas: {inf.cuenta('saltada')} · fallidas: {inf.cuenta('fallida')}"
                  + (f" · sin procesar: {inf.cuenta('no_procesada')}" if inf.cuenta("no_procesada") else ""))
    lineas += ["", "| Pieza | Estado | Bytes | sha256 | Clave |", "|---|---|---:|---|---|"]
    for r in inf.resultados:
        lineas.append(f"| {r.pieza} | {r.estado} | {r.bytes} | `{r.sha256}` | `{r.clave}` |")
    for r in inf.resultados:
        if r.estado in ("fallida", "no_procesada"):
            lineas.append(f"\n- {r.pieza}: {r.detalle}")
    return "\n".join(lineas) + "\n"


def imprimir(inf: Informe) -> None:
    for r in inf.resultados:
        print(f"FUENTE_R2 pieza={r.pieza} estado={r.estado} bytes={r.bytes} sha256={r.sha256} clave={r.clave}" + (f" detalle={r.detalle}" if r.detalle else ""))
    print(f"FUENTES_R2_RESUMEN subidas={inf.cuenta('subida')} saltadas={inf.cuenta('saltada')} fallidas={inf.cuenta('fallida')} sin_procesar={inf.cuenta('no_procesada')}")
    for r in inf.resultados:
        if r.estado == "fallida":
            print(f"::error::FUENTES_R2_FALLIDA {r.pieza}: {r.detalle}")
    ruta = os.environ.get("GITHUB_STEP_SUMMARY")
    if ruta:
        with open(ruta, "a", encoding="utf-8") as f:
            f.write(resumen(inf))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--indice", default=INDICE)
    ap.add_argument("--grupo", default="padron", choices=sorted(GRUPOS))
    ap.add_argument("--trabajo", default="trabajo_fuentes_r2")
    a = ap.parse_args(argv)
    try:
        piezas = seleccionar_piezas(json.loads(Path(a.indice).read_text(encoding="utf-8")), a.grupo)
        inf = subir_faltantes(piezas, R2Aws.desde_entorno(), Path(a.trabajo), release=ReleasesEspejo())
    except FuentesError as ex:
        print(f"::error::{ex}")
        return ex.codigo
    imprimir(inf)
    return inf.codigo


if __name__ == "__main__":
    sys.exit(main())
