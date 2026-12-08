# -*- coding: utf-8 -*-
"""T-758 (D-292): P40 no resuelve un territorio aut sin los votos reagregados DEL RUN que publica.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-08 · ESTADO: candidato
FUNCIÓN: `p40_resolver.territorios` (primer paso de P40, antes de R2 y del visor) usa la regla de `p75.votos_aut` (MANIFEST: run_m08 y sha256 de la
  composición). Casos: sin votos, votos de otro run, de otra composición, MANIFEST ilegible, resolución imposible, votos del run (resuelve),
  política «aviso» (T-682: no falla) y que la comprobación no escribe nada ni toca lo ya publicado.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import p40_resolver as pr  # noqa: E402
from tests.test_t427_p75_aut import RUN, montar, paquete  # noqa: E402


def _ready(run=RUN):
    return {"status": "READY", "requested_run_id": run, "publish_run_id": run, "m08_artifact": f"ddd-state-{run}-M08-x", "descartadas": []}


def _instantanea(r: Path) -> dict:
    return {str(p.relative_to(r)): p.read_bytes() for p in sorted(r.rglob("*")) if p.is_file()}


class VotosAut(unittest.TestCase):
    def resolver(self, politica="error", pedido="aut01", run=RUN, **kw):
        with tempfile.TemporaryDirectory() as t:
            r = montar(Path(t), paquete(), **kw)
            antes = _instantanea(r)
            with mock.patch.object(pr, "ultima_valida", lambda root, terr: _ready(run)):
                try:
                    out = pr.territorios(r, pedido, politica)
                finally:
                    self.assertEqual(_instantanea(r), antes)  # no escribe ni toca nada (lo ya publicado queda como estaba)
            return out

    def test_con_los_votos_del_run_resuelve(self):
        self.assertEqual(self.resolver()["production_run_ids"], RUN)

    def test_sin_votos_falla_cerrado(self):
        with self.assertRaisesRegex(ValueError, "P40_VOTOS_SIN_RUN: aut01"):
            self.resolver(votos=False)

    def test_votos_de_otro_run_falla_cerrado(self):
        with self.assertRaisesRegex(ValueError, "P40_VOTOS_OTRO_RUN: aut01"):
            self.resolver(run_manifiesto="1999")

    def test_votos_de_otra_composicion_falla_cerrado(self):
        with self.assertRaisesRegex(ValueError, "P40_VOTOS_OTRO_RUN: aut01"):
            self.resolver(comp_extra="0100101003,1,5\n")

    def test_run_publicado_distinto_del_de_los_votos(self):
        with self.assertRaisesRegex(ValueError, "P40_VOTOS_OTRO_RUN"):
            self.resolver(run="2999")

    def test_manifest_ilegible_falla_cerrado(self):
        with tempfile.TemporaryDirectory() as t:
            r = montar(Path(t), paquete())
            (r / "datos/resultados/doble_vuelta_autonomicas/aut01/202605/MANIFEST.json").write_text("{roto", encoding="utf-8")
            with mock.patch.object(pr, "ultima_valida", lambda root, terr: _ready()):
                with self.assertRaisesRegex(ValueError, "P40_VOTOS_ILEGIBLES"):
                    pr.territorios(r, "aut01")

    def test_resolucion_imposible_es_error(self):
        with tempfile.TemporaryDirectory() as t:
            r = montar(Path(t), paquete())
            with self.assertRaisesRegex(ValueError, "P40_SIN_00_VALIDA"):  # sin registro de 00 del territorio: no hay valor por defecto
                pr.territorios(r, "aut01")

    def test_politica_aviso_no_falla(self):
        self.assertEqual(self.resolver("aviso", votos=False)["production_run_ids"], RUN)
        self.assertEqual(pr.comprobar_votos_aut(Path("."), "nac01", "1", "error"), "")  # un nac no lleva votos aut

    def test_cli_por_defecto_es_error(self):
        import inspect
        self.assertEqual(inspect.signature(pr.territorios).parameters["politica_votos"].default, "error")

    def test_solo_el_sitio_no_resuelve_territorios_y_sigue_con_T682(self):
        """«Solo el sitio» (el mapa no cambia) no llama al resolutor: un aut desfasado sigue publicándose como apartada con aviso (T-682)."""
        y = (ROOT / ".github/workflows/p40-publicacion.yml").read_text(encoding="utf-8")
        self.assertEqual(y.count("python3 motor/herramientas/p40_resolver.py"), 1)
        i = y.index("python3 motor/herramientas/p40_resolver.py")
        self.assertIn('if [[ "$QUE" == "Territorios" ]]; then', y[max(0, i - 400):i])  # la única llamada vive dentro de la rama «Territorios»
        self.assertIn("P40_TERRITORIOS_CON_SOLO_SITIO", y)


if __name__ == "__main__":
    unittest.main()
