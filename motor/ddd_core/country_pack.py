# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: ddd_core.country_pack — carga y validación del paquete de país
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Carga y validación del paquete de país
FECHA: 2026-12-18
ESTADO: candidato
FUNCIÓN: lee `paises/<iso>/pack.yaml`, lo valida contra `motor/configuracion/esquemas/country_pack.schema.json` y contra las reglas entre
  campos que JSON Schema no expresa (anchuras de la clave, prefijos de nivel, nombres de campo únicos) y devuelve un `CountryPack` de solo
  lectura con la estructura de la clave (`SectionKeySpec`) y la tabla rol → columna. Solo biblioteca estándar y PyYAML (sin jsonschema, que no
  está en los locks): el validador implementa únicamente las palabras clave que usa el esquema y falla cerrado ante cualquier otra.
NO HACE: no lo importa ningún módulo del motor (M01-M08, `ddd_core`, herramientas): no cambia ningún comportamiento ni entra en ninguna huella.
  Tampoco normaliza claves ni lee datos; los criterios del motor (suelo, techo, K, atomicidad) no viven aquí.
CAMBIOS: fichero nuevo.
MOTIVO: M-A9GOB-07 (auditoría 18-12-2026, escala mundial): sin una interfaz de «paquete de país» el motor sigue atado a España; este módulo es
  el primer punto de extensión (ver documentacion/PAQUETE_DE_PAIS.md).
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import copy
import difflib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

RAIZ = Path(__file__).resolve().parents[2]
RUTA_ESQUEMA = RAIZ / "motor" / "configuracion" / "esquemas" / "country_pack.schema.json"
DIR_PAISES = RAIZ / "paises"
FAMILIA = "ddd-country-pack/1.0"

# Palabras clave de JSON Schema que entiende este validador. Cualquier otra en el esquema es un error (no se ignora en silencio).
_ANOTACIONES = frozenset({"$schema", "$id", "$comment", "title", "description", "examples", "default"})
_VALIDACION = frozenset({
    "type", "required", "properties", "additionalProperties", "items", "minItems", "maxItems", "uniqueItems",
    "enum", "const", "pattern", "minLength", "maxLength", "minimum", "maximum", "$ref", "$defs", "if", "then",
})
_NOMBRES_TIPO = {dict: "objeto", list: "lista", str: "texto", bool: "booleano", int: "entero", float: "número", type(None): "nulo"}


class CountryPackError(ValueError):
    """Paquete de país inválido. `errores` lista cada fallo con la ruta del campo."""

    def __init__(self, errores: list[str], origen: str = "") -> None:
        self.errores = list(errores)
        self.origen = str(origen)
        donde = f" ({self.origen})" if self.origen else ""
        super().__init__(f"paquete de país inválido{donde}: {len(self.errores)} error(es)\n  - " + "\n  - ".join(self.errores))


# --------------------------------------------------------------------------------------------------------------------------------
# Validador mínimo de JSON Schema
# --------------------------------------------------------------------------------------------------------------------------------

def _revisar_palabras(esquema: Any, ruta: str, errores: list[str]) -> None:
    if not isinstance(esquema, dict):
        errores.append(f"{ruta}: un subesquema debe ser un objeto")
        return
    for clave in esquema:
        if clave not in _ANOTACIONES and clave not in _VALIDACION:
            errores.append(f"{ruta}: palabra clave de JSON Schema no soportada por el validador: {clave!r}")
    for clave in ("properties", "$defs"):
        for nombre, sub in (esquema.get(clave) or {}).items():
            _revisar_palabras(sub, f"{ruta}/{clave}/{nombre}", errores)
    for clave in ("items", "if", "then"):
        if clave in esquema:
            _revisar_palabras(esquema[clave], f"{ruta}/{clave}", errores)
    adicional = esquema.get("additionalProperties")
    if isinstance(adicional, dict):
        _revisar_palabras(adicional, f"{ruta}/additionalProperties", errores)


def palabras_no_soportadas(esquema: dict) -> list[str]:
    """Palabras clave del esquema que el validador no implementa (vacío si el esquema es seguro de usar)."""
    errores: list[str] = []
    _revisar_palabras(esquema, "#", errores)
    return errores


