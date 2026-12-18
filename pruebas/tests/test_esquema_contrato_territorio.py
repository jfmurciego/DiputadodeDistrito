#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba del esquema formal del contrato de territorio (M-A2-16)
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Esquema del contrato: todos los contratos vivos pasan y las mutaciones de la auditoría se rechazan
FECHA: 2026-12-18
ESTADO: candidato
FUNCIÓN: (a) el motor mínimo de JSON Schema (`herramientas.validar_esquema_json`) se prueba con esquemas e instancias pequeños y valores
  esperados escritos a mano, y falla cerrado ante palabras clave que no implementa; (b) todos los contratos con `modulos` del árbol
  (motor/territorios y bases congeladas del histórico) cumplen `motor/configuracion/esquemas/contrato_territorio.schema.json`; (c) las 9
  mutaciones de nac42 que la puerta aceptaba antes de la auditoría (H-A2-06) se rechazan: ocho por el esquema y la novena (año de
  población distinto en tres sitios) por la puerta, porque es coherencia entre campos y JSON Schema no la expresa; (d) las listas del
  esquema coinciden con las de la puerta (`ddd_core.territory_contract`) y con las claves que lista `documentacion/CONTRATO_TERRITORIO.md`;
  (e) un contrato de «otro país» se valida con el mismo esquema; (f) el contrato que escribe la rama real de
  `materializar_contrato_generacion` para un id de paquete no canónico (con `package_contract_sha256`) y los contratos del fixture t349 cumplen el
  esquema, salvo tres claves muertas que solo conservan dos contratos congelados y que el esquema rechaza a propósito; (g) todo objeto del esquema
  con `properties` está cerrado y lleva `type: object`, salvo una lista declarada con motivo. Sin red, sin reloj y sin motor/inputs/.
CAMBIOS: fichero nuevo.
MOTIVO: M-A2-16 (auditoría 18-12-2026): el contrato no tenía esquema formal; claves con errata y valores fuera de rango se descubrían dentro de una ejecución.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import re
import tempfile
import unittest
import zipfile
from pathlib import Path

import yaml

from ddd_core import territory_contract as puerta
from ddd_core.territorio_ids import id_legacy
from herramientas import materializar_contrato_generacion as materializador
from herramientas import validar_esquema_json as V

ROOT = Path(__file__).resolve().parents[2]
ESQUEMA = ROOT / "motor" / "configuracion" / "esquemas" / "contrato_territorio.schema.json"
DOC = ROOT / "documentacion" / "CONTRATO_TERRITORIO.md"
NAC42 = ROOT / "motor" / "territorios" / "nac42" / "config" / "nac42_2025.yaml"
T349 = ROOT / "pruebas" / "tests" / "fixtures" / "t349_flujo" / "raiz" / "territorios"
# Claves que SOLO conservan fixtures congelados: se retiraron de los contratos vivos (registro 2026-12-05, P58 y P59) porque ningún código
# las lee ni las escribe (`git grep` en motor/ no las encuentra). El esquema es cerrado y las rechaza a propósito: no son claves de contrato.
CLAVES_MUERTAS = ("require_closed_core_province_residual_feasibility", "municipality_min_districts_rule", "municipality_max_districts_rule")
# Objetos del esquema que NO se cierran con `additionalProperties: false`, con el motivo. Cualquier otro objeto con `properties` tiene que
# cerrarse (un debilitamiento que lo abra, o que quite su `type`, hace fallar `test_todo_objeto_del_esquema_esta_cerrado_salvo_los_declarados`).
OBJETOS_ABIERTOS = {
    "territory_contract.population_hamilton_reference": "mapa de provincia a habitantes: las claves son libres, el valor está tipado",
    "territory_contract.legal_apportionment_context": "texto, null u objeto informativo (aut04 y aut05 lo llevan como objeto)",
    "validation.province_districts": "mapa de provincia a distritos: las claves son libres, el valor está tipado",
    "validation.population_floor_exempt_decisions": "decisiones de exención que escribe el materializador",
    "validation.population_floor_exempt_partition_decisions": "decisiones de exención por unidad interna que escribe el materializador",
    "validation.source_baseline": "línea base de las fuentes que escribe el materializador",
    "validation.partition_populations": "mapa de unidad interna a habitantes: las claves son libres, el valor está tipado",
    "validation.partition_apportionment_audit": "auditoría del reparto por unidades que escribe el materializador",
    "validation.topology_accreditation": "acreditación de topología que escribe el materializador",
    "resolved_source_contract.transformations[]": "cada transformación lleva `kind` y los parámetros propios de ese tipo",
    "generation_state.source_inputs[].consumer_contract": "contrato de consumo de la fuente, que escribe el materializador",
    "$defs.ligadura_fuente": "fuente resuelta por el materializador: solo se fija lo que consumen las puertas",
    "$defs.ligadura_fuente.artifact": "artefacto de la fuente resuelta: solo se fija lo que consumen las puertas",
}
M02 = "modulo_02_construir_adyacencias"
CARGADOR = getattr(yaml, "CSafeLoader", yaml.SafeLoader)  # con libyaml el barrido de 224 contratos tarda ~1 s; sin él, ~6 s

