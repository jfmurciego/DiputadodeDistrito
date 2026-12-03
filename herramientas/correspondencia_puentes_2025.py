#!/usr/bin/env python3
"""Correspondencia reproducible de los puentes de M02 con el seccionado de la edición 2025 (T-703).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-03 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: la 00 47056274691 (nac25) cayó en P22 con CODIGO_SECCION_CAMBIADO: el contrato conservaba un puente con una
  sección anterior a la edición 2025. Los códigos nuevos no se eligen a mano: salen de esta correspondencia.
ANTERIOR: ninguna (fichero nuevo)
QUÉ HACE: para cada `topology_bridges` de los contratos `territorios/nac*/config/nac*_2025.yaml` (52 provincias):
  1. Inventario de la edición: las 52 piezas del espejo del INE (`orchestracion/espejo_ine_ogc_secciones.json`,
     release fuente-ine-ogc-secciones-2025); cada pieza se comprueba contra su sha256 antes de leerla.
  2. Un extremo cuyo código está en la edición «casa». Si no está, se busca en la tabla de equivalencia del INE
     (`configuracion/equivalencia_seccionado_ine_2026_a_2023.csv`, solape geométrico entre seccionados con sus sha256 en
     el JSON; peso de área mínimo 0,95 = `umbral_1a1` declarado en ese JSON): solo vale una correspondencia 1:1 o
     contenida con peso_area >= umbral, única, y cuyo destino exista en la edición y en el mismo municipio. Si no, el
     puente queda «sin correspondencia» y la provincia se aparta con su motivo; no se inventa un código.
  3. Si tras corregir los dos extremos coinciden, el puente deja de tener sentido (las dos partes ya son una sola
     sección): se retira. Con `--contacto` se comprueba con la geometría del espejo (EPSG:3035, frontera >= 1 m, como
     M02) que las secciones del municipio forman una sola componente.
  4. Clase según el inventario de T-667 (docs/ESTUDIOS/T667_INVENTARIO_PARCHES/INVENTARIO.md): hecho geográfico real o
     parche que absorberá T-666c.
LÍMITE: la tabla de equivalencia relaciona el seccionado 2023 con el de 2026; que la sección destino conserve su forma
  en 2025 no lo prueba esta herramienta, solo que existe en la edición 2025 y en el mismo municipio (y, con
  `--contacto`, que el municipio queda conexo). T-666c sustituirá esto por la reconciliación automática en M01.
Uso: python herramientas/correspondencia_puentes_2025.py --espejo-dir DIR [--contacto] [--salida DIR]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from ddd_core import territorio_ids  # noqa: E402

MANIFIESTO_ESPEJO = ROOT / "orchestracion/espejo_ine_ogc_secciones.json"
TABLA_CSV = ROOT / "configuracion/equivalencia_seccionado_ine_2026_a_2023.csv"
TABLA_JSON = ROOT / "configuracion/equivalencia_seccionado_ine_2026_a_2023.json"
SALIDA = ROOT / "docs/ESTUDIOS/T703_PUENTES_2025"
TIPOS_VALIDOS = ("1:1", "contenida")

# Clase de T-667 por tipo de arista: (id del inventario, clase T-667, naturaleza, motivo)
CLASE_POR_TIPO = {
    "maritime_group": ("P10", "b", "hecho geográfico", "agrupación de islas (insularidad), regla del propietario 31-10"),
    "island_administrative_bridge": ("P32", "b", "hecho geográfico", "isla que es municipio propio"),
    "cartographic_gap": ("P31", "c", "parche", "corrige un hueco del seccionado: defecto de datos que absorbe la normalización geométrica de T-666c"),
    "administrative_component": ("—", "—", "parche", "no inventariado en T-667: acredita una componente que solo existía por la edición anterior del seccionado"),
}
for _t in ("administrative_bridge", "administrative_enclave", "administrative_exclave", "municipal_discontinuity",
           "municipal_exclave", "same_municipality_exclave"):
    CLASE_POR_TIPO[_t] = ("P30", "b", "hecho geográfico", "municipio o territorio con trozos físicamente separados")


def sha256_fichero(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def cargar_edicion(espejo_dir: Path, manifiesto: Path = MANIFIESTO_ESPEJO) -> tuple[dict[str, str], list[dict]]:
    """{CUSEC: CUMUN} de la edición del espejo, con cada pieza verificada contra su sha256; y las piezas usadas."""
    man = json.loads(manifiesto.read_text(encoding="utf-8"))
    secciones: dict[str, str] = {}
    piezas = []
    for pieza in man["piezas"]:
        if pieza["cpro"] == "padron":
            continue
        ruta = espejo_dir / pieza["asset"]
        real = sha256_fichero(ruta)
        if real != pieza["sha256"]:
            raise ValueError(f"{pieza['asset']}: sha256 {real} distinto del manifiesto {pieza['sha256']}")
        data = json.loads(ruta.read_text(encoding="utf-8"))
        for ft in data["features"]:
            p = ft["properties"]
            if p.get("TIPO") == "SECCIONADO":
                secciones[str(p["CUSEC"])] = str(p["CUMUN"])
        piezas.append({"cpro": pieza["cpro"], "asset": pieza["asset"], "sha256": pieza["sha256"]})
    return secciones, piezas


def cargar_tabla(csv_path: Path = TABLA_CSV, json_path: Path = TABLA_JSON) -> tuple[dict[str, list[dict]], dict]:
    """{seccion_2023: [filas]} de la tabla del INE, comprobada contra el sha256 que declara su JSON."""
    meta = json.loads(json_path.read_text(encoding="utf-8"))
    real = sha256_fichero(csv_path)
    if real != meta["csv"]["sha256"]:
        raise ValueError(f"{csv_path.name}: sha256 {real} distinto del declarado {meta['csv']['sha256']}")
    tabla: dict[str, list[dict]] = {}
    with csv_path.open(encoding="utf-8", newline="") as fh:
        for fila in csv.DictReader(fh):
            tabla.setdefault(fila["seccion_2023"], []).append(
                {"seccion": fila["seccion_2026"], "tipo": fila["tipo"], "peso_area": float(fila["peso_area"] or 0)})
    return tabla, meta


def resolver_extremo(codigo: str, secciones: dict[str, str], tabla: dict[str, list[dict]], umbral: float) -> dict:
    """Estado de un extremo: casa / corregido (con el código nuevo) / sin_correspondencia (con el motivo)."""
    if codigo in secciones:
        return {"estado": "casa", "codigo": codigo}
    filas = tabla.get(codigo)
    if not filas:
        return {"estado": "sin_correspondencia", "codigo": codigo, "motivo": "sin fila en la tabla de equivalencia del INE"}
    validas = [f for f in filas if f["tipo"] in TIPOS_VALIDOS and f["peso_area"] >= umbral]
    if len(validas) != 1:
        return {"estado": "sin_correspondencia", "codigo": codigo,
                "motivo": f"{len(filas)} fila(s), {len(validas)} con tipo 1:1/contenida y peso_area >= {umbral}: no hay correspondencia única"}
    destino = validas[0]["seccion"]
    if destino not in secciones:
        return {"estado": "sin_correspondencia", "codigo": codigo, "motivo": f"el destino {destino} no existe en la edición 2025"}
    if secciones[destino] != codigo[:5]:
        return {"estado": "sin_correspondencia", "codigo": codigo, "motivo": f"el destino {destino} cae en otro municipio"}
    return {"estado": "corregido", "codigo": destino, "origen": codigo, "tipo": validas[0]["tipo"],
            "peso_area": validas[0]["peso_area"]}


def evaluar_puente(puente: dict, secciones: dict[str, str], tabla: dict[str, list[dict]], umbral: float) -> dict:
    u = resolver_extremo(str(puente["u"]), secciones, tabla, umbral)
    v = resolver_extremo(str(puente["v"]), secciones, tabla, umbral)
    if "sin_correspondencia" in (u["estado"], v["estado"]):
        estado, accion = "sin_correspondencia", "apartar la provincia"
        motivo = "; ".join(f"{x['codigo']}: {x['motivo']}" for x in (u, v) if x["estado"] == "sin_correspondencia")
    elif "corregido" in (u["estado"], v["estado"]):
        estado = "corregido"
        if u["codigo"] == v["codigo"]:
            accion, motivo = "retirar", f"los dos extremos son ya la sección {u['codigo']}"
        else:
            accion, motivo = "sustituir", ""
    else:
        estado, accion, motivo = "casa", "ninguna", ""
    return {"u": str(puente["u"]), "v": str(puente["v"]), "u_2025": u["codigo"], "v_2025": v["codigo"],
            "u_estado": u["estado"], "v_estado": v["estado"], "estado": estado, "accion": accion, "motivo": motivo,
            "tipo": puente.get("edge_type"), "admin_scope": puente.get("admin_scope"),
            **({"u_peso_area": u["peso_area"]} if "peso_area" in u else {}),
            **({"v_peso_area": v["peso_area"]} if "peso_area" in v else {})}


def clase_de(tipo: str | None) -> dict:
    ident, clase, naturaleza, motivo = CLASE_POR_TIPO.get(tipo or "", ("?", "?", "sin clasificar", "tipo no inventariado"))
    return {"t667": ident, "clase_t667": clase, "naturaleza": naturaleza, "motivo_clase": motivo}


def contratos_2025(root: Path) -> list[Path]:
    return [p for t in territorio_ids.ids_nuevos("NAC")
            if (p := root / "territorios" / territorio_ids.carpeta_de(root, t) / "config" / f"{t}_2025.yaml").exists()]


def evaluar_contrato(ruta: Path, secciones: dict[str, str], tabla: dict[str, list[dict]], umbral: float) -> list[dict]:
    cfg = yaml.safe_load(ruta.read_text(encoding="utf-8")) or {}
    puentes = ((cfg.get("modulos") or {}).get("modulo_02_construir_adyacencias") or {}).get("topology_bridges") or []
    return [{"territorio": ruta.name.split("_")[0], "nombre": (cfg.get("meta") or {}).get("territory"),
             **evaluar_puente(p, secciones, tabla, umbral), **clase_de(p.get("edge_type"))} for p in puentes]


def contacto_conexo(espejo_dir: Path, cumun: str) -> dict:
    """Con la geometría del espejo: ¿las secciones del municipio forman una componente (contacto >= 1 m, EPSG:3035)?"""
    from pyproj import Transformer
    from shapely.geometry import shape
    from shapely.ops import transform
    t = Transformer.from_crs(4326, 3035, always_xy=True).transform
    geos = {}
    for ruta in sorted(espejo_dir.glob(f"secciones_2025_{cumun[:2]}.geojson")):
        for ft in json.loads(ruta.read_text(encoding="utf-8"))["features"]:
            p = ft["properties"]
            if p.get("TIPO") == "SECCIONADO" and str(p["CUMUN"]) == cumun:
                geos[str(p["CUSEC"])] = transform(t, shape(ft["geometry"]))
    vecinos = {k: {j for j in geos if j != k and geos[k].intersection(geos[j]).length >= 1.0} for k in geos}
    visto, pila = set(), [next(iter(geos))] if geos else []
    while pila:
        k = pila.pop()
        if k not in visto:
            visto.add(k)
            pila.extend(vecinos[k] - visto)
    return {"secciones": sorted(geos), "conexo": visto == set(geos),
            "frontera_min_m": 1.0, "crs": "EPSG:3035"}


def informe_md(filas: list[dict], fuentes: dict, n_contratos: int) -> str:
    n = len(filas)
    cuenta = {e: sum(f["estado"] == e for f in filas) for e in ("casa", "corregido", "sin_correspondencia")}
    out = ["# T-703 · Puentes de los contratos nac*_2025 frente al seccionado 2025", "",
           f"{n_contratos} contratos; {len({f['territorio'] for f in filas})} declaran puentes ({n} en total): {cuenta['casa']} casan, "
           f"{cuenta['corregido']} corregidos, {cuenta['sin_correspondencia']} sin correspondencia.", "",
           "Fuentes (cada una con su sha256):", "",
           f"- Espejo INE OGC, edición {fuentes['espejo']['edicion']}, release `{fuentes['espejo']['release']}`; "
           f"manifiesto `orchestracion/espejo_ine_ogc_secciones.json` sha256 `{fuentes['espejo']['manifiesto_sha256']}` "
           f"({fuentes['espejo']['n_piezas']} piezas verificadas una a una, {fuentes['espejo']['n_secciones']} secciones).",
           f"- Tabla de equivalencia INE 2023→2026: `{fuentes['tabla']['csv']}` sha256 `{fuentes['tabla']['sha256']}`; "
           f"umbral de peso de área {fuentes['tabla']['umbral']} (declarado en su JSON).", "",
           "| territorio | puente (u – v) | tipo | estado | extremos 2025 | acción | clase T-667 | naturaleza |",
           "|---|---|---|---|---|---|---|---|"]
    for f in filas:
        ext = f"{f['u_2025']} – {f['v_2025']}" if f["estado"] != "sin_correspondencia" else f"sin correspondencia ({f['motivo']})"
        out.append(f"| {f['territorio']} {f['nombre'] or ''} | {f['u']} – {f['v']} | {f['tipo']} | {f['estado']} | {ext} | "
                   f"{f['accion']}{' (' + f['motivo'] + ')' if f['accion'] == 'retirar' else ''} | "
                   f"{f['t667']} · {f['clase_t667']} | {f['naturaleza']} |")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root-dir", type=Path, default=ROOT)
    ap.add_argument("--espejo-dir", type=Path, required=True, help="carpeta con las 52 piezas secciones_2025_NN.geojson")
    ap.add_argument("--contacto", action="store_true", help="comprobar con geometría que los puentes retirados no hacen falta")
    ap.add_argument("--salida", type=Path, default=SALIDA)
    a = ap.parse_args(argv)
    secciones, piezas = cargar_edicion(a.espejo_dir)
    tabla, meta = cargar_tabla()
    umbral = float(meta["umbral_1a1"])
    filas = []
    contratos = contratos_2025(a.root_dir)
    for c in contratos:
        filas += evaluar_contrato(c, secciones, tabla, umbral)
    if a.contacto:
        for f in filas:
            if f["accion"] == "retirar":
                f["contacto"] = contacto_conexo(a.espejo_dir, f["u_2025"][:5])
    man = json.loads(MANIFIESTO_ESPEJO.read_text(encoding="utf-8"))
    fuentes = {"espejo": {"edicion": man["edicion"], "release": man["release_tag"], "n_piezas": len(piezas),
                          "n_secciones": len(secciones), "manifiesto_sha256": sha256_fichero(MANIFIESTO_ESPEJO)},
               "tabla": {"csv": TABLA_CSV.relative_to(ROOT).as_posix(), "sha256": meta["csv"]["sha256"], "umbral": umbral}}
    resumen = {e: sum(f["estado"] == e for f in filas) for e in ("casa", "corregido", "sin_correspondencia")}
    a.salida.mkdir(parents=True, exist_ok=True)
    (a.salida / "TABLA.json").write_text(json.dumps(
        {"schema": "ddd.puentes-2025/1.0", "fuentes": fuentes, "resumen": {"contratos": len(contratos), "puentes": len(filas), **resumen}, "puentes": filas},
        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (a.salida / "TABLA.md").write_text(informe_md(filas, fuentes, len(contratos)), encoding="utf-8")
    print(json.dumps({"puentes": len(filas), **resumen}, ensure_ascii=False))
    return 0 if not resumen["sin_correspondencia"] else 1


if __name__ == "__main__":
    sys.exit(main())
