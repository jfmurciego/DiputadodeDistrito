"""Tabla de tiempos del motor (M-A3-18, M-A3-10): coherencia de la referencia versionada y alerta ×2 de `tiempos_motor.py`.

VERSIÓN: 1.0.0 · FECHA: 2026-12-18
ANTERIOR: — (nuevo; test, sin copia en archivo/legacy/)
CAMBIOS 1.0.0: la referencia (`documentacion/tiempos_motor_referencia.json`) se lee como DATO: su K y su nº de secciones se contrastan con el contrato
  de cada territorio (fuente independiente de la medición) y su tabla Markdown en `documentacion/TIEMPOS_MOTOR.md` con la que genera la herramienta.
  La alarma ×2 y el ajuste de tendencia se prueban con tiempos sintéticos de valor conocido: el test NO ejecuta el motor (la CI no mide tiempos).
"""
from __future__ import annotations

import json
import math
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor" / "herramientas"))
import tiempos_motor as tm  # noqa: E402

REFERENCIA = ROOT / "documentacion" / "tiempos_motor_referencia.json"
DOCUMENTO = ROOT / "documentacion" / "TIEMPOS_MOTOR.md"


def _contrato(t: str) -> str:
    return (ROOT / "motor" / "territorios" / t / "config" / f"{t}_2025.yaml").read_text(encoding="utf-8")


def _fixture_referencia() -> dict:
    """Referencia mínima de valor conocido: dos territorios con tiempos redondos."""
    return {"esquema": tm.ESQUEMA, "fecha": "2026-12-18", "equipo": "equipo de prueba", "metrica": "pared", "factor_alerta": 2.0, "margen_s": 1.0,
            "territorios": {"nac90": {"nombre": "", "secciones": 100, "K": 2, "tiempos": {"M01": 1.0, "M04": 10.0, "M05": 4.0, "M06": 0.1}},
                            "nac91": {"nombre": "", "secciones": 400, "K": 5, "tiempos": {"M04": 40.0, "M05": 8.0}}},
            "sinteticas": []}


def _medida(t: str, **tiempos: float) -> dict:
    return {t: {"estado": "OK", "validacion": "PASS", "secciones": 100, "K": 2, "tiempos": tiempos}}


def _escribir_bateria(carpeta: Path, t: str, tiempos: dict, entradas: dict | None = None, secciones: int = 100, k: int = 2) -> None:
    d = carpeta / "bateria" / "motor" / "7.4.4" / t
    d.mkdir(parents=True)
    (d / "RESULTADO.json").write_text(json.dumps({"territorio": t, "estado": "OK", "validacion": "PASS", "K": k, "tiempos": tiempos}), encoding="utf-8")
    (d / "VALIDACION.json").write_text(json.dumps({"sections": secciones, "districts_found": k}), encoding="utf-8")
    if entradas:
        e = carpeta / "bateria" / "entradas" / t
        e.mkdir(parents=True)
        (e / "ENTRADAS.json").write_text(json.dumps({"territorio": t, "tiempos": entradas}), encoding="utf-8")


