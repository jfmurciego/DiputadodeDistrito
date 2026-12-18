#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba del paquete de país (M-A9GOB-07)
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Paquete de país: validación, rechazo de mutados y equivalencia con M01-M06
FECHA: 2026-12-18
ESTADO: candidato
FUNCIÓN: (a) el pack `es` valida contra `country_pack.schema.json`; (b) los packs mutados (campo obligatorio ausente, anchura de clave
  incoherente, rol desconocido, errata, duplicados) se rechazan con un mensaje claro; (c) EQUIVALENCIA: el pack `es` coincide con lo que
  M01-M06 leen hoy: columnas y roles del contrato vivo de nac22 (y el vocabulario de todos los contratos vivos), valores por defecto y anchuras
  del código de M01/M03 leídos por AST, estructura de la clave y nombres de columna contra la salida real de M01 de Aragón (1463 secciones),
  catálogo de fuentes y escaños oficiales; (d) el módulo `ddd_core.country_pack` no lo importa nada del motor ni entra en las huellas M04/M05.
  Los valores esperados están escritos a mano (fuente: el código o el dato oficial que se cita en cada prueba), no recalculados con el
  módulo que se prueba.
CAMBIOS: fichero nuevo.
MOTIVO: M-A9GOB-07 (auditoría 18-12-2026): paquete de país `es` sin cambio de comportamiento del motor.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import ast
import copy
import csv
import re
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "motor") not in sys.path:  # la CI ya lo pone en PYTHONPATH; así también corre suelta
    sys.path.append(str(ROOT / "motor"))

from ddd_core import country_pack as cp  # noqa: E402

PACK_ES = ROOT / "paises" / "es" / "pack.yaml"
NAC22 = ROOT / "motor/territorios/nac22/config/nac22_2025.yaml"
MODULOS = ROOT / "motor" / "modulos"
M01 = MODULOS / "01_preparar_base_territorial.py"
M03 = MODULOS / "03_construir_grafo.py"

# Nombres de columna de la cartografía censal del INE que puede nombrar un módulo (más la clave interna y la población POP_<año>).
RX_CAMPO_INE = re.compile(r"CUSEC_KEY|C(?:USEC|UMUN|UDIS|PRO|MUN|DIS|SEC|CA)|N(?:PRO|MUN|CA)|POP_[0-9]{4}")


def datos_es() -> dict:
    return copy.deepcopy(yaml.safe_load(PACK_ES.read_text(encoding="utf-8")))


def literales_de_campo(texto: str) -> set[str]:
    """Literales de texto del código que son nombres de columna INE (AST: ni comentarios ni docstrings largos)."""
    arbol = ast.parse(texto)
    return {n.value for n in ast.walk(arbol)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and RX_CAMPO_INE.fullmatch(n.value)}


def anchuras_en_codigo(texto: str) -> tuple[set[int], set[int]]:
    """Argumentos enteros de `.zfill(n)` y topes constantes de cortes `[:n]` del código."""
    zfill, cortes = set(), set()
    for n in ast.walk(ast.parse(texto)):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "zfill" \
                and n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, int):
            zfill.add(n.args[0].value)
        if isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Slice) and n.slice.lower is None \
                and isinstance(n.slice.upper, ast.Constant) and isinstance(n.slice.upper.value, int):
            cortes.add(n.slice.upper.value)
    return zfill, cortes


class ValidaElPackEs(unittest.TestCase):
    def test_el_pack_es_valida_contra_el_esquema(self):
        self.assertEqual(cp.validar_pack(datos_es()), [])
        pack = cp.cargar_pack_de_pais("ES")
        self.assertEqual(pack.iso3166_1, "ES")
        self.assertEqual(pack.datos["schema"], "ddd-country-pack/1.0")

    def test_todo_pack_presente_valida(self):
        self.assertIn("ES", cp.paises_disponibles())
        for iso in cp.paises_disponibles():
            self.assertEqual(cp.cargar_pack_de_pais(iso).iso3166_1, iso)

    def test_el_esquema_solo_usa_palabras_que_el_validador_conoce(self):
        self.assertEqual(cp.palabras_no_soportadas(cp.cargar_esquema()), [])
        # control negativo: una palabra clave desconocida se rechaza, no se ignora en silencio
        malo = {"type": "object", "oneOf": [{"type": "string"}]}
        self.assertEqual(len(cp.palabras_no_soportadas(malo)), 1)
        with self.assertRaises(cp.CountryPackError):
            cp.validar_contra_esquema({}, malo)

    def test_roles_y_clave_del_pack_es(self):
        pack = cp.cargar_pack_de_pais("ES")
        self.assertEqual(pack.campos(), {
            "unit_id": "CUSEC_KEY", "unit_source_id": "CUSEC",
            "admin1_id": "CPRO", "admin1_name": "NPRO",
            "admin2_id": "CUMUN", "admin2_name": "NMUN",
            "admin3_id": "CUDIS",
        })
        self.assertEqual(pack.key.width, 10)
        self.assertEqual(pack.key.levels, (("province", 2), ("municipality", 3), ("census_district", 2), ("section", 3)))
        with self.assertRaises(KeyError):
            pack.campo("admin3_name")


