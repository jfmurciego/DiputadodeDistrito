#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Producto de un mapa por época en R2: empaquetado, MANIFEST con identidad, semáforo y medidas del ensayo (T-599 PR 2; diseño T-395 §4, D-256).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.3
CAMBIOS: 1.1.3 (T-782): `filtrar(en_seco=True)` / `filtrar --en-seco` (solo el «Ensayo en seco de la época»): deja pasar además las filas cuyo estado en el catálogo lateral es APARTADA_VOTOS (D-158); cualquier otro estado y el modo real, igual. No cambia el catálogo. 1.1.2 (T-763): `main()` registra el subcomando `desde-cadena` que ya llamaba p00-campana.yml (fallaba con «invalid choice»): --eleccion, --territorio, --run, --salida, --destino, --segundos (y --raiz solo para pruebas); imprime lo mismo que `empaquetar`. 1.1.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
NOMBRE DE VERSIÓN: Producto histórico por época en R2
FECHA: 2026-12-09
ESTADO: candidato (ensayo: no publica)
ANTERIOR: archivo/legacy/herramientas/historico_epoca_r2_v1.1.2_20261208.py
ANTERIOR (1.1.2): archivo/legacy/herramientas/historico_epoca_r2_v1.1.1_20261207.py
CAMBIOS: 1.1.0 (T-599 PR 2b): `ids` (el campo «Territorios» de P00 con ids nacNN_hAAAA_MM pide los distritos de su época), `desde-cadena` (localiza lo que deja `contrato_historico_epoca.py cadena` y empaqueta), `filtrar` (deja en la matriz solo las provincias declaradas del catálogo lateral y lista las apartadas con su causa) y `eleccion-de-clave`. 1.0.0: fichero nuevo (T-599 PR 2a; revisor de #1399: subir con captura real, head-object que distingue «no existe», clave recompuesta y AwsFallo con mensaje de Actions).
MOTIVO: la cadena `contrato_historico_epoca.py cadena` deja M06, M07/M08 y la PUERTA en carpetas locales del runner; P40 «Histórico» (PR 4)
  necesita leerlos de R2 con un manifiesto que acredite cada fichero, el linaje M06→M08 y el semáforo de D-154.
QUÉ HACE:
  `empaquetar` junta de una provincia y elección: el M06 y el M08 (ZIP con su GeoJSON), la PUERTA, el resumen electoral y la composición, y escribe
    `MANIFEST.json` (schema ddd.historico-epoca-producto/1.0): historico_id, run_id, fecha, K del BOE, datos_epoca (año de seccionado y de padrón), semáforo
    (verde, o ámbar con aviso si parte de la población es estimada), PUERTA (estado y sha256), linaje (sha256 del M06), sha256 y bytes de cada fichero,
    identidad (D-256: sha256 del índice canónico de los ficheros) y las medidas del ensayo (segundos, distritos, desvío máximo de población).
  `subir` lo sube a `productos/<historico_id>/<run>/` en R2 (sin reescribir una clave que ya tiene esa identidad) y comprueba la lectura.
  `resumen` junta los MANIFEST de una carpeta en una tabla (CSV y Markdown) para decidir con datos: tiempo, desvío máximo y PUERTA por provincia.
NO HACE: publicar (P40 «Histórico» es la PR 4), escribir en main ni tocar el registro del visor.
CÓDIGOS: 0 bien; 1 fallo; 2 configuración (sin claves de R2); 45 identidad distinta en R2.
CLAVES DE ENTORNO (`subir`): AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, R2_ACCOUNT_ID, R2_BUCKET.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ESTADO_APARTADA_VOTOS = "APARTADA_VOTOS"  # T-782: único estado que el ensayo en seco admite además de las declaradas
if str(ROOT / "motor") not in sys.path:
    sys.path.insert(0, str(ROOT / "motor"))
from ddd_core import territorio_ids  # noqa: E402
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)

SCHEMA = "ddd.historico-epoca-producto/1.0"
PREFIJO_R2 = "productos"
RE_HISTORICO = re.compile(r"^nac\d\d_h\d{4}_\d{2}$")
RE_RUN = re.compile(r"^[0-9A-Za-z_.-]{1,80}$")  # sin «:» ni «/»: forma parte de la clave de R2
RE_NOMBRE_PLANO = re.compile(r"^[0-9A-Za-z_][0-9A-Za-z_.-]{0,120}$")
RE_NO_EXISTE = re.compile(r"\(404\)|Not Found|NoSuchKey")


