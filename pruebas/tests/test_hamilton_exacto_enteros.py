"""PROYECTO: Diputado de Distrito
PRUEBA: M-A2-06 (auditoría 2026-12-18), el reparto de Hamilton de `materializar_contrato_generacion` es exacto (enteros).
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: `hamilton` y `component_hamilton` calculaban la cuota en coma flotante: con restos iguales el ruido de redondeo
  decidía el último escaño en contra del propio desempate (resto, población, clave; los tres descendentes): 1.060 de 200.000
  repartos aleatorios (0,53 %). Ahora cociente y resto salen de `divmod(k·p, T)` y se comparan como enteros.
Valor esperado de una fuente independiente: una referencia con `fractions.Fraction` escrita aquí (no recalcula con el código
del motor), los repartos guardados en los contratos `_2025` versionados (los produjo la versión anterior) y literales.
"""
from __future__ import annotations

import csv
import random
import unittest
from fractions import Fraction
from pathlib import Path

import yaml

from herramientas.materializar_contrato_generacion import component_hamilton, hamilton

ROOT = Path(__file__).resolve().parents[2]
CATALOGO = ROOT / "motor/configuracion/catalogo_territorios_espana_2025.yaml"
CONTRASTE = ROOT / "motor/configuracion/contraste_poblacion_seccion_2025_rd1117.csv"
CASOS = 200_000
SEMILLA = 7


