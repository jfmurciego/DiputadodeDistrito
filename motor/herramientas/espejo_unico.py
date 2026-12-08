#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Espejo único desde el ordenador del propietario: baja SOLO lo que falta, de cualquier edición o fuente oficial que declaren los índices (T-711).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.6
CAMBIOS: 1.0.6 (T-762 5/5): solo el sha256 de `espejo_ine_ogc.py` en AYUDANTES (1.3.2: `cobertura --escribir` en archivo/docs/ESTUDIOS/T683_ESPEJO_INE/).
CAMBIOS: 1.0.5 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/herramientas/espejo_unico_v1.0.5_20261208.py
ANTERIOR (1.0.5): archivo/legacy/herramientas/espejo_unico_v1.0.4_20261207.py
NOMBRE DE VERSIÓN: Espejo único de fuentes oficiales (OGC del INE por edición + Censo 2011)
FECHA: 2026-12-08
ESTADO: candidato
ANTERIOR (1.0.4): legacy/herramientas/espejo_unico_v1.0.3_20261207.py
CAMBIOS: 1.0.4 (T-750b): solo el sha256 de `espejo_ine_ogc.py` en AYUDANTES (su ruta al catálogo pasa a `datos/fuentes/`). 1.0.3 (T-599): solo el sha256 de `subir_fuentes_r2.py` en AYUDANTES (1.3.1: el 29005 se toma de su release aunque no tenga MANIFIESTO.json). 1.0.2 (T-747c): solo el sha256 de `subir_fuentes_r2.py` en AYUDANTES (1.3.0: `65034.csv.zip` desde el repositorio y cada pieza con su resultado). 1.0.1 (T-599): solo el sha256 de `subir_fuentes_r2.py` en AYUDANTES (1.2.0 añade `29005.csv` al grupo padron; este espejo sigue saltando las tablas csv_bdsc, que van por su propio guion). 1.0.0: fichero nuevo (T-711). Sustituye a los guiones de T-683/T-683c (docs/ESTUDIOS/T683_ESPEJO_INE) y de T-691 (docs/ESTUDIOS/T691_ESPEJO_CENSO2011): en vez de una lista escrita a mano por guion, lee
  `motor/orchestracion/espejo_ine_ogc_secciones.json` (todas las ediciones y sus 52/53 piezas) y `motor/orchestracion/fuentes_r2.json` (las piezas que P76 toma del release, `subir_fuentes_r2.seleccionar_piezas`), mira
  qué assets ya tiene cada release y baja únicamente los que faltan. Reutiliza `espejo_ine_ogc` (huella_normalizada, validar_provincia, ediciones) y `subir_fuentes_r2` (RELEASE_TAG, seleccionar_piezas): no copia su lógica.
MOTIVO: Interior, el INE y otros portales rechazan la nube y los runners; la descarga se hace desde casa del propietario. Dos guiones con dos listas se quedaban viejos cada vez que se añadía una edición.
GARANTÍAS (las de T-683 y T-691): dos descargas comparadas (OGC: iguales o solo difieren en el `timeStamp` de primer nivel, comprobado sobre el texto y con la huella normalizada compartida); sha256 y bytes contra el índice;
  MANIFIESTO.json con `sha256` real y `sha256_normalizado` (en lo que no es JSON, la normalizada es la real); un release por fuente y edición; nunca sobrescribe (solo sube lo que el release no tiene, y un release con
  MANIFIESTO publicado no admite piezas nuevas); PARA con su motivo si una huella no coincide. Una sola pieza fallida en un release no deja subir nada de ese release.
USO (lo lanzan los guiones espejo_mac.sh / espejo_windows.ps1 de docs/ESTUDIOS/T711_ESPEJO_UNICO, que traen este fichero y los ayudantes con su sha256):
  --en-seco         lista lo que falta y nada más (lee los índices y los releases; no baja ni sube)
  --solo-bajar      baja, compara y valida, escribe los MANIFIESTO en el directorio de trabajo y NO toca ningún release
  --solo TAG        solo ese release (repetible), p. ej. fuente-ine-ogc-secciones-2023
