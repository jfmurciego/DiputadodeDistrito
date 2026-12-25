#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Matriz de reconstrucción: dónde está cada producto, cuántas copias independientes tiene y si se rehace desde fuentes públicas.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Matriz de reconstrucción sin red
FECHA: 2026-12-18
ESTADO: candidato
CAMBIOS: fichero nuevo.
MOTIVO: M-A9GOB-13 de la auditoría del 18-12-2026. El proyecto declara que un tercero puede reproducirlo y que el archivo no pierde nada, pero
  ningún documento decía cuántas copias independientes tiene cada producto, dónde están, ni qué se pierde si cae GitHub, si cae R2 o si se
  compromete la cuenta. Esta herramienta lo calcula sin red a partir de los inventarios versionados; `documentacion/CONTINUIDAD_ARCHIVO.md`
  recoge el resultado y los escenarios.
ANTERIOR: ninguna (fichero nuevo)
QUÉ HACE: lee (solo lectura, biblioteca estándar, sin red) los inventarios versionados y devuelve, por familia de producto: inventario de origen,
  nº de objetos, cuántos llevan sha256, bytes registrados, reparto de copias por dominio de fallo, objetos con menos de 2 copias y si el producto
  se puede rehacer desde fuentes públicas. Evalúa los escenarios «GitHub cae», «R2 cae» y «cuenta comprometida».
DOMINIOS DE FALLO: `github` (repositorio, releases, blobs), `r2` (Cloudflare R2), `zenodo` (depósitos con DOI), `fuente_oficial` (el sitio del
  organismo que publica el dato). Dos objetos del mismo dominio cuentan como UNA copia independiente.
LÍMITES: cuenta lo que los inventarios DECLARAN. La presencia en R2 se comprueba contra el único listado real del bucket que hay versionado (P74 del
  2026-12-12, `INV_LISTADO_R2`: clave y bytes, sin sha256); un objeto posterior al listado solo cuenta si el inventario de su familia lo declara con fecha
  posterior. No comprueba que un blob de git sobreviva a la recolección de basura de GitHub ni vuelve a listar R2 (un verificador de integridad es paso futuro). «Reconstruible» solo vale `True` donde hay un procedimiento que devuelve el mismo
  sha256 desde un origen público o desde el propio repositorio; lo que genera el motor se declara NO reconstruible mientras la reproducción bit a bit
  no esté comprobada (`documentacion/REPRODUCCION_POR_TERCEROS.md`, «Estado real»).
REGLA: un producto no reconstruible con menos de 2 copias independientes es un fallo (`verificar`), salvo las familias de `DEUDA_DECLARADA`, que están
  documentadas en `documentacion/CONTINUIDAD_ARCHIVO.md`. Una familia nueva con una sola copia falla.
USO: python motor/herramientas/matriz_reconstruccion.py [--raiz DIR] [--json | --markdown | --comprobar]
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
SCHEMA = "ddd.matriz-reconstruccion/1.0"
DOMINIOS = ("github", "r2", "zenodo", "fuente_oficial")

INV_REGISTRO = "motor/orchestracion/publicaciones_visor.json"
INV_ALMACEN_M06 = "motor/orchestracion/almacen_m06_r2.json"
INV_ARCHIVO = "motor/orchestracion/archivo_r2.json"
INV_FUENTES = "motor/orchestracion/fuentes_r2.json"
INV_RESULTADOS = "datos/resultados/MANIFEST.json"
INV_P10 = "archivo/docs/ESTUDIOS/T145_PODA_R2/copias_p10_por_edicion.csv"
INV_DOI = "web/visor/v4/doi_versiones.json"
INV_ENTRADAS = "motor/inputs/MANIFEST.sha256"
INV_LISTADO_R2 = "archivo/docs/ESTUDIOS/T760_PODA_R2/inventario_r2_20261212.csv"
FECHA_LISTADO_R2 = "2026-12-12"
HERRAMIENTA_REFERENCIA = "motor/herramientas/publicar_paquete_referencia.py"

# Familias cuyo único punto de copia está documentado como deuda (documentacion/CONTINUIDAD_ARCHIVO.md, «Deuda declarada»).
# Quitar una familia de aquí exige que ya no tenga objetos con menos de 2 copias; añadir una exige decisión del propietario.
DEUDA_DECLARADA = frozenset({"mapas_m06", "resultados", "paquetes_p10", "archivo_ejecuciones", "codigo"})

