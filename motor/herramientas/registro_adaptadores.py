#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Registro único de los adaptadores de entrada de `motor/herramientas/` (electorales y de población/geometría) y de sus pruebas de mutación.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Inventario de adaptadores con su función de entrada, sus códigos de error y su batería de mutación
FECHA: 2026-12-18
ESTADO: candidato
CAMBIOS: 1.0.0 (M-A1-17, auditoría 18-12): fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: H-A1-05 y H-A1-10 de la auditoría: cada fuente nueva copiaba la plantilla de otra sin una lista de los adaptadores que existen, de lo que cada
  uno rechaza ni de cómo se prueba, y el coste de abrir otra fuente u otro país (C10) no se podía medir. Este fichero es esa lista. Es el inventario de los
  adaptadores CONOCIDOS, no una prueba de que no haya otro: el descubrimiento (abajo) es una red, no una garantía.
QUÉ HACE: declara, para cada adaptador, su módulo, su función de entrada, la clase de excepción con que rechaza, los códigos de error estables que lanza
  (literales de su código fuente: se contrastan en las pruebas), qué mutaciones genéricas le aplican (y cuáles no, con el motivo) y dónde está su batería
  (`caso`: un `módulo:función` de `pruebas/tests/` o, vacío, «sin batería todavía» con el motivo en `pendiente`). `sin_registro()` descubre los módulos que
  leen una fuente y no están registrados ni en `EXCEPCIONES_SIN_REGISTRO`, por tres vías: el nombre (`PATRONES_DESCUBRIMIENTO`), una lista cerrada de lectores
  cuyo nombre no encaja (`LECTORES_FUERA_DE_PATRON`) y el contenido (una función de nivel superior de `FUNCIONES_LECTORAS`: `parse_votes`, `read_results`…,
  cualquiera que sea el nombre del fichero); `problemas()` comprueba, sin importar ningún adaptador (solo `ast` y texto), que lo declarado es cierto. `pruebas/tests/test_bateria_mutacion_adaptadores.py` ejecuta la batería.
  La guía para añadir una fuente es `documentacion/GUIA_NUEVA_FUENTE.md`.
NO HACE: no importa ni ejecuta ningún adaptador, no cambia el comportamiento de ninguno y no lee datos. No sustituye los totales oficiales independientes (H-A1-06).
  No detecta un lector que no se llame como un adaptador, no esté en la lista cerrada y no tenga una función lectora de `FUNCIONES_LECTORAS`: ese se añade a
  mano al encontrarlo (en la revisión R7 se hallaron así tres).
Uso: python motor/herramientas/registro_adaptadores.py            (tabla del inventario)
     python motor/herramientas/registro_adaptadores.py --verificar (sale con 1 y la lista si algo no cuadra)
