import sys, json
from pathlib import Path
sys.path.insert(0, "/home/user/DiputadodeDistrito")
import herramientas.bateria_motor as b
nac = json.loads((b.NACIONAL / "NACIONALES.json").read_text())["ficheros"]
for t in sys.argv[1:]:
    r = b.entradas_uno(t, Path("/tmp/claude-0/b"), nac, "ogc")
    print(t, r["estado"], r["tiempos"], r.get("fuentes"))