class ErrorProducto(ValueError):
    pass


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def identidad(ficheros: dict[str, Path]) -> str:
    """D-256: sha256 del índice canónico («<sha256>  <nombre>» por fichero, orden de bytes UTF-8, «\\n» final), no de la compresión."""
    lineas = sorted(f"{sha256(p)}  {n}\n" for n, p in ficheros.items())
    return hashlib.sha256("".join(lineas).encode("utf-8")).hexdigest()


def semaforo(poblacion: dict) -> tuple[str, str | None]:
    """Verde si la población de la provincia viene entera de la tabla del INE; ámbar con aviso si parte es estimada (D-126/D-128/D-153).
    Definición propuesta en la PR 2 (ensayo): se somete al propietario antes de publicar."""
    pct = float(str(poblacion.get("pct_no_dato") or "0").replace(",", "."))
    marcas = [k for k in ("sin_poblacion_resuelto", "sin_seccionado_resuelto", "sin_cuadre_municipal") if poblacion.get(k)]
    if pct <= 0 and not marcas:
        return "verde", None
    partes = []
    if pct > 0:
        partes.append(f"{pct:.2f} % de la población sin dato en la tabla del INE, estimada")
    if "sin_seccionado_resuelto" in marcas:
        partes.append("secciones sin geometría de su año asignadas a la sección que las contiene")
    if "sin_poblacion_resuelto" in marcas:
        partes.append("secciones sin población rellenadas con el año más cercano")
    if "sin_cuadre_municipal" in marcas:
        partes.append("municipios que no cuadran con el padrón oficial")
    return "ambar", "Parte de la población de esta época es estimada: " + "; ".join(partes) + "."


def desvio_maximo(geojson: dict) -> tuple[int, float]:
    """(distritos, desvío máximo en % de la población de un distrito respecto a la media), de `district_pop`."""
    pobs = [float(f["properties"]["district_pop"]) for f in geojson["features"]]
    if not pobs:
        raise ErrorProducto("M06 sin distritos")
    media = sum(pobs) / len(pobs)
    return len(pobs), round(max(abs(p - media) for p in pobs) / media * 100, 4)


def _zip_de(datos: bytes, destino: Path, nombre_interno: str) -> None:
    """ZIP determinista (fecha fija) con un solo GeoJSON, como esperan `preparar_visor_ejecucion` y la verificación del registro."""
    zi = zipfile.ZipInfo(nombre_interno, date_time=(2026, 1, 1, 0, 0, 0))
    zi.compress_type = zipfile.ZIP_DEFLATED
    with zipfile.ZipFile(destino, "w") as z:
        z.writestr(zi, datos)


def _bytes_geojson(path: Path) -> bytes:
    """El GeoJSON de `path` (suelto o dentro de un ZIP con un solo GeoJSON)."""
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as z:
            miembros = [n for n in z.namelist() if n.lower().endswith((".geojson", ".json"))]
            if len(miembros) != 1:
                raise ErrorProducto(f"{path.name}: esperaba un GeoJSON, hay {miembros}")
            return z.read(miembros[0])
    return path.read_bytes()


