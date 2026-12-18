#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba del contrato M01-M06 autonómico por época (piloto Castilla y León 2019-11)
VERSIÓN: 1.1.0 · FECHA: 2026-12-14 · ESTADO: candidato
CAMBIOS: 1.1.0: acción `id` y el cableado del ensayo en seco en P00 (el camino nac, intacto).
ANTERIOR: archivo/legacy/tests/test_materializar_epoca_autonomica_v1.0.0_20261214.py
FUNCIÓN: sin red ni geometría; deriva el contrato de aut07 de 2019-11 desde el vigente y comprueba lo que cambia y lo que no.
"""
import copy
import json
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
sys.path.insert(0, str(ROOT / "motor"))
import contrato_epoca_autonomica as cea  # noqa: E402
import materializar_epoca_autonomica as mea  # noqa: E402

BASE = ROOT / "motor/territorios/aut07/config/aut07_2025.yaml"


def datos():
    nac = json.loads((cea.EPOCA_DIR / "contrato_2019_11.json").read_text(encoding="utf-8"))
    aut = json.loads((cea.SALIDA_DIR / "contrato_2019_11.json").read_text(encoding="utf-8"))["comunidades"]["aut07"]
    return yaml.safe_load(BASE.read_text(encoding="utf-8")), nac, aut


def derivar(base, nac, aut, puentes=None, topologia=None):
    return mea.config_aut(base, nac, aut, "aut07", "2019-11", {"seccionado": "a" * 64, "poblacion": "b" * 64}, "cache/s.zip", "cache/p.csv",
                          "c" * 64, 3500, 2364235, base["modulos"]["modulo_02_construir_adyacencias"]["topology_bridges"] if puentes is None else puentes,
                          topologia or [])


class Config(unittest.TestCase):
    # foto: 2026-12-14 fixture sintético del piloto aut07 2019-11; las cifras son de la época, no de un cierre vivo
    def test_cambia_lo_de_la_epoca(self):
        base, nac, aut = datos()
        cfg = derivar(base, nac, aut)
        self.assertEqual(cfg["meta"]["run_name"], "aut07_h2019_11")
        self.assertEqual((cfg["meta"]["year"], cfg["meta"]["source_population_year"], cfg["meta"]["source_section_year"]), (2019, 2020, 2020))
        self.assertEqual(cfg["territory_contract"]["k_districts"], 81)
        self.assertEqual(cfg["validation"]["expected_districts"], 81)
        self.assertEqual(cfg["validation"]["province_districts"], {"05": 5, "09": 12, "24": 16, "34": 5, "37": 11, "40": 5, "42": 3, "47": 18, "49": 6})
        self.assertEqual(cfg["modulos"]["modulo_04_generar_semillas"]["k_districts"], 81)
        self.assertEqual(cfg["modulos"]["modulo_06_consolidar_distritos"]["expected_districts"], 81)
        self.assertIn("expected_population_total_2020", cfg["validation"])
        self.assertNotIn("expected_population_total_2025", cfg["validation"])
        self.assertNotIn("aut07_2025_", json.dumps(cfg["modulos"]))
        self.assertNotIn("POP_2025", json.dumps(cfg["modulos"]))
        self.assertEqual(cfg["generation_state"]["source_inputs"][0]["path"], "cache/s.zip")
        self.assertNotIn("resolved_source_contract", cfg)

    def test_no_cambia_la_politica(self):
        base, nac, aut = datos()
        cfg = derivar(base, nac, aut)
        for clave in ("population_floor_ratio", "population_cap_ratio", "target_tolerance_ratio", "municipality_atomicity_limit_ratio"):
            self.assertEqual(cfg["validation"][clave], base["validation"][clave])
        for clave in ("district_apportionment", "population_floor_ratio", "population_cap_ratio"):
            self.assertEqual(cfg["territory_contract"][clave], base["territory_contract"][clave])

    def test_no_muta_el_contrato_vigente(self):
        base, nac, aut = datos()
        antes = copy.deepcopy(base)
        derivar(base, nac, aut)
        self.assertEqual(base, antes)

    def test_puentes_y_cuenta(self):
        base, nac, aut = datos()
        cfg = derivar(base, nac, aut, puentes=[])
        self.assertEqual(cfg["validation"]["expected_topology_bridges"], 0)
        self.assertEqual(cfg["modulos"]["modulo_02_construir_adyacencias"]["topology_bridges"], [])

    def test_comunidad_no_lista_falla_cerrada(self):
        base, nac, aut = datos()
        with self.assertRaises(mea.ErrorContrato):
            derivar(base, nac, {**aut, "estado": "BLOQUEADA_SUELO", "motivo": "x"})

    def test_cuota_que_no_conserva_k_falla(self):
        base, nac, aut = datos()
        mala = {**aut, "cuota": {**aut["cuota"], "05": 6}}
        with self.assertRaises(mea.ErrorContrato):
            derivar(base, nac, mala)

    def test_puentes_por_provincia(self):
        base, _, _ = datos()
        todos = base["modulos"]["modulo_02_construir_adyacencias"]["topology_bridges"]
        suma = sum(len(mea._base_de_provincia(base, p)["modulos"]["modulo_02_construir_adyacencias"]["topology_bridges"])
                   for p in ("05", "09", "24", "34", "37", "40", "42", "47", "49"))
        self.assertEqual(suma, len(todos))

    def test_poblacion_de_provincia_casa_con_la_geometria(self):
        _, nac, _ = datos()
        tabla = {f"05{i:08d}": {"poblacion": 10, "origen": "dato"} for i in range(3)}
        geo = set(tabla)
        self.assertEqual(len(mea._poblacion_provincia(nac, "05", tabla, geo)), 3)
        with self.assertRaises(mea.ErrorContrato):
            mea._poblacion_provincia(nac, "05", tabla, geo | {"0599999999"})


class IdYEnsayoP00(unittest.TestCase):
    def test_id_valido_y_cerrado(self):
        r = mea.identificar("aut07_h2019_11")
        self.assertEqual((r["epoca"], r["comunidad"], r["clave"], r["cpro"]), ("2019-11", "aut07", "201911", "05"))
        for malo in ("nac07_h2019_11", "aut07", "aut07_h2019_12", "aut99_h2019_11", "aut04_h2019_11", "aut01_h2019_11"):
            with self.assertRaises(mea.ErrorContrato, msg=malo):
                mea.identificar(malo)

    def test_p00_solo_anade_la_rama_autonomica(self):
        t = (ROOT / ".github/workflows/p00-campana.yml").read_text(encoding="utf-8")
        # rama del plan: solo en el ensayo en seco y sin publicar
        self.assertIn("materializar_epoca_autonomica.py id --id", t)
        self.assertIn("solo valen en «Ensayo en seco de la época»", t)
        # el camino nacional sigue donde estaba: ids, filtro y cadena de contrato_historico_epoca
        for linea in ('historico_epoca_r2.py ids --territorios "$TERRITORIOS"', "historico_epoca_r2.py filtrar --clave",
                      "contrato_historico_epoca.py cadena --eleccion", 'bajar_fuentes.sh "$ELECCION" "${TERRITORIO#nac}" fuentes_epoca'):
            self.assertIn(linea, t)
        # la rama autonómica no añade secretos: solo el paso que ya tenía las llaves de R2 la ejecuta
        self.assertEqual(t.count("python motor/herramientas/materializar_epoca_autonomica.py cadena"), 1)  # sin contar la cabecera
        self.assertEqual(t.count("python motor/herramientas/electoral_epoca_autonomica.py --epoca"), 1)
        self.assertEqual(t.count('if [[ "${AUT:-}" == true ]]'), 1)
        self.assertEqual(t.count("AUT: ${{ matrix.aut }}"), 1)


if __name__ == "__main__":
    unittest.main()