def _es_tipo(valor: Any, tipo: str) -> bool:
    if tipo == "object":
        return isinstance(valor, dict)
    if tipo == "array":
        return isinstance(valor, list)
    if tipo == "string":
        return isinstance(valor, str)
    if tipo == "boolean":
        return isinstance(valor, bool)
    if tipo == "integer":
        return isinstance(valor, int) and not isinstance(valor, bool)
    if tipo == "number":
        return isinstance(valor, (int, float)) and not isinstance(valor, bool)
    if tipo == "null":
        return valor is None
    raise CountryPackError([f"tipo de JSON Schema desconocido: {tipo!r}"])


def _igual(a: Any, b: Any) -> bool:
    return type(a) is type(b) and a == b


def _nombre_tipo(valor: Any) -> str:
    return _NOMBRES_TIPO.get(type(valor), type(valor).__name__)


def _resolver_ref(ref: str, raiz: dict) -> dict:
    if not ref.startswith("#/"):
        raise CountryPackError([f"$ref no local no soportado: {ref!r}"])
    nodo: Any = raiz
    for parte in ref[2:].split("/"):
        if not isinstance(nodo, dict) or parte not in nodo:
            raise CountryPackError([f"$ref sin destino: {ref!r}"])
        nodo = nodo[parte]
    return nodo


def _validar(valor: Any, esquema: dict, raiz: dict, ruta: str, errores: list[str]) -> None:
    if "$ref" in esquema:
        _validar(valor, _resolver_ref(esquema["$ref"], raiz), raiz, ruta, errores)
    if "const" in esquema and not _igual(valor, esquema["const"]):
        errores.append(f"{ruta}: debe valer {esquema['const']!r} y vale {valor!r}")
    if "enum" in esquema and not any(_igual(valor, e) for e in esquema["enum"]):
        pista = ""
        if isinstance(valor, bool):
            pista = " (si es un código como NO u ON, ponlo entre comillas: YAML lo lee como booleano)"
        errores.append(f"{ruta}: {valor!r} no es ninguno de {esquema['enum']}{pista}")
    tipo = esquema.get("type")
    if tipo is not None:
        tipos = [tipo] if isinstance(tipo, str) else list(tipo)
        if not any(_es_tipo(valor, t) for t in tipos):
            pista = ""
            if isinstance(valor, bool) and "string" in tipos:
                pista = " (si es un código como NO u ON, ponlo entre comillas: YAML lo lee como booleano)"
            errores.append(f"{ruta}: se esperaba {'/'.join(tipos)} y hay {_nombre_tipo(valor)} ({valor!r}){pista}")
            return
    if isinstance(valor, dict):
        propiedades = esquema.get("properties", {})
        for nombre in esquema.get("required", []):
            if nombre not in valor:
                errores.append(f"{ruta}: falta el campo obligatorio {nombre!r}")
        for nombre in propiedades:
            if nombre in valor:
                _validar(valor[nombre], propiedades[nombre], raiz, f"{ruta}.{nombre}", errores)
        adicional = esquema.get("additionalProperties", True)
        for clave in sorted((k for k in valor if k not in propiedades), key=str):
            nombre = str(clave)
            if adicional is False:
                parecido = difflib.get_close_matches(nombre, list(propiedades), n=1)
                sugerencia = f" (¿quisiste decir {parecido[0]!r}?)" if parecido else ""
                errores.append(f"{ruta}: campo no declarado {nombre!r}{sugerencia}")
            elif isinstance(adicional, dict):
                _validar(valor[clave], adicional, raiz, f"{ruta}.{nombre}", errores)
    if isinstance(valor, list):
        if "minItems" in esquema and len(valor) < esquema["minItems"]:
            errores.append(f"{ruta}: necesita al menos {esquema['minItems']} elemento(s) y tiene {len(valor)}")
        if "maxItems" in esquema and len(valor) > esquema["maxItems"]:
            errores.append(f"{ruta}: admite como mucho {esquema['maxItems']} elemento(s) y tiene {len(valor)}")
        if esquema.get("uniqueItems"):
            vistos = [json.dumps(e, sort_keys=True, ensure_ascii=False, default=str) for e in valor]
            repetidos = sorted({v for v in vistos if vistos.count(v) > 1})
            if repetidos:
                errores.append(f"{ruta}: elementos repetidos {repetidos}")
        if "items" in esquema:
            for i, elemento in enumerate(valor):
                _validar(elemento, esquema["items"], raiz, f"{ruta}[{i}]", errores)
    if isinstance(valor, str):
        if "minLength" in esquema and len(valor) < esquema["minLength"]:
            errores.append(f"{ruta}: {valor!r} es más corto que {esquema['minLength']}")
        if "maxLength" in esquema and len(valor) > esquema["maxLength"]:
            errores.append(f"{ruta}: {valor!r} es más largo que {esquema['maxLength']}")
        if "pattern" in esquema and not re.search(esquema["pattern"], valor):
            errores.append(f"{ruta}: {valor!r} no cumple el patrón {esquema['pattern']}")
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        if "minimum" in esquema and valor < esquema["minimum"]:
            errores.append(f"{ruta}: {valor} es menor que {esquema['minimum']}")
        if "maximum" in esquema and valor > esquema["maximum"]:
            errores.append(f"{ruta}: {valor} es mayor que {esquema['maximum']}")
    if "if" in esquema and "then" in esquema:
        previos: list[str] = []
        _validar(valor, esquema["if"], raiz, ruta, previos)
        if not previos:
            _validar(valor, esquema["then"], raiz, ruta, errores)