SALIDA: 0 = todo en su sitio; 1 = parada con motivo (el bloque RESUMEN sale igual, con la línea PARADA).
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
from dataclasses import dataclass
from pathlib import Path
import sys as _sys_t754  # noqa: E402
from pathlib import Path as _Path_t754  # noqa: E402
if str(_Path_t754(__file__).resolve().parents[1]) not in _sys_t754.path:  # T-754: los paquetes viven en motor/
    _sys_t754.path.insert(0, str(_Path_t754(__file__).resolve().parents[1]))
try:  # T-754: dentro del repositorio; fuera (guion del Mac/Windows) no se trae rutas_logicas
    from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)
except ImportError:  # pragma: no cover
    def raiz_motor(root):  # noqa: E302  (T-754: misma regla que herramientas/rutas_logicas.raiz_motor)
        root = Path(root)
        return root / "motor" if (root / "motor").is_dir() else root

try:  # dentro del repositorio; el guion lo ejecuta fuera con --fuera-del-repositorio y los trae con su sha256
    from herramientas import espejo_ine_ogc as esp
    from herramientas import subir_fuentes_r2 as S
except ImportError:  # pragma: no cover
    esp = S = None

REPOSITORIO = "jfmurciego/DiputadodeDistrito"
UA = "DiputadoDeDistrito/2.1 (+espejo INE)"
# sha256 de los ayudantes que se descargan fuera del repositorio; un test comprueba que son los de los ficheros (cambiar un ayudante obliga a regenerar el guion)
AYUDANTES = {
    "motor/herramientas/espejo_ine_ogc.py": "b7874feb943bdd6b11ac3c7d7dde1b88b90120a98cd2952e3cc8bb6c9655c982",
    "motor/herramientas/subir_fuentes_r2.py": "cfd34e6c8a247faff0b25fc3bf93a993a264c2037603aa71bbe95710a5994d69",
}
INDICES = ("motor/orchestracion/espejo_ine_ogc_secciones.json", "motor/orchestracion/fuentes_r2.json")
MAX_SEG = {"ogc": 600, "fuente": 1800, "padron": 7200}
TRABAJO = Path.home() / "ddd-espejo"


class Parada(Exception):
    def __init__(self, codigo: str, mensaje: str):
        super().__init__(f"{codigo}: {mensaje}")
        self.codigo = codigo


@dataclass
class Pieza:
    tag: str
    familia: str  # ogc | fuente
    edicion: int
    nombre: str  # cpro (ogc, «padron» incluido) o nombre de la ficha de fuentes_r2.json
    asset: str
    url: str
    sha256: "str | None" = None
    bytes: "int | None" = None
    normalizado: "str | None" = None
    contenido_sha256: "str | None" = None

    @property
    def es_padron(self) -> bool:
        return self.familia == "ogc" and self.nombre == "padron"

    @property
    def max_seg(self) -> int:
        return MAX_SEG["padron" if self.es_padron else self.familia]


# ---- índices -> piezas (sin listas escritas a mano) ---------------------------------------------------------------------------
def piezas_del_indice(ogc: dict, fuentes: dict) -> "list[Pieza]":
    piezas = []
    for e in esp.ediciones(ogc):
        for p in e["piezas"]:
            piezas.append(Pieza(e["release_tag"], "ogc", int(e["edicion"]), str(p["cpro"]), p["asset"], p["url"], p.get("sha256"), p.get("bytes"),
                                p.get("sha256_normalizado"), p.get("contenido_sha256")))
    anio = int(S.RELEASE_TAG.rsplit("-", 1)[1])
    for q in S.seleccionar_piezas(fuentes):
        if "/csv_bdsc/" in q.url:  # la tabla 30832 es dinámica y nunca va por release (D-126)
            continue
        piezas.append(Pieza(S.RELEASE_TAG, "fuente", anio, q.nombre, S._asset(q), q.url, q.sha256, q.bytes, q.sha256))
    return piezas


def agrupar(piezas: "list[Pieza]", solo=()) -> "dict[str, list[Pieza]]":
    res: dict = {}
    for p in piezas:
        if not solo or p.tag in solo:
            res.setdefault(p.tag, []).append(p)
    if solo and set(solo) - set(res):
        raise Parada("TAG_DESCONOCIDO", f"{sorted(set(solo) - set(res))}; los índices declaran {sorted({p.tag for p in piezas})}")
    return res


