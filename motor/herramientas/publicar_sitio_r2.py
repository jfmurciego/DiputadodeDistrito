"""Sube la web y sus datos propios (plan B del mapa) al bucket público del sitio en R2 y reescribe su índice (T-430, D-193/D-194, paso 2 de REDISENO_R2 §9).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.3.0 · FECHA: 2026-12-02 · ESTADO: candidato
ANTERIOR: archivo/legacy/herramientas/publicar_sitio_r2_v1.2.1_20261201.py
CAMBIOS 1.3.0 (T-674, E6 de la lista de corte a Cloudflare): el sitio de R2 lleva también los datos propios que el visor lee en su plan B (T-671, `explorar.js`
  1.15.0: si falla `datos.diputadodedistrito.es`, vuelve a rutas relativas del sitio, `ACT=null`): los árboles `datos/`, `data/`, `v2/datos/` y `mapa/datos/` del
  sitio candidato, con su sha256 en el índice `_sitio/actual.json` como el resto, salvo `datos/calles/` (Busca tu distrito, `DATOS_NO_PLAN_B`, aparte).
  Antes se excluían todos y, tras el corte, un fallo de `datos.` dejaba el mapa sin datos a los que volver. Sin `v2/datos/provincias.json`, `v2/datos/comunidades.json`
  o `datos/INDEX.json` (lo que el mapa necesita para arrancar) aborta con `DATOS_PLAN_B_INCOMPLETO` antes de subir nada. El log registra el recuento
  («datos propios del sitio (plan B): N ficheros incluidos»; el índice lo repite en `datos_propios`). `clave_valida` ya no veta esos árboles (sí `datos/calles/`).
CAMBIOS 1.2.1 (T-620): `plan` salta `_sitio/ficheros.sha256` (`FICHEROS_DE_P40`), la lista de huellas que P40 deja en el sitio con
  `version_sitio.py escribir` (desde #1132) para comprobar el tar de Pages y la vuelta atrás; es de P40, no de la web pública, y el índice
  `_sitio/actual.json` ya lleva el sha256 de todo lo subido. Antes `clave_valida` la rechazaba y el job abortaba con RUTA_NO_VALIDA.
  Solo esa ruta exacta: cualquier otra bajo `_sitio/` sigue siendo RUTA_NO_VALIDA, y como clave de bucket (subir, borrar) sigue sin ser válida.
CAMBIOS 1.2.0 (T-604, R3 de la lista de corte a Cloudflare): el `mapa/datos.json` del propio sitio ya no puede ir vacío. `comprobar_datos_json_sitio`
  exige `{"actual": <https://…/actual.json>}` (misma regla que `explorar.js`) y `DATOS_JSON_SITIO` aborta; lo llaman `plan` (antes de subir nada)
  y `preparar_portada_v4.py` (1.1.0), que P40 ya ejecuta al construir el sitio, antes de desplegar Pages.
CAMBIOS 1.1.0 (T-533, F-2 de T-509): `mapa/datos.json` de lo que sube a R2 ya no va vacío. El del repo sigue en `{"actual": ""}` (Pages sirve los datos
  por ruta relativa); al bucket va `{"actual": <índice de datos>}`, por defecto `https://datos.diputadodedistrito.es/web/actual/actual.json`
  (la que escribe `publicar_datos_web.py`), o la de `DATOS_WEB_ACTUAL` / `--datos-actual`. Una dirección que el visor no aceptaría
  (misma regla que `explorar.js`) aborta antes de subir nada. El índice `_sitio/actual.json` lleva el sha256 de lo subido.
MOTIVO: D-193: la web se sirve desde R2 (bucket `ddd-web-sitio`), no desde GitHub Pages; los datos ya van a `ddd-web-datos` (#957).
  Mientras dure el ensayo, P40 sube a los dos sitios (Pages y R2) a la vez.
QUÉ HACE: del sitio candidato que ya monta P40 toma TODO (también los árboles de datos, que desde 1.3.0 son el plan B del mapa; los sirve además
  `datos.diputadodedistrito.es`, que es su origen normal) salvo `datos/calles/`, y lo deja en la raíz del bucket con su ruta de hoy, solo la versión vigente (D-188):
  (1) sube los ficheros cuyo sha256 difiere del índice `_sitio/actual.json`, primero imágenes, estilos y código y las páginas HTML al
  final (una página nueva nunca apunta a un fichero que aún no está); (2) los vuelve a bajar y exige su sha256; (3) borra lo que salió
  del índice; (4) escribe el índice (lo lee solo P40: si el borrado falla a medias, el índice viejo los sigue listando y se reintentan).
  Son «datos» solo los cuatro árboles que sirve `datos.`; lo demás es web, también los ficheros propios de páginas opcionales como
  `congreso/data/` (piloto analítico, opt-in), que no están en el índice de datos. Caché de 60 s en todo (la marca de caché larga para estilos y código es de T-441, aparte).
  GUARDA DEL BORRADO (antes de escribir nada, como #957): solo claves relativas sin «..», vacías, absolutas ni dentro de `datos/calles/` o del índice; sin `--permitir-borrado` aborta si sobran más de `TOPE_BORRAR_FICHEROS` o, a partir de `TOPE_BORRAR_MINIMO`, más del
  `TOPE_BORRAR_PCT` % del índice previo; un sitio sin `index.html` en la raíz no se publica. El bucket del sitio no puede ser el de trabajo
  (`R2_BUCKET`) ni el de datos (`R2_WEB_BUCKET`). Sin `R2_SITIO_BUCKET` no hace nada y sale 0.
USO: python motor/herramientas/publicar_sitio_r2.py --sitio /tmp/site-candidate [--bucket B] [--p40-run N] [--simular] [--permitir-borrado]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from herramientas.publicar_datos_web import ARBOLES_COMUNES, R2, DatosWebError, sha256

INDICE = "_sitio/actual.json"
CACHE = "public, max-age=60"
DATOS_ACTUAL = "https://datos.diputadodedistrito.es/web/actual/actual.json"
FICHERO_DATOS_ACTUAL = "mapa/datos.json"
DATOS_NO_PLAN_B = ("datos/calles",)  # T-674: Busca tu distrito (cientos de ficheros, otra bandera): no es plan B del mapa y no va al sitio
DATOS_MINIMOS_PLAN_B = ("v2/datos/provincias.json", "v2/datos/comunidades.json", "datos/INDEX.json")  # sin ellos el mapa no arranca (explorar.js 1.15.0)
FICHEROS_DE_P40 = frozenset({"_sitio/ficheros.sha256"})  # T-620: huella del sitio de P40 (version_sitio.LISTA); no se sube a la web
TOPE_BORRAR_FICHEROS = 50
TOPE_BORRAR_PCT = 10
TOPE_BORRAR_MINIMO = 5
TIPOS_SITIO = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
               ".mjs": "text/javascript; charset=utf-8", ".json": "application/json", ".webp": "image/webp", ".png": "image/png",
               ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".svg": "image/svg+xml", ".ico": "image/x-icon", ".woff2": "font/woff2",
               ".woff": "font/woff", ".txt": "text/plain; charset=utf-8", ".md": "text/markdown; charset=utf-8", ".xml": "application/xml",
               ".csv": "text/csv; charset=utf-8", ".geojson": "application/geo+json", ".pdf": "application/pdf"}


def es_dato(ruta: str) -> bool:
    return any(ruta == a or ruta.startswith(a + "/") for a in ARBOLES_COMUNES)


def es_no_plan_b(ruta: str) -> bool:
    return any(ruta == a or ruta.startswith(a + "/") for a in DATOS_NO_PLAN_B)


def clave_valida(ruta: str) -> bool:
    partes = ruta.split("/")
    return (bool(ruta) and not ruta.startswith("/") and "\\" not in ruta and ".." not in partes and "" not in partes
            and not es_no_plan_b(ruta) and not ruta.startswith("_sitio/"))


def valida_datos_actual(url: str) -> str:
    """Misma regla que `mapa/explorar.js` (leerDatosActual): https, host, ruta sin «?» ni «#», acabada en actual.json."""
    if not re.fullmatch(r"https://[a-z0-9.-]+/[^?#\s]*actual\.json", url or ""):
        raise DatosWebError(f"DATOS_ACTUAL_NO_VALIDA: {url!r}; el visor en R2 no encontraría sus datos")
    return url


