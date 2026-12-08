"""T-651 (D-259): los votos autonómicos de Cataluña (aut09) salen del CSV oficial de resultados definitivos por mesa de la Generalitat (misma huella que el espejo declarado) y cuadran con el total oficial (D-17).

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
Esperados literales: totales oficiales por candidatura de la declaración (verification.official_party_totals, del fichero de la Generalitat con sha256 511ed5cf…) menos el voto CERA (20 490, 4 filas de municipio 998); no se recalculan con el código bajo prueba.
"""
import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import reagregacion_autonomicas_gencat as rg  # noqa: E402

DV = ROOT / "datos/resultados/doble_vuelta_autonomicas/aut09"
TOPE_D17 = 0.005
SHA = "511ed5cf4f7afa31063355614a7982e95943fe8fe67f707a3b4dbb810357a96a"
ORIGINAL = "https://www.gencat.cat/eleccions/resultatsparlament2024/descarregues/epc_2024.csv"
# 3 120 503 votos a candidaturas oficiales − 20 490 CERA = 3 100 013; siglas de T-421 (JUNTS+, F.N.C.)
OFICIAL_SIN_CERA = {"PSC": 877156, "JUNTS+": 676704, "ERC": 428713, "PP": 344769, "VOX": 249916, "COMUNS SUMAR": 182764, "CUP - DT": 128209,
                    "ALIANÇA.CAT": 118810, "PACMA": 34177, "Cs": 22630, "ALHORA": 13764, "FO": 10037, "PCTC": 4168, "RECORTES CERO": 3134,
                    "PUM+J": 2702, "IZQP - UNIDOS - DEf": 1833, "F.N.C.": 267, "CNV": 260}
# voto CERA (4 filas de municipio 998) por candidatura; Σ = 20 490
CERA = {"PSC": 5433, "JUNTS+": 4766, "ERC": 2415, "PP": 2401, "VOX": 1180, "COMUNS SUMAR": 1533, "CUP - DT": 850, "ALIANÇA.CAT": 339, "PACMA": 316,
        "Cs": 317, "ALHORA": 340, "FO": 81, "PCTC": 44, "RECORTES CERO": 353, "PUM+J": 58, "IZQP - UNIDOS - DEf": 59, "F.N.C.": 2, "CNV": 3}
CABECERA = "Nivell;Codi circumscripció;Codi municipi;Nom municipi;Codi comarca;Nom comarca;Districte;Secció;Mesa;Cens electoral;Votants;Vots nuls;Vots en blanc;Vots a candidatures;Vots vàlids; Vots PSC ; % PSC ; Vots CAT-JUNTS+ "


class LectorDeMesas(unittest.TestCase):
    def _crudo(self, filas):
        return ("\r\n".join([CABECERA] + filas) + "\r\n").encode("utf-8")

    def test_mesa_a_seccion_y_cera_aparte(self):
        crudo = self._crudo(["CI;08;000;;00;;00;000;;999;999;0;0;999;999;1;1;1",
                             "ME;08;001;Abrera;11;Baix;01;001;A;500;300;2;3;290;295;200;50;90",
                             "ME;08;001;Abrera;11;Baix;01;001;B;400;250;1;2;240;247;150;50;90",
                             "ME;08;998;CERA;00;;00;000;;40;10;0;0;10;10;6;1;4"])
        r = rg.leer_mesas(crudo)
        self.assertEqual(r["votos"], {"0800101001": {"censo": 900, "votantes": 550, "votos_candidaturas": 530, "votos": {"PSC": 350, "CAT-JUNTS+": 180}}})
        self.assertEqual((r["cera"], r["total"]), ({"PSC": 6, "CAT-JUNTS+": 4}, {"PSC": 356, "CAT-JUNTS+": 184}))
        self.assertEqual((r["mesas"], r["secciones"], r["cera_filas"]), (2, 1, 1))

    def test_votos_por_partido_distintos_de_candidaturas_fallan(self):
        with self.assertRaisesRegex(ValueError, "no cuadran"):
            rg.leer_mesas(self._crudo(["ME;08;001;Abrera;11;Baix;01;001;A;500;300;2;3;290;295;201;50;90"]))

    def test_controles_oficiales_fallan_si_no_reconcilian(self):
        ver = {"official_voters": 1, "official_candidate_votes": 1, "expected_polling_stations": 1, "expected_sections": 1,
               "expected_cera_rows": 0, "expected_cera_candidate_votes": 0, "official_party_totals": {"PSC": 1}}
        with self.assertRaisesRegex(ValueError, "no reconcilia"):
            rg.leer_mesas(self._crudo(["ME;08;001;Abrera;11;Baix;01;001;A;500;300;2;3;290;295;200;50;90"]), ver)


