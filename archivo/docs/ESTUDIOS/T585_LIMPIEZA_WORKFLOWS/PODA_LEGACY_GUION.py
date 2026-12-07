"""T-585 PR 2 · guion de la poda de legacy/workflows/ (regla del diseño, §B5, D-235).

Uso (desde la raíz, con .git): python archivo/docs/ESTUDIOS/T585_LIMPIEZA_WORKFLOWS/PODA_LEGACY_GUION.py [--borrar]
Sin --borrar solo cuenta. Se conserva una copia si cumple UNA de estas condiciones:
  (a) la cita una línea «ANTERIOR:» o «ANTERIOR (x.y.z):» de la cabecera de un workflow vigente (.github/workflows);
  (b) la cita por nombre de fichero cualquier fichero versionado fuera de legacy/ y de .github/
      (tests, fixtures, herramientas, skills, reglas, docs/, .dockerignore...), con barrido por texto;
  (c) es la última versión de un workflow retirado (grupo «<nombre>_v<versión>…» de la raíz de legacy/workflows/)
      o la única copia de un workflow retirado sin versión en el nombre;
  (d) está en retirados_20261031/ (lo declara el .dockerignore).
Las carpetas de archivo por fecha (congelados_…, extremadura_…, etc.) solo se conservan por (a), (b) o (d).
"""
import collections, os, re, subprocess, sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
os.chdir(RAIZ)
PREFIJO = "legacy/workflows/"
tracked = [t for t in subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0") if t]
legacy = [t for t in tracked if t.startswith(PREFIJO)]
bases = collections.defaultdict(list)
for f in legacy:
    bases[os.path.basename(f)].append(f)
tok = re.compile(r"[A-Za-z0-9_.\-]+")

citados = set()  # (b)
for t in tracked:
    if t.startswith(PREFIJO):
        continue
    try:
        if os.path.getsize(t) > 3_000_000:
            continue
        b = open(t, "rb").read()
    except OSError:
        continue
    if b"\0" in b[:4000]:
        continue
    for w in set(tok.findall(b.decode("utf-8", "ignore"))):
        for f in bases.get(w.rstrip("."), ()):
            citados.add(f)

anterior = set()  # (a)
vigentes = set()
for w in os.listdir(".github/workflows"):
    vigentes.add(w.rsplit(".", 1)[0])
    texto = open(".github/workflows/" + w, encoding="utf-8").read()
    for m in re.finditer(r"^#\s*ANTERIOR\b[^:\n]*:\s*(.*)$", texto, re.M):
        for r in re.findall(r"legacy/workflows/[^\s,;`)'\"]+", m.group(1)):
            anterior.add(r.rstrip("."))

pat = re.compile(r"^(.+?)_v(\d+(?:\.\d+)*)(.*)\.(\w+)$")
grupos = collections.defaultdict(list)
sueltos = []
for f in legacy:
    if os.path.dirname(f) + "/" != PREFIJO:
        continue
    m = pat.match(os.path.basename(f))
    if m:
        grupos[m.group(1)].append((tuple(map(int, m.group(2).split("."))), m.group(3), f))
    else:
        sueltos.append(f)
ultimas = set()  # (c)
for nombre, v in grupos.items():
    if nombre not in vigentes:
        ultimas.add(sorted(v)[-1][2])
for f in sueltos:
    nombre = os.path.basename(f).split("_sin_version")[0].split("_pre_")[0].rsplit(".", 1)[0]
    if nombre not in vigentes and not any(g == nombre for g in grupos):
        ultimas.add(f)
dockerignore = {f for f in legacy if f.startswith(PREFIJO + "retirados_20261031/")}  # (d)

conservar = anterior | citados | ultimas | dockerignore
conservar &= set(legacy)
borrar = sorted(set(legacy) - conservar)
print(f"antes={len(legacy)} conservar={len(conservar)} borrar={len(borrar)} "
      f"(a={len(anterior)} b={len(citados)} c={len(ultimas)} d={len(dockerignore)})")
if "--borrar" in sys.argv:
    subprocess.check_call(["git", "rm", "-qf", "--"] + borrar)
