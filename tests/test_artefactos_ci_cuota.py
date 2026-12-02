"""
PROYECTO: Diputado de Distrito
PRUEBA: artefactos de diagnóstico de CI desacoplados de la cuota de almacenamiento
VERSIÓN: 1.0.2
CAMBIOS 1.0.2: T-598b: P20, P30 y la puerta salen de PRODUCCION (ya no suben artefactos).
ANTERIOR (1.0.1): legacy/tests/test_artefactos_ci_cuota_v1.0.1_20261202.py
CAMBIOS 1.0.1: T-591a-3c: la 00 y la Legislatura se borran; sus aserciones se retiran con gemelo o motivo (ver docs/registro).
FECHA: 2026-11-14
CAMBIO: T-271. Todo upload-artifact de los workflows de pruebas sube solo si el job falla, con
continue-on-error y retention-days <= 1, para que el veredicto dependa de los tests y no de la cuota
(«Artifact storage quota has been hit», main 439af6a). Los workflows de producción conservan sus
subidas en éxito.
ANTERIOR: legacy/tests/test_artefactos_ci_cuota_v1.0.0_20261201.py
"""
from pathlib import Path
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github/workflows"

# Workflows de pruebas: sus artefactos son solo diagnóstico. T-630: PAUT (p90-automatico.yml) ya no sube ninguno;
# `tests/test_t630_paut_sin_artefactos.py` lo impide. Si vuelve a haber uno, se añade aquí con su exención.
PRUEBAS = set()

# Workflows de producción que necesitan sus artefactos (entre jobs, R2, publicación): no se tocan.
# T-598a: P40, P50, P70 y P80 ya no suben artefactos (R2 con sha256); `tests/test_t598a_sin_artefactos_r2.py` lo impide.
# T-598b: P20, P30 y la puerta ya no suben artefactos (R2 con identidad); `tests/test_t598b_producto_r2.py` lo impide. En P10
# solo los suben el espejo y la hoja de contactos (fuera de la regeneración).
PRODUCCION = {
    "p00-campana.yml",  # T-591a-1: paso A del histórico (antes en el Gestor, retirado en T-591a-2)
    "p10-fuentes.yml",  # T-375: P10 Fuentes; T-598b: solo p13_espejo y p14_imagenes
}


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
        self.assertEqual(0, total)  # T-630: PAUT sin subidas; antes 5

    def test_pruebas_no_comparten_artefactos_entre_jobs(self):
        for nombre in PRUEBAS:
            texto = (WORKFLOWS / nombre).read_text(encoding="utf-8")
            self.assertNotIn("actions/download-artifact@", texto, nombre)

    def test_produccion_conserva_subidas_en_exito(self):
        for nombre in sorted(PRODUCCION):
            path = WORKFLOWS / nombre
            self.assertTrue(path.exists(), nombre)
            pasos = list(_pasos_subida(path))
            self.assertTrue(pasos, nombre)
            en_exito = [p for _, p in pasos if "failure()" not in str(p.get("if", ""))]
            self.assertTrue(en_exito, f"{nombre} perdió sus subidas en éxito")


if __name__ == "__main__":
    unittest.main()
