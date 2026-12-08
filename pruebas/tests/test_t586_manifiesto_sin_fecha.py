"""T-586: un manifiesto de la 00 sin `election_date` es de la elección por defecto (2023-07-23), nunca de la vigente.

VERSIÓN: 1.0.1 · FECHA: 2026-11-30
CAMBIOS: 1.0.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: ninguna (fichero nuevo)
Caso exacto: Huesca (nac22), clave ES-NAC-22-20261129, 00 antigua sin fecha (run 43783149315).
Valores literales: vigente 2026-11-29 (BOE-A-2026-20742) y 2023-07-23.
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
sys.path.insert(0, str(ROOT))
import legislatura_vigente as lv  # noqa: E402
from tests.test_t568_vigente_2026 import a_2026, raiz_temporal  # noqa: E402

HOY = date(2026, 11, 30)
MANIFIESTO_2023 = {"status": "SUCCESS", "electoral_status": "COMPLETE", "workflow_run_id": 43783149315,
                   "generated_at": "2026-11-28T10:00:00+00:00"}  # sin election_date


def escribir(root: Path, tid: str, manifiesto: dict) -> None:
    d = root / "motor/territorios" / lv.carpeta_de(ROOT, tid) / "evidencia" / "ejecuciones_completas"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{manifiesto['workflow_run_id']}.json").write_text(json.dumps(manifiesto), encoding="utf-8")


class HuescaConManifiestoSinFecha(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.TemporaryDirectory()
        cls.r = raiz_temporal(Path(cls.td.name))
        a_2026(cls.r)
        # Hermético: `raiz_temporal` enlaza `motor/territorios/` al repositorio real; se sustituye por un directorio propio.
        (cls.r / "motor/territorios").unlink()
        (cls.r / "motor/territorios").mkdir(parents=True)
        escribir(cls.r, "nac22", MANIFIESTO_2023)

    @classmethod
    def tearDownClass(cls):
        cls.td.cleanup()

    def test_plan_2026_no_da_completo_ni_publicar(self):
        p = lv.build_plan(lv.build_config(self.r), "nacional", ["nac22"], False, {}, root=self.r, today=HOY)
        fila = p["territorios"][0]
        self.assertEqual((fila["territory_id"], fila["clave"], fila["fecha"]), ("nac22", "ES-NAC-22-20261129", "2026-11-29"))
        self.assertNotIn(fila["estado"], ("COMPLETO_SIN_PUBLICAR", "COMPLETO_CADUCADO"))
        self.assertNotEqual(fila["accion"], "publicar")
        self.assertNotEqual(fila["run_id"], "43783149315")

    def test_estado_directo_por_eleccion(self):
        def estado(eleccion):
            return lv.territory_state(self.r, "nac22", {"products": []}, HOY, eleccion, eleccion_00=eleccion)["estado"]
        self.assertEqual(estado("2023-07-23"), "COMPLETO_SIN_PUBLICAR")
        self.assertNotIn(estado("2026-11-29"), ("COMPLETO_SIN_PUBLICAR", "COMPLETO_CADUCADO"))

    def test_el_repositorio_real_no_se_toca(self):
        real = ROOT / "motor/territorios" / "nac22" / "evidencia" / "ejecuciones_completas" / "43783149315.json"
        self.assertGreater(len(real.read_text(encoding="utf-8").splitlines()), 1)  # evidencia certificada, no el stub


class AutonomicaConManifiestoSinFecha(unittest.TestCase):
    """Fila con fecha propia (2026-05-17) y un manifiesto sin fecha: es de 2023-07-23, no cuenta."""

    def test_no_completo_con_otra_fecha_de_fila(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            escribir(root, "aut01", dict(MANIFIESTO_2023, workflow_run_id=7))
            def estado(fecha):
                return lv.territory_state(root, "aut01", {"products": []}, HOY, fecha, eleccion_00=fecha)["estado"]
            self.assertEqual(estado("2023-07-23"), "COMPLETO_SIN_PUBLICAR")
            self.assertNotIn(estado("2026-05-17"), ("COMPLETO_SIN_PUBLICAR", "COMPLETO_CADUCADO"))
            self.assertNotIn(estado("2023-05-28"), ("COMPLETO_SIN_PUBLICAR", "COMPLETO_CADUCADO"))


if __name__ == "__main__":
    unittest.main()
