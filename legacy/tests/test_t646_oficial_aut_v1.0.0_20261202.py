"""T-646 (D-257): cada entrada AUT del INDEX de la doble vuelta lleva `oficial` copiado del MANIFEST de la comunidad.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
Montaje de test_t427 (R2 simulado). Esperados literales: false se copia; sin MANIFEST, sin campo o con un valor que no es bool, la clave se omite (el visor avisa solo con false).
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


def entrada_aut01(manifest):
    """INDEX publicado con un MANIFEST (o ninguno) para aut01, cuya elección en el informe es 2026-05."""
    with mock.patch.object(pdv, "ESPERADOS", 2), tempfile.TemporaryDirectory() as t, tempfile.TemporaryDirectory() as d:
        m = Montaje(Path(t), zips_buenos())
        con_aut()(m)
        if manifest is not None:
            f = Path(t) / "datos/resultados/doble_vuelta_autonomicas/aut01/202605/MANIFEST.json"
            f.parent.mkdir(parents=True)
            f.write_text(json.dumps(manifest), encoding="utf-8")
        ind = pdv.publicar(Path(t), Path(d), m.cp, "b", "2026-12-02", sitio=Path(t) / "sitio")
    return next(x for x in ind["territorios"] if x["id"] == "aut01")


class OficialEnElIndice(unittest.TestCase):
    def test_false_del_manifest_llega_al_indice(self):
        self.assertIs(entrada_aut01({"fuentes": {"fuente": {"oficial": False, "tipo": "copia_archivada"}}})["oficial"], False)

    def test_true_del_manifest_llega_al_indice(self):
        self.assertIs(entrada_aut01({"fuentes": {"fuente": {"oficial": True}}})["oficial"], True)

    def test_sin_manifest_sin_campo_o_no_bool_no_hay_clave(self):
        for nombre, mf in (("sin MANIFEST", None), ("sin fuente.oficial", {"fuentes": {"fuente": {}}}), ("sin fuente", {"fuentes": {}}), ("no bool", {"fuentes": {"fuente": {"oficial": "false"}}})):
            with self.subTest(nombre):
                self.assertNotIn("oficial", entrada_aut01(mf))

    def test_manifest_real_de_castilla_la_mancha_dice_false(self):
        self.assertIs(pdv._oficial(ROOT, "aut08", "2023-05"), False)

    def test_otra_comunidad_sin_campo_en_su_manifest_da_none(self):
        self.assertIsNone(pdv._oficial(ROOT, "aut06", "2023-05"))


if __name__ == "__main__":
    unittest.main()
