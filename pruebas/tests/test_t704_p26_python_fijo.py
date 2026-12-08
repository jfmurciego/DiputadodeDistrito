"""T-704 PR A — el paso de competición y verificación (P26) de P20 no usa una versión flotante de Python.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-03 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
QUÉ PRUEBA: (PR A cubre `p00-cadena.yml`, job `conservar`, y `p20-distritos.yml`) `setup-python` de «P26 entorno del motor 2» en `p20-distritos.yml` lleva un parche exacto (`3.13.18`, el de
  P00 46998529785, job 143904624432) y no '3.13' (que toma el último parche y cambia las huellas a mitad de campaña).
  Control negativo: la misma comprobación sobre el YAML con '3.13' lo rechaza.
"""
import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
P20 = ROOT / ".github" / "workflows" / "p20-distritos.yml"
P00_CADENA = ROOT / ".github" / "workflows" / "p00-cadena.yml"
EXACTA = re.compile(r"^3\.\d+\.\d+$")
PARCHE_ESPERADO = "3.13.18"  # literal del log de P00 46998529785 (job 143904624432), no recalculado


def versiones_setup_python(texto: str) -> list:
    wf = yaml.safe_load(texto)
    return [
        (nombre, str(paso["with"]["python-version"]))
        for job in wf["jobs"].values()
        for paso in job.get("steps", [])
        if str(paso.get("uses", "")).startswith("actions/setup-python")
        for nombre in [paso.get("name", "")]
    ]


def flotantes(texto: str) -> list:
    return [(n, v) for n, v in versiones_setup_python(texto) if not EXACTA.match(v)]


class P26PythonFijo(unittest.TestCase):
    def test_p26_tiene_el_parche_exacto(self):
        v = [(n, x) for n, x in versiones_setup_python(P20.read_text(encoding="utf-8")) if n.startswith("P26 entorno")]
        self.assertTrue(v, "no se encontró el paso P26")  # la lista de pasos se comparte por ancla entre los jobs del motor
        self.assertEqual({x for _, x in v}, {PARCHE_ESPERADO})

    def test_ningun_setup_python_de_p20_es_flotante(self):
        self.assertEqual(flotantes(P20.read_text(encoding="utf-8")), [])

    def test_conservar_de_p00_cadena_tiene_el_parche_exacto(self):
        # job `conservar` (copia durable en R2): P00 46998529785, job 143908022633 (3.13.18)
        v = versiones_setup_python(P00_CADENA.read_text(encoding="utf-8"))
        self.assertEqual([x for _, x in v], [PARCHE_ESPERADO])

    def test_control_negativo_detecta_la_version_flotante(self):
        texto = P20.read_text(encoding="utf-8").replace(f"python-version: '{PARCHE_ESPERADO}'", "python-version: '3.13'")
        f = flotantes(texto)
        self.assertTrue(f)
        self.assertEqual({x for x in f}, {("P26 entorno del motor 2", "3.13")})


if __name__ == "__main__":
    unittest.main()
