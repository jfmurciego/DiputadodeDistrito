"""T-747i: la salida del adaptador oficial (secciones.csv + MANIFEST) solo entra a la reagregación si cuadra y lleva sha256.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.1 · FECHA: 2026-12-12 · ESTADO: candidato · ANTERIOR: archivo/legacy/tests/test_t747i_reagregacion_secciones_v1.0.0_20261212.py
CAMBIOS: 1.0.1 (T-785): aut01 entra en COMUNIDADES.
CAMBIOS: 1.0.0: fichero nuevo.
Muestras sintéticas del formato del adaptador (sin red ni datos reales).
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import reagregacion_autonomicas_secciones as R  # noqa: E402

H = "a" * 64


def montar(d: Path, **cambios):
    man = {"schema": R.SCHEMA_FUENTE, "territory_id": "aut16", "election_date": "2024-04-21",
           "fuente": {"url": "u", "organismo": "o", "huellas": {"f.zip": H}}, "control": "ok",
           "votos_por_partido": {"PNV": 30, "PP": 5}, "votos_a_candidaturas": 35, "votos_exterior_excluidos": 2}
    man.update(cambios)
    (d / "MANIFEST.json").write_text(json.dumps(man), encoding="utf-8")
    (d / "secciones.csv").write_text("section_id,party,votes\n0100100001,PNV,10\n0100100002,PNV,20\n0100100002,PP,5\n", encoding="utf-8")


class Fuente(unittest.TestCase):
    def leer(self, aut="aut16", **c):
        with tempfile.TemporaryDirectory() as t:
            montar(Path(t), **c)
            return R.leer_fuente(aut, Path(t))

    def test_valida(self):
        r = self.leer()
        self.assertEqual(r["total"], {"PNV": 30, "PP": 5})
        self.assertEqual(r["votos"]["0100100002"]["votos_candidaturas"], 25)
        self.assertEqual(r["votos"]["0100100001"]["votos"], {"PNV": 10})
        self.assertEqual(sorted(r["votos"]), ["0100100001", "0100100002"])
        self.assertEqual(r["manifest"]["votos_exterior_excluidos"], 2)

    def test_para_si_no_cuadra_o_falta_algo(self):
        for c, msg in [({"schema": "x"}, "SCHEMA_DISTINTO"), ({"territory_id": "aut15"}, "COMUNIDAD_DISTINTA"),
                       ({"fuente": {"url": "u", "organismo": "o", "huellas": {}}}, "FUENTE_SIN_SHA256"),
                       ({"control": ""}, "SIN_CONTROL"), ({"votos_por_partido": {"PNV": 31, "PP": 5}}, "SECCIONES_NO_SUMAN"),
                       ({"votos_a_candidaturas": 36}, "TOTAL_DISTINTO")]:
            with self.subTest(msg), self.assertRaisesRegex(R.FuenteError, msg):
                self.leer(**c)

    def test_comunidad_sin_adaptador(self):
        with self.assertRaisesRegex(R.FuenteError, "COMUNIDAD_SIN_ADAPTADOR"):
            self.leer("aut12")

    def test_las_cinco_comunidades_y_el_tipo_de_error(self):
        self.assertEqual(R.COMUNIDADES, ("aut01", "aut04", "aut06", "aut10", "aut15", "aut16"))
        self.assertTrue(issubclass(R.FuenteError, ValueError))
        self.assertEqual(R.SCHEMA_FUENTE, "ddd-oficial-autonomicas/1.0")
        self.assertEqual(len(R.COMUNIDADES), len(set(R.COMUNIDADES)))
        self.assertTrue(all(c.startswith("aut") for c in R.COMUNIDADES))

    def test_seccion_con_votos_negativos_o_id_corto_para(self):
        for fila, causa in [("010010001,PP,5", R.FuenteError), ("0100100001,PP,-1", R.FuenteError)]:
            with tempfile.TemporaryDirectory() as t:
                montar(Path(t))
                (Path(t) / "secciones.csv").write_text("section_id,party,votes\n" + fila + "\n", encoding="utf-8")
                with self.assertRaises(causa):
                    R.leer_fuente("aut16", Path(t))


if __name__ == "__main__":
    unittest.main()
