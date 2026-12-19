"""M-A3-09 — la huella real de P80 (repetibilidad): nueve fichas con K variado, un exento, huellas medidas y presupuesto; P80 sigue exigiendo tres.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: H-A3-09 de la auditoría del motor: `HUELLA_REAL` eran tres territorios pequeños (Soria K=1, Álava K=3, Melilla K=25) y no había
  comparación entre pilas. Las fichas y la propuesta de lista ampliada viven en `motor/herramientas/bateria_motor.py` (HUELLA_REAL_FICHAS,
  HUELLA_REAL_PROPUESTA, PILAS, PRESUPUESTO_HUELLA_REAL); este módulo las juzga SIN ejecutar el motor real. Lo que P80 EXIGE (HUELLA_REAL) no
  cambia: son las tres que ejecuta el workflow vigente; pasar a la propuesta es una decisión del propietario (presupuesto y corte).
PRUEBAS: el K y la exención de cada ficha se contrastan con el contrato del territorio (`motor/territorios/<t>/config/<t>_2025.yaml`), que es
  otra fuente; los sha256 de la prueba de `huella-referencia` son literales calculados fuera de Python (`sha256sum`), no con la función que se
  prueba. Las huellas reales de M04, M05 y M06 de cada ficha las midió una persona con la herramienta y las contrastó con la comprobación de
  equivalencia del 18-12 (`hashes.csv`); aquí no se recalculan (necesitarían el motor y las fuentes nacionales).
"""
from __future__ import annotations

import contextlib
import copy
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import yaml

from herramientas import bateria_motor as b

ROOT = Path(__file__).resolve().parents[2]

# sha256 calculados con `printf … | sha256sum` (independientes de la herramienta)
H_M04 = "adaddf497de7c1fbd9f3601e46efb66d06c0875dd994b92bea45cac134e0355f"   # b'{"semillas":1}\n'
H_M05 = "9abaaddd2c31e4e4df83afb5ff8795aeffde62141c2a9dced73f0eac8b27d894"   # b'{"distritos":2}\n'
H_M06 = "531fa67b7b3b6aa47c37610052ae2fdaff2c328036e158da978021c3530b1e81"   # b'seccion,distrito\n01001,0\n'


def _contrato(t: str) -> dict:
    return yaml.safe_load((ROOT / "motor/territorios" / t / "config" / f"{t}_2025.yaml").read_text(encoding="utf-8"))


def _hallar(o, clave):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == clave:
                yield v
            yield from _hallar(v, clave)
    elif isinstance(o, list):
        for v in o:
            yield from _hallar(v, clave)