# Orden para rehacer el archivo desde cero (cada familia dice en qué paso se produce).
ORDEN = (
    (1, "Repositorio", "Clonar `main` (código, contratos e inventarios). Hoy solo hay copia en GitHub."),
    (2, "Fuentes oficiales", "Bajar INE, Interior y BOE y comprobar cada sha256 contra `motor/orchestracion/fuentes_r2.json` y `motor/inputs/MANIFEST.sha256`."),
    (3, "Paquetes P10", "Restaurar el paquete de fuentes de cada territorio (`package_sha256` de su contrato); no se rehace desde la fuente pública."),
    (4, "M01-M03", "Preparar base territorial, adyacencias y grafo con el código de `main` y el paquete del paso 3."),
    (5, "P30 y M06", "Generar los distritos (canónico M04+M05, cadenas ReCom y Deslinde) y consolidarlos en M06."),
    (6, "M07-M08", "Agregar los resultados electorales a los distritos y cerrar el producto final."),
    (7, "Publicación (P40, P50)", "Publicar sitio y datos abiertos; los paquetes con DOI se depositan en Zenodo."),
)

# Familia -> (nombre, reconstruible, requiere, desde qué, paso del ORDEN en que se produce)
FAMILIAS = {
    "codigo": ("Código del proyecto (repositorio)", False, (), "no hay otra copia: Zenodo no admite código (`documentacion/PUBLICACION_ZENODO.md`)", 1),
    "fuentes": ("Fuentes INE, Interior y BOE", True, ("fuente_oficial",),
                "de su origen público (`origen_url`) mientras el proveedor sirva el mismo sha256", 2),
    "paquetes_p10": ("Paquetes de fuentes P10 por territorio", False, (), "no: el INE cambia tablas; solo existen como paquete", 3),
    "mapas_m06": ("Mapas M06 del registro", False, (), "no comprobado bit a bit (`documentacion/REPRODUCCION_POR_TERCEROS.md`)", 5),
    "resultados": ("Resultados por distrito (M08)", False, (), "no comprobado bit a bit; depende del M06 y de las fuentes electorales", 6),
    "web": ("Código y textos del sitio (`web/`)", True, ("github",), "del repositorio con la P40", 7),
    "paquetes_zenodo": ("Paquetes de mapas con DOI (versiones reales)", False, (), "no: cada versión se firma y se deposita una vez", 7),
    "archivo_ejecuciones": ("Artefactos de ejecuciones archivados en R2", False, (), "no: el run y su artefacto caducaron en GitHub", 7),
}

ESCENARIOS = {
    "github_cae": ("GitHub cae", ("github",),
                   "Cuenta, repositorio, releases y blobs de git inaccesibles; R2, Zenodo y los organismos siguen."),
    "r2_cae": ("R2 cae", ("r2",), "El bucket de Cloudflare se pierde o queda inaccesible; GitHub, Zenodo y los organismos siguen."),
    "cuenta_comprometida": ("Cuenta comprometida", ("github", "r2"),
                            "Quien controla la cuenta de GitHub alcanza también las credenciales de R2 (viven como secretos y variables de GitHub): "
                            "se da por perdido todo lo que solo está en GitHub o en R2. Se supone intactos Zenodo (versiones ya publicadas) y los organismos."),
}


def _json(raiz: Path, rel: str):
    p = raiz / rel
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


def _sha(valor) -> str | None:
    return valor if isinstance(valor, str) and re.fullmatch(r"[0-9a-f]{64}", valor) else None


def _bytes(valor) -> int | None:
    return valor if isinstance(valor, int) and not isinstance(valor, bool) and valor >= 0 else None


def _obj(ident: str, sha, tam, dominios) -> dict:
    return {"id": str(ident), "sha256": _sha(sha), "bytes": _bytes(tam), "dominios": sorted(set(dominios))}


def _listado_r2(raiz: Path) -> dict[str, int] | None:
    """Claves del listado real de R2 (P74, 2026-12-12) con sus bytes; None si el fichero no está."""
    p = raiz / INV_LISTADO_R2
    if not p.is_file():
        return None
    with p.open(encoding="utf-8", newline="") as f:
        return {fila["clave"]: int(fila["bytes"]) for fila in csv.DictReader(f)}


