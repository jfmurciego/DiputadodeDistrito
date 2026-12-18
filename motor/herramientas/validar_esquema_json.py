#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
HERRAMIENTA: Validador mínimo de JSON Schema y puerta de esquema del contrato de territorio
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Esquema formal del contrato de territorio, sin dependencias nuevas
FECHA: 2026-12-18
ESTADO: candidato
QUÉ HACE: valida un documento (YAML o JSON) contra un esquema JSON con un subconjunto de JSON Schema 2020-12 implementado solo con la
  biblioteca estándar (`jsonschema` no está en los locks de operacion/ y añadirlo exigiría hashes). Por defecto valida contratos de territorio
  contra `motor/configuracion/esquemas/contrato_territorio.schema.json`. FALLA CERRADO: una palabra clave del esquema que no conoce es un error,
  no se ignora (un esquema ampliado con `oneOf` o `format` no pasa en silencio).
SUBCONJUNTO IMPLEMENTADO: anotaciones (`$schema`, `$id`, `$comment`, `title`, `description`, `examples`, `default`); `type` (uno o varios de
  object, array, string, number, integer, boolean, null; un booleano no es número ni entero y un `1.0` no es entero); `enum`, `const`;
  `properties`, `required`, `additionalProperties` (false, true o subesquema); `items`, `minItems`, `maxItems`, `uniqueItems`; `minLength`,
  `maxLength`, `pattern` (búsqueda, no coincidencia total: ancla con ^ y $); `minimum`, `maximum`, `exclusiveMinimum`, `exclusiveMaximum`;
  `$ref` local (`#/$defs/...`) con `$defs`; `allOf`, `if`/`then`/`else`. Fuera: `oneOf`, `anyOf`, `not`, `format`, `patternProperties`,
  referencias remotas. Lo que JSON Schema no expresa (coherencia ENTRE campos: mismo año de población en tres sitios, K contra el catálogo,
  cadena de rutas M01→M06) lo sigue comprobando la puerta de admisión (`ddd_core/territory_contract.py`).
USO: python motor/herramientas/validar_esquema_json.py --todos            (los contratos `modulos` de motor/territorios y bases congeladas)
     python motor/herramientas/validar_esquema_json.py contrato.yaml ...  (contratos sueltos, contra el esquema del contrato)
     python motor/herramientas/validar_esquema_json.py --esquema otro.schema.json doc.yaml
  Código de salida: 0 todo válido, 2 algún documento rechazado, 3 esquema inválido o fichero ilegible.
CAMBIOS: fichero nuevo.
MOTIVO: M-A2-16 (auditoría 18-12-2026): el contrato de territorio no tenía esquema formal y aceptaba claves con errata; terceros y otros países
  necesitan un documento legible por máquina de lo que es un contrato válido.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
ESQUEMA_CONTRATO = ROOT / "motor" / "configuracion" / "esquemas" / "contrato_territorio.schema.json"
DIRECTORIOS_CONTRATOS = ("motor/territorios/*/config/*.yaml", "motor/configuracion/historico_epoca/bases_congeladas/*.yaml")

ANOTACIONES = frozenset({"$schema", "$id", "$comment", "title", "description", "examples", "default"})
VALIDACION = frozenset({
    "type", "enum", "const", "properties", "required", "additionalProperties", "items", "minItems", "maxItems", "uniqueItems",
    "minLength", "maxLength", "pattern", "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "$ref", "$defs",
    "allOf", "if", "then", "else",
})
_TIPOS = ("object", "array", "string", "number", "integer", "boolean", "null")
_NOMBRE_TIPO = {dict: "objeto", list: "lista", str: "texto", bool: "booleano", int: "entero", float: "número", type(None): "nulo"}


class EsquemaInvalido(ValueError):
    """El esquema usa palabras clave que este validador no implementa o está mal formado."""


def _es_tipo(valor: Any, tipo: str) -> bool:
    if tipo == "object":
        return isinstance(valor, dict)
    if tipo == "array":
        return isinstance(valor, list)
    if tipo == "string":
        return isinstance(valor, str)
    if tipo == "boolean":
        return isinstance(valor, bool)
    if tipo == "null":
        return valor is None
    if tipo == "integer":  # estricto: un 1.0 de YAML es un número, no un entero (la puerta exige `int`)
        return isinstance(valor, int) and not isinstance(valor, bool)
    if tipo == "number":
        return isinstance(valor, (int, float)) and not isinstance(valor, bool)
    raise EsquemaInvalido(f"tipo de JSON Schema desconocido: {tipo!r}")


def _igual(a: Any, b: Any) -> bool:
    """Igualdad de JSON: `true` no es `1` (en Python `True == 1`)."""
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_igual(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_igual(a[k], b[k]) for k in a)
    return type(a) is type(b) and a == b


def _nombre(valor: Any) -> str:
    return _NOMBRE_TIPO.get(type(valor), type(valor).__name__)


def _clave_json(valor: Any) -> str:
    return json.dumps(valor, sort_keys=True, ensure_ascii=False, default=str)