class ListaDeclarada(unittest.TestCase):
    def test_la_lista_declarada_cumple_el_criterio(self):
        self.assertEqual(b.validar_huella_real(), [])

    def test_son_al_menos_ocho_con_huella_medida_y_p80_exige_hoy_las_tres_de_t194(self):
        medidas = [f["t"] for f in b.HUELLA_REAL_FICHAS if not f.get("sin_referencia")]
        self.assertGreaterEqual(len(medidas), 8)
        self.assertEqual(("nac42", "nac01", "aut19"), b.HUELLA_REAL)  # lo que ejecuta el workflow vigente: M-A3-09 no lo cambia
        self.assertEqual(len(set(b.HUELLA_REAL_PROPUESTA)), len(b.HUELLA_REAL_PROPUESTA))
        self.assertGreaterEqual(len(b.HUELLA_REAL_PROPUESTA), 5)  # lo que cabe en el presupuesto propuesto
        self.assertLessEqual(set(b.HUELLA_REAL), set(b.HUELLA_REAL_PROPUESTA))  # la propuesta amplía, no sustituye
        self.assertTrue(set(b.HUELLA_REAL_PROPUESTA) <= {f["t"] for f in b.HUELLA_REAL_FICHAS})

    def test_k_y_exencion_de_cada_ficha_son_los_del_contrato(self):
        for f in b.HUELLA_REAL_FICHAS:
            c = _contrato(f["t"])
            self.assertEqual(c["territory_contract"]["k_districts"], f["k"], f["t"])
            exentos = [x for lista in _hallar(c, "population_floor_exempt_municipalities") for x in (lista or [])]
            exentos += [x for lista in _hallar(c, "population_floor_exempt_partitions") for x in (lista or [])]
            self.assertEqual(bool(exentos), f["exencion"], f["t"])

    def test_k_variado_y_con_exentos(self):
        ks = {f["k"] for f in b.HUELLA_REAL_FICHAS}
        self.assertIn(1, ks)
        self.assertGreaterEqual(max(ks), 10)
        self.assertGreaterEqual(len(ks), 5)
        self.assertTrue({"nac11", "nac30"} & {f["t"] for f in b.HUELLA_REAL_FICHAS if f["exencion"]})  # Cádiz o Murcia

    def test_cada_ficha_trae_motivo_y_comando_de_reproduccion(self):
        for f in b.HUELLA_REAL_FICHAS:
            self.assertGreaterEqual(len(f["motivo"].split()), 3, f["t"])
            self.assertIn("bateria_motor.py", f["comando"], f["t"])
            self.assertIn(f["t"], f["comando"], f["t"])
            if not f.get("sin_referencia"):
                self.assertIn("motor " + f["t"], f["comando"], f["t"])  # el comando que deja las huellas y el que las compara
                self.assertIn("huella-referencia " + f["t"], f["comando"], f["t"])

    def test_el_unico_sin_referencia_es_melilla_autonomica_y_dice_por_que(self):
        sin = {f["t"]: f["sin_referencia"] for f in b.HUELLA_REAL_FICHAS if f.get("sin_referencia")}
        self.assertEqual(set(sin), {"aut19"})
        self.assertIn("seccionado 2023/2024", sin["aut19"])

    def test_las_huellas_son_sha256_y_ninguna_se_repite(self):
        todas = [f[x] for f in b.HUELLA_REAL_FICHAS if not f.get("sin_referencia") for x in ("m04", "m05", "m06")]
        self.assertEqual(len(todas), 3 * len([f for f in b.HUELLA_REAL_FICHAS if not f.get("sin_referencia")]))
        self.assertEqual(len(set(todas)), len(todas))
        self.assertTrue(all(len(h) == 64 and set(h) <= set("0123456789abcdef") for h in todas))

    def test_presupuesto_declarado_y_coste_medido_dentro_de_el(self):
        p = b.PRESUPUESTO_HUELLA_REAL
        self.assertLessEqual(p["total_s"], 600)  # la P80 ampliada no pasa de 10 min de comprobación de huella
        costes = [f["coste_s"]["competicion"] for f in b.HUELLA_REAL_FICHAS if f["t"] in b.HUELLA_REAL_PROPUESTA and not f.get("sin_referencia")]
        self.assertGreaterEqual(len(costes), 4)
        self.assertTrue(all(c <= p["por_territorio_s"] for c in costes))
        self.assertLessEqual(sum(costes), p["total_s"])

    def test_el_corte_deja_fuera_las_que_no_caben_y_dice_por_que(self):
        cortadas = [f for f in b.HUELLA_REAL_FICHAS if not f.get("p80", True)]
        self.assertTrue(cortadas)  # con las mediciones de M-A3-09 no caben ocho en 600 s
        for f in cortadas:
            self.assertNotIn(f["t"], b.HUELLA_REAL)
            self.assertNotIn(f["t"], b.HUELLA_REAL_PROPUESTA)
            self.assertGreaterEqual(len(f["corte"].split()), 3, f["t"])
            self.assertIn("m06", f)  # sigue siendo reproducible en local con `huella-referencia`
        self.assertEqual(len(b.HUELLA_REAL_PROPUESTA) + len(cortadas), len(b.HUELLA_REAL_FICHAS))

    def test_la_segunda_pila_exige_m04_y_declara_donde_m05_corre_y_donde_falla_cerrado(self):
        s = b.PILAS["siguiente"]
        self.assertEqual((s["fases"], s["si_corre"]), (("m04",), ("m05", "m06")))
        self.assertEqual((b.PILAS["lock"]["fases"], b.PILAS["lock"]["si_corre"]), (("m04", "m05", "m06"), ()))
        ids = {f["t"] for f in b.HUELLA_REAL_FICHAS}
        for clave in ("m04_igual_medido_en", "m05_m06_iguales_medidos_en", "m05_falla_cerrado_en"):
            self.assertTrue(set(s[clave]) <= ids, clave)
        self.assertGreaterEqual(len(s["m04_igual_medido_en"]), 5)
        self.assertFalse(set(s["m05_m06_iguales_medidos_en"]) & set(s["m05_falla_cerrado_en"]))
        # M04 se midió igual en todo territorio donde M05 corre o falla
        self.assertLessEqual(set(s["m05_m06_iguales_medidos_en"]) | set(s["m05_falla_cerrado_en"]), set(s["m04_igual_medido_en"]))


