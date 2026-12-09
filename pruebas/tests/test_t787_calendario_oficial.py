"""T-787: la huella del calendario del MANIFEST oficial de aut12 se lee de motor/configuracion (D-295), no de <raíz>/configuracion.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-09 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
Causa: run 48423683789 (job 148731472348), FileNotFoundError en reagregacion_autonomicas_oficial.py al hashear <raíz>/configuracion/calendario_autonomicas.csv.
El esperado se calcula con hashlib sobre la ruta literal del fichero, no con el código bajo prueba. Sin red.
"""
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import reagregacion_autonomicas as ra  # noqa: E402
import reagregacion_autonomicas_oficial as ro  # noqa: E402


class HuellaDelCalendario(unittest.TestCase):
    def test_huella_del_calendario_del_repositorio(self):
        esperado = hashlib.sha256((ROOT / "motor/configuracion/calendario_autonomicas.csv").read_bytes()).hexdigest()
        self.assertEqual(ro.huella_calendario(), esperado)

    def test_control_negativo_ruta_antigua_sin_motor_no_existe(self):
        # la ruta que usaba la 1.0.1 (<raíz>/configuracion/…) no existe en el repositorio: era la causa del fallo
        self.assertFalse((ROOT / "configuracion/calendario_autonomicas.csv").exists())

    def test_control_negativo_raiz_sin_calendario_falla(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(FileNotFoundError):
                ro.huella_calendario(Path(td))


class RutaDeLaComposicion(unittest.TestCase):
    """P77 dejó `motor/datos/…` en 10 MANIFEST y p75 los apartó como VOTOS_DE_OTRO_MAPA: la ruta va relativa a motor/."""

    def test_ruta_relativa_a_motor(self):
        self.assertEqual(ra.ruta_composicion(ROOT / "motor/datos/composicion/runs/aut12_47557396352.csv"),
                         "datos/composicion/runs/aut12_47557396352.csv")

    def test_control_negativo_ruta_fuera_de_motor_falla(self):
        with self.assertRaises(ValueError):
            ra.ruta_composicion(ROOT / "otro/datos/composicion/runs/aut12_47557396352.csv")


if __name__ == "__main__":
    unittest.main()
