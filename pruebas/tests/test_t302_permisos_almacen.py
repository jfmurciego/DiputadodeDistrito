"""
PROYECTO: Diputado de Distrito
PRUEBA: permisos de P80 (T-302, T-369)
VERSIÓN: 1.1.2
CAMBIOS: 1.1.2 (M-A3-06, auditoría 18-12): P80 1.7.0 añade el job `matriz_pilas` (solo lectura, `contents: read`, sin R2): entra en la lista de jobs; ningún job gana permisos de escritura (la comprobación sigue siendo la misma).
CAMBIOS: 1.1.1 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t302_permisos_almacen_v1.1.1_20261219.py
FECHA: 2026-12-19
CAMBIO: T-369: el job `archivar_almacen_m06` (único con contents: write) se retiró con bateria-motor.yml; P80 queda solo en lectura.
ANTERIOR (1.1.1): archivo/legacy/tests/test_t302_permisos_almacen_v1.1.0_20261207.py
ANTERIOR (1.1.0): 1.0.0 (T-302).
"""
import unittest
from pathlib import Path

import yaml

WF = Path(__file__).resolve().parents[2] / ".github/workflows/p80-verificacion-motor.yml"


class PermisosP80(unittest.TestCase):
    def test_ningun_job_escribe_y_no_esta_el_archivado_del_almacen(self):
        wf = yaml.safe_load(WF.read_text(encoding="utf-8"))
        self.assertEqual({"contents": "read"}, wf["permissions"])
        self.assertEqual(set(wf["jobs"]), {"bateria", "plan", "competicion", "aceptacion", "linea_base", "matriz_pilas", "comparar_p30"})  # T-697: + linea_base; M-A3-06: + matriz_pilas; T-748: + comparar_p30 (T-754: «huellas del motor» va en comparar_p30)
        for nombre, job in wf["jobs"].items():
            self.assertNotIn("write", (job.get("permissions") or {}).values(), nombre)


if __name__ == "__main__":
    unittest.main()
