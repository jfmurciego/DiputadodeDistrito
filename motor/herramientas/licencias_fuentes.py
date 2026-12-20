#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Licencia de cada fuente del índice de ARC-E (E-8, T-530) e informe de licencias por producto (M-A1-06).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.2.0 · FECHA: 2026-12-20 · ESTADO: candidato
CAMBIOS: 1.2.0 (M-A1-06): subcomando `informe` (tabla producto → fuentes → estado de licencia: acreditada, secundaria o sin acreditar; proveedores del índice; si los textos públicos nombran las fuentes
  secundarias y archivadas que usa algún producto) y opción `--estricto` (sale con 1 si un producto publicable depende de una fuente sin licencia acreditada; por defecto el informe no bloquea). Las reglas
  de licencia, `--comprobar` y el índice, idénticos.
MOTIVO 1.2.0: H-A1-02 de la auditoría del 17-12-2026: 636 de 659 fuentes sin licencia acreditada, la comprobación no bloquea y los avisos legales no nombraban a las secundarias; no había forma de saber qué producto depende de qué fuente.
ANTERIOR: archivo/legacy/herramientas/licencias_fuentes_v1.1.1_20261220.py
CAMBIOS: 1.1.1 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR (1.1.1): archivo/legacy/herramientas/licencias_fuentes_v1.1.0_20261207.py
CAMBIOS: 1.1.0 (T-605): regla del Callejero del Censo Electoral del INE (aviso legal: reutilización citando la fuente), acreditada en archivo/docs/ESTUDIOS/T482_BUSCA_TU_DISTRITO/LICENCIA_INE.md. 1.0.0: fichero nuevo.
MOTIVO: las 651 fuentes de motor/orchestracion/fuentes_r2.json no llevaban licencia. Una licencia no se escribe de memoria:
  cada regla cita el fichero del repositorio donde consta y la frase que lo prueba; si esa frase ya no está en el fichero,
  la comprobación falla. Lo que ninguna regla acredita queda «sin acreditar» (y se cuenta aparte), nunca se rellena.
ANTERIOR (1.1.0): archivo/legacy/herramientas/licencias_fuentes_v1.0.0_20261201.py
QUÉ HACE: asigna a cada entrada de `fuentes` el campo `licencia` = {estado, texto, fuente} (acreditada) o
  {estado: «sin acreditar», motivo}. Reglas por origen_url:
  - Ministerio del Interior (Infoelectoral): `license` de motor/configuracion/contratos_infoelectoral.yaml.
  - INE, cartografía de secciones (`seccionado_<año>.zip`): tabla de licencias de datos/fuentes/observatorio_autonomicas/iturriak.html.
  - Xunta de Galicia (abertos.xunta.gal): fila «Comunidades autónomas» de esa misma tabla.
  - Todo lo demás (625 piezas del Observatorio, tablas estadísticas del INE): sin acreditar.
  No consulta la red: acredita lo que consta en el repositorio, no lo que diga hoy el proveedor (eso lo cubre el inventario).
INFORME (1.2.0): no escribe nada y no consulta la red. Para cada producto (los mapas de los territorios nacionales, el paquete de datos abiertos de esos territorios y cada manifiesto de
  `datos/resultados/doble_vuelta_autonomicas/`) lista las fuentes
  de las que depende, su proveedor y clase (oficial, secundaria, archivo, espejo) y el estado de su licencia: «acreditada» (una regla de este fichero lo prueba), «secundaria» (fuente no oficial o copia
  archivada, sin licencia acreditada) o «sin acreditar» (fuente oficial cuya licencia el repositorio no acredita). El estado del producto es el peor de sus fuentes; el contraste de totales y una copia idéntica
  a la oficial no cuentan. El paquete de datos abiertos lleva, además de los resultados de 2023, los votos de las elecciones anteriores cuyo mapa es el mismo (los calcula
  `datos_abiertos_votos.paquete_votos()`, que es lo que se empaqueta): parten del Observatorio y el paquete sale «secundario»; con otra `--raiz` el informe no lo evalúa y lo avisa.
  Acreditar una licencia sigue siendo decisión del propietario: ninguna regla se añade sin citar el fichero del repositorio donde consta.