class ElCriterioFallaCuando(unittest.TestCase):
    """La lista incumple el criterio: sin huella, huella repetida, sin motivo ni comando, sin exento, K plano o fuera de presupuesto."""

    def setUp(self):
        self.f = [copy.deepcopy(x) for x in b.HUELLA_REAL_FICHAS]
        self.medidas = [x for x in self.f if not x.get("sin_referencia")]

    def test_territorio_sin_huella(self):
        del self.medidas[2]["m05"]
        mal = b.validar_huella_real(self.f)
        self.assertEqual([m for m in mal if "sin huella m05" in m], [f"{self.medidas[2]['t']}: sin huella m05"])

    def test_huella_mal_formada_cuenta_como_sin_huella(self):
        self.medidas[0]["m04"] = self.medidas[0]["m04"][:63]
        self.assertTrue(any("sin huella m04" in m for m in b.validar_huella_real(self.f)))
        self.medidas[0]["m04"] = None
        self.assertTrue(any("sin huella m04" in m for m in b.validar_huella_real(self.f)))

    def test_huella_duplicada_entre_territorios(self):
        self.medidas[1]["m06"] = self.medidas[0]["m06"]
        mal = [m for m in b.validar_huella_real(self.f) if "huella duplicada" in m]
        self.assertEqual(len(mal), 1)
        self.assertIn(f"{self.medidas[0]['t']}.m06", mal[0])
        self.assertIn(f"{self.medidas[1]['t']}.m06", mal[0])

    def test_huella_duplicada_entre_fases_de_un_territorio(self):
        self.medidas[3]["m05"] = self.medidas[3]["m04"]
        self.assertTrue(any("huella duplicada" in m for m in b.validar_huella_real(self.f)))

    def test_territorio_repetido_en_la_lista(self):
        self.f.append(copy.deepcopy(self.f[0]))
        self.assertTrue(any("territorio repetido" in m for m in b.validar_huella_real(self.f)))

    def test_sin_motivo_o_sin_comando(self):
        self.medidas[0]["motivo"] = ""
        self.medidas[1]["comando"] = "python otra_cosa.py"
        mal = b.validar_huella_real(self.f)
        self.assertIn(f"{self.medidas[0]['t']}: sin motivo", mal)
        self.assertTrue(any(m.startswith(f"{self.medidas[1]['t']}: sin comando") for m in mal))

    def test_fuera_de_p80_sin_corte(self):
        self.medidas[3].update(p80=False, corte="")
        self.assertIn(f"{self.medidas[3]['t']}: fuera de P80 sin `corte` que lo explique", b.validar_huella_real(self.f))

    def test_un_corte_que_deja_pocos_o_sin_exento_o_sin_k_alto(self):
        for x in self.medidas[3:]:
            x.update(p80=False, corte="no cabe en el presupuesto")
        self.assertTrue(any(m.startswith("el corte deja") for m in b.validar_huella_real(self.f)))
        self.f = [copy.deepcopy(x) for x in b.HUELLA_REAL_FICHAS]
        for x in self.f:
            if x["exencion"]:
                x.update(p80=False, corte="no cabe en el presupuesto")
        self.assertTrue(any(m.startswith("el corte deja") for m in b.validar_huella_real(self.f)))

    def test_sin_referencia_exige_motivo(self):
        aut = next(x for x in self.f if x.get("sin_referencia"))
        aut["sin_referencia"] = "no"
        self.assertTrue(any("`sin_referencia` sin motivo" in m for m in b.validar_huella_real(self.f)))

    def test_menos_de_ocho_con_huella_medida(self):
        self.assertTrue(any("mínimo 8" in m for m in b.validar_huella_real(self.f[:5])))

    def test_sin_territorio_con_exencion(self):
        for x in self.f:
            x["exencion"] = False
        self.assertIn("ningún territorio con exención de suelo", b.validar_huella_real(self.f))

    def test_k_plano(self):
        for x in self.f:
            x["k"] = 3
        self.assertTrue(any(m.startswith("K poco variado") for m in b.validar_huella_real(self.f)))

    def test_sin_k_uno_o_sin_k_alto(self):
        for x in self.f:
            x["k"] = min(x["k"], 9) if x["k"] != 1 else 2
        self.assertTrue(any(m.startswith("K poco variado") for m in b.validar_huella_real(self.f)))

    def test_coste_fuera_de_presupuesto(self):
        self.medidas[0]["coste_s"]["competicion"] = b.PRESUPUESTO_HUELLA_REAL["por_territorio_s"] + 1
        mal = b.validar_huella_real(self.f)
        self.assertTrue(any(m.startswith(f"{self.medidas[0]['t']}: la competición cuesta") for m in mal))
        for x in self.medidas:
            x["coste_s"]["competicion"] = b.PRESUPUESTO_HUELLA_REAL["total_s"] / 2  # cada una cabe sola solo si el tope por territorio lo permite
        self.assertTrue(any("supera el presupuesto total" in m for m in b.validar_huella_real(self.f)))

    def test_sin_coste_medido(self):
        self.medidas[0]["coste_s"]["competicion"] = None
        self.assertTrue(any("sin coste medido" in m for m in b.validar_huella_real(self.f)))

    def test_pila_siguiente_con_territorio_que_no_esta(self):
        pilas = copy.deepcopy(b.PILAS)
        pilas["siguiente"]["m04_igual_medido_en"] = (*pilas["siguiente"]["m04_igual_medido_en"], "nac99")
        with mock.patch.object(b, "PILAS", pilas):
            self.assertTrue(any("nac99" in m for m in b.validar_huella_real(self.f)))


