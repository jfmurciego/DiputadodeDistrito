"""T-586: un manifiesto de la 00 sin `election_date` es de la elección por defecto (2023-07-23), nunca de la vigente.

VERSIÓN: 1.0.0 · FECHA: 2026-11-30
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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "herramientas"))
sys.path.insert(0, str(ROOT))
import legislatura_vigente as lv  # noqa: E402
from tests.test_t568_vigente_2026 import a_2026, raiz_temporal  # noqa: E402

HOY = date(2026, 11, 30)
MANIFIESTO_2023 = {"status": "SUCCESS", "electoral_status": "COMPLETE", "workflow_run_id": 43783149315,
                   "generated_at": "2026-11-28T10:00:00+00:00"}  # sin election_date


def escribir(root: Path, tid: str, manifiesto: dict) -> None:
    d = root / "territorios" / lv.carpeta_de(root, tid) / "evidencia" / "ejecuciones_completas"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{manifiesto['workflow_run_id']}.json").write_text(json.dumps(manifiesto), encoding="utf-8")


class HuescaConManifiestoSinFecha(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.TemporaryDirectory()
        cls.r = raiz_temporal(Path(cls.td.name))
        a_2026(cls.r)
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


if __name__ == "__main__":
    unittest.main()
