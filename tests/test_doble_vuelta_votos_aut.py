"""T-426: votos por distrito de las autonómicas vigentes (aut03 por municipio, aut14 por sección) en el formato de T-427."""
import csv
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import doble_vuelta_votos_aut as d  # noqa: E402

DV = ROOT / "datos/resultados/doble_vuelta_autonomicas"


class MayorResto(unittest.TestCase):
    def test_suma_exacta(self):
        self.assertEqual(d.mayor_resto({"a": 25.25, "b": 75.75}), {"a": 25, "b": 76})
        self.assertEqual(sum(d.mayor_resto({"a": 1 / 3, "b": 1 / 3, "c": 1 / 3}).values()), 1)


class Cuadre(unittest.TestCase):
    def _comp(self, raiz: Path):
        (raiz / "motor/datos/composicion/runs").mkdir(parents=True)
        (raiz / "motor/datos/composicion/runs/autXX_1.csv").write_text(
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


CITA = "no constarán datos procedentes del C.E.R.A."


class ManifestComunidadRegla(unittest.TestCase):
    """T-699b (D-266): un único cálculo de `ok` para toda comunidad: D-17 sobre lo geolocalizable sin CERA, con total oficial verificado contra
    su fichero y sha256, y CERA con las 4 condiciones de D-274 (fichero de exclusión verificado)."""

    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.raiz = Path(self._t.name)
        (self.raiz / "f").mkdir()
        self._escribir("f/total.csv", b"total oficial")
        self._escribir("f/acta.txt", ("acta: " + CITA).encode("utf-8"))

    def tearDown(self):
        self._t.cleanup()

    def _escribir(self, ruta, datos):
        (self.raiz / ruta).write_bytes(datos)
        return hashlib.sha256(datos).hexdigest()

    def _eleccion(self, entrada=100000, salida=None, cera=1000, otros=0, total="auto", evidencia=True, **extra):
        salida = entrada if salida is None else salida
        c = {"ok": True, "votos_entrada": entrada, "votos_salida": salida, "distritos": 10,
             "fuera_de_distritos": {k: v for k, v in (("cera_votos_a_candidaturas_excluidos", cera), ("otros_votos", otros)) if v}}
        if total is not None:
            c["total_oficial"] = entrada + otros + cera if total == "auto" else total
            c["total_oficial_fuente"] = {"fichero": "f/total.csv", "sha256": hashlib.sha256(b"total oficial").hexdigest()}
        if evidencia:
            c["cera_oficial"] = {"censo": 5000, "votantes": 1000, "participacion": 0.2, "participacion_mesas": 0.6, "blancos": 0, "nulos": 0,
                                 "exclusion": {"fichero": "f/acta.txt", "sha256": hashlib.sha256(("acta: " + CITA).encode("utf-8")).hexdigest(), "cita": CITA}}
        c.update(extra)
        return {"schema": "ddd.doble-vuelta-votos-aut/1.0", "eleccion": "202305", "nivel": "seccion", "aproximado_en_distrito": False, "cuadre": c}

    def _ev(self, m):
        return d.evaluar_eleccion(m, self.raiz)

    def test_positivo_cera_con_las_cuatro_condiciones(self):
        e = self._ev(self._eleccion())
        self.assertTrue(e["ok"], e.get("motivo"))
        self.assertEqual((e["defecto_frente_total"], e["cera"]["votos"], e["total_oficial"]), (0.0, 1000, 101000))
        self.assertTrue(e["cera"]["aceptado"])

    def test_excepcion_cera_acepta_solo_la_falta_de_evidencia(self):
        exc = {"condiciones": ["no_negativo", "participacion_menor_que_mesas", "exclusion_documentada"], "referencia": "decisión del propietario"}
        m = self._eleccion(evidencia=False)
        e = self._ev(m)
        self.assertFalse(e["ok"])  # la misma falta en otra comunidad, sin excepción, sigue rechazada
        self.assertIn("participacion_menor_que_mesas", e["motivo"])
        m["cuadre"]["excepcion_cera"] = exc
        e = self._ev(m)
        self.assertTrue(e["ok"], e.get("motivo"))
        self.assertTrue(e["cera"]["aceptado"])
        self.assertFalse(any(e["cera"]["condiciones"][k] for k in exc["condiciones"]))

    def test_excepcion_cera_no_salva_el_tope_del_2_por_ciento_ni_otros_defectos(self):
        exc = {"condiciones": ["no_negativo", "participacion_menor_que_mesas", "exclusion_documentada"], "referencia": "decisión del propietario"}
        m = self._eleccion(cera=3000, evidencia=False, excepcion_cera=exc)  # 3 000 / 103 000 = 2,9 %
        e = self._ev(m)
        self.assertFalse(e["ok"])
        self.assertIn("hasta_2_por_ciento", e["motivo"])
        e = self._ev(self._eleccion(otros=1000, evidencia=False, excepcion_cera=exc))  # otros_votos al 1 % > D-17
        self.assertFalse(e["ok"])
        self.assertIn("supera D-17", e["motivo"])

    def test_excepcion_cera_mal_formada_es_error(self):
        for x in ({"condiciones": ["no_negativo"]}, {"condiciones": ["no_negativo"], "referencia": " "}, {"condiciones": [], "referencia": "r"},
                  {"condiciones": ["hasta_2_por_ciento"], "referencia": "r"}, "si"):
            with self.subTest(x):
                with self.assertRaises(ValueError):
                    self._ev(self._eleccion(evidencia=False, excepcion_cera=x))

    def test_positivo_sin_cera_no_exige_evidencia_del_cera(self):
        self.assertTrue(self._ev(self._eleccion(cera=0, evidencia=False))["ok"])

    def test_negativo_sin_total_oficial_independiente(self):
        e = self._ev(self._eleccion(total=None))
        self.assertFalse(e["ok"])
        self.assertIsNone(e["defecto_frente_total"])
        self.assertIn("sin total oficial independiente", e["motivo"])

    def test_negativo_fichero_del_total_con_otro_sha256(self):
        m = self._eleccion()
        m["cuadre"]["total_oficial_fuente"]["sha256"] = "0" * 64
        self.assertIn("sin total oficial independiente", self._ev(m)["motivo"])

    def test_negativo_fichero_del_total_inexistente(self):
        m = self._eleccion()
        m["cuadre"]["total_oficial_fuente"]["fichero"] = "f/no_existe.csv"
        self.assertFalse(self._ev(m)["ok"])

    def test_negativo_cera_sobre_el_2_por_ciento(self):
        e = self._ev(self._eleccion(cera=2600))  # 2600 / 102600 = 2,53 %
        self.assertFalse(e["ok"])
        self.assertIn("hasta_2_por_ciento", e["motivo"])

    def test_cera_justo_en_el_2_por_ciento_pasa(self):
        self.assertTrue(self._ev(self._eleccion(entrada=98000, cera=2000))["ok"])  # 2000 / 100000

    def test_negativo_participacion_del_cera_no_menor(self):
        m = self._eleccion()
        m["cuadre"]["cera_oficial"]["participacion"] = 0.6
        e = self._ev(m)
        self.assertFalse(e["ok"])
        self.assertIn("participacion_menor_que_mesas", e["motivo"])

    def test_negativo_exclusion_con_fichero_alterado(self):
        self._escribir("f/acta.txt", b"otro contenido")  # el sha256 declarado ya no coincide
        e = self._ev(self._eleccion())
        self.assertFalse(e["ok"])
        self.assertIn("exclusion_documentada", e["motivo"])

    def test_negativo_exclusion_sin_la_cita(self):
        sha = self._escribir("f/acta.txt", b"acta sin la frase")
        m = self._eleccion()
        m["cuadre"]["cera_oficial"]["exclusion"]["sha256"] = sha
        self.assertIn("exclusion_documentada", self._ev(m)["motivo"])

    def test_negativo_sin_evidencia_del_cera(self):
        e = self._ev(self._eleccion(evidencia=False))
        self.assertFalse(e["ok"])
        self.assertFalse(e["cera"]["aceptado"])

    def test_negativo_defecto_geolocalizable_sobre_d17(self):
        e = self._ev(self._eleccion(entrada=99400, total=101000))  # (100000 − 99400) / 100000 = 0,6 %
        self.assertEqual(e["defecto_frente_total"], 0.006)
        self.assertFalse(e["ok"])
        self.assertIn("D-17", e["motivo"])

    def test_defecto_dentro_de_d17_pasa(self):
        e = self._ev(self._eleccion(entrada=99600, total=101000))  # 0,4 %
        self.assertEqual(e["defecto_frente_total"], 0.004)
        self.assertTrue(e["ok"])

    def test_otros_votos_cuentan_para_d17(self):
        # 1 % de candidaturas sin desglosar: el MANIFEST las declara, pero D-17 las cuenta (solo el CERA queda exento)
        e = self._ev(self._eleccion(entrada=99000, otros=1000, cera=1000))
        self.assertEqual(e["no_geolocalizado_frente_fuente"], 0.01)
        self.assertFalse(e["ok"])
        self.assertIn("D-17", e["motivo"])

    def test_cera_fuera_del_denominador_de_d17(self):
        # T-645 dividía el CERA entre el total con CERA (1,3 % en Asturias); D-266 mide lo geolocalizable frente al total sin CERA
        e = self._ev(self._eleccion(entrada=520466, cera=7034))
        self.assertEqual(e["defecto_frente_total"], 0.0)
        self.assertEqual(e["cera"]["sobre_total_oficial"], round(7034 / 527500, 6))

    def test_negativo_perdida_sobre_d17(self):
        e = self._ev(self._eleccion(entrada=100000, salida=99000))
        self.assertFalse(e["ok"])
        self.assertIn("pérdida", e["motivo"])

    def test_negativo_clave_ajena_en_fuera_de_distritos(self):
        m = self._eleccion()
        m["cuadre"]["fuera_de_distritos"]["votos_misterio"] = 5
        with self.assertRaises(ValueError):
            self._ev(m)

    def test_negativo_cera_declarado_dos_veces(self):
        m = self._eleccion()
        m["cuadre"]["fuera_de_distritos"]["votos_ausentes_no_repartidos"] = {"PP": 1}
        with self.assertRaises(ValueError):
            self._ev(m)

    def test_negativo_referencia_que_no_cuadra(self):
        m = self._eleccion(otros=50)
        m["cuadre"]["fuera_de_distritos"]["votos_a_candidaturas"] = 100049  # debería ser 100050
        with self.assertRaises(ValueError):
            self._ev(m)

    def test_esquema_ajeno_se_rechaza(self):
        (self.raiz / "c/202305").mkdir(parents=True)
        (self.raiz / "c/202305/MANIFEST.json").write_text('{"schema": "ddd.reagregacion-autonomicas/1.0", "eleccion": "202305"}', encoding="utf-8")
        with self.assertRaises(ValueError):
            d.manifest_comunidad(self.raiz / "c", self.raiz)


class ManifestComunidadDatos(unittest.TestCase):
    """Las cinco comunidades con doble vuelta. Los valores esperados salen de los ficheros oficiales (SADEI 190426, CREM sec54), no de las sumas del MANIFEST."""

    def _e(self, aut, raiz=ROOT):
        return d.manifest_comunidad(raiz / "datos/resultados/doble_vuelta_autonomicas" / aut, raiz)["elecciones"]["202305"]

    def _man(self, aut):
        import json
        return json.loads((DV / aut / "202305/MANIFEST.json").read_text(encoding="utf-8"))

    def test_aut03_cifras_del_fichero_de_sadei_y_excepcion_del_cera(self):
        import json
        sadei = ROOT / "datos/fuentes/sadei_asturias_2023/190426_votos_2023.csv"
        self.assertEqual(hashlib.sha256(sadei.read_bytes()).hexdigest(), self._man("aut03")["fuentes"]["fuente"]["sha256"])
        filas = {r[0]: r for r in csv.reader(sadei.read_text(encoding="latin-1").splitlines()) if r}
        total = int(filas["ASTURIAS"][1])
        ausentes = sum(int(filas[k][1]) for k in filas if k.startswith("Residentes ausentes"))
        self.assertEqual((total, ausentes), (527500, 7034))
        e = self._e("aut03")
        self.assertEqual(e["cera"]["votos"], ausentes)
        self.assertEqual(self._man("aut03")["cuadre"]["votos_entrada"], total - ausentes)
        # T-736: el MANIFEST lleva el total oficial con la fuente y el sha256 de SADEI (valores literales, no recalculados)
        c = self._man("aut03")["cuadre"]
        self.assertEqual(c["total_oficial"], 527500)
        self.assertEqual(c["total_oficial_fuente"], {"fichero": "datos/fuentes/sadei_asturias_2023/190426_votos_2023.csv",
                                                      "sha256": "197045e10fe0d2ada7170054371673340690d36846d85cb5b8b047226f248f06"})
        self.assertEqual(e["total_oficial"], 527500)
        self.assertEqual((e["defecto_frente_total"], e["cera"]["sobre_total_oficial"]), (0.0, 0.013335))  # 1,33 % es el peso del CERA, informativo
        self.assertTrue(e["cera"]["condiciones"]["hasta_2_por_ciento"])
        # T-736: decisión del propietario 05-12 (aceptar Asturias sin la evidencia del CERA): excepción acotada a las condiciones de evidencia
        self.assertTrue(e["ok"], e.get("motivo"))
        self.assertNotIn("motivo", e)
        self.assertEqual(e["cera"]["excepcion"]["condiciones_exceptuadas_usadas"], ["exclusion_documentada", "no_negativo", "participacion_menor_que_mesas"])
        self.assertIn("decisión del propietario 05-12", e["cera"]["excepcion"]["referencia"])
        self.assertFalse(e["cera"]["condiciones"]["participacion_menor_que_mesas"])  # la condición sigue sin cumplirse: solo se exceptúa
        self.assertEqual(json.loads((DV / "aut03/MANIFEST.json").read_text(encoding="utf-8"))["elecciones"]["202305"]["ok"], True)
        sin = self._man("aut03")
        del sin["cuadre"]["excepcion_cera"]  # la misma aut03 sin excepción sigue fallando
        e2 = d.evaluar_eleccion(sin, ROOT)
        self.assertFalse(e2["ok"])
        self.assertIn("participacion_menor_que_mesas", e2["motivo"])

    def test_aut14_total_oficial_de_la_fila_del_crem_y_apartada(self):
        man = self._man("aut14")
        sec54 = ROOT / "datos/fuentes/crem_murcia_2023/sec54.csv"
        self.assertEqual(hashlib.sha256(sec54.read_bytes()).hexdigest(), man["fuentes"]["sec54.csv"]["sha256"])
        fila = next(l for l in sec54.read_text(encoding="utf-8").splitlines() if l.strip().startswith("Región de Murcia"))
        self.assertIn("676554.0", fila)  # votos a candidaturas oficiales de la región
        c = man["cuadre"]["fuera_de_distritos"]
        self.assertEqual(man["cuadre"]["votos_entrada"] + c["otros_votos"] + c["cera_votos_a_candidaturas_excluidos"], 676554)
        e = self._e("aut14")
        self.assertEqual(e["fuera_de_distritos"], {"cera": 2558, "sin_desglosar": 14715})
        self.assertEqual(e["no_geolocalizado_frente_fuente"], round(14715 / 673996, 6))  # 2,18 % > 0,5 % (D-17, decisión del Planificador)
        self.assertIn("14715 votos declarados sin desglosar", e["motivo"])
        self.assertFalse(e["ok"])  # sin total independiente verificable en el MANIFEST; ya no sale el 51 % de T-645

    def test_aut08_apartada_sin_evidencia(self):
        e = self._e("aut08")
        self.assertFalse(e["ok"])
        self.assertEqual(e["cera"]["votos"], 2558)

    def test_ceuta_y_melilla_con_cera_derivado_y_ficheros_verificados(self):
        for aut, cera, total in (("aut18", 135, 33888), ("aut19", 211, 29359)):
            e = self._e(aut)
            self.assertTrue(e["ok"], (aut, e.get("motivo")))
            self.assertEqual((e["cera"]["votos"], e["total_oficial"], e["defecto_frente_total"]), (cera, total, 0.0))
            self.assertTrue(all(e["cera"]["condiciones"].values()))

    def _copia_aut19(self, t):
        import shutil
        raiz = Path(t)
        shutil.copytree(DV / "aut19", raiz / "datos/resultados/doble_vuelta_autonomicas/aut19")
        shutil.copytree(ROOT / "datos/fuentes/infoelectoral_asambleas_2023", raiz / "datos/fuentes/infoelectoral_asambleas_2023")
        return raiz

    def test_negativo_aut19_con_la_exclusion_rota(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = self._copia_aut19(t)
            doc = raiz / "datos/fuentes/infoelectoral_asambleas_2023/FICHEROS.doc"
            doc.write_bytes(doc.read_bytes() + b"x")  # sha256 distinto del b441f5f5… que declara el MANIFEST
            e = self._e("aut19", raiz)
            self.assertFalse(e["ok"])
            self.assertIn("exclusion_documentada", e["motivo"])

    def test_negativo_aut19_sin_el_fichero_de_exclusion(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = self._copia_aut19(t)
            (raiz / "datos/fuentes/infoelectoral_asambleas_2023/FICHEROS.doc").unlink()
            self.assertFalse(self._e("aut19", raiz)["ok"])

    def test_negativo_aut19_con_el_fichero_08_alterado(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = self._copia_aut19(t)
            f = raiz / "datos/fuentes/infoelectoral_asambleas_2023/08042305_18_19.DAT"
            f.write_bytes(f.read_bytes() + b"\n")
            self.assertIn("sin total oficial independiente", self._e("aut19", raiz)["motivo"])

    def test_negativo_aut19_con_cifras_oficiales_y_cera_sobre_el_2_por_ciento(self):
        import json
        with tempfile.TemporaryDirectory() as t:
            raiz = self._copia_aut19(t)
            f = raiz / "datos/resultados/doble_vuelta_autonomicas/aut19/202305/MANIFEST.json"
            m = json.loads(f.read_text(encoding="utf-8"))
            m["cuadre"]["fuera_de_distritos"]["cera_votos_a_candidaturas_excluidos"] = 700  # 700 / 29 359 = 2,38 % del total oficial
            f.write_text(json.dumps(m), encoding="utf-8")
            e = self._e("aut19", raiz)
            self.assertFalse(e["ok"])
            self.assertIn("hasta_2_por_ciento", e["motivo"])

    def test_reproducible_aut03(self):
        import json
        real = json.loads((DV / "aut03/MANIFEST.json").read_text(encoding="utf-8"))
        self.assertEqual(d.manifest_comunidad(DV / "aut03"), real)


if __name__ == "__main__":
    unittest.main()