def palabras_no_soportadas(esquema: Any, ruta: str = "#") -> list[str]:
    """Palabras clave del esquema (en cualquier subesquema) que este validador no implementa. Vacío = esquema seguro de usar."""
    if esquema is True or esquema is False:
        return []
    if not isinstance(esquema, dict):
        return [f"{ruta}: un subesquema debe ser un objeto o un booleano"]
    errores = [
        f"{ruta}: palabra clave no soportada {clave!r} (falla cerrado)"
        for clave in esquema if clave not in ANOTACIONES and clave not in VALIDACION
    ]
    for clave in ("properties", "$defs"):
        for nombre, sub in (esquema.get(clave) or {}).items():
            errores += palabras_no_soportadas(sub, f"{ruta}/{clave}/{nombre}")
    for clave in ("items", "if", "then", "else", "additionalProperties"):
        if clave in esquema and not isinstance(esquema[clave], bool):
            errores += palabras_no_soportadas(esquema[clave], f"{ruta}/{clave}")
    for i, sub in enumerate(esquema.get("allOf") or []):
        errores += palabras_no_soportadas(sub, f"{ruta}/allOf/{i}")
    return errores


def _resolver_ref(ref: str, raiz: dict) -> Any:
    if not ref.startswith("#/"):
        raise EsquemaInvalido(f"$ref no local, no soportado: {ref!r}")
    nodo: Any = raiz
    for parte in ref[2:].split("/"):
        parte = parte.replace("~1", "/").replace("~0", "~")
        if not isinstance(nodo, dict) or parte not in nodo:
            raise EsquemaInvalido(f"$ref sin destino: {ref!r}")
        nodo = nodo[parte]
    return nodo


def _validar(valor: Any, esquema: Any, raiz: dict, ruta: str, errores: list[str], profundidad: int = 0) -> None:
    if esquema is True:
        return
    if esquema is False:
        errores.append(f"{ruta}: el esquema no admite ningún valor aquí")
        return
    if profundidad > 40:
        raise EsquemaInvalido(f"{ruta}: esquema demasiado profundo (¿$ref circular?)")
    if "$ref" in esquema:
        _validar(valor, _resolver_ref(esquema["$ref"], raiz), raiz, ruta, errores, profundidad + 1)
    if "type" in esquema:
        tipos = [esquema["type"]] if isinstance(esquema["type"], str) else list(esquema["type"])
        if not any(_es_tipo(valor, t) for t in tipos):
            errores.append(f"{ruta}: se esperaba {'/'.join(tipos)} y hay {_nombre(valor)} ({valor!r})")
            return  # lo demás carece de sentido con el tipo equivocado
    if "const" in esquema and not _igual(valor, esquema["const"]):
        errores.append(f"{ruta}: debe valer {esquema['const']!r} y vale {valor!r}")
    if "enum" in esquema and not any(_igual(valor, e) for e in esquema["enum"]):
        errores.append(f"{ruta}: {valor!r} no es ninguno de {esquema['enum']}")
    if isinstance(valor, dict):
        propiedades = esquema.get("properties") or {}
        for nombre in esquema.get("required") or []:
            if nombre not in valor:
                errores.append(f"{ruta}: falta la clave obligatoria {nombre!r}")
        for nombre, sub in propiedades.items():
            if nombre in valor:
                _validar(valor[nombre], sub, raiz, f"{ruta}.{nombre}", errores, profundidad + 1)
        adicional = esquema.get("additionalProperties", True)
        for clave in sorted((k for k in valor if k not in propiedades), key=str):
            if adicional is False:
                parecida = difflib.get_close_matches(str(clave), [str(p) for p in propiedades], n=1)
                pista = f" (¿quisiste decir {parecida[0]!r}?)" if parecida else ""
                errores.append(f"{ruta}: clave no declarada {str(clave)!r}{pista}")
            elif adicional is not True:
                _validar(valor[clave], adicional, raiz, f"{ruta}.{clave}", errores, profundidad + 1)
    if isinstance(valor, list):
        if "minItems" in esquema and len(valor) < esquema["minItems"]:
            errores.append(f"{ruta}: necesita al menos {esquema['minItems']} elemento(s) y tiene {len(valor)}")
        if "maxItems" in esquema and len(valor) > esquema["maxItems"]:
            errores.append(f"{ruta}: admite como mucho {esquema['maxItems']} elemento(s) y tiene {len(valor)}")
        if esquema.get("uniqueItems"):
            vistos = [_clave_json(e) for e in valor]
            if len(set(vistos)) != len(vistos):
                errores.append(f"{ruta}: tiene elementos repetidos")
        if "items" in esquema:
            for i, elemento in enumerate(valor):
                _validar(elemento, esquema["items"], raiz, f"{ruta}[{i}]", errores, profundidad + 1)
    if isinstance(valor, str):
        if "minLength" in esquema and len(valor) < esquema["minLength"]:
            errores.append(f"{ruta}: {valor!r} es más corto que {esquema['minLength']}")
        if "maxLength" in esquema and len(valor) > esquema["maxLength"]:
            errores.append(f"{ruta}: {valor!r} es más largo que {esquema['maxLength']}")
        if "pattern" in esquema and not re.search(esquema["pattern"], valor):
            errores.append(f"{ruta}: {valor!r} no cumple el patrón {esquema['pattern']}")
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        if "minimum" in esquema and valor < esquema["minimum"]:
            errores.append(f"{ruta}: {valor!r} es menor que el mínimo {esquema['minimum']}")
        if "maximum" in esquema and valor > esquema["maximum"]:
            errores.append(f"{ruta}: {valor!r} es mayor que el máximo {esquema['maximum']}")
        if "exclusiveMinimum" in esquema and valor <= esquema["exclusiveMinimum"]:
            errores.append(f"{ruta}: {valor!r} debe ser mayor que {esquema['exclusiveMinimum']}")
        if "exclusiveMaximum" in esquema and valor >= esquema["exclusiveMaximum"]:
            errores.append(f"{ruta}: {valor!r} debe ser menor que {esquema['exclusiveMaximum']}")
    for sub in esquema.get("allOf") or []:
        _validar(valor, sub, raiz, ruta, errores, profundidad + 1)
    if "if" in esquema:
        previos: list[str] = []
        _validar(valor, esquema["if"], raiz, ruta, previos, profundidad + 1)
        rama = "then" if not previos else "else"
        if rama in esquema:
            _validar(valor, esquema[rama], raiz, ruta, errores, profundidad + 1)


