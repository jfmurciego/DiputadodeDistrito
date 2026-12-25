#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Datos abiertos y fichas por distrito de las provincias nacionales completas (T-60).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.5.0 · FECHA: 2026-12-20 · ESTADO: candidato
CAMBIOS: 1.5.0 (M-A1-06): el README gana, en «Licencia», el párrafo «Fuentes no oficiales»: los resultados de 2023 del paquete son oficiales, los votos de 2011 a 2019 de `votos/` parten de una fuente secundaria (Observatorio Electoral de las Naciones)
  y los resultados autonómicos, que no forman parte del paquete, de esa misma fuente o de una copia archivada (Internet Archive, Wayback Machine); su licencia no está acreditada. Solo cambia el texto de `readme()`; INDEX.json, CSV, fichas y GeoJSON, idénticos.
MOTIVO 1.5.0: H-A1-02 de la auditoría del 17-12-2026: los textos legales no nombraban las fuentes secundarias; el README se escribe desde esta plantilla (texto a revisar por el propietario). `licencias_fuentes.py informe` calcula qué elecciones lleva `votos/` y comprueba que el README nombra las fuentes secundarias en uso.
CAMBIOS: 1.4.0 (M-A4CERT-13): los distritos exentos del suelo de población por el contrato de su territorio constan en el paquete: INDEX.json lleva por territorio el bloque
  `excepciones` (suelo del mapa, ruta del contrato y, por exención, fecha y autor de la decisión y los distritos exentos), la ficha `distrito-<n>.html` de cada distrito exento lleva un aviso,
  el índice de la provincia los enlaza y el README tiene la sección «Excepciones al suelo de población». Todo sale de `excepciones_publicas.py` (contrato + producto M06). Un territorio solo
  se reutiliza del INDEX previo si sus exenciones coinciden con las del contrato; `generar` falla (`DISTRITO_EXENTO_SIN_DECISION`, `EXCEPCION_SIN_DECISION`, `CONTRATO_AUSENTE`) si un
  distrito del mapa no tiene suelo y el contrato no lo explica; `comprobar` detecta un INDEX o una ficha que no siguen al contrato. Sin exenciones, INDEX.json por territorio, CSV, fichas y GeoJSON
  salen idénticos (el README gana la sección y dos frases).
MOTIVO 1.4.0: H-A4CERT-13 de la auditoría del 17-12-2026: 9 distritos de 7 provincias del paquete están por debajo del suelo por decisión registrada en el contrato y los datos abiertos no lo decían.
  El texto público (aviso y sección del README) sale de plantillas de `excepciones_publicas.py`: si el propietario prefiere otra redacción se cambia ahí y se regenera; nada llega al sitio hasta la P40.
CAMBIOS: 1.3.5 (M-A5-14): si junto a INDEX.json existe `aproximaciones.json` (inventario de votos reubicados por elección y provincia, `inventario_aproximaciones.py`), INDEX.json lleva su resumen en `aproximaciones` (ruta, sha256 y totales por elección). Sin ese fichero (hoy no está versionado) INDEX.json, CSV, fichas, GeoJSON y README salen idénticos.
MOTIVO 1.3.5: H-A5-14 de la auditoría del 18-12-2026: la aproximación geográfica de los votos reubicados solo constaba en informes internos.
CAMBIOS: 1.3.4 (M-A5-10, M-A5-18): el README declara que `votos_totales` suma solo los votos asignados a algún distrito (puede quedar por debajo del total oficial de la provincia; se mide con
  `datos_abiertos_votos.py conservacion`) y presenta `cobertura_epoca.json` (cobertura por elección anterior y provincia, `cobertura_epoca.py`). Solo cambia el texto de `readme()`; INDEX.json, CSV, fichas y GeoJSON, idénticos.
MOTIVO 1.3.4: H-A5-02, H-A5-11 y H-A5-13 de la auditoría del 18-12-2026; el README se escribe desde esta plantilla (texto a revisar por el propietario).
CAMBIOS: 1.3.3 (M-A6-05): el README del paquete dejaba de ser cierto: decía que no constaban los votos de cada partido y el paquete publicado los trae en `votos/`
  (`paquete_datos_abiertos.py empaquetar`). Solo cambia el texto de `readme()`; INDEX.json, CSV, fichas y GeoJSON, idénticos.
