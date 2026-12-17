#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Espejo de solo lectura en R2 de una fuente oficial que solo se alcanza desde un runner de Actions.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.3.3
CAMBIOS: 1.3.3 (T-461b): `descubrir.tope_pagina` (bytes, por defecto 2.000.000): permite medir como «página» un PDF mayor (sha256 y bytes en `descubrimiento.json`); si el cuerpo supera el tope se anota `truncada`. El resto, idéntico.
CAMBIOS: 1.3.2 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
NOMBRE DE VERSIÓN: Espejo de fuente oficial (D-183, D-188)
FECHA: 2026-12-14
ESTADO: candidato
CAMBIOS: 1.3.1 (T-717): `_aws` usa `aws_r2.ejecutar` (timeouts y reintentos acotados; antes `subprocess.run` sin tope). El resto, idéntico.
CAMBIOS: 1.3.0 (T-449, decisión del propietario 24-11: la copia de la Wayback del xlsx de 2023 es la fuente de aut08, NO oficial, y va a R2 fuera
  de fuentes/): el modo URL directa admite una entrada `tipo: copia_archivada` (con `url_original` y `captura`): la pieza sale con
  `oficial: false` y `tipo: copia_archivada`. `copias_archivadas_destino` admite `fuentes-archivadas` (además de `no_subir`): con la pieza
  principal copia, TODO el conjunto (piezas y manifiesto) va a `fuentes-archivadas/<organismo>/<año>/`; nunca a `fuentes/` (D-198). Con la
  principal original, las copias siguen sin subirse.
  1.2.0 (T-449, run 45170670366: las 2 distribuciones de datos.gob.es dan 301 a /system/404; el portal de la Junta cambió de
  plataforma): `descubrir --territorio aut08 --salida DIR`, SOLO LECTURA y sin secretos. Sondea las páginas declaradas en `descubrir.paginas`
  (portal nuevo, API CKAN si la hay, catálogo del publicador en datos.gob.es, web de elecciones), sin seguir a ciegas las redirecciones
  (anota cada salto; solo sigue hasta 5 dentro de los sufijos de `descubrir.sufijos_host`). Extrae los enlaces a ficheros de datos que citan el año o
  las autonómicas, baja como mucho `max_candidatas` con el tope de bytes y deja por cada uno estado, URL final, tipo, bytes, sha256 y si es
  HTML. Escribe `descubrimiento.json` e imprime `ESPEJO_DESCUBRIR`; no sube nada y sale 0. La URL buena entra después por PR (modo URL
  directa con su huella), nunca automáticamente. Copias archivadas (propietario, 23-11: «probar todos los sitios»): si ninguna candidata
  oficial del catálogo es un fichero, `espejar` busca en la Wayback Machine (API CDX) la última captura 200 no HTML de cada URL oficial,
  baja la copia íntegra (`id_`), exige que su SHA-1 en base32 sea el `digest` de la captura y la declara en el manifiesto como «copia
  archivada» con `oficial: false` y `tipo: copia_archivada` (URL original, captura y URL del archivo); sin `digest` en la captura falla
  cerrado (ESPEJO_COPIA_SIN_DIGEST); lo mismo para el PDF de verificación. `subir` NUNCA sube una copia archivada
  (decisión del propietario, 23-11: solo se mide; queda en el log, el resumen y el artefacto con su huella; subirla sería una PR aparte;
  `copias_archivadas_destino` solo admite `no_subir`). `descubrir` interpreta las respuestas CDX
  (prefijos del portal antiguo y del sitio de elecciones) y sondea también medios (fuente NO oficial: nunca se suben solos).
  1.1.0 (T-448, D-202): modo «URL directa» para una entrada con `url` (sin `api_url`): baja ese fichero (mismos hosts, redirecciones,
  `max_bytes` y rechazo de HTML), exige `sha256_esperado` y `bytes_esperados` (si no coinciden, ESPEJO_HUELLA_INESPERADA y no se escribe nada) y
  usa la `extension` declarada (la URL del INE acaba en `.csv_bdsc`). Los campos de la elección (`eleccion`, `fecha`, `dataset_url`) pasan a
  opcionales en el manifiesto. Primera entrada: `ine-censo2011-1mun00` (1mun00.csv del Censo 2011 → fuentes/ine/2011/1mun00.csv). El modo
  datos.gob.es (aut08) no cambia.
  1.0.1 (T-449, run 45158272014 rechazado con ESPEJO_ES_HTML sin decir qué URL): cada distribución aporta `downloadURL` antes que
  `accessURL` (en DCAT `accessURL` suele ser una página de aterrizaje); se prueban en orden todas las candidatas del año (xlsx > csv > xls >
  zip > json; dentro de cada una, descarga antes que acceso) hasta la primera que sea un fichero de datos, y el log lleva `ESPEJO_CANDIDATAS`
  y una línea por intento (URL y motivo). Si ninguna vale, el código común (p. ej. `ESPEJO_ES_HTML`) o `ESPEJO_SIN_FICHERO`, con la lista de lo probado. 1.0.0 (T-449): fichero nuevo.
MOTIVO: las autonómicas de Castilla-La Mancha 2023 por municipio solo están en el catálogo de datos.gob.es; la sesión cloud no llega
  (proxy 403) y la URL del portal autonómico devuelve la portada en obras. El runner las baja una vez, mide sha256 y bytes y las deja en
  R2 bajo `fuentes/<organismo>/<año>/` (árbol de D-188) con `manifiesto.json`; la huella pasa después, por PR, al calendario.
