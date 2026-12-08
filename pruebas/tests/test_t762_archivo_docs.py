"""T-762 (3/4, D-293): lo que quedaba en docs/ESTUDIOS vive en archivo/docs/ESTUDIOS.

VERSIÓN: 1.0.0
FECHA: 2026-12-08
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: el contrato 2011-11 (sha256 fijado) lleva como `fuente` de sus votos fuera del seccionado la ruta de siempre
  (`docs/ESTUDIOS/T399…`); contrato_historico_epoca 1.6.2 lee el fichero en archivo/docs y debe seguir produciendo,
  campo a campo, lo que el contrato fija.
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor" / "herramientas"))
import contrato_historico_epoca as che  # noqa: E402


class ArchivoDocs(unittest.TestCase):
    def test_la_raiz_ya_no_tiene_docs(self):
        self.assertFalse((ROOT / "docs").exists())
        self.assertTrue((ROOT / che.VOTOS_FUERA_FICHERO).is_file())

    def test_votos_fuera_del_seccionado_igual_que_el_contrato_fijado(self):
        contrato = json.loads((ROOT / "motor/configuracion/historico_epoca/contrato_2011_11.json").read_text(encoding="utf-8"))
        apartadas = che.apartadas_por_votos("2011-11", ROOT)
        self.assertTrue(apartadas)
        for prov, medicion in apartadas.items():
            self.assertEqual(contrato["provincias"][prov]["poblacion"]["votos_sin_asignar"], medicion, prov)
        fijadas = {p for p, d in contrato["provincias"].items() if "votos_sin_asignar" in d.get("poblacion", {})}
        self.assertEqual(fijadas, set(apartadas))


if __name__ == "__main__":
    unittest.main()