USO: python motor/herramientas/licencias_fuentes.py [--comprobar] [--indice RUTA] [--raiz DIR]
  sin opciones: escribe `licencia` en el índice; --comprobar: sale con 1 si el índice no coincide o una frase de acreditación ya no consta.
  python motor/herramientas/licencias_fuentes.py informe [--formato md|json] [--estricto] [--raiz DIR]
  --estricto: sale con 1 si un producto publicable depende de una fuente sin licencia acreditada, si un proveedor no está clasificado o si un texto público no nombra una fuente secundaria o archivada en uso.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit
import sys as _sys_t754  # noqa: E402
from pathlib import Path as _Path_t754  # noqa: E402
if str(_Path_t754(__file__).resolve().parents[1]) not in _sys_t754.path:  # T-754: los paquetes viven en motor/
    _sys_t754.path.insert(0, str(_Path_t754(__file__).resolve().parents[1]))
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)

ROOT = Path(__file__).resolve().parents[2]
INDICE = "motor/orchestracion/fuentes_r2.json"
TABLA = "datos/fuentes/observatorio_autonomicas/iturriak.html"
CONTRATOS = "configuracion/contratos_infoelectoral.yaml"
SIN_ACREDITAR = "sin acreditar"
ACREDITADA = "acreditada"

# (patrón de origen_url, texto de la licencia, fichero que la acredita, frases que deben constar en él)
REGLAS = (
    (r"^https://infoelectoral\.interior\.gob\.es/",
     "CC BY 4.0 (datos.gob.es); cita obligatoria: «Origen de los datos: Ministerio del Interior»", CONTRATOS,
     ("license: 'CC BY 4.0 (datos.gob.es); cita obligatoria: «Origen de los datos: Ministerio del Interior»'",)),
    (r"^https://www\.ine\.es/prodyser/cartografia/seccionado_\d{4}\.zip$",
     "CC BY 4.0", TABLA, ("Cartografía digitalizada de secciones censales", "CC BY 4.0")),
    (r"^https://www\.ine\.es/prodyser/callejero/caj_esp/caj_esp_\d{6}\.zip$",
     "Reutilización citando la fuente: «Elaboración propia con datos extraídos del sitio web del INE: www.ine.es» (aviso legal del INE)",
     "archivo/docs/ESTUDIOS/T482_BUSCA_TU_DISTRITO/LICENCIA_INE.md",
     ("Elaboración propia con datos extraídos del sitio web del INE: www.ine.es", "Debe citarse la fuente de la información objeto de reutilización")),
    (r"^https://abertos\.xunta\.gal/",
     "Reutilización citando la fuente (datos abiertos de cada comunidad)", TABLA,
     ("Comunidades autónomas", "Reutilización citando la fuente (datos abiertos de cada comunidad)")),
)
MOTIVO = "no consta licencia en el repositorio; pedirla al proveedor (el inventario no la inventa)"


def licencia_de(origen_url: str) -> dict:
    for patron, texto, fuente, _ in REGLAS:
        if re.search(patron, origen_url or ""):
            return {"estado": ACREDITADA, "texto": texto, "fuente": fuente}
    return {"estado": SIN_ACREDITAR, "motivo": MOTIVO}


def aplicar(datos: dict) -> dict:
    for ficha in datos["fuentes"].values():
        ficha["licencia"] = licencia_de(ficha.get("origen_url"))
    return datos


def resumen(datos: dict) -> dict:
    est = [f.get("licencia", {}).get("estado") for f in datos["fuentes"].values()]
    return {"fuentes": len(est), "acreditadas": est.count(ACREDITADA), "sin_acreditar": est.count(SIN_ACREDITAR),
            "sin_campo": len(est) - est.count(ACREDITADA) - est.count(SIN_ACREDITAR)}


def evidencias(raiz: Path) -> list[str]:
    """Reglas cuya frase de acreditación ya no consta en su fichero."""
    fallos = []
    for _, _, fuente, frases in REGLAS:
        ruta = (raiz_motor(raiz) if fuente == CONTRATOS else raiz) / fuente  # T-754: CONTRATOS vive en motor/
        texto = ruta.read_text(encoding="utf-8") if ruta.exists() else ""
        for f in frases:
            if f not in texto:
                fallos.append(f"{fuente}: ya no consta «{f}»")
    return fallos


def serializar(datos: dict) -> str:
    return json.dumps(datos, ensure_ascii=False, indent=2) + "\n"


