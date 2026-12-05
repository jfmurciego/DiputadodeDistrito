"""T-646/T-649 (D-257, D-259): cada entrada AUT del INDEX de la doble vuelta lleva `procedencia` del MANIFEST de la comunidad; sin ella, la publicación falla cerrado.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.4.0 · FECHA: 2026-12-02 · ESTADO: candidato · ANTERIOR: legacy/tests/test_t646_oficial_aut_v1.3.0_20261202.py
CAMBIOS: 1.4.0 (T-676): aut18 y aut19 (Asambleas 2023, Interior) en la tabla como `oficial`.
CAMBIOS: 1.3.0 (T-651): aut09 (Cataluña) pasa a `oficial` en la tabla (CSV de resultados definitivos de la Generalitat con la huella del original; test_t651_cataluna_oficial).
CAMBIOS: 1.2.0 (T-651): aut12 (Galicia) pasa a `oficial` en la tabla (votos de los CSV oficiales de la Xunta con su sha256; test_t651_galicia_oficial).
CAMBIOS: 1.1.0 (T-649): de `oficial` bool a `procedencia` ∈ {oficial, secundaria, archivo}; un MANIFEST sin el campo, con otro valor o ausente PARA (PROCEDENCIA_AUSENTE).
Montaje de test_t427 (R2 simulado). Esperados literales; los MANIFEST reales, contra la tabla de la PR (evidencia: fuentes.observatorio, rol secundaria, URL del MANIFEST).
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "herramientas"))
import publicar_doble_vuelta as pdv  # noqa: E402
from test_t419_publicar_doble_vuelta import Montaje, zips_buenos  # noqa: E402
from test_t427_publicar_aut import con_aut  # noqa: E402

TABLA = {"aut08": "archivo", "aut03": "oficial", "aut09": "oficial", "aut12": "oficial", "aut14": "oficial", "aut18": "oficial", "aut19": "oficial", **{f"aut{n:02d}": "secundaria" for n in (1, 2, 4, 5, 6, 7, 10, 13, 15, 16, 17)}}


def publicar(procedencia):
    """(INDEX o None, error): aut01 con `procedencia` en su MANIFEST (None = sin MANIFEST)."""
    with mock.patch.object(pdv, "ESPERADOS", 2), tempfile.TemporaryDirectory() as t, tempfile.TemporaryDirectory() as d:
        m = Montaje(Path(t), zips_buenos())
        con_aut(procedencia=procedencia)(m)
        try:
            return pdv.publicar(Path(t), Path(d), m.cp, "b", "2026-12-02", sitio=Path(t) / "sitio"), ""
        except pdv.DobleVueltaError as exc:
            return None, str(exc)


class ProcedenciaEnElIndice(unittest.TestCase):
    def test_los_tres_niveles_llegan_al_indice(self):
        for p in ("oficial", "secundaria", "archivo"):
            with self.subTest(p):
                ind, err = publicar(p)
                self.assertEqual(err, "")
                self.assertEqual(next(x for x in ind["territorios"] if x["id"] == "aut01")["procedencia"], p)

    def test_sin_manifest_falla_cerrado(self):
        ind, err = publicar(None)
        self.assertIsNone(ind)
        self.assertIn("PROCEDENCIA_AUSENTE: aut01", err)

    def test_manifest_sin_campo_o_con_otro_valor_falla_cerrado(self):
        for nombre, mf in (("sin campo", {"fuentes": {"fuente": {"oficial": False}}}), ("valor inválido", {"procedencia": "dudosa"}), ("bool", {"procedencia": True})):
            with self.subTest(nombre), tempfile.TemporaryDirectory() as t:
                f = Path(t) / "datos/resultados/doble_vuelta_autonomicas/aut01/202605/MANIFEST.json"
                f.parent.mkdir(parents=True)
                f.write_text(json.dumps(mf), encoding="utf-8")
                with self.assertRaisesRegex(pdv.DobleVueltaError, "PROCEDENCIA_AUSENTE: aut01"):
                    pdv._procedencia(Path(t), "aut01", "2026-05")

    def test_manifests_reales_dan_la_tabla(self):
        for aut, esperado in TABLA.items():
            with self.subTest(aut):
                (mf,) = (ROOT / "datos/resultados/doble_vuelta_autonomicas" / aut).glob("*/MANIFEST.json")
                self.assertEqual(pdv._procedencia(ROOT, aut, mf.parent.name), esperado)

    def test_todos_los_manifests_reales_estan_en_la_tabla(self):
        reales = {p.parts[-3] for p in (ROOT / "datos/resultados/doble_vuelta_autonomicas").glob("*/*/MANIFEST.json")}
        self.assertEqual(reales, set(TABLA))


if __name__ == "__main__":
    unittest.main()
