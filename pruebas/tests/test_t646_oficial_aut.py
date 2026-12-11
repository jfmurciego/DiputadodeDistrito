"""T-646/T-649 (D-257, D-259): cada entrada AUT del INDEX de la doble vuelta lleva `procedencia` del MANIFEST de la comunidad; sin ella, la publicación falla cerrado.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.6.0 · FECHA: 2026-12-12 · ESTADO: candidato · ANTERIOR: archivo/legacy/tests/test_t646_oficial_aut_v1.5.0_20261212.py
CAMBIOS: 1.6.0 (T-785): `cuadre.sin_cuadre_oficial` {motivo} llega al INDEX como `excepcion` sin_cuadre_oficial (Murcia y Castilla-La Mancha, opción A del propietario); sin motivo falla cerrado.
CAMBIOS: 1.5.0 (T-736): `excepcion` {tipo, referencia} en el INDEX cuando el MANIFEST de la elección trae `cuadre.excepcion_cera`; sin ella, la clave no está; mal formada, EXCEPCION_INVALIDA; la aut03 real la lleva.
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

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pruebas/tests"))
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import publicar_doble_vuelta as pdv  # noqa: E402
from test_t419_publicar_doble_vuelta import Montaje, zips_buenos  # noqa: E402
from test_t427_publicar_aut import con_aut  # noqa: E402

TABLA = {"aut08": "archivo", "aut03": "oficial", "aut09": "oficial", "aut12": "oficial", "aut14": "oficial", "aut18": "oficial", "aut19": "oficial", **{f"aut{n:02d}": "secundaria" for n in (1, 2, 4, 5, 6, 7, 10, 13, 15, 16, 17)}}


def publicar(procedencia, cuadre=None):
    """(INDEX o None, error): aut01 con `procedencia` en su MANIFEST (None = sin MANIFEST)."""
    with mock.patch.object(pdv, "ESPERADOS", 2), tempfile.TemporaryDirectory() as t, tempfile.TemporaryDirectory() as d:
        m = Montaje(Path(t), zips_buenos())
        con_aut(procedencia=procedencia, cuadre=cuadre)(m)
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

    def test_excepcion_del_cera_llega_al_indice_y_solo_si_existe(self):
        exc = {"condiciones": ["participacion_menor_que_mesas"], "referencia": "decisión del propietario 05-12"}
        ind, err = publicar("oficial", {"ok": True, "excepcion_cera": exc})
        self.assertEqual(err, "")
        self.assertEqual(next(x for x in ind["territorios"] if x["id"] == "aut01")["excepcion"], {"tipo": "cera_sin_evidencia", "referencia": "decisión del propietario 05-12"})
        ind, err = publicar("oficial")
        self.assertEqual(err, "")
        self.assertNotIn("excepcion", next(x for x in ind["territorios"] if x["id"] == "aut01"))

    def test_excepcion_mal_formada_falla_cerrado(self):
        for exc in ({"condiciones": ["no_negativo"]}, {"condiciones": [], "referencia": "r"}, {"referencia": "r"}, "si",
                    {"condiciones": ["hasta_2_por_ciento"], "referencia": "r"}, {"condiciones": ["no_negativo", "otra"], "referencia": "r"}):
            with self.subTest(exc):
                ind, err = publicar("oficial", {"ok": True, "excepcion_cera": exc})
                self.assertIsNone(ind)
                self.assertIn("EXCEPCION_INVALIDA", err)

    def test_sin_cuadre_oficial_llega_al_indice_con_su_motivo(self):
        ind, err = publicar("oficial", {"ok": True, "sin_cuadre_oficial": {"motivo": "2,2 % sin desglosar"}})
        self.assertEqual(err, "")
        self.assertEqual(next(x for x in ind["territorios"] if x["id"] == "aut01")["excepcion"], {"tipo": "sin_cuadre_oficial", "referencia": "2,2 % sin desglosar"})

    def test_sin_cuadre_oficial_sin_motivo_falla_cerrado(self):
        for v in ({}, {"motivo": ""}, {"motivo": 5}, "si"):
            with self.subTest(v):
                ind, err = publicar("oficial", {"ok": True, "sin_cuadre_oficial": v})
                self.assertIsNone(ind)
                self.assertIn("EXCEPCION_INVALIDA", err)

    def test_murcia_y_castilla_la_mancha_reales_van_marcadas(self):
        self.assertEqual(pdv._excepcion(ROOT, "aut14", "202305")["tipo"], "sin_cuadre_oficial")
        self.assertEqual(pdv._excepcion(ROOT, "aut08", "202305")["tipo"], "sin_cuadre_oficial")
        self.assertEqual(pdv._excepcion(ROOT, "aut14", "202305")["referencia"], "2,2 % de los votos (14.715 de 673.996) sin desglosar en la fuente oficial")

    def test_aut03_real_lleva_la_excepcion(self):
        x = pdv._excepcion(ROOT, "aut03", "202305")
        self.assertEqual(x["tipo"], "cera_sin_evidencia")
        self.assertIn("decisión del propietario 05-12", x["referencia"])
        self.assertIsNone(pdv._excepcion(ROOT, "aut19", "202305"))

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