# ---- entorno (gh, curl, reloj): se sustituye en los tests ----------------------------------------------------------------------
class Entorno:
    def gh_json(self, args):
        p = subprocess.run(["gh", "api", *args], capture_output=True, text=True)
        if p.returncode == 0:
            return json.loads(p.stdout)
        if "404" in p.stderr or "Not Found" in p.stderr:
            return None
        raise Parada("RELEASE_ILEGIBLE", p.stderr.strip()[:300])

    def gh_bytes(self, args) -> bytes:
        p = subprocess.run(["gh", "api", "-H", "Accept: application/vnd.github.raw", *args], capture_output=True)
        if p.returncode != 0:
            raise Parada("GH_FALLO", p.stderr.decode("utf-8", "replace").strip()[:300])
        return p.stdout

    def gh_fichero(self, args, destino: Path) -> None:
        with open(destino, "wb") as fh:
            p = subprocess.run(["gh", "api", "-H", "Accept: application/octet-stream", *args], stdout=fh, stderr=subprocess.PIPE)
        if p.returncode != 0:
            raise Parada("GH_FALLO", p.stderr.decode("utf-8", "replace").strip()[:300])

    def descargar_una(self, url: str, destino: Path, max_seg: int) -> bool:
        return subprocess.run(["curl", "-fsS", "--proto", "=https", "--proto-redir", "=https", "--max-time", str(max_seg), "-A", UA, "-o", str(destino), url], stdin=subprocess.DEVNULL).returncode == 0

    def dormir(self, seg: int) -> None:
        time.sleep(seg)

    def crear_release(self, tag: str, cuerpo: str) -> int:
        j = subprocess.run(["gh", "api", "-X", "POST", f"repos/{REPOSITORIO}/releases", "-f", f"tag_name={tag}", "-f", f"name={tag}", "-f", "target_commitish=main", "-f", f"body={cuerpo}"],
                           capture_output=True, text=True)
        if j.returncode != 0:
            raise Parada("RELEASE_NO_CREADO", j.stderr.strip()[:300])
        try:
            ident = json.loads(j.stdout).get("id")
        except (ValueError, AttributeError):
            ident = None
        if not isinstance(ident, int) or isinstance(ident, bool):  # nunca un JSON de error dentro de una URL
            raise Parada("RELEASE_NO_CREADO", f"{tag}: gh no devolvió un id numérico")
        return ident

    def subir(self, rel_id: int, ruta: Path, asset: str, tipo: str) -> None:
        token = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True).stdout.strip()
        r = subprocess.run(["curl", "-fsS", "--proto", "=https", "--proto-redir", "=https", "-X", "POST", "-H", "@-", "-H", "Accept: application/vnd.github+json", "-H", f"Content-Type: {tipo}", "--data-binary", f"@{ruta}",
                            "-o", os.devnull, f"https://uploads.github.com/repos/{REPOSITORIO}/releases/{rel_id}/assets?name={urllib.parse.quote(asset, safe='')}"],
                           input=f"Authorization: Bearer {token}", text=True, capture_output=True)  # el token por la entrada estándar: ni en los argumentos ni en `ps`; sin salto de línea
        if r.returncode != 0:
            raise Parada("SUBIDA_FALLIDA", f"no pude subir {asset} (repetir el guion lo completa): {r.stderr.strip()[:200]}")


def bajar(env, url: str, destino: Path, max_seg: int) -> None:
    for i in range(1, 7):
        destino.unlink(missing_ok=True)
        if env.descargar_una(url, destino, max_seg):
            return
        print(f"  intento {i} de 6 fallido; espero {i * 10} s", file=sys.stderr)
        env.dormir(i * 10)
    raise Parada("DESCARGA_FALLIDA", f"{url}: seis intentos")


# ---- comparaciones -------------------------------------------------------------------------------------------------------------
_TS = re.compile(rb'("timeStamp"\s*:\s*")[^"]*(")')


def solo_cambia_timestamp(a: bytes, b: bytes) -> bool:
    """Regla del timeStamp (como la del guion de T-683c): una sola aparición del campo en cada descarga, el resto IDÉNTICO byte a byte, y la huella normalizada compartida coincide."""
    for d in (a, b):
        if len(re.findall(rb'"timeStamp"', d)) != 1 or not _TS.search(d):
            return False
    if _TS.sub(rb"\1X\2", a) != _TS.sub(rb"\1X\2", b):
        return False
    try:
        return esp.huella_normalizada(a) == esp.huella_normalizada(b)
    except ValueError:
        return False