MOTIVO 1.3.3: H-A6-15 de la auditoría del 17-12-2026 (documentación pública desfasada); el README se escribe desde esta plantilla, así que corregir solo el fichero se perdería en la siguiente generación.
CAMBIOS: 1.3.2 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
CAMBIOS 1.3.1 (T-220): ids de territorio nuevos de la tabla maestra (aut01…nac52, D-61); el id viejo se lee vía ddd_core.territorio_ids.
ANTERIOR: archivo/legacy/herramientas/generar_datos_abiertos_v1.4.0_20261220.py
ANTERIOR (1.4.0): archivo/legacy/herramientas/generar_datos_abiertos_v1.3.5_20261220.py
ANTERIOR (1.3.5): archivo/legacy/herramientas/generar_datos_abiertos_v1.3.4_20261218.py
ANTERIOR (1.3.4): archivo/legacy/herramientas/generar_datos_abiertos_v1.3.3_20261218.py
ANTERIOR (1.3.3): archivo/legacy/herramientas/generar_datos_abiertos_v1.3.2_20261218.py
CAMBIOS 1.3.0 (T-249): el paquete usa el par de cada territorio: el M08 vigente y el M06 de su linaje (mismo run o el
  que acredita el manifiesto del run del M08, `linaje_m06_m08`; `pares_vigentes`), no el M06 más reciente. MOTIVO: el lote P50 43030563528 registró solo M06 nuevos de 34 territorios;
  su M06 vigente quedó sin M08 del mismo run, se omitieron en silencio y el paquete borró sus directorios (51 → 17).
  Guarda `DATOS_ABIERTOS_REDUCCION`: si el INDEX previo tenía un territorio que sigue en el registro y el nuevo no, falla
  antes de escribir INDEX.json o borrar directorios; avisa (`::warning::`) de cada territorio omitido y de cada «par antiguo
  en uso» (M06 vigente más nuevo que el del par); solo es retirada explícita un territorio sin ningún M06 o M08 de la elección en el registro.
CAMBIOS 1.2.0 (T-201): `vigentes_m06(registro, eleccion)` elige por (territorio, elección), por defecto 2023-07-23; una entrada de otra
  elección no desplaza a la vigente. Salida idéntica si el registro no trae elecciones.
CAMBIOS 1.1.0 (T-135): distritos numerados de 1 a K en CSV, fichas, INDEX.json, README y GeoJSON público (derivado del blob M06
  con propiedad `distrito`; su sha256 va en geojson.sha256 y el del GeoJSON M06 de origen en geojson.sha256_origen). El blob M06 no cambia.
QUÉ HACE: por cada circunscripción del Congreso (ámbito NAC del resolutor) con M08 vigente y el M06 de su linaje en motor/orchestracion/publicaciones_visor.json:
  - lee el M06 (blob inmutable, verificado con su sha256) y toma población, secciones y municipios de cada distrito;
  - copia el CSV de resultados de datos/resultados/ (T-53) comprobando que su manifiesto acredita ese M08;
  - lee el contrato del territorio (`excepciones_publicas.py`) y, si exime distritos del suelo de población, añade el bloque `excepciones` a INDEX.json, un aviso a la ficha de cada distrito exento y la sección
    «Excepciones al suelo de población» al README;
  - escribe datos/abiertos/<territorio>/resultados.csv, una ficha estática distrito-<n>.html por distrito y un
    índice por provincia; escribe datos/abiertos/INDEX.json (licencia, run, blob_sha, sha256 del ZIP de origen, del
    GeoJSON y del CSV), datos/abiertos/README.md (licencia CC BY 4.0) y datos/abiertos/index.html.
  El GeoJSON (~50 MB en total) no se versiona: `--materializar DIR` lo extrae del blob del registro, comprueba su sha256
  contra INDEX.json y lo deja en DIR/<territorio>/distritos.geojson junto al resto del paquete (lo usa el publicador).
  Nombres de distrito: opcionales, en datos/abiertos/nombres.json ({territorio: {"0": "nombre"}}); sin ellos la ficha
  muestra «Distrito N» y el campo nombre queda vacío en INDEX.json (T-59 los rellenará).
  Salida determinista e idempotente: un fichero que no cambia no se reescribe; un territorio con el mismo blob_sha y todos
  sus ficheros presentes no baja el blob.