def validar_contra_esquema(instancia: Any, esquema: dict, ruta: str = "pack") -> list[str]:
    """Errores de `instancia` frente a `esquema` (lista vacía si cumple). Falla cerrado si el esquema usa palabras clave no soportadas."""
    noportadas = palabras_no_soportadas(esquema)
    if noportadas:
        raise CountryPackError(noportadas, origen="esquema")
    errores: list[str] = []
    _validar(instancia, esquema, esquema, ruta, errores)
    return errores


def cargar_esquema(ruta: Path | str | None = None) -> dict:
    ruta = Path(ruta) if ruta is not None else RUTA_ESQUEMA
    try:
        esquema = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CountryPackError([f"no se puede leer el esquema {ruta}: {exc}"], origen="esquema") from exc
    noportadas = palabras_no_soportadas(esquema)
    if noportadas:
        raise CountryPackError(noportadas, origen=str(ruta))
    return esquema


# --------------------------------------------------------------------------------------------------------------------------------
# Reglas entre campos
# --------------------------------------------------------------------------------------------------------------------------------

def validar_semantica(datos: dict) -> list[str]:
    """Reglas que JSON Schema no expresa. Supone que `datos` ya cumple el esquema (si no, devuelve lo que pueda sin lanzar)."""
    errores: list[str] = []
    try:
        key = datos["unit"]["key"]
        niveles_clave = [(n["name"], n["width"]) for n in key["levels"]]
        nombres_clave = [n for n, _ in niveles_clave]
        if len(set(nombres_clave)) != len(nombres_clave):
            errores.append(f"pack.unit.key.levels: nombres de nivel repetidos {nombres_clave}")
        suma = sum(a for _, a in niveles_clave)
        if suma != key["width"]:
            errores.append(f"pack.unit.key.width: vale {key['width']} y la suma de las anchuras de sus niveles es {suma}")
        ancho = dict(niveles_clave)

        niveles = datos["levels"]
        roles = [n["role"] for n in niveles]
        esperados = ["admin1", "admin2", "admin3"][: len(niveles)]
        if roles != esperados:
            errores.append(f"pack.levels: los roles deben ir en orden {esperados} y van {roles}")
        previo = 0
        for i, nivel in enumerate(niveles):
            ruta = f"pack.levels[{i}]"
            propios = nivel["key_levels"]
            desconocidos = [n for n in propios if n not in ancho]
            if desconocidos:
                errores.append(f"{ruta}.key_levels: {desconocidos} no son niveles de la clave {nombres_clave}")
                continue
            if propios != nombres_clave[: len(propios)]:
                errores.append(f"{ruta}.key_levels: {propios} no es un prefijo de los niveles de la clave {nombres_clave}")
            if len(propios) >= len(nombres_clave):
                errores.append(f"{ruta}.key_levels: un nivel administrativo no puede abarcar toda la clave (ese es el nivel de la unidad)")
            if len(propios) <= previo:
                errores.append(f"{ruta}.key_levels: debe abarcar más niveles de la clave que el nivel anterior")
            previo = len(propios)

        campos: dict[str, str] = {}
        candidatos = [("unit.id_field", datos["unit"]["id_field"]), ("unit.source_id_field", datos["unit"]["source_id_field"])]
        for i, nivel in enumerate(niveles):
            candidatos.append((f"levels[{i}].id_field", nivel["id_field"]))
            if "name_field" in nivel:
                candidatos.append((f"levels[{i}].name_field", nivel["name_field"]))
        for donde, nombre in candidatos:
            if nombre in campos:
                errores.append(f"pack.{donde}: el nombre de campo {nombre!r} ya lo usa pack.{campos[nombre]}")
            else:
                campos[nombre] = donde

        kinds = [n["kind"] for n in niveles] + [datos["unit"]["kind"]]
        if len(set(kinds)) != len(kinds):
            errores.append(f"pack: los roles semánticos (`kind`) de la unidad y de los niveles deben ser distintos y son {kinds}")

        for uso in ("apportionment", "hard_barrier", "municipal_discipline"):
            quienes = [n["role"] for n in niveles if uso in n["uses"]]
            if len(quienes) > 1:
                errores.append(f"pack.levels: el uso {uso!r} solo puede tenerlo un nivel y lo declaran {quienes}")

        if datos["country"]["toponym_language"] not in datos["country"]["languages"]:
            errores.append("pack.country.toponym_language: debe ser uno de pack.country.languages")

        try:
            re.compile(datos["population"]["field_pattern"])
        except re.error as exc:
            errores.append(f"pack.population.field_pattern: expresión regular inválida ({exc})")

        geometria = datos["sources"]["geometry"]
        if geometria["crs"] != datos["crs"]["source"]:
            errores.append(f"pack.crs.source: {datos['crs']['source']!r} no coincide con pack.sources.geometry.crs {geometria['crs']!r}")
        if geometria["columns"]["unit_id"] != datos["unit"]["source_id_field"]:
            errores.append("pack.sources.geometry.columns.unit_id: debe coincidir con pack.unit.source_id_field")
        # M01 no renombra las columnas administrativas de la geometría: hasta M-A9GOB-19 el nombre de origen es el que leen M02-M06.
        if geometria["columns"]["admin1_id"] != niveles[0]["id_field"]:
            errores.append("pack.sources.geometry.columns.admin1_id: M01 no renombra columnas; debe coincidir con pack.levels[0].id_field")

        camara = (datos.get("electoral") or {}).get("chamber")
        if camara and camara["constituency_level"] not in roles:
            errores.append(f"pack.electoral.chamber.constituency_level: {camara['constituency_level']!r} no es un nivel declarado {roles}")
    except (KeyError, TypeError, IndexError) as exc:
        errores.append(f"pack: estructura incompleta para comprobar las reglas entre campos ({type(exc).__name__}: {exc})")
    return errores


