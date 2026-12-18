"""PROYECTO: Diputado de Distrito
PRUEBA: M-A2-12 (auditoría 2026-12-18), la auditoría de K se genera y se recalcula sin usar el código del motor.
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: `motor/configuracion/auditoria_reparto_k.json` estaba escrito a mano y su test comparaba el JSON consigo mismo.
  Aquí catálogo + política + tabla 65034 (los tres versionados) se leen con `yaml`/`csv`, Hamilton y el sesgo de carga se
  recalculan con `fractions.Fraction` y se exige: (1) que `generar_auditoria_reparto_k` dé justo eso en los 66 territorios
  con reparto provincial (los otros 5 de los 71 reparten por componentes físicos); (2) que el JSON vigente coincida; (3) que
  una edición a mano (población, distritos, K, provincias) se detecte. El informe de `auditar_sesgo_reparto_k` se contrasta
  con las cifras del documento C-04 (4,546 % Teruel, 9,674 % Palencia, 0,190 % Cáceres).
"""
from __future__ import annotations

import copy
import csv
import functools
import hashlib
import json
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

import yaml

from herramientas.auditar_sesgo_reparto_k import build_report
from herramientas.generar_auditoria_reparto_k import comprobar, construir, main

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "motor/configuracion"
VIGENTE = CONFIG / "auditoria_reparto_k.json"
COMPONENTES = ["aut04", "aut05", "nac07", "nac35", "nac38"]


