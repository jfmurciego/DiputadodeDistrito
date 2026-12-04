#!/usr/bin/env python3
"""T-666b · P31: mide la normalización de huecos (deslinde.entradas.normalizar_huecos) sobre las cachés M01/M02 de un
árbol ya montado.
uso: medir_huecos_p31.py <raíz_código> <raíz_cachés> <tolerancia_m> <territorio>...
Para cada territorio quita del grafo M02 las aristas `cartographic_gap` declaradas, aplica normalizar_huecos con la
tolerancia dada (en el CRS métrico de M02) y compara las aristas nuevas con las declaradas. Imprime una línea CSV por territorio:
territorio,aplica,declaradas,nuevas,iguales,detalle. `aplica` = territorio continental sin particiones físicas."""
import importlib.util
import json
import os
import sys
import zipfile
from pathlib import Path

codigo, cache, tol = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), float(sys.argv[3])
sys.path.insert(0, str(codigo))
sys.path.insert(0, str(codigo / "paquetes/deslinde/src"))
from deslinde import entradas as E  # noqa: E402
spec = importlib.util.spec_from_file_location("m02", codigo / "modulos/02_construir_adyacencias.py")
m02 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m02)
from ddd_core.config import load_params_yaml, module_cfg  # noqa: E402

os.chdir(cache)
print("territorio,aplica,declaradas,nuevas,iguales,detalle")
for t in sys.argv[4:]:
    p = next(iter(sorted(Path(f"territorios/{t}/config").glob(f"{t}_202[56].yaml"), reverse=True)))
    cfg = load_params_yaml(str(p))
    s2 = module_cfg(cfg, "modulo_02_construir_adyacencias", "step2_export_edges")
    s4 = module_cfg(cfg, "modulo_04_generar_semillas", "step4_generate_seeds")
    val = cfg.get("validation") or {}
    contract = cfg.get("territory_contract") or {}
    continental = ((cfg.get("meta") or {}).get("contract_level") == "production_m01_m06"
                   and str(contract.get("topology_mode", "land")) == "land")
    islas = str(val.get("hard_partition_mode") or "") == "physical_components" or bool(s4.get("hard_partition_lookup"))
    try:
        gdf = m02.load_geojson_any(s2["in_geojson"])
        aristas = [json.loads(x) for x in Path(s2["out_edges_jsonl"]).read_text(encoding="utf-8").splitlines() if x]
    except FileNotFoundError as exc:
        print(f"{t},sin_cache,,,,{exc}")
        continue
    idf = s2["id_field"]
    gdf[idf] = gdf[idf].astype(str)
    provf = str(s2.get("bridge_admin_level_1_field", val.get("province_field", s4.get("province_field", "CPRO"))))
    munf = str(s2.get("bridge_admin_level_2_field", val.get("municipality_field", "CUMUN")))
    units = {str(i): {"province": str(pv).zfill(2), "municipality": str(m)}
             for i, pv, m in zip(gdf[idf], gdf[provf], gdf[munf])}
    decl = sorted((min(e["u"], e["v"]), max(e["u"], e["v"])) for e in aristas if e.get("edge_type") == "cartographic_gap")
    base = [(e["u"], e["v"]) for e in aristas if e.get("edge_type") != "cartographic_gap"]
    g = gdf.to_crs(str(s2.get("working_crs", "EPSG:25830")))
    nuevas = E.normalizar_huecos(dict(zip(g[idf], g.geometry)), {i: u["province"] for i, u in units.items()}, base, tol)
    nv = sorted((e["u"], e["v"]) for e in nuevas)
    det = " ".join(f"{e['u']}-{e['v']}:{e['gap_m']:.0f}m" for e in nuevas)
    print(f"{t},{'si' if continental and not islas else 'no'},{len(decl)},{len(nv)},{'si' if nv == decl else 'no'},{det}")
