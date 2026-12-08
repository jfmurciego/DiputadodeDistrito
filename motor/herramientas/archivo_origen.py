#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Archivo en origen: el propio run guarda en R2 su M06/M08 y en git la composición y los votos por partido (T-72).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.10
CAMBIOS: 1.0.10 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/herramientas/archivo_origen_v1.0.9_20261207.py
NOMBRE DE VERSIÓN: Archivo en origen
FECHA: 2026-12-07
ESTADO: candidato
CAMBIOS: 1.0.8 (T-717): `r2_borrador` usa `aws_r2.ejecutar` (timeouts y reintentos acotados). El resto, idéntico.
CAMBIOS: 1.0.4 (T-119): si el run archivado es el del M06 vigente (motor/orchestracion/publicaciones_visor.json) y no existe
  motor/datos/composicion/<territorio>.csv (o es de otro run), composicion lo promueve también a canónico con su entrada en
  ``territorios`` del MANIFEST (run_id, blob_sha, sha256_m06, secciones, sha256_csv); subcomando ``canonica`` para
  promover uno ya archivado. Antes solo lo escribía extraer-composicion-m06.yml desde artefactos no caducados y
  Alicante, Barcelona y Málaga se quedaron sin canónico (historico_campana.requisitos los omitía).
  1.0.3 (T-101, D-17): partidos tolera desajustes de código de sección entre el ZIP de Interior y la composición
  M06 de hasta el 0,5 % de los votos de la provincia (resultados_partidos.agregar_informe con la tabla
  motor/configuracion/equivalencia_secciones_congreso_2023.csv y la población de la composición; peso D-13). La lista de
  secciones desajustadas va a datos/resultados/runs/<territorio>_<run>_desajustes.json (clave ``desajustes`` de la
  entrada del MANIFEST) y al log como ::warning PARTIDOS_DESAJUSTE_D17. Por encima del tope, fallo como antes.
  1.0.2 (T-90): composicion y partidos leen también los GeoJSON *.geojson.zip del estado (así los escriben
  M06 y M08; antes solo veían *.geojson sueltos).
  1.0.1 (T-72b): r2 sube el paquete mínimo y no el ZIP de estado (R2 total ≤ 8 GB); --extra; --sustituye-m06-run (el M08 acumulativo retira su M06 de R2) y el check acepta el M08
  que contiene el M06 publicado.
CAMBIOS 1.0.9 (T-598b, D-256): `r2 --estado-dir DIR` toma el estado ya bajado de R2 (producto de motor/herramientas/producto_r2.py) en
  vez del artefacto de Actions: el artefacto es la ficha del producto (id e identidad del índice canónico) y el ZIP que se
  empaqueta se hace con DIR. Sin `--estado-dir`, como la 1.0.7.
CAMBIOS 1.0.7 (T-695): `r2` busca el artefacto con `?name=` (exacto) en vez de listar las 100 primeras del run: una P00 con más de 100
  artefactos no lo encontraba. Cero vivos = ARCHIVO_R2_ARTEFACTO_AUSENTE, varios = ARCHIVO_R2_ARTEFACTO_AMBIGUO (ambos con ARCHIVO_R2_FAILED).
CAMBIOS 1.0.6 (T-443, D-198): `r2` archiva con el árbol nuevo del archivista 1.2.0 (huecos `publicado/` y `ultimo/`, guarda por el metadato
  `run` de R2) y localiza su entrada por el id del artefacto, no por la clave (fija por territorio): si un run mayor ya está en `ultimo/` y este
  no es el publicado, falla con ARCHIVO_R2_SUPERADO en vez de devolver la entrada de otro run.
