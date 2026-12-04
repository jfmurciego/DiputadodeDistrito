"""T-697 (P80 1.3.0): se deshace solo el paso del motor a la imagen ddd-production, para comparar con las copias congeladas.

Los jobs `bateria`, `competicion` y `aceptacion` vuelven a los pasos de P80 1.2.0 (copia con sha256 en `tests/fixtures/t697/`; en CI no hay `legacy/`):
setup-python 3.13 + pip y el motor en el runner. Idempotente (sin efecto en un documento que ya los lleva). Lo usa `_t598a.deshacer_auto`;
`tests/test_t697_p80_imagen.py` lee el workflow real, sin deshacer nada.
"""
import copy
import hashlib
from pathlib import Path

import yaml

FIX = Path(__file__).resolve().parent / "fixtures" / "t697" / "p80-verificacion-motor_1.2.0.yml"
SHA = "ce11c20614c1ebe29577f89e36f0108b05e39e71fe7f042bed2e69463de9101a"
JOBS = ("bateria", "competicion", "aceptacion")


def antes():
    datos = FIX.read_bytes()
    assert hashlib.sha256(datos).hexdigest() == SHA, "la copia congelada de P80 1.2.0 cambió"
    return yaml.safe_load(datos.decode("utf-8"))


def deshacer(doc):
    if not isinstance(doc, dict) or doc.get("name") != "P80 Verificación del motor":
        return doc
    if not any("(T-697)" in str(s.get("name", "")) for j in JOBS for s in doc["jobs"][j]["steps"]):
        return doc
    nuevo, viejo = copy.deepcopy(doc), antes()
    nuevo["jobs"].pop("linea_base", None)  # job añadido en 1.3.0: las huellas de nac06 y nac36 frente a LINEA_BASE
    for j in JOBS:
        nuevo["jobs"][j]["steps"] = copy.deepcopy(viejo["jobs"][j]["steps"])
    return nuevo