def _referencia_release(raiz: Path) -> set[str]:
    """Territorios que `publicar_paquete_referencia.py` publica en su release (lee la constante REFERENCIA sin importar el módulo)."""
    p = raiz / HERRAMIENTA_REFERENCIA
    if not p.is_file():
        return set()
    for nodo in ast.parse(p.read_text(encoding="utf-8")).body:
        if isinstance(nodo, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "REFERENCIA" for t in nodo.targets):
            valor = ast.literal_eval(nodo.value)
            return set(valor) if isinstance(valor, dict) else set()
    return set()


def _shas_en_repositorio(raiz: Path) -> set[str]:
    """sha256 de las entradas versionadas en `motor/inputs/` (las que reconstruye `partes/reconstruir_fuentes.sh`)."""
    p = raiz / INV_ENTRADAS
    if not p.is_file():
        return set()
    out = set()
    for linea in p.read_text(encoding="utf-8").splitlines():
        trozos = linea.split()
        if trozos and _sha(trozos[0]):
            out.add(trozos[0])
    return out


def _mapas_m06(raiz: Path):
    reg, alm = _json(raiz, INV_REGISTRO), _json(raiz, INV_ALMACEN_M06)
    if reg is None:
        return [], [INV_REGISTRO]
    runs_release = {str(o.get("run_id")) for o in ((alm or {}).get("objetos") or {}).values()}   # release de GitHub que respalda el run
    listado = _listado_r2(raiz) or {}
    runs_r2 = {n for k in listado if k.startswith("arc-p/m06/") for n in re.findall(r"(?<!\d)(\d{10,12})(?!\d)", k)}
    objs = []
    for p in reg.get("products", []):
        if p.get("kind") != "canonical_m06":
            continue
        run = str(p.get("run_id"))
        dom = ({"github"} if p.get("blob_sha") or run in runs_release else set()) | ({"r2"} if run in runs_r2 else set())
        objs.append(_obj(p.get("id"), p.get("sha256"), None, dom))
    return objs, [INV_REGISTRO, INV_ALMACEN_M06, INV_LISTADO_R2]


def _resultados(raiz: Path):
    man = _json(raiz, INV_RESULTADOS)
    if man is None:
        return [], [INV_RESULTADOS]
    return [_obj(t, e.get("sha256_csv"), None, {"github"} if e.get("blob_sha") else set())
            for t, e in sorted((man.get("territorios") or {}).items())], [INV_RESULTADOS]


def _paquetes_p10(raiz: Path):
    p = raiz / INV_P10
    if not p.is_file():
        return [], [INV_P10]
    en_release = _referencia_release(raiz)
    listado = _listado_r2(raiz) or {}
    objs = []
    with p.open(encoding="utf-8", newline="") as f:
        for fila in csv.DictReader(f):
            dom = {"r2"} if fila.get("clave_origen") in listado else set()      # la copia por edición (`clave_destino`) es un plan: no cuenta
            if fila.get("territorio") in en_release:
                dom.add("github")
            objs.append(_obj(f"{fila.get('territorio')}/{fila.get('edicion')}", fila.get("package_sha256"), None, dom))
    return objs, [INV_P10, HERRAMIENTA_REFERENCIA, INV_LISTADO_R2]


def _fuentes(raiz: Path):
    inv = _json(raiz, INV_FUENTES)
    if inv is None:
        return [], [INV_FUENTES]
    versionadas = _shas_en_repositorio(raiz)
    listado = _listado_r2(raiz) or {}
    objs = []
    for nombre, e in sorted((inv.get("fuentes") or {}).items()):
        dom = set()
        if e.get("clave") in listado:                                           # `estado` suele decir «pendiente» aunque el objeto ya esté en R2
            dom.add("r2")
        if e.get("release") or "release" in str(e.get("respaldo") or "").lower() or _sha(e.get("sha256")) in versionadas:
            dom.add("github")
        if e.get("origen_url"):
            dom.add("fuente_oficial")
        objs.append(_obj(nombre, e.get("sha256"), e.get("bytes"), dom))
    return objs, [INV_FUENTES, INV_ENTRADAS, INV_LISTADO_R2]


def _web(raiz: Path):
    base = raiz / "web"
    objs = []
    for f in sorted(base.rglob("*")) if base.is_dir() else []:
        if f.is_file() and "__pycache__" not in f.parts:
            datos = f.read_bytes()
            objs.append(_obj(f.relative_to(raiz).as_posix(), hashlib.sha256(datos).hexdigest(), len(datos), {"github"}))
    return objs, ["web/"]


