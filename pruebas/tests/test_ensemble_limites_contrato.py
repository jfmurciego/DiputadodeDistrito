"""
PROYECTO: Diputado de Distrito
PRUEBA: límites del contrato del ensemble sin valores por defecto (M-A3-20)
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: fichero nuevo. `Contract` (ddd_core.m05_gerrychain_engine 1.4.0) y el ejecutor (`ddd_ensemble.runner`) exigen suelo, techo y
  atomicidad municipal: sin valor por defecto, falla cerrado con `ContractLimitsError`. Suelo, techo y tolerancia se comparan con
  `Fraction` (sin holgura ±1e-9): un distrito justo en el límite cumple y uno por encima o por debajo no. Revisión R6: frontera con
  poblaciones NO enteras a menos de 1e-10 del límite (falla si se reintroduce la holgura) y `_exact` con escalares de numpy.
MOTIVO: un contrato de ensemble sin `population_cap_ratio` corría con 1,75 sin avisar, y los mutantes MC/MD de la auditoría a3
  (cambio de signo de la holgura) sobrevivían. Los VALORES de suelo, techo y atomicidad siguen siendo decisión del propietario.

Valores esperados escritos a mano (K=2, población total 200, objetivo 100): techo 1,15 = 115, suelo 0,85 = 85, tolerancia 0,15 = ±15.
Sin GerryChain, sin red y sin `motor/inputs/`.
"""
from __future__ import annotations

import json
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from ddd_core.m05_gerrychain_engine import (
    AdaptedInputs,
    Contract,
    ContractLimitsError,
    InputContractError,
    _exact,
    hard_constraint_violations,
    require_contract_limits,
)
from ddd_ensemble import runner

LIMITES = {
    "k": 2,
    "target_tolerance_ratio": 0.12,
    "population_floor_ratio": 0.8,
    "population_cap_ratio": 1.75,
    "municipality_atomicity_limit_ratio": 1.75,
}


def configuracion(**contrato) -> dict:
    return {
        "schema": "ddd.ensemble-runner/1.0",
        "territory_id": "sintetico",
        "prepared_bundle_id": "AUTO",
        "inputs": {},
        "fields": {},
        "contract": contrato,
        "engine": {"id": "gerrychain_recom"},
    }


def dos_distritos(pob_a: float, pob_b: float):
    """Dos secciones de un municipio cada una, un distrito por sección: solo pueden saltar suelo, techo y tolerancia."""
    nodos = {
        s: {"population": p, "province": "P", "atomic_unit": s, "municipality": s, "closed_urban": False}
        for s, p in (("A", pob_a), ("B", pob_b))
    }
    return AdaptedInputs(
        nodes=nodos, edges=[("A", "B")], initial_assignment={}, geojson={},
        section_field="CUSEC", district_field="district_id",
    )


def violaciones(pob_a: float, pob_b: float, *, suelo: float, techo: float, tolerancia: float) -> list[str]:
    contrato = Contract(
        k=2, target_tolerance_ratio=tolerancia, population_floor_ratio=suelo, population_cap_ratio=techo,
        municipality_atomicity_limit_ratio=techo, require_municipality_discipline=False, preserve_closed_urban=False,
    )
    return hard_constraint_violations(dos_distritos(pob_a, pob_b), {"A": 0, "B": 1}, contrato)