# ── Informe de licencias por producto (M-A1-06, H-A1-02) ──────────────────────────────────────────────────
CATALOGO = "motor/orchestracion/catalogo_procedencia.json"
AUTONOMICAS = "datos/resultados/doble_vuelta_autonomicas"
NOTACION = "configuracion/notacion_territorial.csv"  # relativa a motor/ (T-754)
TEXTOS = ("documentacion/AVISOS_LICENCIA.md", "datos/abiertos/README.md")
URL_SECCIONADO = "https://www.ine.es/prodyser/cartografia/seccionado_{anio}.zip"
PUBLICABLES = ("PUBLICABLE", "DATOS_ABIERTOS")
OFICIAL, SECUNDARIA, ARCHIVO, ESPEJO, SIN_CLASIFICAR = "oficial", "secundaria", "archivo", "espejo", "sin clasificar"

# host (sin «www.») → (nombre, clase, marca). La marca es la frase que los textos públicos deben llevar cuando el proveedor es
# secundario o archivado y algún producto parte de él. Un host que no está aquí queda «sin clasificar» y `--estricto` lo señala.
PROVEEDORES = {
    "infoelectoral.interior.gob.es": ("Ministerio del Interior (Infoelectoral)", OFICIAL, None),
    "ine.es": ("Instituto Nacional de Estadística (INE)", OFICIAL, None),
    "abertos.xunta.gal": ("Xunta de Galicia", OFICIAL, None),
    "sadei.es": ("SADEI (Principado de Asturias)", OFICIAL, None),
    "gencat.cat": ("Generalitat de Cataluña", OFICIAL, None),
    "econet.carm.es": ("Centro Regional de Estadística de Murcia (CREM)", OFICIAL, None),
    "datosabiertos.castillalamancha.es": ("Junta de Castilla-La Mancha (datos abiertos)", OFICIAL, None),
    "hauteskundeak.euskadi.eus": ("Gobierno Vasco", OFICIAL, None),
    "datosabiertos.navarra.es": ("Gobierno de Navarra", OFICIAL, None),
    "dadesobertes.gva.es": ("Generalitat Valenciana", OFICIAL, None),
    "cantabria.es": ("Gobierno de Cantabria", OFICIAL, None),  # t220: no es id (dominio)
    "ibestat.es": ("Instituto de Estadística de las Islas Baleares (IBESTAT)", OFICIAL, None),
    "nazioenbehatokia.eus": ("Observatorio Electoral de las Naciones", SECUNDARIA, "Observatorio Electoral de las Naciones"),
    "web.archive.org": ("Internet Archive (Wayback Machine)", ARCHIVO, "Wayback Machine"),
    "raw.githubusercontent.com": ("GitHub (copia pública de datos de la Generalitat de Cataluña)", ESPEJO, None),
}


def _host(url: str | None) -> str:
    return urlsplit(url or "").netloc.lower().removeprefix("www.")


def proveedor_de(url: str | None, organismo: str | None = None) -> tuple[str, str, str | None]:
    """(nombre, clase, marca) del proveedor de una URL; sin URL, por el nombre del organismo; lo no reconocido queda «sin clasificar»."""
    ficha = PROVEEDORES.get(_host(url))
    if ficha is None and organismo:
        ficha = next((f for f in PROVEEDORES.values() if f[0] == organismo), None)
    return ficha or (organismo or _host(url) or "desconocido", SIN_CLASIFICAR, None)


def estado_de(url: str | None, clase: str) -> str:
    """acreditada (una regla lo prueba), secundaria (fuente no oficial o copia archivada, sin licencia acreditada) o sin acreditar."""
    if licencia_de(url or "")["estado"] == ACREDITADA:
        return ACREDITADA
    return SECUNDARIA if clase in (SECUNDARIA, ARCHIVO) else SIN_ACREDITAR


def _fila(rol: str, url: str | None, organismo: str | None = None, depende: bool = True, nota: str | None = None,
          ficheros: int = 1) -> dict:
    nombre, clase, _ = proveedor_de(url, organismo)
    fila = {"rol": rol, "proveedor": nombre, "clase": clase, "estado": estado_de(url, clase), "depende": depende,
            "ficheros": ficheros, "url": url}
    if nota:
        fila["nota"] = nota
    return fila