def _validar(p: Pieza, datos: bytes) -> None:
    if datos[:200].lower().find(b"<!doctype") >= 0 or datos[:200].lower().find(b"<html") >= 0:
        raise Parada("ESPEJO_ES_HTML", f"{p.asset}: el origen devolvió una página, no datos")
    if p.familia == "ogc" and not p.es_padron:
        try:
            esp.validar_provincia(datos, p.nombre, p.asset)
        except SystemExit as e:
            raise Parada("ESPEJO_NO_VALIDO", str(e)) from None


def diagnostico(trabajo: Path, tipo: str, p: Pieza, f1: Path, f2: "Path | None") -> str:
    def corto(f):
        return f"sha256={esp.sha256_fichero(f)} bytes={f.stat().st_size} primeros16={f.read_bytes()[:16].hex()}"
    lineas = [f"DIAGNOSTICO {tipo} pieza={p.asset}", f"  indice: sha256={p.sha256} bytes={p.bytes}", f"  descarga1: {corto(f1)}"]
    if f2 is not None:
        lineas.append(f"  descarga2: {corto(f2)}")
        a, b = f1.read_bytes(), f2.read_bytes()
        lineas.append(f"  primer byte distinto: {next((i for i in range(min(len(a), len(b))) if a[i] != b[i]), min(len(a), len(b)))}")
    texto = "\n".join(lineas)
    (trabajo / f"diagnostico_{tipo}_{p.asset}.txt").write_text(texto + "\n", encoding="utf-8")
    return texto


# ---- release -------------------------------------------------------------------------------------------------------------------
@dataclass
class Rel:
    id: "int | None"
    assets: dict  # nombre -> {id, size, digest}
    manifiesto: "dict | None"


def leer_release(env, tag: str, trabajo: Path, con_manifiesto: bool = True) -> Rel:
    j = env.gh_json([f"repos/{REPOSITORIO}/releases/tags/{tag}"])
    if j is None:
        return Rel(None, {}, None)
    assets = {a["name"]: {"id": a["id"], "size": a.get("size"), "digest": (a.get("digest") or "").replace("sha256:", "") or None} for a in j.get("assets", [])}
    manifiesto = None
    if con_manifiesto and "MANIFIESTO.json" in assets:
        destino = trabajo / f"_publicado_{tag}.json"
        env.gh_fichero([f"repos/{REPOSITORIO}/releases/assets/{assets['MANIFIESTO.json']['id']}"], destino)
        try:
            manifiesto = json.loads(destino.read_text(encoding="utf-8-sig"))
        except ValueError as exc:
            raise Parada("MANIFIESTO_ILEGIBLE", f"{tag}: {exc}") from None
    return Rel(j.get("id"), assets, manifiesto)


def faltan(piezas: "list[Pieza]", rel: Rel) -> "list[Pieza]":
    return [p for p in piezas if p.asset not in rel.assets]


# ---- una pieza ---------------------------------------------------------------------------------------------------------------
def _registro(p: Pieza, sha: str, nbytes: int, normalizado: str, **extra) -> dict:
    if p.es_padron:
        r = {"cpro": "padron", "asset": p.asset, "url": p.url, "compresion": "gzip", "sha256": sha, "bytes": nbytes}
    elif p.familia == "ogc":
        r = {"cpro": p.nombre, "asset": p.asset, "url": p.url, "sha256": sha, "sha256_normalizado": normalizado, "bytes": nbytes}
    else:
        r = {"nombre": p.nombre, "asset": p.asset, "url": p.url, "sha256": sha, "sha256_normalizado": normalizado, "bytes": nbytes}
    r.update({k: v for k, v in extra.items() if v})
    return r