def validar(instancia: Any, esquema: dict, ruta: str = "$") -> list[str]:
    """Errores de `instancia` frente a `esquema` (lista vacía si cumple). Lanza EsquemaInvalido si el esquema usa algo no soportado."""
    no_soportadas = palabras_no_soportadas(esquema)
    if no_soportadas:
        raise EsquemaInvalido("; ".join(no_soportadas))
    errores: list[str] = []
    _validar(instancia, esquema, esquema, ruta, errores)
    return errores


def cargar_json(ruta: Path | str) -> Any:
    return json.loads(Path(ruta).read_text(encoding="utf-8"))


def cargar_documento(ruta: Path | str) -> Any:
    """YAML o JSON según la extensión. PyYAML solo se importa si hace falta (el motor del esquema no lo necesita)."""
    ruta = Path(ruta)
    if ruta.suffix.lower() in (".yaml", ".yml"):
        import yaml
        cargador = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
        return yaml.load(ruta.read_text(encoding="utf-8"), Loader=cargador)
    return cargar_json(ruta)


def cargar_esquema_contrato() -> dict:
    return cargar_json(ESQUEMA_CONTRATO)


def errores_contrato(contrato: Any, esquema: dict | None = None) -> list[str]:
    """Errores de un contrato de territorio (ya cargado) frente al esquema del contrato de producción M01-M06."""
    return validar(contrato, esquema if esquema is not None else cargar_esquema_contrato())


def contratos_del_arbol(raiz: Path | str = ROOT) -> list[Path]:
    """Ficheros YAML con bloque `modulos` (contratos M01-M06) de motor/territorios y de las bases congeladas del histórico."""
    raiz = Path(raiz)
    encontrados: list[Path] = []
    for patron in DIRECTORIOS_CONTRATOS:
        for ruta in sorted(raiz.glob(patron)):
            if re.search(r"^modulos:\s*$", ruta.read_text(encoding="utf-8"), re.MULTILINE):
                encontrados.append(ruta)
    return encontrados


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Valida documentos YAML/JSON contra un esquema JSON (subconjunto, solo biblioteca estándar)")
    parser.add_argument("ficheros", nargs="*", help="documentos a validar")
    parser.add_argument("--esquema", default=str(ESQUEMA_CONTRATO), help="esquema (por defecto el del contrato de territorio)")
    parser.add_argument("--todos", action="store_true", help="todos los contratos con `modulos` del árbol")
    args = parser.parse_args(argv)
    try:
        esquema = cargar_json(args.esquema)
        previo = palabras_no_soportadas(esquema)
        if previo:
            raise EsquemaInvalido("; ".join(previo))
    except (OSError, ValueError) as exc:
        print(f"ESQUEMA_INVALIDO: {exc}", file=sys.stderr)
        return 3
    ficheros = [Path(f) for f in args.ficheros] + (contratos_del_arbol() if args.todos else [])
    if not ficheros:
        parser.error("indica ficheros o --todos")
    rechazados = 0
    for ruta in ficheros:
        try:
            errores = validar(cargar_documento(ruta), esquema)
        except Exception as exc:  # fichero ilegible, YAML mal formado o esquema inválido: no se confunde con «rechazado»
            print(f"ILEGIBLE {ruta}: {exc.__class__.__name__}: {exc}", file=sys.stderr)
            return 3
        if errores:
            rechazados += 1
            print(f"RECHAZADO {ruta}")
            for error in errores[:20]:
                print(f"  - {error}")
            if len(errores) > 20:
                print(f"  ... y {len(errores) - 20} más")
    print(f"{len(ficheros) - rechazados} válidos, {rechazados} rechazados de {len(ficheros)}")
    return 2 if rechazados else 0


if __name__ == "__main__":
    raise SystemExit(main())