CAMBIOS 1.0.5 (T-220): ids de territorio nuevos de la tabla maestra (aut01…nac52, D-61); el id viejo se lee vía ddd_core.territorio_ids.
ANTERIOR (1.0.9): archivo/legacy/herramientas/archivo_origen_v1.0.8_20261204.py
QUÉ HACE: cinco subcomandos (r2, composicion, canonica, partidos, comprobar).
  r2          sube a R2 el paquete mínimo (``ddd-minimo-<run>-M06``/M08: GeoJSON distritales, CSV/JSON de M06-M08,
              VALIDACION, manifiestos y ``--extra``; motor/herramientas/archivar_artefactos_r2.empaquetar_minimo) del
              estado ``ddd-state-<run>-M06`` (o M08) del run en curso con sha256 y lo anota en
              motor/orchestracion/archivo_r2.json (núcleo y clientes de motor/herramientas/archivar_artefactos_r2.py, con sus
              reintentos). Si la copia falla, sale con 1 y ``::error::ARCHIVO_R2_FAILED``: el run no queda verde.
              Con ``--sustituye-m06-run R`` (tras M08): el estado M08 es acumulativo (lleva cache/run del M06), así que
              anota ``incluye_m06_run: R`` en la entrada M08 y retira de R2 y del manifiesto el M06 del run R
              (R2 bajo 10 GB, decisión del propietario). Si la retirada falla, solo avisa.
  composicion toma ``*_m06_composicion_distritos.csv`` del estado M06 descargado, lo valida contra el GeoJSON M06 del
              mismo estado (validación de motor/herramientas/composicion_m06.py) y escribe
              motor/datos/composicion/runs/<territorio>_<run>.csv (seccion, distrito, poblacion) y la clave ``runs`` de
              motor/datos/composicion/MANIFEST.json. Solo escribe motor/datos/composicion/<territorio>.csv (canónico, el del M06 publicado) si el run es el vigente.
  partidos    tras M08: votos por partido y distrito (motor/herramientas/resultados_partidos.agregar) con la composición del
              run territorial y los ganadores del GeoJSON M08 del estado; escribe
              datos/resultados/runs/<territorio>_<run>_partidos.csv y la clave ``partidos_runs`` de
              datos/resultados/MANIFEST.json. Sin contrato Infoelectoral 2023 o sin composición del run territorial,
              lo omite con aviso (sale 0).
  comprobar   check de CI: cada territorio con canonical_m06 en motor/orchestracion/publicaciones_visor.json (run más reciente)
              debe tener copia M06 de ese run en R2 o su composición en git; las excepciones viven en
              motor/configuracion/excepciones_archivo_origen.json (las vacía T-71).
MOTIVO: los artefactos de Actions caducan a los 14 días y el archivista llegó tarde a los 49 M06 provinciales.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys
import tempfile
import zipfile
from pathlib import Path
import sys as _sys_t754  # noqa: E402
from pathlib import Path as _Path_t754  # noqa: E402
if str(_Path_t754(__file__).resolve().parents[1]) not in _sys_t754.path:  # T-754: los paquetes viven en motor/
    _sys_t754.path.insert(0, str(_Path_t754(__file__).resolve().parents[1]))
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import archivar_artefactos_r2 as ar  # noqa: E402
import composicion_m06 as cm  # noqa: E402
import sys as _sys_t220  # noqa: E402
from pathlib import Path as _Path_t220  # noqa: E402
if str(_Path_t220(__file__).resolve().parents[1]) not in _sys_t220.path:
    _sys_t220.path.insert(0, str(_Path_t220(__file__).resolve().parents[1]))
from ddd_core.territorio_ids import fichero_por_id  # noqa: E402  (T-220: id viejo o nuevo)
_RAIZ_T717 = str(__import__("pathlib").Path(__file__).resolve().parents[1])
if _RAIZ_T717 not in __import__("sys").path:
    __import__("sys").path.insert(0, _RAIZ_T717)
try:  # T-717: aws con timeouts; copiada sin el paquete (tests, runners), el módulo vecino
    from herramientas import aws_r2  # noqa: E402
except ImportError:
    import aws_r2  # noqa: E402

COMPOSICION = Path("datos/composicion")
RESULTADOS = Path("datos/resultados")
EXCEPCIONES = Path("configuracion/excepciones_archivo_origen.json")


def _json(ruta: Path, defecto: dict) -> dict:
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() else defecto


def _escribir(ruta: Path, datos: dict) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    texto = json.dumps(datos, ensure_ascii=False, indent=1) + "\n"
    if not ruta.is_file() or ruta.read_text(encoding="utf-8") != texto:
        ruta.write_text(texto, encoding="utf-8")


