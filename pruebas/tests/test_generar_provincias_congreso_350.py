"""Versión 1.0.3; 2026-12-05; candidato. Anterior: archivo/legacy/tests/test_generar_provincias_congreso_350_v1.0.2_20261205.py
Cambio 1.0.3 (T-730): marca «# foto» en test_contract_changes_only_identity_paths_and_k (guardián T-728).
Cambio 1.0.2 (T-637): el gemelo se compara con su 407 solo mientras los dos están en la misma referencia temporal. Cuando la
  campaña regenera el 407 con 2025 (D-236; nac43, P00 46776024414), el gemelo (K de los escaños de 2023, D-19) conserva su
  referencia y se comprueba que es coherente con ella (rutas y filtro de año).
Cambio 1.0.1: T-591a-3c: se retira `lanzar` de legislatura_vigente (solo lo usaba el Gestor, T-591a-2); sus aserciones, con su gemelo en la P00.
Origen 1.0.0: nuevo, sin predecesor (T-102, decisión D-19).
Coherencia del producto paralelo «Congreso 350»: cada gemelo `congreso350_<prov>` toma K de los escaños reales
de 2023 (CSV oficial BOE-A-2023-18907), copia del 407 todo lo que gobierna M01–M03 y los límites de población,
no toca los 407 y nunca publica desde el Gestor (D-18).
"""
from __future__ import annotations

import csv
import hashlib
import sys
import unittest
from pathlib import Path

import yaml

from ddd_core.territorio_ids import id_legacy  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "motor/herramientas"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from herramientas import generar_provincias_congreso_350 as g350  # noqa: E402
from herramientas.catalogo_territorios import load_pilot_territories, selector_labels  # noqa: E402
import clave_eleccion as ce  # noqa: E402
import legislatura_vigente as lv  # noqa: E402

M01_M03 = ("modulo_01_preparar_base_territorial", "modulo_02_construir_adyacencias", "modulo_03_construir_grafo")


def _load(rel: str) -> dict:
    return yaml.safe_load((ROOT / rel).read_text(encoding="utf-8")) or {}