class ReferenciaVersionada(unittest.TestCase):
    """La tabla medida en equipo real, leída como dato: coherente consigo misma, con el contrato y con el documento."""

    @classmethod
    def setUpClass(cls):
        cls.ref = json.loads(REFERENCIA.read_text(encoding="utf-8"))

    def test_cumple_el_esquema(self):
        tm.validar(self.ref)

    def test_al_menos_diez_territorios_con_tiempos_de_m04_m05_y_m06(self):
        terr = self.ref["territorios"]
        self.assertGreaterEqual(len(terr), 10)  # criterio de aceptación de M-A3-18: cota inferior, no una foto
        for t, d in terr.items():
            for paso in ("M04", "M05", "M06"):
                self.assertIn(paso, d["tiempos"], f"{t}: falta {paso}")

    def test_k_y_secciones_coinciden_con_el_contrato_del_territorio(self):
        for t, d in self.ref["territorios"].items():
            txt = _contrato(t)
            k = re.search(r"(?m)^  k_districts:\s*(\d+)\s*$", txt)
            n = re.search(r"(?m)^    target_section_count:\s*(\d+)\s*$", txt)
            self.assertIsNotNone(k, f"{t}: el contrato no declara k_districts")
            self.assertEqual(d["K"], int(k.group(1)), f"{t}: K de la tabla distinto del contrato")
            self.assertIsNotNone(n, f"{t}: el contrato no declara target_section_count")
            self.assertEqual(d["secciones"], int(n.group(1)), f"{t}: secciones de la tabla distintas del contrato")

    def test_el_documento_contiene_la_tabla_que_genera_la_herramienta(self):
        doc = DOCUMENTO.read_text(encoding="utf-8")
        self.assertIn(tm.MARCA_INICIO, doc)
        self.assertIn(tm.MARCA_FIN, doc)
        bloque = doc.split(tm.MARCA_INICIO, 1)[1].split(tm.MARCA_FIN, 1)[0].strip()
        self.assertEqual(bloque, tm.tabla_md(self.ref), "TIEMPOS_MOTOR.md y tiempos_motor_referencia.json se han separado: regenera con `tiempos_motor.py tabla`")

    def test_las_rejillas_sinteticas_declaran_su_estado_y_solo_las_que_acabaron_entran_en_el_ajuste(self):
        rejillas = self.ref.get("sinteticas", [])
        self.assertTrue(rejillas, "la escala útil (M-A3-10) se apoya en rejillas medidas")
        for s in rejillas:
            self.assertIn("estado", s, f"{s.get('id')}: sin estado")
            self.assertEqual(s["secciones"], math.isqrt(s["secciones"]) ** 2, f"{s.get('id')}: las rejillas son cuadradas")
        buenas = [s for s in rejillas if s["estado"] == "OK"]
        self.assertEqual(len(tm.puntos(self.ref, "M04", "sinteticas")), len([s for s in buenas if "M04" in s["tiempos"]]))

    def test_la_referencia_se_compara_consigo_misma_sin_alertas(self):
        medidas = {t: {"estado": "OK", "validacion": "PASS", **d} for t, d in self.ref["territorios"].items()}
        self.assertFalse([f for f in tm.comparar(self.ref, medidas) if f["estado"] != "OK"])


class AlertaPorDoble(unittest.TestCase):
    """Un tiempo nuevo alerta si supera ×2 la referencia del mismo territorio (y más de 1 s de diferencia)."""

    def test_justo_el_doble_no_alerta_y_un_poco_mas_si(self):
        ref = _fixture_referencia()
        ok = tm.comparar(ref, _medida("nac90", M04=20.0))
        self.assertEqual([f["estado"] for f in ok], ["OK"])
        mal = tm.comparar(ref, _medida("nac90", M04=20.1))
        self.assertEqual([(f["paso"], f["estado"]) for f in mal], [("M04", "SUPERA")])
        self.assertEqual(mal[0]["referencia"], 10.0)

    def test_se_compara_con_el_mismo_territorio_y_no_con_otro(self):
        ref = _fixture_referencia()
        # 30 s superan el doble de nac90 (10 s) pero no el de nac91 (40 s)
        self.assertEqual(tm.comparar(ref, _medida("nac91", M04=30.0))[0]["estado"], "OK")
        self.assertEqual(tm.comparar(ref, _medida("nac90", M04=30.0))[0]["estado"], "SUPERA")

    def test_un_modulo_de_una_decima_no_alerta_por_ruido_de_redondeo(self):
        ref = _fixture_referencia()
        # 0,1 s → 0,5 s es ×5 pero 0,4 s de diferencia (< 1 s): ruido de la batería, que redondea a 0,1 s
        self.assertEqual(tm.comparar(ref, _medida("nac90", M06=0.5))[0]["estado"], "OK")
        # con el margen a 0 alertaría: el margen es lo que lo evita
        self.assertEqual(tm.comparar(ref, _medida("nac90", M06=0.5), margen=0.0)[0]["estado"], "SUPERA")

    def test_territorio_sin_referencia_y_bateria_fallida_no_se_dan_por_buenos(self):
        ref = _fixture_referencia()
        self.assertEqual(tm.comparar(ref, _medida("nac77", M04=1.0))[0]["estado"], "SIN_REFERENCIA")
        fallida = {"nac90": {"estado": "FALLO_M05", "validacion": "FAIL", "tiempos": {"M04": 999.0}}}
        self.assertEqual(tm.comparar(ref, fallida)[0]["estado"], "NO_MEDIDO")

    def test_solo_se_comparan_los_pasos_que_estan_en_las_dos_tablas(self):
        ref = _fixture_referencia()
        filas = tm.comparar(ref, _medida("nac91", M04=1.0, M06=500.0))  # M06 no tiene referencia en nac91
        self.assertEqual([f["paso"] for f in filas], ["M04"])

    def test_la_orden_comprobar_sale_con_1_si_supera_y_con_0_si_no(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            (td / "ref.json").write_text(json.dumps(_fixture_referencia()), encoding="utf-8")
            _escribir_bateria(td / "a", "nac90", {"M04": 19.9, "M05": 4.0})
            _escribir_bateria(td / "b", "nac90", {"M04": 20.2, "M05": 4.0})
            args = ["comprobar", "--referencia", str(td / "ref.json"), "--resultados"]
            self.assertEqual(tm.main(args + [str(td / "a/bateria/motor/7.4.4")]), 0)
            self.assertEqual(tm.main(args + [str(td / "b/bateria/motor/7.4.4")]), 1)
            self.assertEqual(tm.main(args + [str(td / "b/bateria/motor/7.4.4"), "--factor", "3"]), 0)

    def test_una_carpeta_sin_resultados_falla_cerrado(self):
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "ref.json").write_text(json.dumps(_fixture_referencia()), encoding="utf-8")
            self.assertEqual(tm.main(["comprobar", "--referencia", str(Path(td) / "ref.json"), "--resultados", td]), 2)
            self.assertEqual(tm.main(["comprobar", "--referencia", str(Path(td) / "falta.json"), "--resultados", td]), 2)


