#!/usr/bin/env python3
"""T-710: monta M01-M03 de los territorios con la batería del motor, sin R2.

Uso (desde la raíz del repositorio): python archivo/docs/ESTUDIOS/T710_M05_EXENTOS/entradas.py --contrato 2026|2025
  --seccionado shapefile|ogc --salida DIR TERRITORIO...
- Provincias: --contrato 2026 --seccionado shapefile (par INE 2025 de inputs/partes; antes, inputs/partes/reconstruir_fuentes.sh).
- aut04/aut05: --contrato 2025 --seccionado ogc (seccionado 2023 del espejo OGC; sus piezas deben estar indexadas en
  orchestracion/espejo_ine_ogc_secciones.json, con el sha256 comprobado contra el MANIFIESTO del release).
"""
import argparse
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(RAIZ))
import herramientas.bateria_motor as b  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--contrato", choices=["2025", "2026"], required=True)
ap.add_argument("--seccionado", choices=["shapefile", "ogc"], required=True)
ap.add_argument("--salida", required=True)
ap.add_argument("territorios", nargs="+")
a = ap.parse_args()
b.contrato = lambda t: b.ROOT / "territorios" / b.carpeta_de(b.ROOT, t) / "config" / f"{t}_{a.contrato}.yaml"
if a.seccionado == "shapefile":
    b.nacionales(None, ediciones=(2025,))
manifiesto = b.NACIONAL / "NACIONALES.json"
nac = json.loads(manifiesto.read_text())["ficheros"] if manifiesto.is_file() else {}
for t in a.territorios:
    r = b.entradas_uno(t, Path(a.salida), nac, a.seccionado)
    print(t, r["estado"], r["tiempos"])