def comprobar_datos_json_sitio(sitio: Path) -> str:
    """T-604: el `mapa/datos.json` del sitio candidato lleva una dirección válida en `actual`; vacío, ausente o inválido -> DATOS_JSON_SITIO."""
    f = sitio / FICHERO_DATOS_ACTUAL
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise DatosWebError(f"DATOS_JSON_SITIO: {FICHERO_DATOS_ACTUAL} ilegible o ausente ({type(exc).__name__})") from exc
    actual = d.get("actual") if isinstance(d, dict) else None
    if not isinstance(actual, str) or not actual.strip():
        raise DatosWebError(f"DATOS_JSON_SITIO: `actual` vacío o ausente en {FICHERO_DATOS_ACTUAL}; el mapa no encontraría sus datos")
    try:
        return valida_datos_actual(actual.strip())
    except DatosWebError as exc:
        raise DatosWebError(f"DATOS_JSON_SITIO: {exc}") from exc


def plan(sitio: Path, datos_actual: str = "", tmp: Path | None = None) -> dict[str, tuple[str, Path]]:
    """Ruta -> (sha256, origen). `mapa/datos.json` se sustituye por el de R2 (T-533) en un fichero de `tmp`; el del sitio no se toca."""
    if not (sitio / "index.html").is_file():
        raise DatosWebError("SITIO_SIN_PORTADA: el sitio candidato no tiene index.html en la raíz; no se publica ni se borra nada")
    comprobar_datos_json_sitio(sitio)
    out = {}
    for p in sorted(sitio.rglob("*")):
        if p.is_file():
            ruta = p.relative_to(sitio).as_posix()
            if ruta in FICHEROS_DE_P40:
                continue
            if es_no_plan_b(ruta):
                continue
            if not clave_valida(ruta):
                raise DatosWebError(f"RUTA_NO_VALIDA: {ruta!r}")
            out[ruta] = (sha256(p.read_bytes()), p)
    if tmp is not None:
        f = tmp / "datos.json"
        f.write_bytes((json.dumps({"actual": valida_datos_actual(datos_actual or DATOS_ACTUAL)}) + "\n").encode("utf-8"))
        out[FICHERO_DATOS_ACTUAL] = (sha256(f.read_bytes()), f)
    return out


