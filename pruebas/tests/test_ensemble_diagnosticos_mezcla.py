"""
PROYECTO: Diputado de Distrito
PRUEBA: diagnósticos de mezcla del ensemble: R-hat entre cadenas, ESS, autocorrelación y descarte inicial (M-A3-08)
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: fichero nuevo. Cubre `MixingPolicy`, `split_rhat`, `effective_sample_size`, `autocorrelation`, `mixing_diagnostics` y el bloque
  `interpretation` de `aggregate_statistical_results` (`ddd_ensemble.statistical_quality`), y `runner._mixing_policy`.
  Revisión R6: con umbral declarado lo no evaluable es bandera roja (NaN, cadenas fijas en valores distintos con solo autocorrelación,
  ninguna métrica evaluada) y dos conjuntos de ESS con valores calculados aparte que distinguen la mejora de Stan y el tope S·log10 S.
MOTIVO: el informe estadístico del ensemble solo comprobaba una puerta de degeneración («no es prueba de mezcla») y publicaba
  `favorability_percentile` sin ninguna lectura de convergencia. Los UMBRALES son del propietario: aquí solo hay umbrales DE PRUEBA, pasados
  de forma explícita; por defecto no hay ninguno y el informe dice «sin umbral declarado».

Valores esperados de fuente independiente: a mano (R-hat = √(83/6) de dos cadenas de 4 datos; autocorrelación de series de 5 y 6 datos) o
de ArviZ 0.23.4 (`rhat(method="split")` y `ess(method="mean")`: cadenas divididas, sin normalizar por rangos) sobre los datos literales de
abajo; ArviZ NO se importa aquí. Solo biblioteca estándar, sin GerryChain, sin red y sin `motor/inputs/`.
"""
from __future__ import annotations

import json
import math
import tempfile
import unittest
from pathlib import Path

from ddd_ensemble import runner
from ddd_ensemble.statistical_quality import (
    MixingPolicy,
    aggregate_statistical_results,
    autocorrelation,
    effective_sample_size,
    interpret_mixing,
    mixing_diagnostics,
    split_rhat,
)

# Tres conjuntos de cadenas de 16 enteros. A: sin estructura; B: tres cadenas en niveles distintos; C: cadenas con memoria.
BIEN_MEZCLADA = [
    [9, 3, 8, 5, 7, 0, 8, 3, 9, 3, 4, 7, 3, 5, 7, 1],
    [2, 9, 5, 2, 8, 9, 2, 6, 4, 9, 6, 9, 9, 0, 8, 8],
    [7, 3, 1, 9, 1, 6, 7, 5, 1, 7, 1, 2, 3, 9, 0, 0],
    [0, 3, 3, 6, 5, 0, 2, 0, 2, 1, 2, 1, 1, 5, 5, 0],
]
MAL_MEZCLADA = [
    [0, 2, 3, 0, 2, 2, 3, 2, 3, 3, 3, 1, 3, 0, 1, 1],
    [9, 9, 9, 7, 7, 9, 6, 9, 9, 9, 6, 8, 7, 7, 9, 7],
    [12, 12, 15, 13, 12, 14, 13, 12, 13, 14, 12, 13, 12, 12, 14, 14],
]
CON_MEMORIA = [
    [6, 7, 8, 8, 8, 7, 7, 7, 6, 7, 7, 6, 6, 6, 6, 7],
    [6, 7, 7, 6, 7, 8, 8, 9, 9, 8, 7, 7, 7, 6, 5, 5],
    [4, 4, 4, 3, 3, 4, 4, 5, 6, 5, 5, 4, 3, 4, 4, 5],
]
# (R-hat dividido, ESS) de ArviZ 0.23.4 sobre cada conjunto
REFERENCIA_ARVIZ = {
    "bien": (BIEN_MEZCLADA, 1.096360573712951, 40.9175410131603),
    "mal": (MAL_MEZCLADA, 4.431894108985279, 6.298228284399235),
    "memoria": (CON_MEMORIA, 1.8437646501401372, 7.9791224130606295),
}
UMBRAL_DE_PRUEBA = 1.1  # solo de prueba: el umbral real es decisión del propietario