def validar_pack(datos: Any, esquema: dict | None = None) -> list[str]:
    """Todos los errores de un paquete ya leído: esquema primero y, si cumple, reglas entre campos."""
    esquema = esquema if esquema is not None else cargar_esquema()
    errores = validar_contra_esquema(datos, esquema)
    if errores:
        return errores
    return validar_semantica(datos)


# --------------------------------------------------------------------------------------------------------------------------------
# Objetos de solo lectura
# --------------------------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class SectionKeySpec:
    """Estructura de la clave de unidad (M-A2-18): anchura total y niveles `(nombre, anchura)` de más general a más fino."""

    width: int
    levels: tuple[tuple[str, int], ...]
    charset: str = "digits"

    def anchura(self, niveles: list[str] | tuple[str, ...]) -> int:
        ancho = dict(self.levels)
        return sum(ancho[n] for n in niveles)

    def es_valida(self, clave: Any) -> bool:
        return isinstance(clave, str) and len(clave) == self.width and clave.isascii() and clave.isdigit()

    def separar(self, clave: str) -> dict[str, str]:
        if not self.es_valida(clave):
            raise ValueError(f"clave {clave!r} no válida: se esperan {self.width} cifras ASCII")
        salida: dict[str, str] = {}
        desde = 0
        for nombre, ancho in self.levels:
            salida[nombre] = clave[desde:desde + ancho]
            desde += ancho
        return salida

    def prefijo(self, clave: str, niveles: list[str] | tuple[str, ...]) -> str:
        """Código de un nivel administrativo: los primeros `anchura(niveles)` caracteres de la clave."""
        if not self.es_valida(clave):
            raise ValueError(f"clave {clave!r} no válida: se esperan {self.width} cifras ASCII")
        return clave[: self.anchura(niveles)]