def _unir(filas: list[dict]) -> list[dict]:
    """Una fila por (rol, proveedor, estado): suma los ficheros del mismo proveedor (cuatro CSV de Galicia, cuatro de Murcia)."""
    unidas: dict[tuple, dict] = {}
    for f in filas:
        clave = (f["rol"], f["proveedor"], f["estado"], f["depende"])
        if clave in unidas:
            unidas[clave]["ficheros"] += f["ficheros"]
        else:
            unidas[clave] = dict(f)
    return list(unidas.values())


def _territoriales(cat: dict, ids: list[str], anios_extra=()) -> list[dict]:
    """Población y secciones censales de los mapas de esos territorios (el catálogo dice qué año de sección usó cada uno)."""
    filas = [_fila("población", cat["fuentes_oficiales"]["poblacion_por_sexo_y_edad"]["url"])]
    anios = {str(cat["territorios"][t]["fuente_territorial"]["section_year"]) for t in ids
             if (cat["territorios"].get(t) or {}).get("fuente_territorial")} | {str(a) for a in anios_extra if a}
    return filas + [_fila("secciones", URL_SECCIONADO.format(anio=a)) for a in sorted(anios)]


def _publicable(cat: dict, ids: list[str]) -> bool:
    return any(p.get("vigente") and p.get("publicacion") in PUBLICABLES
               for t in ids for p in (cat["territorios"].get(t) or {}).get("productos", []))


def _url_catalogo(cat: dict, organismo: str | None, eleccion) -> str | None:
    """URL del catálogo de fuentes oficiales de ese organismo y esa elección (para manifiestos que solo traen el organismo)."""
    host = next((h for h, f in PROVEEDORES.items() if f[0] == organismo), None)
    for d in ((cat.get("fuentes_oficiales") or {}).get("resultados_electorales") or {}).values():
        if host and _host(d.get("url")) == host and str(eleccion) in d.get("url", ""):
            return d["url"]
    return None


def _resultados_nacionales(cat: dict, ids: list[str]) -> list[dict]:
    oficiales = (cat.get("fuentes_oficiales") or {}).get("resultados_electorales") or {}
    elecciones = sorted({p["eleccion"] for t in ids for p in cat["territorios"][t]["productos"]
                         if p.get("vigente") and p.get("eleccion")})
    return [_fila("resultados", (oficiales.get(e) or {}).get("url"), nota=f"elección {e}") for e in elecciones]


def _historicas_del_paquete(raiz: Path) -> list[str] | None:
    """Elecciones anteriores a la vigente cuyos votos lleva `votos/` del paquete de datos abiertos: las que calcula `datos_abiertos_votos.paquete_votos()`,
    que es lo que empaqueta. Solo se evalúa en el repositorio real: con otra raíz, None (no evaluable)."""
    if raiz.resolve() != ROOT.resolve():
        return None
    import datos_abiertos_votos as dav  # noqa: PLC0415  (carga perezosa: lee los CSV históricos)
    filas = csv.DictReader(io.StringIO(dav.paquete_votos()[dav.F_VOTOS]["datos"].decode("utf-8")))
    return sorted({f["eleccion"] for f in filas} - {dav.VIGENTE})


def _fecha(eleccion: str) -> str:
    return f"{eleccion[:4]}-{eleccion[4:]}" if re.fullmatch(r"\d{6}", eleccion) else eleccion


def _resultados_autonomica(m: dict, cat: dict) -> list[dict]:
    f = m.get("fuentes") or {}
    sec = (cat.get("fuentes_secundarias") or {}).get("nazioenbehatokia") or {}
    filas = []
    if f.get("observatorio"):
        filas.append(_fila("resultados", sec.get("url"), organismo=sec.get("proveedor"), ficheros=len(f["observatorio"])))
    for clave, v in f.items():
        if clave in ("oficial", "espejo") or not isinstance(v, dict) or not (v.get("url") or v.get("organismo")):
            continue
        contraste = clave.startswith("cuadre")
        filas.append(_fila("contraste" if contraste else "resultados",
                           v.get("url") or _url_catalogo(cat, v.get("organismo"), m.get("eleccion")),
                           organismo=v.get("organismo"), depende=not contraste,
                           nota="solo contrasta totales" if contraste else None))
    for v in (f.get("oficial") or {}).values():
        filas.append(_fila("resultados", v.get("url")))
    for v in (f.get("espejo") or {}).values():
        igual = bool(v.get("igual_al_original"))
        filas.append(_fila("copia de descarga", v.get("url"), depende=not igual,
                           nota="idéntica a la oficial (mismo sha256)" if igual else None))
    if not any(x["rol"] == "resultados" for x in filas):
        filas.append(_fila("resultados", None, nota="el manifiesto no declara de dónde salen los resultados"))
    return filas