Uso: python motor/herramientas/generar_datos_abiertos.py [--salida DIR] [--cache DIR] [--m06-dir DIR] [--materializar DIR] [--comprobar]
"""
from __future__ import annotations

import argparse
import hashlib
import html
import io
import json
import shutil
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import resultados_ligeros as rl  # noqa: E402
from linaje_m06_m08 import m06_del_m08  # noqa: E402
from numeracion_publica import csv_publico, geojson_publico, numero_publico  # noqa: E402
import excepciones_publicas as ep  # noqa: E402  (M-A4CERT-13: exenciones del suelo declaradas en el contrato del territorio)

ROOT = Path(__file__).resolve().parents[2]
SALIDA = ROOT / "datos/abiertos"
RESULTADOS = ROOT / "datos/resultados"
CONTRATOS = ROOT / "motor/territorios"  # <territorio>/config/<territorio>_2025.yaml (M-A4CERT-13)
DISTRITOS = ROOT / "datos/distritos"  # municipios_ine_2025.csv y toponimos_es.csv (nombre español del municipio exento)
REGISTRO = rl.REGISTRO_VISOR
ESQUEMA = "ddd.datos-abiertos/1.1"
NUMERACION = "1..K"
LICENCIA = {"id": "CC-BY-4.0", "nombre": "Creative Commons Atribución 4.0 Internacional",
            "url": "https://creativecommons.org/licenses/by/4.0/deed.es"}
ATRIBUCION = "Diputado de Distrito (https://github.com/jfmurciego/DiputadodeDistrito)"
ELECCION = "Elecciones generales de 2023 (Congreso)"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def escribir(ruta: Path, datos: bytes) -> None:
    if not ruta.exists() or ruta.read_bytes() != datos:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_bytes(datos)


def vigentes_m06(registro: Path = REGISTRO, eleccion: str = rl.ELECCION_POR_DEFECTO) -> dict[str, dict]:
    return rl.vigente_por_eleccion(json.loads(registro.read_text(encoding="utf-8"))["products"], "canonical_m06",
                                   eleccion, ambito="NAC")


def pares_vigentes(registro: Path = REGISTRO, eleccion: str = rl.ELECCION_POR_DEFECTO,
                   root: Path = ROOT) -> dict[str, tuple[dict, dict]]:
    """territorio → (M06, M08): el M08 vigente de la elección (el de datos/resultados/) y el M06 de su linaje."""
    prods = json.loads(registro.read_text(encoding="utf-8"))["products"]
    pares = {}
    for t, p8 in sorted(rl.vigente_por_eleccion(prods, "canonical_m08", eleccion, ambito="NAC").items()):
        p6 = m06_del_m08(prods, p8, root)
        if p6:
            pares[t] = (p6, p8)
    return pares


def retirados(previos, registro: Path = REGISTRO, eleccion: str = rl.ELECCION_POR_DEFECTO) -> set[str]:
    """Territorios del INDEX previo sin ningún M06 o M08 de la elección en el registro (retirada explícita)."""
    prods = json.loads(registro.read_text(encoding="utf-8"))["products"]
    m6 = rl.vigente_por_eleccion(prods, "canonical_m06", eleccion, ambito="NAC")
    m8 = rl.vigente_por_eleccion(prods, "canonical_m08", eleccion, ambito="NAC")
    return {t for t in previos if t not in m6 or t not in m8}


def extraer_geojson(zip_bytes: bytes) -> bytes:
    z = zipfile.ZipFile(io.BytesIO(zip_bytes))
    return z.read(next(n for n in sorted(z.namelist()) if n.endswith(".geojson")))


def etiqueta(p: dict) -> str:
    return p["territory_label"].removeprefix("Congreso ").strip()


def _e(x) -> str:
    return html.escape(str(x))


def ficha_html(prov: str, t: str, d: dict, lic: dict) -> str:
    nombre = d["nombre"] or f"Distrito {d['distrito']}"
    n = d["distrito"]
    fila = lambda k, v: f"<tr><th scope=\"row\">{_e(k)}</th><td>{_e(v)}</td></tr>"  # noqa: E731
    ganador = (f"{d['ganador']} ({d['votos_ganador']} votos, {d['porcentaje_ganador']} %)" if d["ganador"] else "sin dato")
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_e(nombre)} · {_e(prov)}</title>
<style>body{{font:16px/1.5 system-ui,sans-serif;max-width:40rem;margin:2rem auto;padding:0 1rem}}th{{text-align:left;padding-right:1rem}}</style>
</head><body>
<p><a href="index.html">← {_e(prov)}</a> · <a href="../index.html">Todas las provincias</a></p>
<h1>{_e(nombre)}</h1>
<p>Provincia de {_e(prov)}, distrito {n} de {d['total_distritos']}.</p>
{d.get('aviso_excepcion', '')}<table>
{fila('Población', d['poblacion'])}
{fila('Municipios', d['municipios'])}
{fila('Secciones censales', d['secciones'])}
{fila('Ganador 2023', ganador)}
{fila('Votos totales', d['votos_totales'])}
</table>
<p>Datos: <a href="distritos.geojson">GeoJSON de distritos</a> · <a href="resultados.csv">CSV de resultados</a>.
Licencia <a href="{_e(lic['url'])}">{_e(lic['id'])}</a>; atribución: {_e(ATRIBUCION)}.
Procedencia: run {_e(d['run_id'])}, blob {_e(d['blob_sha'])}.</p>
</body></html>
"""