_CACHE: dict = {}


def esquema() -> dict:
    if "esquema" not in _CACHE:
        _CACHE["esquema"] = json.loads(ESQUEMA.read_text(encoding="utf-8"))
    return _CACHE["esquema"]


def nac42() -> dict:
    """Copia profunda del contrato real de Soria (los contratos reales solo se leen)."""
    if "nac42" not in _CACHE:
        _CACHE["nac42"] = yaml.load(NAC42.read_text(encoding="utf-8"), Loader=CARGADOR)
    return copy.deepcopy(_CACHE["nac42"])


def mutar(mutacion) -> list[str]:
    contrato = nac42()
    mutacion(contrato)
    return V.errores_contrato(contrato, esquema())


def tipos_de(nodo: dict) -> list[str]:
    tipo = nodo.get("type")
    return [tipo] if isinstance(tipo, str) else list(tipo or [])


def objetos_del_esquema(nodo, ruta: str = ""):
    """(ruta, nodo) de cada objeto del esquema (`type` object o con `properties`). No entra en allOf/if/then/else: son fragmentos de condicionales."""
    if not isinstance(nodo, dict):
        return
    if "properties" in nodo or "object" in tipos_de(nodo):
        yield ruta or "(raíz)", nodo
    for nombre, sub in (nodo.get("properties") or {}).items():
        yield from objetos_del_esquema(sub, f"{ruta}.{nombre}" if ruta else nombre)
    if isinstance(nodo.get("items"), dict):
        yield from objetos_del_esquema(nodo["items"], f"{ruta}[]")
    for nombre, sub in (nodo.get("$defs") or {}).items():
        yield from objetos_del_esquema(sub, f"$defs.{nombre}")


def nombres_de_propiedades(nodo) -> set[str]:
    """Todos los nombres de clave que el esquema declara en cualquier `properties`, a cualquier profundidad."""
    if isinstance(nodo, list):
        return set().union(*(nombres_de_propiedades(x) for x in nodo)) if nodo else set()
    if not isinstance(nodo, dict):
        return set()
    propios = set((nodo.get("properties") or {}).keys())
    return propios.union(*(nombres_de_propiedades(v) for v in nodo.values())) if nodo else propios