def _paquetes_zenodo(raiz: Path):
    doi = _json(raiz, INV_DOI)
    if doi is None:
        return [], [INV_DOI]
    objs = []
    for v in doi.get("versiones", []):
        if v.get("entorno") != "Zenodo":
            continue
        for p in v.get("paquetes", []):
            objs.append(_obj(f"{v.get('version')}/{p.get('territorio')}", p.get("sha256"), None,
                             {"zenodo"} | ({"github"} if v.get("tag") else set())))
    return objs, [INV_DOI]


def _archivo_ejecuciones(raiz: Path):
    inv = _json(raiz, INV_ARCHIVO)
    if inv is None:
        return [], [INV_ARCHIVO]
    listado = _listado_r2(raiz) or {}
    return [_obj(k, e.get("sha256"), e.get("tamano_bytes"),
                 {"r2"} if k in listado or str(e.get("archivado_en", ""))[:10] > FECHA_LISTADO_R2 else set())     # lo archivado después del listado solo consta en el inventario
            for k, e in sorted((inv.get("artefactos") or {}).items())], [INV_ARCHIVO, INV_LISTADO_R2]


def _codigo(raiz: Path):
    ok = (raiz / "CITATION.cff").is_file()
    return ([_obj("repositorio", None, None, {"github"})] if ok else []), ["CITATION.cff", "documentacion/PUBLICACION_ZENODO.md"]


_EXTRACTORES = {
    "codigo": _codigo, "fuentes": _fuentes, "paquetes_p10": _paquetes_p10, "mapas_m06": _mapas_m06,
    "resultados": _resultados, "web": _web, "paquetes_zenodo": _paquetes_zenodo, "archivo_ejecuciones": _archivo_ejecuciones,
}


def _familia(ident: str, objs: list[dict], inventarios: list[str]) -> dict:
    nombre, reconstruible, requiere, desde, paso = FAMILIAS[ident]
    menos2 = [o for o in objs if len(o["dominios"]) < 2]
    huella = hashlib.sha256("\n".join(f"{o['id']} {o['sha256'] or '-'}" for o in objs).encode("utf-8")).hexdigest()
    return {
        "id": ident, "nombre": nombre, "inventarios": inventarios, "objetos": len(objs),
        "con_sha256": sum(1 for o in objs if o["sha256"]),
        "bytes_registrados": sum(o["bytes"] for o in objs if o["bytes"] is not None),
        "sin_bytes": sum(1 for o in objs if o["bytes"] is None),
        "por_dominio": {d: sum(1 for o in objs if d in o["dominios"]) for d in DOMINIOS},
        "copias": {"0": sum(1 for o in objs if not o["dominios"]), "1": sum(1 for o in objs if len(o["dominios"]) == 1),
                   "2": sum(1 for o in objs if len(o["dominios"]) == 2), "3+": sum(1 for o in objs if len(o["dominios"]) >= 3)},
        "menos_de_2_copias": len(menos2),
        "menos_de_2_copias_bytes": sum(o["bytes"] for o in menos2 if o["bytes"] is not None),
        "reconstruible": reconstruible, "reconstruible_requiere": list(requiere), "reconstruible_desde": desde,
        "paso": paso, "deuda_declarada": ident in DEUDA_DECLARADA, "huella_inventario": huella,
        "_objetos": objs,
    }


def _escenario(clave: str, familias: list[dict]) -> dict:
    nombre, perdidos, descripcion = ESCENARIOS[clave]
    filas, no_rec_perdidos = [], 0
    for fam in familias:
        sobreviven = sum(1 for o in fam["_objetos"] if set(o["dominios"]) - set(perdidos))
        sin_copia = fam["objetos"] - sobreviven
        rehacible = fam["reconstruible"] and not (set(fam["reconstruible_requiere"]) & set(perdidos))
        irrecuperables = 0 if rehacible else sin_copia
        no_rec_perdidos += irrecuperables
        bytes_irrec = 0 if rehacible else sum(o["bytes"] or 0 for o in fam["_objetos"] if not set(o["dominios"]) - set(perdidos))
        filas.append({"familia": fam["id"], "sobreviven": sobreviven, "sin_copia": sin_copia,
                      "rehacibles_desde_fuentes": sin_copia - irrecuperables, "irrecuperables": irrecuperables,
                      "irrecuperables_bytes": bytes_irrec})
    return {"id": clave, "nombre": nombre, "dominios_perdidos": list(perdidos), "descripcion": descripcion,
            "objetivo": "0",
            "irrecuperables": no_rec_perdidos, "familias": filas}


