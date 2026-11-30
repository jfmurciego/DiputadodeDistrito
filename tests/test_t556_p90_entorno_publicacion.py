"""T-556 (P90 1.5.5): los jobs de P90 que leen las claves y buckets de R2 de la web declaran `environment: publicacion`.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-11-29 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)

(1) Todo job de P90 cuyo YAML nombra R2_SITIO_* o R2_WEB_* declara `environment: publicacion` (los secretos de un entorno solo llegan a los
    jobs que lo declaran, T-510), y son exactamente `publicar_web`, `pruebas_web` y `limpiar_pruebas`. (2) Ningún otro cambio: deshecho T-556
    (`tests/_t556.py`), P90 es IGUAL a la 1.5.4 congelada en `tests/fixtures/t556_workflows/` (sha256 abajo). Cada comprobación lleva su control negativo.
"""
import hashlib
import re
import unittest
from pathlib import Path

import yaml

from tests import _t556
from tests._uses_sin_version import cargar

ROOT = Path(__file__).resolve().parents[1]
P90 = ROOT / ".github" / "workflows" / "p90-automatico.yml"
ANTERIOR = ROOT / "tests" / "fixtures" / "t556_workflows" / "p90-automatico_1.5.4.yml"  # copia de legacy/: la imagen de la CI no lo lleva
SHA_ANTERIOR = "88a597d4f76c72380f21ef706acb6f60a1acc009fa5e91cfb0284146e43d9212"
CLAVES_WEB = re.compile(r"\bR2_(SITIO|WEB)_")


def jobs_con_claves_web(d):
    return sorted(j for j, job in d["jobs"].items() if CLAVES_WEB.search(yaml.safe_dump(job)))


def sin_entorno(d):
    return [j for j in jobs_con_claves_web(d) if d["jobs"][j].get("environment") != _t556.ENTORNO]


class EntornoPublicacion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = cargar(P90.read_text(encoding="utf-8"))

    def test_los_tres_jobs_con_claves_web_declaran_publicacion(self):
        self.assertEqual(jobs_con_claves_web(self.d), sorted(_t556.JOBS))
        self.assertEqual(sin_entorno(self.d), [])

    def test_control_negativo_job_sin_entorno(self):
        for j in _t556.JOBS:
            with self.subTest(job=j):
                d = cargar(P90.read_text(encoding="utf-8"))
                d["jobs"][j].pop("environment")
                self.assertEqual(sin_entorno(d), [j])

    def test_ningun_otro_cambio(self):
        self.assertEqual(hashlib.sha256(ANTERIOR.read_bytes()).hexdigest(), SHA_ANTERIOR)
        antes = cargar(ANTERIOR.read_text(encoding="utf-8"))
        ahora = _t556.deshacer(self.d)
        for d in (antes, ahora):
            d.pop("name", None)  # la cabecera de versión va en comentarios; se compara el workflow
        self.assertEqual(ahora, antes)

    def test_control_negativo_otro_cambio_o_entorno_distinto(self):
        d = cargar(P90.read_text(encoding="utf-8"))
        d["jobs"]["publicar_web"]["timeout-minutes"] = 99
        self.assertNotEqual(_t556.deshacer(d), cargar(ANTERIOR.read_text(encoding="utf-8")))
        d = cargar(P90.read_text(encoding="utf-8"))
        d["jobs"]["pruebas_web"]["environment"] = "registro"
        with self.assertRaises(AssertionError):
            _t556.deshacer(d)


if __name__ == "__main__":
    unittest.main()