class GenerarDesdeLaBateria(unittest.TestCase):
    def test_generar_une_resultado_validacion_y_entradas(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            _escribir_bateria(td, "nac90", {"unidades": 0.1, "M04": 10.0, "M05": 4.0, "M06": 2.0, "validacion": 1.0},
                              entradas={"adquisicion": 9.0, "M01": 1.5, "M02": 2.5, "M03": 1.0}, secciones=240, k=3)
            salida = td / "ref.json"
            self.assertEqual(tm.main(["generar", "--resultados", str(td / "bateria/motor/7.4.4"), "--entradas", str(td / "bateria/entradas"),
                                      "--equipo", "equipo de prueba", "--fecha", "2026-12-18", "--salida", str(salida)]), 0)
            ref = json.loads(salida.read_text(encoding="utf-8"))
            d = ref["territorios"]["nac90"]
            self.assertEqual((d["secciones"], d["K"]), (240, 3))
            self.assertEqual(d["tiempos"], {"M01": 1.5, "M02": 2.5, "M03": 1.0, "M04": 10.0, "M05": 4.0, "M06": 2.0, "unidades": 0.1, "validacion": 1.0})
            self.assertNotIn("adquisicion", d["tiempos"])  # depende del disco, no del motor
            self.assertIn("| nac90", tm.tabla_md(ref).splitlines()[2])
            self.assertTrue(tm.tabla_md(ref).splitlines()[2].endswith("| 16,0 |"))  # 10 + 4 + 2

    def test_un_territorio_que_no_acabo_en_ok_pass_no_entra_en_la_referencia(self):
        resultados = {"nac90": {"estado": "FALLO_M04", "validacion": "FAIL", "secciones": 10, "K": 1, "tiempos": {"M04": 3.0}}}
        self.assertEqual(tm.generar(resultados, equipo="x", fecha="2026-12-18")["territorios"], {})

    def test_sin_validacion_no_hay_numero_de_secciones_y_falla_cerrado(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            _escribir_bateria(td, "nac90", {"M04": 1.0})
            (td / "bateria/motor/7.4.4/nac90/VALIDACION.json").unlink()
            with self.assertRaises(tm.DatoInvalido):
                tm.generar(tm.leer_resultados(td / "bateria/motor/7.4.4"), equipo="x", fecha="2026-12-18")

    def test_un_territorio_repetido_es_ambiguo(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            _escribir_bateria(td, "nac90", {"M04": 1.0})
            otra = td / "bateria/motor/7.4.3/nac90"
            otra.mkdir(parents=True)
            (otra / "RESULTADO.json").write_text(json.dumps({"territorio": "nac90", "estado": "OK", "tiempos": {"M04": 2.0}}), encoding="utf-8")
            with self.assertRaises(tm.DatoInvalido):
                tm.leer_resultados(td / "bateria/motor")

    def test_la_referencia_rechaza_datos_incoherentes(self):
        malos = [("K mayor que las secciones", {"secciones": 3, "K": 4}), ("tiempo negativo", {"tiempos": {"M04": -1.0}}),
                 ("paso desconocido", {"tiempos": {"M09": 1.0}}), ("tiempo no finito", {"tiempos": {"M04": float("inf")}}),
                 ("K cero", {"K": 0})]
        for motivo, cambio in malos:
            ref = _fixture_referencia()
            ref["territorios"]["nac90"].update(cambio)
            with self.assertRaises(tm.DatoInvalido, msg=motivo):
                tm.validar(ref)


class AjusteDeTendencia(unittest.TestCase):
    """El ajuste recupera exponentes conocidos de datos construidos con ellos y no extrapola."""

    @staticmethod
    def _ref(f) -> dict:
        malla = [(100, 2), (200, 3), (400, 5), (800, 10), (1600, 20), (3200, 40)]
        return {"esquema": tm.ESQUEMA, "fecha": "2026-12-18", "equipo": "x", "metrica": "pared", "territorios": {},
                "sinteticas": [{"secciones": n, "K": k, "tiempos": {"M04": f(n, k)}} for n, k in malla]}

    def test_recupera_los_exponentes_de_una_potencia_en_n_y_k(self):
        aj = tm.ajustar(self._ref(lambda n, k: 0.002 * n ** 1.5 * k ** 0.5), "M04")
        coef = aj["modelos"]["potencia_N_K"]["coef"]
        self.assertAlmostEqual(coef[1], 1.5, places=6)
        self.assertAlmostEqual(coef[2], 0.5, places=6)
        self.assertAlmostEqual(math.exp(coef[0]), 0.002, places=8)
        self.assertLess(aj["modelos"]["potencia_N_K"]["error_relativo_max"], 1e-9)

    def test_recupera_la_recta_en_logaritmo_de_n(self):
        aj = tm.ajustar(self._ref(lambda n, k: 3.0 + 2.0 * math.log(n)), "M04")
        a, b = aj["modelos"]["lineal_logN"]["coef"]
        self.assertAlmostEqual(a, 3.0, places=6)
        self.assertAlmostEqual(b, 2.0, places=6)

    def test_la_potencia_describe_mal_una_recta_en_log_n_y_el_error_lo_dice(self):
        aj = tm.ajustar(self._ref(lambda n, k: 3.0 + 2.0 * math.log(n)), "M04")
        self.assertGreater(aj["modelos"]["potencia_N"]["error_relativo_max"], aj["modelos"]["lineal_logN"]["error_relativo_max"] + 1e-6)

    def test_no_predice_fuera_del_rango_medido(self):
        aj = tm.ajustar(self._ref(lambda n, k: 0.002 * n ** 1.5 * k ** 0.5), "M04")
        self.assertAlmostEqual(tm.predecir(aj, "potencia_N_K", 800, 10), 0.002 * 800 ** 1.5 * 10 ** 0.5, places=6)
        self.assertIsNone(tm.predecir(aj, "potencia_N_K", 10000, 20))  # N por encima de lo medido (3.200)
        self.assertIsNone(tm.predecir(aj, "potencia_N_K", 800, 41))    # K por encima de lo medido (40)
        self.assertIsNone(tm.predecir(aj, "potencia_N_K", 99, 5))      # N por debajo

    def test_una_rejilla_que_no_cerro_no_es_un_punto_de_la_tendencia(self):
        ref = self._ref(lambda n, k: 0.002 * n ** 1.5 * k ** 0.5)
        ref["sinteticas"].append({"id": "rej-40x40-k20", "estado": "FALLO_M04", "secciones": 1600, "K": 20, "tiempos": {"M04": 900.0}})
        self.assertEqual(len(tm.puntos(ref, "M04")), 6)  # las 6 que cerraron
        aj = tm.ajustar(ref, "M04")
        self.assertAlmostEqual(aj["modelos"]["potencia_N_K"]["coef"][1], 1.5, places=6)

    def test_con_menos_de_cuatro_puntos_o_puntos_colineales_falla_cerrado(self):
        poco = self._ref(lambda n, k: 1.0)
        poco["sinteticas"] = poco["sinteticas"][:3]
        with self.assertRaises(tm.DatoInvalido):
            tm.ajustar(poco, "M04")
        colineal = self._ref(lambda n, k: 1.0)
        for s in colineal["sinteticas"]:
            s["secciones"], s["K"] = 400, 5
        with self.assertRaises(tm.DatoInvalido):
            tm.ajustar(colineal, "M04")


if __name__ == "__main__":
    unittest.main()
