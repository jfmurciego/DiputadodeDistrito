#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Excepciones al suelo de población en los datos abiertos: bloque de INDEX.json, aviso de ficha y sección del README (M-A4CERT-13).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.0 · FECHA: 2026-12-20 · ESTADO: candidato
CAMBIOS: 1.1.0 (M-A6-02): la misma lista de distritos exentos, con su población y su desviación respecto a la media («−69,3 %»), sale ahora también en los textos públicos y en el visor:
  `excepciones_de`, `resumen`, `frase_distrito`, `bloque_garantias` y `aplicar_bloque` (la página «Qué garantías hay» lleva un bloque entre marcas, generado de INDEX.json) y la línea de órdenes
  `docs [--comprobar]`. La plantilla de la frase y el cálculo del porcentaje (aritmética entera) están duplicados en `web/visor/v4/mapa/excepciones.js`, y una prueba compara los dos con los datos reales.
  No cambia `bloque`, `aviso_html`, `aviso_indice` ni `seccion_readme`: INDEX.json, las fichas y el README, idénticos.
CAMBIOS: 1.0.0 — fichero nuevo.
ANTERIOR: archivo/legacy/herramientas/excepciones_publicas_v1.0.0_20261220.py
MOTIVO: H-A4CERT-13 de la auditoría del 17-12-2026. 9 distritos de 7 provincias del paquete público (nac07, nac08, nac11, nac29, nac30,
  nac35 y nac36) tienen menos habitantes que el suelo del mapa porque una decisión registrada en el contrato del territorio los exime, y
  los datos abiertos no lo decían: la excepción solo constaba en el contrato y en el visor. Quien descargaba el GeoJSON veía distritos de
  0,31 o 0,54 de la media sin ninguna explicación.
QUÉ HACE: funciones puras (solo `csv`, `html`, `re` y, al leer un contrato, `yaml`; sin red) que usa `generar_datos_abiertos.py`:
  - `declaradas(contrato, t)`: las exenciones del suelo que declara el contrato del territorio (`validation.population_floor_exempt_*` y
    `territory_contract.population_floor_exempt_partitions`), cada una con la fecha y el autor de su decisión. Falla cerrado
    (`EXCEPCION_SIN_DECISION`) si una exención declarada no tiene decisión con fecha AAAA-MM-DD y autor.
  - `bloque(t, declaradas, propiedades, circunscripcion, nombres)`: el bloque `excepciones` de INDEX.json (con la etiqueta pública del territorio, que la sección del README muestra). Los distritos exentos salen del producto M06
    (`population_floor` = 0 en la propiedad del distrito, la misma marca que usa el visor) y se atribuyen a la exención del contrato que
    los explica: un municipio exento está en `municipality_codes` del distrito; una partición exenta es su `hard_partition`. Falla cerrado
    (`DISTRITO_EXENTO_SIN_DECISION`) si un distrito sin suelo no lo explica ninguna exención del contrato. Una exención declarada que ningún
    distrito del mapa usa consta con `distritos: []` (el contrato y el mapa publicado no coinciden: hoy, la partición 35-G01 de nac35).
  - `aviso_html(bloque, n)`, `aviso_indice(bloque)` y `seccion_readme(indice)`: el texto público, en español, con la plantilla de aquí.
  - `firma_declaradas` y `firma_bloque`: (tipo, código, fecha, autor) de cada exención, para saber si INDEX.json sigue al contrato.
NO HACE: no publica nada (el texto sale en el paquete cuando la P40 lo regenera); no cambia ningún distrito, suelo ni criterio del motor; no
  publica el motivo de cada exención (el texto del contrato lleva topónimos no españoles y referencias internas: queda en el contrato);
  no mira las exenciones de techo (el contrato no tiene ninguna); no nombra los municipios de una partición (la tabla de topónimos
  españoles no los cubre todos).
