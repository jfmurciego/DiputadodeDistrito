#!/usr/bin/env python3
"""Mide cuánto tarda el motor real (M01-M06) en territorios con fuentes locales y en rejillas sintéticas escaladas (M-A3-18, M-A3-10).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Medidor de tiempos y escala del motor
FECHA: 2026-12-18
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: la auditoría del 18-12 (a3) pidió una tabla de tiempos por territorio y un benchmark de escala útil del motor; el único benchmark
  existente (`benchmark_m05_escalabilidad_sintetico.py`) mide solo la reparación de M05 sobre una cadena sin territorio real.
QUÉ HACE: `reales` ejecuta, por territorio, M01-M03 (`bateria_motor.entradas_uno`) y M04-M06 con su validación (`bateria_motor.motor_uno`,
  M05 canónico) usando SOLO las copias nacionales de `motor/inputs/partes` (seccionado y tabla 65034 de 2025, con su sha256): los
  territorios cuyo contrato declara 2025. Deja `<out>/motor/<m05>/<t>/RESULTADO.json` (formato de la batería, lo lee `tiempos_motor.py`).
  `sinteticas` construye una rejilla de lado×lado secciones cuadradas (municipios de 2×2 secciones, o de 4×4 por encima de lado 62; población 1.000-1.800 por sección
  fijada por `--semilla`) con K distritos y la pasa por los seis módulos reales con los parámetros de un contrato real (suelo 85 %, techo 115 %,
  tolerancia 15 %, recocido de 20.000 iteraciones); escribe `<out>/sinteticas.json` para `tiempos_motor.py generar --sinteticas`.
NO HACE: lanzar workflows, publicar ni escribir en R2; tampoco medir en la CI. Escribe en `<out>` y, como la batería, en `motor/inputs/`
  y `motor/territorios/<t>/.cache` (se borran al terminar cada territorio): úsalo en una copia de trabajo, no en el repositorio vivo.
LÍMITES: los tiempos son de reloj de pared de procesos separados (incluyen ~2-3 s de arranque de Python y geopandas por módulo) y valen
  solo para el equipo en que se midieron; una máquina compartida los ensucia (se anota la carga media).

Uso (con la pila de OR-Tools; PYTHONPATH=motor lo fija el propio script):
  /tmp/venv311_exacto/bin/python motor/herramientas/medir_escala_motor.py reales --out /tmp/med --territorios nac01 nac22 nac42
  /tmp/venv311_exacto/bin/python motor/herramientas/medir_escala_motor.py sinteticas --out /tmp/med --lados 20 30 40 --secciones-por-distrito 80
  python motor/herramientas/tiempos_motor.py generar --resultados /tmp/med/motor/7.4.4 --entradas /tmp/med/entradas \\
      --sinteticas /tmp/med/sinteticas.json --equipo "..." --fecha AAAA-MM-DD --salida documentacion/tiempos_motor_referencia.json
"""
from __future__ import annotations

import argparse
import json
import os
import random
import resource
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULOS = ("preparar_base_territorial", "construir_adyacencias", "construir_grafo", "generar_semillas", "optimizar_distritos", "consolidar_distritos")
PASO = {1: "M01", 2: "M02", 3: "M03", 4: "M04", 5: "M05", 6: "M06"}
# Cómo reconoce `reales` el paso de cada orden que lanza la batería (por el nombre del script).
CLAVES_PASO = (("01_preparar_base_territorial", "M01"), ("02_construir_adyacencias", "M02"), ("03_construir_grafo", "M03"),
               ("preparar_unidades_internas", "unidades"), ("04_generar_semillas", "M04"), ("05_optimizar_distritos", "M05"),
               ("06_consolidar_distritos", "M06"), ("validar_ejecucion", "validacion"))


def _cpu_hijos() -> float:
    """Segundos de CPU (usuario + sistema) acumulados por los procesos hijo ya terminados."""
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime + r.ru_stime


def _entorno() -> dict:
    """Los subprocesos de la batería importan `herramientas.*`: necesitan PYTHONPATH=motor (M-A3-13)."""
    pp = [str(ROOT / "motor")] + [p for p in os.environ.get("PYTHONPATH", "").split(os.pathsep) if p]
    return dict(os.environ, PYTHONPATH=os.pathsep.join(pp), PYTHONHASHSEED="0", DDD_OPTIMIZATION_ALGORITHM="Canónico")