class MotorMinimo(unittest.TestCase):
    """El validador de JSON Schema mínimo: esquemas pequeños y salidas escritas a mano."""

    def test_booleano_no_es_numero_ni_entero_y_un_1_0_no_es_entero(self):
        self.assertEqual(V.validar(True, {"type": "integer"}), ["$: se esperaba integer y hay booleano (True)"])
        self.assertEqual(V.validar(True, {"type": "number"}), ["$: se esperaba number y hay booleano (True)"])
        self.assertEqual(V.validar(1.0, {"type": "integer"}), ["$: se esperaba integer y hay número (1.0)"])
        self.assertEqual(V.validar(1, {"type": "integer"}), [])
        self.assertEqual(V.validar(1, {"type": "number"}), [])
        self.assertEqual(V.validar(True, {"type": ["integer", "boolean"]}), [])
        self.assertEqual(V.validar(None, {"type": ["string", "null"]}), [])
        self.assertEqual(V.validar("a", {"type": "object"}), ["$: se esperaba object y hay texto ('a')"])

    def test_required_y_clave_con_errata_con_sugerencia(self):
        sub = {"type": "object", "additionalProperties": False, "required": ["min_shared_border_m"],
               "properties": {"min_shared_border_m": {"type": "number"}}}
        self.assertEqual(V.validar({"min_shared_border_m": 1.0}, sub), [])
        self.assertEqual(V.validar({}, sub), ["$: falta la clave obligatoria 'min_shared_border_m'"])
        self.assertEqual(
            V.validar({"min_shared_border_m": 1.0, "min_shared_border_mm": 1.0}, sub),
            ["$: clave no declarada 'min_shared_border_mm' (¿quisiste decir 'min_shared_border_m'?)"],
        )
        self.assertEqual(V.validar({"min_shared_border_m": 1.0, "zzz": 1}, sub), ["$: clave no declarada 'zzz'"])

    def test_additional_properties_admite_subesquema_y_true(self):
        abierto = {"type": "object", "additionalProperties": {"type": "integer", "minimum": 1}}
        self.assertEqual(V.validar({"42": 1, "28": 36}, abierto), [])
        self.assertEqual(V.validar({"42": 0}, abierto), ["$.42: 0 es menor que el mínimo 1"])
        self.assertEqual(V.validar({"x": [1]}, {"type": "object", "properties": {}}), [])  # por omisión se admite todo

    def test_enum_y_const_distinguen_true_de_1(self):
        self.assertEqual(V.validar(1, {"const": True}), ["$: debe valer True y vale 1"])
        self.assertEqual(V.validar(True, {"const": True}), [])
        self.assertEqual(V.validar(True, {"enum": [1, 2]}), ["$: True no es ninguno de [1, 2]"])
        self.assertEqual(V.validar("contact", {"enum": ["contact"]}), [])
        self.assertEqual(V.validar("intersects", {"enum": ["contact"]}), ["$: 'intersects' no es ninguno de ['contact']"])

    def test_listas(self):
        sub = {"type": "array", "minItems": 1, "maxItems": 2, "uniqueItems": True, "items": {"type": "string"}}
        self.assertEqual(V.validar(["42"], sub), [])
        self.assertEqual(V.validar([], sub), ["$: necesita al menos 1 elemento(s) y tiene 0"])
        self.assertEqual(V.validar(["a", "b", "c"], sub), ["$: admite como mucho 2 elemento(s) y tiene 3"])
        self.assertEqual(V.validar(["a", "a"], sub), ["$: tiene elementos repetidos"])
        self.assertEqual(V.validar(["a", 1], sub), ["$[1]: se esperaba string y hay entero (1)"])

    def test_rangos_incluidos_y_excluidos(self):
        self.assertEqual(V.validar(0, {"minimum": 0}), [])
        self.assertEqual(V.validar(-1, {"minimum": 0}), ["$: -1 es menor que el mínimo 0"])
        self.assertEqual(V.validar(0, {"exclusiveMinimum": 0}), ["$: 0 debe ser mayor que 0"])
        self.assertEqual(V.validar(0.5, {"exclusiveMinimum": 0}), [])
        self.assertEqual(V.validar(3, {"maximum": 2}), ["$: 3 es mayor que el máximo 2"])
        self.assertEqual(V.validar(2, {"exclusiveMaximum": 2}), ["$: 2 debe ser menor que 2"])
        self.assertEqual(V.validar(True, {"minimum": 5}), [])  # un booleano no es número: lo dice `type`, no el rango

    def test_patron_y_longitud(self):
        sha = {"type": "string", "pattern": "^[0-9a-f]{64}$"}
        self.assertEqual(V.validar("0" * 64, sha), [])
        self.assertEqual(len(V.validar("0" * 63, sha)), 1)
        self.assertEqual(len(V.validar("G" * 64, sha)), 1)
        self.assertEqual(V.validar("", {"minLength": 1}), ["$: '' es más corto que 1"])
        self.assertEqual(V.validar("abcd", {"maxLength": 3}), ["$: 'abcd' es más largo que 3"])

    def test_ref_local_con_defs_y_referencias_imposibles(self):
        con_defs = {"$defs": {"entero": {"type": "integer", "minimum": 1}}, "type": "object", "properties": {"k": {"$ref": "#/$defs/entero"}}}
        self.assertEqual(V.validar({"k": 3}, con_defs), [])
        self.assertEqual(V.validar({"k": 0}, con_defs), ["$.k: 0 es menor que el mínimo 1"])
        with self.assertRaises(V.EsquemaInvalido):
            V.validar({"k": 3}, {"properties": {"k": {"$ref": "#/$defs/no_existe"}}})
        with self.assertRaises(V.EsquemaInvalido):
            V.validar({"k": 3}, {"properties": {"k": {"$ref": "https://ejemplo.invalid/esquema.json"}}})

    def test_all_of_if_then_else(self):
        esq = {"allOf": [{"type": "object"}, {"required": ["a"]}],
               "if": {"required": ["modo"], "properties": {"modo": {"const": "x"}}},
               "then": {"required": ["b"]}, "else": {"required": ["c"]}}
        self.assertEqual(V.validar({"a": 1, "modo": "x", "b": 1}, esq), [])
        self.assertEqual(V.validar({"a": 1, "modo": "x"}, esq), ["$: falta la clave obligatoria 'b'"])
        self.assertEqual(V.validar({"a": 1, "modo": "y", "c": 1}, esq), [])
        self.assertEqual(V.validar({"a": 1}, esq), ["$: falta la clave obligatoria 'c'"])
        self.assertEqual(V.validar({"modo": "y", "c": 1}, esq), ["$: falta la clave obligatoria 'a'"])

    def test_falla_cerrado_ante_palabras_clave_que_no_implementa(self):
        for esq in ({"oneOf": []}, {"format": "date"}, {"not": {}}, {"patternProperties": {}},
                    {"properties": {"x": {"anyOf": []}}}, {"items": {"format": "uri"}}, {"allOf": [{"contains": {}}]},
                    {"if": {"dependentRequired": {}}}):
            with self.assertRaises(V.EsquemaInvalido, msg=str(esq)):
                V.validar({}, esq)
        self.assertEqual(V.palabras_no_soportadas({"type": "object", "properties": {"x": {"enum": [1]}}, "$comment": "c"}), [])
        self.assertEqual(V.palabras_no_soportadas({"oneOf": []}), ["#: palabra clave no soportada 'oneOf' (falla cerrado)"])


