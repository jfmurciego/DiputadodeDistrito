#!/usr/bin/env python3
"""Admisión estricta de contratos y paquetes (auditoría 18-12: M-A1-02, M-A2-05, M-A2-15).

PROYECTO: Diputado de Distrito
PRUEBA: el digest del manifiesto se compara con el fichero real, el contrato M01-M03 es cerrado y un paquete nuevo lleva identidad.
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Admisión estricta: digest real, contrato cerrado y paquete con identidad
FECHA: 2026-12-18
ESTADO: vigente
CAMBIOS: fichero nuevo.
MOTIVO: H-A1-11 (un manifiesto con digest 000…0 para un fichero existente se admitía; un paquete sin identidad no paraba) y
  H-A2-06 (el validador aceptaba 9 de 16 mutaciones del contrato de nac42). Todo en directorios temporales; los contratos
  reales solo se leen. Los valores esperados son literales (sha256 de ficheros sintéticos calculados con `sha256sum`).
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import copy
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from ddd_core.territory_contract import validate_production_contract

ROOT = Path(__file__).resolve().parents[2]
CONTRATO = ROOT / "motor/territorios/nac42/config/nac42_2025.yaml"
CATALOGO = ROOT / "motor/configuracion/catalogo_territorios_espana_2025.yaml"
M02 = "modulo_02_construir_adyacencias"

SECCIONADO = b"seccionado sintetico\n"
POBLACION = b"poblacion sintetica\n"
SHA_SECCIONADO = "9d8a82e6ea8ad20271c5f9b9b572840878c6081e92c610202e463718b462a5aa"  # sha256sum de SECCIONADO
SHA_POBLACION = "3f36dd554b135538d05c522b0c397b773a8e096f7d3e14ab580551f2b3879887"  # sha256sum de POBLACION
SHA_EXTRACTO = "7343c2b1222d57e7a288a1483e30d08ef3babb01db4cd65813994056fd35dbb0"  # sha256sum de b"padron extracto del territorio\n"
CEROS = "0" * 64
FICHEROS = {"inputs/seccionado_2025.zip": SECCIONADO, "inputs/65034.csv.zip": POBLACION}
MANIFIESTO_BUENO = f"{SHA_SECCIONADO}  inputs/seccionado_2025.zip\n{SHA_POBLACION}  inputs/65034.csv.zip\n"


LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)  # el barrido de 224 contratos con libyaml, si está
_CATALOGO_NAC42: list = []


def _catalogo_minimo() -> str:
    """Catálogo con solo la fila real de nac42 (leer los 64 KB enteros en cada caso multiplicaba el tiempo del módulo)."""
    if not _CATALOGO_NAC42:
        datos = yaml.load(CATALOGO.read_text(encoding="utf-8"), Loader=LOADER)
        filas = list(datos.get("territories") or []) + list(datos.get("pilot_territories") or [])
        _CATALOGO_NAC42.append(yaml.safe_dump({"pilot_territories": [f for f in filas if f["territory_id"] == "nac42"]},
                                              sort_keys=False, allow_unicode=True))
    return _CATALOGO_NAC42[0]


def informe(td: str, mutar=None, *, manifiesto: str | None = MANIFIESTO_BUENO, ficheros: dict | None = None) -> dict:
    """Admisión de una copia de nac42 en un proyecto temporal (raíz = td): catálogo real, manifiesto y ficheros a medida."""
    raiz = Path(td)
    (raiz / "configuracion").mkdir(parents=True, exist_ok=True)
    (raiz / "configuracion" / CATALOGO.name).write_text(_catalogo_minimo(), encoding="utf-8")
    datos = copy.deepcopy(_contrato_vivo())
    if mutar:
        mutar(datos)
    params = raiz / "territorios/nac42/config/nac42_2025.yaml"
    params.parent.mkdir(parents=True, exist_ok=True)
    params.write_text(yaml.safe_dump(datos, sort_keys=False, allow_unicode=True), encoding="utf-8")
    if manifiesto is not None:
        (raiz / "inputs").mkdir(exist_ok=True)
        (raiz / "inputs/MANIFEST.sha256").write_text(manifiesto, encoding="utf-8")
    for rel, contenido in (FICHEROS if ficheros is None else ficheros).items():
        (raiz / rel).parent.mkdir(parents=True, exist_ok=True)
        (raiz / rel).write_bytes(contenido)
    return validate_production_contract(params, expected_territory="nac42")


_CONTRATO: list = []


def _contrato_vivo() -> dict:
    if not _CONTRATO:
        _CONTRATO.append(yaml.load(CONTRATO.read_text(encoding="utf-8"), Loader=LOADER))
    return _CONTRATO[0]


class DigestDeFuentes(unittest.TestCase):
    """M-A1-02: la admisión compara el digest declarado con el sha256 real del fichero cuando existe."""

    def test_control_positivo_con_digest_correcto(self):
        with tempfile.TemporaryDirectory() as td:
            rep = informe(td)
        self.assertEqual(rep["status"], "ADMITTED", rep["errors"])

    def test_manifiesto_con_digest_cero_para_fichero_existente_se_rechaza(self):
        # foto: 2026-12-18 sha256 de los bytes sintéticos SECCIONADO y POBLACION definidos en este módulo (constantes propias, no un fichero vivo)
        manifiesto = f"{CEROS}  inputs/seccionado_2025.zip\n{SHA_POBLACION}  inputs/65034.csv.zip\n"
        with tempfile.TemporaryDirectory() as td:
            rep = informe(td, manifiesto=manifiesto)
        self.assertEqual(rep["status"], "REJECTED")
        errores = [e for e in rep["errors"] if e.startswith("FUENTE_DIGEST_DISTINTO")]
        self.assertEqual(len(errores), 1, rep["errors"])
        self.assertIn("inputs/seccionado_2025.zip", errores[0])
        self.assertIn(CEROS, errores[0])
        self.assertIn(SHA_SECCIONADO, errores[0])  # lo que el fichero tiene de verdad

    def test_fichero_ausente_no_se_compara(self):
        # En la CI el zip nacional no está (solo sus partes): la admisión sigue siendo por checksum declarado.
        manifiesto = f"{CEROS}  inputs/seccionado_2025.zip\n{CEROS}  inputs/65034.csv.zip\n"
        with tempfile.TemporaryDirectory() as td:
            rep = informe(td, manifiesto=manifiesto, ficheros={})
        self.assertEqual(rep["status"], "ADMITTED", rep["errors"])

    def test_el_digest_del_contrato_basta_si_es_el_del_fichero(self):
        # P20 instala en inputs/ el extracto del territorio (su sha va en generation_state.source_inputs) mientras el
        # manifiesto sigue declarando el fichero nacional: el fichero solo tiene que casar con un digest declarado.
        def declarar(datos):
            for item in datos["generation_state"]["source_inputs"]:
                if item["path"] == "inputs/65034.csv.zip":
                    item["sha256"] = SHA_EXTRACTO

        ficheros = {**FICHEROS, "inputs/65034.csv.zip": b"padron extracto del territorio\n"}
        with tempfile.TemporaryDirectory() as td:
            rep = informe(td, declarar, ficheros=ficheros)
        self.assertEqual(rep["status"], "ADMITTED", rep["errors"])
        with tempfile.TemporaryDirectory() as td:  # control negativo: el fichero no casa ni con el manifiesto ni con el contrato
            rep = informe(td, ficheros={**FICHEROS, "inputs/65034.csv.zip": b"otro contenido\n"})
        self.assertTrue(any(e.startswith("FUENTE_DIGEST_DISTINTO") and "inputs/65034.csv.zip" in e for e in rep["errors"]), rep["errors"])

    def test_ruta_repetida_en_el_manifiesto_con_digests_distintos_se_rechaza(self):
        manifiesto = MANIFIESTO_BUENO + f"{CEROS}  inputs/65034.csv.zip\n"
        with tempfile.TemporaryDirectory() as td:
            rep = informe(td, manifiesto=manifiesto)
        self.assertEqual(rep["status"], "REJECTED")
        self.assertTrue(any(e.startswith("MANIFIESTO_RUTA_CONTRADICTORIA") and "inputs/65034.csv.zip" in e for e in rep["errors"]), rep["errors"])

    def test_fuente_sin_checksum_declarado_sigue_fallando(self):
        # Regresión: lo que ya paraba (ruta ni en el manifiesto ni en generation_state.source_inputs) sigue parando.
        def sin_declaracion_del_contrato(datos):
            datos["generation_state"]["source_inputs"] = [
                i for i in datos["generation_state"]["source_inputs"] if i["path"] != "inputs/seccionado_2025.zip"]

        with tempfile.TemporaryDirectory() as td:
            rep = informe(td, sin_declaracion_del_contrato, manifiesto=f"{SHA_POBLACION}  inputs/65034.csv.zip\n")
        self.assertEqual(rep["status"], "REJECTED")
        self.assertTrue(any(e.startswith("fuente sin checksum declarado") and "seccionado_2025.zip" in e for e in rep["errors"]), rep["errors"])


# Las 9 mutaciones del arnés de la auditoría (a2_base_scratch/mut_contract.py) que el validador aceptaba en silencio.
def _m02(clave, valor):
    return lambda d: d["modulos"][M02].__setitem__(clave, valor)


MUTACIONES_CERRADAS = [
    ("borrar working_crs", lambda d: d["modulos"][M02].pop("working_crs"), "M02_WORKING_CRS_AUSENTE"),
    ("borrar min_shared_border_m", lambda d: d["modulos"][M02].pop("min_shared_border_m"), "M02_FRONTERA_MINIMA_INVALIDA"),
    ("min_shared_border_m = 0", _m02("min_shared_border_m", 0), "M02_FRONTERA_MINIMA_INVALIDA"),
    ("predicate intersects", _m02("predicate", "intersects"), "M02_PREDICADO_NO_ADMITIDO"),
    ("working_crs EPSG:4326 (grados)", _m02("working_crs", "EPSG:4326"), "M02_CRS_NO_METRICO"),
    ("require_non_null_population false", lambda d: d["validation"].__setitem__("require_non_null_population", False), "POBLACION_NULA_PERMITIDA"),
    ("source_population_year 2099", lambda d: d["meta"].__setitem__("source_population_year", 2099), "ANIO_POBLACION_INCOHERENTE"),
    ("clave con errata min_shared_border_mm", _m02("min_shared_border_mm", 1.0), "MODULO_CLAVE_DESCONOCIDA"),
    ("clave raíz desconocida foo", lambda d: d.__setitem__("foo", "bar"), "CONTRATO_CLAVE_RAIZ_DESCONOCIDA"),
]


class ContratoCerrado(unittest.TestCase):
    """M-A2-05: las 9 mutaciones aceptadas pasan a rechazadas con su código; el contrato vivo sigue admitido."""

    def test_control_positivo_el_contrato_vivo_se_admite_sin_avisos_nuevos(self):
        with tempfile.TemporaryDirectory() as td:
            rep = informe(td)
        self.assertEqual(rep["status"], "ADMITTED", rep["errors"])
        self.assertEqual(rep["warnings"], [])

    def test_cada_mutacion_se_rechaza_con_su_codigo(self):
        for nombre, mutar, codigo in MUTACIONES_CERRADAS:
            with self.subTest(nombre), tempfile.TemporaryDirectory() as td:
                rep = informe(td, mutar)
                self.assertEqual(rep["status"], "REJECTED", f"{nombre}: {rep['errors']}")
                self.assertTrue(any(e.startswith(codigo) for e in rep["errors"]), f"{nombre}: {rep['errors']}")

    def test_las_mutaciones_ya_rechazadas_siguen_rechazadas(self):
        # Las 7 que el validador ya paraba (K contra el catálogo, techo, suelo, autorización, año, pop_field, techo como texto).
        previas = [
            lambda d: d["territory_contract"].__setitem__("k_districts", 2),
            lambda d: d["territory_contract"].__setitem__("population_cap_ratio", 1.0),
            lambda d: d["territory_contract"].__setitem__("population_floor_ratio", 0.90),
            lambda d: d["meta"].__setitem__("production_authorization", "AUTORIZADO"),
            lambda d: d["meta"].pop("year"),
            lambda d: d["modulos"]["modulo_03_construir_grafo"].__setitem__("pop_field", "POP_2099"),
            lambda d: d["territory_contract"].__setitem__("population_cap_ratio", "1.15"),
        ]
        for i, mutar in enumerate(previas):
            with self.subTest(i), tempfile.TemporaryDirectory() as td:
                self.assertEqual(informe(td, mutar)["status"], "REJECTED")

    def test_working_crs_ausente_es_aviso_solo_en_los_dos_contratos_vivos_que_no_lo_declaran(self):
        # aut02 y aut07 no declaran working_crs (M02 usa EPSG:25830 por defecto): pasan con aviso hasta que se declare.
        # Cualquier otro territorio que lo omita falla (primera fila de MUTACIONES_CERRADAS).
        for tid in ("aut02", "aut07"):
            datos = yaml.safe_load((ROOT / f"motor/territorios/{tid}/config/{tid}_2025.yaml").read_text(encoding="utf-8"))
            self.assertNotIn("working_crs", datos["modulos"][M02], tid)
            rep = validate_production_contract(ROOT / f"motor/territorios/{tid}/config/{tid}_2025.yaml", expected_territory=tid)
            self.assertEqual(rep["status"], "ADMITTED", (tid, rep["errors"]))
            self.assertTrue(any(w.startswith("AVISO M02_WORKING_CRS_AUSENTE_LEGADO") for w in rep["warnings"]), (tid, rep["warnings"]))

    def test_crs_metrico_en_cualquier_forma_de_escritura_y_otros_valores(self):
        for valor, bueno in (("EPSG:3035", True), ("epsg:25830", True), ("EPSG:25828", True), ("EPSG:4258", False),
                             ("EPSG:3857", False), (25830, False), ("ETRS89", False), ("", False)):
            with self.subTest(valor), tempfile.TemporaryDirectory() as td:
                rep = informe(td, _m02("working_crs", valor))
                self.assertEqual(rep["status"] == "ADMITTED", bueno, (valor, rep["errors"]))

    def test_frontera_minima_y_solape_maximo(self):
        casos = [("min_shared_border_m", 1.0, True), ("min_shared_border_m", -1.0, False), ("min_shared_border_m", "1.0", False),
                 ("min_shared_border_m", True, False), ("max_precision_overlap_area_m2", 2.0, True),
                 ("max_precision_overlap_area_m2", 0.0, True), ("max_precision_overlap_area_m2", -0.1, False),
                 ("max_precision_overlap_area_m2", "1", False), ("max_precision_overlap_area_m2", None, False)]
        for clave, valor, bueno in casos:
            with self.subTest(clave=clave, valor=valor), tempfile.TemporaryDirectory() as td:
                rep = informe(td, _m02(clave, valor))
                self.assertEqual(rep["status"] == "ADMITTED", bueno, (clave, valor, rep["errors"]))
        with tempfile.TemporaryDirectory() as td:  # borrar el solape máximo: M02 lo suplía con 1,0 sin decirlo
            rep = informe(td, lambda d: d["modulos"][M02].pop("max_precision_overlap_area_m2"))
        self.assertTrue(any(e.startswith("M02_SOLAPE_MAXIMO_INVALIDO") for e in rep["errors"]), rep["errors"])

    def test_frontera_cero_solo_se_admite_fuera_del_modo_tierra(self):
        # Igual que M02: el umbral > 0 se exige al territorio continental productivo (topology_mode «land» o sin declarar).
        def mutar(d):
            d["modulos"][M02]["min_shared_border_m"] = 0
            d["territory_contract"]["topology_mode"] = "archipelago"
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(informe(td, mutar)["status"], "ADMITTED")

    def test_anios_de_poblacion_coherentes_en_las_tres_declaraciones(self):
        mutaciones = {
            "resolved_source_contract": lambda d: d["resolved_source_contract"]["temporal"].__setitem__("population_year", 2024),
            "filters.year_value": lambda d: d["io"]["input"]["population_cip"]["filters"].__setitem__("year_value", 2024),
        }
        for nombre, mutar in mutaciones.items():
            with self.subTest(nombre), tempfile.TemporaryDirectory() as td:
                rep = informe(td, mutar)
                self.assertTrue(any(e.startswith("ANIO_POBLACION_INCOHERENTE") for e in rep["errors"]), rep["errors"])
        with tempfile.TemporaryDirectory() as td:  # el año como texto en las tres sigue siendo coherente
            def como_texto(d):
                d["meta"]["source_population_year"] = "2025"
                d["resolved_source_contract"]["temporal"]["population_year"] = "2025"
            self.assertEqual(informe(td, como_texto)["status"], "ADMITTED")

    def test_clave_desconocida_en_cada_modulo_01_a_03(self):
        for modulo in ("modulo_01_preparar_base_territorial", M02, "modulo_03_construir_grafo"):
            with self.subTest(modulo), tempfile.TemporaryDirectory() as td:
                rep = informe(td, lambda d, m=modulo: d["modulos"][m].__setitem__("clave_inventada", 1))
                self.assertTrue(any(e.startswith("MODULO_CLAVE_DESCONOCIDA") and modulo in e and "clave_inventada" in e for e in rep["errors"]), rep["errors"])

    def test_plantilla_desconocida_falla_en_admision(self):
        # M-A2-15 (parte de admisión): load_params_yaml deja literal un `{run_nmae}` y la salida iba a otra ruta sin avisar.
        ruta = "territorios/nac42/.cache/ddd/preparacion/{run_nmae}/nac42_2025_m02_adyacencias.jsonl"
        def mutar(d):
            d["modulos"][M02]["out_edges_jsonl"] = ruta
            d["modulos"]["modulo_03_construir_grafo"]["in_edges_jsonl"] = ruta  # la cadena M02→M03 sigue coherente
        with tempfile.TemporaryDirectory() as td:
            rep = informe(td, mutar)
        self.assertEqual(rep["status"], "REJECTED")
        errores = [e for e in rep["errors"] if e.startswith("PLANTILLA_DESCONOCIDA")]
        self.assertTrue(errores and "{run_nmae}" in errores[0] and "modulos.modulo_02_construir_adyacencias.out_edges_jsonl" in errores[0], rep["errors"])
        with tempfile.TemporaryDirectory() as td:  # control positivo: las plantillas conocidas (`{run_name}`) se resuelven y no fallan
            rep = informe(td, lambda d: d["modulos"][M02].__setitem__("out_edges_jsonl", "x/{run_name}/{year}/{run_id}/a.jsonl"))
            self.assertFalse([e for e in rep["errors"] if e.startswith("PLANTILLA_DESCONOCIDA")], rep["errors"])

    def test_los_conjuntos_cerrados_cubren_todos_los_contratos_vivos(self):
        # foto: 2026-12-18 cota mínima (no un cierre exacto) para que el barrido no pase en vacío si la búsqueda deja de casar contratos
        # Barrido barato (solo YAML): ninguna clave de los 224 contratos con `modulos` queda fuera de los conjuntos cerrados.
        from ddd_core import territory_contract as tc

        vistas = {}
        for ruta in sorted({*ROOT.glob("motor/territorios/*/config/**/*.yaml"), *ROOT.glob("motor/configuracion/**/*.yaml")}):
            datos = yaml.load(ruta.read_text(encoding="utf-8"), Loader=LOADER)
            if not isinstance(datos, dict) or "modulos" not in datos:
                continue
            vistas[ruta] = datos
            self.assertEqual(set(datos) - tc.ROOT_KEYS, set(), ruta)
            for modulo, permitidas in tc.MODULE_KEYS.items():
                self.assertEqual(set(datos["modulos"][modulo]) - permitidas, set(), (ruta, modulo))
        self.assertGreaterEqual(len(vistas), 200)


class PaqueteConIdentidad(unittest.TestCase):
    """M-A1-02: un paquete de versión nueva (bundle_schema ≥ 1.1) sin territory_id o edition no sirve; los antiguos, sí."""

    def _paquete(self, td: str, **claves) -> Path:
        paquete = Path(td) / "paquete"
        paquete.mkdir()
        (paquete / "manifest.json").write_text(json.dumps(claves), encoding="utf-8")
        return paquete

    META = {"territory_id": "nac43", "year": 2025}

    def test_paquete_nuevo_sin_identidad_se_para_con_su_codigo(self):
        from herramientas.contrato_m01_desde_paquete import comprobar_identidad

        nuevo = "ddd-prepared-sources-bundle/1.1"
        casos = {
            "sin territory_id": {"edition": 2025, "bundle_schema": nuevo},
            "sin edition": {"territory_id": "nac43", "bundle_schema": nuevo},
            "ni territory_id ni edition": {"bundle_schema": nuevo},
            "territory_id vacío": {"territory_id": "", "edition": 2025, "bundle_schema": nuevo},
            "esquema posterior": {"bundle_schema": "ddd-prepared-sources-bundle/2.0"},
        }
        for nombre, manifiesto in casos.items():
            with self.subTest(nombre), tempfile.TemporaryDirectory() as td:
                with self.assertRaisesRegex(SystemExit, r"^PAQUETE_SIN_IDENTIDAD: .*(territory_id|edition)"):
                    comprobar_identidad(self._paquete(td, **manifiesto), self.META)

    def test_paquete_nuevo_con_identidad_pasa_y_sigue_parando_si_es_de_otro(self):
        from herramientas.contrato_m01_desde_paquete import comprobar_identidad

        nuevo = {"bundle_schema": "ddd-prepared-sources-bundle/1.1"}
        with tempfile.TemporaryDirectory() as td:
            comprobar_identidad(self._paquete(td, territory_id="nac43", edition=2025, **nuevo), self.META)
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaisesRegex(SystemExit, "^PAQUETE_OTRO_TERRITORIO: el paquete es de nac11 y el contrato de nac43"):
                comprobar_identidad(self._paquete(td, territory_id="nac11", edition=2025, **nuevo), self.META)
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaisesRegex(SystemExit, "^PAQUETE_OTRA_EDICION: el paquete es de 2026 y el contrato de 2025"):
                comprobar_identidad(self._paquete(td, territory_id="nac43", edition="2026", **nuevo), self.META)

    def test_paquete_antiguo_conserva_la_excepcion_documentada(self):
        from ddd_core.territorio_ids import id_legacy
        from herramientas.contrato_m01_desde_paquete import comprobar_identidad

        antiguos = {
            "sin bundle_schema ni identidad": {"source_year": 2025},
            "bundle_schema 1.0 sin identidad": {"bundle_schema": "ddd-prepared-sources-bundle/1.0"},
            "sin bundle_schema, id legacy y edición como texto": {"territory_id": id_legacy("nac43"), "edition": "2025"},
            "bundle_schema ilegible": {"bundle_schema": "otra-cosa"},
        }
        for nombre, manifiesto in antiguos.items():
            with self.subTest(nombre), tempfile.TemporaryDirectory() as td:
                comprobar_identidad(self._paquete(td, **manifiesto), self.META)  # no lanza


if __name__ == "__main__":
    unittest.main()
