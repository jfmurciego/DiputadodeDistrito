"""
PROYECTO: Diputado de Distrito
PRUEBA: artefactos de diagnóstico de CI desacoplados de la cuota de almacenamiento
VERSIÓN: 1.0.1
CAMBIOS 1.0.1: T-591a-3b (D-245): las aserciones sobre la 00 antigua y la Legislatura (en retirada) apuntan a su sitio nuevo (p00-campana, p00-cadena, campana_registro, campana_estado).
FECHA: 2026-12-01
CAMBIO: T-271. Todo upload-artifact de los workflows de pruebas sube solo si el job falla, con
continue-on-error y retention-days <= 1, para que el veredicto dependa de los tests y no de la cuota
(«Artifact storage quota has been hit», main 439af6a). Los workflows de producción conservan sus
subidas en éxito.
ANTERIOR: legacy/tests/test_artefactos_ci_cuota_v1.0.0_20261114.py
"""
from pathlib import Path
import unittest

import yaml
from tests._t591a_3b import EN_RETIRADA, sin_retirada  # T-591a-3b

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github/workflows"

# Workflows de pruebas: sus artefactos son solo diagnóstico.
PRUEBAS = {"p90-automatico.yml"}

# Workflows de producción que necesitan sus artefactos (entre jobs, R2, publicación): no se tocan.
# T-598a: P40, P50, P70 y P80 ya no suben artefactos (R2 con sha256); `tests/test_t598a_sin_artefactos_r2.py` lo impide.
PRODUCCION = {
    "p00-campana.yml",  # T-591a-1: paso A del histórico (como el Gestor)
    "p20-distritos.yml",
    "p30-resultados-electorales.yml",
    "_reutilizable-puerta-validacion.yml",
    "gestor-campanas.yml",
    "p10-fuentes.yml",  # T-375: P10 Fuentes (P11 y P12 dentro)
    "p20-distritos.yml",
} | EN_RETIRADA  # T-591a-3b: en retirada; la 3c los borra


def _pasos_subida(path):
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    for nombre_job, job in (data.get("jobs") or {}).items():
        for paso in job.get("steps") or []:
            if str(paso.get("uses", "")).startswith("actions/upload-artifact@"):
                yield nombre_job, paso


class ArtefactosDiagnosticoCi(unittest.TestCase):
    def test_clasificacion_completa_de_workflows_con_subidas(self):
        con_subidas = {
            p.name for p in WORKFLOWS.glob("*.yml") if any(True for _ in _pasos_subida(p))
        }
        sin_clasificar = con_subidas - PRUEBAS - PRODUCCION
        self.assertEqual(set(), sin_clasificar, "clasifica el workflow nuevo como pruebas o producción")

    def test_subidas_de_pruebas_solo_en_fallo_y_tolerantes(self):
        total = 0
        for nombre in sorted(PRUEBAS):
            for job, paso in _pasos_subida(WORKFLOWS / nombre):
                total += 1
                etiqueta = f"{nombre}:{job}:{paso.get('name', paso['uses'])}"
                cond = str(paso.get("if", ""))
                self.assertIn("failure()", cond, etiqueta)
                self.assertNotIn("always()", cond, etiqueta)
                self.assertIs(paso.get("continue-on-error"), True, etiqueta)
                retencion = (paso.get("with") or {}).get("retention-days")
                self.assertIsNotNone(retencion, etiqueta)
                self.assertLessEqual(int(retencion), 1, etiqueta)
        self.assertEqual(5, total)

    def test_pruebas_no_comparten_artefactos_entre_jobs(self):
        for nombre in PRUEBAS:
            texto = (WORKFLOWS / nombre).read_text(encoding="utf-8")
            self.assertNotIn("actions/download-artifact@", texto, nombre)

    def test_produccion_conserva_subidas_en_exito(self):
        for nombre in sorted(PRODUCCION - EN_RETIRADA):  # T-591a-3b
            path = WORKFLOWS / nombre
            self.assertTrue(path.exists(), nombre)
            pasos = list(_pasos_subida(path))
            self.assertTrue(pasos, nombre)
            en_exito = [p for _, p in pasos if "failure()" not in str(p.get("if", ""))]
            self.assertTrue(en_exito, f"{nombre} perdió sus subidas en éxito")


if __name__ == "__main__":
    unittest.main()
