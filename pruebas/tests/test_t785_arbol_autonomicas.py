"""T-785: aut03, aut08 y aut14 se regeneran desde sus fuentes versionadas y reproducen byte a byte lo publicado; la P77 las acepta por la vía de árbol.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.1 · FECHA: 2026-12-15 · ESTADO: candidato · ANTERIOR (1.0.0): archivo/legacy/tests/test_t785_arbol_autonomicas_v1.0.0_20261212.py
CAMBIOS: 1.0.1: la P77 estampa `homologacion_sha256` en el MANIFEST después de construir (reagregar_votos_aut.preparar): el MANIFEST publicado puede llevarlo y, si lo lleva, debe ser el de la tabla vigente; el resto se compara byte a byte (sin él).
CAMBIOS: 1.0.0: fichero nuevo.
Referencia: los ficheros de datos/resultados/doble_vuelta_autonomicas/ (run vigente de cada MANIFEST), no recalculados con el código bajo prueba.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import adaptadores_arbol_autonomicas as A  # noqa: E402
import reagregar_votos_aut as rv  # noqa: E402

PUB = ROOT / "datos/resultados/doble_vuelta_autonomicas"
PROCEDENCIA = {"aut03": "oficial", "aut08": "archivo", "aut14": "oficial"}


def run_vigente(aut: str) -> str:
    return str(json.loads((PUB / aut / "202305/MANIFEST.json").read_text(encoding="utf-8"))["run_m08"])


class Reproduce(unittest.TestCase):
    def test_las_tres_reproducen_lo_publicado_byte_a_byte(self):
        for aut in A.ARBOL:
            with self.subTest(aut), tempfile.TemporaryDirectory() as t:
                m = A.construir(aut, run_vigente(aut), Path(t))
                pub = json.loads((PUB / aut / "202305/MANIFEST.json").read_text(encoding="utf-8"))
                if "homologacion_sha256" in pub:  # sello de la P77 (T-785), no del adaptador
                    self.assertEqual(pub.pop("homologacion_sha256"), rv._sha_homologacion(ROOT))
                self.assertEqual((Path(t) / aut / "202305/MANIFEST.json").read_bytes(), (json.dumps(pub, ensure_ascii=False, indent=1, sort_keys=True) + "\n").encode("utf-8"))
                self.assertEqual((Path(t) / aut / "202305" / f"{aut}_partidos.csv").read_bytes(), (PUB / aut / "202305" / f"{aut}_partidos.csv").read_bytes())
                self.assertEqual(m["procedencia"], PROCEDENCIA[aut])
                self.assertIs(m["cuadre"]["ok"], True)

    def test_manifest_de_comunidad_solo_si_la_eleccion_lo_pasa(self):
        for aut, hay in (("aut03", True), ("aut08", False), ("aut14", False)):
            with self.subTest(aut), tempfile.TemporaryDirectory() as t:
                A.construir(aut, run_vigente(aut), Path(t))
                self.assertEqual((Path(t) / aut / "MANIFEST.json").is_file(), hay)
                self.assertEqual((PUB / aut / "MANIFEST.json").is_file(), hay)

    def test_comunidad_sin_via_o_run_sin_composicion_para(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(ValueError):
                A.construir("aut09", "1", Path(t))
            with self.assertRaises(FileNotFoundError):
                A.construir("aut03", "1", Path(t))


class EnLaP77(unittest.TestCase):
    def test_preparar_acepta_las_tres_sin_r2_ni_red(self):
        for aut in A.ARBOL:
            with self.subTest(aut), tempfile.TemporaryDirectory() as t:
                def sin_r2(*a, **k):
                    raise AssertionError("la vía de árbol no baja nada de R2")
                r = rv.preparar(aut, run_vigente(aut), Path(t), ROOT, sin_r2, sin_r2)
                self.assertEqual(r["eleccion"], "202305")
                self.assertEqual(r["procedencia"], PROCEDENCIA[aut])
                m = json.loads((r["origen"] / "202305/MANIFEST.json").read_text(encoding="utf-8"))
                self.assertEqual(m["run_m08"], run_vigente(aut))
                self.assertEqual(len(m["homologacion_sha256"]), 64)

    def test_run_sin_composicion_falla_cerrado(self):
        with tempfile.TemporaryDirectory() as t, self.assertRaises(rv.VotosError):
            rv.preparar("aut14", "1", Path(t), ROOT)


if __name__ == "__main__":
    unittest.main()
