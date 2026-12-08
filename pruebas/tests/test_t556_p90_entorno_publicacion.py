"""T-556 (P90 1.5.6, D-232 opción A): los jobs de P90 que leen las claves de R2 de la web declaran `environment: publicacion`.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.3.1 · FECHA: 2026-12-07 · ESTADO: candidato · ANTERIOR: archivo/legacy/tests/test_t556_p90_entorno_publicacion_v1.3.0_20261203.py
CAMBIOS 1.3.1 (T-750, D-293): rutas de la mudanza de la raíz (cambio mecánico y de pruebas; sin cambio de comportamiento).
CAMBIOS 1.3.0: T-706b (P90 1.7.5): se deshace también el sexto grupo de la batería (`pruebas/tests/_t706b.py`).
CAMBIOS 1.2.0: T-583 (P90 1.6.0): antes de deshacer T-556 se deshace la CI por niveles (`pruebas/tests/_t583.py`).

(1) Todo job de P90 que usa un SECRETO R2_SITIO_*/R2_WEB_* o lee R2_SITIO_*/R2_WEB_* desde main declara `environment: publicacion` (los
    secretos de un entorno solo llegan a los jobs que lo declaran, T-510): `publicar_web` y `limpiar_pruebas`. `pruebas_web` corre en las PR y
    el entorno protegido las rechaza: va SIN entorno y sus secretos son solo los de pruebas (R2_PRUEBAS_*, R2_ACCOUNT_ID), del repositorio. (2) Ningún otro cambio: deshecho T-556
    (`pruebas/tests/_t556.py`), P90 es IGUAL a la 1.5.5 congelada en `pruebas/tests/fixtures/t556_workflows/` (sha256 abajo). Cada comprobación lleva su control negativo.
"""
import hashlib
import re
import unittest
from pathlib import Path

import yaml

from tests import _t556, _t583, _t596, _t706b, _t713  # T-596 (PAUT 1.7.0)
from tests._uses_sin_version import cargar

ROOT = Path(__file__).resolve().parents[2]
P90 = ROOT / ".github" / "workflows" / "p90-automatico.yml"
ANTERIOR = ROOT / "pruebas/tests" / "fixtures" / "t556_workflows" / "p90-automatico_1.5.5.yml"  # copia de archivo/legacy/: la imagen de la CI no lo lleva
SHA_ANTERIOR = "f7646b5f81eaa6eeaa2538eb76de5ab6a85d8133c2afa1401e861aa82cc0c971"
CLAVES_WEB = re.compile(r"\bR2_(SITIO|WEB)_")


def jobs_con_claves_web(d):
    return sorted(j for j, job in d["jobs"].items() if CLAVES_WEB.search(yaml.safe_dump(job)))


def sin_entorno(d):
    return [j for j in jobs_con_claves_web(d) if j != _t556.SIN_ENTORNO and d["jobs"][j].get("environment") != _t556.ENTORNO]


def secretos(job):
    return set(re.findall(r"secrets\.([A-Z0-9_]+)", yaml.safe_dump(job)))


class EntornoPublicacion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = cargar(P90.read_text(encoding="utf-8"))

    def test_los_tres_jobs_con_claves_web_declaran_publicacion(self):
        self.assertEqual(jobs_con_claves_web(self.d), sorted((*_t556.JOBS, _t556.SIN_ENTORNO)))
        self.assertEqual(sin_entorno(self.d), [])

    def test_pruebas_web_sin_entorno_y_solo_claves_de_pruebas(self):
        job = self.d["jobs"][_t556.SIN_ENTORNO]
        self.assertNotIn("environment", job)
        self.assertEqual(secretos(job), _t556.SECRETOS_PRUEBAS)

    def test_control_negativo_pruebas_web(self):
        d = cargar(P90.read_text(encoding="utf-8"))
        d["jobs"]["pruebas_web"]["environment"] = "publicacion"
        self.assertIn("environment", d["jobs"]["pruebas_web"])
        paso = d["jobs"]["pruebas_web"]["steps"][-1]
        paso["env"]["AWS_ACCESS_KEY_ID"] = "${{ secrets.R2_SITIO_ACCESS_KEY_ID }}"
        self.assertNotEqual(secretos(d["jobs"]["pruebas_web"]), _t556.SECRETOS_PRUEBAS)

    def test_control_negativo_job_sin_entorno(self):
        for j in _t556.JOBS:
            with self.subTest(job=j):
                d = cargar(P90.read_text(encoding="utf-8"))
                d["jobs"][j].pop("environment")
                self.assertEqual(sin_entorno(d), [j])

    def test_ningun_otro_cambio(self):
        self.assertEqual(hashlib.sha256(ANTERIOR.read_bytes()).hexdigest(), SHA_ANTERIOR)
        antes = cargar(ANTERIOR.read_text(encoding="utf-8"))
        ahora = _t556.deshacer(_t596.deshacer(_t583.deshacer(_t713.deshacer(_t706b.deshacer(self.d)))))  # T-583 (1.6.0), posterior
        for d in (antes, ahora):
            d.pop("name", None)  # la cabecera de versión va en comentarios; se compara el workflow
        self.assertEqual(ahora, antes)

    def test_control_negativo_otro_cambio_o_entorno_distinto(self):
        d = cargar(P90.read_text(encoding="utf-8"))
        d["jobs"]["publicar_web"]["timeout-minutes"] = 99
        self.assertNotEqual(_t556.deshacer(_t596.deshacer(_t583.deshacer(_t713.deshacer(_t706b.deshacer(d))))), cargar(ANTERIOR.read_text(encoding="utf-8")))
        d = cargar(P90.read_text(encoding="utf-8"))
        d["jobs"]["limpiar_pruebas"]["environment"] = "registro"
        with self.assertRaises(AssertionError):
            _t556.deshacer(_t596.deshacer(_t583.deshacer(_t713.deshacer(_t706b.deshacer(d)))))


if __name__ == "__main__":
    unittest.main()
