"""T-785: el snapshot SIEL de Andalucía 2026 se traduce al formato común de fuentes oficiales por sección y la reagregación lo acepta.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-12 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
Snapshot sintético del propio test del adaptador (6.044 secciones, 8 provincias, CERA aparte).
"""
import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
sys.path.insert(0, str(ROOT / "pruebas/tests"))
import reagregacion_autonomicas_secciones as R  # noqa: E402
import siel_a_secciones as S  # noqa: E402
import test_adaptador_siel_andalucia_2026 as T  # noqa: E402


class Traduccion(unittest.TestCase):
    def convertir(self):
        base = T.SielAndaluciaAdapterTests("test_builds_verified_package_and_excludes_cera_from_geography")
        base.setUp()
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        snap = base._snapshot(Path(t.name))
        return S.convertir(snap, Path(t.name) / "fuente"), Path(t.name) / "fuente"

    def test_formato_comun_con_el_cera_fuera(self):
        m, carpeta = self.convertir()
        self.assertEqual(m["schema"], R.SCHEMA_FUENTE)
        self.assertEqual(m["territory_id"], "aut01")
        self.assertEqual(m["votos_a_candidaturas"], T.GEOGRAPHIC_VOTES)
        self.assertEqual(m["votos_exterior_excluidos"], T.CERA_VOTES)
        self.assertEqual(m["secciones"], T.SECTIONS)
        with (carpeta / "secciones.csv").open(encoding="utf-8", newline="") as f:
            filas = list(csv.DictReader(f))
        self.assertEqual(sum(int(r["votes"]) for r in filas), T.GEOGRAPHIC_VOTES)
        self.assertTrue(all(len(r["section_id"]) == 10 for r in filas))

    def test_la_reagregacion_acepta_la_salida(self):
        m, carpeta = self.convertir()
        r = R.leer_fuente("aut01", carpeta)
        self.assertEqual(sum(r["total"].values()), m["votos_a_candidaturas"])
        self.assertEqual(len(r["votos"]), T.SECTIONS)

    def test_snapshot_alterado_para(self):
        base = T.SielAndaluciaAdapterTests("test_builds_verified_package_and_excludes_cera_from_geography")
        base.setUp()
        with tempfile.TemporaryDirectory() as t:
            snap = base._snapshot(Path(t))
            f = snap / "andalucia_2026_siel_secciones.csv"
            f.write_bytes(f.read_bytes() + b"\n")
            with self.assertRaises(ValueError):
                S.convertir(snap, Path(t) / "fuente")
            self.assertFalse((Path(t) / "fuente" / "secciones.csv").exists())


if __name__ == "__main__":
    unittest.main()