# R6: valores de referencia del ESS que SÍ distinguen la mejora de Stan y el tope S·log10 S (los tres conjuntos de arriba no: sin la mejora
# o sin el tope daban lo mismo). Obtenidos con una implementación APARTE (numpy, autocovarianzas por FFT y Geyer por parejas con la mejora de
# Stan y el tope; NO es el código bajo prueba): reproduce a todos los dígitos los tres valores de ArviZ de arriba y coincide con
# `effective_sample_size` en 600 conjuntos aleatorios. Datos: enteros redondeados de procesos AR(1) con `numpy.random.default_rng(18122026)`
# (A: φ = 0,5, 3 cadenas de 24; B: φ = −0,9, 3 cadenas de 16), pegados como literales. Sin la mejora, A da 43,81942714591844 (+5 %); sin el tope,
# B da −152,98 (τ negativo).
ESS_CON_MEJORA_DE_STAN = [
    [14, 15, 16, 14, 10, 3, 10, 6, 6, 8, 14, 11, 7, 8, 5, 11, 0, 6, 6, 8, 13, 14, 16, 13],
    [10, 1, 9, 12, 12, 2, 12, 9, 13, 12, 11, 4, 5, 11, 8, 10, 8, 9, 9, 6, 6, 6, 15, 16],
    [10, 9, 13, 13, 18, 15, 7, 5, 6, 8, 12, 19, 7, 1, 6, 10, 9, 7, 6, 5, 3, 5, 10, 11],
]
ESS_ANTITETICA_CON_TOPE = [
    [8, 17, 6, 19, 10, 13, 2, 18, 7, 16, 5, 14, 9, 8, 13, 6],
    [10, 3, 17, 4, 21, 4, 18, 1, 20, -1, 18, -2, 24, -3, 15, 1],
    [12, 8, 15, 5, 17, 7, 15, 2, 14, 5, 10, 6, 17, 0, 21, -1],
]


def registro(paso: int, valor: float) -> dict:
    """Una observación con UNA métrica que se mueve (población) y el resto constante, para aislar lo que se prueba."""
    return {
        "schema": "ddd.statistical-state/1.0", "step": paso, "assignment_sha256": f"h{paso}",
        "population_max_abs_deviation": valor, "polsby_popper_min": 0.2, "polsby_popper_mean": 0.3,
        "polsby_popper_median": 0.25, "comarca_population_retention": 0.9, "comarca_split_communities": 0,
        "assignment_churn": 0.0, "cut_edges": 10, "optimization_score": valor,
    }


def escribir_resultados(raiz: Path, cadenas: list[list[float]], *, pasos_observados: int | None = None, referencia: float = 0.05) -> None:
    ref = registro(-1, referencia)
    for indice, valores in enumerate(cadenas):
        carpeta = raiz / f"cadena-{indice:02d}"
        carpeta.mkdir()
        registros = [registro(paso, valor) for paso, valor in enumerate(valores)]
        (carpeta / "statistical-states.jsonl").write_text("".join(json.dumps(r) + "\n" for r in registros), encoding="utf-8")
        motor = {
            "chain_quality": {"all_pass": True},
            "run": {"states_observed": pasos_observados or len(valores)},
            "statistical_sample": {"stored_state_count": len(valores), "reference_map": ref},
        }
        (carpeta / "engine-report.json").write_text(json.dumps(motor), encoding="utf-8")


def agregar(cadenas: list[list[float]], politica: MixingPolicy | None = None, **extra) -> dict:
    with tempfile.TemporaryDirectory() as raw:
        escribir_resultados(Path(raw), cadenas, **extra)
        return aggregate_statistical_results(
            raw, candidate_count_expected=len(cadenas), candidate_gallery_count=len(cadenas), mixing_policy=politica
        )