class CriterioDeAceptacion(unittest.TestCase):
    """`aceptacion` pide las huellas de HUELLA_REAL (hoy las tres del workflow vigente) y rechaza dos territorios con la misma huella."""

    @staticmethod
    def _filas(ts):
        return [{"territorio": t, "estado": "VALIDO", "frente_al_canonico": "empata"} for t in ts]

    @staticmethod
    def _cadenas(ts):
        return {t: {"candidatos": 4, "exhaustivo": True, "cadenas": 2, "evaluables": 2, "fallos_generador": 0,
                    "no_evaluados": [], "invalidas_sin_motivo": []} for t in ts}

    def _criterio(self, ts, huellas, esperados=None):
        esperados = list(ts) if esperados is None else esperados
        return b.criterio_aceptacion(self._filas(esperados), huellas, esperados, self._cadenas(esperados), 2, {t: {"estado": "OK"} for t in esperados})

    def test_con_la_huella_de_todos_hay_aceptacion(self):
        ts = list(b.HUELLA_REAL)
        r = self._criterio(ts, {t: {"igual": True, "huella_1": "h-" + t} for t in ts})
        self.assertTrue(r["aceptacion"])
        self.assertFalse(r["parcial"])
        self.assertEqual(r["huella_real_duplicada"], [])

    def test_los_71_perfectos_con_las_tres_huellas_que_ejecuta_el_workflow_vigente_son_aceptacion(self):
        """Regresión de la revisión R9: con la lista de cinco, 71 territorios perfectos y las tres huellas del workflow daban NO (`huella_real_mal` = nac09 y nac11)."""
        todos = list(b.territorios())
        self.assertEqual(len(todos), 71)
        r = self._criterio(todos, {t: {"igual": True, "huella_1": "h-" + t} for t in ("nac42", "nac01", "aut19")})
        self.assertEqual(r["huella_real_mal"], [])
        self.assertTrue(r["aceptacion"])
        self.assertFalse(r["parcial"])

    def test_falta_la_huella_de_un_territorio_de_la_lista(self):
        ts = list(b.HUELLA_REAL)
        hu = {t: {"igual": True, "huella_1": "h-" + t} for t in ts[:-1]}
        r = self._criterio(ts, hu)
        self.assertEqual(r["huella_real_mal"], [ts[-1]])
        self.assertFalse(r["aceptacion"])

    def test_si_se_adopta_la_propuesta_hacen_falta_las_cinco(self):
        """Adoptar HUELLA_REAL_PROPUESTA (decisión del propietario) endurece el criterio: con solo las tres de hoy ya no hay aceptación."""
        propuesta = tuple(b.HUELLA_REAL_PROPUESTA)
        with mock.patch.object(b, "HUELLA_REAL", propuesta):
            solo_tres = self._criterio(list(propuesta), {t: {"igual": True, "huella_1": "h-" + t} for t in ("nac42", "nac01", "aut19")})
            self.assertEqual(sorted(solo_tres["huella_real_mal"]), sorted(set(propuesta) - {"nac42", "nac01", "aut19"}))
            self.assertFalse(solo_tres["aceptacion"])
            todas = self._criterio(list(propuesta), {t: {"igual": True, "huella_1": "h-" + t} for t in propuesta})
            self.assertTrue(todas["aceptacion"])

    def test_dos_territorios_con_la_misma_huella_no_son_repetibilidad(self):
        ts = list(b.HUELLA_REAL)
        hu = {t: {"igual": True, "huella_1": "h-" + t} for t in ts}
        hu[ts[1]]["huella_1"] = hu[ts[0]]["huella_1"]
        r = self._criterio(ts, hu)
        self.assertEqual(r["huella_real_duplicada"], sorted(ts[:2]))
        self.assertFalse(r["aceptacion"])

    def test_aceptacion_sale_1_con_huella_repetida_y_lo_dice(self):
        ts = list(b.HUELLA_REAL)
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            for t in ts:
                (out / "competicion" / t).mkdir(parents=True)
                (out / "competicion" / t / "HUELLA_REAL.json").write_text(
                    json.dumps({"territorio": t, "huella_1": "x", "huella_2": "x", "igual": True}), encoding="utf-8")
            buf = io.StringIO()
            with mock.patch.object(b, "cadenas_de", return_value=self._cadenas(["a"])["a"]), contextlib.redirect_stdout(buf):
                rc = b.main(["aceptacion", "--out", d, "--cadenas", "2", *ts])
            self.assertEqual(rc, 1)
            self.assertIn("huella repetida entre territorios", buf.getvalue())
            self.assertTrue(json.loads((out / "ACEPTACION.json").read_text())["huella_real_duplicada"])


