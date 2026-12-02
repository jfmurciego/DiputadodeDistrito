"""T-598b (P10 1.1.0, P20 1.1.0, P30 1.1.0, cadena de P00 1.6.0, puerta 1.6.0, P40 1.12.0): deshace los pasos de R2 para
comparar con las copias congeladas.

Cada paso que toca T-598b (lleva `producto_r2.py` o lee una salida `identidad`) vuelve a ser el paso de la versión anterior en la
misma posición del job (la copia de `legacy/workflows/` de la raíz, que está en la imagen de CI): T-598b sustituye pasos uno a
uno, sin añadir ni quitar ninguno. Las salidas de job que leen `outputs.identidad` vuelven a `outputs.artifact-digest`. Idempotente y
sin efecto en un documento sin pasos de T-598b. `tests/test_t598b_producto_r2.py` lee los workflows reales, sin deshacer nada.
"""
import copy
import json
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
ANTERIOR = {
    "p00-cadena": "p00-cadena_v1.5.0_20261202.yml",
    "p10-fuentes": "p10-fuentes_v1.0.10_20261202.yml",
    "p20-distritos": "p20-distritos_v1.0.7_20261202.yml",
    "p30-resultados-electorales": "p30-resultados-electorales_v1.0.7_20261202.yml",
    "p40-publicacion": "p40-publicacion_v1.11.0_20261202.yml",
    "_reutilizable-puerta-validacion": "_reutilizable-puerta-validacion_v1.5.0_20261202.yml",
}


def _clave(nombre: str) -> str | None:
    n = (nombre or "").removesuffix(".yml")
    if n == "vista":  # vista de P10 (tests/test_t375_p10_equivalencia.py)
        return "p10-fuentes"
    return next((k for k in ANTERIOR if n == k or n.startswith(k)), None)


@lru_cache(maxsize=None)
def _anterior(clave: str) -> dict:
    return yaml.safe_load((ROOT / "legacy" / "workflows" / ANTERIOR[clave]).read_text(encoding="utf-8"))


def tocado(x) -> bool:
    s = json.dumps(x, ensure_ascii=False)
    return "producto_r2.py" in s or "outputs.identidad" in s or "--estado-dir" in s


def _job_anterior(viejo: dict, jn: str, job: dict) -> dict | None:
    if jn in viejo["jobs"]:
        return viejo["jobs"][jn]
    nombres = [s.get("name") or s.get("id") for s in job.get("steps") or []]
    return next((j for j in viejo["jobs"].values() if [s.get("name") or s.get("id") for s in j.get("steps") or []] == nombres), None)


@lru_cache(maxsize=None)
def _vistas_anteriores(tipo: str) -> dict:
    """La vista de P10 (tests/generar_vistas_p10.py) hecha con la P10 anterior: sus jobs ya llevan los nombres y `needs` de la vista."""
    import sys
    sys.path.insert(0, str(ROOT / "tests"))
    import generar_vistas_p10 as vistas
    return yaml.safe_load(vistas.vista(tipo, (ROOT / "legacy" / "workflows" / ANTERIOR["p10-fuentes"]).read_text(encoding="utf-8")))


def deshacer(nombre, doc):
    clave = _clave(nombre)
    if clave is None or not tocado(doc):
        return doc
    d = copy.deepcopy(doc)
    viejo = _anterior(clave)
    if nombre == "vista":
        tipo = "p12" if "electorales" in (d.get("jobs") or {}) else "p11"
        viejo = _vistas_anteriores(tipo)
    for jn, job in (d.get("jobs") or {}).items():
        if not tocado(job):
            continue
        antes = _job_anterior(viejo, jn, job)
        if antes is None:
            continue
        pasos, pasos_antes = job.get("steps") or [], antes.get("steps") or []
        if len(pasos) == len(pasos_antes):
            job["steps"] = [copy.deepcopy(pa) if tocado(p) else p for p, pa in zip(pasos, pasos_antes)]
        for k, v in list((job.get("outputs") or {}).items()):
            if tocado(v):
                job["outputs"][k] = copy.deepcopy(antes["outputs"][k])
    return d
