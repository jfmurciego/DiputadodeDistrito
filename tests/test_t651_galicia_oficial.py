"""T-651 (D-259): los votos autonómicos de Galicia (aut12) salen de los 4 CSV oficiales por mesa de la Xunta, con su sha256, y cuadran con el total oficial (D-17).

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
Esperados literales, de la fila «Total» de cada provincia de los CSV de la Xunta (sha256 de la descarga original en el manifest.json de la F10) y de sus mesas «Residentes ausentes» (CERA); no se recalculan con el código bajo prueba.
"""
import csv
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import reagregacion_autonomicas_oficial as ro  # noqa: E402

DV = ROOT / "datos/resultados/doble_vuelta_autonomicas/aut12"
PAQ = ROOT / ro.PAQUETE
TOPE_D17 = 0.005
SHA = {"a_coruna_mesas": "b763e5648136b80d805378532bd03dfe49025b063c9c17a1b6b1f365148735d1",
       "lugo_mesas": "89afa88e7e9e7c7fee09402e98c4abddbfec635c80ea2dc56d37f63e515931b0",
       "ourense_mesas": "9e7992fc0665cf485aff13f621470b6cfe73ed814dfcd0627622c197fc1a050d",
       "pontevedra_mesas": "aa5be16cb0702ca2315dc0c08c437e296b8dcbf35efe45610818daf01eb8233d"}
# Σ de las 4 filas «Total» (1 488 705) menos el voto CERA de «Residentes ausentes» (22 504) = 1 466 201 votos a candidaturas
OFICIAL_SIN_CERA = {"BNG": 467109, "DO": 15312, "ECG": 1543, "ESCANOS EN BRANCO": 2813, "PACMA": 5375, "PODEMOS-ALIANZA VERDE": 3857,
                    "PP": 700405, "PSdeG-PSOE": 207734, "PUM+J": 1404, "SUMAR GALICIA": 28171, "VOX": 32478}


class LectorDeMesas(unittest.TestCase):
    def _csv(self, d: Path, filas: list[str]) -> Path:
        f = d / "p.csv"
        f.write_bytes(("\r\n".join(["Cód Cir;Cód Con;Concello;Mesa;Censo;Certif Alta;Censo Total;Votos Totais;Votos nulos;Votos brancos;Abstención;Votos Válidos;Votos Candidaturas;PP;BNG"] + filas) + "\r\n").encode("latin-1"))
        return f

    def test_mesa_a_seccion_y_cera_aparte(self):
        with tempfile.TemporaryDirectory() as t:
            f = self._csv(Path(t), ["15;007;A Baña;01-001-A;100;0;100;60;1;1;40;58;57;30;27",
                                    "15;007;A Baña;01-001-B;120;0;120;70;0;0;50;70;70;40;30",
                                    "15;990;Residentes ausentes-A Coruña;99-001-U;500;0;500;10;0;0;490;10;10;6;4",
                                    "Total;;;;720;0;720;140;1;1;580;138;137;76;61"])
            r = ro.leer_mesas([f])
        self.assertEqual(r["votos"], {"1500701001": {"censo": 220, "votantes": 130, "votos_candidaturas": 127, "votos": {"PP": 70, "BNG": 57}}})
        self.assertEqual(r["cera"], {"PP": 6, "BNG": 4})
        self.assertEqual(r["total"], {"PP": 76, "BNG": 61})

    def test_suma_de_mesas_distinta_del_total_falla(self):
        with tempfile.TemporaryDirectory() as t:
            f = self._csv(Path(t), ["15;007;A Baña;01-001-A;100;0;100;60;1;1;40;58;57;30;27", "Total;;;;100;0;100;60;1;1;40;58;58;31;27"])
            with self.assertRaisesRegex(ValueError, "Σ mesas ≠ Total"):
                ro.leer_mesas([f])


class HuellasDeLaFuente(unittest.TestCase):
    def test_los_cuatro_csv_tienen_la_huella_de_su_descarga(self):
        decl = ro.declaracion("aut12")
        self.assertEqual({k: v["sha256"] for k, v in ro.verificar_fuentes(decl, PAQ).items()}, SHA)

    def test_un_csv_alterado_para(self):
        with tempfile.TemporaryDirectory() as t:
            shutil.copytree(PAQ / "raw", Path(t) / "raw")
            shutil.copy(PAQ / "manifest.json", t)
            f = Path(t) / "raw/001_lugo_mesas.csv"
            f.write_bytes(f.read_bytes() + b"\n")
            with self.assertRaisesRegex(SystemExit, "HUELLA_DISTINTA"):
                ro.verificar_fuentes(ro.declaracion("aut12"), Path(t))


class DatosPublicados(unittest.TestCase):
    def test_votos_por_partido_igual_al_total_oficial_sin_cera(self):
        suma: dict = {}
        with (DV / "202402/aut12_partidos.csv").open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                suma[r["partido"]] = suma.get(r["partido"], 0) + int(r["votos"])
        self.assertEqual(sum(OFICIAL_SIN_CERA.values()), 1466201)
        for p, oficial in OFICIAL_SIN_CERA.items():
            with self.subTest(p):
                self.assertLessEqual(abs(suma[p] - oficial) / oficial, TOPE_D17)
        self.assertLessEqual(abs(sum(suma.values()) - 1466201) / 1466201, TOPE_D17)
        self.assertEqual(suma, OFICIAL_SIN_CERA)  # y de hecho exacto

    def test_manifest_oficial_con_huellas_y_cuadre(self):
        m = json.loads((DV / "202402/MANIFEST.json").read_text(encoding="utf-8"))
        self.assertEqual(m["procedencia"], "oficial")
        self.assertNotIn("observatorio", m["fuentes"])
        self.assertEqual({k: v["sha256"] for k, v in m["fuentes"]["oficial"].items()}, SHA)
        c = m["cuadre"]
        self.assertTrue(c["ok"])
        self.assertEqual((c["oficial"]["votos_total_oficial_con_cera"], c["oficial"]["votos_cera_excluidos"], c["oficial"]["votos_total_oficial_sin_cera"]),
                         (1488705, 22504, 1466201))
        self.assertLessEqual(abs(c["defecto_frente_total"]), TOPE_D17)
        self.assertEqual((c["votos_distritos"], c["votos_perdidos"], c["dif_max_partido"]), (1466201, 0, 0))


if __name__ == "__main__":
    unittest.main()
