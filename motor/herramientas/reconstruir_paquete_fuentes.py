#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reconstruye desde fuentes públicas las dos entradas que lee M01 de un territorio y las compara con las huellas registradas.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Reconstrucción de las entradas de M01 desde fuentes públicas y verificación de su huella
FECHA: 2026-12-18
ESTADO: candidato
CAMBIOS: 1.0.0 — fichero nuevo (auditoría M-A1-15, hallazgo H-A1-01).
MOTIVO: un tercero que parte del repositorio solo reproducía Soria (ejemplo); el paquete de fuentes de P10 vive en R2 privado y en artefactos de
  Actions que caducan. Esta herramienta rehace, solo con fuentes públicas, las dos entradas del contrato (`inputs/65034.csv.zip` e
  `inputs/seccionado_2025.zip`) con el MISMO código de la adquisición (`adquirir_fuentes_oficiales.acquire`) y dice, entrada a entrada, si
  su sha256 es el registrado en el contrato del territorio.
ANTERIOR: ninguna (fichero nuevo)
QUÉ HACE:
  reconstruir <territorio> --salida DIR [--entradas DIR] [--espejo DIR] [--fecha-dbf AAAA-MM-DD|auto|ninguna]
      escribe en DIR `inputs/65034.csv.zip`, `inputs/seccionado_2025.zip` y `reconstruccion.json` (fuentes con su sha256, entradas, entorno).
      Padrón: `motor/inputs` (el ZIP nacional o sus partes, verificados contra `MANIFEST_PARTES.sha256` y `MANIFEST.sha256`) filtrado por la
      función de la adquisición (`_filter_population`). Seccionado: las páginas OGC del INE guardadas en los releases públicos del repositorio
      (`motor/orchestracion/espejo_ine_ogc_secciones.json`; solo GET, con el sha256 del índice; `--espejo DIR` usa una copia local de los assets).
      Nunca escribe en el repositorio ni en R2/Zenodo; no usa el INE en vivo.
  verificar <territorio> [--reconstruido DIR] [--entradas DIR] [--espejo DIR] [--fecha-dbf ...]
      reconstruye (o lee DIR, ya hecho por `reconstruir`) y compara con lo registrado: sha256 de cada entrada del contrato
      (`generation_state.source_inputs`), recuento de secciones y población (`validation.source_baseline`) y, aparte, el `package_sha256` del paquete
      completo y el `source_manifest_sha256` de la última generación registrada (dónde están; por qué no se pueden rehacer solo con fuentes públicas).
SALIDA: 0 = las entradas coinciden bit a bit con el contrato y el recuento con `source_baseline`; 1 = alguna difiere (fichero, esperado, obtenido
  y causa); 2 = falla cerrado: falta una fuente, un sha256 no casa o el territorio no tiene contrato.
LÍMITE CONOCIDO (hallazgo): el paquete completo (`prepared_sources.zip`, cuyo sha256 es `package_sha256`) incluye evidencia de la ejecución
  original (fechas de adquisición, rutas del runner, el padrón crudo): no se rehace bit a bit solo con fuentes públicas. Se informa, no se toca.
  El `.dbf` del seccionado lleva en su cabecera la fecha de escritura (GDAL pone la del día): se recupera probando fechas hasta que el sha256
  coincida con el del contrato (o se da con `--fecha-dbf`); si ninguna coincide, la causa está en otra parte y se dice.
USO: python motor/herramientas/reconstruir_paquete_fuentes.py verificar nac42
     python motor/herramientas/reconstruir_paquete_fuentes.py reconstruir nac07 --salida /tmp/nac07
Requiere PyYAML y, para el seccionado, las librerías de `operacion/requirements.lock` (geopandas, pyogrio, shapely).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
MOTOR = RAIZ / "motor"
if str(MOTOR) not in sys.path:
    sys.path.insert(0, str(MOTOR))

# Las descargas pasan por el ayudante que solo admite https (M-A8-17).
from ddd_core.abrir_url_https import abrir_url_https  # noqa: E402