def empaquetar(eleccion: str, territorio: str, run_id: str, *, m06: Path, m08: Path, puerta: Path, resumen: Path, composicion: Path,
               destino: Path, segundos: float | None = None, root: Path = ROOT) -> dict:
    """Escribe en `destino` el producto de la provincia y su MANIFEST.json; devuelve el manifiesto. Falla cerrado si la PUERTA no es PASS."""
    if not RE_RUN.fullmatch(str(run_id)):
        raise ErrorProducto(f"run_id inválido: {run_id!r}")
    hid = f"{territorio}_h{eleccion.replace('-', '_')}"
    if not RE_HISTORICO.fullmatch(hid):
        raise ErrorProducto(f"id histórico inválido: {hid}")
    contrato_ruta = raiz_motor(root) / f"configuracion/historico_epoca/contrato_{eleccion.replace('-', '_')}.json"
    contrato = json.loads(contrato_ruta.read_text(encoding="utf-8"))
    prov = next((p for p in contrato["provincias"].values() if p["territorio"] == territorio), None)
    if prov is None:
        raise ErrorProducto(f"{territorio} no está en el contrato de {eleccion}")
    pu = json.loads(puerta.read_text(encoding="utf-8"))
    if pu.get("estado") != "PASS":
        raise ErrorProducto(f"PUERTA_NO_PASS {hid}: {pu.get('estado')}")
    b06, b08 = _bytes_geojson(m06), _bytes_geojson(m08)
    g06, g08 = json.loads(b06.decode("utf-8")), json.loads(b08.decode("utf-8"))
    n, desvio = desvio_maximo(g06)
    if n != prov["K"] or len(g08["features"]) != prov["K"]:
        raise ErrorProducto(f"DISTRITOS_NO_CUADRAN {hid}: K={prov['K']} M06={n} M08={len(g08['features'])}")
    destino.mkdir(parents=True, exist_ok=True)
    fich: dict[str, Path] = {}
    z06, z08 = destino / f"{hid}_m06_distritos.geojson.zip", destino / f"{hid}_m08_distritos_resultados.geojson.zip"
    _zip_de(b06, z06, f"{hid}_m06_distritos.geojson")
    _zip_de(b08, z08, f"{hid}_m08_distritos_resultados.geojson")
    fich[z06.name], fich[z08.name] = z06, z08
    for origen, nombre in ((puerta, f"PUERTA_{territorio}_{eleccion.replace('-', '_')}.json"), (resumen, "resumen_electoral.csv"),
                           (composicion, "composicion_m06.csv")):
        d = destino / nombre
        if origen.resolve() != d.resolve():
            d.write_bytes(origen.read_bytes())
        fich[nombre] = d
    sem, aviso = semaforo(prov["poblacion"])
    fecha = contrato["fecha"]
    man = {
        "schema": SCHEMA, "historico_id": hid, "territory_id": territorio, "run_id": str(run_id), "eleccion": eleccion,
        "election_date": fecha, "election_id": f"generales_{territorio}_{fecha}", "clave": f"{PREFIJO_R2}/{hid}/{run_id}/",
        "expected_districts": prov["K"],
        "datos_epoca": {"seccionado": str(contrato["seccionado"]["anio"]), "padron": str(contrato["poblacion"]["anio_referencia"]),
                        "k_oficial": prov["K"]},
        "semaforo": sem, "aviso_epoca": aviso,
        "puerta": {"estado": pu["estado"], "m07": (pu.get("m07") or {}).get("estado") if isinstance(pu.get("m07"), dict) else pu.get("m07"),
                   "sha256": sha256(fich[f"PUERTA_{territorio}_{eleccion.replace('-', '_')}.json"])},
        "linaje": {"m06_sha256": sha256(z06)},
        "contrato": {"ruta": contrato_ruta.relative_to(raiz_motor(root)).as_posix(), "sha256": sha256(contrato_ruta)},
        "ficheros": {n_: {"sha256": sha256(p), "bytes": p.stat().st_size} for n_, p in sorted(fich.items())},
        "identidad": identidad(fich),
        "medidas": {"segundos": None if segundos is None else round(float(segundos), 1), "distritos": n, "desvio_max_pct": desvio},
    }
    (destino / "MANIFEST.json").write_text(json.dumps(man, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return man


def eleccion_de_clave(clave: str) -> str:
    """`201911` (clave de la matriz de P00) → `2019-11`; solo las cinco generales con contrato."""
    m = re.fullmatch(r"(\d{4})(\d{2})", str(clave))
    if not m or not (ROOT / f"motor/configuracion/historico_epoca/contrato_{m.group(1)}_{m.group(2)}.json").is_file():
        raise ErrorProducto(f"CLAVE_SIN_CONTRATO {clave!r}: solo las generales de motor/configuracion/historico_epoca/")
    return f"{m.group(1)}-{m.group(2)}"


def parse_ids(texto: str) -> dict:
    """Interpreta el campo «Territorios» de P00: con ids `nacNN_hAAAA_MM` (T-393/D-152) pide los distritos de su época de esa elección;
    sin ninguno, no es de época. Mezclar ids de época con otros, o con más de una elección, falla cerrado."""
    fichas = [t for t in re.split(r"[,\s]+", str(texto or "").strip().lower()) if t]
    de_epoca = [t for t in fichas if re.search(r"_h\d{4}_\d{2}$", t)]
    if not de_epoca:
        return {"epoca": False}
    malos = [t for t in fichas if not RE_HISTORICO.fullmatch(t)]
    if malos:
        raise ErrorProducto(f"MEZCLA_EPOCA: {', '.join(malos)} (con ids nacNN_hAAAA_MM, todos los códigos deben serlo)")
    elecciones = {t.split("_h", 1)[1] for t in fichas}
    if len(elecciones) != 1:
        raise ErrorProducto(f"VARIAS_ELECCIONES_EPOCA: {', '.join(sorted(elecciones))} (una elección por campaña)")
    aamm = next(iter(elecciones))
    clave = aamm.replace("_", "")
    eleccion_de_clave(clave)  # sin contrato, falla
    for t in fichas:
        territorio_ids.resolver_id(t)  # id válido en su contrato
    return {"epoca": True, "clave": clave, "territorios": ", ".join(t.split("_h", 1)[0] for t in fichas)}


def desde_cadena(eleccion: str, territorio: str, run_id: str, salida: Path, destino: Path, segundos: float | None = None,
                 root: Path = ROOT) -> dict:
    """Empaqueta lo que deja `contrato_historico_epoca.py cadena` (rutas fijas de la herramienta: `run_name`, carpeta `.cache` de la provincia)."""
    rn = f"{territorio}_h{eleccion.replace('-', '_')}"
    pre = raiz_motor(root) / f"territorios/{territorio}/.cache/ddd/preparacion/{rn}"
    return empaquetar(
        eleccion, territorio, run_id, destino=destino, segundos=segundos, root=root,
        m06=pre / f"{rn}_m06_distritos.geojson.zip", composicion=pre / f"{rn}_m06_composicion_distritos.csv",
        m08=raiz_motor(root) / f"territorios/{territorio}/.cache/ddd/historico_epoca/{rn}/m07/m08_distritos_resultados.geojson.zip",
        puerta=salida / f"PUERTA_{territorio}_{eleccion.replace('-', '_')}.json",
        resumen=salida / eleccion / territorio / "resumen_electoral.csv")


def filtrar(clave: str, filas: list[dict], root: Path = ROOT, en_seco: bool = False) -> tuple[list[dict], list[dict]]:
    """(lanzables, apartadas): una fila de la matriz de P00 (`territorio`, `provincia`) solo se lanza si su fila `<t>_hAAAA_MM` del catálogo
    lateral está declarada (LISTA y sin secciones sin geometría); las demás se apartan con su causa, sin fallar la campaña.
    T-782: con `en_seco` (solo el «Ensayo en seco de la época») pasan también las APARTADA_VOTOS (D-158), para medir el efecto del reparto de votos; el catálogo no se toca."""
    import yaml
    eleccion = eleccion_de_clave(clave)
    lateral = raiz_motor(root) / "configuracion/catalogo_preparacion_historico.yaml"
    catalogo = {r["territory_id"]: r for r in (yaml.safe_load(lateral.read_text(encoding="utf-8")) or {}).get("territories", [])}
    ok, apartadas = [], []
    for f in filas:
        hid = f"{f['territorio']}_h{eleccion.replace('-', '_')}"
        fila = catalogo.get(hid)
        estado = (fila or {}).get("editions", {}).get(eleccion) if fila else None
        causa = ((estado or {}).get("historico_epoca") or {}).get("estado")
        if (estado and estado.get("territory_declared")) or (en_seco and causa == ESTADO_APARTADA_VOTOS):
            ok.append(f)
        else:
            apartadas.append({**f, "causa": causa or "SIN_FILA_EN_EL_CATALOGO_HISTORICO"})
    return ok, apartadas


def comprobar_manifiesto(carpeta: Path) -> dict:
    """Relee un producto (en disco o bajado de R2): cada fichero con su sha256 y bytes, la identidad y la coherencia del par."""
    man = json.loads((carpeta / "MANIFEST.json").read_text(encoding="utf-8"))
    if man.get("schema") != SCHEMA:
        raise ErrorProducto(f"schema no soportado: {man.get('schema')}")
    # el manifiesto no es de fiar: la clave sale de historico_id y run (nunca de lo que diga), y los nombres, planos
    if not RE_HISTORICO.fullmatch(str(man.get("historico_id"))) or not RE_RUN.fullmatch(str(man.get("run_id"))):
        raise ErrorProducto("MANIFIESTO_IDENTIDAD_INVALIDA: historico_id o run_id con forma no admitida")
    if man.get("clave") != f"{PREFIJO_R2}/{man['historico_id']}/{man['run_id']}/":
        raise ErrorProducto(f"MANIFIESTO_CLAVE_INCOHERENTE: {man.get('clave')!r}")
    for n in man["ficheros"]:
        if not RE_NOMBRE_PLANO.fullmatch(n) or n == "MANIFEST.json":
            raise ErrorProducto(f"MANIFIESTO_NOMBRE_NO_PLANO: {n!r}")
    fich = {}
    for n, ficha in man["ficheros"].items():
        p = carpeta / n
        if not p.is_file() or sha256(p) != ficha["sha256"] or p.stat().st_size != ficha["bytes"]:
            raise ErrorProducto(f"FICHERO_DISTINTO {n}")
        fich[n] = p
    if identidad(fich) != man["identidad"]:
        raise ErrorProducto("IDENTIDAD_DISTINTA")
    z06 = carpeta / f"{man['historico_id']}_m06_distritos.geojson.zip"
    if man["linaje"]["m06_sha256"] != sha256(z06):
        raise ErrorProducto("LINAJE_M06_DISTINTO")
    if man["puerta"]["estado"] != "PASS":
        raise ErrorProducto("PUERTA_NO_PASS")
    return man


def subir(carpeta: Path, ejecutar=None, cfg: dict | None = None, run=None) -> str:
    """Sube la carpeta a `productos/<historico_id>/<run>/`. `ejecutar(args)` devuelve un CompletedProcess con `stdout` de texto (por defecto,
    `aws_r2.ejecutar` con captura y texto; `run` es el lanzador de procesos de `aws_r2`, inyectable en pruebas del cableado real).
    La clave se recompone de historico_id y run; si `head-object` falla por algo que no es «no existe», se falla cerrado (sin sobrescribir)."""
    man = comprobar_manifiesto(carpeta)
    from herramientas import aws_r2
    cfg = cfg or {k: os.environ.get(k, "") for k in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "R2_ACCOUNT_ID", "R2_BUCKET")}
    if not all(cfg.values()):
        raise SystemExit(2)
    endpoint = f"https://{cfg['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com"
    ejecutar = ejecutar or (lambda a: aws_r2.ejecutar(a, endpoint, run=run, capture_output=True, text=True))
    base = f"{PREFIJO_R2}/{man['historico_id']}/{man['run_id']}/"
    previo = ejecutar(["s3api", "head-object", "--bucket", cfg["R2_BUCKET"], "--key", base + "MANIFEST.json"])
    if getattr(previo, "returncode", 1) == 0:
        leido = ejecutar(["s3", "cp", f"s3://{cfg['R2_BUCKET']}/{base}MANIFEST.json", "-"])
        if getattr(leido, "returncode", 1) != 0:
            raise ErrorProducto("LECTURA_FALLA MANIFEST.json (no se sobrescribe sin comprobar la identidad)")
        texto = leido.stdout.decode("utf-8") if isinstance(leido.stdout, (bytes, bytearray)) else (leido.stdout or "")
        if json.loads(texto).get("identidad") != man["identidad"]:
            raise SystemExit(45)
        return base  # misma identidad: no se reescribe
    if not RE_NO_EXISTE.search(str(getattr(previo, "stderr", "") or "")):
        raise ErrorProducto(f"HEAD_FALLA {base}MANIFEST.json: no es «no existe»; no se sube (D-256): {str(getattr(previo, 'stderr', ''))[:200]}")
    for n in [*sorted(man["ficheros"]), "MANIFEST.json"]:  # el MANIFEST el último: sin él, el producto no existe para P43
        r = ejecutar(["s3", "cp", str(carpeta / n), f"s3://{cfg['R2_BUCKET']}/{base}{n}"])
        if getattr(r, "returncode", 1) != 0:
            raise ErrorProducto(f"SUBIDA_FALLA {n}")
    return base


def resumen(carpetas: list[Path]) -> tuple[str, str]:
    """(CSV, Markdown) con una fila por producto: elección, provincia, K, PUERTA, semáforo, segundos y desvío máximo."""
    filas = []
    for c in carpetas:
        for m in sorted(c.rglob("MANIFEST.json")):
            d = json.loads(m.read_text(encoding="utf-8"))
            if d.get("schema") != SCHEMA:
                continue
            filas.append([d["eleccion"], d["historico_id"], d["expected_districts"], d["puerta"]["estado"], d["semaforo"],
                          d["medidas"]["segundos"], d["medidas"]["desvio_max_pct"]])
    filas.sort()
    cab = ["eleccion", "historico_id", "K", "puerta", "semaforo", "segundos", "desvio_max_pct"]
    csv_txt = ",".join(cab) + "\n" + "".join(",".join("" if v is None else str(v) for v in f) + "\n" for f in filas)
    md = "| " + " | ".join(cab) + " |\n|" + "---|" * len(cab) + "\n" + "".join(
        "| " + " | ".join("" if v is None else str(v) for v in f) + " |\n" for f in filas)
    return csv_txt, md


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("empaquetar")
    e.add_argument("--eleccion", required=True)
    e.add_argument("--territorio", required=True)
    e.add_argument("--run", required=True)
    for n in ("m06", "m08", "puerta", "resumen", "composicion"):
        e.add_argument(f"--{n}", type=Path, required=True)
    e.add_argument("--destino", type=Path, required=True)
    e.add_argument("--segundos", type=float)
    d = sub.add_parser("desde-cadena")
    d.add_argument("--eleccion", required=True)
    d.add_argument("--territorio", required=True)
    d.add_argument("--run", required=True)
    d.add_argument("--salida", type=Path, required=True)
    d.add_argument("--destino", type=Path, required=True)
    d.add_argument("--segundos", type=float)
    d.add_argument("--raiz", type=Path, default=ROOT)  # solo pruebas: el workflow no la pasa
    q = sub.add_parser("ids")
    q.add_argument("--territorios", required=True)
    k = sub.add_parser("eleccion-de-clave")
    k.add_argument("clave")
    f = sub.add_parser("filtrar")
    f.add_argument("--clave", required=True)
    f.add_argument("--filas", type=Path, required=True)
    f.add_argument("--salida", type=Path, required=True)
    f.add_argument("--apartadas", type=Path)
    f.add_argument("--en-seco", action="store_true", help="T-782: admite APARTADA_VOTOS (solo el ensayo en seco)")
    s = sub.add_parser("subir")
    s.add_argument("carpeta", type=Path)
    r = sub.add_parser("resumen")
    r.add_argument("carpetas", type=Path, nargs="+")
    r.add_argument("--csv", type=Path)
    r.add_argument("--md", type=Path)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "empaquetar":
            man = empaquetar(a.eleccion, a.territorio, a.run, m06=a.m06, m08=a.m08, puerta=a.puerta, resumen=a.resumen,
                             composicion=a.composicion, destino=a.destino, segundos=a.segundos)
            print(json.dumps({"historico_id": man["historico_id"], "identidad": man["identidad"], "semaforo": man["semaforo"]}))
        elif a.cmd == "desde-cadena":
            man = desde_cadena(a.eleccion, a.territorio, a.run, a.salida, a.destino, segundos=a.segundos, root=a.raiz)
            print(json.dumps({"historico_id": man["historico_id"], "identidad": man["identidad"], "semaforo": man["semaforo"]}))
        elif a.cmd == "ids":
            print(json.dumps(parse_ids(a.territorios), ensure_ascii=False))
        elif a.cmd == "eleccion-de-clave":
            print(eleccion_de_clave(a.clave))
        elif a.cmd == "filtrar":
            ok, fuera = filtrar(a.clave, json.loads(a.filas.read_text(encoding="utf-8")), en_seco=a.en_seco)
            a.salida.write_text(json.dumps(ok), encoding="utf-8")
            if a.apartadas:
                a.apartadas.write_text(json.dumps(fuera, ensure_ascii=False), encoding="utf-8")
            print(json.dumps({"lanzables": len(ok), "apartadas": [(x["territorio"], x["causa"]) for x in fuera]}, ensure_ascii=False))
        elif a.cmd == "subir":
            print("HISTORICO_EPOCA_R2 clave=" + subir(a.carpeta))
        else:
            csv_txt, md = resumen(a.carpetas)
            if a.csv:
                a.csv.write_text(csv_txt, encoding="utf-8")
            if a.md:
                a.md.write_text(md, encoding="utf-8")
            print(md)
    except (ErrorProducto, territorio_ids.IdTerritorioDesconocido) as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # AwsFallo (tiempo agotado, red, sin CLI): mensaje de Actions y rc 1, no una traza
        from herramientas import aws_r2
        if not isinstance(exc, aws_r2.AwsFallo):
            raise
        print(f"::error::{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