def indice_provincia(prov: str, ent: dict) -> str:
    li = "\n".join(f"<li><a href=\"distrito-{d['distrito']}.html\">{_e(d['nombre'] or 'Distrito ' + str(d['distrito']))}</a>"
                   f" · {_e(d['poblacion'])} hab. · {_e(d['ganador'] or '—')}</li>" for d in ent["distritos"])
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_e(prov)} · datos abiertos</title></head><body style="font:16px/1.5 system-ui,sans-serif;max-width:40rem;margin:2rem auto;padding:0 1rem">
<p><a href="../index.html">← Todas las provincias</a></p>
<h1>{_e(prov)}</h1>
<p>{ent['n_distritos']} distritos · <a href="distritos.geojson">GeoJSON</a> (sha256 {ent['geojson']['sha256'][:12]}…) ·
<a href="resultados.csv">CSV</a> (sha256 {ent['resultados']['sha256'][:12]}…)</p>
{ep.aviso_indice(ent.get('excepciones'))}<ul>
{li}
</ul></body></html>
"""


def indice_general(idx: dict) -> str:
    li = "\n".join(f"<li><a href=\"{t}/index.html\">{_e(e['provincia'])}</a> · {e['n_distritos']} distritos</li>"
                   for t, e in idx["territorios"].items())
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Datos abiertos · Diputado de Distrito</title></head><body style="font:16px/1.5 system-ui,sans-serif;max-width:40rem;margin:2rem auto;padding:0 1rem">
<h1>Datos abiertos</h1>
<p>Distritos (GeoJSON) y resultados (CSV) por provincia, con fichas por distrito. Licencia
<a href="{_e(LICENCIA['url'])}">{_e(LICENCIA['id'])}</a>. Ver <a href="README.md">README</a> e <a href="INDEX.json">INDEX.json</a>.</p>
<ul>
{li}
</ul></body></html>
"""


