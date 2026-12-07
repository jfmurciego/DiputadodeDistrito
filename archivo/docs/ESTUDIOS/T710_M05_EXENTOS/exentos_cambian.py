#!/usr/bin/env python3
"""T-710: distritos (de particiones exentas de suelo y del resto) cuya población cambia entre la base y la rama.

Uso, tras medir.sh: python archivo/docs/ESTUDIOS/T710_M05_EXENTOS/exentos_cambian.py BASE CONTRATO TERRITORIO...
Escribe: territorio,particion,exenta,distrito,ratio_base,ratio_rama (ratio = población / media general).
"""
import sys
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(RAIZ))
from ddd_core.m04_seed_engine_v7411 import load_geo  # noqa: E402

base, contrato = Path(sys.argv[1]), sys.argv[2]
for t in sys.argv[3:]:
    cfg = yaml.safe_load((RAIZ / f"territorios/{t}/config/{t}_{contrato}.yaml").read_text(encoding="utf-8"))
    exentas = set((cfg.get("validation") or {}).get("population_floor_exempt_partitions") or [])
    rel = f"territorios/{t}/.cache/ddd/preparacion/{t}_{contrato}/{t}_{contrato}_m05_distritos_optimizados.geojson.zip"
    gb, gr = load_geo(base / rel), load_geo(RAIZ / rel)
    pop = [c for c in gr.columns if c.startswith("POP_")][0]
    media = gr[pop].sum() / gr["district_id"].nunique()
    pb, pr = gb.groupby("district_id")[pop].sum(), gr.groupby("district_id")[pop].sum()
    part = gr.groupby("district_id")["DDD_PARTITION"].first()
    for d in sorted(set(pb.index) | set(pr.index)):
        if pb.get(d, 0) != pr.get(d, 0):
            print(f"{t},{part[d]},{'si' if part[d] in exentas else 'no'},{d},{pb.get(d, 0) / media:.3f},{pr.get(d, 0) / media:.3f}")