def comprobar_datos_plan_b(locales: dict) -> int:
    """T-674: el sitio que se sube lleva lo mínimo del plan B del mapa; devuelve cuántos ficheros de datos propios incluye."""
    faltan = [r for r in DATOS_MINIMOS_PLAN_B if r not in locales]
    if faltan:
        raise DatosWebError(f"DATOS_PLAN_B_INCOMPLETO: el sitio candidato no trae {', '.join(faltan)}; tras el corte el mapa no tendría datos propios a los que volver")
    return sum(1 for r in locales if es_dato(r))


def comprobar_borrado(previo: dict[str, str], sobran: list[str], permitir: bool) -> None:
    malas = [r for r in sobran if not clave_valida(r)]
    if malas:
        raise DatosWebError(f"CLAVE_NO_BORRABLE: {malas[0]!r} (y {len(malas) - 1} más); no se borra nada")
    if permitir:
        return
    if len(sobran) > TOPE_BORRAR_FICHEROS or (len(sobran) > TOPE_BORRAR_MINIMO and 100 * len(sobran) > TOPE_BORRAR_PCT * len(previo)):
        raise DatosWebError(f"BORRADO_MASIVO: {len(sobran)} de {len(previo)} ficheros; no se publica ni se borra nada (anulación: --permitir-borrado)")


class R2Sitio(R2):
    """Como el cliente de datos, con los tipos de una web (HTML, CSS, JS, imágenes)."""

    def escribir(self, clave: str, origen: Path, cache: str) -> None:
        from herramientas.publicar_datos_web import _aws
        tipo = TIPOS_SITIO.get(origen.suffix.lower(), "application/octet-stream")
        r = _aws(["cp", str(origen), f"s3://{self.bucket}/{clave}", "--cache-control", cache, "--content-type", tipo])
        if r.returncode != 0:
            raise DatosWebError(f"R2_ESCRITURA: {clave}: {r.stderr.strip()[:300]}")