def readme(idx: dict) -> str:
    return f"""# Datos abiertos de Diputado de Distrito

Paquete por provincia ({len(idx['territorios'])} provincias nacionales completas) con:

- `<territorio>/distritos.geojson`: distritos del producto territorial M06 publicado (EPSG:4326 / CRS84), con la propiedad `distrito` (1..K) en lugar
  del `district_id` interno del motor; `INDEX.json` lleva su sha256 (`geojson.sha256`) y el del GeoJSON M06 de origen (`sha256_origen`).
- `<territorio>/resultados.csv`: ganador por distrito en las {ELECCION.lower()} (columnas: distrito, poblacion,
  votos_totales, ganador, votos_ganador, porcentaje_ganador). Solo consta el ganador. `votos_totales` suma los votos que se asignaron a algún distrito de la provincia y puede quedar
  por debajo del total oficial de la provincia (`motor/herramientas/datos_abiertos_votos.py conservacion` mide la diferencia por provincia).
- `<territorio>/distrito-<n>.html`: ficha estática del distrito. Los distritos se numeran de 1 a K en cada provincia
  (no existe el distrito 0); hasta la versión 1.0 del paquete se numeraban desde 0 (`distrito-0.html` pasa a ser `distrito-1.html`, etc.). Si el contrato del territorio exime a un distrito del suelo
  de población, su ficha lleva un aviso (véase «Excepciones al suelo de población»).
- `votos/` (solo en el paquete publicado, no en el repositorio): `votos_partido_distrito.csv` (votos de cada partido por distrito) y `composicion_distrito.csv`;
  `datapackage.json` describe cada fichero.
- `cobertura_epoca.json`: para cada provincia y cada elección general anterior (2011-11, 2015-12, 2016-06, 2019-04 y 2019-11), si la provincia está lista para generar el mapa de su época (`LISTA`; no quiere decir que ese mapa esté ya generado ni publicado) o no (`BLOQUEADA_…` o `APARTADA_…`) y el motivo;
  lo escribe `motor/herramientas/cobertura_epoca.py` desde los contratos por época.
- `INDEX.json`: por territorio, run de origen, `blob_sha` del producto en git, sha256 del ZIP de origen, del GeoJSON y del CSV y, si el contrato del territorio exime distritos del suelo de población, el bloque `excepciones`.

{ep.seccion_readme(idx)}## Licencia

**{LICENCIA['nombre']} ({LICENCIA['id']})**, <{LICENCIA['url']}>. Puede copiar, redistribuir, adaptar y usar los datos,
también con fines comerciales, citando la fuente: «{ATRIBUCION}», y el run de procedencia. Se propone CC BY 4.0 por ser
la licencia abierta más usada para datos públicos y exigir solo atribución. Las fuentes oficiales subyacentes (INE,
Ministerio del Interior, BOE) conservan sus propias condiciones de reutilización.

**Fuentes no oficiales.** Los resultados de 2023 de este paquete son oficiales. Los votos de las elecciones generales de 2011 a 2019 que lleva `votos/` (solo en los
territorios cuyo mapa es el mismo) parten de una fuente secundaria, el Observatorio Electoral de las Naciones, contrastada con el BOE: su licencia no está acreditada. Los
resultados autonómicos del proyecto, que no forman parte de este paquete, parten, según el caso, de esa misma fuente o de una copia archivada en Internet Archive
(Wayback Machine). El detalle, producto a producto, está en `documentacion/AVISOS_LICENCIA.md` y en la salida de `python motor/herramientas/licencias_fuentes.py informe`.

## Verificación

`sha256sum` de cada fichero debe coincidir con `INDEX.json`. El GeoJSON procede del blob `blob_sha` del repositorio
`{rl.REPO}` (ZIP con huella `sha256_origen`).
"""