class SplitRhatYEss(unittest.TestCase):
    def test_rhat_de_dos_cadenas_de_cuatro_datos_calculado_a_mano(self):
        # mitades [1,2] [3,4] [5,6] [7,8]: W = 0,5; B = 40/3; var+ = 0,25 + 20/3 = 83/12; R-hat = √(83/6)
        valor, estado = split_rhat([[1, 2, 3, 4], [5, 6, 7, 8]])
        self.assertEqual(estado, "ok")
        self.assertAlmostEqual(valor, math.sqrt(83 / 6), places=12)

    def test_rhat_detecta_tendencia_dentro_de_cada_cadena(self):
        # mitades [1..4] [5..8] ×2: W = 5/3; B = 64/3; var+ = 3/4 · 5/3 + 16/3 = 79/12; R-hat = √3,95
        valor, _ = split_rhat([[1, 2, 3, 4, 5, 6, 7, 8], [1, 2, 3, 4, 5, 6, 7, 8]])
        self.assertAlmostEqual(valor, math.sqrt(3.95), places=12)

    def test_rhat_y_ess_coinciden_con_arviz_sobre_datos_literales(self):
        for nombre, (cadenas, rhat_ref, ess_ref) in REFERENCIA_ARVIZ.items():
            with self.subTest(nombre):
                rhat, estado_rhat = split_rhat(cadenas)
                ess, estado_ess = effective_sample_size(cadenas)
                self.assertEqual((estado_rhat, estado_ess), ("ok", "ok"))
                self.assertAlmostEqual(rhat, rhat_ref, places=9)
                self.assertAlmostEqual(ess, ess_ref, places=8)

    def test_ess_con_la_mejora_de_stan_sobre_cadenas_fijas(self):
        valor, estado = effective_sample_size(ESS_CON_MEJORA_DE_STAN)
        self.assertEqual(estado, "ok")
        self.assertAlmostEqual(valor, 41.73039797969155, places=9)
        self.assertGreater(abs(valor - 43.81942714591844), 2.0)  # sin la mejora de Stan saldría 43,82 (un 5 % más)

    def test_ess_con_el_tope_de_stan_en_cadenas_antiteticas(self):
        valor, estado = effective_sample_size(ESS_ANTITETICA_CON_TOPE)
        self.assertEqual(estado, "ok")
        self.assertAlmostEqual(valor, 80.69957939402819, places=9)
        # el tope es S·log10 S con S = 3 cadenas × 2 mitades × 8 datos = 48 (sin él, τ sale negativo y el ESS también)
        self.assertAlmostEqual(valor, 48 * math.log10(48), places=9)

    def test_estados_sin_valor(self):
        self.assertEqual(split_rhat([[2, 2, 2, 2], [2, 2, 2, 2]]), (None, "constant"))
        self.assertEqual(effective_sample_size([[2] * 8, [2] * 8]), (None, "constant"))
        # cadenas fijas en valores distintos: R-hat infinito (no se publica un Infinity que JSON no admite)
        self.assertEqual(split_rhat([[1, 1, 1, 1], [2, 2, 2, 2]]), (None, "infinite"))
        self.assertEqual(effective_sample_size([[1] * 8, [2] * 8]), (None, "infinite"))
        self.assertEqual(split_rhat([[1, 2, 3, 4]]), (None, "insufficient_chains"))
        self.assertEqual(split_rhat([[1, 2, 3], [4, 5, 6]]), (None, "insufficient_samples"))
        self.assertEqual(effective_sample_size([[1, 2, 3, 4, 5, 6, 7], [3, 1, 4, 1, 5, 9, 2]]), (None, "insufficient_samples"))

    def test_cadenas_de_distinta_longitud_se_recortan_a_la_mas_corta(self):
        desiguales = [[1, 2, 3, 4, 99, 99, 99], [5, 6, 7, 8]]
        self.assertEqual(split_rhat(desiguales), split_rhat([[1, 2, 3, 4], [5, 6, 7, 8]]))

    def test_una_serie_constante_decimal_no_deja_ruido_de_redondeo(self):
        # 0,2 repetido seis veces no se suma exactamente en coma flotante: aun así la serie es constante (varianza 0, no 1e-34)
        self.assertEqual(split_rhat([[0.2] * 12, [0.2] * 12, [0.2] * 12]), (None, "constant"))
        self.assertEqual(effective_sample_size([[0.2] * 12, [0.2] * 12, [0.2] * 12]), (None, "constant"))
        self.assertEqual(split_rhat([[0.1] * 12, [0.3] * 12, [0.7] * 12]), (None, "infinite"))