# --------------------------------------------------------------------------- territorios reales
def reales(args) -> int:
    os.environ.update(_entorno())
    sys.path[:0] = [str(ROOT / "motor/herramientas"), str(ROOT / "motor")]
    import bateria_motor as b  # noqa: PLC0415  (pesado: yaml, y el resto bajo demanda)
    cpu: dict[str, float] = {}
    orig = b._run  # noqa: SLF001

    def _run_con_cpu(cmd, log, env):  # igual que la de la batería, anotando la CPU del hijo por paso
        c0 = _cpu_hijos()
        rc, s = orig(cmd, log, env)
        for clave, paso in CLAVES_PASO:
            if any(clave in str(x) for x in cmd):
                cpu[paso] = round(_cpu_hijos() - c0, 1)
        return rc, s

    b._run = _run_con_cpu  # noqa: SLF001
    out = Path(args.out).resolve()
    b.nacionales(argparse.Namespace(), ediciones=(2025,))  # solo 2025: las otras ediciones están en R2 (M-A3-13)
    nac = json.loads((b.NACIONAL / "NACIONALES.json").read_text(encoding="utf-8"))["ficheros"]
    fallos = 0
    for t in args.territorios:
        t0 = time.time()
        cpu.clear()
        r = b.entradas_uno(t, out, nac, "shapefile", paquete=None)
        shutil.rmtree(out / "_trabajo" / t, ignore_errors=True)
        if r.get("estado") != "OK":
            print(f"{t}: entradas {r.get('estado')} {r.get('tiempos')}", flush=True)
            fallos += 1
            continue
        m = b.motor_uno(t, out, args.m05)
        m["cpu"] = dict(cpu)
        m["medida"] = {"carga_1min_al_acabar": round(os.getloadavg()[0], 2), "nucleos": os.cpu_count(), "nota": "cpu = usuario+sistema de los procesos hijo"}
        (out / "motor" / args.m05 / t / "RESULTADO.json").write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{t}: {m['estado']} validación={m.get('validacion')} K={m.get('K')} pared={m['tiempos']} cpu={m['cpu']} total={time.time() - t0:.0f}s "
              f"carga={m['medida']['carga_1min_al_acabar']}", flush=True)
        shutil.rmtree(b._cache(t), ignore_errors=True)  # noqa: SLF001
        fallos += m.get("validacion") != "PASS"
    return 1 if fallos else 0