EDICION = "2025"
URL_PADRON = "https://www.ine.es/jaxiT3/files/t/csv_bdsc/65034.csv"
ENTRADA_PADRON = "inputs/65034.csv.zip"
_RUTA_SECCIONADO = re.compile(r"^inputs/seccionado_\d{4}\.zip$")
_SHA = re.compile(r"^[0-9a-f]{64}$")
# Ventana por defecto de la fecha de escritura del .dbf (la de la adquisición de P10: pilotos desde 2026-10-29).
DBF_DESDE = date(2026, 11, 1)

PAQUETE_NO_VERIFICABLE = (
    "el paquete completo (prepared_sources.zip) lleva, además de las dos entradas, el padrón crudo y la evidencia de la ejecución original "
    "(en el paquete público de nac51: `acquired_at_utc` de cada fuente y rutas del runner `/app/.ddd-sources/…`); esa evidencia no está en el "
    "repositorio ni en fuentes públicas, así que su sha256 no se rehace; solo se comprueba con el paquete original "
    "(motor/herramientas/reproduccion_tercero.py reproducir)"
)


class ErrorReconstruccion(Exception):
    """Falla cerrado: `codigo` estable (para pruebas y mensajes) y detalle legible."""

    def __init__(self, codigo: str, detalle: str):
        super().__init__(f"{codigo}: {detalle}")
        self.codigo = codigo
        self.detalle = detalle


