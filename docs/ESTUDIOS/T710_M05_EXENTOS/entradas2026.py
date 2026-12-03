import sys, json
from pathlib import Path
sys.path.insert(0, "/home/user/DiputadodeDistrito")
import herramientas.bateria_motor as b
b.contrato = lambda t: b.ROOT / "territorios" / b.carpeta_de(b.ROOT, t) / "config" / f"{t}_2026.yaml"
b.nacionales(None, ediciones=(2025,))
nac = json.loads((b.NACIONAL / "NACIONALES.json").read_text())["ficheros"]
for t in sys.argv[1:]:
    r = b.entradas_uno(t, Path("/tmp/claude-0/b"), nac, "shapefile")
    print(t, r["estado"], r["tiempos"])
