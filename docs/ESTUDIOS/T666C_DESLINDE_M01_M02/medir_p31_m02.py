#!/usr/bin/env python3
"""T-666c · P31 con la ruta conectada de M02 (`huecos_normalizados` de modulos/02 7.5.0) sobre las cachés M01/M02 de un
árbol ya montado. No es código del motor.
uso: medir_p31_m02.py <árbol> <tolerancia_m> <territorio>...
Por territorio: quita del grafo M02 las aristas `cartographic_gap` declaradas, llama a huecos_normalizados con la
tolerancia dada (en el CRS de trabajo del contrato) y compara las aristas nuevas con las declaradas. Una línea CSV:
territorio,edicion,aplica,declaradas,nuevas,iguales,detalle. `aplica` = continental sin particiones físicas (como M02)."""
import importlib.util
import json
import os
import sys
from pathlib import Path

arbol, tol = Path(sys.argv[1]).resolve(), float(sys.argv[2])
sys.path.insert(0, str(arbol))
spec = importlib.util.spec_from_file_location("m02", arbol / "modulos/02_construir_adyacencias.py")
m02 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m02)
from ddd_core.config import load_params_yaml, module_cfg  # noqa: E402

os.chdir(arbol)
print("territorio,edicion,aplica,declaradas,nuevas,iguales,detalle")
for t in sys.argv[3:]:
    y = 2026 if t.startswith("nac") else 2025
    cfg = load_params_yaml(f"territorios/{t}/config/{t}_{y}.yaml")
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
        print(f"{t},{y},sin_cache,,,,{exc}")
        continue
    idf = s2["id_field"]
    gdf[idf] = gdf[idf].astype(str)
    provf = str(s2.get("bridge_admin_level_1_field", val.get("province_field", s4.get("province_field", "CPRO"))))
    prov = {str(i): str(pv).zfill(2) for i, pv in zip(gdf[idf], gdf[provf])}
    decl = sorted((min(e["u"], e["v"]), max(e["u"], e["v"])) for e in aristas if e.get("edge_type") == "cartographic_gap")
    geom = [(e["u"], e["v"]) for e in aristas if e.get("edge_type") == "geometric"]
    puentes = [e for e in aristas if e.get("edge_type") not in ("geometric", "cartographic_gap")]
    nuevas = m02.huecos_normalizados(gdf, idf, prov, geom, puentes, str(s2.get("working_crs", "EPSG:25830")), tol)
    nv = sorted((e["u"], e["v"]) for e in nuevas)
    det = " ".join(f"{e['u']}-{e['v']}:{e['gap_m']:.0f}m" for e in nuevas)
    print(f"{t},{y},{'si' if continental and not islas else 'no'},{len(decl)},{len(nv)},{'si' if nv == decl else 'no'},{det}")