# --- r2 --------------------------------------------------------------------------------------------

def archivar_uno(artefacto: dict, territorio: str, root: Path, descargar, r2_sha, r2_subir, bucket: str,
                 empaquetar=None, r2_cab=None) -> dict:
    """Archiva un artefacto concreto con el núcleo del archivista (con ``empaquetar``, su paquete mínimo);
    ValueError si no queda en R2."""
    man = ar.cargar_manifiesto(raiz_motor(root) / ar.MANIFIESTO)
    res = ar.archivar([artefacto], {artefacto["name"]: territorio}, {}, man, descargar, r2_sha, r2_subir, bucket,
                      empaquetar=empaquetar, publicado=ar.publicados(root), r2_cab=r2_cab)
    if res["errores"]:
        raise ValueError("; ".join(res["errores"]))
    suyas = sorted((k for k, e in man["artefactos"].items() if str(e.get("artifact_id")) == str(artefacto["id"])),
                   key=lambda k: "/publicado/" in k)  # ultimo/ (o la clave vieja) primero
    if not suyas:
        motivo = "ARCHIVO_R2_SUPERADO: R2 ya tiene un run mayor y este no es el publicado" if res.get("superados") else "no quedó anotado en el manifiesto"
        raise ValueError(f"{artefacto['name']}: {motivo}")
    k = suyas[0]
    ar.guardar_manifiesto(raiz_motor(root) / ar.MANIFIESTO, man)
    return man["artefactos"][k]


def retirar_m06(run_m06: str, clave_m08: str, root: Path, r2_borrar) -> list[str]:
    """Marca el M08 como contenedor del M06 del run y retira esas copias M06; devuelve las claves retiradas."""
    ruta = raiz_motor(root) / ar.MANIFIESTO
    man = ar.cargar_manifiesto(ruta)
    man["artefactos"][clave_m08]["incluye_m06_run"] = str(run_m06)
    retiradas = []
    for k, e in list(man["artefactos"].items()):
        if str(e.get("run_id")) == str(run_m06) and ar._FINAL.match(str(e.get("artefacto", ""))) \
                and ar._FINAL.match(e["artefacto"]).group(2) == "6":
            try:
                r2_borrar(k)
            except Exception as exc:  # noqa: BLE001 - ocupa espacio, pero no pierde datos
                print(f"::warning::No se pudo retirar {k} de R2: {exc}")
                continue
            del man["artefactos"][k]
            retiradas.append(k)
    ar.guardar_manifiesto(ruta, man)
    return retiradas


def r2_borrador(bucket: str, cuenta: str):
    ep = f"https://{cuenta}.r2.cloudflarestorage.com"

    def borrar(k: str) -> None:
        ar.con_reintentos(lambda: aws_r2.ejecutar(
            ["s3", "rm", f"s3://{bucket}/{k}", "--only-show-errors"], ep, check=True), f"R2 borrado {k}")  # T-717
    return borrar


def _zip_de(directorio: Path):
    """T-598b: `descargar` que hace el ZIP del estado ya bajado de R2 (rutas relativas, orden fijo)."""
    def descargar(_art: dict, destino: Path) -> None:
        with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(p for p in Path(directorio).rglob("*") if p.is_file()):
                z.write(f, f.relative_to(directorio).as_posix())
    return descargar