def construir_matriz(raiz: Path | str = RAIZ) -> dict:
    """Matriz completa, determinista y sin red. Sin marcas de tiempo: dos llamadas sobre los mismos ficheros dan el mismo resultado."""
    raiz = Path(raiz)
    familias = []
    for ident in FAMILIAS:
        objs, inventarios = _EXTRACTORES[ident](raiz)
        familias.append(_familia(ident, objs, inventarios))
    escenarios = [_escenario(c, familias) for c in ESCENARIOS]
    for f in familias:
        del f["_objetos"]
    return {"schema": SCHEMA, "dominios": list(DOMINIOS), "orden": [list(x) for x in ORDEN], "familias": familias, "escenarios": escenarios}


def verificar(matriz: dict) -> list[str]:
    """Fallos: inventario ausente o vacío, y producto no reconstruible con menos de 2 copias fuera de `DEUDA_DECLARADA`."""
    errores = []
    for f in matriz["familias"]:
        if f["objetos"] == 0:
            errores.append(f"MATRIZ_INVENTARIO_VACIO {f['id']}: sin objetos en {', '.join(f['inventarios'])}")
        elif not f["reconstruible"] and f["menos_de_2_copias"] and not f["deuda_declarada"]:
            errores.append(f"MATRIZ_UNA_SOLA_COPIA {f['id']}: {f['menos_de_2_copias']} de {f['objetos']} objetos no reconstruibles "
                           f"con menos de 2 copias independientes")
    return errores


def _mib(f: dict) -> str:
    if f["sin_bytes"] == f["objetos"]:
        return "sin dato"
    mib = f"{f['bytes_registrados'] / 1024 / 1024:,.1f} MiB".replace(",", "X").replace(".", ",").replace("X", ".")
    return mib if not f["sin_bytes"] else f"{mib} ({f['sin_bytes']} objetos sin dato)"


def a_markdown(matriz: dict) -> str:
    L = ["### Productos", "",
         "| Familia | Inventario | Objetos | Con sha256 | Bytes registrados | github | r2 | zenodo | fuente oficial | Con menos de 2 copias | Sin ninguna copia | Reconstruible |",
         "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for f in matriz["familias"]:
        d = f["por_dominio"]
        rec = "sí" if f["reconstruible"] else "no"
        L.append(f"| `{f['id']}` · {f['nombre']} | {', '.join('`' + i + '`' for i in f['inventarios'])} | {f['objetos']} | {f['con_sha256']} | "
                 f"{_mib(f)} | {d['github']} | {d['r2']} | {d['zenodo']} | {d['fuente_oficial']} | "
                 f"{f['menos_de_2_copias']} | {f['copias']['0']} | {rec} |")
    L += ["", "### Escenarios", "", "| Escenario | Dominios perdidos | Objetos irrecuperables | Objetivo (irrecuperables) |", "|---|---|---:|---:|"]
    for e in matriz["escenarios"]:
        L.append(f"| {e['nombre']} | {', '.join(e['dominios_perdidos'])} | {e['irrecuperables']} | {e['objetivo']} |")
    L += ["", "### Orden de reconstrucción", ""]
    for n, nombre, texto in matriz["orden"]:
        L.append(f"{n}. **{nombre}.** {texto}")
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raiz", type=Path, default=RAIZ)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--json", action="store_true", help="matriz completa en JSON")
    g.add_argument("--markdown", action="store_true", help="tablas para documentacion/CONTINUIDAD_ARCHIVO.md")
    g.add_argument("--comprobar", action="store_true", help="sale con 1 si un producto no reconstruible tiene menos de 2 copias sin deuda declarada")
    a = ap.parse_args(argv)
    matriz = construir_matriz(a.raiz)
    if a.json:
        print(json.dumps(matriz, ensure_ascii=False, indent=1, sort_keys=True))
        return 0
    if a.markdown:
        sys.stdout.write(a_markdown(matriz))
        return 0
    errores = verificar(matriz)
    print("\n".join(errores) or "matriz de reconstrucción: OK")
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
