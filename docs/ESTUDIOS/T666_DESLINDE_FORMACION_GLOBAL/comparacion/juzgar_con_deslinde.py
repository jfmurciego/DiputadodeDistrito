"""Juzga con las reglas de Deslinde la salida de formación y de optimización de cada provincia (estudio)."""
import sys, os, json
sys.path.insert(0, os.getcwd())
from ddd_core.config import load_params_yaml
from ddd_motor2.reglas import Criterio, Problema, Reglas
from herramientas.certificador_exacto import leer_secciones, leer_grafo, juzgar
for t in sys.argv[1:]:
    p = f'territorios/{t}/config/{t}_2026.yaml'; c = f'territorios/{t}/.cache/ddd/preparacion/{t}_2026/'
    cfg = load_params_yaml(p); reglas = Reglas.desde_contrato(cfg, Criterio())
    out = [t]
    for f in (f'{t}_2026_m04_semillas.geojson.zip', f'{t}_2026_m05_distritos_optimizados.geojson.zip'):
        if not os.path.exists(c + f): out.append('—'); continue
        try:
            us, um4 = leer_secciones(c + f, cfg, Criterio(), con_unidades=True, con_nucleos=False)
            import geopandas as gpd
            from ddd_core.m04_seed_engine_v7411 import load_geo
            g = load_geo(c + f); asig = dict(zip(g['CUSEC'].astype(str), g['district_id'].astype(str)))
            pr = Problema(tuple(us), tuple(leer_grafo(c + f'{t}_2026_m03_grafo.json', {u.id for u in us})))
            v = juzgar(pr, reglas, asig, {})
            out.append(v['estado'] + ' ' + ';'.join(v['violaciones'][:4]))
        except Exception as e:
            out.append('ERR ' + type(e).__name__ + ' ' + str(e)[:120])
    print(' | '.join(out), flush=True)
