#!/usr/bin/env bash
# PROYECTO: Diputado de Distrito
# FICHERO: motor/herramientas/p80_cadenas.sh
# VERSIÓN: 1.0.0
# ANTERIOR: ninguna (fichero nuevo, T-697)
# FECHA: 2026-12-03
# ESTADO: candidato
# QUÉ HACE: instala las dependencias de las cadenas de P80 DENTRO de la imagen ddd-production (se ejecuta con p80_en_imagen.sh) y comprueba el
#   entorno. Es el paso «Dependencias de las cadenas» de P80 1.2.0 sin cambios, salvo `$RUNNER_TEMP` → `$TMPDIR` (el contenedor no es el runner).
set -euo pipefail
tmp="${TMPDIR:-/tmp}"
# T-181b: operacion/requirements-ensemble.lock sube pandas 3 / geopandas 1.1.4 / shapely 2.1.2 y rompe M04-M06 (también el canónico).
# gerrychain 1.0.0 las declara como dependencias, pero la cadena no las usa: se instala SIN dependencias y solo lo que
# el lock base no fija (networkx, rustworkx, scipy, tqdm, six, con las versiones del lock del laboratorio).
python -m pip freeze --all | sort > "$tmp/antes.txt"
grep -iE '^(gerrychain|networkx|rustworkx|scipy|tqdm|six)==' operacion/requirements-ensemble.lock > "$tmp/cadenas.txt"
python -m pip install --no-deps --requirement "$tmp/cadenas.txt"
# T-297: el candidato exacto (OR-Tools CP-SAT), versión exacta con hashes, sin dependencias (no cambia el entorno base).
python -m pip install --no-deps --require-hashes --requirement operacion/requirements-exacto.lock
python -m pip freeze --all | sort > "$tmp/despues.txt"
cambiados="$(comm -23 "$tmp/antes.txt" "$tmp/despues.txt")"
[[ -z "$cambiados" ]] || { echo "::error::cambian paquetes del entorno base: $cambiados"; exit 1; }
python - <<'PY'
import importlib.metadata as m, re
def pins(f):
    return dict(re.findall(r"(?im)^([A-Za-z0-9_.-]+)==(\S+)", open(f).read()))
for nombre, ver in pins("operacion/requirements.lock").items():
    assert m.version(nombre) == ver, (nombre, m.version(nombre), ver)
lab = pins("operacion/requirements-ensemble.lock")
for nombre in ("gerrychain", "networkx", "rustworkx", "scipy"):
    assert m.version(nombre) == lab[nombre], (nombre, m.version(nombre), lab[nombre])
import networkx, shapely
from gerrychain import Graph, MarkovChain, Partition, updaters
from gerrychain.proposals import recom
from gerrychain.tree import bipartition_tree
from gerrychain.tree.spanning_tree import _ordered_edge_ids
from ddd_motor2.naturalidad_competicion import cadena
from ortools.sat.python import cp_model  # noqa: F401  (T-297: candidato exacto)
print("cadenas OK: gerrychain", lab["gerrychain"], "; shapely", shapely.__version__, shapely.geos_version_string)
PY