def bajar_verificada(env, p: Pieza, trabajo: Path) -> dict:
    f1 = trabajo / p.asset
    if p.es_padron:  # dinámico y de 1,6 GB: una sola bajada; se comprueba el contenido y se guarda comprimido (gzip, sin nombre ni fecha)
        crudo = trabajo / "_padron_crudo"
        bajar(env, p.url, crudo, p.max_seg)
        with open(crudo, "rb") as fh:
            cabeza = fh.read(200).lower()
        if b"<html" in cabeza or b"<!doctype" in cabeza:
            raise Parada("ESPEJO_ES_HTML", f"{p.asset}: el origen devolvió una página, no datos")
        contenido = esp.sha256_fichero(crudo)
        if p.contenido_sha256 and contenido != p.contenido_sha256:
            raise Parada("HUELLA_DISTINTA_DEL_INDICE", f"{p.asset}: contenido sha256={contenido}; índice contenido_sha256={p.contenido_sha256}; no se sube")
        with open(crudo, "rb") as origen, open(f1, "wb") as bruto:
            with gzip.GzipFile(filename="", mode="wb", fileobj=bruto, compresslevel=9, mtime=0) as gz:
                shutil.copyfileobj(origen, gz)
        n = crudo.stat().st_size
        crudo.unlink()
        sha = esp.sha256_fichero(f1)
        return _registro(p, sha, f1.stat().st_size, sha, contenido_sha256=contenido, contenido_bytes=n)
    f2 = trabajo / (p.asset + ".2")
    bajar(env, p.url, f1, p.max_seg)
    bajar(env, p.url, f2, p.max_seg)
    a, b = esp.sha256_fichero(f1), esp.sha256_fichero(f2)
    excluye = None
    if a != b:
        if p.familia == "ogc" and solo_cambia_timestamp(f1.read_bytes(), f2.read_bytes()):
            excluye = "timeStamp"
            print(f"  {p.nombre}: las dos descargas difieren SOLO en el valor de timeStamp; se sube la primera tal cual")
        else:
            print(diagnostico(trabajo, "NO_DETERMINISTA", p, f1, f2), file=sys.stderr)
            raise Parada("NO_DETERMINISTA", f"{p.asset}: dos peticiones seguidas dan bytes distintos ({a} / {b}); no se sube nada de este release (los dos ficheros quedan en {trabajo})")
    datos = f1.read_bytes()
    _validar(p, datos)
    normalizado = esp.huella_normalizada(datos) if p.familia == "ogc" else a  # lo que no es JSON no se normaliza: normalizada = real
    if (p.sha256 and (a != p.sha256 or (p.bytes is not None and len(datos) != p.bytes))) or (p.normalizado and normalizado != p.normalizado):
        print(diagnostico(trabajo, "HUELLA_DISTINTA_DEL_INDICE", p, f1, None), file=sys.stderr)
        raise Parada("HUELLA_DISTINTA_DEL_INDICE", f"{p.asset}: medido sha256={a} bytes={len(datos)} normalizada={normalizado}; índice sha256={p.sha256} bytes={p.bytes} normalizada={p.normalizado}; no se sube nada (el fichero queda en {f1})")
    f2.unlink()
    return _registro(p, a, len(datos), normalizado, comparacion_excluye=excluye)