# --------------------------------------------------------------------------- rejillas sintéticas
def construir_rejilla(raiz: Path, lado: int, k: int, semilla: int, pob_min: int = 1000, pob_max: int = 1800) -> Path:
    """Escribe el seccionado (zip de shapefile), la tabla de población y el contrato de una rejilla lado×lado. Devuelve el contrato."""
    import csv
    import zipfile

    import geopandas as gpd
    import yaml
    from shapely.geometry import box
    bloque = 2 if lado <= 62 else 4  # municipios de bloque×bloque secciones; el código de municipio solo admite 999 por provincia
    if lado % bloque or (lado // bloque) ** 2 > 999:
        raise ValueError(f"el lado debe ser múltiplo de {bloque} y dar como máximo 999 municipios (lado ≤ 126)")
    rng = random.Random(semilla)
    celda = 0.01  # grados: ~1 km
    ids, mun, geoms = [], [], []
    for f in range(lado):
        for c in range(lado):
            m = (f // bloque) * (lado // bloque) + (c // bloque)
            cumun = f"01{m + 1:03d}"
            ids.append(f"{cumun}01{(f % bloque) * bloque + (c % bloque) + 1:03d}")
            mun.append(cumun)
            geoms.append(box(c * celda, f * celda, (c + 1) * celda, (f + 1) * celda))
    n = len(ids)
    g = gpd.GeoDataFrame({"CUSEC": ids, "CPRO": ["01"] * n, "NPRO": ["Sintética"] * n, "CUMUN": mun, "NMUN": [f"M{m}" for m in mun], "CUDIS": ["01"] * n},
                         geometry=geoms, crs="EPSG:4326")
    src = raiz / "src"
    src.mkdir(parents=True)
    g.to_file(src / "secciones.shp")
    seccionado = raiz / "seccionado.zip"
    with zipfile.ZipFile(seccionado, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(src.glob("secciones.*")):
            z.write(p, p.name)
    poblacion = raiz / "poblacion.csv"
    with poblacion.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Secciones", "Total", "Periodo", "Sexo", "Edad"])
        for sid in ids:
            w.writerow([sid, rng.randint(pob_min, pob_max), 2025, "Total", "Todas las edades"])
    pre = "out"
    mod = {
        "modulo_01_preparar_base_territorial": {"province_codes": ["01"], "drop_missing_population": False, "out_geojson": f"{pre}/m01.geojson.zip", "out_report": f"{pre}/m01.json"},
        "modulo_02_construir_adyacencias": {"in_geojson": f"{pre}/m01.geojson.zip", "id_field": "CUSEC_KEY", "out_edges_jsonl": f"{pre}/m02.jsonl", "predicate": "contact",
                                            "working_crs": "EPSG:3035", "min_shared_border_m": 1.0, "max_precision_overlap_area_m2": 1.0, "buffer_m": 0.0, "simplify_m": 0.0,
                                            "max_candidates": 0, "log_every": 10000, "topology_bridges": []},
        "modulo_03_construir_grafo": {"in_geojson": f"{pre}/m01.geojson.zip", "in_edges_jsonl": f"{pre}/m02.jsonl", "id_field": "CUSEC_KEY", "pop_field": "POP_2025",
                                      "out_graph_json": f"{pre}/m03.json", "out_report": f"{pre}/m03_informe.json"},
        "modulo_04_generar_semillas": {"in_graph_json": f"{pre}/m03.json", "in_geojson": f"{pre}/m01.geojson.zip", "id_field": "CUSEC_KEY", "pop_field": "POP_2025",
                                       "province_field": "CPRO", "municipality_field": "CUMUN", "municipality_name_field": "NMUN", "district_apportionment": "hamilton",
                                       "k_districts": k, "municipality_atomicity_limit_ratio": 1.15, "preserve_province_residual_feasibility": True, "seed": 12345,
                                       "out_geojson": f"{pre}/m04.geojson.zip", "out_report": f"{pre}/m04.json"},
        "modulo_05_optimizar_distritos": {"in_graph_json": f"{pre}/m03.json", "in_geojson": f"{pre}/m04.geojson.zip", "id_field": "CUSEC_KEY", "pop_field": "POP_2025",
                                          "district_field": "district_id", "province_field": "CPRO", "municipality_field": "CUMUN", "greedy_moves_limit": 1000,
                                          "anneal_iters": 20000, "seed": 12345, "anneal_seed_offset": 0, "anneal_outside_penalty": 0.01, "anneal_maxdev_weight": 0.05,
                                          "anneal_churn_weight": 0.0016, "anneal_temp_start": 0.02, "anneal_temp_end": 0.0005, "swap_polish_max": 0,
                                          "out_geojson": f"{pre}/m05.geojson.zip", "out_report": f"{pre}/m05.json"},
        "modulo_06_consolidar_distritos": {"in_geojson": f"{pre}/m05.geojson.zip", "id_field": "CUSEC_KEY", "district_field": "district_id", "pop_field": "POP_2025",
                                           "province_field": "CPRO", "province_name_field": "NPRO", "municipality_field": "CUMUN", "municipality_name_field": "NMUN",
                                           "cudis_field": "CUDIS", "metric_crs": "EPSG:3035", "expected_districts": k, "strict_expected_k": True,
                                           "out_summary_csv": f"{pre}/m06_resumen.csv", "out_catalog_csv": f"{pre}/m06_catalogo.csv", "out_composition_csv": f"{pre}/m06_composicion.csv",
                                           "out_geojson": f"{pre}/m06_secciones.geojson.zip", "out_district_geojson": f"{pre}/m06_distritos.geojson.zip"},
    }
    cfg = {"meta": {"run_name": "escala", "year": 2025, "source_population_year": 2025, "source_section_year": 2025, "scope": "provincial"},
           "io": {"project_root": {"path": str(raiz)},
                  "input": {"seccionado": {"path": str(seccionado), "layer": "", "section_key_col": "CUSEC"},
                            "population_cip": {"paths": [str(poblacion)], "sep": ",", "section_key_col": "Secciones", "pop_col": "Total",
                                               "filters": {"year_col": "Periodo", "sexo_col": "Sexo", "edad_col": "Edad", "sexo_total_values": ["Total"],
                                                           "edad_total_values": ["Todas las edades"]}}}},
           "modulos": mod,
           "validation": {"expected_districts": k, "population_floor_ratio": 0.85, "population_cap_ratio": 1.15, "target_tolerance_ratio": 0.15,
                          "province_districts": {"01": k}, "province_field": "CPRO", "municipality_field": "CUMUN", "municipality_name_field": "NMUN",
                          "require_graph_contiguity": True, "require_one_graph_component_per_province": True, "require_connected_municipalities": True,
                          "require_single_province_per_district": True, "require_municipality_discipline": True, "max_mixed_districts_per_split_municipality": 1}}
    params = raiz / "params.yaml"
    params.write_text(yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return params


def medir_rejilla(trabajo: Path, lado: int, k: int, semilla: int, limite_s: float) -> dict:
    raiz = trabajo / f"rej-{lado}-k{k}"
    shutil.rmtree(raiz, ignore_errors=True)
    raiz.mkdir(parents=True)
    t0 = time.perf_counter()
    params = construir_rejilla(raiz, lado, k, semilla)
    res = {"id": f"rej-{lado}x{lado}-k{k}", "secciones": lado * lado, "K": k, "semilla": semilla, "estado": "OK", "tiempos": {}, "cpu": {}}
    env = dict(_entorno(), DDD_RUN_ID=f"escala-{lado}-{k}")
    for n, mod in enumerate(MODULOS, 1):
        t1, c1 = time.perf_counter(), _cpu_hijos()
        try:
            p = subprocess.run([sys.executable, str(ROOT / "motor/modulos" / f"{n:02d}_{mod}.py"), "--params", str(params)], cwd=ROOT, env=env, text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=limite_s)
            rc, cola = p.returncode, p.stdout.strip().splitlines()[-1:]
        except subprocess.TimeoutExpired:
            rc, cola = -9, [f"tiempo agotado ({limite_s:.0f} s)"]
        res["tiempos"][PASO[n]] = round(time.perf_counter() - t1, 1)
        res["cpu"][PASO[n]] = round(_cpu_hijos() - c1, 1)
        if rc != 0:
            res.update(estado=f"FALLO_{PASO[n]}", motivo=(cola or [""])[0][:200])
            break
    if res["estado"] == "OK":
        import csv
        with (raiz / "out/m06_resumen.csv").open(encoding="utf-8", newline="") as fh:
            filas = list(csv.DictReader(fh))
        ok = len(filas) == k and all(f["within_hard_bounds"].lower() == "true" for f in filas)
        res["estado"] = "OK" if ok else "INVALIDO"
        res["distritos_en_tolerancia"] = sum(f["within_target_tolerance"].lower() == "true" for f in filas)
    res["total_s"] = round(time.perf_counter() - t0, 1)
    res["carga"] = round(os.getloadavg()[0], 2)
    shutil.rmtree(raiz, ignore_errors=True)
    return res


def sinteticas(args) -> int:
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    destino = out / "sinteticas.json"
    filas: list[dict] = json.loads(destino.read_text(encoding="utf-8")) if destino.is_file() and args.anadir else []
    for lado in args.lados:
        for k in (args.k or [max(1, round(lado * lado / args.secciones_por_distrito))]):
            r = medir_rejilla(out / "_trabajo", lado, k, args.semilla, args.limite_s)
            print(json.dumps(r, ensure_ascii=False), flush=True)
            filas.append(r)
            destino.write_text(json.dumps(filas, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    shutil.rmtree(out / "_trabajo", ignore_errors=True)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("reales")
    r.add_argument("--out", required=True)
    r.add_argument("--territorios", nargs="+", required=True)
    r.add_argument("--m05", default="7.4.4")
    s = sub.add_parser("sinteticas")
    s.add_argument("--out", required=True)
    s.add_argument("--lados", nargs="+", type=int, required=True, help="lado (par) de la rejilla; secciones = lado²")
    s.add_argument("--k", nargs="+", type=int, help="K fijos (por defecto uno por lado, secciones/--secciones-por-distrito)")
    s.add_argument("--secciones-por-distrito", dest="secciones_por_distrito", type=float, default=80.0)
    s.add_argument("--semilla", type=int, default=12345)
    s.add_argument("--limite-s", dest="limite_s", type=float, default=900.0, help="tope por módulo")
    s.add_argument("--anadir", action="store_true", help="añade a sinteticas.json en vez de reescribirlo")
    a = ap.parse_args(argv)
    return reales(a) if a.cmd == "reales" else sinteticas(a)


if __name__ == "__main__":
    raise SystemExit(main())