class RechazaPacksMutados(unittest.TestCase):
    def assertRechaza(self, datos: dict, *fragmentos: str):
        errores = cp.validar_pack(datos)
        self.assertTrue(errores, "el pack mutado debía rechazarse")
        todo = "\n".join(errores)
        for f in fragmentos:
            self.assertIn(f, todo)

    def test_campo_obligatorio_ausente(self):
        rutas = [
            ("schema",), ("country",), ("country", "iso3166_1"), ("country", "languages"), ("country", "toponym_language"),
            ("unit",), ("unit", "key"), ("unit", "id_field"), ("unit", "key", "width"), ("unit", "key", "levels"),
            ("levels",), ("population", "field_pattern"), ("sources", "population"), ("sources", "geometry", "crs"),
            ("sources", "population", "columns", "unit_id"), ("sources", "geometry", "integrity"), ("crs", "metric"),
            ("electoral", "consumed_by_engine"), ("electoral", "rules"), ("electoral", "chamber"),
        ]
        for ruta in rutas:
            with self.subTest(ruta=".".join(ruta)):
                datos = datos_es()
                nodo = datos
                for parte in ruta[:-1]:
                    nodo = nodo[parte]
                del nodo[ruta[-1]]
                self.assertRechaza(datos, f"falta el campo obligatorio '{ruta[-1]}'")

    def test_nivel_administrativo_sin_campo_obligatorio(self):
        datos = datos_es()
        del datos["levels"][1]["id_field"]
        self.assertRechaza(datos, "pack.levels[1]", "falta el campo obligatorio 'id_field'")

    def test_anchura_de_clave_incoherente(self):
        datos = datos_es()
        datos["unit"]["key"]["width"] = 11
        self.assertRechaza(datos, "pack.unit.key.width", "vale 11", "suma de las anchuras de sus niveles es 10")
        datos = datos_es()
        datos["unit"]["key"]["levels"][1]["width"] = 4  # 2+4+2+3 = 11 frente a 10
        self.assertRechaza(datos, "suma de las anchuras de sus niveles es 11")
        datos = datos_es()
        datos["unit"]["key"]["levels"][1]["width"] = 0
        self.assertRechaza(datos, "levels[1].width", "menor que 1")

    def test_rol_desconocido(self):
        datos = datos_es()
        datos["levels"][0]["role"] = "admin9"
        self.assertRechaza(datos, "pack.levels[0].role", "'admin9'")
        datos = datos_es()
        datos["levels"][0]["uses"] = ["apportionment", "voto_exterior"]
        self.assertRechaza(datos, "pack.levels[0].uses[1]", "voto_exterior")
        datos = datos_es()
        datos["levels"][1]["role"] = "admin3"  # admin1, admin3, admin3: fuera de orden
        self.assertRechaza(datos, "los roles deben ir en orden ['admin1', 'admin2', 'admin3']")

    def test_charset_y_fuente_fuera_de_lo_implementado(self):
        datos = datos_es()
        datos["unit"]["key"]["charset"] = "alphanumeric"
        self.assertRechaza(datos, "pack.unit.key.charset", "alphanumeric")
        datos = datos_es()
        datos["sources"]["population"]["format"] = "xlsx"
        self.assertRechaza(datos, "pack.sources.population.format")
        datos = datos_es()
        datos["sources"]["geometry"]["integrity"] = "sin_huella"
        self.assertRechaza(datos, "pack.sources.geometry.integrity")

    def test_nivel_de_clave_inexistente_o_que_no_es_prefijo(self):
        datos = datos_es()
        datos["levels"][0]["key_levels"] = ["region"]
        self.assertRechaza(datos, "pack.levels[0].key_levels", "no son niveles de la clave")
        datos = datos_es()
        datos["levels"][1]["key_levels"] = ["municipality"]  # no empieza por province
        self.assertRechaza(datos, "pack.levels[1].key_levels", "no es un prefijo")
        datos = datos_es()
        datos["levels"][1]["key_levels"] = ["province"]  # no abarca más que el nivel anterior
        self.assertRechaza(datos, "debe abarcar más niveles de la clave que el nivel anterior")
        datos = datos_es()
        datos["levels"][2]["key_levels"] = ["province", "municipality", "census_district", "section"]  # toda la clave
        self.assertRechaza(datos, "no puede abarcar toda la clave")

    def test_nombre_de_campo_repetido(self):
        datos = datos_es()
        datos["levels"][1]["id_field"] = "CPRO"
        self.assertRechaza(datos, "ya lo usa pack.levels[0].id_field")
        datos = datos_es()
        datos["levels"][1]["kind"] = "province"
        self.assertRechaza(datos, "deben ser distintos")

    def test_errata_en_un_nombre_de_campo_propone_el_correcto(self):
        datos = datos_es()
        datos["unit"]["idfield"] = datos["unit"].pop("id_field")
        self.assertRechaza(datos, "campo no declarado 'idfield'", "¿quisiste decir 'id_field'?", "falta el campo obligatorio 'id_field'")

    def test_codigo_no_entrecomillado_que_yaml_lee_como_booleano(self):
        datos = datos_es()
        datos["country"]["iso3166_1"] = False  # lo que PyYAML hace con `iso3166_1: NO` (Noruega) sin comillas
        self.assertRechaza(datos, "pack.country.iso3166_1", "ponlo entre comillas")
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "pack.yaml"
            ruta.write_text(PACK_ES.read_text(encoding="utf-8").replace("iso3166_1: ES", "iso3166_1: NO"), encoding="utf-8")
            with self.assertRaises(cp.CountryPackError) as cm:
                cp.cargar_pack(ruta)
            self.assertIn("ponlo entre comillas", str(cm.exception))

    def test_regla_electoral_declarada_sin_camara_o_consumida_por_el_motor(self):
        datos = datos_es()
        datos["electoral"]["consumed_by_engine"] = True
        self.assertRechaza(datos, "pack.electoral.consumed_by_engine", "debe valer False")
        datos = datos_es()
        datos["electoral"]["consumed_by_engine"] = 0  # 0 no es false
        self.assertRechaza(datos, "pack.electoral.consumed_by_engine")
        datos = datos_es()
        del datos["electoral"]["chamber"]
        self.assertRechaza(datos, "pack.electoral", "falta el campo obligatorio 'chamber'")
        datos = datos_es()
        datos["electoral"]["status"] = "not_implemented"
        del datos["electoral"]["chamber"]
        self.assertEqual(cp.validar_pack(datos), [], "un país sin reglas implementadas no necesita cámara")
        datos = datos_es()
        del datos["levels"][2]
        datos["electoral"]["chamber"]["constituency_level"] = "admin3"
        self.assertRechaza(datos, "constituency_level", "no es un nivel declarado")

    def test_coherencias_entre_secciones(self):
        datos = datos_es()
        datos["crs"]["source"] = "EPSG:25830"
        self.assertRechaza(datos, "pack.crs.source", "no coincide con pack.sources.geometry.crs")
        datos = datos_es()
        datos["sources"]["geometry"]["columns"]["unit_id"] = "SECCION"
        self.assertRechaza(datos, "pack.sources.geometry.columns.unit_id")
        datos = datos_es()
        datos["sources"]["geometry"]["columns"]["admin1_id"] = "PROV"
        self.assertRechaza(datos, "M01 no renombra columnas")
        datos = datos_es()
        datos["country"]["toponym_language"] = "ca"
        self.assertRechaza(datos, "toponym_language")
        datos = datos_es()
        datos["population"]["field_pattern"] = "^POP_[0-9"
        self.assertRechaza(datos, "expresión regular inválida")
        datos = datos_es()
        datos["levels"][1]["uses"] = ["apportionment"]  # dos niveles con el mismo uso
        self.assertRechaza(datos, "'apportionment' solo puede tenerlo un nivel")

    def test_yaml_con_clave_repetida_o_raiz_que_no_es_objeto(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "pack.yaml"
            ruta.write_text(PACK_ES.read_text(encoding="utf-8").replace("schema: ddd-country-pack/1.0", "schema: ddd-country-pack/1.0\nschema: otro", 1), encoding="utf-8")
            with self.assertRaises(cp.CountryPackError) as cm:
                cp.cargar_pack(ruta)
            self.assertIn("clave repetida: 'schema'", str(cm.exception))
            ruta.write_text("- uno\n- dos\n", encoding="utf-8")
            with self.assertRaises(cp.CountryPackError) as cm:
                cp.cargar_pack(ruta)
            self.assertIn("la raíz debe ser un objeto", str(cm.exception))
            with self.assertRaises(cp.CountryPackError):
                cp.cargar_pack(Path(d) / "no_existe.yaml")

    def test_el_directorio_debe_llamarse_como_el_codigo_iso(self):
        with tempfile.TemporaryDirectory() as d:
            for nombre, valido in (("xx", False), ("es", True)):
                destino = Path(d) / "paises" / nombre
                destino.mkdir(parents=True)
                (destino / "pack.yaml").write_text(PACK_ES.read_text(encoding="utf-8"), encoding="utf-8")
                if valido:
                    self.assertEqual(cp.cargar_pack(destino / "pack.yaml").iso3166_1, "ES")
                else:
                    with self.assertRaises(cp.CountryPackError) as cm:
                        cp.cargar_pack(destino / "pack.yaml")
                    self.assertIn("no coincide con el directorio paises/xx/", str(cm.exception))
        with self.assertRaises(cp.CountryPackError):
            cp.cargar_pack_de_pais("ZZ")


class OtroPaisNoEsEspana(unittest.TestCase):
    """Un país sintético con otra clave (8 cifras: 2+4+2) valida y se separa: el esquema no está atado a España."""

    def test_pack_sintetico_de_otro_pais(self):
        datos = datos_es()
        datos["country"] = {"iso3166_1": "XX", "name": "País de prueba", "languages": ["fr", "es"], "toponym_language": "es"}
        datos["unit"] = {
            "kind": "census_block", "name": "manzana", "id_field": "BLOCK_ID", "source_id_field": "BLK",
            "key": {"charset": "digits", "width": 8, "levels": [{"name": "state", "width": 2}, {"name": "county", "width": 4}, {"name": "block", "width": 2}]},
        }
        datos["levels"] = [
            {"role": "admin1", "kind": "state", "name": "estado", "id_field": "ST", "name_field": "ST_NAME", "key_levels": ["state"], "uses": ["apportionment", "hard_barrier"]},
            {"role": "admin2", "kind": "county", "name": "condado", "id_field": "CTY", "key_levels": ["state", "county"], "uses": ["municipal_discipline"]},
        ]
        datos["population"] = {"field_pattern": "^POP_[0-9]{4}$"}
        datos["sources"]["geometry"]["columns"] = {"unit_id": "BLK", "admin1_id": "ST"}
        datos["electoral"] = {"status": "not_implemented", "consumed_by_engine": False,
                              "rules": {k: {"status": "not_implemented"} for k in ("seat_allocation", "overseas_vote", "runoff")}}
        self.assertEqual(cp.validar_pack(datos), [])
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "paises" / "xx" / "pack.yaml"
            ruta.parent.mkdir(parents=True)
            ruta.write_text(yaml.safe_dump(datos, allow_unicode=True, sort_keys=False), encoding="utf-8")
            pack = cp.cargar_pack(ruta)
        self.assertEqual(pack.key.separar("12345678"), {"state": "12", "county": "3456", "block": "78"})
        self.assertEqual(pack.key.prefijo("12345678", pack.nivel("admin2")["key_levels"]), "123456")
        self.assertEqual(pack.campo("admin2_id"), "CTY")


class EstructuraDeLaClave(unittest.TestCase):
    # Salida real de M01 de Aragón (motor/territorios/aut02/resultados/ejecuciones/gh-34592470470-1/M01/secciones.csv, la misma ejecución que
    # lee test_r015_invariantes); cabecera y primera fila:
    # CUSEC,CUMUN,CSEC,CDIS,CMUN,CPRO,CCA,CUDIS,CLAU2,NPRO,NCA,CNUT0,CNUT1,CNUT2,CNUT3,NMUN,CUSEC_KEY,POP_2025
    # 2201901001,22019,001,01,019,22,02,2201901,22019,Huesca,Aragón,ES,2,4,1,Alerre,2201901001,224
    M01_ARAGON = ROOT / "motor/territorios/aut02/resultados/ejecuciones/gh-34592470470-1/M01/secciones.csv"
    CLAVE, CPRO, CUMUN, CUDIS = "2201901001", "22", "22019", "2201901"
    # columna INE de cada nivel de la clave (CPRO, CMUN, CDIS, CSEC): escritas a mano desde la cabecera de arriba
    COLUMNA_DE_NIVEL = {"province": "CPRO", "municipality": "CMUN", "census_district": "CDIS", "section": "CSEC"}

    @classmethod
    def setUpClass(cls):
        cls.pack = cp.cargar_pack_de_pais("ES")

    def test_separacion_y_prefijos_de_una_fila_real_de_m01(self):
        self.assertEqual(self.pack.key.separar(self.CLAVE), {"province": "22", "municipality": "019", "census_district": "01", "section": "001"})
        self.assertEqual(self.pack.key.prefijo(self.CLAVE, self.pack.nivel("admin1")["key_levels"]), self.CPRO)
        self.assertEqual(self.pack.key.prefijo(self.CLAVE, self.pack.nivel("admin2")["key_levels"]), self.CUMUN)
        self.assertEqual(self.pack.key.prefijo(self.CLAVE, self.pack.nivel("admin3")["key_levels"]), self.CUDIS)

    def test_claves_no_validas(self):
        for mala in ("220190100", "22019010011", "2201901OO1", "2201901001\n", "²201901001", "", None, 2201901001):
            with self.subTest(clave=mala):
                self.assertFalse(self.pack.key.es_valida(mala))
        with self.assertRaises(ValueError):
            self.pack.key.separar("22019")

    def test_las_1463_secciones_reales_de_m01_cumplen_la_estructura_y_los_nombres(self):
        with self.M01_ARAGON.open(encoding="utf-8", newline="") as f:
            lector = csv.DictReader(f)
            columnas = lector.fieldnames
            filas = list(lector)
        self.assertEqual(len(filas), 1463)  # test_r015_invariantes fija EXPECTED_SECTIONS = 1463
        campos = self.pack.campos()
        for rol, nombre in campos.items():
            self.assertIn(nombre, columnas, f"la salida real de M01 no trae la columna {nombre!r} del rol {rol}")
        poblacion = [c for c in columnas if re.fullmatch(self.pack.datos["population"]["field_pattern"], c)]
        self.assertEqual(poblacion, ["POP_2025"])
        niveles_admin = {rol: self.pack.nivel(rol)["key_levels"] for rol in ("admin1", "admin2", "admin3")}
        for fila in filas:
            clave = fila[campos["unit_id"]]
            self.assertTrue(self.pack.key.es_valida(clave), clave)
            self.assertEqual(fila["CUSEC"], clave)
            partes = self.pack.key.separar(clave)
            for nivel, columna in self.COLUMNA_DE_NIVEL.items():
                self.assertEqual(partes[nivel], fila[columna], f"{clave}: {nivel} frente a {columna}")
            for rol, niveles in niveles_admin.items():
                self.assertEqual(self.pack.key.prefijo(clave, niveles), fila[campos[f"{rol}_id"]], f"{clave}: {rol}")
        self.assertEqual(len({f[campos["unit_id"]] for f in filas}), 1463)
        self.assertEqual({f[campos["admin1_id"]] for f in filas}, {"22", "44", "50"})  # Huesca, Teruel y Zaragoza


class EquivalenciaConElContratoVivo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pack = cp.cargar_pack_de_pais("ES")
        cls.d = cls.pack.datos
        cls.c = yaml.safe_load(NAC22.read_text(encoding="utf-8"))
        cls.campos = cls.pack.campos()

    def test_los_valores_esperados_a_mano_coinciden_con_el_pack(self):
        # Valores escritos a mano desde nac22_2025.yaml (modulos.*, validation, runtime) y el código de M01/M03/M06.
        self.assertEqual(self.campos, {
            "unit_id": "CUSEC_KEY", "unit_source_id": "CUSEC", "admin1_id": "CPRO", "admin1_name": "NPRO",
            "admin2_id": "CUMUN", "admin2_name": "NMUN", "admin3_id": "CUDIS"})

    def test_roles_semanticos_del_contrato(self):
        tc = self.c["territory_contract"]
        self.assertEqual(tc["unit_id_role"], self.d["unit"]["kind"])
        self.assertEqual(tc["admin_level_1_role"], self.pack.nivel("admin1")["kind"])
        self.assertEqual(tc["admin_level_2_role"], self.pack.nivel("admin2")["kind"])
        # usos declarados <-> banderas del contrato
        self.assertTrue(tc["require_single_admin_level_1_per_district"])
        self.assertIn("hard_barrier", self.pack.nivel("admin1")["uses"])
        self.assertEqual(tc["district_apportionment"], "hamilton")
        self.assertIn("apportionment", self.pack.nivel("admin1")["uses"])
        self.assertTrue(tc["require_municipality_discipline"])
        self.assertIn("municipal_discipline", self.pack.nivel("admin2")["uses"])

    def test_columnas_que_leen_m02_a_m06(self):
        m = self.c["modulos"]
        for mod in ("modulo_02_construir_adyacencias", "modulo_03_construir_grafo", "modulo_04_generar_semillas",
                    "modulo_05_optimizar_distritos", "modulo_06_consolidar_distritos"):
            self.assertEqual(m[mod]["id_field"], self.campos["unit_id"], mod)
        for mod in ("modulo_03_construir_grafo", "modulo_04_generar_semillas", "modulo_05_optimizar_distritos", "modulo_06_consolidar_distritos"):
            self.assertRegex(m[mod]["pop_field"], self.d["population"]["field_pattern"], mod)
        for mod in ("modulo_04_generar_semillas", "modulo_05_optimizar_distritos", "modulo_06_consolidar_distritos"):
            self.assertEqual(m[mod]["province_field"], self.campos["admin1_id"], mod)
            self.assertEqual(m[mod]["municipality_field"], self.campos["admin2_id"], mod)
        for mod in ("modulo_04_generar_semillas", "modulo_06_consolidar_distritos"):
            self.assertEqual(m[mod]["municipality_name_field"], self.campos["admin2_name"], mod)
        self.assertEqual(m["modulo_06_consolidar_distritos"]["province_name_field"], self.campos["admin1_name"])
        self.assertEqual(m["modulo_06_consolidar_distritos"]["cudis_field"], self.campos["admin3_id"])
        v = self.c["validation"]
        self.assertEqual((v["province_field"], v["municipality_field"], v["municipality_name_field"]),
                         (self.campos["admin1_id"], self.campos["admin2_id"], self.campos["admin2_name"]))
        rt = self.c["resolved_source_contract"]["runtime"]
        self.assertEqual((rt["section_id_field"], rt["province_field"], rt["municipality_field"]),
                         (self.campos["unit_id"], self.campos["admin1_id"], self.campos["admin2_id"]))
        self.assertRegex(rt["population_field"], self.d["population"]["field_pattern"])

    def test_entradas_de_m01(self):
        entrada = self.c["io"]["input"]
        self.assertEqual(entrada["seccionado"]["section_key_col"], self.campos["unit_source_id"])
        pob = entrada["population_cip"]
        fuente = self.d["sources"]["population"]
        self.assertEqual((pob["section_key_col"], pob["pop_col"]), (fuente["columns"]["unit_id"], fuente["columns"]["population"]))
        self.assertEqual((pob["sep"], pob["encoding"]), (fuente["delimiter"], fuente["encoding"]))
        self.assertEqual((pob["filters"]["year_col"], pob["filters"]["sexo_col"], pob["filters"]["edad_col"]),
                         (fuente["columns"]["year"], fuente["columns"]["sex"], fuente["columns"]["age"]))
        src = self.c["resolved_source_contract"]["sources"]
        self.assertEqual(src["population"]["fields"], {"section_id": "Secciones", "population": "Total", "year": "Periodo", "sex": "Sexo", "age": "Edad"})
        self.assertEqual(src["sectioning"]["fields"], {"section_id": "CUSEC", "territorial_filter": "CPRO"})
        geo = self.d["sources"]["geometry"]
        self.assertEqual((src["sectioning"]["fields"]["section_id"], src["sectioning"]["fields"]["territorial_filter"]),
                         (geo["columns"]["unit_id"], geo["columns"]["admin1_id"]))
        self.assertEqual(src["sectioning"]["crs"], geo["crs"])
        self.assertEqual(src["sectioning"]["source_format"], geo["format"])
        self.assertEqual(src["population"]["delimiter"], fuente["delimiter"])
        # el año de la edición no va en el pack (cambia cada edición): lo fija el contrato y M01 para si el filtro de población lo contradice
        meta = self.c["meta"]
        self.assertEqual(meta["source_population_year"], pob["filters"]["year_value"])
        self.assertEqual(meta["source_population_year"], self.c["resolved_source_contract"]["temporal"]["population_year"])
        self.assertIsInstance(meta["source_section_year"], int)
        self.assertEqual(fuente["edition"], "annual")
        # `integrity: sha256_in_contract`: cada fuente trae su sha256 en el contrato
        for nombre in ("population", "sectioning"):
            self.assertRegex(src[nombre]["artifact"]["sha256"], r"^[0-9a-f]{64}$", nombre)

    def test_crs_metrico(self):
        self.assertEqual(self.c["modulos"]["modulo_02_construir_adyacencias"]["working_crs"], self.d["crs"]["metric"])
        self.assertEqual(self.c["modulos"]["modulo_06_consolidar_distritos"]["metric_crs"], self.d["crs"]["metric"])
        self.assertEqual(self.d["crs"]["source"], "EPSG:4326")

    def test_codigos_de_provincia_del_contrato_tienen_la_anchura_del_nivel_1(self):
        ancho = self.pack.key.anchura(self.pack.nivel("admin1")["key_levels"])
        self.assertEqual(ancho, 2)
        for codigo in self.c["territory_contract"]["province_codes"]:
            self.assertEqual(len(codigo), ancho)

    def test_todos_los_contratos_vivos_usan_el_vocabulario_del_pack(self):
        # Las particiones derivadas de los territorios con islas (M04, `hard_partition_mode`) sustituyen provincia y municipio: no son campos del país.
        particion_provincia = {"DDD_PARTITION"}
        particion_municipio = {"DDD_MUNICIPALITY_PARTITION", "M04_PARTITION_UNIT"}
        contratos = sorted((ROOT / "motor/territorios").glob("*/config/*_20??.yaml"))
        self.assertGreater(len(contratos), 100, "el barrido debe cubrir los contratos vivos (hoy 172)")
        c = self.campos
        for ruta in contratos:
            doc = yaml.safe_load(ruta.read_text(encoding="utf-8"))
            if not isinstance(doc, dict) or "modulos" not in doc:
                continue
            nombre = ruta.relative_to(ROOT).as_posix()
            mods = doc["modulos"]
            tc = doc.get("territory_contract") or {}
            self.assertEqual(tc.get("unit_id_role"), self.d["unit"]["kind"], nombre)
            self.assertEqual(tc.get("admin_level_1_role"), self.pack.nivel("admin1")["kind"], nombre)
            self.assertEqual(tc.get("admin_level_2_role"), self.pack.nivel("admin2")["kind"], nombre)
            self.assertEqual(doc["io"]["input"]["seccionado"]["section_key_col"], c["unit_source_id"], nombre)
            rt = (doc.get("resolved_source_contract") or {}).get("runtime") or {}
            for clave, valor in (("section_id_field", {c["unit_id"]}), ("province_field", {c["admin1_id"]} | particion_provincia),
                                 ("municipality_field", {c["admin2_id"]} | particion_municipio)):
                if clave in rt:
                    self.assertIn(rt[clave], valor, f"{nombre}: runtime.{clave}")
            if "population_field" in rt:
                self.assertRegex(rt["population_field"], self.d["population"]["field_pattern"], nombre)
            for mod, cfg in mods.items():
                if not isinstance(cfg, dict):
                    continue
                if "id_field" in cfg:
                    self.assertEqual(cfg["id_field"], c["unit_id"], f"{nombre}: {mod}.id_field")
                if "pop_field" in cfg:
                    self.assertRegex(cfg["pop_field"], self.d["population"]["field_pattern"], f"{nombre}: {mod}.pop_field")
                if "province_field" in cfg:
                    self.assertIn(cfg["province_field"], {c["admin1_id"]} | particion_provincia, f"{nombre}: {mod}.province_field")
                if "municipality_field" in cfg:
                    self.assertIn(cfg["municipality_field"], {c["admin2_id"]} | particion_municipio, f"{nombre}: {mod}.municipality_field")
                if "municipality_name_field" in cfg:
                    self.assertEqual(cfg["municipality_name_field"], c["admin2_name"], f"{nombre}: {mod}")
                if "province_name_field" in cfg:
                    self.assertEqual(cfg["province_name_field"], c["admin1_name"], f"{nombre}: {mod}")
                if "cudis_field" in cfg:
                    self.assertEqual(cfg["cudis_field"], c["admin3_id"], f"{nombre}: {mod}")
                for clave in ("metric_crs", "working_crs"):  # el pack da el CRS por defecto (3035); un territorio puede fijar otro (p. ej. 25830 en Valencia y Murcia)
                    if clave in cfg:
                        self.assertRegex(cfg[clave], r"^EPSG:[0-9]+$", f"{nombre}: {mod}.{clave}")


class EquivalenciaConElCodigoDeM01aM06(unittest.TestCase):
    """Lee el código por AST (sin importar geopandas): lo que M01-M06 nombran por defecto y las anchuras de clave que fijan."""

    @classmethod
    def setUpClass(cls):
        cls.pack = cp.cargar_pack_de_pais("ES")
        cls.declarados = set(cls.pack.campos().values())
        cls.patron_poblacion = cls.pack.datos["population"]["field_pattern"]

    def sin_declarar(self, texto: str) -> set[str]:
        return {t for t in literales_de_campo(texto) if t not in self.declarados and not re.fullmatch(self.patron_poblacion, t)}

    def test_ningun_modulo_nombra_una_columna_ine_que_el_pack_no_declare(self):
        modulos = sorted(MODULOS.glob("0[1-6]_*.py"))
        self.assertEqual([m.name[:2] for m in modulos], ["01", "02", "03", "04", "05", "06"])
        for ruta in modulos:
            with self.subTest(modulo=ruta.name):
                self.assertEqual(self.sin_declarar(ruta.read_text(encoding="utf-8")), set(),
                                 f"{ruta.name} usa una columna INE que paises/es/pack.yaml no declara: decláralo o quítalo")

    def test_el_detector_ve_un_campo_nuevo_sin_declarar(self):
        # control negativo: un módulo que leyera la comunidad autónoma (CCA) sin declararla se detecta
        self.assertEqual(self.sin_declarar("def f(df):\n    return df['CPRO'], df['CCA'], 'PASS'\n"), {"CCA"})
        self.assertEqual(self.sin_declarar("def f(df):\n    return df['CPRO'], df['CUMUN'], df[f'POP_{y}'], 'POP_2023'\n"), set())

    def test_lo_que_cada_modulo_lee_por_defecto(self):
        # Valores escritos a mano tras leer el código (literales de columna INE por módulo, 18-12-2026).
        esperado_minimo = {
            "01_preparar_base_territorial.py": {"CUSEC", "CUSEC_KEY"},
            "02_construir_adyacencias.py": {"CPRO", "CUMUN"},
            "03_construir_grafo.py": {"CPRO", "CUMUN", "NMUN"},
            "04_generar_semillas.py": {"CPRO", "CUMUN"},
            "05_optimizar_distritos.py": {"CPRO", "CUMUN", "CUSEC_KEY", "POP_2023"},
            "06_consolidar_distritos.py": {"CPRO", "CUMUN", "NPRO", "NMUN", "CUDIS"},
        }
        for nombre, minimo in esperado_minimo.items():
            with self.subTest(modulo=nombre):
                self.assertLessEqual(minimo, literales_de_campo((MODULOS / nombre).read_text(encoding="utf-8")))
                self.assertLessEqual(minimo, self.declarados | {"POP_2023"})

    def test_m01_anchura_de_la_clave(self):
        texto = M01.read_text(encoding="utf-8")
        arbol = ast.parse(texto)
        funcion = next(n for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef) and n.name == "normalize_section_key")
        cuerpo = ast.get_source_segment(texto, funcion)
        # M-A2-11 (M01 7.4.0): la anchura vive en la constante SECTION_KEY_LEN (ya no hay `zfill(10)` ni `[:10]` en la función)
        self.assertEqual(re.findall(r"(?m)^SECTION_KEY_LEN\s*=\s*(\d+)\b", texto), ["10"])
        self.assertIn("SECTION_KEY_LEN", cuerpo)
        zfill, cortes = anchuras_en_codigo(cuerpo)
        self.assertEqual((zfill, cortes), (set(), set()))
        self.assertEqual(set(re.findall(r"\\d\{(\d+)\}", cuerpo)), {"10"})
        self.assertEqual(self.pack.key.width, 10)
        # provincia: `str(x).zfill(2)` y `normalized.str[:2]` en M01 (el `[:10]` que queda es la muestra del mensaje de duplicados)
        zfill_m01, cortes_m01 = anchuras_en_codigo(texto)
        self.assertEqual(zfill_m01, {2})
        self.assertIn(2, cortes_m01)
        self.assertEqual(self.pack.key.anchura(self.pack.nivel("admin1")["key_levels"]), 2)

    def test_m01_nombra_la_poblacion_pop_anio_y_la_clave_interna(self):
        texto = M01.read_text(encoding="utf-8")
        prefijos = [n.values[0].value for n in ast.walk(ast.parse(texto))
                    if isinstance(n, ast.JoinedStr) and n.values and isinstance(n.values[0], ast.Constant)]
        self.assertIn("POP_", prefijos)
        self.assertTrue(re.fullmatch(self.patron_poblacion, "POP_2025"))
        self.assertIsNone(re.fullmatch(self.patron_poblacion, "POP_25"))
        self.assertIn('"CUSEC_KEY"', texto)  # resolve_runtime_fields: section_id_field por defecto

    def test_m03_anchuras_de_provincia_y_municipio(self):
        zfill, _ = anchuras_en_codigo(M03.read_text(encoding="utf-8"))
        self.assertEqual(zfill, {2, 5})
        self.assertEqual(self.pack.key.anchura(self.pack.nivel("admin1")["key_levels"]), 2)
        self.assertEqual(self.pack.key.anchura(self.pack.nivel("admin2")["key_levels"]), 5)