class EsquemaDelContrato(unittest.TestCase):
    def test_esquema_usa_solo_el_subconjunto_y_esta_cerrado(self):
        esq = esquema()
        self.assertEqual(V.palabras_no_soportadas(esq), [])
        self.assertIn("M-A2-16", esq["$comment"])
        self.assertIs(esq["additionalProperties"], False)
        for nombre in ("meta", "io", "territory_contract", "modulos", "validation"):
            self.assertIs(esq["properties"][nombre]["additionalProperties"], False, nombre)
        modulos = esq["properties"]["modulos"]["properties"]
        self.assertTrue(modulos)
        for nombre, sub in modulos.items():
            self.assertIs(sub["additionalProperties"], False, nombre)

    def test_todo_objeto_del_esquema_esta_cerrado_salvo_los_declarados(self):
        # Mata los debilitamientos del esquema que solo abren un bloque (additionalProperties a true o ausente, o sin `type`), que los
        # contratos vivos no notan porque ningún contrato real trae claves de más.
        abiertos, sin_tipo = {}, []
        for ruta, nodo in objetos_del_esquema(esquema()):
            if "properties" in nodo and "object" not in tipos_de(nodo):
                sin_tipo.append(ruta)
            if nodo.get("additionalProperties") is not False:
                abiertos[ruta] = nodo.get("additionalProperties", "(ausente)")
        self.assertEqual(sin_tipo, [], "bloque con `properties` y sin `type: object`")
        self.assertEqual(sorted(abiertos), sorted(OBJETOS_ABIERTOS), "objeto abierto sin declarar, o excepción que ya no existe")
        for ruta, motivo in OBJETOS_ABIERTOS.items():
            self.assertGreaterEqual(len(motivo.split()), 3, ruta)

    def test_el_barrido_de_cierre_detecta_los_debilitamientos_que_antes_sobrevivian(self):
        def debilitar(ruta: list[str], cambio) -> dict:
            esq = copy.deepcopy(esquema())
            nodo = esq
            for parte in ruta:
                nodo = nodo[parte]
            cambio(nodo)
            return esq

        def veredicto(esq: dict) -> tuple[list[str], list[str]]:
            objetos = list(objetos_del_esquema(esq))
            return ([r for r, n in objetos if n.get("additionalProperties") is not False and r not in OBJETOS_ABIERTOS],
                    [r for r, n in objetos if "properties" in n and "object" not in tipos_de(n)])

        self.assertEqual(veredicto(esquema()), ([], []))
        rsc = ["properties", "resolved_source_contract", "properties"]
        casos = [
            ("sources abierto", debilitar(rsc + ["sources"], lambda n: n.__setitem__("additionalProperties", True)), "resolved_source_contract.sources"),
            ("temporal sin additionalProperties", debilitar(rsc + ["temporal"], lambda n: n.pop("additionalProperties")), "resolved_source_contract.temporal"),
            ("runtime abierto", debilitar(rsc + ["runtime"], lambda n: n.__setitem__("additionalProperties", {})), "resolved_source_contract.runtime"),
            ("meta abierto", debilitar(["properties", "meta"], lambda n: n.__setitem__("additionalProperties", True)), "meta"),
            ("raíz abierta", debilitar([], lambda n: n.pop("additionalProperties")), "(raíz)"),
        ]
        for nombre, esq, ruta in casos:
            with self.subTest(nombre):
                self.assertEqual(veredicto(esq)[0], [ruta])
        sin_type = debilitar(["properties", "meta"], lambda n: n.pop("type"))
        self.assertEqual(veredicto(sin_type), ([], ["meta"]))

    def test_todos_los_contratos_del_arbol_pasan(self):
        contratos = V.contratos_del_arbol(ROOT)
        # Los `_2025` de cada territorio (los que lista el catálogo) están dentro del barrido: no es un glob vacío.
        esperados = [p for d in sorted((ROOT / "motor" / "territorios").iterdir()) for p in [d / "config" / f"{d.name}_2025.yaml"] if p.is_file()]
        self.assertTrue(esperados)
        self.assertTrue(set(esperados) <= set(contratos), "un contrato _2025 con `modulos` no entra en el barrido")
        rechazados = {}
        for ruta in contratos:
            errores = V.errores_contrato(yaml.load(ruta.read_text(encoding="utf-8"), Loader=CARGADOR), esquema())
            if errores:
                rechazados[str(ruta.relative_to(ROOT))] = errores[:3]
        self.assertEqual(rechazados, {})

    def test_control_positivo_nac42_y_cli_sobre_todos(self):
        self.assertEqual(V.errores_contrato(nac42(), esquema()), [])
        with contextlib.redirect_stdout(io.StringIO()) as salida:
            codigo = V.main(["--todos"])
        self.assertEqual(codigo, 0)
        self.assertRegex(salida.getvalue(), r"\n?\d+ válidos, 0 rechazados de \d+\n$")

    def test_ocho_mutaciones_de_la_auditoria_las_rechaza_el_esquema(self):
        casos = [
            ("borrar working_crs de M02", lambda c: c["modulos"][M02].pop("working_crs"), "falta la clave obligatoria 'working_crs'"),
            ("borrar min_shared_border_m", lambda c: c["modulos"][M02].pop("min_shared_border_m"), "falta la clave obligatoria 'min_shared_border_m'"),
            ("min_shared_border_m = 0 en modo tierra", lambda c: c["modulos"][M02].__setitem__("min_shared_border_m", 0),
             "min_shared_border_m: 0 debe ser mayor que 0"),
            ("errata min_shared_border_mm", lambda c: c["modulos"][M02].__setitem__("min_shared_border_mm", 1.0),
             "clave no declarada 'min_shared_border_mm' (¿quisiste decir 'min_shared_border_m'?)"),
            ("clave desconocida en la raíz", lambda c: c.__setitem__("foo", "bar"), "$: clave no declarada 'foo'"),
            ("require_non_null_population falso", lambda c: c["validation"].__setitem__("require_non_null_population", False),
             "$.validation.require_non_null_population: debe valer True y vale False"),
            ("predicate intersects", lambda c: c["modulos"][M02].__setitem__("predicate", "intersects"),
             "predicate: 'intersects' no es ninguno de ['contact']"),
            ("working_crs en grados", lambda c: c["modulos"][M02].__setitem__("working_crs", "EPSG:4326"),
             "working_crs: 'EPSG:4326' no es ninguno de ['EPSG:3035'"),
        ]
        for nombre, mutacion, esperado in casos:
            with self.subTest(nombre):
                errores = mutar(mutacion)
                self.assertTrue(any(esperado in e for e in errores), f"{nombre}: {errores}")

    def test_novena_mutacion_anio_de_poblacion_la_rechaza_la_puerta(self):
        # El año de población vive en tres sitios que deben coincidir: coherencia ENTRE campos, que JSON Schema no expresa. La puerta
        # (ddd_core.territory_contract, M-A2-05) la rechaza; el esquema solo acota el rango del año.
        def anios(contrato: dict) -> list[str]:
            errores: list[str] = []
            modulos = [contrato["modulos"][nombre] for nombre in puerta.MODULES]
            puerta._admit_m01_m03(contrato, modulos, errores, [])
            return [e for e in errores if e.startswith("ANIO_POBLACION_INCOHERENTE")]

        self.assertEqual(anios(nac42()), [])
        contrato = nac42()
        contrato["meta"]["source_population_year"] = 2099
        self.assertEqual(len(anios(contrato)), 1)
        self.assertEqual(mutar(lambda c: c["meta"].__setitem__("source_population_year", 1800)),
                         ["$.meta.source_population_year: 1800 es menor que el mínimo 1900"])

    def test_otras_mutaciones_por_tipo_rango_enumeracion_y_estructura(self):
        casos = [
            ("techo 1.0", lambda c: c["territory_contract"].__setitem__("population_cap_ratio", 1.0), "population_cap_ratio: 1.0 debe ser mayor que 1"),
            ("techo como texto", lambda c: c["territory_contract"].__setitem__("population_cap_ratio", "1.15"), "se esperaba number y hay texto ('1.15')"),
            ("K como texto", lambda c: c["territory_contract"].__setitem__("k_districts", "1"), "k_districts: se esperaba integer"),
            ("K cero", lambda c: c["territory_contract"].__setitem__("k_districts", 0), "k_districts: 0 es menor que el mínimo 1"),
            ("origen de K desconocido", lambda c: c["territory_contract"].__setitem__("k_source", "capricho"), "k_source: 'capricho' no es ninguno"),
            ("autorización fuera de la enumeración", lambda c: c["meta"].__setitem__("production_authorization", "AUTORIZADO"), "production_authorization"),
            ("meta.year ausente", lambda c: c["meta"].pop("year"), "falta la clave obligatoria 'year'"),
            ("errata en territory_contract", lambda c: c["territory_contract"].__setitem__("population_cap_ratioo", 1.15),
             "clave no declarada 'population_cap_ratioo' (¿quisiste decir 'population_cap_ratio'?)"),
            ("errata en validation", lambda c: c["validation"].__setitem__("require_graph_contiguityy", True), "clave no declarada 'require_graph_contiguityy'"),
            ("errata en meta", lambda c: c["meta"].__setitem__("contract_levl", "x"), "clave no declarada 'contract_levl'"),
            ("módulo ausente", lambda c: c["modulos"].pop("modulo_04_generar_semillas"), "falta la clave obligatoria 'modulo_04_generar_semillas'"),
            ("módulo desconocido", lambda c: c["modulos"].__setitem__("modulo_09_otro", {}), "clave no declarada 'modulo_09_otro'"),
            ("errata en M05", lambda c: c["modulos"]["modulo_05_optimizar_distritos"].__setitem__("anneal_itrs", 1), "clave no declarada 'anneal_itrs'"),
            ("strict_expected_k falso", lambda c: c["modulos"]["modulo_06_consolidar_distritos"].__setitem__("strict_expected_k", False), "strict_expected_k"),
            ("CRS de M06 en grados", lambda c: c["modulos"]["modulo_06_consolidar_distritos"].__setitem__("metric_crs", "EPSG:4326"), "metric_crs"),
            ("nivel de contrato bootstrap", lambda c: c["meta"].__setitem__("contract_level", "bootstrap_m01_m03"), "contract_level: debe valer 'production_m01_m06'"),
            ("puente sin motivo", lambda c: c["modulos"][M02].__setitem__("topology_bridges", [{"u": "a", "v": "b", "admin_scope": "province:42", "edge_type": "x", "source": "s"}]),
             "falta la clave obligatoria 'reason'"),
            ("sha256 corto", lambda c: c["generation_state"].__setitem__("package_sha256", "abc"), "package_sha256"),
            ("provincia repetida", lambda c: c["territory_contract"].__setitem__("province_codes", ["42", "42"]), "tiene elementos repetidos"),
        ]
        for nombre, mutacion, esperado in casos:
            with self.subTest(nombre):
                errores = mutar(mutacion)
                self.assertTrue(any(esperado in e for e in errores), f"{nombre}: {errores}")

    def test_modo_archipielago_admite_frontera_cero_y_el_modo_tierra_no(self):
        def con(modo, frontera):
            def mutacion(contrato):
                if modo is not None:
                    contrato["territory_contract"]["topology_mode"] = modo
                contrato["modulos"][M02]["min_shared_border_m"] = frontera
            return mutar(mutacion)

        self.assertEqual(con("archipelago", 0), [])
        self.assertEqual(con("land", 0), ["$.modulos.modulo_02_construir_adyacencias.min_shared_border_m: 0 debe ser mayor que 0"])
        self.assertEqual(con(None, 0), ["$.modulos.modulo_02_construir_adyacencias.min_shared_border_m: 0 debe ser mayor que 0"])
        self.assertEqual(con("archipelago", -1), ["$.modulos.modulo_02_construir_adyacencias.min_shared_border_m: -1 es menor que el mínimo 0"])
        self.assertEqual(len(con("tierra", 1.0)), 1)  # un modo desconocido no se admite en silencio

    def test_working_crs_solo_se_exime_a_los_dos_heredados(self):
        def sin_crs(territorio):
            def mutacion(contrato):
                contrato["meta"]["territory_id"] = territorio
                contrato["modulos"][M02].pop("working_crs")
            return mutar(mutacion)

        for heredado in sorted(puerta.CONTRACTS_WITHOUT_WORKING_CRS):
            self.assertEqual(sin_crs(heredado), [], heredado)
        self.assertEqual(sin_crs("nac42"), ["$.modulos.modulo_02_construir_adyacencias: falta la clave obligatoria 'working_crs'"])

    def test_listas_del_esquema_y_de_la_puerta_coinciden(self):
        esq = esquema()
        defs, props = esq["$defs"], esq["properties"]
        self.assertEqual(set(defs["epsg_metrico"]["enum"]), {f"EPSG:{codigo}" for codigo in puerta.METRIC_CRS})
        self.assertEqual(set(props["modulos"]["properties"][M02]["properties"]["predicate"]["enum"]), set(puerta.M02_PREDICATES))
        self.assertEqual(set(props["territory_contract"]["properties"]["k_source"]["enum"]), set(puerta.K_SOURCES))
        self.assertEqual(set(props["meta"]["properties"]["production_authorization"]["enum"]), set(puerta.PRODUCTION_AUTHORIZATIONS))
        self.assertEqual(props["meta"]["properties"]["schema_family"]["const"], puerta.SCHEMA_FAMILY)
        self.assertEqual(props["meta"]["properties"]["contract_schema_version"]["const"], puerta.PRODUCTION_SCHEMA_VERSION)
        self.assertEqual(set(esq["properties"]), set(puerta.ROOT_KEYS))
        for nombre, claves in puerta.MODULE_KEYS.items():
            self.assertEqual(set(props["modulos"]["properties"][nombre]["properties"]), set(claves), nombre)
        self.assertEqual(set(puerta.MODULES), set(esq["properties"]["modulos"]["required"]))
        self.assertLessEqual(set(puerta.CONTRACT_KEYS), set(props["territory_contract"]["required"]))
        heredados = esq["allOf"][0]["if"]["properties"]["meta"]["properties"]["territory_id"]["enum"]
        self.assertEqual(set(heredados), set(puerta.CONTRACTS_WITHOUT_WORKING_CRS))

    def test_el_documento_lista_las_claves_del_esquema(self):
        def bloque(etiqueta: str) -> dict:
            nodo = esquema()
            if etiqueta != "raíz":
                for parte in etiqueta.split("."):
                    nodo = nodo["properties"][parte]
            return nodo

        patron = re.compile(r"^- `(?P<bloque>[^`]+)` \((?P<estado>cerrado|abierto)\) — obligatorias: (?P<req>.*?); opcionales: (?P<opt>.*)\.$")
        filas = [m for m in (patron.match(linea) for linea in DOC.read_text(encoding="utf-8").splitlines()) if m]
        self.assertTrue(filas)
        listados = {m["bloque"] for m in filas}
        for m in filas:
            sub = bloque(m["bloque"])
            req = re.findall(r"`([^`]+)`", m["req"])
            opt = re.findall(r"`([^`]+)`", m["opt"])
            self.assertEqual(req, sub.get("required", []), f"{m['bloque']}: obligatorias")
            self.assertEqual(set(req) | set(opt), set(sub["properties"]), f"{m['bloque']}: claves")
            self.assertEqual(m["estado"] == "cerrado", sub.get("additionalProperties") is False, m["bloque"])
        # los bloques del esquema que el documento tiene que cubrir: la raíz, los de primer nivel con claves cerradas y todos los módulos
        necesarios = {"raíz", "meta", "io", "territory_contract", "validation", *(f"modulos.{n}" for n in esquema()["properties"]["modulos"]["properties"])}
        self.assertLessEqual(necesarios, listados)


