#!/usr/bin/env python3
"""T-666b · PR-3: mide la formación global con escalera D-268 sin un parche del inventario T-667 (regla nominal).
uso: medir_escalera.py <raíz con cachés M01-M03> <salida> <caso>...   (casos: ver CASOS)
Para cada caso escribe una copia temporal del contrato `_2026` en territorios/<t>/config/ (las rutas se resuelven
respecto al contrato), con `formation: global` (salidas M04 con sufijo propio, sin tocar las del run) y el parche
quitado; ejecuta M04 y deja una línea por caso en <salida>/escalera.txt (rc, segundos, resultado y peldaños)."""
import json
import subprocess
import sys
import time
from pathlib import Path

import yaml

CASOS = {  # caso: (territorio, parche, cambios en validation)
    "P23_fuengirola": ("nac29", "P23", {"quitar_exento": "29054"}),
    "P24_aguilas": ("nac30", "P24", {"quitar_exento": "30003"}),
    "P25_cornella": ("nac08", "P25", {"quitar_exento": "08073"}),
    "P26_san_fernando": ("nac11", "P26", {"quitar_exento": "11031"}),
    "P06_cadiz_techo": ("nac11", "P06", {"techo": 1.15}),
    "P27_cangas": ("nac36", "P27", {"quitar_exento": "36008"}),
    "P28_mogan": ("nac35", "P28", {"quitar_exento": "35012"}),
    "P07_baleares_techo": ("nac07", "P07", {"techo": 1.15}),
}

raiz, salida = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
salida.mkdir(parents=True, exist_ok=True)
for caso in sys.argv[3:]:
    t, parche, cambio = CASOS[caso]
    d = yaml.safe_load((raiz / f"territorios/{t}/config/{t}_2026.yaml").read_text(encoding="utf-8"))
    d.setdefault("meta", {})["run_name"] = f"{t}_2026"
    v = d["validation"]
    if "quitar_exento" in cambio:
        m = cambio["quitar_exento"]
        v["population_floor_exempt_municipalities"] = [x for x in v.get("population_floor_exempt_municipalities") or []
                                                       if str(x) != m]
        (v.get("population_floor_exempt_decisions") or {}).pop(m, None)
    if "techo" in cambio:
        v["population_cap_ratio"] = cambio["techo"]
        v["target_tolerance_ratio"] = round(cambio["techo"] - 1, 6)
    m4 = d["modulos"]["modulo_04_generar_semillas"]
    m4["formation"] = "global"
    for k in ("out_geojson", "out_report"):
        m4[k] = m4[k].replace("_m04_", f"_m04_{caso}_")
    contrato = raiz / f"territorios/{t}/config/{t}_2026_{caso}.yaml"
    contrato.write_text(yaml.safe_dump(d, sort_keys=False, allow_unicode=True), encoding="utf-8")
    t0 = time.time()
    rc = subprocess.run([sys.executable, "modulos/04_generar_semillas.py", "--params", str(contrato)], cwd=raiz,
                        capture_output=True, text=True, env={**__import__("os").environ, "PYTHONHASHSEED": "0"})
    seg = round(time.time() - t0)
    (salida / f"{caso}.log").write_text(rc.stdout + rc.stderr, encoding="utf-8")
    informe = Path(str(raiz / m4["out_report"]).replace("{run_name}", f"{t}_2026"))
    cert = informe.with_name(informe.name.replace("_m04_" + caso + "_informe.json",
                                                   "_m04_" + caso + "_certificado_infactibilidad.json"))
    res = "PLAN" if rc.returncode == 0 else "CERTIFICADO" if "FORMACION_GLOBAL_CERTIFICADO" in rc.stdout + rc.stderr \
        else "OTRO"
    peldanos = []
    if cert.exists():
        c = json.loads(cert.read_text(encoding="utf-8"))
        peldanos = [f"{u['peldaño']}:{u['nombre']}" for u in c.get("escalera") or c.get("escalera_usada") or []]
        clase = c.get("clase")
    else:
        clase = None
    ultima = [x for x in (rc.stdout + rc.stderr).splitlines() if "M04" in x or "Error" in x][-1:]
    with (salida / "escalera.txt").open("a", encoding="utf-8") as f:
        f.write(f"{caso}\t{t}\t{parche}\trc={rc.returncode}\t{seg}s\t{res}\tclase={clase}\tpeldaños={peldanos}\t"
                f"{(ultima[0] if ultima else '')[:400]}\n")
    contrato.unlink()