class EquivalenciaConFuentesOficiales(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pack = cp.cargar_pack_de_pais("ES")
        cls.src = cls.pack.datos["sources"]

    def test_catalogo_de_fuentes_oficiales(self):
        for nombre in ("population", "geometry"):
            ref = self.src[nombre]["catalog"]
            catalogo = yaml.safe_load((ROOT / ref["file"]).read_text(encoding="utf-8"))
            self.assertEqual(catalogo["schema"], "ddd-official-source-catalog/1.1")
            entrada = catalogo["sources"][ref["id"]]
            self.assertEqual(entrada["provider_abbreviation"], self.src[nombre]["provider"], nombre)
            self.assertEqual(entrada["format"], "csv" if nombre == "population" else "geojson", nombre)
            self.assertEqual(entrada["edition_policy"], self.src[nombre]["edition"], nombre)
            self.assertTrue(entrada["provenance_required"], nombre)
        geo = yaml.safe_load((ROOT / self.src["geometry"]["catalog"]["file"]).read_text(encoding="utf-8"))["sources"]["secciones_censales"]
        self.assertEqual((geo["section_id_field"], geo["territorial_filter_field"], geo["crs"]),
                         (self.src["geometry"]["columns"]["unit_id"], self.src["geometry"]["columns"]["admin1_id"], self.src["geometry"]["crs"]))
        poblacion = yaml.safe_load((ROOT / self.src["population"]["catalog"]["file"]).read_text(encoding="utf-8"))["sources"]["poblacion_por_sexo_y_edad"]
        self.assertTrue(poblacion["url"].endswith(f"/{self.src['population']['dataset']}.csv"))
        self.assertEqual(poblacion["output_name"], f"{self.src['population']['dataset']}.csv")

    def test_escanos_y_circunscripcion_del_congreso(self):
        # BOE-A-2023-18907 (motor/configuracion/resultados_oficiales_congreso_2023.csv): 52 circunscripciones, 350 escaños, código de provincia de 2 cifras.
        with (ROOT / "motor/configuracion/resultados_oficiales_congreso_2023.csv").open(encoding="utf-8", newline="") as f:
            filas = list(csv.DictReader(f))
        por_circunscripcion = {fila["codigo"]: int(fila["escanos_circunscripcion"]) for fila in filas}
        camara = self.pack.datos["electoral"]["chamber"]
        self.assertEqual(camara["seats"], 350)
        self.assertEqual(sum(por_circunscripcion.values()), 350)
        self.assertEqual(len(por_circunscripcion), 52)
        self.assertEqual(camara["constituency_level"], "admin1")
        ancho_admin1 = self.pack.key.anchura(self.pack.nivel("admin1")["key_levels"])
        self.assertTrue(all(len(codigo) == ancho_admin1 for codigo in por_circunscripcion))

    def test_el_motor_no_consume_aun_las_reglas_electorales(self):
        self.assertIs(self.pack.datos["electoral"]["consumed_by_engine"], False)
        reglas = self.pack.datos["electoral"]["rules"]
        self.assertEqual({k: v["status"] for k, v in reglas.items()}, {"seat_allocation": "not_implemented", "overseas_vote": "not_implemented", "runoff": "not_implemented"})


class NoCambiaElComportamientoDelMotor(unittest.TestCase):
    def test_ningun_fichero_del_motor_importa_country_pack(self):
        propio = (ROOT / "motor/ddd_core/country_pack.py").resolve()
        importadores = []
        for ruta in sorted((ROOT / "motor").rglob("*.py")):
            if ruta.resolve() == propio:
                continue
            texto = ruta.read_text(encoding="utf-8", errors="ignore")
            if "country_pack" not in texto:
                continue
            for nodo in ast.walk(ast.parse(texto)):
                nombres = []
                if isinstance(nodo, ast.ImportFrom):
                    nombres = [nodo.module or ""] + [a.name for a in nodo.names]
                elif isinstance(nodo, ast.Import):
                    nombres = [a.name for a in nodo.names]
                if any("country_pack" in n for n in nombres):
                    importadores.append(ruta.relative_to(ROOT).as_posix())
        self.assertEqual(importadores, [], "country_pack no debe entrar en el motor hasta M-A9GOB-19 (cambiaría huellas)")

    def test_no_entra_en_las_huellas_m04_ni_m05(self):
        from herramientas.huella_checkpoint_m05 import engine_files
        from herramientas.huella_checkpoint_motor import ficheros_motor_m04
        m05 = engine_files(ROOT / "motor")
        m04 = ficheros_motor_m04(ROOT / "motor")
        # controles: los dos cierres se calcularon de verdad (hoy 10 y 26 ficheros) y contienen ddd_core
        self.assertIn("ddd_core/config.py", m05)
        self.assertIn("ddd_core/m04_seed_engine.py", m04)
        for fichero in list(m05) + list(m04):
            self.assertNotIn("country_pack", fichero)

    def test_la_documentacion_cita_rutas_que_existen(self):
        doc = (ROOT / "documentacion/PAQUETE_DE_PAIS.md").read_text(encoding="utf-8")
        rutas = set(re.findall(r"`((?:motor|paises|documentacion|pruebas|datos)/[A-Za-z0-9_./-]+)`", doc))
        self.assertIn("paises/es/pack.yaml", rutas)
        self.assertIn("motor/configuracion/esquemas/country_pack.schema.json", rutas)
        self.assertIn("motor/ddd_core/country_pack.py", rutas)
        for ruta in sorted(rutas):
            if ruta.endswith("/") or "<" in ruta or "*" in ruta:
                continue
            self.assertTrue((ROOT / ruta).exists(), f"PAQUETE_DE_PAIS.md cita una ruta que no existe: {ruta}")


if __name__ == "__main__":
    unittest.main()