def _nombres(raiz: Path) -> dict[str, str]:
    ruta = raiz_motor(raiz) / NOTACION
    if not ruta.exists():
        return {}
    lineas = [x for x in ruta.read_text(encoding="utf-8").splitlines() if x and not x.startswith("#")]
    return {r["codigo"].strip().lower(): r["nombre_es"].strip() for r in csv.DictReader(io.StringIO("\n".join(lineas)))}


def _producto(pid: str, titulo: str, publicable: bool, filas: list[dict]) -> dict:
    filas = _unir(filas)
    estados = [f["estado"] for f in filas if f["depende"]]
    estado = ACREDITADA if all(e == ACREDITADA for e in estados) else SECUNDARIA if SECUNDARIA in estados else SIN_ACREDITAR
    return {"id": pid, "titulo": titulo, "publicable": publicable, "estado": estado, "fuentes": filas}


def productos_de(raiz: Path, cat: dict, historicas: list[str] | tuple = ()) -> list[dict]:
    """`historicas`: elecciones anteriores a la vigente cuyos votos lleva el paquete de datos abiertos; esos votos parten de la fuente secundaria del catálogo."""
    nombres = _nombres(raiz)
    nac = sorted(t for t in cat["territorios"] if re.fullmatch(r"nac\d\d", t))
    productos = []
    if nac:
        base = _territoriales(cat, nac) + _resultados_nacionales(cat, nac)
        rango = f"{len(nac)} circunscripciones ({nac[0]} a {nac[-1]})"
        sec = (cat.get("fuentes_secundarias") or {}).get("nazioenbehatokia") or {}
        fechas = ", ".join(_fecha(e) for e in historicas)
        productos.append(_producto("mapas_nacionales", f"Mapas de distritos (M06, M08) de {rango}", _publicable(cat, nac), base))
        productos.append(_producto(
            "datos_abiertos_nacionales", f"Paquete de datos abiertos de {rango}: resultados de 2023" + (f" y votos por partido de {fechas}" if historicas else ""),
            _publicable(cat, nac),
            base + ([_fila("resultados", sec.get("url"), organismo=sec.get("proveedor"), nota=f"votos de {fechas}")] if historicas else [])))
    for ruta in sorted((raiz / AUTONOMICAS).glob("*/*/MANIFEST.json")):
        m = json.loads(ruta.read_text(encoding="utf-8"))
        t = m.get("territorio") or ruta.parts[-3]
        eleccion = str(m.get("eleccion", ruta.parts[-2]))
        productos.append(_producto(
            f"autonomicas_{t}_{eleccion}", f"Resultados autonómicos: {nombres.get(t, t)} ({t}), elecciones {_fecha(eleccion)}",
            _publicable(cat, [t]), _territoriales(cat, [t], [m.get("seccionado_historico")]) + _resultados_autonomica(m, cat)))
    return productos


def proveedores_del_indice(datos: dict) -> list[dict]:
    por: dict[str, dict] = {}
    for ficha in datos["fuentes"].values():
        nombre, clase, _ = proveedor_de(ficha.get("origen_url"))
        d = por.setdefault(nombre, {"proveedor": nombre, "clase": clase, "fuentes": 0, "acreditadas": 0, "sin_acreditar": 0})
        d["fuentes"] += 1
        d["acreditadas" if (ficha.get("licencia") or {}).get("estado") == ACREDITADA else "sin_acreditar"] += 1
    return sorted(por.values(), key=lambda d: (-d["fuentes"], d["proveedor"]))


def textos_de(raiz: Path, productos: list[dict]) -> list[dict]:
    """Proveedores secundarios o archivados de los que parte algún producto y qué texto público los nombra."""
    marcas = {n: m for n, c, m in PROVEEDORES.values() if m}
    en_uso = sorted({f["proveedor"] for p in productos for f in p["fuentes"] if f["proveedor"] in marcas})
    leidos = {t: (raiz / t).read_text(encoding="utf-8").lower() if (raiz / t).exists() else "" for t in TEXTOS}
    return [{"proveedor": n, "marca": marcas[n], "nombrado_en": [t for t in TEXTOS if marcas[n].lower() in leidos[t]],
             "falta_en": [t for t in TEXTOS if marcas[n].lower() not in leidos[t]]} for n in en_uso]