"""
from __future__ import annotations

import argparse
import ast
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERRAMIENTAS = Path(__file__).resolve().parent

# Mutaciones genéricas de la batería. `especifica` agrupa los rechazos propios de un adaptador que no son de otra clase (línea ajena, suma que no cuadra...).
MUTACIONES = ("vacio", "truncado", "no_numerico", "negativo", "duplicado", "huerfano", "codificacion", "provincia_invalida",
              "sha_ausente", "sha_incorrecto", "especifica")

# Un módulo de `motor/herramientas/` cuyo nombre encaja con alguno de estos patrones es un adaptador y debe estar registrado.
PATRONES_DESCUBRIMIENTO = ("adaptador*.py", "fuente_*.py", "resultados_oficiales_*.py")

# Lectores de una fuente oficial que el nombre NO atrapa (lista cerrada y explícita): están registrados y deben seguir estándolo. La prueba exige que esta lista
# sea exactamente «registrados menos los que encuentra el nombre», de modo que no sobra ni falta ninguno.
LECTORES_FUERA_DE_PATRON = ("adquirir_fuentes_oficiales", "adquirir_siel_andalucia_2026", "doble_vuelta", "materializar_fuentes_nacionales_ine",
                            "procesar_f10_resultados_aragon_cyl", "siel_a_secciones")

# Contenido: un módulo con una de estas funciones de NIVEL SUPERIOR lee votos o resultados de una fuente, se llame como se llame el fichero. Estricto a propósito
# (nombre exacto, `def` en la columna 0): `csv.DictReader` junto a `sha256` aparece en unos 90 módulos de `motor/herramientas/` y no distingue una fuente
# oficial de un artefacto propio.
FUNCIONES_LECTORAS = ("parse_votes", "parse_results", "read_votes", "read_results", "parsear_votos", "parsear_resultados",
                      "leer_votos", "leer_resultados", "cargar_votos", "cargar_resultados")
_RE_FUNCION_LECTORA = re.compile(r"^(?:async\s+)?def (?:" + "|".join(FUNCIONES_LECTORAS) + r")\(", re.M)

# Módulos que encajan con un patrón y NO son adaptadores de entrada. Solo puede encoger: el techo está también en la prueba (TECHO_EXCEPCIONES).
EXCEPCIONES_SIN_REGISTRO = {
    "fuente_r2": "baja y sube ficheros de R2 por huella; no lee ni interpreta datos electorales ni territoriales",
    "tiempos_motor": "su `leer_resultados` lee los RESULTADO.json de las ejecuciones del propio motor (estado y segundos), no resultados electorales de una fuente",
}


@dataclass(frozen=True)
class Adaptador:
    id: str                                  # identificador estable, en minúsculas
    modulo: str                              # fichero de `motor/herramientas/` sin «.py»
    entrada: str                             # función (o clase) de entrada, definida en el módulo
    familia: str                             # «electoral» (votos por mesa o sección) o «territorial» (población y geometría)
    formato: str                             # formato de la entrada que lee
    excepcion: str                           # clase con que rechaza: definida en el módulo o `ValueError`
    codigos: tuple[str, ...] = ()            # códigos estables que lanza (vacío: rechaza con un mensaje, sin código)
    prefijo: str = ""                        # prefijo de sus códigos («EDB_»): se contrasta con los literales de su fuente
    mutaciones: tuple[str, ...] = ()         # mutaciones genéricas que le aplican (cada una con ≥ 1 caso en la batería)
    no_aplica: dict[str, str] = field(default_factory=dict)   # mutación genérica → por qué no le aplica
    caso: str = ""                           # «módulo:función» de `pruebas/tests/` que devuelve sus casos; vacío = los lleva la batería común
    pendiente: str = ""                      # sin batería todavía: qué falta (solo puede encoger; techo en la prueba)
    cubierto_por: tuple[str, ...] = ()       # pruebas propias ya existentes (informativo; las comprueba `problemas()`)


ADAPTADORES: tuple[Adaptador, ...] = (
    Adaptador(
        id="eleccionesdb", modulo="adaptador_eleccionesdb", entrada="build", familia="electoral", formato="sqlite (snapshot de EleccionesDB)",
        excepcion="EleccionesDBError", prefijo="EDB_",
        codigos=("EDB_PROVINCIA_FUERA_DE_CCAA", "EDB_PROVINCIA_INVALIDA", "EDB_SECCION_SIN_VOTOS", "EDB_SIGLA_VACIA", "EDB_VOTO_DUPLICADO",
                 "EDB_VOTO_PARTIDO_AUSENTE", "EDB_VOTO_TERRITORIO_AUSENTE"),
        mutaciones=("vacio", "truncado", "no_numerico", "negativo", "duplicado", "huerfano", "provincia_invalida", "sha_ausente", "sha_incorrecto"),
        no_aplica={"codificacion": "SQLite guarda el texto en UTF-8 y no hay columna con codificación propia que mutar",
                   "especifica": "los rechazos propios (sigla vacía, sección sin votos, provincia de otra comunidad) están en vacio y provincia_invalida"},
        cubierto_por=("test_adaptadores_fallo_cerrado", "test_adaptador_eleccionesdb"),
    ),
    Adaptador(
        id="generales", modulo="adaptador_infoelectoral_generales", entrada="convertir", familia="electoral", formato="zip de registros de ancho fijo (Infoelectoral por mesa)",
        excepcion="GeneralesError", prefijo="GEN_",
        codigos=("GEN_CANDIDATURA_REPETIDA", "GEN_CANDIDATURA_REPETIDA_EN_MESA", "GEN_CANDIDATURA_SIN_SIGLAS", "GEN_CODIFICACION", "GEN_ENTERO_INVALIDO",
                 "GEN_ENTERO_NEGATIVO", "GEN_FICHEROS_AUSENTES", "GEN_LINEA_AJENA", "GEN_LINEA_CORTA", "GEN_MESA_DUPLICADA", "GEN_PROVINCIA_INVALIDA",
                 "GEN_SECCION_NO_NUMERICA", "GEN_SHA256_AUSENTE", "GEN_SHA256_DISCREPANTE", "GEN_SHA256_DISTINTO", "GEN_SHA256_INVALIDO", "GEN_SIN_MESAS",
                 "GEN_SUMAS_INVALIDAS", "GEN_SUMA_NO_CUADRA", "GEN_VOTO_SIN_MESA"),
        mutaciones=("vacio", "truncado", "no_numerico", "negativo", "duplicado", "huerfano", "codificacion", "provincia_invalida", "sha_ausente",
                    "sha_incorrecto", "especifica"),
        cubierto_por=("test_adaptadores_fallo_cerrado", "test_adaptador_infoelectoral_generales"),
    ),
    Adaptador(
        id="doble_vuelta_votos", modulo="doble_vuelta", entrada="cargar_votos", familia="electoral", formato="csv (district_id, party, votes)",
        excepcion="ValueError", prefijo="DV_", codigos=("DV_VOTO_NEGATIVO", "DV_VOTO_NO_ENTERO"),
        mutaciones=("vacio", "truncado", "no_numerico", "negativo", "codificacion", "especifica"),
        no_aplica={"duplicado": "las filas repetidas de un distrito y partido se suman a propósito (test_votos_validos_no_cambian)",
                   "huerfano": "el CSV es una tabla plana sin otra tabla a la que referirse",
                   "provincia_invalida": "la entrada identifica distritos, no provincias",
                   "sha_ausente": "el CSV no lleva huella: la fija quien lo descarga (`doble_vuelta.generar` solo la anota en el manifiesto)",
                   "sha_incorrecto": "el CSV no lleva huella: la fija quien lo descarga (`doble_vuelta.generar` solo la anota en el manifiesto)"},
        cubierto_por=("test_adaptadores_fallo_cerrado", "test_doble_vuelta_oraculo"),
    ),
    Adaptador(
        id="minsait_csv", modulo="adaptador_minsait_csv", entrada="build", familia="electoral", formato="csv largo por mesa (Minsait o Infoelectoral convertido)",
        excepcion="ValueError",
        mutaciones=("vacio", "truncado", "no_numerico", "negativo", "duplicado", "codificacion", "provincia_invalida", "sha_ausente", "sha_incorrecto", "especifica"),
        no_aplica={"huerfano": "el CSV es una tabla plana: no hay otra tabla a la que una fila pueda faltar"},
        cubierto_por=("test_adaptador_minsait_csv",),
    ),
    Adaptador(
        id="infoelectoral_mesas", modulo="fuente_infoelectoral_mesas", entrada="convert", familia="electoral", formato="zip de registros de ancho fijo (Infoelectoral por mesa)",
        excepcion="ValueError",
        mutaciones=("vacio", "truncado", "no_numerico", "negativo", "duplicado", "huerfano", "codificacion", "provincia_invalida", "sha_ausente", "sha_incorrecto", "especifica"),
        cubierto_por=("test_fuente_infoelectoral_mesas",),
    ),
    Adaptador(
        id="siel_andalucia_2026", modulo="adaptador_siel_andalucia_2026", entrada="build", familia="electoral", formato="snapshot csv + manifest json (SIEL, Junta de Andalucía)",
        excepcion="ValueError", pendiente="fixture de 6.044 secciones en test_adaptador_siel_andalucia_2026 (método `_snapshot`, no importable): hay que extraerlo antes de mutarlo",
        cubierto_por=("test_adaptador_siel_andalucia_2026",),
    ),
    Adaptador(
        id="siel_a_secciones", modulo="siel_a_secciones", entrada="convertir", familia="electoral", formato="snapshot SIEL → secciones",
        excepcion="ValueError", pendiente="sin fixture mínima propia; su prueba usa el snapshot real (test_t785_siel_a_secciones)",
        cubierto_por=("test_t785_siel_a_secciones",),
    ),
    Adaptador(
        id="oficial_autonomicas", modulo="adaptador_oficial_autonomicas", entrada="construir", familia="electoral", formato="ficheros oficiales de cinco comunidades (zip, xlsx, csv, json)",
        excepcion="ValueError", pendiente="cinco formatos distintos: una fixture por comunidad (aut04, aut06, aut10, aut15, aut16)",
        cubierto_por=("test_t747h_fuentes_oficiales_autonomicas",),
    ),
    Adaptador(
        id="sadei_asturias_2023", modulo="adaptador_sadei_asturias_2023", entrada="construir", familia="electoral", formato="volcado oficial versionado (SADEI)",
        excepcion="ValueError", pendiente="lee un volcado versionado con su huella; falta una fixture mínima",
        cubierto_por=("test_adaptador_sadei_asturias_2023",),
    ),
    Adaptador(
        id="clm_2023", modulo="adaptador_clm_2023", entrada="construir", familia="electoral", formato="volcado oficial versionado (Castilla-La Mancha)",
        excepcion="ValueError", pendiente="lee un volcado versionado con su huella; falta una fixture mínima",
        cubierto_por=("test_adaptador_clm_2023",),
    ),
    Adaptador(
        id="crem_murcia_2023", modulo="adaptador_crem_murcia_2023", entrada="construir", familia="electoral", formato="dos hojas xls oficiales (CREM)",
        excepcion="ValueError", pendiente="lee dos xls oficiales; falta una fixture mínima",
        cubierto_por=("test_adaptador_crem_murcia_2023",),
    ),
    Adaptador(
        id="infoelectoral_asambleas_2023", modulo="adaptador_infoelectoral_asambleas_2023", entrada="construir", familia="electoral", formato="zip de ficheros DAT (Ceuta y Melilla, locales 2023)",
        excepcion="ValueError", pendiente="usa el origen versionado con su huella; falta una fixture mínima",
        cubierto_por=("test_t676_asambleas_ceuta_melilla",),
    ),
    Adaptador(
        id="arbol_autonomicas", modulo="adaptadores_arbol_autonomicas", entrada="construir", familia="electoral", formato="árbol de ficheros (SADEI, CLM, CREM)",
        excepcion="ValueError", pendiente="delega en los tres adaptadores de árbol; su batería es la de ellos",
        cubierto_por=("test_t785_arbol_autonomicas",),
    ),
    Adaptador(
        id="resultados_boe", modulo="resultados_oficiales_boe", entrada="parsear_xml", familia="electoral", formato="xml o pdf del BOE (escaños y votos por circunscripción)",
        excepcion="ValueError", pendiente="falta una fixture mínima de XML del BOE",
        cubierto_por=("test_t330_resultados_boe",),
    ),
    Adaptador(
        id="observatorio", modulo="fuente_nazioenbehatokia", entrada="leer_provincia", familia="electoral", formato="json por provincia (Observatorio, fuente secundaria)",
        excepcion="ValueError", pendiente="falta una fixture mínima de json del Observatorio",
        cubierto_por=("test_fuente_nazioenbehatokia",),
    ),
    Adaptador(
        id="poblacion_ine_65034", modulo="adquirir_fuentes_oficiales", entrada="_filter_population", familia="territorial", formato="csv del INE (tabla 65034, población por sección)",
        excepcion="ValueError", pendiente="los payloads están en línea en test_fuentes_oficiales_preparacion (no importables); la geometría del seccionado aún no tiene adaptador propio",
        cubierto_por=("test_fuentes_oficiales_preparacion",),
    ),
    # Registrados tras la revisión R7: leen fuentes oficiales y el descubrimiento por nombre no los encontraba (ver LECTORES_FUERA_DE_PATRON).
    Adaptador(
        id="f10_aragon_cyl_2026", modulo="procesar_f10_resultados_aragon_cyl", entrada="process_aragon", familia="electoral",
        formato="xls oficiales de Aragón y csv oficial por mesa de Castilla y León 2026 (originales en archivo/docs/AUDITORIAS/F10_ELECTORAL_TRES_TERRITORIOS_20261020/originales/)",
        excepcion="ValueError",
        pendiente="motor/herramientas/procesar_f10_resultados_aragon_cyl.py lee los originales oficiales de la carpeta citada (xlrd y csv) y su prueba (test_f10_electoral_three_territories) "
                  "trabaja con ellos y con constructores de identidad, sin una fixture mínima que mutar; falta extraerla",
        cubierto_por=("test_f10_electoral_three_territories",),
    ),
    Adaptador(
        id="siel_andalucia_2026_api", modulo="adquirir_siel_andalucia_2026", entrada="parse_votes", familia="electoral", formato="json de la API del SIEL (Junta de Andalucía) por provincia, municipio, distrito y sección",
        excepcion="ValueError",
        pendiente="motor/herramientas/adquirir_siel_andalucia_2026.py (`parse_votes` y `build`) lee la API del SIEL, que no se llama desde las pruebas: falta una fixture de payload mínima "
                  "(su prueba test_adquirir_siel_andalucia_2026 solo cubre el índice de secciones y los puntos de reanudación)",
        cubierto_por=("test_adquirir_siel_andalucia_2026",),
    ),
    Adaptador(
        id="fuentes_nacionales_ine", modulo="materializar_fuentes_nacionales_ine", entrada="materialize", familia="territorial",
        formato="csv del INE (tabla 65034, población por sección) y shapefile del seccionado 2025 en dos zip protegidos",
        excepcion="ValueError",
        pendiente="motor/herramientas/materializar_fuentes_nacionales_ine.py (`validate_population_rows` y `materialize`) necesita geopandas y los zip oficiales de motor/territorios/congreso/fuentes/ine_2025_2025/; "
                  "su prueba (test_materializar_fuentes_nacionales_ine) usa filas sintéticas pero no una batería por mutación",
        cubierto_por=("test_materializar_fuentes_nacionales_ine",),
    ),
)


# --------------------------------------------------------------------------------------------------------------------------------------------------
def descubrir_por_nombre(herramientas: Path = HERRAMIENTAS) -> list[str]:
    """Módulos (sin «.py») de `motor/herramientas/` cuyo nombre encaja con `PATRONES_DESCUBRIMIENTO`."""
    return sorted({p.stem for patron in PATRONES_DESCUBRIMIENTO for p in Path(herramientas).glob(patron)})


def descubrir_por_contenido(herramientas: Path = HERRAMIENTAS) -> list[str]:
    """Módulos que definen en el nivel superior una función de `FUNCIONES_LECTORAS`, se llamen como se llamen."""
    return sorted(p.stem for p in Path(herramientas).glob("*.py") if _RE_FUNCION_LECTORA.search(p.read_text(encoding="utf-8", errors="replace")))


def descubrir(herramientas: Path = HERRAMIENTAS) -> list[str]:
    """Todo lo que lee una fuente según las tres vías: nombre, lista cerrada `LECTORES_FUERA_DE_PATRON` (los que existan) y contenido."""
    cerrada = {m for m in LECTORES_FUERA_DE_PATRON if (Path(herramientas) / f"{m}.py").is_file()}
    return sorted(set(descubrir_por_nombre(herramientas)) | cerrada | set(descubrir_por_contenido(herramientas)))


def sin_registro(herramientas: Path = HERRAMIENTAS) -> list[str]:
    """Lectores descubiertos (nombre, lista cerrada o contenido) que no están registrados ni en `EXCEPCIONES_SIN_REGISTRO`."""
    registrados = {a.modulo for a in ADAPTADORES}
    return [m for m in descubrir(herramientas) if m not in registrados and m not in EXCEPCIONES_SIN_REGISTRO]


def por_id(ident: str) -> Adaptador:
    for a in ADAPTADORES:
        if a.id == ident:
            return a
    raise KeyError(ident)


def sin_bateria() -> list[str]:
    """Ids registrados que aún no tienen batería (`pendiente` lleva el motivo). Solo puede encoger."""
    return [a.id for a in ADAPTADORES if a.pendiente]


def _nombres_de_nivel_superior(arbol: ast.Module) -> set[str]:
    return {n.name for n in arbol.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}


def codigos_en_fuente(texto: str, prefijo: str) -> set[str]:
    return set(re.findall(rf"\b{re.escape(prefijo)}[A-Z][A-Z0-9_]*[A-Z0-9]\b", texto)) if prefijo else set()


def problemas(herramientas: Path = HERRAMIENTAS) -> list[str]:
    """Lista de incoherencias entre el registro y el código (vacía = cuadra). No importa ningún adaptador."""
    malos: list[str] = []
    ids = [a.id for a in ADAPTADORES]
    modulos = [a.modulo for a in ADAPTADORES]
    for etiqueta, valores in (("id", ids), ("módulo", modulos)):
        for v in sorted({x for x in valores if valores.count(x) > 1}):
            malos.append(f"{etiqueta} repetido en el registro: {v}")
    for e in EXCEPCIONES_SIN_REGISTRO:
        if e in modulos:
            malos.append(f"{e} está registrado y también en EXCEPCIONES_SIN_REGISTRO")
        if not (Path(herramientas) / f"{e}.py").is_file():
            malos.append(f"EXCEPCIONES_SIN_REGISTRO cita {e}, que ya no existe: bórralo de la lista")
        elif e not in descubrir(herramientas):
            malos.append(f"EXCEPCIONES_SIN_REGISTRO cita {e}, que ya no encaja con ningún patrón ni función lectora: bórralo de la lista")
    por_nombre = set(descubrir_por_nombre(herramientas))
    for m in sorted({x for x in LECTORES_FUERA_DE_PATRON if LECTORES_FUERA_DE_PATRON.count(x) > 1}):
        malos.append(f"LECTORES_FUERA_DE_PATRON repite {m}")
    for m in LECTORES_FUERA_DE_PATRON:
        if m not in modulos:
            malos.append(f"{m} está en LECTORES_FUERA_DE_PATRON (lee una fuente y el nombre no lo encuentra) y no está registrado en ADAPTADORES")
        if not (Path(herramientas) / f"{m}.py").is_file():
            malos.append(f"LECTORES_FUERA_DE_PATRON cita {m}, que ya no existe: bórralo de la lista")
        if m in por_nombre:
            malos.append(f"LECTORES_FUERA_DE_PATRON cita {m}, que ya encuentra el nombre: bórralo de la lista")
    for a in ADAPTADORES:
        donde = f"{a.id} ({a.modulo})"
        ruta = Path(herramientas) / f"{a.modulo}.py"
        if not re.fullmatch(r"[a-z][a-z0-9_]*", a.id):
            malos.append(f"{donde}: id no válido")
        if a.familia not in ("electoral", "territorial"):
            malos.append(f"{donde}: familia {a.familia!r} desconocida")
        if not ruta.is_file():
            malos.append(f"{donde}: no existe {ruta.name}")
            continue
        texto = ruta.read_text(encoding="utf-8")
        try:
            definidos = _nombres_de_nivel_superior(ast.parse(texto))
        except SyntaxError as exc:  # pragma: no cover - un adaptador que no compila ya falla en otras pruebas
            malos.append(f"{donde}: no se puede leer: {exc}")
            continue
        if a.entrada not in definidos:
            malos.append(f"{donde}: la función de entrada {a.entrada} no está definida en el módulo")
        if a.excepcion != "ValueError" and a.excepcion not in definidos:
            malos.append(f"{donde}: la excepción {a.excepcion} no está definida en el módulo")
        if bool(a.codigos) != bool(a.prefijo):
            malos.append(f"{donde}: `codigos` y `prefijo` van juntos")
        if a.codigos:
            declarados, en_fuente = set(a.codigos), codigos_en_fuente(texto, a.prefijo)
            if len(declarados) != len(a.codigos):
                malos.append(f"{donde}: códigos repetidos")
            if declarados - en_fuente:
                malos.append(f"{donde}: códigos declarados que el módulo no contiene: {sorted(declarados - en_fuente)}")
            if en_fuente - declarados:
                malos.append(f"{donde}: códigos {a.prefijo}* del módulo sin declarar: {sorted(en_fuente - declarados)}")
        desconocidas = (set(a.mutaciones) | set(a.no_aplica)) - set(MUTACIONES)
        if desconocidas:
            malos.append(f"{donde}: mutaciones desconocidas {sorted(desconocidas)}")
        if a.pendiente:
            if a.mutaciones or a.caso:
                malos.append(f"{donde}: `pendiente` y batería a la vez")
            if len(a.pendiente.split()) < 3:
                malos.append(f"{donde}: `pendiente` sin motivo legible")
        else:
            if set(a.mutaciones) & set(a.no_aplica):
                malos.append(f"{donde}: una mutación no puede aplicar y no aplicar a la vez: {sorted(set(a.mutaciones) & set(a.no_aplica))}")
            falta = set(MUTACIONES) - set(a.mutaciones) - set(a.no_aplica)
            if falta:
                malos.append(f"{donde}: mutaciones sin decidir (aplican o no aplican con motivo): {sorted(falta)}")
            if not a.mutaciones:
                malos.append(f"{donde}: batería sin mutaciones")
        for m, motivo in a.no_aplica.items():
            if len(motivo.split()) < 3:
                malos.append(f"{donde}: no_aplica[{m}] sin motivo legible")
        if a.caso and not re.fullmatch(r"[a-z0-9_]+:[a-z_][a-z0-9_]*", a.caso):
            malos.append(f"{donde}: `caso` debe ser «módulo:función»")
    return malos


def _tabla() -> str:
    filas = [f"{'id':<30} {'módulo':<42} {'entrada':<18} {'códigos':>7}  batería"]
    for a in ADAPTADORES:
        filas.append(f"{a.id:<30} {a.modulo:<42} {a.entrada:<18} {len(a.codigos):>7}  {'pendiente' if a.pendiente else str(len(a.mutaciones)) + ' mutaciones'}")
    return "\n".join(filas)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Inventario de adaptadores de entrada de motor/herramientas/")
    ap.add_argument("--verificar", action="store_true", help="sale con 1 si el registro no cuadra con el código o falta un lector por registrar")
    args = ap.parse_args(argv)
    if not args.verificar:
        print(_tabla())
        return 0
    malos = problemas() + [f"lector sin registro: {m} (regístralo en ADAPTADORES o, si no lee una fuente, en EXCEPCIONES_SIN_REGISTRO con el motivo)" for m in sin_registro()]
    for m in malos:
        print(m, file=sys.stderr)
    return 1 if malos else 0


if __name__ == "__main__":
    raise SystemExit(main())
