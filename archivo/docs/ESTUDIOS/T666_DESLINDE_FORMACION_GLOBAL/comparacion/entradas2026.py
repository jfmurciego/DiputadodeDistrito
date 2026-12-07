# Estudio T-666 (no es código del motor): entradas 2025 con el contrato _2026 por la ruta de la batería.
"""Entradas 2025 (contrato _2026) para diagnóstico local: contrato de la batería sustituido por el _2026."""
import sys, os, json
from pathlib import Path
sys.path.insert(0, os.getcwd())
import herramientas.bateria_motor as b
b.contrato = lambda t: b.ROOT / "territorios" / b.carpeta_de(b.ROOT, t) / "config" / f"{t}_2026.yaml"
out = Path(sys.argv[1])
nac = json.loads((b.NACIONAL / "NACIONALES.json").read_text(encoding="utf-8"))["ficheros"]
for t in sys.argv[2:]:
    r = b.entradas_uno(t, out, nac)
    print(t, r.get("estado"), r.get("tiempos"), flush=True)