ANTERIOR: archivo/legacy/herramientas/espejo_fuente_oficial_v1.3.2_20261207.py
QUÉ HACE: `espejar --territorio aut08 --salida DIR` (SIN secretos): lee la declaración (`motor/configuracion/espejos_fuentes_oficiales.json`), pide a la
  API de datos.gob.es las distribuciones del conjunto, elige la del año (falla si hay 0 o más de una), la baja solo por https de los hosts
  exactos declarados (también en cada redirección, como mucho 5) y hasta `max_bytes`, rechaza HTML (portada en obras), mide sha256/bytes,
  baja también el PDF oficial de verificación si responde, vuelca cada hoja de un xlsx a CSV y escribe `manifiesto.json`.
  `subir --territorio aut08 --salida DIR` (con secretos, en otro paso): comprueba cada pieza contra el manifiesto y la sube con
  `put-object --if-none-match '*'` (nunca sobrescribe; misma huella = `ya_estaba`, otra = `ESPEJO_HUELLA_DISTINTA`); el manifiesto va el
  último y con la misma regla: si una pieza falla no queda manifiesto, y el siguiente intento completa lo que falta.
  Clave codificada aquí (fuentes/<organismo>/<año>/<nombre>); T-443 la migra a `rutas_r2.ruta_fuente` cuando entre #977.
USO: python motor/herramientas/espejo_fuente_oficial.py descubrir --territorio aut08 --salida "$RUNNER_TEMP/descubrir"
     python motor/herramientas/espejo_fuente_oficial.py espejar --territorio aut08 --salida "$RUNNER_TEMP/espejo"
     python motor/herramientas/espejo_fuente_oficial.py subir --territorio aut08 --salida "$RUNNER_TEMP/espejo"