def bloqueos_de(productos: list[dict]) -> list[dict]:
    """Fuentes sin licencia acreditada de las que dependen productos publicables, de la que más productos frena a la que menos."""
    por: dict[tuple, dict] = {}
    for p in productos:
        for f in p["fuentes"]:
            if p["publicable"] and f["depende"] and f["estado"] != ACREDITADA:
                d = por.setdefault((f["proveedor"], f["rol"], f["estado"]),
                                   {"proveedor": f["proveedor"], "rol": f["rol"], "estado": f["estado"], "productos": 0})
                d["productos"] += 1
    return sorted(por.values(), key=lambda d: (-d["productos"], d["proveedor"], d["rol"]))


def construir_informe(raiz: Path = ROOT, indice: str = INDICE, historicas: list[str] | tuple | None = None) -> dict:
    """`historicas`: elecciones anteriores cuyos votos lleva el paquete de datos abiertos; sin darlas se calculan (solo en el repositorio real)."""
    cat = json.loads((raiz / CATALOGO).read_text(encoding="utf-8"))
    datos = json.loads((raiz / indice).read_text(encoding="utf-8"))
    avisos = []
    if historicas is None:
        historicas = _historicas_del_paquete(raiz)
        if historicas is None:
            historicas = ()
            avisos.append("los votos del paquete de datos abiertos solo se evalúan en el repositorio real: con otra raíz no se sabe qué elecciones anteriores lleva")
    productos = productos_de(raiz, cat, historicas)
    prov = proveedores_del_indice(datos)
    sin_clasificar = sorted({f["proveedor"] for p in productos for f in p["fuentes"] if f["clase"] == SIN_CLASIFICAR}
                            | {d["proveedor"] for d in prov if d["clase"] == SIN_CLASIFICAR})
    r = resumen(datos)
    return {"resumen": {**r, "productos": len(productos), "publicables": sum(p["publicable"] for p in productos),
                        "acreditados": sum(p["estado"] == ACREDITADA for p in productos)},
            "productos": productos, "bloqueos": bloqueos_de(productos), "proveedores": prov, "textos": textos_de(raiz, productos),
            "sin_clasificar": sin_clasificar, "avisos": avisos}


def problemas_estrictos(inf: dict) -> list[str]:
    """Lo que `--estricto` no deja pasar: una línea por producto publicable con fuentes sin acreditar, por texto que no nombra una secundaria y por proveedor sin clasificar."""
    out = []
    for p in inf["productos"]:
        malas = [f"{f['proveedor']} ({f['rol']}): {f['estado']}" for f in p["fuentes"] if f["depende"] and f["estado"] != ACREDITADA]
        if p["publicable"] and malas:
            out.append(f"{p['titulo']} depende de " + "; ".join(malas))
    for t in inf["textos"]:
        out += [f"{rel} no nombra a {t['proveedor']}, fuente de algún producto" for rel in t["falta_en"]]
    out += [f"proveedor sin clasificar: {n} (añádelo a PROVEEDORES)" for n in inf["sin_clasificar"]]
    return out