def cmd_r2(a) -> int:
    root = Path(a.root_dir)
    repo, token = os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GITHUB_TOKEN", "")
    # Solo una ruta en texto activa la rama de R2 (quien arma los argumentos a mano sin `estado_dir`, como la 1.0.7).
    estado_dir = a.estado_dir if isinstance(getattr(a, "estado_dir", None), str) else ""
    if estado_dir:
        token = token or "-"  # con el estado de R2 no se consulta la API de Actions
    bucket, cuenta = os.environ.get("R2_BUCKET", ""), os.environ.get("R2_ACCOUNT_ID", "")
    faltan = [n for n, v in (("GITHUB_REPOSITORY", repo), ("GITHUB_TOKEN", token), ("R2_BUCKET", bucket),
                             ("R2_ACCOUNT_ID", cuenta), ("AWS_ACCESS_KEY_ID", os.environ.get("AWS_ACCESS_KEY_ID")),
                             ("AWS_SECRET_ACCESS_KEY", os.environ.get("AWS_SECRET_ACCESS_KEY"))) if not v]
    if faltan:
        print(f"::error title=ARCHIVO_R2_FAILED::Faltan {', '.join(faltan)}; {a.artefacto} no se archiva en R2.")
        return 1
    try:
        if estado_dir:
            import producto_r2 as pr
            cab = pr._cabecera(pr._config(), pr.clave(str(a.run_id), a.artefacto))
            if cab is None:
                raise ValueError(f"{a.artefacto} no está en R2 (run {a.run_id})")
            art = {**pr.ficha(str(a.run_id), a.artefacto, cab), "workflow_run": {"id": int(a.run_id)}}
            descargar = _zip_de(Path(estado_dir))
        else:
            lote = ar._gh_json(f"https://api.github.com/repos/{repo}/actions/runs/{a.run_id}/artifacts"
                               f"?name={quote(a.artefacto, safe='')}&per_page=100", token)
            cand = [x for x in lote.get("artifacts", []) if x.get("name") == a.artefacto and not x.get("expired")]
            if not cand:
                raise ValueError(f"ARCHIVO_R2_ARTEFACTO_AUSENTE: ningún artefacto vivo {a.artefacto} en el run {a.run_id}")
            if len(cand) > 1:
                raise ValueError(f"ARCHIVO_R2_ARTEFACTO_AMBIGUO: {len(cand)} artefactos vivos {a.artefacto} en el run {a.run_id}")
            art = {**cand[0], "workflow_run": {"id": int(a.run_id)}}
            descargar = ar.descargar_gh(repo, token)
        sha, subir = ar.r2_cliente(bucket, cuenta)
        e = archivar_uno(art, a.territorio, root, descargar, sha, subir, bucket,
                         empaquetar=ar.empaquetar_minimo(tuple(a.extra)), r2_cab=ar.r2_cabecera(bucket, cuenta))
    except Exception as exc:  # noqa: BLE001 - el paso debe fallar con mensaje claro
        print(f"::error title=ARCHIVO_R2_FAILED::{a.artefacto}: {exc}")
        return 1
    print(f"R2: {e['url']} sha256={e['sha256']} paquete={e['tamano_bytes']} B "
          f"estado_original={e.get('tamano_estado_original')} B sha256_estado={e.get('sha256_estado_original')}")
    if a.sustituye_m06_run:
        k = e["url"].split("/", 3)[3]
        for r in retirar_m06(a.sustituye_m06_run, k, root, r2_borrador(bucket, cuenta)):
            print(f"R2: retirado {r} (contenido en {k})")
    return 0


# --- composicion -----------------------------------------------------------------------------------

def _geojsons(estado: Path, campos: tuple[str, ...]):
    """GeoJSON del estado cuyas features traen ``campos`` (bytes)."""
    for f in sorted(x for x in estado.rglob("*") if x.is_file() and ar.es_geojson(x)):
        try:
            gj = ar.leer_geojson(f)
            props = gj["features"][0]["properties"]
        except (ValueError, KeyError, IndexError, TypeError, StopIteration, OSError, zipfile.BadZipFile):
            continue
        if all(c in props for c in campos):
            yield f, gj


def _como_zip(gj: dict) -> bytes:
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w") as z:
        z.writestr("m06.geojson", json.dumps(gj))
    return bio.getvalue()