def generar(salida: Path = SALIDA, registro: Path = REGISTRO, resultados: Path = RESULTADOS,
            cache: Path | None = None, m06_dir: Path | None = None, contratos: Path | None = None,
            distritos: Path | None = None) -> dict:
    contratos = CONTRATOS if contratos is None else contratos
    distritos = DISTRITOS if distritos is None else distritos
    salida.mkdir(parents=True, exist_ok=True)
    previo = {}
    if (salida / "INDEX.json").exists():
        previo = json.loads((salida / "INDEX.json").read_text(encoding="utf-8")).get("territorios", {})
    nombres = {}
    if (salida / "nombres.json").exists():
        nombres = json.loads((salida / "nombres.json").read_text(encoding="utf-8"))
    man = json.loads((resultados / "MANIFEST.json").read_text(encoding="utf-8"))["territorios"]
    terr: dict[str, dict] = {}
    m6_vig = vigentes_m06(registro)
    for t, (p6, p8) in pares_vigentes(registro).items():
        if t in m6_vig and m6_vig[t]["run_id"] != p6["run_id"]:
            print(f"::warning::{t}: par antiguo en uso (M06 {p6['run_id']} + M08 {p8['run_id']}); el M06 vigente "
                  f"{m6_vig[t]['run_id']} no tiene M08 de su linaje", file=sys.stderr)
        if t not in man or man[t]["blob_sha"] != p8["blob_sha"]:
            print(f"::warning::{t}: datos abiertos omitido, el MANIFEST de resultados no acredita el M08 {p8['run_id']}",
                  file=sys.stderr)
            continue
        csv_bytes = (resultados / f"{t}.csv").read_bytes()
        if sha(csv_bytes) != man[t]["sha256_csv"]:
            raise ValueError(f"CSV de {t} no coincide con datos/resultados/MANIFEST.json")
        ant = previo.get(t)
        nom_t = nombres.get(t, {})
        decl = ep.declaradas_de(contratos, t)  # M-A4CERT-13: exenciones del suelo del contrato (falla cerrado si una no tiene decisión)
        d_t = salida / t
        fuente = sha(csv_bytes)
        mismo = bool(ant and ant["blob_sha"] == p6["blob_sha"] and ant.get("nombres") == nom_t
                     and ep.firma_bloque(ant.get("excepciones")) == ep.firma_declaradas(decl))
        if (mismo and ant.get("numeracion") == NUMERACION and ant["resultados"].get("fuente_sha256") == fuente
                and ant["geojson"].get("sha256_origen")
                and (d_t / "index.html").exists()
                and all((d_t / f"distrito-{d['distrito']}.html").exists() for d in ant["distritos"])):
            terr[t] = ant
            continue
        filas = {int(r.split(",")[0]): r.split(",") for r in csv_bytes.decode("utf-8").splitlines()[1:]}
        f = (m06_dir or cache or Path("/nonexistent")) / f"{t}_{p6['run_id']}.zip"
        datos = f.read_bytes() if f.exists() else (None if m06_dir else rl.bajar_blob(p6))
        if datos is None:
            print(f"::warning::{t}: datos abiertos omitido, falta el ZIP del M06 {p6['run_id']} en --m06-dir", file=sys.stderr)
            continue
        if sha(datos) != p6["sha256"]:
            raise ValueError(f"SHA-256 del M06 de {t} no coincide con el registro")
        gj_bytes = extraer_geojson(datos)
        gj = json.loads(gj_bytes)
        props = sorted((f_["properties"] for f_ in gj["features"]), key=lambda x: int(x["district_id"]))
        ents = []
        for pr in props:
            i = int(pr["district_id"])  # id interno del motor (0..K-1)
            r = filas.get(i)
            ents.append({"distrito": numero_publico(i), "nombre": nom_t.get(str(i)), "poblacion": pr["district_pop"],
                         "municipios": pr.get("municipality_count"), "secciones": pr.get("section_count"),
                         "ganador": r[3] if r else "", "votos_ganador": r[4] if r else "",
                         "porcentaje_ganador": r[5] if r else "", "votos_totales": r[2] if r else ""})
        prov, run_id, blob, sha_origen = etiqueta(p6), p6["run_id"], p6["blob_sha"], p6["sha256"]
        blq = ep.bloque(t, decl, props, prov, ep.nombres_municipios(distritos) if decl else {})  # None si no hay exenciones ni distritos exentos
        geo = {"ruta": f"{t}/distritos.geojson", "sha256": sha(geojson_publico(gj_bytes)), "sha256_origen": sha(gj_bytes)}
        pub = csv_publico(csv_bytes)
        ent = {"provincia": prov, "run_id": run_id, "blob_sha": blob, "sha256_origen": sha_origen,
               "n_distritos": len(ents), "nombres": nom_t, "numeracion": NUMERACION,
               "geojson": geo,
               "resultados": {"ruta": f"{t}/resultados.csv", "sha256": sha(pub), "fuente_sha256": fuente,
                              "blob_sha_m08": p8["blob_sha"], "run_id": p8["run_id"]},
               "distritos": [{k: v for k, v in e.items() if k in ("distrito", "nombre", "poblacion", "municipios", "secciones", "ganador")}
                             for e in ents]}
        if blq:
            ent["excepciones"] = blq
        escribir(d_t / "resultados.csv", pub)
        for viejo in d_t.glob("distrito-*.html"):  # fichas de numeraciones anteriores (p. ej. distrito-0.html)
            if viejo.name not in {f"distrito-{e['distrito']}.html" for e in ents}:
                viejo.unlink()
        for e in ents:
            e.update(total_distritos=len(ents), run_id=run_id, blob_sha=blob, aviso_excepcion=ep.aviso_html(blq, e["distrito"]))
            escribir(d_t / f"distrito-{e['distrito']}.html", ficha_html(prov, t, e, LICENCIA).encode("utf-8"))
        escribir(d_t / "index.html", indice_provincia(prov, ent).encode("utf-8"))
        terr[t] = ent
    perdidos = sorted(set(previo) - set(terr) - retirados(previo, registro))
    if perdidos:
        raise ValueError(f"DATOS_ABIERTOS_REDUCCION: {len(perdidos)} territorio(s) del INDEX previo sin regenerar: "
                         + ", ".join(perdidos))
    idx = {"schema": ESQUEMA, "licencia": LICENCIA, "atribucion": ATRIBUCION, "eleccion": ELECCION,
           "origen": "orchestracion/publicaciones_visor.json (canonical_m08 vigente + canonical_m06 de su linaje)",
           "territorios": dict(sorted(terr.items()))}
    if (salida / "aproximaciones.json").is_file():  # M-A5-14: inventario de votos reubicados, junto al producto
        import inventario_aproximaciones as ia
        idx["aproximaciones"] = ia.resumen_indice(salida / "aproximaciones.json")
    escribir(salida / "INDEX.json", (json.dumps(idx, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    escribir(salida / "README.md", readme(idx).encode("utf-8"))
    escribir(salida / "index.html", indice_general(idx).encode("utf-8"))
    for viejo in salida.iterdir():  # territorios que ya no están vigentes
        if viejo.is_dir() and viejo.name not in terr:
            shutil.rmtree(viejo)
    return idx


def materializar(destino: Path, salida: Path = SALIDA, registro: Path = REGISTRO, cache: Path | None = None,
                 m06_dir: Path | None = None) -> int:
    """Copia el paquete y añade distritos.geojson (del blob, verificado con el registro y con INDEX.json)."""
    idx = json.loads((salida / "INDEX.json").read_text(encoding="utf-8"))
    prods = {t: p6 for t, (p6, _) in pares_vigentes(registro).items()}
    if destino.exists():
        shutil.rmtree(destino)
    shutil.copytree(salida, destino, ignore=shutil.ignore_patterns("nombres.json"))
    for t, e in idx["territorios"].items():
        p = prods.get(t)
        if not p or p["blob_sha"] != e["blob_sha"]:
            raise ValueError(f"INDEX.json desfasado respecto al registro en {t}; regenera datos/abiertos/")
        f = (m06_dir or cache or Path("/nonexistent")) / f"{t}_{p['run_id']}.zip"
        datos = f.read_bytes() if f.exists() else rl.bajar_blob(p)
        if sha(datos) != p["sha256"]:
            raise ValueError(f"SHA-256 del M06 de {t} no coincide con el registro")
        gj = extraer_geojson(datos)
        if sha(gj) != e["geojson"].get("sha256_origen"):
            raise ValueError(f"SHA-256 del GeoJSON M06 de {t} no coincide con INDEX.json")
        pub = geojson_publico(gj)
        if sha(pub) != e["geojson"]["sha256"]:
            raise ValueError(f"SHA-256 del GeoJSON público de {t} no coincide con INDEX.json")
        (destino / t / "distritos.geojson").write_bytes(pub)
    return len(idx["territorios"])


def comprobar_excepciones(salida: Path, t: str, e: dict, contratos: Path) -> list[str]:
    """M-A4CERT-13: el bloque `excepciones` de INDEX.json sigue al contrato del territorio y cada distrito exento tiene su aviso."""
    try:
        decl = ep.declaradas_de(contratos, t)
    except ep.ErrorExcepciones as exc:
        return [f"{t}: {exc}"]
    blq = e.get("excepciones")
    err = []
    if ep.firma_bloque(blq) != ep.firma_declaradas(decl):
        err.append(f"{t}: el bloque excepciones de INDEX.json no sigue al contrato del territorio; regenera datos/abiertos/")
    for ex in (blq or {}).get("exenciones") or []:
        for d in ex["distritos"]:
            ficha = salida / t / f"distrito-{d['distrito']}.html"
            if not 1 <= d["distrito"] <= e["n_distritos"]:
                err.append(f"{t}: la excepción {ex['codigo']} nombra el distrito {d['distrito']}, que no existe")
            elif not ficha.exists() or ep.MARCA not in ficha.read_text(encoding="utf-8"):
                err.append(f"{t}: la ficha del distrito {d['distrito']} no lleva el aviso de excepción al suelo")
    return err


def comprobar(salida: Path = SALIDA, registro: Path = REGISTRO, contratos: Path | None = None) -> list[str]:
    """Sin red: INDEX.json frente al registro y los sha256 de los CSV frente al disco; y frente al contrato (excepciones al suelo)."""
    contratos = CONTRATOS if contratos is None else contratos
    err = []
    idx = json.loads((salida / "INDEX.json").read_text(encoding="utf-8"))
    prods = {t: p6 for t, (p6, _) in pares_vigentes(registro).items()}
    for t, e in idx["territorios"].items():
        if t not in prods or prods[t]["blob_sha"] != e["blob_sha"]:
            err.append(f"{t}: blob_sha desfasado respecto al registro")
        c = salida / e["resultados"]["ruta"]
        if not c.exists() or sha(c.read_bytes()) != e["resultados"]["sha256"]:
            err.append(f"{t}: CSV ausente o con otra huella")
        for d in e["distritos"]:
            if not (salida / t / f"distrito-{d['distrito']}.html").exists():
                err.append(f"{t}: falta la ficha del distrito {d['distrito']}")
        err += comprobar_excepciones(salida, t, e, contratos)
    leido = (salida / "README.md").read_text(encoding="utf-8") if (salida / "README.md").exists() else ""
    if ep.seccion_readme(idx) not in leido:
        err.append("README.md: falta la sección «Excepciones al suelo de población» o no sigue a INDEX.json")
    return err


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--salida", type=Path, default=SALIDA)
    ap.add_argument("--registro", type=Path, default=REGISTRO)
    ap.add_argument("--cache", type=Path)
    ap.add_argument("--m06-dir", type=Path, help="ZIP <territorio>_<run>.zip ya descargados (sin red)")
    ap.add_argument("--materializar", type=Path, help="copia el paquete a DIR con los GeoJSON verificados")
    ap.add_argument("--comprobar", action="store_true", help="solo verifica INDEX.json frente al registro y el disco")
    a = ap.parse_args(argv)
    if a.comprobar:
        err = comprobar(a.salida, a.registro)
        print("\n".join(err) or "datos_abiertos al día")
        return 1 if err else 0
    if a.materializar:
        n = materializar(a.materializar, a.salida, a.registro, a.cache, a.m06_dir)
        print(f"{n} provincias materializadas en {a.materializar}")
        return 0
    idx = generar(a.salida, a.registro, RESULTADOS, a.cache, a.m06_dir)
    print(f"{len(idx['territorios'])} provincias en {a.salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