class Autocorrelacion(unittest.TestCase):
    def test_valores_a_mano(self):
        # [1..5]: media 3, Σ(x-3)² = 10; retardo 1: (+2 +0 +0 +2)/10 = 0,4; retardo 2: (0 −1 +0)/10 = −0,1
        self.assertAlmostEqual(autocorrelation([1, 2, 3, 4, 5], 1), 0.4)
        self.assertAlmostEqual(autocorrelation([1, 2, 3, 4, 5], 2), -0.1)
        # alternante: Σx² = 6 y Σ x_t·x_{t+1} = −5
        self.assertAlmostEqual(autocorrelation([1, -1, 1, -1, 1, -1], 1), -5 / 6)

    def test_constante_o_demasiado_corta_no_tiene_autocorrelacion(self):
        self.assertIsNone(autocorrelation([3, 3, 3, 3, 3], 1))
        self.assertIsNone(autocorrelation([1, 2], 1))
        self.assertIsNone(autocorrelation([1, 2, 3], 0))


class PoliticaDeMezcla(unittest.TestCase):
    def test_por_defecto_no_hay_umbrales_ni_descarte(self):
        politica = MixingPolicy()
        self.assertEqual(politica.burn_in_steps, 0)
        self.assertEqual(politica.thresholds, {"rhat_max": None, "ess_min": None, "autocorrelation_lag1_max": None})
        self.assertFalse(politica.declared)

    def test_parametros_fuera_de_dominio_fallan(self):
        for malo in ({"burn_in_steps": -1}, {"burn_in_steps": 1.5}, {"rhat_max": 0.9}, {"ess_min": 0}, {"autocorrelation_lag1_max": 1.5}):
            with self.subTest(malo), self.assertRaises(ValueError):
                MixingPolicy(**malo)

    def test_el_ejecutor_lee_statistical_mixing_y_rechaza_claves_desconocidas(self):
        self.assertEqual(runner._mixing_policy({}), MixingPolicy())
        self.assertEqual(runner._mixing_policy({"statistical": {"degeneracy_gate": {}}}), MixingPolicy())
        leida = runner._mixing_policy({"statistical": {"mixing": {"burn_in_steps": 5, "rhat_max": 1.2, "ess_min": 100}}})
        self.assertEqual(leida, MixingPolicy(burn_in_steps=5, rhat_max=1.2, ess_min=100.0))
        with self.assertRaises(ValueError):
            runner._mixing_policy({"statistical": {"mixing": {"rhat_maximo": 1.1}}})


