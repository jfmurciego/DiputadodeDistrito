"""T-712 (P10 1.0.13, P00 1.4.1): deshace en memoria SOLO lo que añadió T-712.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-03 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
P10: el paso «Identificar adaptador de adquisición» (id `mode`) vuelve a mandar a /dev/null la salida de sus resolvers y a salir
sin el mensaje. P00: el semáforo vuelve sin `ALCANCE` ni `--alcance`. Idempotente; sirve a las equivalencias con copias congeladas.
"""
from __future__ import annotations

import re


def _paso(doc, id_):
    for job in doc["jobs"].values():
        for p in job.get("steps") or []:
            if p.get("id") == id_:
                return p
    return None


def deshacer(nombre, doc):
    if nombre != "p10-fuentes":
        return doc
    for job in doc["jobs"].values():
        for m in job.get("steps") or []:
            if m.get("id") != "mode" or "P12 sin adaptador" not in m["run"]:
                continue
            r = re.sub(r'(?m)^( *)echo "::error::P12 sin adaptador: [^\n]*?"; exit ', r"\1exit ", m["run"])
            r = re.sub(r'(?m)^ *echo "::error::P12 sin adaptador: [^\n]*\n *\{ echo "### Preparación electoral[^\n]*\n( *)exit ', r"\1exit ", r)
            r = re.sub(r"(--output \.ddd-(?:special-acquisition|infoelectoral-contract|minsait-contract)\.json)\n", r"\1 >/dev/null\n", r)
            m["run"] = r
    return doc


def deshacer_campana(d):
    s = _paso(d, "semaforo")
    if s is not None and "ALCANCE" in s.get("env", {}):
        del s["env"]["ALCANCE"]
        s["run"] = s["run"].replace(' --alcance "$ALCANCE"', "")
        s["run"] = re.sub(r"(?m)^ *jq -r '\"- Lanzables:[^\n]*\n", "", s["run"])
        s["run"] = re.sub(r"(?m)^ *jq -r 'if \(\.apartados_sin_datos_oficiales[^\n]*\n", "", s["run"])
    return d