def verificar_presente(env, p: Pieza, rel: Rel, trabajo: Path) -> dict:
    """Pieza que el release ya tiene: nunca se toca; se comprueba contra el MANIFIESTO publicado y el índice."""
    a = rel.assets[p.asset]
    dig = a["digest"]
    if dig is None and not p.es_padron:  # la API no da digest: se baja y se mide
        tmp = trabajo / "_comprobar"
        env.gh_fichero([f"repos/{REPOSITORIO}/releases/assets/{a['id']}"], tmp)
        dig = esp.sha256_fichero(tmp)
        tmp.unlink()
    if rel.manifiesto is not None:
        d = next((x for x in rel.manifiesto.get("piezas", []) if x.get("asset") == p.asset), None)
        if d is None:
            raise Parada("MANIFIESTO_NO_DECLARA", f"{p.asset} está en el release {p.tag} y su MANIFIESTO.json no lo declara; no se toca nada")
        if p.sha256 and d.get("sha256") != p.sha256:
            raise Parada("INDICE_DISTINTO_DEL_MANIFIESTO", f"{p.asset}: el índice tiene {p.sha256} y el MANIFIESTO publicado {d.get('sha256')}; no se toca nada")
        if (dig is not None and dig != d.get("sha256")) or (d.get("bytes") is not None and a["size"] is not None and a["size"] != d["bytes"]):
            raise Parada("ASSET_DISTINTO_DEL_MANIFIESTO", f"{p.asset}: el release tiene sha256={dig} bytes={a['size']} y el MANIFIESTO declara {d.get('sha256')} / {d.get('bytes')}; no se toca nada")
        return dict(d, sha256_normalizado=d.get("sha256_normalizado") or p.normalizado or d.get("sha256"))
    # sin MANIFIESTO publicado (pasada cortada antes del manifiesto)
    if p.sha256 and dig == p.sha256:
        return _registro(p, p.sha256, p.bytes if p.bytes is not None else a["size"], p.normalizado or p.sha256, contenido_sha256=p.contenido_sha256)
    if p.sha256:
        raise Parada("ASSET_DISTINTO_DEL_INDICE", f"{p.asset}: el release tiene sha256={dig} y el índice {p.sha256}; no se toca nada")
    if p.familia != "ogc" or p.es_padron:
        raise Parada("ASSET_SIN_MANIFIESTO", f"{p.asset}: ya está en el release {p.tag}, sin MANIFIESTO.json y sin huella en el índice, y no se puede comparar con un origen dinámico; decide el propietario (no se toca nada)")
    publicado, vivo = trabajo / "_release", trabajo / "_vivo"
    env.gh_fichero([f"repos/{REPOSITORIO}/releases/assets/{a['id']}"], publicado)
    bajar(env, p.url, vivo, p.max_seg)
    dp, dv = publicado.read_bytes(), vivo.read_bytes()
    _validar(p, dv)
    _validar(p, dp)
    if esp.sha256_fichero(publicado) == esp.sha256_fichero(vivo):
        excluye = None
    elif solo_cambia_timestamp(dp, dv):
        excluye = "timeStamp"
    else:
        raise Parada("ASSET_SIN_MANIFIESTO_DISTINTO", f"{p.asset}: el release no tiene MANIFIESTO.json y el asset publicado no coincide con lo que da ahora el origen (ni salvo el timeStamp); no se toca nada")
    sha = esp.sha256_fichero(publicado)
    publicado.unlink()
    vivo.unlink()
    return _registro(p, sha, len(dp), esp.huella_normalizada(dp), comparacion_excluye=excluye)