def _hamilton_fraction(poblaciones: dict, k: int) -> dict:
    total = sum(poblaciones.values())
    cuota = {c: Fraction(k * p, total) for c, p in poblaciones.items()}
    base = {c: q.numerator // q.denominator for c, q in cuota.items()}
    orden = sorted(cuota, key=lambda c: (cuota[c] - base[c], poblaciones[c], c), reverse=True)
    out = dict(base)
    for c in orden[: k - sum(base.values())]:
        out[c] += 1
    return out


@functools.lru_cache(maxsize=None)
def esperado_independiente() -> dict:
    """{territorio: (K, {provincia: (población, distritos)})} para los territorios con reparto provincial (no se muta)."""
    cat = yaml.safe_load((CONFIG / "catalogo_territorios_espana_2025.yaml").read_text(encoding="utf-8"))
    modos = {t: v.get("partition_mode") for t, v in
             yaml.safe_load((CONFIG / "politica_generacion_territorial_2025.yaml").read_text(encoding="utf-8"))["territories"].items()}
    filas = [x for x in (CONFIG / "contraste_poblacion_seccion_2025_rd1117.csv").read_text(encoding="utf-8").splitlines()
             if not x.startswith("#")]
    habitantes = {f["codigo"]: int(f["poblacion_65034_suma_secciones_2025"]) for f in csv.DictReader(filas)}
    out = {}
    for t in cat["territories"] + cat["pilot_territories"]:
        tid = t["territory_id"]
        if tid[:3] not in ("aut", "nac") or modos[tid] != "province_hamilton":
            continue
        pob = {cp: habitantes[cp] for cp in t["province_codes"]}
        reparto = _hamilton_fraction(pob, t["k_districts"])
        out[tid] = (t["k_districts"], {cp: (pob[cp], reparto[cp]) for cp in pob})
    return out


def diferencias_con_el_recalculo(payload: dict) -> list:
    """Lo que un JSON de auditoría dice y el recalculo independiente no (vacío = coincide)."""
    esperado = esperado_independiente()
    difs = []
    for t in payload["territories"]:
        if t["territory_id"] not in esperado:
            difs.append((t["territory_id"], "territorio sin reparto provincial"))
            continue
        k, provincias = esperado[t["territory_id"]]
        if int(t["k_districts"]) != k:
            difs.append((t["territory_id"], "K", t["k_districts"], k))
        obtenido = {cp: (int(v["population"]), int(v["districts"])) for cp, v in t["provinces"].items()}
        if obtenido != provincias:
            difs.append((t["territory_id"], "provincias", obtenido, provincias))
    return difs


def sesgo_independiente(provincias: dict, k: int) -> dict:
    """{provincia: Fraction}: (población/distritos)/(población territorial/K) − 1, exacto."""
    total = sum(p for p, _ in provincias.values())
    return {cp: Fraction(p, d) / Fraction(total, k) - 1 for cp, (p, d) in provincias.items()}


class AuditoriaGenerada(unittest.TestCase):
    def test_el_generador_da_justo_el_recalculo_independiente_en_66_territorios(self):
        generado = construir()
        esperado = esperado_independiente()
        # foto: 2026-12-18 los 71 territorios AUT/NAC del catálogo 2025: 66 con reparto provincial y 5 por componentes
        self.assertEqual(len(esperado), 66)
        self.assertEqual([t["territory_id"] for t in generado["territories"]], list(esperado))
        self.assertEqual(sorted(n["territory_id"] for n in generado["no_auditados"]), COMPONENTES)
        self.assertEqual(len(generado["territories"]) + len(generado["no_auditados"]), 71)
        self.assertEqual(diferencias_con_el_recalculo(generado), [])

    def test_k_del_catalogo_conservado_y_reparto_que_suma_k(self):
        generado = construir()
        # K del Congreso 407 menos Baleares (10), Las Palmas (10) y Santa Cruz de Tenerife (9), que reparten por componentes.
        self.assertEqual(sum(t["k_districts"] for t in generado["territories"] if t["territory_id"].startswith("nac")), 378)
        for t in generado["territories"]:
            self.assertEqual(sum(v["districts"] for v in t["provinces"].values()), t["k_districts"], t["territory_id"])

    def test_anota_el_sha256_de_las_tres_fuentes_y_es_reproducible(self):
        generado = construir()
        for clave, nombre in (("catalogo", "catalogo_territorios_espana_2025.yaml"),
                              ("poblacion_65034", "contraste_poblacion_seccion_2025_rd1117.csv"),
                              ("politica", "politica_generacion_territorial_2025.yaml")):
            self.assertEqual(generado["generated_from"][clave]["sha256"], hashlib.sha256((CONFIG / nombre).read_bytes()).hexdigest())
        self.assertEqual(json.dumps(construir(), sort_keys=True), json.dumps(generado, sort_keys=True))

    def test_la_herramienta_escribe_el_json_y_lo_comprueba(self):
        with tempfile.TemporaryDirectory() as tmp:
            salida = Path(tmp) / "auditoria.json"
            self.assertEqual(main(["--salida", str(salida)]), 0)
            escrito = json.loads(salida.read_text(encoding="utf-8"))
            self.assertEqual(diferencias_con_el_recalculo(escrito), [])
            self.assertEqual(main(["--comprobar", str(salida)]), 0)


class JsonVigente(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vigente = json.loads(VIGENTE.read_text(encoding="utf-8"))

    def test_el_json_vigente_coincide_con_lo_recalculado(self):
        self.assertEqual([t["territory_id"] for t in self.vigente["territories"]], ["aut02", "aut07", "aut11"])
        self.assertEqual(diferencias_con_el_recalculo(self.vigente), [])

    def test_el_json_vigente_coincide_con_lo_que_genera_la_herramienta(self):
        self.assertEqual(comprobar(self.vigente), [])
        self.assertEqual(main(["--comprobar", str(VIGENTE)]), 0)

    def test_una_edicion_a_mano_se_detecta(self):
        ediciones = {
            "población +1": lambda t: t["provinces"]["44"].__setitem__("population", t["provinces"]["44"]["population"] + 1),
            "distritos permutados con la misma suma": lambda t: (t["provinces"]["44"].__setitem__("districts", 8),
                                                                  t["provinces"]["22"].__setitem__("districts", 10)),
            "K cambiado": lambda t: t.__setitem__("k_districts", 68),
            "provincia quitada": lambda t: t["provinces"].pop("22"),
        }
        for nombre, editar in ediciones.items():
            copia = copy.deepcopy(self.vigente)
            editar(next(t for t in copia["territories"] if t["territory_id"] == "aut02"))
            self.assertNotEqual(diferencias_con_el_recalculo(copia), [], nombre)
            self.assertNotEqual(comprobar(copia), [], nombre)
            with tempfile.TemporaryDirectory() as tmp:
                ruta = Path(tmp) / "editado.json"
                ruta.write_text(json.dumps(copia), encoding="utf-8")
                self.assertEqual(main(["--comprobar", str(ruta)]), 1, nombre)

    def test_un_territorio_con_reparto_por_componentes_no_se_acepta_como_provincial(self):
        copia = copy.deepcopy(self.vigente)
        copia["territories"].append({"territory_id": "aut05", "status": "x", "source": "x", "k_districts": 70,
                                     "provinces": {"35": {"population": 1171547, "districts": 36}, "38": {"population": 1, "districts": 34}}})
        self.assertNotEqual(diferencias_con_el_recalculo(copia), [])
        self.assertNotEqual(comprobar(copia), [])


class SesgoDeCarga(unittest.TestCase):
    def _comparar(self, payload: dict):
        informe = build_report(payload)
        for t in informe["territories"]:
            esperado = esperado_independiente()[t["territory_id"]]
            sesgos = sesgo_independiente(esperado[1], esperado[0])
            for fila in t["provinces"]:
                exacto = sesgos[fila["province_code"]]
                # el informe redondea a 9 decimales: |informe − exacto| ≤ 0,5·10⁻⁹
                self.assertLessEqual(abs(Fraction(fila["population_load_bias"]) - exacto), Fraction(5, 10**10) + Fraction(1, 10**15),
                                     (t["territory_id"], fila["province_code"]))
            peor = max(sesgos, key=lambda cp: (abs(sesgos[cp]), cp))
            self.assertEqual(t["worst_province_code"], peor, t["territory_id"])

    def test_sesgo_del_json_vigente_recalculado_con_fraction(self):
        self._comparar(json.loads(VIGENTE.read_text(encoding="utf-8")))

    def test_sesgo_de_los_66_territorios_generados_recalculado_con_fraction(self):
        self._comparar(construir())

    def test_cifras_del_documento_c04(self):
        # archivo/docs/AUDITORIA_C04_SESGO_REPARTO_K.md: máximo absoluto y provincia de Aragón, Castilla y León y Extremadura.
        informe = {t["territory_id"]: t for t in build_report(json.loads(VIGENTE.read_text(encoding="utf-8")))["territories"]}
        for tid, (porcentaje, provincia) in {"aut02": ("4.546", "44"), "aut07": ("9.674", "34"), "aut11": ("0.190", "10")}.items():
            self.assertEqual(f"{informe[tid]['maximum_absolute_population_load_bias'] * 100:.3f}", porcentaje, tid)
            self.assertEqual(informe[tid]["worst_province_code"], provincia, tid)


if __name__ == "__main__":
    unittest.main()