class HuellaDelOriginal(unittest.TestCase):
    def test_igual_pasa_y_distinta_para(self):
        self.assertEqual(rg.verificar_huellas(b"x", b"x", rg.ra.sha(b"x")), rg.ra.sha(b"x"))
        for o, e in ((b"x", b"y"), (b"y", b"x")):
            with self.subTest((o, e)), self.assertRaisesRegex(SystemExit, "HUELLA_ORIGINAL_DISTINTA"):
                rg.verificar_huellas(o, e, rg.ra.sha(b"x"))

    def test_la_declaracion_fija_la_huella_del_original_publicado(self):
        self.assertEqual(rg.declaracion("aut09")["sources"][0]["expected_sha256"], SHA)  # sha256 medido hoy sobre la descarga de ORIGINAL


class DatosPublicados(unittest.TestCase):
    def test_literales_igual_a_la_declaracion_menos_cera(self):
        """OFICIAL_SIN_CERA no es un valor propio del test: = verification.official_party_totals de la declaración − CERA."""
        oficial = rg.declaracion("aut09")["verification"]["official_party_totals"]
        self.assertEqual(sum(CERA.values()), 20490)
        self.assertEqual(sum(oficial.values()), 3120503)
        self.assertEqual({rg.SIGLAS.get(p, p): n - CERA[rg.SIGLAS.get(p, p)] for p, n in oficial.items()}, OFICIAL_SIN_CERA)

    def test_votos_por_partido_igual_al_total_oficial_sin_cera(self):
        suma: dict = {}
        with (DV / "202405/aut09_partidos.csv").open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                suma[r["partido"]] = suma.get(r["partido"], 0) + int(r["votos"])
        self.assertEqual(sum(OFICIAL_SIN_CERA.values()), 3100013)
        for p, oficial in OFICIAL_SIN_CERA.items():
            with self.subTest(p):
                self.assertLessEqual(abs(suma[p] - oficial) / oficial, TOPE_D17)
        self.assertEqual(suma, OFICIAL_SIN_CERA)  # exacto, con las siglas de T-421

    def test_manifest_oficial_con_huella_y_cuadre(self):
        m = json.loads((DV / "202405/MANIFEST.json").read_text(encoding="utf-8"))
        self.assertEqual(m["procedencia"], "oficial")
        self.assertNotIn("observatorio", m["fuentes"])
        o = m["fuentes"]["oficial"]["epc_2024.csv"]
        self.assertEqual((o["url"], o["sha256"]), (ORIGINAL, SHA))
        self.assertEqual(m["fuentes"]["espejo"]["epc_2024.csv"]["sha256"], SHA)  # D-259: misma huella que el original
        c = m["cuadre"]
        self.assertTrue(c["ok"])
        self.assertEqual((c["oficial"]["votos_total_oficial_con_cera"], c["oficial"]["votos_cera_excluidos"], c["oficial"]["votos_total_oficial_sin_cera"]),
                         (3120503, 20490, 3100013))
        self.assertLessEqual(abs(c["defecto_frente_total"]), TOPE_D17)
        self.assertEqual((c["votos_distritos"], c["votos_perdidos"], c["dif_max_partido"]), (3100013, 0, 0))


if __name__ == "__main__":
    unittest.main()
