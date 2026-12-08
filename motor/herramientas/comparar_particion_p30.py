#!/usr/bin/env python3
"""Compara, sin etiqueta de distrito, la partición de los candidatos del P30 de un run con la del mapa publicado.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.1
CAMBIOS: 1.0.1 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/herramientas/comparar_particion_p30_v1.0.0_20261207.py
NOMBRE DE VERSIÓN: Comparación de particiones P30 frente al publicado
FECHA: 2026-12-07
ESTADO: candidato
QUÉ HACE: lee el estado M06 ya extraído de un run (`producto_r2.py bajar` lo deja en un directorio) y localiza la
  competición del P30 (un JSON con `candidatos`, cada uno con `id`, y su carpeta `<id>/` con la composición
  `*composicion_distritos.csv`). Para cada candidato pedido (por defecto, los ponderados, el ganador y el vigente) compara
  su partición sección→distrito con la del mapa publicado del territorio (`ddd_motor2.vigente.vigente_publicado`, el CSV de
  motor/datos/composicion/runs con su sha256 del MANIFEST) SIN mirar el número de distrito: dos mapas coinciden si agrupan las
  mismas secciones. Si no coinciden, cuenta las secciones que cambian de distrito tras emparejar distritos por máximo
  solape (asignación óptima con scipy si está; si no, voraz, y lo dice), cuántos distritos cambian y la población de cada
  lado. Escribe una línea JSON por territorio y, con `--resumen`, una tabla Markdown (para `$GITHUB_STEP_SUMMARY`).
  Solo lectura: no escribe en R2, en el repositorio ni en main.
CAMBIOS: herramienta nueva (T-748).
MOTIVO: la P00 47557396352 (aut02, aut07, aut12) cambió huella_resultado y el mapa (gana «pulido», T-562). Antes de
  publicar hay que saber si el candidato ponderado es el mismo mapa que el publicado (solo cambia el pulido) o no; la
  composición de los candidatos solo está en el estado M06 de R2, que la sesión cloud no descarga.
ANTERIOR (1.0.0): ninguna (fichero nuevo)
Uso: python3 motor/herramientas/comparar_particion_p30.py --territorio aut02 --estado DIR [--publicado CSV]
  [--candidatos ponderado,ganador,vigente] [--json SALIDA.jsonl] [--resumen SALIDA.md]
  python3 motor/herramientas/comparar_particion_p30.py --territorio aut02 --producto RUN   (imprime «nombre sha256» del estado M06
  del run, de motor/territorios/<t>/evidencia/generaciones_m06/<run>.json; lo usa P80 «comparar con el publicado» antes de bajarlo)
Salida: 0 si todo se pudo comparar (coincida o no); 2 si falta la competición, un candidato o el publicado (fallo cerrado).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
from pathlib import Path
import sys as _sys_t754  # noqa: E402
from pathlib import Path as _Path_t754  # noqa: E402
if str(_Path_t754(__file__).resolve().parents[1]) not in _sys_t754.path:  # T-754: los paquetes viven en motor/
    _sys_t754.path.insert(0, str(_Path_t754(__file__).resolve().parents[1]))
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "motor") not in sys.path:
    sys.path.insert(0, str(ROOT / "motor"))

COLS_SECCION = ("seccion", "CUSEC_KEY", "CUSEC", "section_id")
COLS_DISTRITO = ("distrito", "district_id")
COLS_POBLACION = ("poblacion", "section_pop")
POR_DEFECTO = ("ponderado", "ganador", "vigente")


class ErrorComparacion(Exception):
    """Falta algo para comparar: la comparación no se da por buena (fallo cerrado)."""


def clave_seccion(valor) -> str:
    d = re.sub(r"\D", "", str(valor))
    if not d or len(d) > 10:
        raise ErrorComparacion(f"clave de sección no válida: {valor!r}")
    return d.zfill(10)


def leer_composicion(ruta: Path) -> tuple[dict[str, str], dict[str, int]]:
    """(sección → distrito, sección → población) de un CSV de composición (M06 o datos/composicion)."""
    texto = Path(ruta).read_bytes().decode("utf-8-sig")
    lector = csv.DictReader(io.StringIO(texto))
    campos = lector.fieldnames or []
    cs = next((c for c in COLS_SECCION if c in campos), None)
    cd = next((c for c in COLS_DISTRITO if c in campos), None)
    cp = next((c for c in COLS_POBLACION if c in campos), None)
    if cs is None or cd is None:
        raise ErrorComparacion(f"{ruta}: sin columna de sección ({COLS_SECCION}) o de distrito ({COLS_DISTRITO})")
    asig: dict[str, str] = {}
    pob: dict[str, int] = {}
    for fila in lector:
        s = clave_seccion(fila[cs])
        if s in asig:
            raise ErrorComparacion(f"{ruta}: sección repetida {s}")
        asig[s] = str(fila[cd]).strip()
        if cp is not None and str(fila[cp]).strip() != "":
            pob[s] = int(round(float(fila[cp])))
    if not asig:
        raise ErrorComparacion(f"{ruta}: composición vacía")
    return asig, pob


def _grupos(asig: dict[str, str]) -> dict[str, set[str]]:
    g: dict[str, set[str]] = {}
    for s, d in asig.items():
        g.setdefault(d, set()).add(s)
    return g


def _emparejar(ga: dict[str, set[str]], gb: dict[str, set[str]]) -> tuple[dict[str, str], str]:
    """Distrito de A → distrito de B con máximo solape total (óptimo con scipy; voraz si no está)."""
    da, db = sorted(ga), sorted(gb)
    try:
        import numpy as np  # noqa: PLC0415
        from scipy.optimize import linear_sum_assignment  # noqa: PLC0415
    except ImportError:
        pares = sorted(((len(ga[a] & gb[b]), a, b) for a in da for b in db if ga[a] & gb[b]), key=lambda x: (-x[0], x[1], x[2]))
        usados_a, usados_b, m = set(), set(), {}
        for _, a, b in pares:
            if a not in usados_a and b not in usados_b:
                m[a] = b
                usados_a.add(a)
                usados_b.add(b)
        return m, "voraz"
    mat = np.array([[len(ga[a] & gb[b]) for b in db] for a in da])
    filas, cols = linear_sum_assignment(-mat)
    return {da[i]: db[j] for i, j in zip(filas, cols)}, "optimo"


def comparar(a: dict[str, str], b: dict[str, str], pob: dict[str, int] | None = None) -> dict:
    """Compara dos asignaciones sección→distrito sin etiqueta. `pob` (sección → población) da la población movida."""
    if set(a) != set(b):
        solo_a, solo_b = sorted(set(a) - set(b)), sorted(set(b) - set(a))
        raise ErrorComparacion(f"no cubren las mismas secciones: {len(solo_a)} solo en el candidato (p. ej. {solo_a[:3]}), "
                               f"{len(solo_b)} solo en el publicado (p. ej. {solo_b[:3]})")
    ga, gb = _grupos(a), _grupos(b)
    iguales = {frozenset(v) for v in ga.values()} == {frozenset(v) for v in gb.values()}
    res = {"coincide": iguales, "secciones": len(a), "distritos": [len(ga), len(gb)]}
    if iguales:
        res.update(secciones_distintas=0, distritos_distintos=0, poblacion_movida=0, emparejamiento="-")
        return res
    m, metodo = _emparejar(ga, gb)
    movidas = sorted(s for d, ss in ga.items() for s in ss if s not in gb.get(m.get(d, ""), set()))
    res.update(secciones_distintas=len(movidas),
               distritos_distintos=sum(1 for d, ss in ga.items() if ss != gb.get(m.get(d, ""), set())),
               poblacion_movida=sum((pob or {}).get(s, 0) for s in movidas) if pob else None,
               emparejamiento=metodo, ejemplo_secciones=movidas[:5])
    return res


def _sha(ruta: Path) -> str:
    return hashlib.sha256(Path(ruta).read_bytes()).hexdigest()


def localizar_competicion(estado: Path) -> tuple[Path, dict]:
    """El JSON de la competición del P30 dentro del estado extraído (uno solo; si hay varios o ninguno, error)."""
    hallados = []
    for p in sorted(Path(estado).rglob("*.json")):
        if "p30_motor2" not in p.parts:
            continue
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError):
            continue
        if isinstance(d, dict) and isinstance(d.get("candidatos"), list) and d["candidatos"] \
                and all(isinstance(c, dict) and "id" in c for c in d["candidatos"]):
            hallados.append((p, d))
    if len(hallados) != 1:
        raise ErrorComparacion(f"se esperaba una competición P30 (JSON con «candidatos») bajo {estado}/…/p30_motor2; "
                               f"hay {len(hallados)}: {[str(p) for p, _ in hallados]}")
    return hallados[0]


def composicion_candidato(json_comp: Path, cand: dict) -> Path:
    """La composición de un candidato: el único `*composicion_distritos.csv` de su carpeta `<id>/` bajo `p30_motor2/`."""
    raiz = next(p for p in (json_comp.parent, *json_comp.parents) if p.name == "p30_motor2")
    csvs = sorted(f for d in raiz.rglob(cand["id"]) if d.is_dir() for f in d.glob("*composicion_distritos.csv"))
    if len(csvs) != 1:
        raise ErrorComparacion(f"candidato {cand['id']}: {len(csvs)} composiciones bajo {raiz} (se espera una)")
    return csvs[0]


def elegir(competicion: dict, pedidos: list[str]) -> list[dict]:
    """Candidatos pedidos: «ganador», «vigente», un prefijo de generador (p. ej. «ponderado») o un id exacto."""
    cands = competicion["candidatos"]
    out: list[dict] = []
    for q in pedidos:
        if q == "ganador":
            sel = [c for c in cands if c["id"] == competicion.get("ganador")]
        else:
            sel = [c for c in cands if c["id"] == q or str(c.get("generador", "")) == q or c["id"].startswith(q + "-")]
        if not sel:
            raise ErrorComparacion(f"ningún candidato «{q}» en la competición ({[c['id'] for c in cands]})")
        out += [c for c in sel if c not in out]
    return out


def comparar_territorio(territorio: str, estado: Path, publicado: Path | None = None,
                        pedidos: list[str] = list(POR_DEFECTO)) -> dict:
    if publicado is None:
        from ddd_motor2.vigente import vigente_publicado  # noqa: PLC0415
        v = vigente_publicado(territorio, raiz_motor(ROOT))
        if v.ruta is None:
            raise ErrorComparacion(f"{territorio}: {v.motivo}")
        publicado, run_pub = v.ruta, v.run
    else:
        run_pub = None
    pub, pob_pub = leer_composicion(publicado)
    json_comp, comp = localizar_competicion(estado)
    filas = []
    for c in elegir(comp, pedidos):
        ruta = composicion_candidato(json_comp, c)
        if c.get("composicion_sha256") and _sha(ruta) != c["composicion_sha256"]:
            raise ErrorComparacion(f"{c['id']}: sha256 de {ruta} distinto del de la competición")
        asig, pob = leer_composicion(ruta)
        r = comparar(asig, pub, pob or pob_pub)
        filas.append({"candidato": c["id"], "generador": c.get("generador"), "estado": c.get("estado"),
                      "ganador": c["id"] == comp.get("ganador"), "desvio_max": c.get("desvio_max"),
                      "fuera_tolerancia": c.get("fuera_tolerancia"), **r,
                      "poblacion": [sum((pob or pob_pub).values()), sum(pob_pub.values())] if (pob or pob_pub) else None})
    return {"territorio": territorio, "publicado": {"ruta": str(Path(publicado).resolve().relative_to(raiz_motor(ROOT)))
                                                    if Path(publicado).resolve().is_relative_to(raiz_motor(ROOT)) else str(publicado),
                                                    "run": run_pub, "sha256": _sha(publicado)},
            "competicion": {"ganador": comp.get("ganador"), "huella_resultado": comp.get("huella_resultado")},
            "candidatos": filas}


def tabla(resultados: list[dict]) -> str:
    lin = ["| Territorio | Candidato | ¿Coincide con el publicado? | Secciones distintas | Distritos distintos | Desvío máx. |",
           "|---|---|---|---|---|---|"]
    for r in resultados:
        if "error" in r:
            lin.append(f"| {r['territorio']} | — | ERROR: {r['error']} | — | — | — |")
            continue
        for f in r["candidatos"]:
            dv = "—" if f.get("desvio_max") is None else f"{100 * float(f['desvio_max']):.2f} %"
            nombre = f["candidato"] + (" (ganador)" if f["ganador"] else "")
            lin.append(f"| {r['territorio']} | {nombre} | {'sí' if f['coincide'] else 'NO'} | {f['secciones_distintas']} "
                       f"de {f['secciones']} | {f['distritos_distintos']} | {dv} |")
    return "\n".join(lin) + "\n"


def producto_m06(territorio: str, run: str, root: Path = ROOT) -> tuple[str, str]:
    """(nombre, sha256) del estado M06 del run, de su evidencia versionada (`motor/territorios/<t>/evidencia/generaciones_m06/<run>.json`)."""
    if not re.fullmatch(r"(aut|nac)\d{2}", territorio) or not re.fullmatch(r"\d+", str(run)):
        raise ErrorComparacion(f"territorio o run no válidos: {territorio!r} {run!r}")
    ev = raiz_motor(Path(root)) / "territorios" / territorio / "evidencia" / "generaciones_m06" / f"{run}.json"
    if not ev.is_file():
        raise ErrorComparacion(f"sin evidencia de la generación M06: {ev.relative_to(root)}")
    m06 = (json.loads(ev.read_text(encoding="utf-8")).get("artifacts") or {}).get("m06") or {}
    nombre, sha = str(m06.get("artifact_name") or ""), str(m06.get("artifact_sha256") or "")
    if not nombre.startswith(f"ddd-state-{run}-M06") or not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise ErrorComparacion(f"{ev.relative_to(root)}: artifacts.m06 sin nombre o sha256 válidos")
    return nombre, sha


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--territorio", required=True)
    ap.add_argument("--producto", metavar="RUN", help="solo imprime «nombre sha256» del estado M06 de ese run y sale")
    ap.add_argument("--estado", type=Path, help="estado M06 del run ya extraído (producto_r2.py bajar)")
    ap.add_argument("--publicado", type=Path, help="CSV del publicado; por defecto, el vigente del visor (motor/datos/composicion/runs)")
    ap.add_argument("--candidatos", default=",".join(POR_DEFECTO))
    ap.add_argument("--json", type=Path, help="añade la línea JSON del territorio a este fichero")
    ap.add_argument("--resumen", type=Path, help="añade la tabla Markdown a este fichero")
    ns = ap.parse_args(argv)
    if ns.producto:
        try:
            print(" ".join(producto_m06(ns.territorio, ns.producto)))
        except ErrorComparacion as exc:
            print(f"::error::COMPARACION_P30_SIN_PRODUCTO {ns.territorio}: {exc}", file=sys.stderr)
            return 2
        return 0
    if ns.estado is None:
        ap.error("--estado es obligatorio salvo con --producto")
    rc = 0
    try:
        r = comparar_territorio(ns.territorio, ns.estado, ns.publicado, [x.strip() for x in ns.candidatos.split(",") if x.strip()])
    except ErrorComparacion as exc:
        print(f"::error::COMPARACION_P30_INCOMPLETA {ns.territorio}: {exc}", file=sys.stderr)
        r, rc = {"territorio": ns.territorio, "error": str(exc)}, 2
    linea = json.dumps(r, ensure_ascii=False, sort_keys=True)
    print(f"COMPARACION_P30 {linea}")
    if ns.json:
        with open(ns.json, "a", encoding="utf-8") as fh:
            fh.write(linea + "\n")
    if ns.resumen:
        with open(ns.resumen, "a", encoding="utf-8") as fh:
            fh.write(tabla([r]))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