@dataclass(frozen=True, eq=False)
class CountryPack:
    """Paquete de país validado. `datos` es una copia profunda: no se modifica."""

    iso3166_1: str
    datos: dict
    key: SectionKeySpec

    def campos(self) -> dict[str, str]:
        """Rol → nombre de columna: `unit_id`, `unit_source_id`, `adminN_id` y `adminN_name`."""
        salida = {"unit_id": self.datos["unit"]["id_field"], "unit_source_id": self.datos["unit"]["source_id_field"]}
        for nivel in self.datos["levels"]:
            salida[f"{nivel['role']}_id"] = nivel["id_field"]
            if "name_field" in nivel:
                salida[f"{nivel['role']}_name"] = nivel["name_field"]
        return salida

    def campo(self, rol: str) -> str:
        campos = self.campos()
        if rol not in campos:
            raise KeyError(f"rol {rol!r} sin campo en el paquete {self.iso3166_1}; roles: {sorted(campos)}")
        return campos[rol]

    def nivel(self, rol: str) -> dict:
        for nivel in self.datos["levels"]:
            if nivel["role"] == rol:
                return nivel
        raise KeyError(f"el paquete {self.iso3166_1} no declara el nivel {rol!r}")


class _CargadorEstricto(yaml.SafeLoader):
    """SafeLoader que rechaza claves repetidas en un mapa (PyYAML se queda con la última sin avisar)."""

    def construct_mapping(self, node, deep=False):  # noqa: D401
        if isinstance(node, yaml.MappingNode):
            self.flatten_mapping(node)
            vistos: set = set()
            for clave_nodo, _ in node.value:
                clave = self.construct_object(clave_nodo, deep=True)
                try:
                    hash(clave)
                except TypeError as exc:
                    raise yaml.constructor.ConstructorError(None, None, f"clave no hashable: {clave!r}", clave_nodo.start_mark) from exc
                if clave in vistos:
                    raise yaml.constructor.ConstructorError(None, None, f"clave repetida: {clave!r}", clave_nodo.start_mark)
                vistos.add(clave)
        return super().construct_mapping(node, deep=deep)


def ruta_pack(iso3166_1: str) -> Path:
    return DIR_PAISES / iso3166_1.lower() / "pack.yaml"


def paises_disponibles() -> list[str]:
    """Códigos ISO (mayúsculas) de los `paises/<iso>/pack.yaml` presentes."""
    if not DIR_PAISES.is_dir():
        return []
    return sorted(p.parent.name.upper() for p in DIR_PAISES.glob("*/pack.yaml"))


def cargar_pack(ruta: Path | str, esquema: dict | None = None) -> CountryPack:
    """Lee y valida un `pack.yaml`. Lanza `CountryPackError` con todos los fallos; sin pack válido no hay `CountryPack`."""
    ruta = Path(ruta)
    try:
        texto = ruta.read_text(encoding="utf-8")
    except OSError as exc:
        raise CountryPackError([f"no se puede leer el fichero: {exc}"], origen=str(ruta)) from exc
    try:
        datos = yaml.load(texto, Loader=_CargadorEstricto)  # noqa: S506 - SafeLoader propio
    except yaml.YAMLError as exc:
        raise CountryPackError([f"YAML no válido: {exc}"], origen=str(ruta)) from exc
    if not isinstance(datos, dict):
        raise CountryPackError([f"la raíz debe ser un objeto y es {_nombre_tipo(datos)}"], origen=str(ruta))
    errores = validar_pack(datos, esquema)
    if not errores and ruta.parent.parent.name == "paises" and ruta.parent.name != datos["country"]["iso3166_1"].lower():
        errores.append(f"pack.country.iso3166_1: {datos['country']['iso3166_1']!r} no coincide con el directorio paises/{ruta.parent.name}/")
    if errores:
        raise CountryPackError(errores, origen=str(ruta))
    llave = datos["unit"]["key"]
    clave = SectionKeySpec(width=llave["width"], levels=tuple((n["name"], n["width"]) for n in llave["levels"]), charset=llave["charset"])
    return CountryPack(iso3166_1=datos["country"]["iso3166_1"], datos=copy.deepcopy(datos), key=clave)


def cargar_pack_de_pais(iso3166_1: str, esquema: dict | None = None) -> CountryPack:
    """`cargar_pack(paises/<iso>/pack.yaml)`; exige que el país tenga pack."""
    ruta = ruta_pack(iso3166_1)
    if not ruta.is_file():
        raise CountryPackError([f"el país {iso3166_1!r} no tiene paquete; disponibles: {paises_disponibles()}"], origen=str(ruta))
    return cargar_pack(ruta, esquema)