class SinValoresPorDefecto(unittest.TestCase):
    def test_contract_no_hereda_suelo_techo_ni_atomicidad(self):
        with self.assertRaises(TypeError):
            Contract(k=2, target_tolerance_ratio=0.12)  # type: ignore[call-arg]
        for falta in ("population_floor_ratio", "population_cap_ratio", "municipality_atomicity_limit_ratio"):
            valores = {clave: valor for clave, valor in LIMITES.items() if clave != falta}
            with self.assertRaises(TypeError, msg=falta):
                Contract(**valores)  # type: ignore[arg-type]

    def test_ejecutor_rechaza_cada_limite_ausente_y_lo_nombra(self):
        for falta in ("population_floor_ratio", "population_cap_ratio", "municipality_atomicity_limit_ratio"):
            valores = {clave: valor for clave, valor in LIMITES.items() if clave != falta}
            with self.assertRaises(ContractLimitsError) as caso:
                runner.contract(configuracion(**valores))
            self.assertIn(falta, str(caso.exception))
            self.assertIn("ENSEMBLE_CONTRACT_LIMITS", str(caso.exception))

    def test_config_sin_techo_no_pasa_load_config(self):
        valores = {clave: valor for clave, valor in LIMITES.items() if clave != "population_cap_ratio"}
        with tempfile.TemporaryDirectory() as raiz:
            ruta = Path(raiz) / "config.json"
            ruta.write_text(json.dumps(configuracion(**valores)), encoding="utf-8")
            with self.assertRaises(ContractLimitsError):
                runner.load_config(str(ruta))
            ruta.write_text(json.dumps(configuracion(**LIMITES)), encoding="utf-8")
            config, _ = runner.load_config(str(ruta))
        self.assertEqual(config["contract"]["population_cap_ratio"], 1.75)

    def test_valores_no_numericos_o_no_finitos_fallan_cerrado(self):
        for clave in ("population_floor_ratio", "population_cap_ratio", "municipality_atomicity_limit_ratio", "target_tolerance_ratio"):
            for malo in (None, "1.75", True, float("nan"), float("inf")):
                valores = {**LIMITES, clave: malo}
                with self.subTest(clave=clave, valor=malo):
                    with self.assertRaises(ContractLimitsError):
                        require_contract_limits(valores)
                    with self.assertRaises(ContractLimitsError):
                        Contract(**valores)

    def test_contrato_completo_conserva_exactamente_los_valores_declarados(self):
        valores = {**LIMITES, "population_floor_ratio": 0.85, "population_cap_ratio": 1.16,
                   "municipality_atomicity_limit_ratio": 1.15, "require_single_province": False}
        contrato = runner.contract(configuracion(**valores))
        self.assertEqual(
            (contrato.k, contrato.target_tolerance_ratio, contrato.population_floor_ratio,
             contrato.population_cap_ratio, contrato.municipality_atomicity_limit_ratio, contrato.require_single_province),
            (2, 0.12, 0.85, 1.16, 1.15, False),
        )

    def test_el_error_es_un_error_de_contrato_de_entrada(self):
        self.assertTrue(issubclass(ContractLimitsError, InputContractError))
        self.assertTrue(issubclass(ContractLimitsError, ValueError))


class FronteraExacta(unittest.TestCase):
    """Un distrito justo en el límite cumple; uno por encima (techo) o por debajo (suelo) no. Sin holgura ±1e-9."""

    def test_techo_exacto_cumple_y_un_habitante_mas_no(self):
        # 100 · 1,15 en coma flotante es 114,99999999999999: sin Fraction el plan 115 + 85 se rechazaría
        self.assertEqual(violaciones(115, 85, suelo=0.0, techo=1.15, tolerancia=1.0), [])
        self.assertEqual(violaciones(116, 84, suelo=0.0, techo=1.15, tolerancia=1.0), ["population_cap:0"])

    def test_suelo_exacto_cumple_y_un_habitante_menos_no(self):
        self.assertEqual(violaciones(115, 85, suelo=0.85, techo=2.0, tolerancia=1.0), [])
        self.assertEqual(violaciones(116, 84, suelo=0.85, techo=2.0, tolerancia=1.0), ["population_floor:1"])

    def test_tolerancia_exacta_cumple_y_un_habitante_mas_no(self):
        self.assertEqual(violaciones(115, 85, suelo=0.0, techo=2.0, tolerancia=0.15), [])
        self.assertEqual(
            violaciones(116, 84, suelo=0.0, techo=2.0, tolerancia=0.15),
            ["population_tolerance:0", "population_tolerance:1"],
        )

    def test_limite_decimal_no_representable_se_trata_como_su_valor_decimal(self):
        # 0,1 + 0,2 = 0,30000000000000004 en coma flotante; el límite del contrato es el decimal 0,3: objetivo 100, suelo 0,3 → 30
        self.assertEqual(violaciones(170, 30, suelo=0.3, techo=2.0, tolerancia=1.0), [])
        self.assertEqual(violaciones(171, 29, suelo=0.3, techo=2.0, tolerancia=1.0), ["population_floor:1"])

    def test_poblacion_no_entera_tambien_se_compara_exacta(self):
        self.assertEqual(violaciones(115.0, 85.0, suelo=0.85, techo=1.15, tolerancia=0.15), [])
        self.assertEqual(violaciones(115.5, 84.5, suelo=0.0, techo=1.15, tolerancia=1.0), ["population_cap:0"])