class BloqueInterpretation(unittest.TestCase):
    def test_sin_umbral_publica_valores_la_frase_y_conserva_el_percentil(self):
        resumen = agregar([[0.01, 0.02, 0.03, 0.04]] * 2)
        bloque = resumen["interpretation"]
        self.assertEqual(bloque["threshold_status"], "sin umbral declarado")
        self.assertIsNone(bloque["red_flag"])
        self.assertEqual(bloque["thresholds"], {"rhat_max": None, "ess_min": None, "autocorrelation_lag1_max": None})
        metrica = bloque["metrics"]["population_max_abs_deviation"]
        self.assertEqual((metrica["chains"], metrica["rhat_status"]), (2, "ok"))
        self.assertIsNotNone(metrica["rhat"])
        self.assertEqual(bloque["favorability_percentile"], "published")
        # referencia 0,05: por encima de las 8 observaciones → percentil crudo 100 y favorabilidad 0 (menor es mejor)
        posicion = resumen["reference_position"]["population_max_abs_deviation"]
        self.assertAlmostEqual(posicion["raw_percentile"], 100.0)
        self.assertAlmostEqual(posicion["favorability_percentile"], 0.0)
        self.assertTrue(any("R-hat" in texto for texto in bloque["can_state"]))
        self.assertTrue(any("no demostrarla" in texto for texto in bloque["cannot_state"]))

    def test_la_salida_existente_no_cambia_salvo_el_bloque_nuevo(self):
        resumen = agregar([[0.01, 0.02, 0.03, 0.04]] * 2)
        self.assertEqual(
            sorted(set(resumen) - {"interpretation"}),
            sorted([
                "schema", "complete", "candidate_count_expected", "candidate_gallery_count", "statistical_chain_count",
                "states_observed_total", "statistical_state_count", "chain_ids", "missing_or_failed_chains", "sampling_note",
                "stores_full_geometry", "semantics", "distributions", "reference_position",
            ]),
        )
        self.assertEqual(
            (resumen["statistical_chain_count"], resumen["states_observed_total"], resumen["statistical_state_count"]),
            (2, 8, 8),
        )
        self.assertEqual(resumen["distributions"]["population_max_abs_deviation"]["count"], 8)
        self.assertAlmostEqual(resumen["distributions"]["population_max_abs_deviation"]["p50"], 0.025)

    def test_cadena_mal_mezclada_con_umbral_explicito_da_bandera_roja_y_suprime_el_percentil(self):
        mal = [[0.01 * (1 + (i % 3)) for i in range(16)], [0.10 + 0.01 * (i % 3) for i in range(16)]]
        sin_umbral = agregar(mal)
        self.assertIsNone(sin_umbral["interpretation"]["red_flag"])
        self.assertIsNotNone(sin_umbral["reference_position"]["population_max_abs_deviation"]["favorability_percentile"])

        con_umbral = agregar(mal, MixingPolicy(rhat_max=UMBRAL_DE_PRUEBA))
        bloque = con_umbral["interpretation"]
        self.assertIs(bloque["red_flag"], True)
        self.assertEqual(bloque["threshold_status"], "umbral declarado")
        self.assertIn("population_max_abs_deviation:rhat_above_maximum", bloque["red_flag_reasons"])
        self.assertEqual(bloque["favorability_percentile"], "suppressed")
        posicion = con_umbral["reference_position"]["population_max_abs_deviation"]
        self.assertIsNone(posicion["favorability_percentile"])
        self.assertIsNone(posicion["raw_percentile"])
        self.assertEqual(posicion["suppressed"], "mixing_red_flag")
        self.assertEqual(posicion["value"], 0.05)  # el valor de referencia y la dirección se conservan
        self.assertEqual(con_umbral["distributions"], sin_umbral["distributions"])
        self.assertTrue(any("se suprime" in texto for texto in bloque["can_state"]))
        # lo publicado es JSON estricto (sin NaN ni Infinity)
        json.dumps(con_umbral, allow_nan=False)

    def test_cadenas_bien_mezcladas_con_el_mismo_umbral_no_dan_bandera_roja(self):
        bien = [[0.01 * valor for valor in cadena] for cadena in BIEN_MEZCLADA]
        resumen = agregar(bien, MixingPolicy(rhat_max=1.5))
        bloque = resumen["interpretation"]
        self.assertIs(bloque["red_flag"], False)
        self.assertEqual(bloque["red_flag_reasons"], [])
        self.assertEqual(bloque["favorability_percentile"], "published")
        self.assertIsNotNone(resumen["reference_position"]["population_max_abs_deviation"]["favorability_percentile"])
        self.assertTrue(any("no es prueba de mezcla" in texto for texto in bloque["can_state"]))

    def test_ess_y_autocorrelacion_tambien_pueden_levantar_bandera(self):
        con_memoria = [[0.01 * valor for valor in cadena] for cadena in CON_MEMORIA]
        resumen = agregar(con_memoria, MixingPolicy(ess_min=100.0))
        self.assertIn("population_max_abs_deviation:ess_below_minimum", resumen["interpretation"]["red_flag_reasons"])
        resumen = agregar(con_memoria, MixingPolicy(autocorrelation_lag1_max=0.1))
        self.assertIn("population_max_abs_deviation:autocorrelation_lag1_above_maximum", resumen["interpretation"]["red_flag_reasons"])
        self.assertIs(agregar(con_memoria, MixingPolicy(ess_min=2.0, autocorrelation_lag1_max=0.99))["interpretation"]["red_flag"], False)

    def test_con_umbral_declarado_lo_no_evaluable_falla_cerrado(self):
        una_cadena = agregar([[0.01 * valor for valor in BIEN_MEZCLADA[0]]], MixingPolicy(rhat_max=1.5))
        self.assertIs(una_cadena["interpretation"]["red_flag"], True)
        self.assertIn("population_max_abs_deviation:rhat_not_evaluable", una_cadena["interpretation"]["red_flag_reasons"])

    def test_las_metricas_constantes_no_levantan_bandera(self):
        bien = [[0.01 * valor for valor in cadena] for cadena in BIEN_MEZCLADA]
        metricas = agregar(bien, MixingPolicy(rhat_max=1.5, ess_min=1.0))["interpretation"]["metrics"]
        self.assertEqual(metricas["cut_edges"]["status"], "constant")
        self.assertEqual(metricas["cut_edges"]["exceeded"], [])
        self.assertEqual(metricas["population_max_abs_deviation"]["status"], "evaluated")

    def test_descarte_inicial_cambia_lo_medido_solo_si_se_pide(self):
        transitorio = [[0.50, 0.40, 0.30, 0.20] + [0.01 * valor for valor in cadena] for cadena in BIEN_MEZCLADA[:2]]
        por_defecto = agregar(transitorio)
        self.assertEqual(por_defecto["statistical_state_count"], 40)
        self.assertEqual(por_defecto["interpretation"]["burn_in_steps"], 0)
        self.assertEqual(por_defecto["interpretation"]["observations_discarded_by_burn_in"], 0)

        descartado = agregar(transitorio, MixingPolicy(burn_in_steps=4))
        self.assertEqual(descartado["statistical_state_count"], 32)
        self.assertEqual(descartado["states_observed_total"], por_defecto["states_observed_total"])
        self.assertEqual(descartado["interpretation"]["burn_in_steps"], 4)
        self.assertEqual(descartado["interpretation"]["observations_discarded_by_burn_in"], 8)
        antes = por_defecto["interpretation"]["metrics"]["population_max_abs_deviation"]["rhat"]
        despues = descartado["interpretation"]["metrics"]["population_max_abs_deviation"]["rhat"]
        self.assertLess(despues, antes)  # sin el transitorio las mitades de cada cadena se parecen más
        self.assertAlmostEqual(despues, 1.0, delta=0.2)
        self.assertEqual(descartado["distributions"]["population_max_abs_deviation"]["count"], 32)
        self.assertEqual(por_defecto["distributions"]["population_max_abs_deviation"]["max"], 0.5)
        self.assertEqual(descartado["distributions"]["population_max_abs_deviation"]["max"], 0.09)

    def test_el_muestreo_por_reservorio_se_declara_en_lo_que_no_se_puede_afirmar(self):
        completo = agregar([[0.01, 0.02, 0.03, 0.04]] * 2)["interpretation"]
        self.assertFalse(completo["thinned_by_reservoir"])
        reducido = agregar([[0.01, 0.02, 0.03, 0.04]] * 2, pasos_observados=100)["interpretation"]
        self.assertTrue(reducido["thinned_by_reservoir"])
        self.assertTrue(any("reservorio" in texto for texto in reducido["cannot_state"]))
        self.assertFalse(any("reservorio" in texto for texto in completo["cannot_state"]))