USO: se importa desde `generar_datos_abiertos.py`. Línea de órdenes (1.1.0): `python motor/herramientas/excepciones_publicas.py docs` reescribe el bloque de excepciones de
  `documentacion/documentacion_publica/docs/garantias.md` desde `datos/abiertos/INDEX.json`; con `--comprobar` solo lo verifica (sale con 1 si el bloque no sigue a INDEX.json). Hay que
  ejecutarla cada vez que se regenera el paquete de datos abiertos; la prueba `test_excepciones_texto_publico` falla si se olvida.
"""
from __future__ import annotations

import argparse
import csv
import html
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from numeracion_publica import numero_publico  # noqa: E402

MARCA = 'data-excepcion="suelo"'  # la lleva todo aviso público de excepción (ficha e índice de provincia): los tests la buscan
RE_FECHA = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")
COSA = {"municipio": "el municipio", "particion": "la partición"}
MENOS = "\u2212"  # signo menos tipográfico, el mismo que usa tabla.js («−6,3 %»)
GARANTIAS = "documentacion/documentacion_publica/docs/garantias.md"
INICIO = "<!-- excepciones:inicio · generado por motor/herramientas/excepciones_publicas.py desde datos/abiertos/INDEX.json; no se edita a mano -->"
FIN = "<!-- excepciones:fin -->"
RE_INICIO = re.compile(r"<!-- excepciones:inicio\b[^>]*-->")  # la marca de inicio puede ir sin la explicación: la primera vez se pone «<!-- excepciones:inicio -->»


class ErrorExcepciones(ValueError):
    """El mensaje empieza por un código estable: CONTRATO_AUSENTE, CONTRATO_ILEGIBLE, EXCEPCION_SIN_DECISION, DISTRITO_EXENTO_SIN_DECISION."""


def ruta_contrato(t: str) -> str:
    """Ruta del contrato del territorio relativa a la raíz del repositorio (la que se publica en INDEX.json)."""
    return f"motor/territorios/{t}/config/{t}_2025.yaml"


def cargar_contrato(contratos: Path, t: str) -> dict:
    """Lee `<contratos>/<t>/config/<t>_2025.yaml`; falla cerrado si no está o no es un contrato."""
    ruta = Path(contratos) / t / "config" / f"{t}_2025.yaml"
    if not ruta.is_file():
        raise ErrorExcepciones(f"CONTRATO_AUSENTE {t}: no existe {ruta_contrato(t)}")
    import yaml  # solo al leer un contrato: el resto del módulo no lo necesita
    cfg = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    if not isinstance(cfg, dict):
        raise ErrorExcepciones(f"CONTRATO_ILEGIBLE {t}: {ruta_contrato(t)} no es un contrato")
    return cfg


def declaradas(cfg: dict | None, t: str = "") -> list[dict]:
    """Exenciones del suelo del contrato, con la fecha y el autor de su decisión (municipios primero, particiones después; por código)."""
    val = (cfg or {}).get("validation") or {}
    tc = (cfg or {}).get("territory_contract") or {}
    municipios = {str(c) for c in val.get("population_floor_exempt_municipalities") or []}
    particiones = ({str(c) for c in val.get("population_floor_exempt_partitions") or []}
                   | {str(c) for c in tc.get("population_floor_exempt_partitions") or []})
    decisiones = {"municipio": val.get("population_floor_exempt_decisions") or {},
                  "particion": val.get("population_floor_exempt_partition_decisions") or {}}
    salida = []
    for tipo, codigos in (("municipio", municipios), ("particion", particiones)):
        por_codigo = {str(k): v for k, v in decisiones[tipo].items()} if isinstance(decisiones[tipo], dict) else {}
        for codigo in sorted(codigos):
            dec = por_codigo.get(codigo)
            fecha = str((dec or {}).get("decided_at") or "") if isinstance(dec, dict) else ""
            autor = str((dec or {}).get("decided_by") or "").strip() if isinstance(dec, dict) else ""
            if not RE_FECHA.match(fecha) or not autor:
                raise ErrorExcepciones(f"EXCEPCION_SIN_DECISION {t}: la exención del suelo ({tipo} {codigo}) no tiene en el contrato "
                                       f"una decisión con fecha AAAA-MM-DD y autor")
            salida.append({"tipo": tipo, "codigo": codigo, "decidida_el": fecha, "decidida_por": autor})
    return salida


def declaradas_de(contratos: Path, t: str) -> list[dict]:
    """`declaradas` del contrato de `t` bajo `contratos` (carpeta `territorios/` del motor)."""
    return declaradas(cargar_contrato(contratos, t), t)


def nombres_municipios(distritos: Path) -> dict[str, str]:
    """Código INE → nombre: la tabla INE y, encima, los topónimos españoles de `toponimos_es.csv` (como el visor)."""
    nombres: dict[str, str] = {}
    for fichero, columna in (("municipios_ine_2025.csv", "nombre_ine"), ("toponimos_es.csv", "nombre_es")):
        ruta = Path(distritos) / fichero
        if ruta.is_file():
            with ruta.open(encoding="utf-8", newline="") as fh:
                for fila in csv.DictReader(fh):
                    nombres[fila["codigo_ine"]] = fila[columna]
    return nombres


def distritos_exentos(propiedades: list[dict]) -> list[dict]:
    """Distritos del producto M06 sin suelo (`population_floor` = 0), con lo que hace falta para atribuirlos y para el aviso."""
    salida = []
    for p in propiedades:
        suelo = p.get("population_floor")
        if suelo is None or float(suelo) != 0.0:
            continue
        ratio = p.get("population_target_ratio")
        salida.append({"interno": int(p["district_id"]), "poblacion": int(p["district_pop"]),
                       "ratio_media": None if ratio is None else round(float(ratio), 4),
                       "codigos": [c.split(":")[0].strip() for c in str(p.get("municipality_codes") or "").split("|") if c.strip()],
                       "particion": str(p.get("hard_partition") or "")})
    return sorted(salida, key=lambda e: e["interno"])


def bloque(t: str, decl: list[dict], propiedades: list[dict], circunscripcion: str, nombres: dict[str, str] | None = None) -> dict | None:
    """Bloque `excepciones` de INDEX.json (None si el territorio no declara exenciones y ningún distrito está exento).
    `circunscripcion` es la etiqueta pública del territorio (la que ya lleva INDEX.json): la sección del README la lee de aquí."""
    exentos = distritos_exentos(propiedades)
    if not decl:
        if exentos:
            raise ErrorExcepciones(f"DISTRITO_EXENTO_SIN_DECISION {t}: {len(exentos)} distrito(s) del mapa sin suelo de población "
                                   f"(internos {[e['interno'] for e in exentos]}) y el contrato no declara ninguna exención")
        return None
    nombres = nombres or {}
    cubiertos: set[int] = set()
    exenciones = []
    for d in decl:
        propios = [e for e in exentos if (d["codigo"] in e["codigos"] if d["tipo"] == "municipio" else d["codigo"] == e["particion"])]
        cubiertos |= {e["interno"] for e in propios}
        ent: dict = {"tipo": d["tipo"], "codigo": d["codigo"]}
        if d["tipo"] == "municipio" and nombres.get(d["codigo"]):
            ent["nombre"] = nombres[d["codigo"]]
        ent["decidida_el"] = d["decidida_el"]
        ent["decidida_por"] = d["decidida_por"]
        ent["distritos"] = [{"distrito": numero_publico(e["interno"]), "poblacion": e["poblacion"],
                             **({} if e["ratio_media"] is None else {"ratio_media": e["ratio_media"]})} for e in propios]
        exenciones.append(ent)
    sueltos = [e["interno"] for e in exentos if e["interno"] not in cubiertos]
    if sueltos:
        raise ErrorExcepciones(f"DISTRITO_EXENTO_SIN_DECISION {t}: el distrito interno {sueltos} no tiene suelo de población y ninguna "
                               f"exención del contrato lo explica")
    suelos = [float(p["population_floor"]) for p in propiedades if p.get("population_floor") is not None]
    return {"circunscripcion": circunscripcion, "suelo_poblacion": max(suelos, default=0.0) or None, "contrato": ruta_contrato(t),
            "exenciones": exenciones}


def firma_declaradas(decl: list[dict]) -> list[tuple]:
    return [(d["tipo"], d["codigo"], d["decidida_el"], d["decidida_por"]) for d in decl]


def firma_bloque(blq: dict | None) -> list[tuple]:
    return firma_declaradas((blq or {}).get("exenciones") or [])


def _miles(x) -> str:
    """Número en español: 90076 → «90.076»; 98555.052 → «98.555,052»."""
    texto = f"{float(x):,.3f}".rstrip("0").rstrip(".")
    return texto.replace(",", "\0").replace(".", ",").replace("\0", ".")


def _fecha(iso: str) -> str:
    m = RE_FECHA.match(iso)
    return f"{int(m.group(3))} de {MESES[int(m.group(2)) - 1]} de {m.group(1)}" if m else iso


def _cosa(ex: dict) -> str:
    return f"{COSA[ex['tipo']]} {ex['codigo']}" + (f" ({ex['nombre']})" if ex["tipo"] == "municipio" and ex.get("nombre") else "")


def _quien(ex: dict) -> str:
    return "decisión del propietario del proyecto" if ex["decidida_por"] == "propietario" else f"decisión ({ex['decidida_por']})"


def aviso_html(blq: dict | None, distrito: int) -> str:
    """Aviso de la ficha `distrito-<n>.html` (vacío si el distrito no está exento)."""
    propias = [(ex, d) for ex in (blq or {}).get("exenciones") or [] for d in ex["distritos"] if d["distrito"] == distrito]
    if not propias:
        return ""
    d = propias[0][1]
    suelo = blq.get("suelo_poblacion")
    ratio = d.get("ratio_media")
    de_la_media = "" if ratio is None else f", el {ratio:.2f}".replace(".", ",") + " de la media de los distritos del mapa"
    frases = [f"Este distrito tiene {_miles(d['poblacion'])} habitantes{de_la_media}."]
    if suelo:
        frases.append(f"El suelo de población de este mapa es de {_miles(suelo)} habitantes por distrito"
                      + (" y este distrito queda por debajo." if d["poblacion"] < suelo else "."))
    for ex, _ in propias:
        frases.append(f"Queda exento del suelo por {_quien(ex)} ({_fecha(ex['decidida_el'])}) sobre {_cosa(ex)}, "
                      f"registrada en el contrato del territorio ({blq['contrato']}).")
    texto = html.escape(" ".join(frases))
    return (f'<p class="excepcion" {MARCA} role="note"><strong>Excepción al suelo de población.</strong> {texto} '
            f'Más detalle en el bloque <code>excepciones</code> de <a href="../INDEX.json">INDEX.json</a>.</p>\n')


def aviso_indice(blq: dict | None) -> str:
    """Línea del índice de la provincia con sus distritos exentos (vacía si no tiene)."""
    numeros = sorted({d["distrito"] for ex in (blq or {}).get("exenciones") or [] for d in ex["distritos"]})
    if not numeros:
        return ""
    enlaces = ", ".join(f'<a href="distrito-{n}.html">{n}</a>' for n in numeros)
    return (f'<p class="excepcion" {MARCA} role="note">Distritos exentos del suelo de población: {enlaces}. Cada ficha explica la '
            f'excepción; el detalle está en el bloque <code>excepciones</code> de <a href="../INDEX.json">INDEX.json</a>.</p>\n')


def seccion_readme(idx: dict) -> str:
    """Sección «Excepciones al suelo de población» del README del paquete, desde INDEX.json."""
    filas = []
    for t, e in (idx.get("territorios") or {}).items():
        blq = e.get("excepciones") or {}
        for ex in blq.get("exenciones") or []:
            distritos = ", ".join(str(d["distrito"]) for d in ex["distritos"]) or "ninguno en este mapa"
            celdas = [f"`{t}`", blq["circunscripcion"], _cosa(ex), _fecha(ex["decidida_el"]), ex["decidida_por"], distritos]
            filas.append("| " + " | ".join(str(c).replace("|", "/") for c in celdas) + " |")
    intro = ("Cada mapa tiene un suelo de población por distrito (`suelo_poblacion`, dentro del bloque `excepciones` de cada territorio de "
             "`INDEX.json`). Un distrito puede quedar por debajo cuando el contrato de su territorio lo exime expresamente del suelo: "
             "cada decisión consta en ese contrato (`motor/territorios/<territorio>/config/<territorio>_2025.yaml`), en el bloque "
             "`excepciones` de `INDEX.json`, en un aviso de la ficha `distrito-<n>.html` de cada distrito exento y en la tabla siguiente.")
    if not filas:
        return f"## Excepciones al suelo de población\n\n{intro}\n\nNingún territorio de este paquete declara exenciones del suelo.\n\n"
    return (f"## Excepciones al suelo de población\n\n{intro} «Distritos» son los números públicos (1..K) de los distritos exentos; "
            f"«ninguno en este mapa» quiere decir que el contrato declara la exención pero ningún distrito del mapa publicado la usa.\n\n"
            f"| Territorio | Provincia | Exención | Decidida el | Por | Distritos |\n|---|---|---|---|---|---|\n" + "\n".join(filas) + "\n\n")


# ---- 1.1.0 (M-A6-02): la lista pública de distritos exentos (visor y «Qué garantías hay») --------------------------------------------------
# La plantilla de `frase_distrito` y el cálculo de `_desviacion` están duplicados en web/visor/v4/mapa/excepciones.js; test_excepciones_texto_publico
# compara las dos implementaciones con los datos reales y con casos sintéticos, así que un cambio de redacción se hace en las dos o falla.

def _desviacion(ratio) -> str:
    """«−69,3 %» para un `ratio_media` de 0,3073: porcentaje respecto a la media con un decimal, redondeado por exceso en el 5 y en aritmética entera
    (el ratio de INDEX.json tiene 4 decimales), que es lo que hace el visor. Sin ratio, cadena vacía; 0,0 % lleva sin signo."""
    if ratio is None:
        return ""
    dif = round(float(ratio) * 10000) - 10000
    decimas = (abs(dif) + 5) // 10
    signo = MENOS if dif < 0 and decimas else ("+" if dif > 0 and decimas else "")
    return f"{signo}{decimas // 10},{decimas % 10} %"


def _quien_corto(por: str) -> str:
    return "el propietario del proyecto" if por == "propietario" else str(por)


def excepciones_de(idx: dict) -> list[dict]:
    """Distritos exentos de INDEX.json, uno por (territorio, distrito) y en ese orden: {territorio, circunscripcion, distrito, poblacion, ratio_media, exenciones}.
    Si dos exenciones cubren el mismo distrito van las dos, ordenadas por fecha de decisión. Una exención sin distritos en el mapa no sale (consta en el README)."""
    por_distrito: dict[tuple[str, int], dict] = {}
    for t, e in (idx.get("territorios") or {}).items():
        blq = e.get("excepciones") or {}
        for ex in blq.get("exenciones") or []:
            for d in ex.get("distritos") or []:
                ent = por_distrito.setdefault((t, int(d["distrito"])), {
                    "territorio": t, "circunscripcion": blq.get("circunscripcion") or t, "distrito": int(d["distrito"]),
                    "poblacion": d["poblacion"], "ratio_media": d.get("ratio_media"), "exenciones": []})
                ent["exenciones"].append(ex)
    salida = sorted(por_distrito.values(), key=lambda x: (x["territorio"], x["distrito"]))
    for ent in salida:
        ent["exenciones"].sort(key=lambda ex: (ex["decidida_el"], ex["tipo"], ex["codigo"]))
    return salida


def resumen(idx: dict) -> tuple[int, int, int]:
    """(distritos exentos, distritos de todos los mapas, mapas) de INDEX.json."""
    ts = idx.get("territorios") or {}
    return len(excepciones_de(idx)), sum(int(e.get("n_distritos") or len(e.get("distritos") or [])) for e in ts.values()), len(ts)


def frase_distrito(ent: dict) -> str:
    """La frase pública de un distrito exento: «Murcia, distrito 7 (Águilas): 36.684 habitantes, −69,3 % respecto a la media de sus distritos. Excepción decidida por el
    propietario del proyecto el 2 de noviembre de 2026.» (con `ent` de `excepciones_de`)."""
    exs = ent["exenciones"]
    lugar = f" ({exs[0]['nombre']})" if exs[0]["tipo"] == "municipio" and exs[0].get("nombre") else ""
    cifras = [f"{_miles(ent['poblacion'])} habitantes"]
    desv = _desviacion(ent.get("ratio_media"))
    if desv:
        cifras.append(f"{desv} respecto a la media de sus distritos")
    decisiones = " y por ".join(f"{_quien_corto(ex['decidida_por'])} el {_fecha(ex['decidida_el'])}" for ex in exs)
    return (f"{ent['circunscripcion']}, distrito {ent['distrito']}{lugar}: {', '.join(cifras)}. "
            f"{'Excepción decidida' if len(exs) == 1 else 'Excepciones decididas'} por {decisiones}.")


def bloque_garantias(idx: dict) -> str:
    """Bloque entre marcas de «Qué garantías hay», en lenguaje llano y sin cifras escritas a mano: todo sale de INDEX.json."""
    lista = excepciones_de(idx)
    n, total, mapas = resumen(idx)
    if not lista:
        cuerpo = f"Ninguno de los {total} distritos de los {mapas} mapas está exento del suelo de población."
    else:
        cuerpo = (f"En {n} de los {total} distritos de los {mapas} mapas, una decisión registrada en el contrato de su territorio (con su fecha y su autor) los exime del suelo de "
                  f"población, el mínimo de habitantes que se exige a cada distrito. Son estos, con su población y cuánto se apartan de la media de los distritos de su mapa:\n\n"
                  + "\n".join(f"- {frase_distrito(e)}" for e in lista))
    return f"{INICIO}\n\n**Excepciones decididas.** {cuerpo}\n\n{FIN}\n"  # líneas en blanco alrededor de las marcas: así el Markdown no las pega al párrafo ni a la lista


def aplicar_bloque(texto: str, bloque: str) -> str:
    """Sustituye en `texto` lo que hay entre las marcas (marcas incluidas) por `bloque`. Falla si faltan, si están repetidas o si van al revés."""
    inicios = list(RE_INICIO.finditer(texto))
    if len(inicios) != 1 or texto.count(FIN) != 1 or inicios[0].start() > texto.index(FIN):
        raise ErrorExcepciones("MARCAS_AUSENTES: el texto debe llevar exactamente una vez la marca de inicio y, después, la de fin del bloque de excepciones")
    a = inicios[0].start()
    b = texto.index(FIN) + len(FIN)
    cola = texto[b:]
    return texto[:a] + bloque.rstrip("\n") + (cola if cola.startswith("\n") else "\n" + cola)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Bloque de excepciones de «Qué garantías hay», generado desde datos/abiertos/INDEX.json")
    ap.add_argument("orden", choices=["docs"])
    ap.add_argument("--comprobar", action="store_true", help="no escribe: sale con 1 si el bloque no sigue a INDEX.json")
    ap.add_argument("--raiz", type=Path, default=Path(__file__).resolve().parents[2])
    a = ap.parse_args(argv)
    import json
    idx = json.loads((a.raiz / "datos" / "abiertos" / "INDEX.json").read_text(encoding="utf-8"))
    ruta = a.raiz / GARANTIAS
    actual = ruta.read_text(encoding="utf-8")
    nuevo = aplicar_bloque(actual, bloque_garantias(idx))
    if nuevo == actual:
        print(f"OK: {GARANTIAS} sigue a datos/abiertos/INDEX.json ({resumen(idx)[0]} distritos exentos)")
        return 0
    if a.comprobar:
        print(f"::error file={GARANTIAS}::el bloque de excepciones no sigue a datos/abiertos/INDEX.json: python motor/herramientas/excepciones_publicas.py docs", file=sys.stderr)
        return 1
    ruta.write_text(nuevo, encoding="utf-8")
    print(f"escrito: {GARANTIAS} ({resumen(idx)[0]} distritos exentos)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