class ListaParaLaMatrizDeP80(unittest.TestCase):
    def _lista(self, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(b.main(["lista", *args]), 0)
        return json.loads(buf.getvalue())

    def test_con_huella_marca_los_territorios_de_la_lista(self):
        self.assertEqual(self._lista("--con-huella", "nac42", "nac05"),
                         {"include": [{"t": "nac42", "huella": True}, {"t": "nac05", "huella": False}]})

    def test_sin_la_bandera_la_salida_no_cambia(self):
        self.assertEqual(self._lista("nac42", "nac05"), {"include": [{"t": "nac42"}, {"t": "nac05"}]})

    def test_los_71_marcan_exactamente_la_lista(self):
        include = self._lista("--con-huella")["include"]
        self.assertEqual(len(include), 71)
        self.assertEqual(sorted(x["t"] for x in include if x["huella"]), sorted(b.HUELLA_REAL))


class HuellaDeReferencia(unittest.TestCase):
    """`huella-referencia`: compara el contenido de M04, M05 y M06 de la caché con su ficha (sin motor: caché sintética)."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.cache = Path(self._td.name)
        with zipfile.ZipFile(self.cache / "nacX_2025_m04_semillas.geojson.zip", "w") as z:
            z.writestr("nacX_2025_m04_semillas.geojson", b'{"semillas":1}\n')
        with zipfile.ZipFile(self.cache / "nacX_2025_m05_distritos_optimizados.geojson.zip", "w") as z:
            z.writestr("out.geojson", b'{"distritos":2}\n')
        (self.cache / "nacX_2025_m06_composicion_distritos.csv").write_bytes(b"seccion,distrito\n01001,0\n")
        ficha = {"t": "nacX", "m04": H_M04, "m05": H_M05, "m06": H_M06}
        self._p = [mock.patch.object(b, "_cache", return_value=self.cache), mock.patch.object(b, "HUELLA_REAL_FICHAS", (ficha,))]
        for p in self._p:
            p.start()

    def tearDown(self):
        for p in self._p:
            p.stop()
        self._td.cleanup()

    def _ejecutar(self, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = b.main(["huella-referencia", "nacX", *args])
        return rc, buf.getvalue()

    def test_huellas_de_contenido_son_las_del_contenido_no_las_del_zip(self):
        self.assertEqual(b.huellas_de_contenido("nacX"), {"m04": H_M04, "m05": H_M05, "m06": H_M06})

    def test_igual_sale_0(self):
        rc, salida = self._ejecutar()
        self.assertEqual(rc, 0, salida)
        self.assertTrue(all(v["igual"] for v in json.loads(salida)["fases"].values()))

    def test_el_zip_con_otra_fecha_no_cambia_la_huella(self):
        with zipfile.ZipFile(self.cache / "nacX_2025_m04_semillas.geojson.zip", "w") as z:
            z.writestr(zipfile.ZipInfo("nacX_2025_m04_semillas.geojson", (2030, 1, 1, 0, 0, 0)), b'{"semillas":1}\n')
        self.assertEqual(self._ejecutar()[0], 0)

    def test_un_byte_distinto_en_m06_sale_1(self):
        (self.cache / "nacX_2025_m06_composicion_distritos.csv").write_bytes(b"seccion,distrito\n01001,1\n")
        rc, salida = self._ejecutar()
        self.assertEqual(rc, 1)
        fases = json.loads(salida)["fases"]
        self.assertEqual({k for k, v in fases.items() if not v["igual"]}, {"m06"})

    def test_fase_ausente_sale_1(self):
        (self.cache / "nacX_2025_m05_distritos_optimizados.geojson.zip").unlink()
        rc, salida = self._ejecutar()
        self.assertEqual(rc, 1)
        self.assertIsNone(json.loads(salida)["fases"]["m05"]["obtenida"])

    def test_pila_siguiente_exige_m04_y_compara_m05_y_m06_si_existen(self):
        (self.cache / "nacX_2025_m05_distritos_optimizados.geojson.zip").unlink()  # M05 falla cerrado con pandas 3 en algunos territorios
        rc, salida = self._ejecutar("--pila", "siguiente")
        self.assertEqual(rc, 0, salida)
        self.assertEqual(list(json.loads(salida)["fases"]), ["m04", "m06"])
        (self.cache / "nacX_2025_m06_composicion_distritos.csv").unlink()
        rc, salida = self._ejecutar("--pila", "siguiente")
        self.assertEqual((rc, list(json.loads(salida)["fases"])), (0, ["m04"]))

    def test_pila_siguiente_con_m05_que_sale_distinto_sale_1(self):
        with zipfile.ZipFile(self.cache / "nacX_2025_m05_distritos_optimizados.geojson.zip", "w") as z:
            z.writestr("out.geojson", b'{"distritos":3}\n')
        rc, salida = self._ejecutar("--pila", "siguiente")
        self.assertEqual(rc, 1)
        self.assertEqual({k for k, v in json.loads(salida)["fases"].items() if not v["igual"]}, {"m05"})

    def test_pila_siguiente_sin_m04_sale_1(self):
        (self.cache / "nacX_2025_m04_semillas.geojson.zip").unlink()
        self.assertEqual(self._ejecutar("--pila", "siguiente")[0], 1)

    def test_territorio_fuera_de_la_lista_o_sin_referencia_sale_2(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(b.main(["huella-referencia", "nac05"]), 2)
            ficha = {"t": "autY", "sin_referencia": "no se mide en local"}
            with mock.patch.object(b, "HUELLA_REAL_FICHAS", (ficha,)):
                self.assertEqual(b.main(["huella-referencia", "autY"]), 2)


if __name__ == "__main__":
    unittest.main()
