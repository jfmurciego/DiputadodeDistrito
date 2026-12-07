"""T-238: el informe de la 00 muestra `publicacion_visor_<run>.json` del lote y no falla si no existe."""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "motor/herramientas" / "generar_informe_ejecucion.py"


def _modulo():
    spec = importlib.util.spec_from_file_location("ddd_informe_t238", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _escribir(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc), encoding="utf-8")


CONTEXTO = {"territory_id": "sintetico", "workflow_run_id": "101", "production_job_result": "success"}


class InformePublicacionLoteTests(unittest.TestCase):
    def setUp(self):
        self.mod = _modulo()

    def test_con_ficheros_del_lote_el_informe_muestra_cada_run(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _escribir(root / "ddd-publication" / "publicacion_visor_202.json", {"status": "FAILURE", "deployment_outcome": "failure", "same_execution": False})
            _escribir(root / "ddd-publication" / "publicacion_visor_101.json", {"status": "SUCCESS", "deployment_outcome": "success", "same_execution": True, "new_map_count": 3})
            inv = self.mod.build_inventory(root, CONTEXTO)
            lote = inv["publicacion_y_visor"]["lote"]
            self.assertEqual([r["run"] for r in lote], ["101", "202"])
            self.assertEqual(lote[0]["estado"], "SUCCESS")
            self.assertEqual(lote[1]["estado"], "FAILURE")
            self.assertEqual(inv["progreso"]["ultimo_paso_de_negocio_con_evidencia"], "Publicación y visor")
            md = self.mod.render_markdown(inv)
            self.assertIn("### Publicación del lote", md)
            self.assertIn("| 101 | SUCCESS | success | sí | 3 |", md)
            self.assertIn("| 202 | FAILURE | failure | no | 0 |", md)

    def test_sin_ficheros_del_lote_el_informe_no_falla_ni_muestra_la_seccion(self):
        with tempfile.TemporaryDirectory() as td:
            inv = self.mod.build_inventory(Path(td), CONTEXTO)
            self.assertEqual(inv["publicacion_y_visor"]["lote"], [])
            self.assertNotIn("Publicación del lote", self.mod.render_markdown(inv))

    def test_el_fichero_unico_no_se_confunde_con_el_lote(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _escribir(root / "publicacion_visor.json", {"status": "SUCCESS"})
            self.assertEqual(self.mod.build_inventory(root, CONTEXTO)["publicacion_y_visor"]["lote"], [])


if __name__ == "__main__":
    unittest.main()