"""
from __future__ import annotations

import argparse
import csv
import datetime as _dt
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
_RAIZ_T717 = str(__import__("pathlib").Path(__file__).resolve().parents[1])
if _RAIZ_T717 not in __import__("sys").path:
    __import__("sys").path.insert(0, _RAIZ_T717)
try:  # T-717: aws con timeouts; copiada sin el paquete (tests, runners), el módulo vecino
    from herramientas import aws_r2  # noqa: E402
except ImportError:
    import aws_r2  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DECLARACION = ROOT / "motor/configuracion" / "espejos_fuentes_oficiales.json"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
NOMBRE_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
FORMATOS = {"xlsx": "xlsx", "csv": "csv", "xls": "xls", "zip": "zip", "json": "json", "pdf": "pdf"}


class ErrorEspejo(RuntimeError):
    def __init__(self, codigo: str, detalle: str):
        super().__init__(f"{codigo}: {detalle}")
        self.codigo = codigo


def declaracion(territorio: str, ruta: Path = DECLARACION) -> dict:
    d = json.loads(ruta.read_text(encoding="utf-8"))["espejos"]
    if territorio not in d:
        raise ErrorEspejo("ESPEJO_SIN_DECLARACION", f"{territorio} no está en {ruta.name}")
    e = d[territorio]
    for campo in ("organismo", "fichero"):
        if not NOMBRE_RE.match(e[campo]):
            raise ErrorEspejo("ESPEJO_NOMBRE_INVALIDO", f"{campo}={e[campo]!r} (D-188: minúsculas y guiones)")
    return e


RAICES = ("fuentes", "fuentes-archivadas")
# no_subir: solo se mide (23-11); fuentes-archivadas: raíz aparte para copias (24-11). Nunca `fuentes` para una copia (D-198).
DESTINOS_COPIA = ("no_subir", "fuentes-archivadas")


def destino_copias(e: dict) -> str:
    d = e.get("copias_archivadas_destino", "no_subir")
    if d not in DESTINOS_COPIA:
        raise ErrorEspejo("ESPEJO_DECLARACION", f"copias_archivadas_destino={d!r} (valores: {', '.join(DESTINOS_COPIA)})")
    return d


def raiz_conjunto(e: dict, tipo_principal: str) -> str:
    """Raíz de R2 de todo el conjunto (piezas y manifiesto): la de la pieza principal."""
    if tipo_principal == "copia_archivada" and destino_copias(e) == "fuentes-archivadas":
        return "fuentes-archivadas"
    destino_copias(e)
    return "fuentes"


def clave_r2(organismo: str, anyo: int, nombre: str, raiz: str = "fuentes") -> str:
    """Clave del árbol de D-188: fuentes/<organismo>/<año>/<nombre>; sin códigos de territorio, run ni sha (oficiales, inmutable, D-198)."""
    if raiz not in RAICES:
        raise ErrorEspejo("ESPEJO_NOMBRE_INVALIDO", f"raíz {raiz!r}")
    if not NOMBRE_RE.match(organismo) or not re.match(r"^[a-z0-9-]+(\.[a-z0-9]+)?$", nombre):
        raise ErrorEspejo("ESPEJO_NOMBRE_INVALIDO", f"{organismo}/{nombre}")
    if re.search(r"(^|-)(nac|aut)\d{2}|sha|\d{6,}", nombre):
        raise ErrorEspejo("ESPEJO_NOMBRE_INVALIDO", f"{nombre} lleva código, sha o run (D-188)")
    return f"{raiz}/{organismo}/{int(anyo)}/{nombre}"


def _texto(v) -> str:
    """Los literales de la API de datos.gob.es llegan como str, {"_value": …} o lista de ellos (uno por idioma)."""
    if v is None:
        return ""
    if isinstance(v, str):
        return v
    if isinstance(v, dict):
        return _texto(v.get("_value") or v.get("value") or v.get("_about"))
    if isinstance(v, list):
        es = [x for x in v if isinstance(x, dict) and x.get("_lang") == "es"]
        return " ".join(_texto(x) for x in (es or v))
    return str(v)


def distribuciones(api: dict) -> list[dict]:
    """Una entrada por distribución con sus URL en orden de preferencia: `downloadURL` (fichero) antes que `accessURL` (a menudo, portada)."""
    items = (api.get("result") or {}).get("items") or []
    salida = []
    for it in items:
        dist = it.get("distribution") or []
        for d in dist if isinstance(dist, list) else [dist]:
            urls = []
            for campo in ("downloadURL", "accessURL"):
                u = _texto(d.get(campo)).strip()
                if u and u not in urls:
                    urls.append(u)
            if not urls:
                continue
            salida.append({"url": urls[0], "urls": urls, "titulo": _texto(d.get("title")).strip(),
                           "formato": _texto(d.get("format")).lower()})
    return salida


def _extension(d: dict, url: str | None = None) -> str:
    camino = urllib.parse.urlparse(url or d["url"]).path.lower()
    for ext in FORMATOS:
        if camino.endswith("." + ext):
            return ext
    for ext in FORMATOS:
        if ext in d["formato"].replace("spreadsheetml", "xlsx"):
            return ext
    return ""


ORDEN = ["xlsx", "csv", "xls", "zip", "json"]


def candidatas_del_anyo(api: dict, anyo: int) -> list[dict]:
    """Todas las (distribución, URL) de datos del año, en orden de preferencia. Falla si hay dos distribuciones del año con el mismo formato."""
    patron = re.compile(rf"(?<!\d){int(anyo)}(?!\d)")
    por_dist = []
    for d in distribuciones(api):
        if not (patron.search(d["titulo"]) or any(patron.search(urllib.parse.unquote(u)) for u in d["urls"])):
            continue
        ext = _extension(d)
        if ext in ("", "pdf"):
            ext = next((e for e in (_extension(d, u) for u in d["urls"]) if e not in ("", "pdf")), "")
        if ext in ("", "pdf"):
            continue
        por_dist.append({**d, "extension": ext})
    if not por_dist:
        raise ErrorEspejo("ESPEJO_SIN_DISTRIBUCION", f"ninguna distribución de datos del año {anyo}")
    for ext in ORDEN:
        mismas = [d for d in por_dist if d["extension"] == ext]
        if len(mismas) > 1:
            raise ErrorEspejo("ESPEJO_DISTRIBUCION_AMBIGUA", "; ".join(d["urls"][0] for d in mismas))
    por_dist.sort(key=lambda d: ORDEN.index(d["extension"]))
    return [{**d, "url": u} for d in por_dist for u in d["urls"]]


def elegir_distribucion(api: dict, anyo: int) -> dict:
    """La primera candidata del año (ver `candidatas_del_anyo`)."""
    return candidatas_del_anyo(api, anyo)[0]


def es_html(datos: bytes) -> bool:
    cabeza = datos[:512].lstrip().lower()
    return cabeza.startswith(b"<!doctype html") or cabeza.startswith(b"<html") or b"<html" in cabeza[:256]


def comprobar_contenido(datos: bytes, extension: str) -> None:
    if not datos:
        raise ErrorEspejo("ESPEJO_VACIO", "0 bytes")
    if es_html(datos):
        raise ErrorEspejo("ESPEJO_ES_HTML", "la URL devuelve una página web, no el fichero de datos")
    firmas = {"xlsx": b"PK\x03\x04", "zip": b"PK\x03\x04", "xls": b"\xd0\xcf\x11\xe0", "pdf": b"%PDF"}
    if extension in firmas and not datos.startswith(firmas[extension]):
        raise ErrorEspejo("ESPEJO_FORMATO", f"no empieza como un {extension}")


MAX_REDIRECCIONES = 5


def comprobar_url(url: str, hosts: list[str]) -> None:
    u = urllib.parse.urlparse(url)
    if u.scheme != "https" or (u.hostname or "").lower() not in {h.lower() for h in hosts}:
        raise ErrorEspejo("ESPEJO_HOST_NO_PERMITIDO", f"{url} (solo https de {', '.join(hosts)})")


class _Redirecciones(urllib.request.HTTPRedirectHandler):
    def __init__(self, hosts):
        super().__init__()
        self.hosts, self.saltos = hosts, 0

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.saltos += 1
        if self.saltos > MAX_REDIRECCIONES:
            raise ErrorEspejo("ESPEJO_REDIRECCIONES", f"más de {MAX_REDIRECCIONES} hacia {newurl}")
        comprobar_url(newurl, self.hosts)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _abrir(url: str, hosts: list[str]):
    opener = urllib.request.build_opener(_Redirecciones(hosts))
    return opener.open(urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"}), timeout=120)


def _get(url: str, hosts: list[str], max_bytes: int, intentos: int = 4, abrir=_abrir) -> bytes:
    comprobar_url(url, hosts)
    ultimo: Exception | None = None
    for i in range(intentos):
        try:
            with abrir(url, hosts) as r:
                datos = r.read(max_bytes + 1)
            if len(datos) > max_bytes:
                raise ErrorEspejo("ESPEJO_DEMASIADO_GRANDE", f"{url} pasa de {max_bytes} bytes")
            return datos
        except ErrorEspejo:
            raise
        except Exception as exc:  # noqa: BLE001 - reintento con backoff ante red/5xx
            ultimo = exc
            if i + 1 < intentos:
                time.sleep(2 ** i * 3)
    raise ErrorEspejo("ESPEJO_DESCARGA", f"{url}: {ultimo}")


def sha256(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def volcar_xlsx(datos: bytes, destino: Path) -> list[dict]:
    """Cada hoja a CSV (UTF-8, valores tal cual) para versionar el volcado y cuadrar sin openpyxl en la CI."""
    import openpyxl

    libro = openpyxl.load_workbook(io.BytesIO(datos), read_only=True, data_only=True)
    hojas = []
    for i, hoja in enumerate(libro.worksheets, 1):
        ruta = destino / f"hoja-{i}.csv"
        filas = 0
        with open(ruta, "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            for fila in hoja.iter_rows(values_only=True):
                w.writerow(["" if v is None else v for v in fila])
                filas += 1
        b = ruta.read_bytes()
        hojas.append({"hoja": hoja.title, "csv": ruta.name, "filas": filas, "sha256": sha256(b), "bytes": len(b)})
    return hojas


def _aws(args: list[str], capturar: bool = False) -> subprocess.CompletedProcess:
    ep = f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com"
    return aws_r2.ejecutar(args, ep, capture_output=capturar, text=True)  # T-717: timeouts y reintentos acotados


def sha_remoto(clave: str, aws=_aws) -> str | None:
    """sha256 del metadato del objeto, '' si existe sin metadato, None si no existe."""
    r = aws(["s3api", "head-object", "--bucket", os.environ["R2_BUCKET"], "--key", clave], True)
    if r.returncode != 0:
        if "404" in (r.stderr or "") or "Not Found" in (r.stderr or ""):
            return None
        raise ErrorEspejo("ESPEJO_R2", f"head-object {clave}: {(r.stderr or '').strip()[:300]}")
    return (json.loads(r.stdout or "{}").get("Metadata") or {}).get("sha256", "")


def poner_si_no_existe(fichero: Path, clave: str, huella: str, aws=_aws) -> str:
    """Solo lectura: escritura condicional (`If-None-Match: *`), nunca sobrescribe. Devuelve 'subido' o 'ya_estaba'."""
    previo = sha_remoto(clave, aws)
    if previo is None:
        r = aws(["s3api", "put-object", "--bucket", os.environ["R2_BUCKET"], "--key", clave, "--body", str(fichero),
                 "--metadata", f"sha256={huella}", "--if-none-match", "*"], True)
        if r.returncode == 0:
            return "subido"
        if "PreconditionFailed" not in (r.stderr or "") and "412" not in (r.stderr or ""):
            raise ErrorEspejo("ESPEJO_R2", f"put-object {clave}: {(r.stderr or '').strip()[:300]}")
        previo = sha_remoto(clave, aws)  # otro escritor ganó la carrera: se compara con lo que dejó
    if previo == huella:
        return "ya_estaba"
    raise ErrorEspejo("ESPEJO_HUELLA_DISTINTA", f"{clave} ya existe con sha256 {previo or '(sin metadato)'} ≠ {huella}")


def _piezas_clave(m: dict) -> list[tuple[str, str]]:
    return sorted((p["clave"], p["sha256"]) for p in m.get("piezas") or [])


WAYBACK = "https://web.archive.org"


def _sha1_b32(datos: bytes) -> str:
    import base64

    return base64.b32encode(hashlib.sha1(datos).digest()).decode("ascii")  # noqa: S324 - es el `digest` de la Wayback, no seguridad


def capturas_cdx(cuerpo: bytes) -> list[dict]:
    """Filas de una respuesta CDX `output=json` (la primera es la cabecera)."""
    try:
        filas = json.loads(cuerpo.decode("utf-8") or "[]")
    except ValueError:
        return []
    if not filas or not isinstance(filas, list) or not isinstance(filas[0], list):
        return []
    cab = filas[0]
    return [dict(zip(cab, f)) for f in filas[1:] if isinstance(f, list) and len(f) == len(cab)]


def url_cdx(original: str, prefijo: bool = False) -> str:
    q = {"url": original, "output": "json", "fl": "timestamp,original,statuscode,mimetype,length,digest", "filter": "statuscode:200"}
    if prefijo:
        q.update({"matchType": "prefix", "collapse": "urlkey", "limit": "500"})
    return f"{WAYBACK}/cdx/search/cdx?" + urllib.parse.urlencode(q)


def copia_archivada(original: str, extension: str, get, hosts: list[str], tope: int) -> tuple[dict, bytes]:
    """Última captura 200 no HTML de `original` en la Wayback, verificada contra su `digest` (SHA-1 base32)."""
    if urllib.parse.urlparse(WAYBACK).hostname not in hosts:
        raise ErrorEspejo("ESPEJO_HOST_NO_PERMITIDO", "web.archive.org no está en hosts_permitidos")
    capturas = [c for c in capturas_cdx(get(url_cdx(original), hosts, tope, 2)) if "html" not in (c.get("mimetype") or "").lower()]
    if not capturas:
        raise ErrorEspejo("ESPEJO_SIN_COPIA", f"sin captura no HTML de {original}")
    ultimo = None
    for c in sorted(capturas, key=lambda c: c["timestamp"], reverse=True):
        archivo = f"{WAYBACK}/web/{c['timestamp']}id_/{c['original']}"
        try:
            datos = get(archivo, hosts, tope, 2)
            comprobar_contenido(datos, extension)
            if not c.get("digest"):
                raise ErrorEspejo("ESPEJO_COPIA_SIN_DIGEST", f"{archivo}: la captura no trae digest; no se puede verificar")
            if _sha1_b32(datos) != c["digest"]:
                raise ErrorEspejo("ESPEJO_COPIA_ALTERADA", f"{archivo}: SHA-1 {_sha1_b32(datos)} ≠ digest {c['digest']}")
        except ErrorEspejo as exc:
            ultimo = exc
            print(f"::warning::ESPEJO_COPIA {archivo}: {exc}")
            continue
        print(f"ESPEJO_ELEGIDA {archivo} (copia archivada de {original}, captura {c['timestamp']})")
        return {"url": archivo, "origen": "copia archivada (Wayback Machine)", "url_original": original, "captura": c["timestamp"],
                "digest_sha1_b32": c.get("digest", "")}, datos
    raise ultimo or ErrorEspejo("ESPEJO_SIN_COPIA", original)


def _directa(e: dict, get, hosts: list[str], tope: int) -> tuple[dict, bytes]:
    """D-202: URL directa con huella esperada; falla cerrado antes de escribir nada si sha256 o bytes no son los declarados."""
    ext = e.get("extension") or ""
    if e.get("tipo") == "copia_archivada" and e.get("oficial", False) is not False:
        raise ErrorEspejo("ESPEJO_DECLARACION", "una copia archivada no puede declararse oficial")
    if ext not in FORMATOS or not e.get("sha256_esperado") or not e.get("bytes_esperados"):
        raise ErrorEspejo("ESPEJO_DECLARACION", "la URL directa exige extension, sha256_esperado y bytes_esperados")
    datos = get(e["url"], hosts, tope)
    comprobar_contenido(datos, ext)
    if (sha256(datos), len(datos)) != (e["sha256_esperado"], int(e["bytes_esperados"])):
        raise ErrorEspejo("ESPEJO_HUELLA_INESPERADA", f"{e['url']}: sha256 {sha256(datos)} · {len(datos)} B ≠ "
                                                      f"{e['sha256_esperado']} · {e['bytes_esperados']} B")
    print(f"ESPEJO_ELEGIDA {e['url']}")
    dist = {"url": e["url"], "titulo": e.get("titulo", ""), "formato": ext, "extension": ext}
    if e.get("tipo") == "copia_archivada":  # 1.3.0: copia declarada (URL de la Wayback con su huella fijada)
        if not e.get("url_original") or not e.get("captura"):
            raise ErrorEspejo("ESPEJO_DECLARACION", "una copia archivada exige url_original y captura")
        dist.update({"origen": "copia archivada (Wayback Machine)", "url_original": e["url_original"], "captura": e["captura"]})
    elif e.get("tipo") not in (None, "original"):
        raise ErrorEspejo("ESPEJO_DECLARACION", f"tipo {e.get('tipo')!r}")
    return dist, datos


def espejar(territorio: str, salida: Path, get=_get, ruta_decl: Path = DECLARACION) -> dict:
    """Bajar, comprobar y medir; sin credenciales ni escritura remota."""
    e = declaracion(territorio, ruta_decl)
    hosts, tope = e["hosts_permitidos"], int(e["max_bytes"])
    if e.get("url") and not e.get("api_url"):
        dist, datos = _directa(e, get, hosts, tope)
    else:
        dist, datos = _por_catalogo(e, get, hosts, tope)
    salida.mkdir(parents=True, exist_ok=True)
    return _escribir(territorio, e, dist, datos, salida, get, hosts, tope)


def _por_catalogo(e: dict, get, hosts: list[str], tope: int) -> tuple[dict, bytes]:
    """T-449: la API de datos.gob.es y la primera candidata del año que sea un fichero de datos."""
    api = json.loads(get(e["api_url"], hosts, tope).decode("utf-8"))
    candidatas = candidatas_del_anyo(api, e["anyo"])
    print("ESPEJO_CANDIDATAS " + json.dumps([{"url": c["url"], "formato": c["formato"], "titulo": c["titulo"]} for c in candidatas],
                                           ensure_ascii=False))
    dist, datos, intentos, codigos = None, b"", [], set()
    for c in candidatas:
        try:
            datos = get(c["url"], hosts, tope)
            comprobar_contenido(datos, c["extension"])
        except ErrorEspejo as exc:
            intentos.append(f"{c['url']} → {exc.codigo}")
            codigos.add(exc.codigo)
            print(f"::warning::ESPEJO_INTENTO {c['url']}: {exc}")
            continue
        dist = c
        print(f"ESPEJO_ELEGIDA {c['url']}")
        break
    if dist is None and e.get("copias_archivadas"):
        for c in candidatas:
            try:
                copia, datos = copia_archivada(c["url"], c["extension"], get, hosts, tope)
            except ErrorEspejo as exc:
                intentos.append(f"copia archivada de {c['url']} → {exc.codigo}")
                codigos.add(exc.codigo)
                continue
            dist = {**c, **copia}
            break
    if dist is None:
        codigo = codigos.pop() if len(codigos) == 1 else "ESPEJO_SIN_FICHERO"  # el mismo motivo en todas, o «varios»
        raise ErrorEspejo(codigo, "ninguna candidata es un fichero de datos: " + "; ".join(intentos))
    return dist, datos


def _escribir(territorio: str, e: dict, dist: dict, datos: bytes, salida: Path, get, hosts: list[str], tope: int) -> dict:
    nombre = f"{e['fichero']}.{dist['extension']}"
    (salida / nombre).write_bytes(datos)
    tipo = "copia_archivada" if dist.get("origen") else "original"
    raiz = raiz_conjunto(e, tipo)
    piezas = [{"nombre": nombre, "clave": clave_r2(e["organismo"], e["anyo"], nombre, raiz), "origen_url": dist["url"],
               "titulo_catalogo": dist["titulo"], "sha256": sha256(datos), "bytes": len(datos),
               "oficial": tipo == "original", "tipo": tipo}]  # una copia archivada no es el original: oficial=false
    for k in ("origen", "url_original", "captura", "digest_sha1_b32"):  # copia archivada: el origen va declarado
        if dist.get(k):
            piezas[0][k] = dist[k]
    if dist["extension"] == "xlsx":
        volcado = salida / "volcado"
        volcado.mkdir(exist_ok=True)
        piezas[0]["volcado_csv"] = volcar_xlsx(datos, volcado)
    verif = e.get("verificacion") or {}
    if verif.get("url"):
        try:
            copia = {}
            try:
                pdf = get(verif["url"], hosts, tope, 2)
                comprobar_contenido(pdf, "pdf")
            except ErrorEspejo:
                if not e.get("copias_archivadas"):
                    raise
                copia, pdf = copia_archivada(verif["url"], "pdf", get, hosts, tope)
            nombre_pdf = f"{verif['fichero']}.pdf"
            (salida / nombre_pdf).write_bytes(pdf)
            piezas.append({"nombre": nombre_pdf, "clave": clave_r2(e["organismo"], e["anyo"], nombre_pdf, raiz),
                           "origen_url": copia.get("url", verif["url"]), "sha256": sha256(pdf), "bytes": len(pdf),
                           "oficial": not copia, "tipo": "copia_archivada" if copia else "original",
                           **{k: v for k, v in copia.items() if k != "url"}})
        except ErrorEspejo as exc:
            print(f"::warning::Verificación oficial no disponible ({exc}); el cuadre irá contra los escaños oficiales.")
    manifiesto = {
        "schema": "ddd-manifiesto-fuente/1.0",
        "territorio": territorio,
        "eleccion": e.get("eleccion", ""),
        "fecha_eleccion": e.get("fecha", ""),
        "catalogo": e.get("dataset_url") or e.get("url", ""),
        "medido": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "run": os.environ.get("GITHUB_RUN_ID", ""),
        "raiz": raiz,
        "piezas": piezas,
    }
    (salida / "manifiesto.json").write_text(json.dumps(manifiesto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifiesto


def _tipo_coherente(p: dict) -> str:
    tipo = p.get("tipo", "original")
    if tipo not in ("original", "copia_archivada") or (tipo == "original") != bool(p.get("oficial")):
        raise ErrorEspejo("ESPEJO_MANIFIESTO", f"{p.get('nombre')}: tipo {tipo!r} y oficial={p.get('oficial')!r} incoherentes")
    return tipo


def subir_espejo(territorio: str, salida: Path, aws=_aws, ruta_decl: Path = DECLARACION) -> dict:
    """Subir lo medido por `espejar`: piezas primero y manifiesto el último, todo condicional.

    Se evalúa cada pieza, no solo la principal. Nunca va una copia a `fuentes/` (D-198):
    - principal copia y `copias_archivadas_destino` = fuentes-archivadas (24-11): las copias, con su manifiesto, a esa raíz; un original del
      conjunto no se sube ahí (iría a fuentes/ en su propio espejo) y queda «no_subido»;
    - principal copia con `no_subir`: no se sube nada;
    - principal original y alguna copia (p. ej. el PDF de verificación sacado de la Wayback): se suben solo los originales, y el
      `manifiesto.json` de R2 lleva solo las piezas subidas, así R2 describe exactamente lo que guarda y no mezcla copias con oficiales.
      Las copias quedan en el manifiesto local, el artefacto y `subida.json` como «no_subido»."""
    e = declaracion(territorio, ruta_decl)
    destino_copias(e)
    mf = salida / "manifiesto.json"
    m = json.loads(mf.read_text(encoding="utf-8"))
    if m.get("territorio") != territorio or not m.get("piezas"):
        raise ErrorEspejo("ESPEJO_MANIFIESTO", "manifiesto de otro territorio o sin piezas")
    tipos = [_tipo_coherente(p) for p in m["piezas"]]
    originales = [p for p, t in zip(m["piezas"], tipos) if t == "original"]
    copias = [p for p, t in zip(m["piezas"], tipos) if t == "copia_archivada"]
    motivo = "copia archivada: solo se mide (decisión del propietario, 23-11)"
    archivada = tipos[0] == "copia_archivada" and destino_copias(e) == "fuentes-archivadas"
    if archivada:  # a fuentes-archivadas/ solo van copias; un original del conjunto (p. ej. el PDF) se ignora («no_subido»)
        originales, copias = copias, originales
    if archivada:
        motivo = "original en un conjunto archivado: no va a fuentes-archivadas/ (se espeja aparte)"
    for p in copias:
        print(f"::warning::ESPEJO_COPIA_NO_SUBIDA {p['clave']}: {motivo}")
    no_subidas = [{"clave": p["clave"], "sha256": p["sha256"], "bytes": p["bytes"], "r2": "no_subido"} for p in copias]
    if tipos[0] == "copia_archivada" and not archivada:
        resultado = {"territorio": territorio, "estado": {}, "subido": False, "motivo": motivo,
                     "piezas": no_subidas + [{"clave": p["clave"], "sha256": p["sha256"], "bytes": p["bytes"], "r2": "no_subido"}
                                             for p in originales]}
        (salida / "subida.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return resultado
    if not os.environ.get("R2_BUCKET") or not os.environ.get("R2_ACCOUNT_ID"):
        raise ErrorEspejo("ESPEJO_R2", "faltan R2_BUCKET o R2_ACCOUNT_ID")
    raiz = raiz_conjunto(e, tipos[0] if archivada else "original")
    if m.get("raiz", "fuentes") != raiz:
        raise ErrorEspejo("ESPEJO_MANIFIESTO", f"raíz {m.get('raiz')!r} ≠ {raiz!r}")
    prefijo = clave_r2(e["organismo"], e["anyo"], "x", raiz)[:-1]
    estado = {}
    for p in originales:
        f = salida / p["nombre"]
        if not p["clave"].startswith(prefijo) or p["clave"] != clave_r2(e["organismo"], e["anyo"], p["nombre"], raiz):
            raise ErrorEspejo("ESPEJO_NOMBRE_INVALIDO", f"{p['clave']} fuera de {prefijo}")
        if sha256(f.read_bytes()) != p["sha256"]:
            raise ErrorEspejo("ESPEJO_HUELLA_LOCAL", f"{p['nombre']} no cuadra con el manifiesto")
        estado[p["clave"]] = poner_si_no_existe(f, p["clave"], p["sha256"], aws)
    m_r2 = {**m, "piezas": originales}  # el manifiesto de R2 describe solo lo que hay en R2
    mf_r2 = salida / "manifiesto-r2.json"
    mf_r2.write_text(json.dumps(m_r2, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    clave_m = clave_r2(e["organismo"], e["anyo"], "manifiesto.json", raiz)
    if sha_remoto(clave_m, aws) is None:
        estado[clave_m] = poner_si_no_existe(mf_r2, clave_m, sha256(mf_r2.read_bytes()), aws)
    else:
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            r = aws(["s3", "cp", f"s3://{os.environ['R2_BUCKET']}/{clave_m}", str(Path(td) / "m.json"), "--only-show-errors"])
            if r.returncode != 0:
                raise ErrorEspejo("ESPEJO_R2", f"no se pudo leer {clave_m}")
            remoto = json.loads((Path(td) / "m.json").read_text(encoding="utf-8"))
        if _piezas_clave(remoto) != _piezas_clave(m_r2):
            raise ErrorEspejo("ESPEJO_MANIFIESTO_DISTINTO", f"{clave_m} ya existe con otras piezas")
        estado[clave_m] = "ya_estaba"
    resultado = {"territorio": territorio, "estado": estado, "subido": True,
                 "piezas": [{"clave": p["clave"], "sha256": p["sha256"], "bytes": p["bytes"], "r2": estado[p["clave"]]} for p in originales]
                 + no_subidas}
    (salida / "subida.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return resultado


# ---------------------------------------------------------------- descubrir (solo lectura) ----------------------------------------------------
DATOS_EXT = ("xlsx", "xls", "csv", "zip", "json", "ods")
ENLACE_RE = re.compile(r"""(?:href|src)\s*=\s*["']([^"'#]+)["']|(https://[^\s"'<>\\]+)""", re.I)


class _SinRedireccion(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # el 30x llega como HTTPError y se anota


def _peticion(url: str, tope: int) -> tuple[int, dict, bytes]:
    """Una petición sin seguir redirecciones: (estado, cabeceras, cuerpo hasta `tope`)."""
    import urllib.error

    opener = urllib.request.build_opener(_SinRedireccion())
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    try:
        with opener.open(req, timeout=60) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read(tope + 1)
    except urllib.error.HTTPError as exc:
        return exc.code, {k.lower(): v for k, v in (exc.headers or {}).items()}, (exc.read(65536) if exc.fp else b"")


def host_sondeable(url: str, sufijos: list[str]) -> bool:
    u = urllib.parse.urlparse(url)
    h = (u.hostname or "").lower()
    return u.scheme == "https" and any(h == s or h.endswith("." + s) for s in sufijos)


def seguir(url: str, sufijos: list[str], tope: int, peticion=_peticion) -> dict:
    """Pide `url` anotando cada salto; solo sigue redirecciones https dentro de los sufijos, como mucho MAX_REDIRECCIONES."""
    saltos = []
    actual = url
    for _ in range(MAX_REDIRECCIONES + 1):
        if not host_sondeable(actual, sufijos):
            return {"url": url, "saltos": saltos, "final": actual, "estado": None, "motivo": "fuera de los sufijos permitidos", "cuerpo": b""}
        try:
            estado, cab, cuerpo = peticion(actual, tope)
        except Exception as exc:  # noqa: BLE001 - se anota y se sigue con la siguiente página
            return {"url": url, "saltos": saltos, "final": actual, "estado": None, "motivo": f"{type(exc).__name__}: {exc}"[:200], "cuerpo": b""}
        if 300 <= estado < 400 and cab.get("location"):
            destino = urllib.parse.urljoin(actual, cab["location"])
            saltos.append({"estado": estado, "a": destino})
            actual = destino
            continue
        return {"url": url, "saltos": saltos, "final": actual, "estado": estado, "tipo": cab.get("content-type", ""),
                "cuerpo": cuerpo[: tope + 1], "motivo": ""}
    return {"url": url, "saltos": saltos, "final": actual, "estado": None, "motivo": "demasiadas redirecciones", "cuerpo": b""}


def enlaces(texto: str, base: str) -> list[str]:
    vistos = []
    texto = texto.replace("\\/", "/")  # JSON escapa las barras: https:\/\/…
    for m in ENLACE_RE.finditer(texto):
        u = urllib.parse.urljoin(base, (m.group(1) or m.group(2) or "").strip().replace("\\/", "/"))
        if u not in vistos:
            vistos.append(u)
    return vistos


def _es_dato(url: str) -> bool:
    camino = urllib.parse.unquote(urllib.parse.urlparse(url).path).lower()
    return camino.rsplit(".", 1)[-1] in DATOS_EXT


def _interesa(url: str, anyo: int) -> bool:
    u = urllib.parse.urlparse(url)
    t = urllib.parse.unquote(u.path + "?" + u.query).lower()  # el host no cuenta («elecciones.castillalamancha.es» no es una pista)
    return bool(re.search(rf"(?<!\d){int(anyo)}(?!\d)", t)) or "auton" in t or "elecci" in t or "cortes" in t


def descubrir(territorio: str, salida: Path, peticion=_peticion, ruta_decl: Path = DECLARACION) -> dict:
    """Solo lectura: sondea páginas oficiales y mide los ficheros candidatos; no escribe fuera de `salida` ni sube nada."""
    e = declaracion(territorio, ruta_decl)
    d = e.get("descubrir") or {}
    paginas, sufijos = list(d.get("paginas") or []), list(d.get("sufijos_host") or [])
    if not paginas or not sufijos:
        raise ErrorEspejo("ESPEJO_DECLARACION", "descubrir exige `paginas` y `sufijos_host`")
    tope, anyo = int(e["max_bytes"]), int(e["anyo"])
    oficiales = list(d.get("sufijos_oficiales") or [])  # el resto (medios) se marca NO oficial; web.archive.org: copia de lo original
    max_pag, max_cand = int(d.get("max_paginas", 40)), int(d.get("max_candidatas", 10))
    sondeadas, candidatas, pendientes, hechas = [], [], list(paginas), set()
    while pendientes and len(sondeadas) < max_pag:
        url = pendientes.pop(0)
        if url in hechas:
            continue
        hechas.add(url)
        tope_pag = int(d.get("tope_pagina", 2_000_000))
        r = seguir(url, sufijos, tope_pag, peticion)
        cuerpo = r.pop("cuerpo")
        r["bytes"] = len(cuerpo)
        r["truncada"] = len(cuerpo) > tope_pag
        if r["estado"] == 200 and cuerpo:  # páginas de medios: huella y filas de tabla, para fijar la fuente después por PR
            r["sha256"] = sha256(cuerpo)
            r["filas_tabla"] = cuerpo.lower().count(b"<tr")
        sondeadas.append(r)
        if r["estado"] != 200 or not cuerpo:
            continue
        if urllib.parse.urlparse(r["final"]).path.startswith("/cdx/"):
            filas = capturas_cdx(cuerpo)
            r["capturas"] = len(filas)
            for c in filas:
                if "html" in (c.get("mimetype") or "").lower() or not _es_dato(c.get("original", "")):
                    continue
                u = f"{WAYBACK}/web/{c['timestamp']}id_/{c['original']}"
                if _interesa(c["original"], anyo) and u not in candidatas:
                    candidatas.append(u)
            continue
        for u in enlaces(cuerpo.decode("utf-8", "replace"), r["final"]):
            if not host_sondeable(u, sufijos) or not _interesa(u, anyo):
                continue
            if _es_dato(u):
                if u not in candidatas:
                    candidatas.append(u)
            elif url in paginas and u not in hechas and u not in pendientes:
                pendientes.append(u)  # un nivel más desde las páginas declaradas
    medidas = []
    for u in candidatas[:max_cand]:
        r = seguir(u, sufijos, tope, peticion)
        cuerpo = r.pop("cuerpo")
        origen = u.split("id_/", 1)[1] if u.startswith(f"{WAYBACK}/web/") and "id_/" in u else u
        h = (urllib.parse.urlparse(origen).hostname or "").lower()
        r["oficial"] = any(h == x or h.endswith("." + x) for x in oficiales)
        r["copia_archivada"] = origen != u
        r.update({"bytes": len(cuerpo), "es_html": es_html(cuerpo), "firma": cuerpo[:8].hex(),
                  "sha256": sha256(cuerpo) if r["estado"] == 200 and len(cuerpo) <= tope else None})
        medidas.append(r)
    resultado = {"territorio": territorio, "anyo": anyo, "paginas": sondeadas, "candidatas": medidas,
                 "candidatas_sin_medir": candidatas[max_cand:],
                 "ficheros_de_datos": [m["final"] for m in medidas if m["estado"] == 200 and not m["es_html"] and m["bytes"]]}
    salida.mkdir(parents=True, exist_ok=True)
    (salida / "descubrimiento.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return resultado


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for c in ("espejar", "subir", "descubrir"):
        p = sub.add_parser(c)
        p.add_argument("--territorio", required=True)
        p.add_argument("--salida", required=True, type=Path)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "descubrir":
            print("ESPEJO_DESCUBRIR " + json.dumps(descubrir(a.territorio, a.salida), ensure_ascii=False, sort_keys=True))
        elif a.cmd == "espejar":
            # El log es la vía para leer la huella desde la sesión cloud (los artefactos no se descargan allí).
            print("ESPEJO_MANIFIESTO " + json.dumps(espejar(a.territorio, a.salida), ensure_ascii=False, sort_keys=True))
        else:
            print("ESPEJO_SUBIDA " + json.dumps(subir_espejo(a.territorio, a.salida), ensure_ascii=False, sort_keys=True))
    except ErrorEspejo as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