def a_markdown(inf: dict) -> str:
    r = inf["resumen"]
    out = ["# Informe de licencias por producto", "",
         f"Sale de `{INDICE}`, `{CATALOGO}` y los manifiestos de `{AUTONOMICAS}`. No consulta la red: dice lo que consta en el repositorio.", "",
         f"- Fuentes del índice: {r['fuentes']} ({r['acreditadas']} con licencia acreditada, {r['sin_acreditar']} sin acreditar).",
         f"- Productos: {r['productos']} ({r['publicables']} publicables); con todas sus fuentes acreditadas: {r['acreditados']}.", "",
         "Estado de un producto: **acreditada** (todas las fuentes de las que depende tienen licencia acreditada por una regla que cita su prueba), "
         "**secundaria** (alguna fuente no es oficial, o es una copia archivada, y no tiene licencia acreditada) o **sin acreditar** "
         "(fuente oficial cuya licencia el repositorio no acredita).", "",
         "## Productos", "", "| Producto | Publicable | Estado | Fuentes |", "|---|---|---|---|"]
    for p in inf["productos"]:
        celdas = []
        for f in p["fuentes"]:
            n = f" ×{f['ficheros']}" if f["ficheros"] > 1 else ""
            celdas.append(f"{f['proveedor']} ({f['rol']}{n}): {f['estado']}" + ("" if f["depende"] else " [no cuenta]"))
        out.append(f"| {p['titulo']} | {'sí' if p['publicable'] else 'no'} | **{p['estado']}** | {'; '.join(celdas)} |")
    out += ["", "## Qué fuentes frenan más productos publicables", "", "| Fuente | Estado | Productos |", "|---|---|---|"]
    out += [f"| {b['proveedor']} ({b['rol']}) | {b['estado']} | {b['productos']} |" for b in inf["bloqueos"]]
    out += ["", "## Proveedores del índice de fuentes", "", "| Proveedor | Clase | Fuentes | Acreditadas | Sin acreditar |", "|---|---|---|---|---|"]
    out += [f"| {d['proveedor']} | {d['clase']} | {d['fuentes']} | {d['acreditadas']} | {d['sin_acreditar']} |" for d in inf["proveedores"]]
    out += ["", "## Textos públicos", "", "| Fuente secundaria o archivada en uso | " + " | ".join(f"`{t}`" for t in TEXTOS) + " |",
          "|---|" + "---|" * len(TEXTOS)]
    out += [f"| {t['proveedor']} | " + " | ".join("nombrada" if x in t["nombrado_en"] else "**FALTA**" for x in TEXTOS) + " |" for t in inf["textos"]]
    if inf["avisos"]:
        out += ["", "## Avisos", ""] + [f"- {a}." for a in inf["avisos"]]
    if inf["sin_clasificar"]:
        out += ["", "## Proveedores sin clasificar", ""] + [f"- {n}: añádelo a `PROVEEDORES` con su clase." for n in inf["sin_clasificar"]]
    out += ["", "Acreditar una licencia es decisión del propietario: ninguna regla se añade sin citar el fichero del repositorio donde consta.", ""]
    return "\n".join(out)


def main_informe(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="licencias_fuentes.py informe", description="Informe de licencias por producto (M-A1-06)")
    ap.add_argument("--raiz", type=Path, default=ROOT)
    ap.add_argument("--indice", default=INDICE)
    ap.add_argument("--formato", choices=("md", "json"), default="md")
    ap.add_argument("--estricto", action="store_true",
                    help="sale con 1 si un producto publicable depende de una fuente sin licencia acreditada, si un proveedor no está clasificado "
                         "o si un texto público no nombra una fuente secundaria o archivada en uso")
    a = ap.parse_args(argv)
    try:
        inf = construir_informe(a.raiz, a.indice)
    except (OSError, ValueError, KeyError, TypeError, ImportError, RuntimeError) as e:
        print(f"::error::informe de licencias: no se pudo construir ({type(e).__name__}: {e})", file=sys.stderr)
        return 2
    print(json.dumps(inf, ensure_ascii=False, indent=2) if a.formato == "json" else a_markdown(inf))
    if not a.estricto:
        return 0
    problemas = problemas_estrictos(inf)
    for x in problemas:
        print(f"::error::{x}", file=sys.stderr)
    return 1 if problemas else 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv and argv[0] == "informe":
        return main_informe(argv[1:])
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raiz", type=Path, default=ROOT)
    ap.add_argument("--indice", default=INDICE)
    ap.add_argument("--comprobar", action="store_true")
    a = ap.parse_args(argv)
    ruta = a.raiz / a.indice
    actual = ruta.read_text(encoding="utf-8")
    nuevo = serializar(aplicar(json.loads(actual)))
    r = resumen(json.loads(nuevo))
    print(f"licencias: {r['acreditadas']} acreditadas, {r['sin_acreditar']} sin acreditar, de {r['fuentes']} fuentes")
    if a.comprobar:
        fallos = evidencias(a.raiz)
        if actual != nuevo:
            fallos.append(f"{a.indice} sin licencias al día: python motor/herramientas/licencias_fuentes.py")
        for f in fallos:
            print(f"::error::{f}", file=sys.stderr)
        return 1 if fallos else 0
    ruta.write_text(nuevo, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