class Congreso350Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.twins = {p["territory_id"]: p for p in g350.provinces(ROOT)}
        cls.pilots = {p["territory_id"]: p for p in load_pilot_territories()}
        cls.csv_sha = hashlib.sha256((ROOT / "motor" / g350.SEATS).read_bytes()).hexdigest()

    def test_k_is_the_official_2023_seat_count(self):
        seats = {}
        with (ROOT / "motor" / g350.SEATS).open(encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                seats[row["codigo"]] = int(row["escanos_circunscripcion"])
        self.assertEqual(350, sum(seats.values()))
        self.assertEqual(49, len(self.twins))
        self.assertEqual(set(seats) - g350.INSULAR, {p["code"] for p in self.twins.values()})
        for p in self.twins.values():
            self.assertEqual(seats[p["code"]], p["k"])
        self.assertEqual(37, self.twins["congreso350_madrid"]["k"])  # 2023, no los 38 de 2026
        self.assertEqual(2, self.twins["congreso350_soria"]["k"])
        self.assertEqual(1, self.twins["congreso350_ceuta"]["k"])

    def test_every_twin_is_declared_and_idempotent(self):
        self.assertEqual(set(self.twins), {t for t, r in self.pilots.items() if r.get("batch") == g350.VARIANT})
        self.assertEqual(set(), {p["territory_id"] for p in g350.provinces(ROOT)} - g350.declared(ROOT))

    def test_declarations_agree_and_407_untouched(self):
        policy = _load("motor/configuracion/politica_generacion_territorial_2025.yaml")["territories"]
        matrix = {r["territory_id"]: r for r in _load("motor/configuracion/preparacion_legislatura_vigente.yaml")["territories"]}
        registry = _load("motor/configuracion/registro_electoral.yaml")["territories"]
        infoe = _load("motor/configuracion/contratos_infoelectoral.yaml")["contracts"]
        labels = set(selector_labels())
        for tid, p in self.twins.items():
            with self.subTest(territory=tid):
                parent = p["source_id"]
                pilot = self.pilots[tid]
                self.assertEqual((p["k"], f"R{p['code']}", g350.VARIANT), (pilot["k_districts"], pilot["pilot_code"], pilot["scope"]))
                self.assertEqual(parent, pilot["parent_territory_id"])
                self.assertEqual(p["k_407"], self.pilots[parent]["k_districts"])  # el 407 no cambia
                self.assertEqual(p["k"], policy[tid]["k"])
                self.assertEqual("norma", policy[tid]["k_source"])
                self.assertIn(self.csv_sha, policy[tid]["rationale"])
                limits = dict(policy[tid]["population_limits"])
                parent_limits = dict(policy[parent]["population_limits"])
                for key in ("population_floor_ratio", "population_cap_ratio", "target_tolerance_ratio",
                            "municipality_atomicity_limit_ratio"):
                    self.assertEqual(parent_limits[key], limits[key], key)
                election_id = f"{tid}_2023-07-23"
                self.assertEqual(election_id, matrix[tid]["election_id"])
                self.assertEqual(election_id, registry[tid]["election_id"])
                twin_infoe = dict(infoe[election_id])
                parent_infoe = dict(infoe[f"{id_legacy(parent)}_2023-07-23"])  # T-220: election_id con el id viejo
                self.assertEqual(tid, twin_infoe.pop("territory_id"))
                parent_infoe.pop("territory_id")
                self.assertEqual(parent_infoe, twin_infoe)
                self.assertIn(pilot["name"], labels)

    # foto: 2026-12-05 2023 es la referencia de los escaños BOE-A-2023-18907 (D-19); el test ya tolera que el 407 se regenere con otra referencia (T-637)
    def test_contract_changes_only_identity_paths_and_k(self):
        for tid, p in self.twins.items():
            with self.subTest(territory=tid):
                parent = p["source_id"]
                twin = _load(f"motor/territorios/{tid}/config/{tid}_2025.yaml")
                ref = yaml.safe_load(g350._rename((ROOT / f"motor/territorios/{parent}/config/{parent}_2025.yaml")
                                                  .read_text(encoding="utf-8"), p))
                k = p["k"]
                self.assertEqual(k, twin["territory_contract"]["k_districts"])
                self.assertEqual(k, twin["modulos"]["modulo_04_generar_semillas"]["k_districts"])
                self.assertEqual(k, twin["modulos"]["modulo_06_consolidar_distritos"]["expected_districts"])
                self.assertEqual(k, twin["validation"]["expected_districts"])
                self.assertEqual({p["code"]: k}, twin["validation"]["province_districts"])
                self.assertIn(self.csv_sha, twin["territory_contract"]["k_reference_source"])
                anios_ref = (ref["meta"]["source_population_year"], ref["meta"]["source_section_year"])
                anios_twin = (twin["meta"]["source_population_year"], twin["meta"]["source_section_year"])
                if anios_ref != anios_twin:  # T-637: el 407 ya se regeneró con otra referencia; el gemelo conserva la suya
                    self.assertEqual(anios_twin, (2023, 2023))
                    self.assertEqual(twin["io"]["input"]["seccionado"]["path"], "inputs/seccionado_2023.zip")
                    self.assertEqual(twin["io"]["input"]["population_cip"]["filters"]["year_value"], 2023)
                    continue
                # Lo que gobierna M01–M03 es idéntico al 407: mismo grafo (prueba local de Soria: sha igual).
                for mod in M01_M03:
                    self.assertEqual(ref["modulos"][mod], twin["modulos"][mod], mod)
                self.assertEqual(ref["io"]["input"], twin["io"]["input"])
                for key in ("population_floor_ratio", "population_cap_ratio", "municipality_atomicity_limit_ratio",
                            "population_floor_exempt_partitions"):
                    self.assertEqual(ref["validation"].get(key), twin["validation"].get(key), key)

    def test_election_key_and_whole_election_excludes_twins(self):
        units = ce.load_units(ROOT)
        self.assertEqual([], ce.validate(units))
        self.assertEqual(["congreso350_soria"], [u["territory_id"] for u in ce.expand("ES-NAC-R42-20230723", units)])
        whole = ce.expand("ES-NAC-20261129", units)  # T-594: la vigente es 2026 (datos oficiales pendientes)
        self.assertEqual(52, len(whole))
        self.assertFalse(any(u["territory_id"].startswith(g350.PREFIX) for u in whole))
        import tempfile
        from tests.test_t568_vigente_2026 import raiz_2023
        with tempfile.TemporaryDirectory() as td:  # la clave de 2023, sobre el registro de 2023 congelado
            units_2023 = ce.load_units(raiz_2023(Path(td)))
            self.assertEqual([], ce.validate(units_2023))
            whole_2023 = ce.expand("ES-NAC-20230723", units_2023)
        self.assertEqual(52, len(whole_2023))
        self.assertFalse(any(u["territory_id"].startswith(g350.PREFIX) for u in whole_2023))

    def test_gestor_scope_and_no_publication(self):
        cfg = lv.build_config(ROOT)
        self.assertEqual(lv.load_config(ROOT), cfg)  # legislatura_vigente.yaml regenerado
        self.assertEqual(49, cfg["totales"][lv.VARIANT])
        sel = lv.select(cfg, "congreso 350", ["Soria", "47", "congreso350_madrid"])
        self.assertEqual({"congreso350_soria", "congreso350_valladolid", "congreso350_madrid"},
                         {r["territory_id"] for r in sel})
        self.assertEqual(71, len(lv.select(cfg, "legislatura completa", [])))
        self.assertEqual(52, len(lv.select(cfg, "nacional", [])))
        # T-591a-3c: se retiran las aserciones sobre la 00/Legislatura (función retirada con el Gestor (T-591a-2, #1148): `legislatura_vigente lanzar` solo lo ejecutaba el Gestor; el lanzamiento es «Comprobar y lanzar» de P00 Campaña; gemelo: tests.test_t268_guarda_350.GuardaTerritorio350P00 (los congreso350 no entran en la P00)).


if __name__ == "__main__":
    unittest.main()
