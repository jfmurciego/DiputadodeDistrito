"""T-426: votos por distrito de las autonómicas vigentes (aut03 por municipio, aut14 por sección) en el formato de T-427."""
import csv
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "herramientas"))
import doble_vuelta_votos_aut as d  # noqa: E402

DV = ROOT / "datos/resultados/doble_vuelta_autonomicas"


class MayorResto(unittest.TestCase):
    def test_suma_exacta(self):
        self.assertEqual(d.mayor_resto({"a": 25.25, "b": 75.75}), {"a": 25, "b": 76})
        self.assertEqual(sum(d.mayor_resto({"a": 1 / 3, "b": 1 / 3, "c": 1 / 3}).values()), 1)


class Cuadre(unittest.TestCase):
    def _comp(self, raiz: Path):
        (raiz / "datos/composicion/runs").mkdir(parents=True)
        (raiz / "datos/composicion/runs/autXX_1.csv").write_text(
            "seccion,distrito,poblacion\n3300101001,0,100\n3300101002,1,300\n", encoding="utf-8")

    def test_municipio_se_reparte_sin_perder_votos(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            self._comp(raiz)
            ent = raiz / "m.csv"
            ent.write_text("municipio,partido,votos\n33001,PP,101\n", encoding="utf-8")
            m = d.construir("autXX", "202305", "1", ent, "municipio", raiz / "o", raiz=raiz)
            self.assertTrue(m["aproximado_en_distrito"])
            filas = {r["distrito"]: int(r["votos"]) for r in csv.DictReader((raiz / "o/autXX_partidos.csv").open())}
            self.assertEqual(sum(filas.values()), 101)
            self.assertEqual(filas, {"0": 25, "1": 76})  # 101·100/400 = 25,25 → 25; 101·300/400 = 75,75 → 76

    def test_municipio_fuera_de_la_composicion_falla(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            self._comp(raiz)
            ent = raiz / "m.csv"
            ent.write_text("municipio,partido,votos\n33999,PP,10\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                d.construir("autXX", "202305", "1", ent, "municipio", raiz / "o", raiz=raiz)

    def test_seccion_fuera_de_la_composicion_falla(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            self._comp(raiz)
            ent = raiz / "s.csv"
            ent.write_text("section_id,party,votes\n9999999999,PP,10\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                d.construir("autXX", "202305", "1", ent, "seccion", raiz / "o", raiz=raiz)


class DatosGenerados(unittest.TestCase):
    def test_totales_aut14_y_aut03(self):
        # entrada independiente: sumas de las fuentes oficiales (CREM: 7 candidaturas de las secciones; SADEI: concejos)
        for aut, esperado in (("aut14", 659281), ("aut03", 520466)):
            with (DV / aut / "202305" / f"{aut}_partidos.csv").open(encoding="utf-8") as f:
                self.assertEqual(sum(int(r["votos"]) for r in csv.DictReader(f)), esperado)


class FueraDeDistritos(unittest.TestCase):
    """El MANIFEST declara lo que queda fuera de los distritos; con ello se llega al total oficial (valores de la fuente)."""

    def _m(self, aut):
        import json
        return json.loads((DV / aut / "202305" / "MANIFEST.json").read_text(encoding="utf-8"))["cuadre"]

    def test_aut14_total_oficial_676554(self):
        c = self._m("aut14")
        f = c["fuera_de_distritos"]
        self.assertEqual(c["votos_salida"] + f["otros_votos"] + f["cera_votos_a_candidaturas_excluidos"], 676554)  # fila «Región de Murcia» del CREM

    def test_aut03_ausentes_declarados_y_total_oficial(self):
        c = self._m("aut03")
        aus = c["fuera_de_distritos"]["votos_ausentes_no_repartidos"]
        self.assertEqual(c["votos_salida"] + sum(aus.values()), 527500)  # fila ASTURIES de SADEI: votos a candidaturas
        self.assertEqual(aus["PSOE"], 2431)


def _eleccion(entrada=100000, salida=None, cera=1000, otros=0, total=None, evidencia=True, **extra):
    """MANIFEST de elección sintético (esquema doble vuelta) para probar la regla única de D-266."""
    salida = entrada if salida is None else salida
    c = {"ok": True, "votos_entrada": entrada, "votos_salida": salida, "distritos": 10,
         "fuera_de_distritos": {k: v for k, v in (("cera_votos_a_candidaturas_excluidos", cera), ("otros_votos", otros)) if v}}
    if total is not None:
        c["total_oficial"] = total
    if evidencia:
        c["cera_oficial"] = {"censo": 5000, "votantes": 1000, "participacion": 0.2, "participacion_mesas": 0.6, "blancos": 0, "nulos": 0,
                             "exclusion": {"fichero": "acta.pdf", "sha256": "a" * 64}}
    c.update(extra)
    return {"schema": "ddd.doble-vuelta-votos-aut/1.0", "eleccion": "202305", "nivel": "seccion", "aproximado_en_distrito": False, "cuadre": c}


class ManifestComunidadRegla(unittest.TestCase):
    """T-699b (D-266): un único cálculo de `ok` para toda comunidad: D-17 sobre lo geolocalizable sin CERA y CERA con las 4 condiciones de D-274."""

    def test_positivo_cera_con_las_cuatro_condiciones(self):
        e = d.evaluar_eleccion(_eleccion())
        self.assertTrue(e["ok"])
        self.assertEqual((e["defecto_frente_total"], e["cera"]["votos"], e["total_oficial"]), (0.0, 1000, 101000))
        self.assertTrue(e["cera"]["aceptado"])

    def test_positivo_sin_cera_no_exige_evidencia(self):
        e = d.evaluar_eleccion(_eleccion(cera=0, evidencia=False))
        self.assertTrue(e["ok"])

    def test_negativo_cera_sobre_el_2_por_ciento(self):
        e = d.evaluar_eleccion(_eleccion(cera=2600))  # 2600 / 102600 = 2,53 %
        self.assertFalse(e["ok"])
        self.assertIn("hasta_2_por_ciento", e["motivo"])

    def test_negativo_cera_justo_en_el_2_por_ciento_pasa(self):
        self.assertTrue(d.evaluar_eleccion(_eleccion(entrada=98000, cera=2000))["ok"])  # 2000 / 100000

    def test_negativo_participacion_del_cera_no_menor(self):
        m = _eleccion()
        m["cuadre"]["cera_oficial"]["participacion"] = 0.6
        e = d.evaluar_eleccion(m)
        self.assertFalse(e["ok"])
        self.assertIn("participacion_menor_que_mesas", e["motivo"])

    def test_negativo_exclusion_sin_sha256(self):
        m = _eleccion()
        m["cuadre"]["cera_oficial"]["exclusion"] = {"fichero": "acta.pdf", "sha256": "abc"}
        self.assertFalse(d.evaluar_eleccion(m)["ok"])

    def test_negativo_sin_evidencia_del_cera(self):
        e = d.evaluar_eleccion(_eleccion(evidencia=False))
        self.assertFalse(e["ok"])
        self.assertFalse(e["cera"]["aceptado"])

    def test_negativo_defecto_geolocalizable_sobre_d17(self):
        e = d.evaluar_eleccion(_eleccion(entrada=99400, total=101000))  # (100000 − 99400) / 100000 = 0,6 %
        self.assertEqual(e["defecto_frente_total"], 0.006)
        self.assertFalse(e["ok"])
        self.assertIn("D-17", e["motivo"])

    def test_defecto_dentro_de_d17_pasa(self):
        e = d.evaluar_eleccion(_eleccion(entrada=99600, total=101000))  # 0,4 %
        self.assertEqual(e["defecto_frente_total"], 0.004)
        self.assertTrue(e["ok"])

    def test_cera_fuera_del_denominador_de_d17(self):
        # T-645 dividía el CERA entre el total con CERA (1,3 % para Asturias); D-266 mide lo geolocalizable frente al total sin CERA
        e = d.evaluar_eleccion(_eleccion(entrada=520466, cera=7034, total=527500))
        self.assertEqual(e["defecto_frente_total"], 0.0)
        self.assertEqual(e["cera"]["sobre_total_oficial"], round(7034 / 527500, 6))

    def test_negativo_perdida_sobre_d17(self):
        e = d.evaluar_eleccion(_eleccion(entrada=100000, salida=99000))
        self.assertFalse(e["ok"])
        self.assertIn("pérdida", e["motivo"])

    def test_negativo_clave_ajena_en_fuera_de_distritos(self):
        m = _eleccion()
        m["cuadre"]["fuera_de_distritos"]["votos_misterio"] = 5
        with self.assertRaises(ValueError):
            d.evaluar_eleccion(m)

    def test_negativo_cera_declarado_dos_veces(self):
        m = _eleccion()
        m["cuadre"]["fuera_de_distritos"]["votos_ausentes_no_repartidos"] = {"PP": 1}
        with self.assertRaises(ValueError):
            d.evaluar_eleccion(m)

    def test_negativo_referencia_que_no_cuadra(self):
        m = _eleccion(otros=50)
        m["cuadre"]["fuera_de_distritos"]["votos_a_candidaturas"] = 100049  # debería ser 100050
        with self.assertRaises(ValueError):
            d.evaluar_eleccion(m)

    def test_esquema_ajeno_se_rechaza(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "202305").mkdir()
            (Path(t) / "202305/MANIFEST.json").write_text('{"schema": "ddd.reagregacion-autonomicas/1.0", "eleccion": "202305"}', encoding="utf-8")
            with self.assertRaises(ValueError):
                d.manifest_comunidad(Path(t))


class ManifestComunidadDatos(unittest.TestCase):
    """Las cinco comunidades con doble vuelta, con cifras literales de sus fuentes oficiales (SADEI 190426 sha256 197045e1…; CREM sec54/55)."""

    def _e(self, aut):
        return d.manifest_comunidad(DV / aut)["elecciones"]["202305"]

    def test_aut03_apartada_por_falta_de_evidencia_del_cera_no_por_el_tope(self):
        e = self._e("aut03")
        self.assertEqual((e["cera"]["votos"], e["total_oficial"], e["defecto_frente_total"]), (7034, 527500, 0.0))  # fila ASTURIAS de SADEI
        self.assertEqual(e["cera"]["sobre_total_oficial"], 0.013335)
        self.assertFalse(e["ok"])
        self.assertIn("participacion_menor_que_mesas", e["motivo"])
        self.assertIn("exclusion_documentada", e["motivo"])
        self.assertNotIn("D-17", e["motivo"])

    def test_aut14_ya_no_suma_el_total_como_fuera(self):
        e = self._e("aut14")
        self.assertEqual(e["fuera_de_distritos"], {"cera": 2558, "sin_desglosar": 14715})
        self.assertEqual(e["total_oficial"], 676554)  # fila «Región de Murcia» del CREM
        self.assertEqual(e["defecto_frente_total"], 0.0)

    def test_ceuta_y_melilla_con_cera_derivado_aceptado(self):
        for aut, cera in (("aut18", 135), ("aut19", 211)):
            e = self._e(aut)
            self.assertTrue(e["ok"], aut)
            self.assertEqual(e["cera"]["votos"], cera)
            self.assertTrue(e["cera"]["aceptado"])

    def test_reproducible_aut03(self):
        import json
        real = json.loads((DV / "aut03/MANIFEST.json").read_text(encoding="utf-8"))
        self.assertEqual(d.manifest_comunidad(DV / "aut03"), real)


if __name__ == "__main__":
    unittest.main()