class FronteraConPoblacionNoEnteraAMenosDeUnaMilmillonesima(unittest.TestCase):
    """R6: poblaciones NO enteras a 5e-11 de un límite (K=2, total 200). Con la holgura ±1e-9 de antes TODAS estas violaciones pasaban por buenas:
    las pruebas de arriba usan enteros y 0,5 habitantes, que la holgura no distingue. Valores esperados escritos a mano:
    115,00000000005 supera el techo 115 (y la tolerancia +15) y 84,99999999995 queda bajo el suelo 85 (y la tolerancia −15)."""

    ENCIMA, DEBAJO = 115.00000000005, 84.99999999995

    def test_5e_11_por_encima_del_techo_no_cumple(self):
        self.assertEqual(violaciones(self.ENCIMA, self.DEBAJO, suelo=0.0, techo=1.15, tolerancia=1.0), ["population_cap:0"])

    def test_5e_11_por_debajo_del_suelo_no_cumple(self):
        self.assertEqual(violaciones(self.ENCIMA, self.DEBAJO, suelo=0.85, techo=2.0, tolerancia=1.0), ["population_floor:1"])

    def test_5e_11_fuera_de_la_tolerancia_no_cumple(self):
        self.assertEqual(
            violaciones(self.ENCIMA, self.DEBAJO, suelo=0.0, techo=2.0, tolerancia=0.15),
            ["population_tolerance:0", "population_tolerance:1"],
        )

    def test_5e_11_dentro_del_limite_cumple(self):
        encima_ok, debajo_ok = 114.99999999995, 85.00000000005
        self.assertEqual(violaciones(encima_ok, debajo_ok, suelo=0.85, techo=1.15, tolerancia=0.15), [])


class EscalaresDeNumpy(unittest.TestCase):
    """R6: `_exact` con numpy 2 (``repr(np.float64(1.5))`` es ``'np.float64(1.5)'``) lanzaba ``ValueError``. numpy es dependencia fijada de la imagen."""

    def test_exact_de_escalares_de_numpy_enteros_y_flotantes(self):
        import numpy as np
        esperado = [
            (np.float64(1.5), Fraction(3, 2)), (np.float64(0.8), Fraction(4, 5)), (np.float64(2.0), Fraction(2)),
            (np.float32(0.8), Fraction(4, 5)), (np.float16(0.5), Fraction(1, 2)),
            (np.int64(3), Fraction(3)), (np.int32(7), Fraction(7)), (np.uint8(200), Fraction(200)),
        ]
        for valor, fraccion in esperado:
            with self.subTest(repr(valor)):
                self.assertEqual(_exact(valor), fraccion)

    def test_exact_de_los_tipos_de_siempre_no_cambia(self):
        for valor, fraccion in ((0.8, Fraction(4, 5)), (1.15, Fraction(23, 20)), (3, Fraction(3)), (2.0, Fraction(2)), (Fraction(1, 3), Fraction(1, 3)),
                                ("0.85", Fraction(17, 20))):
            with self.subTest(repr(valor)):
                self.assertEqual(_exact(valor), fraccion)

    def test_la_frontera_da_lo_mismo_con_escalares_de_numpy(self):
        import numpy as np
        con_numpy = violaciones(np.float64(115.00000000005), np.float64(84.99999999995), suelo=np.float64(0.85), techo=np.float64(1.15), tolerancia=np.float64(0.15))
        self.assertEqual(con_numpy, ["population_cap:0", "population_floor:1", "population_tolerance:0", "population_tolerance:1"])
        self.assertEqual(violaciones(np.int64(115), np.int64(85), suelo=np.float64(0.85), techo=np.float64(1.15), tolerancia=np.float64(0.15)), [])
        self.assertEqual(
            Contract(k=np.int64(2), target_tolerance_ratio=np.float64(0.12), population_floor_ratio=np.float64(0.8),
                     population_cap_ratio=np.float64(1.75), municipality_atomicity_limit_ratio=np.float64(1.75)).k, 2)


if __name__ == "__main__":
    unittest.main()