def publicar(sitio: Path, r2, p40_run: str = "", simular: bool = False, ahora: str = "", permitir_borrado: bool = False,
             datos_actual: str = "") -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        return _publicar(sitio, r2, p40_run, simular, ahora, permitir_borrado, datos_actual, Path(tmp))


def _publicar(sitio, r2, p40_run, simular, ahora, permitir_borrado, datos_actual, tmp) -> dict:
    locales = plan(sitio, datos_actual, tmp)
    n_datos = comprobar_datos_plan_b(locales)  # antes de subir nada
    nuevo = {"version_formato": 1, "publicado": ahora or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "p40_run": p40_run,
             "datos_propios": n_datos, "ficheros": {r: h for r, (h, _) in locales.items()}}
    previo_b = r2.leer(INDICE)
    previo = (json.loads(previo_b).get("ficheros") or {}) if previo_b else {}
    subir = [(r, h, p) for r, (h, p) in locales.items() if previo.get(r) != h]
    subir.sort(key=lambda x: (x[0].endswith(".html"), x[0]))  # páginas al final
    sobran = sorted(set(previo) - set(locales))
    print(f"[sitio_r2] datos propios del sitio (plan B): {n_datos} ficheros incluidos")
    print(f"[sitio_r2] {len(locales)} ficheros; {len(subir)} a subir; {len(sobran)} a borrar; simular={simular}")
    comprobar_borrado(previo, sobran, permitir_borrado)
    if simular:
        return nuevo
    for r, _, p in subir:
        r2.escribir(r, p, CACHE)
    malos = [r for r, h, _ in subir if sha256(r2.leer(r) or b"") != h]
    if malos:
        raise DatosWebError(f"SHA256_TRAS_SUBIR: {len(malos)} ficheros no casan (p. ej. {malos[0]}); el índice no cambia")
    # El índice del sitio no lo lee la web (solo P40): se borra ANTES de escribirlo, para que un borrado a medias no deje huérfanos
    # (el índice viejo los sigue listando y el siguiente P40 los vuelve a intentar).
    for r in sobran:
        assert clave_valida(r)
        r2.borrar(r)
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "actual.json"
        p.write_text(json.dumps(nuevo, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        r2.escribir(INDICE, p, CACHE)
        if r2.leer(INDICE) != p.read_bytes():
            raise DatosWebError("INDICE_DISTINTO tras escribirlo")
    print(f"[sitio_r2] {INDICE} escrito; {len(sobran)} ficheros viejos borrados")
    return nuevo


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sitio", type=Path, required=True)
    ap.add_argument("--bucket", default=os.environ.get("R2_SITIO_BUCKET", ""))
    ap.add_argument("--p40-run", default=os.environ.get("GITHUB_RUN_ID", ""))
    ap.add_argument("--datos-actual", default=os.environ.get("DATOS_WEB_ACTUAL", ""), help="dirección del índice de datos para mapa/datos.json")
    ap.add_argument("--simular", action="store_true")
    ap.add_argument("--permitir-borrado", action="store_true", help="anula el tope de borrado (solo a mano, con permiso)")
    a = ap.parse_args(argv)
    if not a.bucket:
        print("[sitio_r2] sin R2_SITIO_BUCKET: no se sube nada (ensayo opcional)")
        return 0
    otros = {os.environ.get("R2_BUCKET", ""), os.environ.get("R2_WEB_BUCKET", "")} - {""}
    if a.bucket in otros:
        print(f"::error::BUCKET_AJENO: R2_SITIO_BUCKET ({a.bucket}) es el bucket de trabajo o el de datos; no se toca")
        return 1
    try:
        publicar(a.sitio, R2Sitio(a.bucket), a.p40_run, a.simular, permitir_borrado=a.permitir_borrado, datos_actual=a.datos_actual)
    except DatosWebError as exc:
        print(f"::error::{exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