def escribir_composicion(estado: Path, territorio: str, run_id: str, root: Path) -> dict:
    """Valida la composición del estado contra su GeoJSON M06 y la escribe en git; ValueError si no cuadra."""
    comps = list(cm.composiciones(estado))
    if not comps:
        raise ValueError(f"no hay *composicion_distritos.csv en {estado}")
    m06s = [_como_zip(gj) for _, gj in _geojsons(estado, ("district_id", "section_count", "district_pop"))]
    if not m06s:
        raise ValueError(f"no hay GeoJSON M06 con district_id/section_count/district_pop en {estado}")
    errores = []
    for comp in comps:
        for m06 in m06s:
            try:
                filas = cm.validar(comp, m06)
            except (ValueError, KeyError) as exc:
                errores.append(str(exc))
                continue
            cuerpo = cm.csv_bytes(filas)
            ruta = raiz_motor(root) / COMPOSICION / "runs" / f"{territorio}_{run_id}.csv"
            ruta.parent.mkdir(parents=True, exist_ok=True)
            if not ruta.is_file() or ruta.read_bytes() != cuerpo:
                ruta.write_bytes(cuerpo)
            ruta_man = raiz_motor(root) / COMPOSICION / "MANIFEST.json"
            man = _json(ruta_man, {"schema": "ddd.composicion-m06/1.0", "territorios": {}})
            entrada = {"territorio": territorio, "run_id": str(run_id), "secciones": len(filas),
                       "sha256_csv": cm.sha256(cuerpo), "ruta": ruta.relative_to(raiz_motor(root)).as_posix()}
            man.setdefault("runs", {})[f"{territorio}/{run_id}"] = entrada
            man["runs"] = dict(sorted(man["runs"].items()))
            _escribir(ruta_man, man)
            promover_canonica(territorio, str(run_id), root)
            return entrada
    raise ValueError("ninguna composición valida contra el M06 del estado: " + "; ".join(errores[:3]))


def promover_canonica(territorio: str, run_id: str, root: Path) -> bool:
    """Copia la composición archivada del run a motor/datos/composicion/<territorio>.csv si ese run es el M06 vigente.

    Verifica el sha256 del CSV con la entrada ``runs`` del MANIFEST. False si el run no es el vigente o el canónico ya
    es de ese run; ValueError si el CSV archivado no cuadra con su sha256."""
    registro = raiz_motor(root) / "orchestracion/publicaciones_visor.json"
    vig = cm.m06_vigentes(registro).get(territorio) if registro.is_file() else None
    if not vig or str(vig["run_id"]) != str(run_id):
        return False
    ruta_man = raiz_motor(root) / COMPOSICION / "MANIFEST.json"
    man = _json(ruta_man, {"schema": "ddd.composicion-m06/1.0", "territorios": {}})
    e = man.get("runs", {}).get(f"{territorio}/{run_id}")
    if not e:
        raise ValueError(f"{territorio}/{run_id}: sin entrada runs en el MANIFEST de composición")
    cuerpo = (raiz_motor(root) / e["ruta"]).read_bytes()
    if cm.sha256(cuerpo) != e["sha256_csv"]:
        raise ValueError(f"{territorio}/{run_id}: el CSV archivado no coincide con su sha256")
    actual = man.setdefault("territorios", {}).get(territorio)
    if actual and str(actual.get("run_id")) == str(run_id) and (raiz_motor(root) / COMPOSICION / f"{territorio}.csv").is_file():
        return False
    (raiz_motor(root) / COMPOSICION / f"{territorio}.csv").write_bytes(cuerpo)
    man["territorios"][territorio] = {"run_id": str(run_id), "blob_sha": vig["blob_sha"], "sha256_m06": vig["sha256"],
                                      "secciones": e["secciones"], "sha256_csv": e["sha256_csv"]}
    man["territorios"] = dict(sorted(man["territorios"].items()))
    _escribir(ruta_man, man)
    return True


def cmd_canonica(a) -> int:
    try:
        hecho = promover_canonica(a.territorio, a.run_id, Path(a.root_dir))
    except ValueError as exc:
        print(f"::error title=COMPOSICION_CANONICA_FAILED::{exc}")
        return 1
    print(f"{a.territorio}/{a.run_id}: " + ("canónico escrito" if hecho else "sin cambios (no es el run vigente o ya está)"))
    return 0


def cmd_composicion(a) -> int:
    try:
        e = escribir_composicion(Path(a.estado), a.territorio, a.run_id, Path(a.root_dir))
    except ValueError as exc:
        print(f"::error title=COMPOSICION_ORIGEN_FAILED::{a.territorio}/{a.run_id}: {exc}")
        return 1
    print(f"composición: {e['ruta']} ({e['secciones']} secciones, sha256 {e['sha256_csv']})")
    return 0