def hamilton_referencia(poblaciones: dict, k: int) -> dict:
    """Hamilton con Fraction: cuota exacta k·p/T, parte entera y los mayores restos.

    Desempate (el vigente): resto, población y clave, los tres de mayor a menor.
    """
    total = sum(poblaciones.values())
    cuota = {c: Fraction(k * p, total) for c, p in poblaciones.items()}
    base = {c: q.numerator // q.denominator for c, q in cuota.items()}
    orden = sorted(cuota, key=lambda c: (cuota[c] - base[c], poblaciones[c], c), reverse=True)
    out = dict(base)
    for c in orden[: k - sum(base.values())]:
        out[c] += 1
    return out


def _caso_aleatorio(rng: random.Random) -> tuple[dict, int]:
    """Poblaciones múltiplos de una base común: producen restos iguales (empates exactos) a menudo."""
    m = rng.randint(2, 9)
    k = rng.randint(m, 60)
    base = rng.choice([1, 10, 100, 1000, 120000])
    return {f"{i:02d}": rng.randint(1, 50) * base for i in range(m)}, k


def _poblaciones_65034() -> dict:
    filas = [linea for linea in CONTRASTE.read_text(encoding="utf-8").splitlines() if not linea.startswith("#")]
    return {f["codigo"]: int(f["poblacion_65034_suma_secciones_2025"]) for f in csv.DictReader(filas)}


def _territorios_71() -> list:
    cat = yaml.safe_load(CATALOGO.read_text(encoding="utf-8"))
    return [t for t in cat["territories"] + cat["pilot_territories"] if t["territory_id"][:3] in ("aut", "nac")]


def _contrato(territorio: str) -> dict:
    ruta = ROOT / "motor/territorios" / territorio / "config" / f"{territorio}_2025.yaml"
    return yaml.safe_load(ruta.read_text(encoding="utf-8"))


class HamiltonLiterales(unittest.TestCase):
    def test_empate_de_restos_lo_decide_la_poblacion_no_el_ruido(self):
        # Cinco restos iguales a 2/3 y cuatro escaños por repartir: ganan las cuatro de mayor población ('06', '02', '03',
        # '05'); '00' (200 hab.) queda fuera. Con coma flotante el ruido daba el escaño a '00' y se lo quitaba a '06'.
        pob = {"00": 200, "01": 3000, "02": 2300, "03": 1100, "04": 4000, "05": 800, "06": 3200, "07": 400}
        esperado = {"00": 0, "01": 10, "02": 8, "03": 4, "04": 13, "05": 3, "06": 11, "07": 1}
        self.assertEqual(hamilton(pob, 50), esperado)

    def test_empate_total_se_resuelve_por_clave_descendente(self):
        self.assertEqual(hamilton({"A": 100, "B": 100, "C": 100}, 2), {"A": 0, "B": 1, "C": 1})

    def test_reparto_de_aragon_documentado(self):
        # Huesca 11, Teruel 7, Zaragoza 49 (M04_SOLUCION_INICIAL.md, 65034 de 2025).
        self.assertEqual(hamilton({"22": 230087, "44": 136091, "50": 998443}, 67), {"22": 11, "44": 7, "50": 49})

    def test_entradas_invalidas_siguen_fallando(self):
        with self.assertRaises(ValueError):
            hamilton({"A": 0, "B": 0}, 3)
        with self.assertRaises(ValueError):
            hamilton({"A": 1, "B": 1}, 0)


class HamiltonPropiedad(unittest.TestCase):
    def test_200000_repartos_aleatorios_sin_divergencias_con_fraction(self):
        rng = random.Random(SEMILLA)
        divergencias = []
        empates_en_el_corte = 0
        for _ in range(CASOS):
            pob, k = _caso_aleatorio(rng)
            obtenido = hamilton(pob, k)
            esperado = hamilton_referencia(pob, k)
            if obtenido != esperado:
                divergencias.append((pob, k, obtenido, esperado))
            # Control de que el generador ejerce el desempate: restos del último escaño y del primero fuera, iguales.
            total = sum(pob.values())
            restos = sorted((k * p) % total for p in pob.values())
            faltan = k - sum((k * p) // total for p in pob.values())
            if 0 < faltan < len(pob) and restos[len(pob) - faltan] == restos[len(pob) - faltan - 1]:
                empates_en_el_corte += 1
        self.assertEqual(divergencias[:3], [], f"{len(divergencias)} divergencias de {CASOS}")
        self.assertGreater(empates_en_el_corte, 5000, "el generador casi no produce empates en el corte")

    def test_reparto_base_de_component_hamilton_es_exacto(self):
        # Con un suelo ínfimo el paso del suelo no actúa: queda un asiento por componente más Hamilton del resto.
        rng = random.Random(SEMILLA + 1)
        for _ in range(30_000):
            pob, k = _caso_aleatorio(rng)
            q, exentas = component_hamilton(pob, k, 1e-6)
            resto = hamilton_referencia(pob, k - len(pob))
            self.assertEqual(q, {c: 1 + resto[c] for c in pob}, (pob, k))
            self.assertEqual(exentas, [])


class HamiltonTerritoriosReales(unittest.TestCase):
    """Ningún K cambia con los 71 territorios del catálogo (52 provincias del Congreso y 19 autonomías)."""

    def test_k_del_congreso_suma_407_y_sale_de_la_formula_con_enteros(self):
        poblacion = _poblaciones_65034()
        nacionales = [t for t in _territorios_71() if t["territory_id"].startswith("nac")]
        self.assertEqual(len(nacionales), 52)
        for t in nacionales:
            (cp,) = t["province_codes"]
            self.assertEqual(t["k_districts"], max(1, (poblacion[cp] + 60000) // 120000), t["territory_id"])
        self.assertEqual(sum(t["k_districts"] for t in nacionales), 407)

    def test_autonomias_con_reparto_provincial_reproducen_el_guardado_en_el_contrato(self):
        poblacion = _poblaciones_65034()
        multiprovinciales = [
            t for t in _territorios_71()
            if t["territory_id"].startswith("aut") and len(t["province_codes"]) > 1
            and _contrato(t["territory_id"])["territory_contract"]["district_apportionment"] == "hamilton"
        ]
        self.assertEqual(
            sorted(t["territory_id"] for t in multiprovinciales),
            ["aut01", "aut02", "aut07", "aut08", "aut09", "aut10", "aut11", "aut12", "aut16"],
        )
        for t in multiprovinciales:
            pob = {cp: poblacion[cp] for cp in t["province_codes"]}
            guardado = {cp: int(n) for cp, n in _contrato(t["territory_id"])["validation"]["province_districts"].items()}
            self.assertEqual(hamilton(pob, t["k_districts"]), guardado, t["territory_id"])
            self.assertEqual(hamilton_referencia(pob, t["k_districts"]), guardado, t["territory_id"])
            self.assertEqual(sum(guardado.values()), t["k_districts"], t["territory_id"])

    def test_componentes_insulares_sin_reparto_fijado_reproducen_el_guardado(self):
        # Baleares (aut04), Canarias (aut05) y Santa Cruz de Tenerife (nac38): Hamilton por componentes. Baleares y Las
        # Palmas del Congreso (nac07, nac35) llevan `component_districts` fijado por el propietario: no pasan por Hamilton.
        for tid in ("aut04", "aut05", "nac38"):
            c = _contrato(tid)
            guardado = {k: int(n) for k, n in c["validation"]["province_districts"].items()}
            q, _ = component_hamilton(
                c["validation"]["partition_populations"], c["territory_contract"]["k_districts"],
                float(c["territory_contract"]["population_floor_ratio"]),
            )
            self.assertEqual(q, guardado, tid)


if __name__ == "__main__":
    unittest.main()