def serie(*cadenas: list[float]) -> dict:
    """Entrada de `mixing_diagnostics`: una lista de registros por cadena (la métrica que se mueve es `population_max_abs_deviation`)."""
    return {f"cadena-{i:02d}": [registro(paso, valor) for paso, valor in enumerate(valores)] for i, valores in enumerate(cadenas)}


METRICA = "population_max_abs_deviation"
TRES_UMBRALES = MixingPolicy(rhat_max=1.1, ess_min=5.0, autocorrelation_lag1_max=0.9)  # solo de prueba


class LoNoEvaluableEsBanderaRoja(unittest.TestCase):
    """Revisión R6: con umbral declarado «no evaluable ⇒ bandera roja», con un estado y una frase que dicen la verdad (antes, en tres casos, no)."""

    def test_nan_en_una_cadena_es_no_evaluable_y_no_se_publica_un_nan_con_estado_ok(self):
        con_nan = [[1.0, 2, float("nan"), 4, 5, 6, 7, 8, 9, 10], [1.0, 2, 3, 4, 5, 6, 7, 8, 9, 11]]
        for politica in (TRES_UMBRALES, MixingPolicy(rhat_max=1.1), MixingPolicy(ess_min=5.0), MixingPolicy(autocorrelation_lag1_max=0.9)):
            with self.subTest(umbrales={k: v for k, v in politica.thresholds.items() if v is not None}):
                d = mixing_diagnostics(serie(*con_nan), politica)
                metrica = d["metrics"][METRICA]
                self.assertIs(d["red_flag"], True)
                self.assertEqual((metrica["rhat"], metrica["rhat_status"], metrica["ess"], metrica["ess_status"]), (None, "non_finite", None, "non_finite"))
                self.assertEqual(metrica["status"], "not_evaluable")
                self.assertTrue(all(valor is None for valor in metrica["autocorrelation"].values()))
                self.assertTrue(metrica["exceeded"] and all(r.endswith("_not_evaluable") for r in metrica["exceeded"]))
                json.dumps(d, allow_nan=False)  # lo publicado es JSON estricto
        completo = mixing_diagnostics(serie(*con_nan), TRES_UMBRALES)["metrics"][METRICA]["exceeded"]
        self.assertEqual(completo, ["rhat_not_evaluable", "ess_not_evaluable", "autocorrelation_not_evaluable"])

    def test_nan_o_infinito_sin_umbrales_no_levanta_bandera_pero_tampoco_se_dice_evaluado(self):
        d = mixing_diagnostics(serie([1.0, 2, float("inf"), 4, 5, 6, 7, 8], [1.0, 2, 3, 4, 5, 6, 7, 8]), MixingPolicy())
        self.assertIsNone(d["red_flag"])
        self.assertEqual((d["metrics"][METRICA]["status"], d["metrics"][METRICA]["rhat_status"]), ("not_evaluable", "non_finite"))
        self.assertEqual(d["metrics_evaluated"], 0)

    def test_las_funciones_no_publican_nan_con_estado_ok(self):
        con_nan = [[1.0, 2, float("nan"), 4, 5, 6, 7, 8], [1.0, 2, 3, 4, 5, 6, 7, 8]]
        self.assertEqual(split_rhat(con_nan), (None, "non_finite"))
        self.assertEqual(effective_sample_size(con_nan), (None, "non_finite"))
        self.assertIsNone(autocorrelation([1.0, 2, float("nan"), 4, 5, 6], 1))
        self.assertEqual(split_rhat([[1.0, 2, float("inf"), 4], [1.0, 2, 3, 4]]), (None, "non_finite"))

    def test_cadenas_fijas_en_valores_distintos_con_solo_umbral_de_autocorrelacion_es_bandera_roja(self):
        fijas = serie([1.0] * 30, [2.0] * 30)
        d = mixing_diagnostics(fijas, MixingPolicy(autocorrelation_lag1_max=0.5))
        metrica = d["metrics"][METRICA]
        self.assertIs(d["red_flag"], True)
        self.assertEqual(metrica["rhat_status"], "infinite")
        self.assertEqual(metrica["status"], "not_evaluable")
        self.assertEqual(d["red_flag_reasons"], [f"{METRICA}:autocorrelation_not_evaluable", "no_metric_evaluated"])  # y es verdad: ninguna evaluada
        bloque = interpret_mixing(fijas, MixingPolicy(autocorrelation_lag1_max=0.5))
        self.assertTrue(any("no es evaluable" in texto and "cadenas fijas en valores distintos" in texto for texto in bloque["can_state"]))
        self.assertFalse(any("Ninguna métrica incumple" in texto for texto in bloque["can_state"]))
        self.assertEqual(bloque["favorability_percentile"], "suppressed")
        # con rhat_max ya levantaba bandera: no cambia
        self.assertEqual(mixing_diagnostics(fijas, MixingPolicy(rhat_max=1.1))["red_flag_reasons"], [f"{METRICA}:rhat_above_maximum"])

    def test_sin_ninguna_metrica_evaluada_con_umbral_declarado_es_bandera_roja_y_la_frase_lo_dice(self):
        for entrada in ({}, serie([0.2] * 12, [0.2] * 12)):  # sin datos / solo métricas constantes (el resto de métricas del registro son constantes)
            with self.subTest(cadenas=len(entrada)):
                d = mixing_diagnostics(entrada, MixingPolicy(rhat_max=1.1))
                self.assertIs(d["red_flag"], True)
                self.assertEqual(d["metrics_evaluated"], 0)
                self.assertIn("no_metric_evaluated", d["red_flag_reasons"])
                bloque = interpret_mixing(entrada, MixingPolicy(rhat_max=1.1))
                self.assertIs(bloque["red_flag"], True)
                self.assertEqual(bloque["metrics_evaluated"], 0)
                self.assertEqual(bloque["favorability_percentile"], "suppressed")
                self.assertTrue(bloque["can_state"][0].startswith("Ninguna métrica evaluada"))
                self.assertFalse(any("Ninguna métrica incumple" in texto for texto in bloque["can_state"]))
                self.assertTrue(any("se suprime" in texto for texto in bloque["can_state"]))

    def test_sin_umbral_declarado_lo_no_evaluable_sigue_sin_levantar_bandera(self):
        self.assertIsNone(mixing_diagnostics({}, MixingPolicy())["red_flag"])
        self.assertIsNone(interpret_mixing({}, MixingPolicy())["red_flag"])
        self.assertEqual(interpret_mixing({}, MixingPolicy())["favorability_percentile"], "published")

    def test_sin_ninguna_cadena_el_informe_agregado_suprime_el_percentil_con_umbral_declarado(self):
        with tempfile.TemporaryDirectory() as raw:
            resumen = aggregate_statistical_results(raw, candidate_count_expected=2, candidate_gallery_count=0, mixing_policy=MixingPolicy(rhat_max=1.1))
        self.assertIs(resumen["interpretation"]["red_flag"], True)
        self.assertEqual(resumen["interpretation"]["red_flag_reasons"], ["no_metric_evaluated"])
        self.assertFalse(resumen["complete"])
        json.dumps(resumen, allow_nan=False)

    def test_una_metrica_evaluada_basta_para_no_levantar_bandera_por_ninguna_evaluada(self):
        bien = [[0.01 * valor for valor in cadena] for cadena in BIEN_MEZCLADA]
        d = mixing_diagnostics(serie(*bien), MixingPolicy(rhat_max=1.5, ess_min=1.0))
        self.assertIs(d["red_flag"], False)
        self.assertEqual(d["metrics_evaluated"], 1)  # solo `population_max_abs_deviation` se mueve; las demás son constantes y no cuentan


if __name__ == "__main__":
    unittest.main()