# --- partidos --------------------------------------------------------------------------------------

def ganadores_m08(estado: Path) -> list[str]:
    for _, gj in _geojsons(estado, ("district_id", "winner_party")):
        fs = sorted(gj["features"], key=lambda f: int(f["properties"]["district_id"]))
        return [f["properties"].get("winner_party") or "" for f in fs]
    raise ValueError(f"no hay GeoJSON M08 con winner_party en {estado}")


def escribir_partidos(estado: Path, territorio: str, run_id: str, run_territorial: str, root: Path,
                      zip_path: Path | None = None, contratos_yaml: Path | None = None,
                      equivalencia: Path | None = None) -> dict | None:
    """Votos por partido del run M08; None si no aplica (sin contrato 2023 o sin composición del run territorial)."""
    import resultados_partidos as rp
    ctr = rp.contratos(contratos_yaml or rp.CONTRATOS).get(territorio)
    man_c = _json(raiz_motor(root) / COMPOSICION / "MANIFEST.json", {}).get("runs", {})
    comp = man_c.get(f"{territorio}/{run_territorial}")
    if not ctr or not comp:
        return None
    rutac = raiz_motor(root) / comp["ruta"]
    if cm.sha256(rutac.read_bytes()) != comp["sha256_csv"]:
        raise ValueError(f"sha256 de {comp['ruta']} no coincide con el MANIFEST")
    with tempfile.TemporaryDirectory() as tmp:
        zp = zip_path or rp.bajar_zip(ctr, Path(tmp) / "mesa.zip")
        eq = rp.leer_equivalencia(equivalencia) if equivalencia else rp.leer_equivalencia()
        cuerpo, informe = rp.agregar_informe(zp, ctr, rp.leer_composicion(rutac), ganadores_m08(estado),
                                             equivalencia=eq, poblacion=rp.leer_poblacion(rutac))
    ruta = root / RESULTADOS / "runs" / f"{territorio}_{run_id}_partidos.csv"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    if not ruta.is_file() or ruta.read_bytes() != cuerpo:
        ruta.write_bytes(cuerpo)
    ruta_man = root / RESULTADOS / "MANIFEST.json"
    man = _json(ruta_man, {"schema": "ddd.resultados-ligeros/1.0", "territorios": {}})
    entrada = {"territorio": territorio, "run_id": str(run_id), "run_territorial": str(run_territorial),
               "sha256_composicion": comp["sha256_csv"], "sha256_zip": ctr["source_sha256"],
               "sha256_csv": cm.sha256(cuerpo), "ruta": ruta.relative_to(root).as_posix()}
    if informe:
        rd = root / RESULTADOS / "runs" / f"{territorio}_{run_id}_desajustes.json"
        _escribir(rd, {"schema": "ddd.desajustes-secciones/1.0", "territorio": territorio, "run_id": str(run_id),
                       "run_territorial": str(run_territorial), **informe})
        entrada["desajustes"] = {"secciones": len(informe["desajustes"]), "pct_desajuste": informe["pct_desajuste"],
                                 "tope_pct": informe["tope_pct"], "ruta": rd.relative_to(root).as_posix(),
                                 "sha256": cm.sha256(rd.read_bytes())}
    man.setdefault("partidos_runs", {})[f"{territorio}/{run_id}"] = entrada
    man["partidos_runs"] = dict(sorted(man["partidos_runs"].items()))
    _escribir(ruta_man, man)
    return entrada