class ContratoEscritoPorElMaterializador(unittest.TestCase):
    """Revisión R3 (mayor): `materializar_contrato_generacion` escribe `package_contract_sha256` si el id del paquete no es canónico."""

    @staticmethod
    def contrato_materializado(id_paquete: str) -> tuple[dict, str]:
        """Rama real: lee un paquete sintético (sin red) con `resolved_source_contract()` y lo copia con `_apply_source_contract()`."""
        en_paquete = {"schema": "ddd.resolved-source-contract/1.0",
                      "territory": {"territory_id": id_paquete, "territory_name": "Territorio de ejemplo", "project_edition": "2025"},
                      "sources": {}, "runtime": {}}
        sha_paquete = hashlib.sha256(json.dumps(en_paquete, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
        en_paquete["contract_sha256"] = sha_paquete
        with tempfile.TemporaryDirectory() as td:
            with zipfile.ZipFile(Path(td) / "prepared_sources.zip", "w") as paquete:
                paquete.writestr("resolved_source_contract.json", json.dumps(en_paquete))
            resuelto = materializador.resolved_source_contract(Path(td))
        contrato = nac42()
        base = {"schema": "ddd.source-baseline/1.0", "edition": "2025", "population_year": 2025, "section_year": 2025,
                "population_total": 1000, "target_section_count": 2,
                "package_sha256": "a" * 64, "compatibility_report_sha256": "b" * 64, "compatibility_identity_sha256": "c" * 64}
        fuentes = [{"path": "inputs/poblacion.csv", "sha256": "d" * 64, "role": "population", "source_id": "poblacion"},
                   {"path": "inputs/seccionado.zip", "sha256": "e" * 64, "role": "target_sectioning", "source_id": "seccionado"}]
        materializador._apply_source_contract(contrato, population_year=2025, section_year=2025, baseline=base, source_inputs=fuentes,
                                              resolved_contract=resuelto)
        return contrato, sha_paquete

    def test_id_no_canonico_el_contrato_que_escribe_la_rama_real_cumple_el_esquema(self):
        contrato, sha_paquete = self.contrato_materializado(id_legacy("aut02"))
        escrito = contrato["resolved_source_contract"]
        self.assertEqual(escrito["territory"]["territory_id"], "aut02")
        self.assertEqual(escrito["package_contract_sha256"], sha_paquete)  # la rama de id no canónico, no la canónica
        self.assertNotEqual(escrito["contract_sha256"], sha_paquete)
        self.assertEqual(V.errores_contrato(contrato, esquema()), [])

    def test_id_canonico_no_escribe_la_clave_y_tambien_cumple(self):
        contrato, _ = self.contrato_materializado("aut02")
        self.assertNotIn("package_contract_sha256", contrato["resolved_source_contract"])
        self.assertEqual(V.errores_contrato(contrato, esquema()), [])

    def test_package_contract_sha256_es_un_sha256_y_el_esquema_lo_comprueba(self):
        contrato, _ = self.contrato_materializado(id_legacy("aut02"))
        contrato["resolved_source_contract"]["package_contract_sha256"] = "no-es-un-sha"
        errores = V.errores_contrato(contrato, esquema())
        self.assertEqual(len(errores), 1)
        self.assertIn("$.resolved_source_contract.package_contract_sha256", errores[0])


class FixturesCongelados(unittest.TestCase):
    """El fixture t349 (contratos tal como los dejan los robots) cumple el esquema; solo dos conservan claves muertas que el esquema rechaza."""

    def contratos(self) -> dict[str, dict]:
        rutas = sorted(T349.glob("*/config/*_2025.yaml"))
        self.assertTrue(rutas)
        return {r.parent.parent.name: yaml.load(r.read_text(encoding="utf-8"), Loader=CARGADOR) for r in rutas}

    def test_fixture_t349_cumple_el_esquema_salvo_las_claves_muertas(self):
        contratos = self.contratos()
        self.assertLessEqual({"nac01", "aut11"}, set(contratos))
        ajenos, muertas = {}, {}
        for territorio, contrato in contratos.items():
            for error in V.errores_contrato(contrato, esquema()):
                clave = re.search(r"clave no declarada '([^']+)'", error)
                if clave and clave.group(1) in CLAVES_MUERTAS:
                    muertas.setdefault(territorio, set()).add(clave.group(1))
                else:
                    ajenos.setdefault(territorio, []).append(error)
        self.assertEqual(ajenos, {})
        # El contrato congelado de aut02 (P58) y el de aut12 (P59) son los únicos que las conservan; los vivos ya no las traen.
        self.assertEqual(muertas, {"aut02": {"municipality_min_districts_rule", "municipality_max_districts_rule"},
                                   "aut12": {"require_closed_core_province_residual_feasibility"}})

    def test_el_contrato_de_nac01_del_fixture_valida_entero(self):
        # nac01 lleva `resolved_source_contract.package_contract_sha256` (id no canónico del paquete) y ninguna clave muerta.
        self.assertEqual(V.errores_contrato(self.contratos()["nac01"], esquema()), [])

    def test_las_claves_muertas_no_son_del_contrato_y_los_contratos_vivos_no_las_traen(self):
        self.assertEqual(set(CLAVES_MUERTAS) & nombres_de_propiedades(esquema()), set())
        for ruta in V.contratos_del_arbol(ROOT):
            texto = ruta.read_text(encoding="utf-8")
            for clave in CLAVES_MUERTAS:
                self.assertNotIn(clave, texto, f"{ruta.relative_to(ROOT)} trae la clave muerta {clave}")


class OtroPais(unittest.TestCase):
    """Un contrato de otro país se valida con el mismo esquema; solo su CRS proyectado hay que declararlo en la lista cerrada."""

    @staticmethod
    def contrato_ficticio(crs: str) -> dict:
        contrato = nac42()
        contrato["meta"].update({"territory_id": "xx01", "territory": "Territorio de ejemplo", "run_name": "xx01_2025", "scope": "regional"})
        tc = contrato["territory_contract"]
        tc.update({"unit_id_role": "precinct", "admin_level_1_role": "state", "admin_level_2_role": "county", "province_codes": ["A1"],
                   "k_source": "decision_propia"})
        contrato["modulos"][M02]["working_crs"] = crs
        contrato["modulos"]["modulo_01_preparar_base_territorial"]["province_codes"] = ["A1"]
        contrato["validation"]["expected_province_codes"] = ["A1"]
        return contrato

    def test_contrato_de_otro_pais_pasa_con_un_crs_de_la_lista(self):
        self.assertEqual(V.errores_contrato(self.contrato_ficticio("EPSG:32629"), esquema()), [])

    def test_un_crs_proyectado_nuevo_se_declara_en_el_esquema_y_basta(self):
        contrato = self.contrato_ficticio("EPSG:2180")  # CRS proyectado de otro país: no está en la lista cerrada
        errores = V.errores_contrato(contrato, esquema())
        self.assertEqual(len(errores), 1)
        self.assertIn("working_crs: 'EPSG:2180' no es ninguno de", errores[0])
        ampliado = copy.deepcopy(esquema())
        ampliado["$defs"]["epsg_metrico"]["enum"].append("EPSG:2180")
        self.assertEqual(V.errores_contrato(contrato, ampliado), [])


class LineaDeOrdenes(unittest.TestCase):
    def ejecutar(self, argumentos: list[str]) -> tuple[int, str]:
        with contextlib.redirect_stdout(io.StringIO()) as salida, contextlib.redirect_stderr(io.StringIO()):
            return V.main(argumentos), salida.getvalue()

    def test_codigos_de_salida_valido_rechazado_e_ilegible(self):
        with tempfile.TemporaryDirectory() as td:
            bueno, malo, roto = Path(td, "bueno.yaml"), Path(td, "malo.yaml"), Path(td, "roto.yaml")
            bueno.write_text(yaml.safe_dump(nac42(), sort_keys=False, allow_unicode=True), encoding="utf-8")
            contrato = nac42()
            contrato["modulos"][M02]["min_shared_border_mm"] = 1.0
            malo.write_text(yaml.safe_dump(contrato, sort_keys=False, allow_unicode=True), encoding="utf-8")
            roto.write_text("meta: [sin cerrar\n", encoding="utf-8")
            self.assertEqual(self.ejecutar([str(bueno)])[0], 0)
            codigo, salida = self.ejecutar([str(malo)])
            self.assertEqual(codigo, 2)
            self.assertIn("clave no declarada 'min_shared_border_mm'", salida)
            self.assertIn("0 válidos, 1 rechazados de 1", salida)
            self.assertEqual(self.ejecutar([str(roto)])[0], 3)

    def test_esquema_con_palabra_no_soportada_sale_con_3(self):
        with tempfile.TemporaryDirectory() as td:
            esq, doc = Path(td, "e.schema.json"), Path(td, "d.json")
            esq.write_text(json.dumps({"oneOf": []}), encoding="utf-8")
            doc.write_text("{}", encoding="utf-8")
            self.assertEqual(self.ejecutar(["--esquema", str(esq), str(doc)])[0], 3)


if __name__ == "__main__":
    unittest.main()