def sha256_bytes(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def sha256_fichero(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def _corto(sha: str | None) -> str:
    return (sha or "—")[:8]


def _yaml():
    try:
        import yaml  # noqa: PLC0415  (solo lo necesita quien lee contratos)
    except ImportError as exc:
        raise ErrorReconstruccion("FALTA_PYYAML", "se leen contratos YAML: `pip install pyyaml` o usa la imagen de operacion/Dockerfile") from exc
    return yaml


# --- lo registrado -----------------------------------------------------------------------------------------------------------------

def huellas_registradas(territorio: str, motor: Path = MOTOR, edicion: str = EDICION) -> dict:
    """Lo que el repositorio registra del paquete de un territorio: entradas con su sha256 (contrato), recuentos de `source_baseline`,
    `package_sha256` y, si están, el recibo de P10 y la última generación registrada con su `source_manifest_sha256`."""
    carpeta = motor / "territorios" / territorio
    ruta = carpeta / "config" / f"{territorio}_{edicion}.yaml"
    if not ruta.is_file():
        raise ErrorReconstruccion("SIN_CONTRATO", f"no existe el contrato {ruta}")
    yaml = _yaml()
    c = yaml.safe_load(ruta.read_text(encoding="utf-8")) or {}
    try:
        base = c["validation"]["source_baseline"]
        gen = c["generation_state"]
        provincias = [str(p) for p in c["territory_contract"]["province_codes"]]
        artefactos = {s["artifact"]["path"]: s["artifact"] for s in c["resolved_source_contract"]["sources"].values()}
        entradas = [{"ruta": str(i["path"]), "sha256": str(i["sha256"]), "bytes": (artefactos.get(i["path"]) or {}).get("bytes"),
                     "rol": i.get("role")} for i in gen["source_inputs"]]
    except (KeyError, TypeError) as exc:
        raise ErrorReconstruccion("CONTRATO_INCOMPLETO", f"{ruta.name} no declara {exc}: sin eso no hay huella contra la que comprobar") from exc
    reg = {"contrato": ruta, "provincias": provincias, "edicion": str(base.get("edition")), "package_sha256": str(base.get("package_sha256")),
           "package_sha256_generacion": str(gen.get("package_sha256")), "entradas": entradas,
           "secciones": base.get("target_section_count"), "poblacion": base.get("population_total"),
           "recibo": None, "generacion": None}
    recibos = []
    for f in (carpeta / "evidencia" / "fuentes_territoriales" / edicion).glob("*/*/receipt.json"):
        r = json.loads(f.read_text(encoding="utf-8"))
        if r.get("package_sha256") == reg["package_sha256"] and r.get("territory_id") == territorio:
            recibos.append((int(r["run_id"]), r, f))
    if recibos:
        _, r, f = max(recibos, key=lambda x: x[0])
        reg["recibo"] = {"run_id": r["run_id"], "artifact_sha256": r.get("artifact_sha256"), "fichero": f.relative_to(motor).as_posix()}
        reg["recibos"] = sorted(x[0] for x in recibos)  # un mismo paquete puede tener recibo de varios runs (P10 y las P00 que lo reutilizaron)
    generaciones = []
    for f in (carpeta / "evidencia" / "generaciones_m06").glob("*.json"):
        g = json.loads(f.read_text(encoding="utf-8"))
        if (g.get("identity") or {}).get("territory_id") == territorio:
            generaciones.append((int(f.stem), g, f))
    if generaciones:
        run, g, f = max(generaciones, key=lambda x: x[0])
        ent = g.get("inputs") or {}
        reg["generacion"] = {"run_id": run, "source_manifest_sha256": ent.get("source_manifest_sha256"),
                             "artifact_sha256": (ent.get("source_package_artifact") or {}).get("artifact_sha256"),
                             "fichero": f.relative_to(motor).as_posix()}
    return reg


# --- fuentes versionadas: motor/inputs ----------------------------------------------------------------------------------------------

def _leer_sumas(ruta: Path) -> dict[str, str]:
    """Fichero de huellas en formato `sha256sum` (`<sha256>  <nombre>`) como {nombre: sha256}."""
    out = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        partes = linea.strip().split(None, 1)
        if len(partes) == 2 and _SHA.match(partes[0]):
            out[partes[1].lstrip("*")] = partes[0]
    return out


def leer_padron_nacional(entradas: Path) -> bytes:
    """Bytes del ZIP nacional del padrón 65034 con su sha256 comprobado: el fichero `65034.csv.zip` de `entradas` si está o, si no, sus partes
    (`partes/*.partNN`), cada una contra `MANIFEST_PARTES.sha256` y el total contra `MANIFEST.sha256`. Falla cerrado ante cualquier huella que no case."""
    manifiesto = entradas / "MANIFEST.sha256"
    if not manifiesto.is_file():
        raise ErrorReconstruccion("SIN_MANIFIESTO", f"no existe {manifiesto}")
    esperado = _leer_sumas(manifiesto).get(ENTRADA_PADRON)
    if esperado is None:
        raise ErrorReconstruccion("SIN_MANIFIESTO", f"{manifiesto.name} no lista {ENTRADA_PADRON}")
    entero = entradas / "65034.csv.zip"
    if entero.is_file():
        datos = entero.read_bytes()
    else:
        carpeta = entradas / "partes"
        sumas = carpeta / "MANIFEST_PARTES.sha256"
        partes = sorted(carpeta.glob("65034.csv.zip.part*"))
        if not partes or not sumas.is_file():
            raise ErrorReconstruccion("PARTE_AUSENTE", f"no hay 65034.csv.zip ni partes con {sumas.name} en {entradas}: `motor/inputs/partes/reconstruir_fuentes.sh`")
        declaradas = _leer_sumas(sumas)
        trozos = []
        for parte in partes:
            if declaradas.get(parte.name) is None:
                raise ErrorReconstruccion("PARTE_SIN_HUELLA", f"{parte.name} no figura en {sumas.name}")
            trozo = parte.read_bytes()
            if sha256_bytes(trozo) != declaradas[parte.name]:
                raise ErrorReconstruccion("PARTE_SHA_DISTINTO", f"{parte.name}: {sumas.name} declara {declaradas[parte.name]} y el fichero tiene {sha256_bytes(trozo)}")
            trozos.append(trozo)
        faltan = sorted(n for n in declaradas if n.startswith("65034.csv.zip.part") and n not in {p.name for p in partes})
        if faltan:
            raise ErrorReconstruccion("PARTE_AUSENTE", f"faltan partes declaradas en {sumas.name}: {', '.join(faltan)}")
        datos = b"".join(trozos)
    if sha256_bytes(datos) != esperado:
        raise ErrorReconstruccion("FUENTE_SHA_DISTINTO", f"65034.csv.zip: {manifiesto.name} declara {esperado} y el conjunto tiene {sha256_bytes(datos)}")
    return datos


def extracto_padron(zip_nacional: bytes, declaracion: dict, anio: int, codigos: list[str], miembro: str = "65034.csv") -> bytes:
    """Padrón reducido que entra a la adquisición: cabecera y filas del año con Sexo y Edad «Total» (como `p10_desde_r2.extracto_en_streaming`),
    con `;` como el INE sirve la tabla y los contratos declaran (la copia versionada va con tabulador). La selección de la provincia, las
    reglas y la forma del CSV las hace luego la propia adquisición (`_filter_population`)."""
    from herramientas import adquirir_fuentes_oficiales as aq  # noqa: PLC0415
    reglas = aq._population_rules(declaracion)
    clave = str(anio).encode("ascii")
    salida = io.StringIO()
    w = csv.writer(salida, delimiter=";", lineterminator="\n")
    with zipfile.ZipFile(io.BytesIO(zip_nacional)) as z, z.open(miembro) as fh:
        primera = fh.readline().decode("utf-8-sig")
        delim = aq._detect_delimiter(primera)
        cab = next(csv.reader([primera], delimiter=delim))
        faltan = [c for c in reglas["required_columns"] if c not in cab]
        if faltan:
            raise ErrorReconstruccion("PADRON_SIN_COLUMNAS", "el padrón no trae: " + ", ".join(faltan))
        w.writerow(cab)
        ia, isx, ied = cab.index(reglas["year_col"]), cab.index(reglas["sex_col"]), cab.index(reglas["age_col"])
        for linea in fh:
            if clave not in linea:
                continue
            fila = next(csv.reader([linea.decode("utf-8")], delimiter=delim))
            if len(fila) > max(ia, isx, ied) and fila[ia].strip() == str(anio) and fila[isx].strip() in reglas["sex_total_values"] \
                    and fila[ied].strip() in reglas["age_total_values"]:
                w.writerow(fila)
    return salida.getvalue().encode("utf-8")


# --- espejo público de las páginas OGC ------------------------------------------------------------------------------------------------

def descargar_asset(url: str, intentos: int = 3, timeout: int = 120) -> bytes | None:
    """GET de un asset de release público; None si no existe (404); otro fallo se reintenta y, agotado, relanza."""
    for n in range(intentos):
        try:
            peticion = urllib.request.Request(url, headers={"User-Agent": "DiputadoDeDistrito/2.1 (+reconstruir_paquete_fuentes; solo GET)"})
            with abrir_url_https(peticion, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            if n + 1 >= intentos:
                raise
        except Exception:  # noqa: BLE001 - red cortada: se reintenta
            if n + 1 >= intentos:
                raise
        time.sleep(2 ** n)
    return None


class Espejo:
    """Páginas OGC del INE guardadas en los releases del repositorio. Cada lectura comprueba el sha256 del índice; sin pieza o sin huella, falla."""

    def __init__(self, indice: dict, local: Path | None = None, descargar=descargar_asset):
        self.indice, self.local, self.descargar = indice, local, descargar
        self.usadas: list[dict] = []

    def leer(self, url: str) -> bytes:
        ficha = self.indice["piezas"].get(url)
        if not ficha:
            raise ErrorReconstruccion("FUENTE_SIN_ESPEJO", f"{url} no está en el índice del espejo (motor/orchestracion/espejo_ine_ogc_secciones.json)")
        esperado = ficha.get("sha256") or ""
        if not esperado:
            raise ErrorReconstruccion("ESPEJO_PIEZA_SIN_HUELLA", f"{ficha['asset']}: el índice la declara sin sha256 (pendiente de subir): no entra sin huella")
        if self.local is not None:
            ruta = self.local / ficha["asset"]
            datos = ruta.read_bytes() if ruta.is_file() else None
            origen = str(ruta)
        else:
            etiqueta = ficha.get("release_tag") or self.indice["release_tag"]
            origen = f"https://github.com/{self.indice['repositorio']}/releases/download/{etiqueta}/{ficha['asset']}"
            datos = self.descargar(origen)
        if datos is None:
            raise ErrorReconstruccion("ESPEJO_ASSET_AUSENTE", f"no se encuentra {origen}")
        real = sha256_bytes(datos)
        if real != esperado:
            raise ErrorReconstruccion("ESPEJO_HUELLA_DISTINTA", f"{ficha['asset']}: el índice declara {esperado} y lo leído tiene {real}")
        self.usadas.append({"asset": ficha["asset"], "origen": origen, "sha256": real, "bytes": len(datos)})
        return datos


# --- fecha de escritura del .dbf ---------------------------------------------------------------------------------------------------------

def _miembros(zip_bytes: bytes) -> list[tuple[str, bytes]]:
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        return [(i.filename, z.read(i)) for i in z.infolist()]


def _escribir_zip(miembros: list[tuple[str, bytes]]) -> bytes:
    """El mismo ZIP que escribe `_write_shapefile_zip` (fecha fija, DEFLATE, 0o644, orden dado)."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as zf:
        for nombre, datos in miembros:
            info = zipfile.ZipInfo(nombre, date_time=(2025, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, datos)
    return out.getvalue()


def fecha_dbf(zip_bytes: bytes) -> date | None:
    """Fecha de la cabecera del .dbf (bytes 1-3: año-1900, mes, día), o None si el ZIP no trae .dbf o la fecha no es válida."""
    for nombre, datos in _miembros(zip_bytes):
        if nombre.lower().endswith(".dbf") and len(datos) >= 4:
            try:
                return date(1900 + datos[1], datos[2], datos[3])
            except ValueError:
                return None
    return None


def con_fecha_dbf(zip_bytes: bytes, fecha: date) -> bytes:
    """El mismo ZIP con la fecha de la cabecera del .dbf cambiada (único dato que GDAL toma del reloj)."""
    nuevos, visto = [], False
    for nombre, datos in _miembros(zip_bytes):
        if nombre.lower().endswith(".dbf"):
            datos = datos[:1] + bytes([fecha.year - 1900, fecha.month, fecha.day]) + datos[4:]
            visto = True
        nuevos.append((nombre, datos))
    if not visto:
        raise ErrorReconstruccion("SIN_DBF", "el seccionado reconstruido no trae .dbf")
    return _escribir_zip(nuevos)


def buscar_fecha_dbf(zip_bytes: bytes, sha_esperado: str, desde: date, hasta: date) -> date | None:
    """Primera fecha de [desde, hasta] con la que el ZIP tiene `sha_esperado`; None si ninguna. Solo cambian 3 bytes: si el sha256 coincide, todo lo demás es idéntico."""
    dia = desde
    while dia <= hasta:
        if sha256_bytes(con_fecha_dbf(zip_bytes, dia)) == sha_esperado:
            return dia
        dia += timedelta(days=1)
    return None


# --- reconstrucción ---------------------------------------------------------------------------------------------------------------------

def _entorno() -> dict:
    """Versiones que fijan los bytes del shapefile (`operacion/requirements.lock`)."""
    out = {"python": sys.version.split()[0]}
    for modulo in ("geopandas", "pyogrio", "shapely", "pandas", "numpy", "pyproj"):
        try:
            out[modulo] = __import__(modulo).__version__
        except Exception:  # noqa: BLE001
            out[modulo] = None
    try:
        import pyogrio  # noqa: PLC0415
        out["gdal"] = pyogrio.__gdal_version_string__
    except Exception:  # noqa: BLE001
        out["gdal"] = None
    return out


def _dentro_del_repositorio(ruta: Path, raiz: Path) -> bool:
    ruta, raiz = ruta.resolve(), raiz.resolve()
    return ruta == raiz or raiz in ruta.parents


def reconstruir(territorio: str, salida: Path, *, entradas: Path | None = None, espejo_local: Path | None = None,
                fecha: str = "auto", raiz: Path = RAIZ, descargar=descargar_asset, hoy: date | None = None) -> dict:
    """Escribe en `salida` las entradas de M01 del territorio y `reconstruccion.json`; devuelve ese informe. Nunca escribe dentro del repositorio."""
    if _dentro_del_repositorio(salida, raiz):
        raise ErrorReconstruccion("SALIDA_EN_REPOSITORIO", f"{salida} está dentro del repositorio: elige un directorio fuera (la reconstrucción no se versiona)")
    if fecha not in ("auto", "ninguna"):
        try:
            date.fromisoformat(fecha)
        except ValueError as exc:
            raise ErrorReconstruccion("FECHA_DBF_INVALIDA", f"--fecha-dbf {fecha!r}: usa AAAA-MM-DD, auto o ninguna") from exc
    motor = raiz / "motor"
    reg = huellas_registradas(territorio, motor)
    yaml = _yaml()
    from herramientas import adquirir_fuentes_oficiales as aq  # noqa: PLC0415
    declaracion = yaml.safe_load((motor / "territorios" / territorio / "config" / "fuentes_oficiales.yaml").read_text(encoding="utf-8"))
    catalogo = aq.load_yaml(raiz / "datos/fuentes/catalogo_oficial.yaml")
    anio = int((declaracion.get("territory") or {}).get("population_year") or EDICION)
    nacional = leer_padron_nacional(entradas or (motor / "inputs"))
    extracto = extracto_padron(nacional, declaracion, anio, reg["provincias"])
    espejo = Espejo(aq.cargar_indice_espejo(motor / "orchestracion" / "espejo_ine_ogc_secciones.json"), espejo_local, descargar)

    def fuente(url: str) -> bytes:
        return extracto if url == URL_PADRON else espejo.leer(url)

    with tempfile.TemporaryDirectory(prefix="ddd_reconstruir_") as tmp:
        _, inventario, _, decision = aq.acquire(catalog=catalogo, declaration=declaracion, evidence_dir=Path(tmp) / "ev",
                                                environment="production", acquisition_mode="official_live", fetcher=fuente, root_dir=raiz)
        if decision.get("decision") != "READY":
            raise ErrorReconstruccion("ADQUISICION_BLOQUEADA", json.dumps(decision.get("reasons"), ensure_ascii=False))
        producidas = {}
        for e in reg["entradas"]:
            fichero = Path(tmp) / "ev" / "materialized" / e["ruta"]
            if not fichero.is_file():
                raise ErrorReconstruccion("ENTRADA_NO_PRODUCIDA", f"la adquisición no produjo {e['ruta']} (el contrato la declara): ¿declaración distinta del contrato?")
            producidas[e["ruta"]] = fichero.read_bytes()
    cheques = {s["source_id"]: s.get("content_checks") or {} for s in inventario.get("sources", [])}
    recuento = {"secciones": (cheques.get("poblacion_por_sexo_y_edad") or {}).get("rows"),
                "poblacion": (cheques.get("poblacion_por_sexo_y_edad") or {}).get("selected_section_population_total")}

    ruta_secc = next((r for r in producidas if _RUTA_SECCIONADO.match(r)), None)
    esperado_secc = next((e["sha256"] for e in reg["entradas"] if e["ruta"] == ruta_secc), None)
    origen_fecha, fecha_usada = "escrita por GDAL (la del día)", fecha_dbf(producidas[ruta_secc]) if ruta_secc else None
    if ruta_secc and fecha != "ninguna":
        bytes_secc = producidas[ruta_secc]
        if fecha == "auto":
            if esperado_secc:
                hallada = buscar_fecha_dbf(bytes_secc, esperado_secc, DBF_DESDE, hoy or date.today())
                if hallada:
                    producidas[ruta_secc], fecha_usada, origen_fecha = con_fecha_dbf(bytes_secc, hallada), hallada, "recuperada: con ella el sha256 coincide con el del contrato"
        else:
            indicada = date.fromisoformat(fecha)
            producidas[ruta_secc], fecha_usada, origen_fecha = con_fecha_dbf(bytes_secc, indicada), indicada, "indicada con --fecha-dbf"

    salida.mkdir(parents=True, exist_ok=True)
    resultado = {}
    for e in reg["entradas"]:
        datos = producidas[e["ruta"]]
        destino = salida / e["ruta"]
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(datos)
        resultado[e["ruta"]] = {"sha256": sha256_bytes(datos), "bytes": len(datos), "esperado_sha256": e["sha256"], "esperado_bytes": e["bytes"],
                                "coincide": sha256_bytes(datos) == e["sha256"]}
    informe = {
        "schema": "ddd.reconstruccion-paquete/1.0", "territorio": territorio, "edicion": reg["edicion"], "contrato": reg["contrato"].relative_to(raiz).as_posix(),
        "fuentes": {"padron": {"origen": "motor/inputs (65034.csv.zip o sus partes), verificado contra MANIFEST.sha256 y MANIFEST_PARTES.sha256",
                               "sha256": sha256_bytes(nacional), "bytes": len(nacional)},
                    "secciones": espejo.usadas},
        "entradas": resultado, "recuento": recuento, "fecha_dbf": fecha_usada.isoformat() if fecha_usada else None, "fecha_dbf_origen": origen_fecha,
        "fecha_dbf_modo": "ninguna" if fecha == "ninguna" else ("auto" if fecha == "auto" else "indicada"),
        "entorno": _entorno(),
        "paquete_completo": {"package_sha256_registrado": reg["package_sha256"], "verificable": False, "motivo": PAQUETE_NO_VERIFICABLE},
    }
    (salida / "reconstruccion.json").write_text(json.dumps(informe, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    informe["_registro"] = reg
    return informe


# --- comparación ---------------------------------------------------------------------------------------------------------------------------

def comparar(informe: dict) -> dict:
    """Líneas y veredicto de la comparación entre lo reconstruido y lo registrado. `ok` solo si todas las entradas y los recuentos coinciden."""
    reg = informe["_registro"]
    lineas, ok = [], True
    for ruta, r in informe["entradas"].items():
        if r["coincide"]:
            extra = ""
            if _RUTA_SECCIONADO.match(ruta) and informe["fecha_dbf"]:
                extra = f" (fecha del .dbf {informe['fecha_dbf']}: {informe['fecha_dbf_origen']})"
            lineas.append(("COINCIDE", ruta, f"sha256 {r['sha256']}{extra}"))
        else:
            ok = False
            if _RUTA_SECCIONADO.match(ruta):
                entorno = informe["entorno"].get("gdal")
                modo, usada = informe.get("fecha_dbf_modo"), informe.get("fecha_dbf")
                if modo == "auto":
                    causa = (f"ninguna fecha del .dbf entre {DBF_DESDE} y hoy lo explica: la diferencia está en la geometría, los atributos o la versión de "
                             f"GDAL/pyogrio (entorno: {entorno})")
                elif modo == "ninguna":
                    causa = (f"no se buscó la fecha del .dbf (--fecha-dbf ninguna): se dejó la que escribe GDAL, la del día ({usada}); repite sin esa opción para "
                             f"que la busque desde {DBF_DESDE}. Si tampoco así coincide, la diferencia está en la geometría, los atributos o la versión de "
                             f"GDAL/pyogrio (entorno: {entorno})")
                elif modo == "indicada":
                    causa = (f"con la fecha indicada ({usada}) no coincide; repite sin --fecha-dbf para que busque desde {DBF_DESDE}. Si tampoco así, la "
                             f"diferencia está en la geometría, los atributos o la versión de GDAL/pyogrio (entorno: {entorno})")
                else:
                    causa = (f"no consta cómo se trató la fecha del .dbf en esta reconstrucción; la diferencia puede estar en esa fecha, en la geometría, "
                             f"los atributos o la versión de GDAL/pyogrio (entorno: {entorno})")
            else:
                causa = ("mismo origen y misma función de la adquisición: si el recuento coincide, cambió el formato; si no, cambió la tabla del INE "
                         "entre la adquisición y la copia versionada")
            lineas.append(("DIFIERE", ruta, f"esperado {r['esperado_sha256']} ({r['esperado_bytes']} bytes), obtenido {r['sha256']} ({r['bytes']} bytes). {causa}"))
    rec = informe["recuento"]
    for nombre, clave in (("secciones", "secciones"), ("población", "poblacion")):
        esperado, obtenido = reg[clave], rec.get(clave)
        if esperado is None:
            continue
        if obtenido == esperado:
            lineas.append(("COINCIDE", f"recuento de {nombre}", f"{obtenido} = source_baseline"))
        else:
            ok = False
            lineas.append(("DIFIERE", f"recuento de {nombre}", f"source_baseline {esperado}, reconstruido {obtenido}"))
    huellas = f"package_sha256 {reg['package_sha256']}"
    if reg["recibo"]:
        runs = ", ".join(str(r) for r in reg.get("recibos") or [reg["recibo"]["run_id"]])
        huellas += f" (recibos en la evidencia con ese package_sha256: runs {runs}; el más reciente, {reg['recibo']['fichero']})"
    if reg["generacion"]:
        huellas += f"; última generación registrada: run {reg['generacion']['run_id']}, source_manifest_sha256 {reg['generacion']['source_manifest_sha256']} ({reg['generacion']['fichero']})"
    lineas.append(("NO VERIFICABLE", "paquete completo", f"{huellas}. {PAQUETE_NO_VERIFICABLE}"))
    return {"ok": ok, "lineas": lineas}


def verificar(territorio: str, *, reconstruido: Path | None = None, entradas: Path | None = None, espejo_local: Path | None = None,
              fecha: str = "auto", raiz: Path = RAIZ, descargar=descargar_asset, hoy: date | None = None) -> dict:
    """Reconstruye en un directorio temporal (o lee `reconstruido`, escrito por `reconstruir`) y compara con lo registrado."""
    if reconstruido is not None:
        ficha = reconstruido / "reconstruccion.json"
        if not ficha.is_file():
            raise ErrorReconstruccion("SIN_RECONSTRUCCION", f"no existe {ficha}: ejecuta antes `reconstruir`")
        informe = json.loads(ficha.read_text(encoding="utf-8"))
        reg = huellas_registradas(territorio, raiz / "motor")
        for e in reg["entradas"]:  # se vuelven a medir los ficheros: el JSON no es la prueba, los bytes sí
            fichero = reconstruido / e["ruta"]
            if not fichero.is_file():
                raise ErrorReconstruccion("FICHERO_AUSENTE", f"falta {fichero}")
            sha = sha256_fichero(fichero)
            informe["entradas"][e["ruta"]] = {"sha256": sha, "bytes": fichero.stat().st_size, "esperado_sha256": e["sha256"],
                                              "esperado_bytes": e["bytes"], "coincide": sha == e["sha256"]}
        informe["_registro"] = reg
        return {"informe": informe, **comparar(informe)}
    with tempfile.TemporaryDirectory(prefix="ddd_verificar_") as tmp:
        informe = reconstruir(territorio, Path(tmp) / "r", entradas=entradas, espejo_local=espejo_local, fecha=fecha, raiz=raiz,
                              descargar=descargar, hoy=hoy)
    return {"informe": informe, **comparar(informe)}


def _imprimir(territorio: str, r: dict) -> int:
    for estado, que, detalle in r["lineas"]:
        print(f"{estado:15} {que}: {detalle}")
    if r["ok"]:
        print(f"RECONSTRUCCION_OK {territorio}: las entradas de M01 coinciden bit a bit con el contrato; el paquete completo no es verificable con fuentes públicas")
        return 0
    print(f"RECONSTRUCCION_DISTINTA {territorio}: ver las líneas DIFIERE")
    return 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    for nombre in ("reconstruir", "verificar"):
        p = sub.add_parser(nombre)
        p.add_argument("territorio")
        p.add_argument("--entradas", type=Path, default=None, help="carpeta con MANIFEST.sha256 y el padrón nacional (por defecto motor/inputs)")
        p.add_argument("--espejo", type=Path, default=None, help="carpeta con copia local de los assets del espejo (por defecto, GET a los releases públicos)")
        p.add_argument("--fecha-dbf", default="auto", help="fecha de escritura del .dbf: AAAA-MM-DD, auto (la que reproduce el sha256 del contrato) o ninguna")
        if nombre == "reconstruir":
            p.add_argument("--salida", type=Path, required=True)
        else:
            p.add_argument("--reconstruido", type=Path, default=None, help="carpeta escrita por `reconstruir` (si no, se reconstruye en un temporal)")
    a = ap.parse_args(argv)
    try:
        if a.orden == "reconstruir":
            informe = reconstruir(a.territorio, a.salida, entradas=a.entradas, espejo_local=a.espejo, fecha=a.fecha_dbf)
            for ruta, r in informe["entradas"].items():
                print(f"{'COINCIDE' if r['coincide'] else 'DIFIERE':9} {a.salida / ruta}  sha256 {r['sha256']}  ({r['bytes']} bytes)")
            print(f"escrito: {a.salida / 'reconstruccion.json'} (para el veredicto: verificar {a.territorio} --reconstruido {a.salida})")
            return 0
        return _imprimir(a.territorio, verificar(a.territorio, reconstruido=a.reconstruido, entradas=a.entradas, espejo_local=a.espejo, fecha=a.fecha_dbf))
    except ErrorReconstruccion as exc:
        print(f"RECONSTRUCCION_FALLA_CERRADO {exc.codigo} {exc.detalle}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