def cmd_partidos(a) -> int:
    try:
        e = escribir_partidos(Path(a.estado), a.territorio, a.run_id, a.run_territorial, Path(a.root_dir))
    except (ValueError, OSError) as exc:
        print(f"::error title=PARTIDOS_ORIGEN_FAILED::{a.territorio}/{a.run_id}: {exc}")
        return 1
    if e is None:
        print(f"::notice::{a.territorio}: sin contrato Infoelectoral 2023 o sin composición del run {a.run_territorial}; "
              "votos por partido omitidos.")
        return 0
    if e.get("desajustes"):
        d = e["desajustes"]
        lista = json.loads((Path(a.root_dir) / d["ruta"]).read_text(encoding="utf-8"))["desajustes"]
        print(f"::warning title=PARTIDOS_DESAJUSTE_D17::{a.territorio}/{a.run_id}: {d['secciones']} secciones desajustadas, "
              f"{d['pct_desajuste']} % de los votos (tope {d['tope_pct']:g} %); detalle en {d['ruta']}")
        for x in lista:
            print(f"  {x['seccion']} {x['origen']} votos={x['votos']} distritos={x['distritos']} · {x['regla']}")
    print(f"partidos: {e['ruta']} (sha256 {e['sha256_csv']})")
    return 0


# --- comprobar -------------------------------------------------------------------------------------

def comprobar(root: Path) -> dict:
    """{'faltan': [...], 'sobran_excepciones': [...]} para los M06 publicados en el visor."""
    vig = cm.m06_vigentes(raiz_motor(root) / "orchestracion/publicaciones_visor.json")
    r2 = set()
    for e in _json(raiz_motor(root) / ar.MANIFIESTO, {}).get("artefactos", {}).values():
        m = ar._FINAL.match(str(e.get("artefacto", "")))
        if m:  # M06 del run, o M08 acumulativo del mismo run o del que declara incluir el M06
            r2.add((e.get("territorio"), str(e.get("run_id"))))
            if e.get("incluye_m06_run"):
                r2.add((e.get("territorio"), str(e["incluye_m06_run"])))
    man = _json(raiz_motor(root) / COMPOSICION / "MANIFEST.json", {})
    git = {(t, str(e.get("run_id"))) for t, e in man.get("territorios", {}).items() if fichero_por_id(raiz_motor(root) / COMPOSICION, "{}.csv", t).is_file()}
    git |= {(e["territorio"], str(e["run_id"])) for e in man.get("runs", {}).values() if (raiz_motor(root) / e["ruta"]).is_file()}
    exc = set(_json(raiz_motor(root) / EXCEPCIONES, {}).get("territorios", []))
    sin = sorted(t for t, p in vig.items() if (ar._slug(t), str(p["run_id"])) not in r2 and (t, str(p["run_id"])) not in git)
    return {"faltan": [t for t in sin if t not in exc], "sobran_excepciones": sorted(exc - set(sin))}


def cmd_comprobar(a) -> int:
    r = comprobar(Path(a.root_dir))
    for t in r["sobran_excepciones"]:
        print(f"aviso: {t} ya está archivado; quítalo de {EXCEPCIONES}")
    for t in r["faltan"]:
        print(f"::error::{t}: M06 publicado sin copia en R2 ni composición en git")
    return 1 if r["faltan"] else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root-dir", default=str(ROOT))
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("r2")
    p.add_argument("--run-id", required=True)
    p.add_argument("--artefacto", required=True)
    p.add_argument("--territorio", required=True)
    p.add_argument("--sustituye-m06-run", default="")
    p.add_argument("--extra", action="append", default=[], help="fichero o directorio local que entra en el paquete")
    p.add_argument("--estado-dir", default="", help="T-598b: estado ya bajado de R2 (sin la API de Actions)")
    p = sub.add_parser("composicion")
    p.add_argument("--estado", required=True)
    p.add_argument("--territorio", required=True)
    p.add_argument("--run-id", required=True)
    p = sub.add_parser("canonica")
    p.add_argument("--territorio", required=True)
    p.add_argument("--run-id", required=True)
    p = sub.add_parser("partidos")
    p.add_argument("--estado", required=True)
    p.add_argument("--territorio", required=True)
    p.add_argument("--run-id", required=True)
    p.add_argument("--run-territorial", required=True)
    sub.add_parser("comprobar")
    a = ap.parse_args(argv)
    return {"r2": cmd_r2, "composicion": cmd_composicion, "canonica": cmd_canonica, "partidos": cmd_partidos, "comprobar": cmd_comprobar}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
