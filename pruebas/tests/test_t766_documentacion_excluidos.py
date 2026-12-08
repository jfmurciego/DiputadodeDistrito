"""T-766: los grupos del job `documentacion` de P90 no cargan los módulos de EXCLUIDOS_DESCUBRIMIENTO."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import repartir_tests  # noqa: E402

EXCLUIDO = "test_preflight_caceres_n08"


def _aplanar(grupos):
    return {m for g in grupos for m in g}


class DocumentacionExcluidos(unittest.TestCase):
    def test_el_excluido_directo_no_entra(self):
        leen = [Path("pruebas/tests") / f"{EXCLUIDO}.py", Path("pruebas/tests/test_otro.py")]
        self.assertEqual(_aplanar(repartir_tests.grupos_documentacion(leen, {}, 2)), {"test_otro"})

    def test_el_excluido_que_cita_un_ayudante_no_entra(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / f"{EXCLUIDO}.py").write_text("import _ayuda\n", encoding="utf-8")
            (d / "test_cita.py").write_text("import _ayuda\n", encoding="utf-8")
            leen = [d / "_ayuda.py"]
            self.assertEqual(_aplanar(repartir_tests.grupos_documentacion(leen, {}, 2, tests=d)), {"test_cita"})

    def test_control_negativo_sin_la_exclusion_entra(self):
        leen = [Path(f"pruebas/tests/{EXCLUIDO}.py"), Path("pruebas/tests/test_otro.py")]
        with mock.patch.object(repartir_tests, "EXCLUIDOS_DESCUBRIMIENTO", {}):
            self.assertIn(EXCLUIDO, _aplanar(repartir_tests.grupos_documentacion(leen, {}, 2)))

    def test_la_capa_deshacer_restaura_el_snippet_y_falla_sin_el_nuevo(self):
        sys.path.insert(0, str(ROOT / "pruebas"))
        from tests import _t766
        paso = {"id": "f", "run": "a\n" + _t766.NUEVO + "b"}
        p = {"jobs": {"cambios": {"steps": [paso]}}}
        self.assertEqual(_t766.deshacer(p)["jobs"]["cambios"]["steps"][0]["run"], "a\n" + _t766.VIEJO + "b")
        with self.assertRaises(AssertionError):
            _t766.deshacer({"jobs": {"cambios": {"steps": [{"id": "f", "run": "a"}]}}})

    def test_el_workflow_usa_la_funcion(self):
        y = (ROOT / ".github/workflows/p90-automatico.yml").read_text(encoding="utf-8")
        self.assertIn("grupos_documentacion", y)


if __name__ == "__main__":
    unittest.main()