# ---- un release ----------------------------------------------------------------------------------------------------------------
def procesar_tag(env, tag: str, piezas: "list[Pieza]", trabajo: Path, solo_bajar: bool, filas: list) -> None:
    carpeta = trabajo / tag
    carpeta.mkdir(parents=True, exist_ok=True)
    rel = leer_release(env, tag, carpeta)
    pend = faltan(piezas, rel)
    if rel.manifiesto is not None and pend:
        raise Parada("RELEASE_CON_MANIFIESTO_INCOMPLETO", f"{tag} tiene MANIFIESTO.json publicado y le faltan {len(pend)} piezas ({pend[0].asset}...); un manifiesto publicado no se sobrescribe: decide el propietario")
    registros: dict = {}
    for p in piezas:
        if p.asset in rel.assets:
            r = verificar_presente(env, p, rel, carpeta)
            registros[p.asset] = r
            filas.append({"tag": tag, "pieza": p.nombre, "asset": p.asset, "sha256": r["sha256"], "normalizado": r.get("sha256_normalizado", "-"), "bytes": r.get("bytes"), "estado": "en_release"})
    nuevas = []
    for p in pend:
        r = bajar_verificada(env, p, carpeta)
        registros[p.asset] = r
        fila = {"tag": tag, "pieza": p.nombre, "asset": p.asset, "sha256": r["sha256"], "normalizado": r.get("sha256_normalizado", "-"), "bytes": r["bytes"], "estado": "bajada_sin_subir"}
        filas.append(fila)
        nuevas.append((p, fila))
    completo = len(registros) == len(piezas)
    manifiesto = None
    if completo and rel.manifiesto is None:
        manifiesto = {"edicion": piezas[0].edicion, "regla": "dos descargas con el mismo sha256 (OGC: o solo distinto el timeStamp de primer nivel, con comparacion_excluye); sha256 real y sha256_normalizado (lo que no es JSON: la normalizada es la real)",
                      "descargado_en": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "piezas": [registros[p.asset] for p in piezas]}
        (carpeta / "MANIFIESTO.json").write_text(json.dumps(manifiesto, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if solo_bajar:
        for _, fila in nuevas:
            fila["estado"] = "bajada_ok"
        return
    if nuevas:
        rel_id = rel.id or env.crear_release(tag, f"Espejo de fuentes oficiales ({tag}); huellas en los índices de orchestracion/ (T-711).")
        for p, fila in nuevas:
            env.subir(rel_id, carpeta / p.asset, p.asset, "application/gzip" if p.asset.endswith(".gz") else "application/zip" if p.asset.endswith(".zip") else "application/geo+json")
            fila["estado"] = "subida"
        if manifiesto is not None:
            env.subir(rel_id, carpeta / "MANIFIESTO.json", "MANIFIESTO.json", "application/json")
    elif manifiesto is not None and rel.id:
        env.subir(rel.id, carpeta / "MANIFIESTO.json", "MANIFIESTO.json", "application/json")  # pasada cortada antes del manifiesto: ahora cuadra todo


def imprimir_resumen(filas: list, parada: "Parada | None") -> None:
    print("\n== RESUMEN PARA PEGAR EN EL CHAT (release pieza asset sha256 sha256_normalizado bytes estado) ==")
    for f in filas:
        print(f"{f['tag']} {f['pieza']} {f['asset']} {f['sha256']} {f['normalizado']} {f['bytes']} {f['estado']}")
    print(f"piezas: {len(filas)}; subidas en esta pasada: {sum(1 for f in filas if f['estado'] == 'subida')}")
    if parada is not None:
        print(f"PARADA {parada}")
    print("== FIN ==")


# ---- fuera del repositorio -----------------------------------------------------------------------------------------------------
def preparar_fuera(env, raiz: Path) -> None:
    """Trae los ayudantes (con su sha256) y los índices del repositorio a `raiz` con la misma estructura y los importa."""
    global esp, S
    for ruta, sha in AYUDANTES.items():
        datos = env.gh_bytes([f"repos/{REPOSITORIO}/contents/{ruta}?ref=main"])
        if hashlib.sha256(datos).hexdigest() != sha:
            raise Parada("AYUDANTE_CAMBIADO", f"{ruta} de main no tiene el sha256 que fija este guion ({sha}); pide al Coordinador un guion nuevo")
        destino = raiz / ruta
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(datos)
    for ruta in INDICES:
        destino = raiz / ruta
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(env.gh_bytes([f"repos/{REPOSITORIO}/contents/{ruta}?ref=main"]))
    sys.path.insert(0, str(raiz_motor(raiz)))
    from herramientas import espejo_ine_ogc as e, subir_fuentes_r2 as s  # noqa: E402
    esp, S = e, s


def main(argv=None, env=None, raiz: "Path | None" = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--en-seco", action="store_true")
    ap.add_argument("--solo-bajar", action="store_true")
    ap.add_argument("--solo", action="append", default=[])
    ap.add_argument("--trabajo", type=Path, default=TRABAJO)
    ap.add_argument("--fuera-del-repositorio", action="store_true")
    a = ap.parse_args(argv)
    env = env or Entorno()
    filas: list = []
    parada = None
    try:
        if a.fuera_del_repositorio:
            preparar_fuera(env, a.trabajo / "codigo")
        raiz = raiz or esp.ROOT
        ogc = esp.cargar_indice(raiz / INDICES[0])
        fuentes = json.loads((raiz / INDICES[1]).read_text(encoding="utf-8"))
        por_tag = agrupar(piezas_del_indice(ogc, fuentes), tuple(a.solo))
        a.trabajo.mkdir(parents=True, exist_ok=True)
        if a.en_seco:
            total = 0
            for tag, ps in por_tag.items():
                rel = leer_release(env, tag, a.trabajo, con_manifiesto=False)
                for p in faltan(ps, rel):
                    print(f"FALTA {tag} {p.asset}")
                    total += 1
                print(f"{tag}: {len(faltan(ps, rel))} de {len(ps)} piezas por bajar")
            print(f"EN SECO: faltan {total} piezas; no se ha bajado ni subido nada")
            return 0
        for tag, ps in por_tag.items():
            procesar_tag(env, tag, ps, a.trabajo, a.solo_bajar, filas)
    except Parada as p:
        parada = p
    imprimir_resumen(filas, parada)
    if parada is not None:
        print(f"ERROR: {parada}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
