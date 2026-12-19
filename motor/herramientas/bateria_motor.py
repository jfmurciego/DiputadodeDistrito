#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Batería del motor (T-132): entradas reproducibles desde fuente, M04-M06 en local y matriz territorio × regla.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.6.3
CAMBIOS: 1.6.3 (M-A3-09, auditoría del 18-12): la huella real deja de ser una tupla suelta de tres territorios SIN cambiar lo que P80 exige: HUELLA_REAL
  sigue siendo (nac42, nac01, aut19), las tres que ejecuta el workflow vigente. HUELLA_REAL_FICHAS lista nueve (ocho con huella medida; K de 1 a 25;
  Cádiz y Murcia con exención de suelo del contrato) con motivo, huellas de referencia de M04, M05 y M06 medidas con esta herramienta (pila del lock),
  coste medido y comando de reproducción; HUELLA_REAL_PROPUESTA son las fichas que caben en PRESUPUESTO_HUELLA_REAL (cinco: Soria, Álava, Burgos, Cádiz
  y Melilla; el resto consta con su `corte`) y es una PROPUESTA: el presupuesto de CI y el corte los decide el propietario, y los costes son cotas
  superiores medidas en una máquina con carga. PILAS declara la pila siguiente (pandas 3: M04 igual en las ocho; M05 y M06 iguales donde M05 corre
  y M05 falla cerrado en cuatro). `validar_huella_real` (sin motor ni red) hace fallar la lista sin huella, con huella repetida, sin exento, sin K
  variado o fuera de presupuesto. Subcomandos nuevos: `huella-referencia <t>` (compara las huellas de contenido que dejó `motor <t>` con las de su
  ficha) y `lista --con-huella` (marca los territorios de HUELLA_REAL para la matriz de P80: hoy los mismos tres). `aceptacion` rechaza además dos
  territorios con la misma huella_1. Para adoptar la propuesta: decisión del propietario, `HUELLA_REAL = HUELLA_REAL_PROPUESTA`, el workflow que lea
  la matriz (propuesta_p80_repetibilidad.diff) y ACEPTACION_MOTOR2.md y DESLINDE_1_0.md. `motor`, `entradas` y el resto, idénticos; no toca M04/M05
  ni sus huellas de código.
MOTIVO 1.6.3: H-A3-09 de la auditoría del motor: la repetibilidad de P80 se probaba solo en tres territorios pequeños y sin otra pila.
CAMBIOS 1.6.2 (M-A3-13, auditoría del 18-12): `entradas --desde-fuente` pide solo las copias nacionales de las ediciones que declara el
  contrato de cada territorio (antes, siempre seccionado_2023/2024/2025: sin R2, un contrato de 2025 abortaba en seccionado_2023 con
  FuenteNacionalError) y los subprocesos de `entradas_uno` (adquisición y M01-M03) llevan motor/ en PYTHONPATH (lanzados con cwd=raíz,
  `-m herramientas.ejecutar_fuentes_workflow` daba ModuleNotFoundError). `_run`, `motor_uno` y M04-M06 no cambian.
MOTIVO 1.6.2: H-A3-09 de la auditoría del motor: la herramienta de diagnóstico local no llegaba a M03 con un contrato de 2025 sin R2.
CAMBIOS 1.6.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
NOMBRE DE VERSIÓN: Batería del motor
FECHA: 2026-12-18
ESTADO: candidato
CAMBIOS 1.6.0 (T-609, D-236): antes de bajar el paquete P10 registrado, `entradas` pregunta al comprobador de T-600
  (`campana_estado.causa_paquete_territorial`, el mismo preflight que P10/P00) si es de la referencia temporal del territorio.
  Si es de otra (PAQUETE_FUENTES_OTRA_REFERENCIA: p. ej. paquete 2023 con la referencia 2025), no lo baja ni lo valida: prepara
  las fuentes de la referencia desde las copias nacionales verificadas (solo las ediciones que declara el territorio; 2025 sale
  de motor/inputs/partes) y sigue con M01-M03. Cualquier otra causa del comprobador para antes de gastar cómputo con
  BATERIA_PAQUETE_P10_SIN_REFERENCIA; sin copias nacionales de la referencia, BATERIA_FUENTES_REFERENCIA_NO_DISPONIBLES.
  Si el propio contrato (meta.source_population_year/section_year, y con él su package_sha256) no es de la referencia de
  fuentes_oficiales.yaml, para antes de bajar nada con BATERIA_CONTRATO_OTRA_REFERENCIA: M01 leería las rutas y POP_ del
  contrato viejo (nac42 2023 frente a 2025, run 46622745179); hay que preparar la referencia con la P00 y archivar con P71.
  `nacionales` acepta las ediciones a obtener (por defecto, todas).
CAMBIOS 1.5.1 (T-443, 3.ª revisión de #988): `archivar-p10` sin edición del contrato ni ruta nueva falla con BATERIA_PAQUETE_P10_SIN_EDICION (antes caía
  sin guarda a `arc-e/`); el paquete y el manifiesto de la edición suben con put condicional «solo si no existe» (If-None-Match: un 412 = otro lo
  escribió antes → BATERIA_PAQUETE_P10_CONCURRENTE, salvo que haya quedado el mismo paquete). Un contrato que cambia dentro del mismo año exige
  subir `territory.edition` (fuentes_oficiales.yaml): la edición es la carpeta inmutable.
CAMBIOS 1.5.0 (T-443, D-188/D-190/D-198): `archivar-p10` escribe en el árbol nuevo, inmutable por edición del contrato:
  `fuentes/por-territorio/<ámbito>/<territorio>/<edición>/paquete.zip` (si ya existe con otro sha256 en esa edición, BATERIA_PAQUETE_P10_EDICION_CAMBIADA:
  hay que abrir edición nueva; nunca se pisa)
  (`interno/competicion/<provincia>/` para la variante de 350) y el `manifiesto.json` de la carpeta (package_sha256 como huella, run de origen,
  sha256 y bytes del zip). ARCHIVO_PAQUETES_P10.json anota la clave nueva y la vieja en `clave_anterior`. La lectura prueba la nueva primero y cae a la
  vieja (por package_sha256, exacta) también si la nueva guarda el paquete de OTRO contrato (la ruta nueva se sustituye al cambiar el contrato);
  zip inseguro o paquete que la 00 rechaza siguen fallando cerrado.
CAMBIOS 1.4.4 (T-443, D-188/D-190): `paquete_p10_desde_r2` lee con doble ruta durante la transición del árbol de R2: primero
  `fuentes/por-territorio/<ámbito>/<territorio>/paquete.zip` (motor/herramientas/rutas_r2.py) y, si no está, `arc-e/paquetes-p10/<package_sha256>.zip`.
  La validación (sha256 del bundle = package_sha256 del contrato) no cambia. `archivar-p10` sigue escribiendo la ruta vieja (cambia en la PR de escritores).
CAMBIOS 1.4.3 (T-384): el error BATERIA_FALTA_PAQUETE_P10 remite a «P70 Archivo · P71 archivar · paquete de fuentes de un territorio»
  (el workflow bateria-motor y su entrada archivar_p10 ya no existen: P80, D-132). Solo cambia el texto (también BATERIA_PAQUETE_P10_CORRUPTO); sin run id ni parámetros técnicos (D-130).
CAMBIOS 1.4.2 (T-297): el recuento de candidatos cuenta el candidato exacto de Deslinde 1.1 (generador «exacto», solo con D8 y
  cuando aporta plan): esperados = 1 + N (+1 exhaustivo) (+1 exacto) (+1 vigente que compite); el exacto no es una cadena.
CAMBIOS 1.4.1 (T-304): `entradas_uno` decide REUSE ANTES de ejecutar_fuentes_workflow (resolve_source_action sin fuente oficial disponible: o REUSE o
  BLOCK, nunca ACQUIRE): un paquete que la política no reutilizaría falla sin llegar a ejecutar nada ni a la red. La comprobación posterior
  del log se conserva.
CAMBIOS 1.4.0 (T-303): la batería parte de la FUENTE, no de un M03 archivado (Deslinde 1.1 cambia M02/M03 y lo habría invalidado).
  `archivar-p10` sube a R2 (ARC-E) el paquete P10 de la fuente del territorio, `arc-e/paquetes-p10/<package_sha256>.zip` (el sha256
  del bundle es el package_sha256 del contrato; se comprueba al archivar y al leer). `entradas` lo baja, lo valida como la 00
  (`validate_prepared_package`), lo restaura como checkpoint de fuentes (la política de fuentes debe decidir REUSE: nunca adquiere) y
  EJECUTA M01, M02 y M03 con el código vigente y el contrato: cambiar M02/M03 cambia lo calculado, no hay grafo viejo en uso.
  Se retiran `archivar` y las entradas mínimas (arc-e/entradas-minimas, M01+M03) de T-298. Sin paquete: BATERIA_FALTA_PAQUETE_P10;
  paquete de otro contrato o alterado: BATERIA_PAQUETE_P10_CORRUPTO. `--desde-fuente` (diagnóstico local, sin red salvo
  --permitir-red-ine) reconstruye desde las fuentes nacionales verificadas (motor/orchestracion/fuentes_r2.json).
CAMBIOS 1.3.0 (T-298): ver archivo/legacy/herramientas/bateria_motor_v1.3.0_20261114.py (R2 por identidad, sin INE por defecto).
CAMBIOS 1.2.5 (T-258): un único vigente. `composicion_publicada` delega en ddd_motor2.vigente.vigente_publicado, el
  mismo que usa la competición (generadores 1.2.2); si el run publicado no tiene composición versionada ya no cae en
  motor/datos/composicion/<t>.csv de otro run (Canarias). `indicadores`: si el bloque «vigente» del COMPETICION.json no es
  del fichero publicado (sha256) → NO_EVALUABLE «vigente distinto del publicado»; si es VIGENTE_OTRO_SECCIONADO →
  SIN_VIGENTE con su motivo. `aceptacion` (T-224): SIN_VIGENTE (sin vigente comparable) consta en
  «vigente_no_comparable» y no bloquea; NO_EVALUABLE y sin INDICADORES.json siguen bloqueando. El canónico de la
  comparación es el del COMPETICION.json (el del run en el P30). La clave y el resto de comprobaciones no cambian.
CAMBIOS 1.2.4 (T-233): si `entradas_uno` falla (adquisición o M01-M03), copia a la salida del paso las últimas 60 líneas
  de log.txt y una línea `::error` con el estado, el rc y el motivo (última línea de error del log). Antes la traza solo
  estaba en el artefacto (403 desde la nube). La adquisición, los reintentos y la salida de éxito no cambian.
CAMBIOS 1.2.3 (T-229): `indicadores` lee bien el vigente en los cuatro territorios que la fase 2 de r5 (run 42927322822)
  dejó «sin comparación». (a) Canarias y Cataluña: el vigente publicado reparte unidades M04 de municipios divisibles; si al
  montarlo sobre el canónico salen unidades repartidas, se usa la composición que escribió el generador `vigente` en la
  competición (piezas finas, una unidad por distrito; la publicada, no la reparada), solo si reproduce sección a sección el
  fichero publicado; si no, sigue «sin comparación» con el motivo. (b) Extremadura y Asturias (unidades internas): un
  candidato sin GeoJSON propio (el vigente) se evaluaba sin atributos y faltaba unidad_r012; usa los del canónico, como el
  generador. El criterio no cambia.
CAMBIOS 1.2.2 (T-228): la comprobación 2 (y el desvío máximo de los indicadores) mide como el contrato y la competición
  (D-68, D-79, T-211): contra el objetivo REGIONAL (`Natural.fuera_regional`, el primer término de la clave D8 de la
  competición), no contra el objetivo de cada circunscripción. Las cifras por circunscripción siguen en el JSON
  (`fuera_tolerancia_circunscripcion`, `desvio_max_circunscripcion`), solo informan. Antes, r5 fase 2 (run 42927322822):
  Castilla-La Mancha salía PEOR (6 > 5 por circunscripción) con el ganador en 5 del contrato, igual que el vigente (5 y 5).
CAMBIOS 1.2.1 (T-222): el recuento de candidatos cuenta el vigente que compite (T-217): esperados = 1 + N (+1 exhaustivo)
  (+1 si el COMPETICION.json dice que el vigente compite y lo trae como candidato). El vigente no cuenta como cadena ni como
  cadena evaluable. Si no compite (no cumple el núcleo, no representable, fallo, o sin bloque «vigente»), consta en «vigente_excluido» con su motivo
  y no cuenta; si «compite» y la lista de candidatos no cuadran entre sí, el territorio queda en candidatos_incompletos (NO).
  Antes la fase 1 de r4 (run 42913861593: Madrid y Navarra, 12/12 VALIDO) salió NO por esperar 11.
CAMBIOS 1.2.0 (T-212): criterio «nunca peor que el mapa vigente publicado»: `indicadores` (por territorio, en el job: fuera de
  tolerancia, desvío máximo, partidos judiciales y comarcas partidos, frontera cortada y Polsby-Popper del vigente
  (datos/composicion), el canónico y el ganador, a INDICADORES.json/md y al resumen del paso) y `aceptacion` compara el ganador
  también con el vigente, con DOS comprobaciones por separado (Planificador): 1) la clave de elección del ganador nunca peor que la
  del canónico; 2) el recuento BRUTO de distritos fuera de tolerancia nunca peor que el del vigente. El desvío máximo mayor que el
  del vigente sale como aviso aparte y no bloquea. Sin composición vigente o no comparable, el territorio consta explícitamente y no hay aceptación.
CAMBIOS 1.1.1 (T-181): `aceptacion` exige al menos una cadena evaluable por territorio y ningún FALLO_GENERADOR (se leen del
  COMPETICION.json del territorio; sin él, NO), `--cadenas N`: candidatos = 1 + N (+1 exhaustivo), todos evaluados y cada cadena inválida con motivo. Antes un territorio donde fallaban todas las cadenas daba «SÍ» (ganador = canónico).
CAMBIOS 1.1.0 (T-208): subcomandos `lista` (matriz de territorios para Actions), `huella` (huella real: dos ejecuciones de la
  competición del motor 2 con igual huella) y `aceptacion` (une los resultados por territorio y aplica el criterio de
  T-194); `entradas` descarga las copias nacionales solo si hace falta (antes fallaba si faltaban). Nada cambia en `motor`.
CAMBIOS 1.0.1 (T-201): `composicion_publicada` solo cuenta los canonical_m06 de la elección por defecto (2023-07-23).
MOTIVO: responder en minutos y sin lanzar nada si el motor vigente produce distritos válidos en los 71 territorios
  (52 circunscripciones del Congreso + 19 comunidades) y qué cambia entre versiones del motor (decisión del
  propietario: opción B, batería primero).
CAMBIOS 1.2.6 (T-220): ids de territorio nuevos de la tabla maestra (aut01…nac52, D-61); el id viejo se lee vía ddd_core.territorio_ids.
ANTERIOR: archivo/legacy/herramientas/bateria_motor_v1.6.2_20261218.py
ANTERIOR (1.6.2): archivo/legacy/herramientas/bateria_motor_v1.6.1_20261218.py
ANTERIOR (1.6.1): archivo/legacy/herramientas/bateria_motor_v1.5.1_20261201.py
QUÉ HACE: subcomandos
  nacionales  copias nacionales oficiales con sha256 en motor/inputs/_nacional/: seccionado INE 2023/2024/2025 (shapefile
              nacional; el 2025 sale de motor/inputs/partes) y la tabla INE 65034 (de motor/inputs/partes, convertida a «;» como
              la descarga en vivo y reducida a Sexo=Total y Edad=Todas las edades, que es lo único que usa el filtro).
  entradas    por territorio, T-303: paquete P10 de la fuente (R2, ARC-E, package_sha256 del contrato, verificado) → restauración de fuentes
              como la 00 (REUSE) → M01, M02 y M03 con el código vigente y el contrato (+ preparar_unidades_internas); guarda en
              <out>/entradas/<t>/ M01 + grafo con su sha256 (ENTRADAS.json) y compara la huella de población y seccionado con la del
              contrato. Nunca va al INE. Sin paquete BATERIA_FALTA_PAQUETE_P10; paquete alterado o de otro contrato
              BATERIA_PAQUETE_P10_CORRUPTO. Solo con --desde-fuente (diagnóstico local): adquisición desde las copias nacionales.
  archivar-p10 <t> --paquete <carpeta> --run <id>  sube a R2 el paquete P10 (artefacto ddd-source-package-* descomprimido) tras comprobar
              que es el del contrato; deja ARCHIVO_PAQUETES_P10.json (clave, sha256, bytes, run de origen, fecha).
  motor       por territorio: restaura las entradas, ejecuta M04, M05 canónico (o el motor base M05 de una versión
              legacy con --m05) y M06, y la validación de producción motor/herramientas/validar_ejecucion.py (la misma
              regla, sin reglas paralelas); compara la partición con motor/datos/composicion/<t>.csv.
  matriz      junta los resultados en <out>/MATRIZ.csv y <out>/MATRIZ.md (territorio × regla, tiempos, semilla,
              igualdad con lo publicado y entre versiones del motor).
  lista       JSON {"include":[{"t":...}]} con los territorios pedidos (o los 71) para la matriz de Actions.
  huella      huella real (criterio a de T-194): repite la competición del motor 2 en <out>/_huella2 y compara la
              huella_resultado con la de <out>/competicion/<t>/RESUMEN.json; escribe HUELLA_REAL.json junto a ella.
  huella-referencia <t> [--pila lock|siguiente]  (M-A3-09) compara las huellas de contenido de M04, M05 y M06 que dejó `motor <t>`
              con las de su ficha en HUELLA_REAL_FICHAS (con --pila siguiente, M04 y, si existen, M05 y M06); sale 1 si difieren.
  indicadores indicadores de naturalidad del vigente, el canónico y el ganador de un territorio (ver CAMBIOS 1.2.0).
  aceptacion  une <out>/**/competicion/<t>/RESUMEN.json y aplica el criterio de aceptación del motor 2 (docs/ARQUITECTURA/
              ACEPTACION_MOTOR2.md): todos válidos, ninguno peor que el canónico ni que el vigente y huella real igual en todos los territorios
              de HUELLA_REAL (tres; desde M-A3-09 dos territorios no pueden dar la misma huella); escribe ACEPTACION.json/md y RESUMEN.{json,md}; sale 1 si no se cumple.
USO: python motor/herramientas/bateria_motor.py nacionales
     python motor/herramientas/bateria_motor.py entradas --todos
     python motor/herramientas/bateria_motor.py motor --todos [--m05 7.4.2]
     python motor/herramientas/bateria_motor.py matriz
No escribe en el contrato ni en el motor: la declaración temporal de fuentes va a motor/territorios/<t>/config/ (las rutas
se resuelven respecto al contrato) y se borra al terminar.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "motor") not in sys.path:
    sys.path.insert(0, str(ROOT / "motor"))
import yaml  # noqa: E402
import sys as _sys_t220  # noqa: E402
from pathlib import Path as _Path_t220  # noqa: E402
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)
if str(_Path_t220(__file__).resolve().parents[1]) not in _sys_t220.path:
    _sys_t220.path.insert(0, str(_Path_t220(__file__).resolve().parents[1]))
from ddd_core.territorio_ids import carpeta_de  # noqa: E402  (T-220: id viejo o nuevo)

NACIONAL = ROOT / "motor/inputs" / "_nacional"
OUT = ROOT / "bateria"
URL_SECCIONADO = "https://www.ine.es/prodyser/cartografia/seccionado_{}.zip"
URL_65034 = "https://www.ine.es/jaxiT3/files/t/csv_bdsc/65034.csv"
EDICIONES = (2023, 2024, 2025)
REGLAS = ("K", "atomicidad", "poblacion", "contiguidad", "provincia", "municipal", "otras")
M05_BASE = {
    "7.4.4": ROOT / "motor/ddd_core" / "m05_opt_engine_v741.py",
    "7.4.3": ROOT / "archivo/legacy" / "ddd_core" / "m05_opt_engine_v7.4.3_20261108.py",
    "7.4.2": ROOT / "archivo/legacy" / "ddd_core" / "m05_opt_engine_v7.4.2_20261108.py",
}
FECHA_ZIP = (2025, 1, 1, 0, 0, 0)
# Entrada mínima de M04 (orden del propietario, 10-11): M01 secciones con población y grafo M03; con ellas M04-M06 dan la
# misma partición (comprobado en Congreso Madrid, con unidades internas). Lo demás queda solo como sha256 en ENTRADAS.json.
ENTRADA_MINIMA = ("_m01_secciones_poblacion.geojson.zip", "_m03_grafo.json")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def territorios() -> list[str]:
    out = []
    for d in sorted((ROOT / "motor/territorios").iterdir()):
        t = d.name
        if t == "congreso" or t.startswith("congreso350_"):
            continue
        if (d / "config" / f"{t}_2025.yaml").is_file() and (d / "config" / "fuentes_oficiales.yaml").is_file():
            out.append(t)
    return out


def contrato(t: str) -> Path:
    return ROOT / "motor/territorios" / carpeta_de(raiz_motor(ROOT), t) / "config" / f"{t}_2025.yaml"


# --------------------------------------------------------------------------- nacionales
INDICE_FUENTES = ROOT / "motor/orchestracion" / "fuentes_r2.json"


class FuenteNacionalError(RuntimeError):
    pass


class PaqueteP10Corrupto(RuntimeError):
    """El paquete existe en R2 pero no es de la identidad vigente o un fichero no cuadra con su sha256."""


def _espejo() -> dict:
    return json.loads(INDICE_FUENTES.read_text(encoding="utf-8"))["fuentes"]


def _bajar_r2(clave: str, dest: Path) -> None:
    _r2_cp(f"s3://{os.environ['R2_BUCKET']}/{clave}", str(dest))


def obtener_fuente_nacional(nombre: str, destino: Path) -> Path:
    """Deja ``destino/nombre`` con el sha256 de motor/orchestracion/fuentes_r2.json (ARC-E). Solo para --desde-fuente. Orden: copia local, carpeta
    DDD_ESPEJO_DIR, motor/inputs/partes (2025 y 65034), R2 (arc-e/fuentes/ine/...). Nunca ine.es; sha256 distinto = FuenteNacionalError."""
    ficha = _espejo().get(nombre)
    if ficha is None:
        raise FuenteNacionalError(f"{nombre}: no está en {INDICE_FUENTES.name}")
    esperado = ficha["sha256"]
    dest = destino / nombre
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file() and sha256(dest) == esperado:
        return dest
    dest.unlink(missing_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    local = os.environ.get("DDD_ESPEJO_DIR")
    partes = ROOT / "motor/inputs" / "partes"
    if local and (Path(local) / nombre).is_file():
        shutil.copyfile(Path(local) / nombre, tmp)
    elif nombre in ("seccionado_2025.zip", "65034.csv.zip") and sorted(partes.glob(nombre + ".part*")):
        with open(tmp, "wb") as fh:
            for p in sorted(partes.glob(nombre + ".part*")):
                fh.write(p.read_bytes())
    else:
        try:
            _bajar_r2(ficha["clave"], tmp)
        except Exception as exc:  # noqa: BLE001
            tmp.unlink(missing_ok=True)
            raise FuenteNacionalError(f"{nombre}: sin copia local ni R2 {ficha['clave']} ({exc})") from exc
    if sha256(tmp) != esperado:
        obtenido = sha256(tmp)
        tmp.unlink(missing_ok=True)
        raise FuenteNacionalError(f"{nombre}: sha256 {obtenido} distinto del esperado {esperado}")
    tmp.rename(dest)
    return dest


def nacionales(args, ediciones=EDICIONES) -> int:
    NACIONAL.mkdir(parents=True, exist_ok=True)
    for nombre in ("65034.csv.zip", "seccionado_2025.zip"):
        if (ROOT / "motor/inputs" / nombre).is_file() and not (NACIONAL / nombre).is_file():
            shutil.move(str(ROOT / "motor/inputs" / nombre), NACIONAL / nombre)
    for nombre in ["65034.csv.zip", *(f"seccionado_{ed}.zip" for ed in ediciones)]:
        obtener_fuente_nacional(nombre, NACIONAL)
    totales = NACIONAL / "65034_totales.csv.zip"
    if not totales.is_file():
        buf = io.StringIO()
        with zipfile.ZipFile(NACIONAL / "65034.csv.zip") as zf, zf.open("65034.csv") as raw:
            reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""), delimiter="\t")
            w = csv.writer(buf, delimiter=";", lineterminator="\n")
            cab = next(reader)
            w.writerow(cab)
            i_sexo, i_edad = cab.index("Sexo"), cab.index("Edad")
            for row in reader:
                if row[i_sexo] == "Total" and row[i_edad] == "Todas las edades":
                    w.writerow(row)
        with zipfile.ZipFile(totales, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(zipfile.ZipInfo("65034.csv", FECHA_ZIP), buf.getvalue().encode("utf-8"))
    manifest = {
        "schema": "ddd.bateria-nacionales/1.0",
        "ficheros": {p.name: {"sha256": sha256(p), "bytes": p.stat().st_size} for p in sorted(NACIONAL.glob("*.zip"))},
        "origen": {"indice": str(INDICE_FUENTES.relative_to(raiz_motor(ROOT))), "seccionado": URL_SECCIONADO, "65034": URL_65034},
    }
    (NACIONAL / "NACIONALES.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(manifest["ficheros"], indent=1))
    return 0


# --------------------------------------------------------------------------- entradas
def _declaracion_temporal(t: str, nac: dict, seccionado: str) -> Path:
    base = ROOT / "motor/territorios" / carpeta_de(raiz_motor(ROOT), t) / "config"
    d = yaml.safe_load((base / "fuentes_oficiales.yaml").read_text(encoding="utf-8"))
    terr = d.setdefault("territory", {})
    if not terr.get("section_year") or not terr.get("population_year"):
        # Declaración incompleta (p. ej. esquema 1.1): años y seccionado del contrato; queda anotado.
        meta = (_cfg(t).get("meta") or {})
        terr["population_year"] = int(meta.get("source_population_year") or terr.get("edition"))
        terr["section_year"] = int(meta.get("source_section_year") or terr.get("edition"))
        d["source_bindings"]["secciones_censales"]["materialized_path"] = f"inputs/seccionado_{terr['section_year']}.zip"
        d["_bateria_declaracion_completada_desde_contrato"] = True
    ed_sec = int(terr.get("section_year") or terr.get("edition"))
    ed_pob = int(terr.get("population_year") or terr.get("edition"))
    b = d["source_bindings"]
    tmp = base / "_bateria_fuentes.yaml"
    if seccionado == "ogc":
        tmp.write_text(yaml.safe_dump(d, allow_unicode=True, sort_keys=False), encoding="utf-8")
        return tmp
    pob = "65034_totales.csv.zip"
    sec = f"seccionado_{ed_sec}.zip"
    b["poblacion_por_sexo_y_edad"]["snapshot"] = {
        "path": f"inputs/_nacional/{pob}", "expected_sha256": nac[pob]["sha256"],
        "official_origin_url": URL_65034, "edition": ed_pob, "acquired_at": "2026-02-16"}
    b["secciones_censales"]["snapshot"] = {
        "path": f"inputs/_nacional/{sec}", "expected_sha256": nac[sec]["sha256"],
        "official_origin_url": URL_SECCIONADO.format(ed_sec), "edition": ed_sec, "acquired_at": "2026-11-09"}
    if ed_pob != ed_sec:
        origen = f"seccionado_{ed_pob}.zip"
        b["secciones_censales"]["population_sectioning_snapshot"] = {
            "path": f"inputs/_nacional/{origen}", "expected_sha256": nac[origen]["sha256"],
            "official_origin_url": URL_SECCIONADO.format(ed_pob), "edition": ed_pob, "acquired_at": "2026-11-09"}
    pol = d.setdefault("environment_policy", {})
    for env in ("development", "test", "production"):
        pol[env] = sorted(set(pol.get(env) or []) | {"verified_snapshot"})
    tmp.write_text(yaml.safe_dump(d, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return tmp


def _cfg(t: str) -> dict:
    return yaml.safe_load(contrato(t).read_text(encoding="utf-8"))


def _cache(t: str) -> Path:
    os.environ.setdefault("DDD_RUN_ID", f"bateria-{t}")
    from ddd_core.config import load_params_yaml, module_cfg
    cfg = load_params_yaml(str(contrato(t)))
    return Path(module_cfg(cfg, "modulo_03_construir_grafo", "step3_build_graph")["out_graph_json"]).parent


def _huellas_contrato(cfg: dict) -> dict:
    out = {}
    for item in ((cfg.get("generation_state") or {}).get("source_inputs") or []):
        if isinstance(item, dict) and item.get("path"):
            out[str(item["path"])] = str(item.get("sha256") or "")
    srcs = ((cfg.get("resolved_source_contract") or {}).get("sources") or {})
    for s in srcs.values():
        art = (s or {}).get("artifact") or {}
        if art.get("path"):
            out.setdefault(str(art["path"]), str(art.get("sha256") or ""))
    return out


def _pythonpath_motor() -> str:
    """PYTHONPATH de los subprocesos de `entradas_uno` (M-A3-13): `herramientas` y `ddd_core` viven bajo motor/ (D-295) y los subprocesos
    se lanzan con cwd = raíz del repositorio; sin motor/ en la ruta, `-m herramientas.ejecutar_fuentes_workflow` da ModuleNotFoundError.
    Si motor/ no estaba, va el primero; el PYTHONPATH previo se conserva tal cual."""
    motor = str(raiz_motor(ROOT))
    previo = [p for p in os.environ.get("PYTHONPATH", "").split(os.pathsep) if p]
    return os.pathsep.join(previo if motor in previo else [motor, *previo])


def _run(cmd: list[str], log: Path, env: dict) -> tuple[int, float]:
    t0 = time.time()
    with open(log, "a", encoding="utf-8") as fh:
        fh.write(f"\n$ {' '.join(cmd)}\n")
        fh.flush()
        rc = subprocess.run(cmd, cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT, env=env).returncode
    return rc, round(time.time() - t0, 1)


# Ruta de producción (official_live): el seccionado llega del OGC del INE como en la 00; solo la tabla 65034 se sirve
# desde la copia nacional (su descarga en vivo, de 1,6 GB, no termina en 15 min desde la sesión cloud).
ADQUISICION_OGC = (
    "import runpy,sys;from pathlib import Path;sys.path.insert(0,str(Path.cwd()))\n"
    "import herramientas.adquirir_fuentes_oficiales as a\n"
    "orig=a.live_fetch;local=Path('motor/inputs/_nacional/65034_totales.csv.zip').read_bytes()\n"
    "a.live_fetch=lambda url,*x,**k: local if '65034' in url else orig(url,*x,**k)\n"
    "sys.argv=['ejecutar_fuentes_workflow']+sys.argv[1:]\n"
    "runpy.run_module('herramientas.ejecutar_fuentes_workflow',run_name='__main__')\n"
)


LOG_COLA = 60


def _volcar_log(t: str, log: Path, res: dict) -> None:
    """Fallo: copia a la salida del paso la cola de log.txt y una línea ::error (T-233)."""
    try:
        lineas = log.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        lineas = []
    cola = lineas[-LOG_COLA:]
    errores = [x.strip() for x in cola if x.strip() and ("Error" in x or "Exception" in x or x.startswith("FALLO"))]
    no_vacias = [x.strip() for x in cola if x.strip()]
    motivo = (errores or no_vacias or ["sin log"])[-1].replace("::", ": ")
    print(f"--- {t}: últimas {len(cola)} líneas de {log.name} ---", flush=True)
    for x in cola:
        print(x, flush=True)
    print(f"--- fin de {log.name} ---", flush=True)
    print(f"::error title=entradas {t}::{res.get('estado')} rc={res.get('rc')}: {motivo}", flush=True)


def entradas_uno(t: str, out: Path, nac: dict, seccionado: str = "shapefile", paquete: Path | None = None) -> dict:
    """Entradas M01-M03 de un territorio. Con ``paquete`` (carpeta del paquete P10 de la fuente, ya validado) hace lo mismo que la
    00: restaura el paquete como checkpoint de fuentes (REUSE, sin adquisición) y ejecuta M01, M02 y M03 con el código vigente."""
    dest = out / "entradas" / t
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    log = dest / "log.txt"
    env = dict(os.environ, DDD_RUN_ID=f"bateria-{t}", PYTHONHASHSEED="0", PYTHONPATH=_pythonpath_motor())
    res: dict = {"territorio": t, "tiempos": {}}
    decl = _declaracion_temporal(t, nac, "ogc" if paquete is not None else seccionado)
    res["seccionado"] = "paquete_p10" if paquete is not None else seccionado
    completada = "_bateria_declaracion_completada_desde_contrato" in decl.read_text(encoding="utf-8")
    work = out / "_trabajo" / t
    shutil.rmtree(work, ignore_errors=True)
    try:
        if paquete is not None:
            from herramientas.politica_reutilizacion_fuentes import resolve_source_action
            dec = resolve_source_action(prepared_manifest=json.loads((paquete / "manifest.json").read_text(encoding="utf-8")),
                                        root=paquete, requested_edition=_anios_fuentes(t)[0], official_available=False)
            if dec["decision"] != "REUSE":  # sin fuente oficial disponible solo hay REUSE o BLOCK: nunca se llega a adquirir
                with open(log, "a", encoding="utf-8") as fh:
                    fh.write(f"BATERIA_PAQUETE_P10_NO_REUTILIZABLE: {dec['decision']}: {dec['reason']}\n")
                res.update(estado="FALLO_ADQUISICION", rc=96)
                _volcar_log(t, log, res)
                return res
            ckpt_in = work / "ckpt_in"
            shutil.copytree(paquete, ckpt_in / "sources")
            rc, s = _run([sys.executable, "-m", "herramientas.ejecutar_fuentes_workflow", "--declaration", str(decl),
                          "--working", str(work / "pkg"), "--checkpoint-in", str(ckpt_in), "--checkpoint-out", str(work / "ckpt"),
                          "--acquisition-evidence", str(work / "ev"), "--environment", "production",
                          "--acquisition-mode", "verified_snapshot", "--root-dir", str(ROOT)], log, env)
            if rc == 0 and '"decision": "REUSE"' not in log.read_text(encoding="utf-8", errors="replace"):
                rc = 97  # la 00 reutiliza el paquete; si hubiera adquirido, la batería no mide lo mismo (y habría ido a la red)
                with open(log, "a", encoding="utf-8") as fh:
                    fh.write("BATERIA_PAQUETE_P10_NO_REUTILIZADO: la política de fuentes no reutilizó el paquete\n")
        else:
            modo = ["official_live"] if seccionado == "ogc" else ["verified_snapshot"]
            rc, s = _run([sys.executable, "-c", ADQUISICION_OGC, "--declaration", str(decl),
                          "--working", str(work / "pkg"), "--checkpoint-out", str(work / "ckpt"),
                          "--acquisition-evidence", str(work / "ev"), "--environment", "production",
                          "--acquisition-mode", *modo, "--root-dir", str(ROOT)], log, env)
    finally:
        decl.unlink(missing_ok=True)
    res["tiempos"]["adquisicion"] = s
    res["declaracion_completada_desde_contrato"] = completada
    mat = work / "ev" / "materialized" / "inputs"
    if rc != 0 or not mat.is_dir():
        res.update(estado="FALLO_ADQUISICION", rc=rc)
        _volcar_log(t, log, res)
        return res
    contrato_sha = _huellas_contrato(_cfg(t))
    res["fuentes"] = {}
    for f in sorted(mat.iterdir()):
        shutil.copy2(f, ROOT / "motor/inputs" / f.name)
        shutil.copy2(f, dest / f.name)
        h = sha256(f)
        esperado = contrato_sha.get(f"inputs/{f.name}", "")
        res["fuentes"][f.name] = {"sha256": h, "contrato_sha256": esperado, "igual_contrato": h == esperado}
    cache = _cache(t)
    shutil.rmtree(cache, ignore_errors=True)
    for n, script in ((1, "01_preparar_base_territorial"), (2, "02_construir_adyacencias"), (3, "03_construir_grafo")):
        rc, s = _run([sys.executable, f"motor/modulos/{script}.py", "--params", str(contrato(t).relative_to(ROOT))], log, env)
        res["tiempos"][f"M0{n}"] = s
        if rc != 0:
            res.update(estado=f"FALLO_M0{n}", rc=rc)
            _volcar_log(t, log, res)
            return res
    res["estado"] = "OK"
    res["origen"] = "paquete_p10" if paquete is not None else "fuente"
    res["salidas"] = {}
    for f in sorted(cache.iterdir()):
        if f.is_file() and any(f"_m0{n}_" in f.name for n in (1, 2, 3)):
            res["salidas"][f.name] = sha256(f)
    _guardar_minima(t, cache, dest, res)
    return res


def _identidad_contrato(t: str) -> dict:
    cfg = _cfg(t)
    gs = cfg.get("generation_state") or {}
    return {"contrato": str(contrato(t).relative_to(raiz_motor(ROOT))), "contrato_sha256": sha256(contrato(t)),
            "package_sha256": gs.get("package_sha256"), "compatibility_identity_sha256": gs.get("compatibility_identity_sha256")}


def _guardar_minima(t: str, cache: Path, dest: Path, res: dict) -> None:
    """Deja en ``dest`` solo la entrada mínima y ENTRADAS.json (sha256 de todo, identidad del contrato)."""
    for f in dest.iterdir():
        if f.is_file() and f.name not in ("log.txt",):
            f.unlink()
    res["entrada_minima"] = {}
    for suf in ENTRADA_MINIMA:
        f = next(cache.glob(f"*{suf}"), None)
        if f is None:
            res["estado"] = f"FALTA_ENTRADA_MINIMA{suf}"
            continue
        shutil.copy2(f, dest / f.name)
        res["entrada_minima"][f.name] = sha256(f)
    res["identidad_contrato"] = _identidad_contrato(t)
    (dest / "ENTRADAS.json").write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _r2_cp(origen: str, destino: str) -> None:
    ep = f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com"
    subprocess.run(["aws", "s3", "cp", origen, destino, "--endpoint-url", ep, "--only-show-errors"], check=True)


def clave_paquete(ident: dict) -> str:
    """Clave en R2 (ARC-E) del paquete P10 de la fuente: por el sha256 del paquete del contrato (sin id de territorio)."""
    return f"arc-e/paquetes-p10/{ident['package_sha256']}.zip"


def rutas_r2_manifiesto(clave: str) -> str:
    from herramientas import rutas_r2
    return rutas_r2.ruta_manifiesto(clave)


def claves_paquete_lectura(t: str, ident: dict) -> list[str]:
    """Claves donde buscar el paquete P10 de ``t``, en orden (T-443): la de la edición del contrato en el árbol nuevo y, de respaldo, la vieja
    por package_sha256."""
    from herramientas import rutas_r2
    try:
        nueva = rutas_r2.ruta_paquete_p10(t, _anios_fuentes(t)[0])
    except (rutas_r2.RutaInvalida, KeyError, OSError, TypeError, AttributeError):
        nueva = None
    return rutas_r2.candidatas(nueva, clave_paquete(ident))


def _anios_fuentes(t: str) -> tuple[str, str, str]:
    d = yaml.safe_load((ROOT / "motor/territorios" / carpeta_de(raiz_motor(ROOT), t) / "config" / "fuentes_oficiales.yaml").read_text(encoding="utf-8"))
    terr = d.get("territory") or {}
    meta = _cfg(t).get("meta") or {}
    ed = terr.get("edition")
    return (str(ed), str(terr.get("population_year") or meta.get("source_population_year") or ed),
            str(terr.get("section_year") or meta.get("source_section_year") or ed))


def validar_paquete_p10(t: str, carpeta: Path) -> None:
    """El paquete de la fuente es el del contrato (sha256 del bundle = package_sha256) y lo acepta la validación de la 00."""
    from herramientas.seleccionar_paquete_fuentes import validate_prepared_package
    esperado = _identidad_contrato(t)["package_sha256"]
    if not esperado:
        raise PaqueteP10Corrupto("el contrato no declara package_sha256")
    man = carpeta / "manifest.json"
    if not man.is_file():
        raise PaqueteP10Corrupto("sin manifest.json")
    manifiesto = json.loads(man.read_text(encoding="utf-8"))
    bundle = carpeta / str(manifiesto.get("path") or "")
    if not bundle.is_file() or sha256(bundle) != esperado or str(manifiesto.get("sha256")).lower() != esperado:
        raise PaqueteP10Corrupto("el paquete no es el del contrato (sha256 del bundle distinto de package_sha256)")
    ed, pob, sec = _anios_fuentes(t)
    ok, motivos = validate_prepared_package(carpeta, territory_id=t, edition=ed, population_year=pob, section_year=sec)
    if not ok:
        raise PaqueteP10Corrupto("paquete rechazado por la validación de la 00: " + "; ".join(motivos))


def paquete_p10_desde_r2(t: str, out: Path) -> Path | None:
    """Baja de R2 y extrae el paquete P10 de ``t`` (clave por package_sha256) y lo valida. None si no está; PaqueteP10Corrupto si no vale."""
    ident = _identidad_contrato(t)
    bucket = os.environ.get("R2_BUCKET", "")
    if not bucket or not ident["package_sha256"]:
        return None
    work = out / "_trabajo" / f"{t}-p10"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    z = work / "paquete.zip"
    claves = claves_paquete_lectura(t, ident)
    pendiente: PaqueteP10Corrupto | None = None
    for i, clave in enumerate(claves):
        try:
            _r2_cp(f"s3://{bucket}/{clave}", str(z))
        except (subprocess.CalledProcessError, KeyError, OSError):
            z.unlink(missing_ok=True)
            continue
        carpeta = work / f"pkg{i}"
        with zipfile.ZipFile(z) as zf:
            raiz = carpeta.resolve()
            for m in zf.infolist():
                if raiz not in (carpeta / m.filename).resolve().parents and (carpeta / m.filename).resolve() != raiz:
                    raise PaqueteP10Corrupto(f"ruta insegura en el paquete: {m.filename}")
            zf.extractall(carpeta)
        try:
            validar_paquete_p10(t, carpeta)
        except PaqueteP10Corrupto as exc:
            if i + 1 < len(claves) and "no es el del contrato" in str(exc):  # T-443: la ruta nueva guarda el paquete de otro contrato
                shutil.rmtree(carpeta, ignore_errors=True)
                z.unlink(missing_ok=True)
                pendiente = exc
                continue
            raise
        return carpeta
    shutil.rmtree(work, ignore_errors=True)
    if pendiente is not None:  # sin respaldo válido: el paquete de otro contrato es un fallo cerrado, no «falta»
        raise pendiente
    return None


def causa_referencia(t: str) -> str | None:
    """T-609: causa del paquete de fuentes registrado de ``t`` frente a su referencia temporal (D-236), con el comprobador de T-600."""
    from herramientas.campana_estado import causa_paquete_territorial
    return causa_paquete_territorial(t, ROOT, _anios_fuentes(t)[0])


def ediciones_referencia(t: str) -> tuple[int, ...]:
    """Ediciones del INE que necesita la referencia de ``t`` (año de población y de seccionado de su declaración)."""
    _, pob, sec = _anios_fuentes(t)
    return tuple(sorted({int(pob), int(sec)}))


def referencia_contrato(t: str) -> tuple[int, ...]:
    """Años (población, seccionado) con los que está generado el contrato de ``t`` (y, con él, su package_sha256)."""
    meta = _cfg(t).get("meta") or {}
    return int(meta.get("source_population_year") or 0), int(meta.get("source_section_year") or 0)


def fuentes_de_referencia(t: str) -> dict:
    """T-609: copias nacionales verificadas (sha256 de fuentes_r2.json) de la referencia de ``t``; FuenteNacionalError si falta alguna."""
    nacionales(None, ediciones_referencia(t))
    return json.loads((NACIONAL / "NACIONALES.json").read_text(encoding="utf-8"))["ficheros"]


def entradas(args) -> int:
    """T-303: la batería usa la MISMA fuente que producción y recalcula con el código vigente. Toma el paquete P10 de la fuente del
    territorio (R2, ARC-E, por package_sha256 del contrato, verificado) y ejecuta como la 00 la restauración de fuentes y M01, M02 y M03
    con el contrato. No hay M03 archivado que usar: un cambio de M02/M03 cambia lo calculado. Nunca va al INE. Sin paquete:
    BATERIA_FALTA_PAQUETE_P10; paquete que no es el del contrato o alterado: BATERIA_PAQUETE_P10_CORRUPTO.
    ``--desde-fuente`` (solo diagnóstico local) reconstruye desde las fuentes nacionales verificadas. T-609: antes de bajar nada, el
    comprobador de T-600 decide si el paquete registrado es de la referencia; si no, se preparan las fuentes de la referencia."""
    nac = None
    cubiertas: set[int] = set()  # ediciones del INE cuyas copias nacionales ya están preparadas (solo --desde-fuente)
    out = Path(args.out)
    fallos = 0
    for t in (territorios() if args.todos else args.territorios):
        paquete = None
        nac_t, secc = None, args.seccionado
        causa = None if args.desde_fuente else causa_referencia(t)
        ref_t = tuple(int(x) for x in _anios_fuentes(t)[1:])
        ref_c = ref_t if args.desde_fuente else referencia_contrato(t)
        if ref_c != ref_t:
            # T-609: contrato (y su paquete) de otra referencia: validarlo contra la vigente solo puede fallar; se para sin bajar nada.
            print(f"::error::BATERIA_CONTRATO_OTRA_REFERENCIA {t}: el contrato y su paquete de fuentes son de población/seccionado "
                  f"{ref_c[0]}/{ref_c[1]} y la referencia del territorio es {ref_t[0]}/{ref_t[1]} (D-236); no se baja ni se valida el paquete "
                  f"ni se calcula nada. Prepara las fuentes de la referencia con la P00 del territorio y archiva su paquete con «P70 Archivo · "
                  f"P71 archivar · paquete de fuentes de un territorio» ({t}); después, la P80.", flush=True)
            fallos += 1
            continue
        if causa == "PAQUETE_FUENTES_OTRA_REFERENCIA":
            # T-609: el paquete registrado es de otra referencia: ni se baja ni se valida contra la vigente; se preparan sus fuentes.
            ref = "/".join(map(str, ediciones_referencia(t)))
            try:
                nac_t, secc = fuentes_de_referencia(t), "shapefile"
            except (FuenteNacionalError, OSError, KeyError, ValueError) as exc:
                print(f"::error::BATERIA_FUENTES_REFERENCIA_NO_DISPONIBLES {t}: el paquete de fuentes registrado no es de la referencia {ref} "
                      f"y no hay copias nacionales verificadas para prepararla ({exc}).", flush=True)
                fallos += 1
                continue
            print(f"{t}: el paquete de fuentes registrado no es de la referencia {ref}; se preparan sus fuentes desde las copias nacionales "
                  "verificadas.", flush=True)
        elif causa:
            print(f"::error::BATERIA_PAQUETE_P10_SIN_REFERENCIA {t}: {causa}. El paquete de fuentes registrado no acredita la referencia "
                  f"{_anios_fuentes(t)[0]}; no se usa ni se calcula nada. Prepara las fuentes con la P10 de la P00 ({t}).", flush=True)
            fallos += 1
            continue
        elif not args.desde_fuente:
            try:
                paquete = paquete_p10_desde_r2(t, out)
            except PaqueteP10Corrupto as exc:
                print(f"::error::BATERIA_PAQUETE_P10_CORRUPTO {t}: {exc}. Vuelve a archivarlo con «P70 Archivo · P71 archivar · paquete de fuentes de un territorio» ({t}).", flush=True)
                fallos += 1
                continue
            if paquete is None:
                print(f"::error::BATERIA_FALTA_PAQUETE_P10 {t}: no hay paquete de fuentes en R2 ({' ni '.join(claves_paquete_lectura(t, _identidad_contrato(t)))}). "
                      f"Archívalo una vez con «P70 Archivo · P71 archivar · paquete de fuentes de un territorio» ({t}).", flush=True)
                fallos += 1
                continue
        else:
            if args.seccionado == "ogc" and not args.permitir_red_ine:
                print("::error::BATERIA_RED_INE_PROHIBIDA: --seccionado ogc exige --permitir-red-ine (OGC e INE solo existen dentro de P10)")
                return 2
            if nac is None or not set(ediciones_referencia(t)) <= cubiertas:
                # M-A3-13: solo las ediciones que declara el contrato de ``t`` (un 2025 sale de motor/inputs/partes, sin R2)
                nac = fuentes_de_referencia(t)
                cubiertas.update(ediciones_referencia(t))
        r = entradas_uno(t, out, nac_t if nac_t is not None else (nac or {}), secc, paquete=paquete)
        iguales = {k: v["igual_contrato"] for k, v in (r.get("fuentes") or {}).items()}
        print(f"{t}: {r['estado']} {r['tiempos']} huella=contrato {iguales}", flush=True)
        fallos += r["estado"] != "OK"
    return 1 if fallos else 0


def archivar_p10(args) -> int:
    """Archiva en R2 (ARC-E) el paquete P10 de la fuente de ``territorio`` (carpeta ``--paquete`` = artefacto ddd-source-package-* ya
    descomprimido): comprueba que es el del contrato y lo sube en ``fuentes/por-territorio/<ámbito>/<territorio>/paquete.zip`` con su sha256
    y el ``manifiesto.json`` de la carpeta (T-443)."""
    from herramientas.archivar_artefactos_r2 import r2_cliente
    t, carpeta = args.territorio, Path(args.paquete)
    bucket, cuenta = os.environ.get("R2_BUCKET", ""), os.environ.get("R2_ACCOUNT_ID", "")
    if not bucket or not cuenta:
        print("::error::BATERIA_R2_SIN_CREDENCIALES (R2_BUCKET/R2_ACCOUNT_ID)")
        return 2
    try:
        validar_paquete_p10(t, carpeta)
    except PaqueteP10Corrupto as exc:
        print(f"::error::BATERIA_PAQUETE_P10_OTRO_CONTRATO {t}: {exc}")
        return 1
    ident = _identidad_contrato(t)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    z = out / f"{t}-paquete-p10.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:  # determinista: orden y fecha fijos
        for f in sorted(p for p in carpeta.rglob("*") if p.is_file()):
            info = zipfile.ZipInfo(f.relative_to(carpeta).as_posix(), FECHA_ZIP)
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, f.read_bytes())
    h = sha256(z)
    claves = claves_paquete_lectura(t, ident)  # [nueva, vieja]; solo la vieja = sin edición o sin ruta nueva
    clave = claves[0]
    if clave == clave_paquete(ident):
        print(f"::error::BATERIA_PAQUETE_P10_SIN_EDICION {t}: sin edición del contrato (territory.edition) o sin ruta nueva en el árbol de R2; "
              "no se archiva en arc-e/ (D-198)")
        return 1
    sha_remoto, subir = r2_cliente(bucket, cuenta)
    remoto = sha_remoto(clave)
    if remoto is not None and remoto != h:
        print(f"::error::BATERIA_PAQUETE_P10_EDICION_CAMBIADA {t}: {clave} ya tiene otro paquete en esta edición (sha256 {remoto}); "
              "el paquete es inmutable por edición del contrato: sube territory.edition (abre una edición nueva)")
        return 1

    def subir_nuevo(k: str, f: Path, hh: str, otro_vale: bool = False) -> bool:
        """Put «solo si no existe» (If-None-Match); un 412 vale si quedó el mismo objeto (o, con `otro_vale`, cualquiera: el manifiesto que
        otro escribió para este mismo paquete no se pisa)."""
        try:
            subir(k, f, hh, condicion="*")
        except RuntimeError as exc:
            if "R2_ESCRITURA_CONCURRENTE" not in str(exc) or (not otro_vale and sha_remoto(k) != hh):
                print(f"::error::BATERIA_PAQUETE_P10_CONCURRENTE {t}: {k} ({exc})")
                return False
        return True

    if remoto is None and not subir_nuevo(clave, z, h):
        return 1
    if sha_remoto(rutas_r2_manifiesto(clave)) is None:  # el manifiesto de la edición tampoco se reescribe
        from herramientas import rutas_r2
        man = rutas_r2.manifiesto({"paquete.zip": {"sha256": h, "bytes": z.stat().st_size}}, run=args.run, huella=ident["package_sha256"],
                                  extra={"carpeta": clave.rsplit("/", 1)[0], "territorio": t})
        mz = out / f"{t}-manifiesto.json"
        mz.write_text(json.dumps(man, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
        if not subir_nuevo(rutas_r2.ruta_manifiesto(clave), mz, sha256(mz), otro_vale=True):
            return 1
    registro = {t: {"url": f"r2://{bucket}/{clave}", "clave": clave, "sha256_zip": h, "bytes": z.stat().st_size,
                    "package_sha256": ident["package_sha256"], "origen_run": args.run,
                    "archivado_en": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}}
    if len(claves) > 1:
        registro[t]["clave_anterior"] = claves[1]
    (out / "ARCHIVO_PAQUETES_P10.json").write_text(json.dumps(registro, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(registro[t]))
    return 0


# --------------------------------------------------------------------------- motor
M05_PARCHE = (
    "import importlib.util,sys;from pathlib import Path\n"
    "spec=importlib.util.spec_from_file_location('m05',Path('motor/modulos/05_optimizar_distritos.py'))\n"
    "m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)\n"
    "m.BASE_ENGINE=Path(sys.argv[1]);sys.argv=['05_optimizar_distritos.py']+sys.argv[2:];m.main()\n"
)


def _reglas(val: dict) -> dict:
    f = [str(x) for x in val.get("failures") or []]
    r = {
        "K": not any(x.startswith(("distritos=", "geometrías distritales")) for x in f),
        "atomicidad": not any(("nulo" in x or "duplicados" in x or "no conservada" in x) for x in f),
        "poblacion": not val.get("below_floor") and not val.get("above_cap"),
        "contiguidad": not val.get("graph_disconnected"),
        "provincia": not val.get("province_crossings") and not any(x.startswith(("provincia ", "falta campo provincial")) for x in f),
        "municipal": not val.get("municipality_violations") and not any("disciplina municipal" in x for x in f),
    }
    conocidas = ("distritos=", "geometrías", "nulo", "duplicados", "no conservada", "bajo límite", "sobre límite",
                 "desconectados", "interprovinciales", "provincia ", "falta campo", "municipios con fragmentación")
    r["otras"] = not any(not any(k in x for k in conocidas) for x in f)
    return r


def composicion_publicada(t: str) -> tuple[Path | None, str | None]:
    """Composición del M06 vigente en el visor: la misma que compite (ddd_motor2.vigente.vigente_publicado, T-258).
    (None, run) si el run publicado no tiene composición versionada: nunca otro mapa en su lugar."""
    from ddd_motor2.vigente import vigente_publicado
    v = vigente_publicado(t, raiz_motor(ROOT))
    return v.ruta, v.run


def _comparar_publicado(t: str, comp: Path) -> dict:
    pub, run = composicion_publicada(t)
    if pub is None or not comp.is_file():
        return {"publicado": pub is not None, "igual": None}
    import pandas as pd
    a = pd.read_csv(pub, dtype=str)
    b = pd.read_csv(comp, dtype=str)
    sid = "CUSEC_KEY" if "CUSEC_KEY" in b.columns else b.columns[0]
    pa = {frozenset(g["seccion"]) for _, g in a.groupby("distrito")}
    pb = {frozenset(g[sid]) for _, g in b.groupby("district_id")}
    sa, sb = set(a["seccion"]), set(b[sid])
    return {"publicado": True, "run_publicado": run, "fichero": str(pub.relative_to(raiz_motor(ROOT))), "igual": pa == pb,
            "distritos_iguales": len(pa & pb), "distritos_publicados": len(pa),
            "secciones_solo_publicado": len(sa - sb), "secciones_solo_bateria": len(sb - sa)}


def restaurar(t: str, out: Path) -> Path | None:
    """Copia las entradas archivadas de ``t`` a su caché y a motor/inputs/; devuelve la caché o None si faltan."""
    src = out / "entradas" / t
    if not (src / "ENTRADAS.json").is_file():
        return None
    cache = _cache(t)
    shutil.rmtree(cache, ignore_errors=True)
    cache.mkdir(parents=True)
    for f in src.iterdir():
        if "_m0" in f.name:
            shutil.copy2(f, cache / f.name)
        elif f.suffix == ".zip":
            shutil.copy2(f, ROOT / "motor/inputs" / f.name)
    return cache


def pasos_m04(p: str, run_id: str, dest: Path) -> list:
    return [("unidades", [sys.executable, "motor/herramientas/preparar_unidades_internas.py", "--params", p, "--run-id", run_id,
                          "--job-report", str(dest / "preparacion_unidades_internas.json")]),
            ("M04", [sys.executable, "motor/modulos/04_generar_semillas.py", "--params", p])]


def metricas(t: str, comp: Path | None, val: dict) -> dict:
    """Desvío máximo, distritos fuera de la tolerancia del contrato y municipios partidos (de la composición M06)."""
    if comp is None or not comp.is_file() or not val.get("target_population"):
        return {}
    import pandas as pd
    c = pd.read_csv(comp, dtype={"CUMUN": str})
    pop = next(x for x in ("section_pop", "poblacion") if x in c.columns)
    tol = float(((_cfg(t).get("validation") or {}).get("target_tolerance_ratio")) or 0.12)
    dev = (c.groupby("district_id")[pop].sum() / float(val["target_population"]) - 1).abs()
    partidos = int((c.groupby("CUMUN")["district_id"].nunique() > 1).sum()) if "CUMUN" in c.columns else None
    return {"desvio_max": round(float(dev.max()), 4), "fuera_tolerancia": int((dev > tol + 1e-9).sum()),
            "tolerancia": tol, "municipios_partidos": partidos}


def _composicion_m06(t: str, run_id: str, cache: Path) -> Path | None:
    """Composición M06 en la ruta que fija el contrato (con el run_id de la ejecución), o en la caché."""
    viejo = os.environ.get("DDD_RUN_ID")
    os.environ["DDD_RUN_ID"] = run_id
    try:
        from ddd_core.config import load_params_yaml, module_cfg
        s6 = module_cfg(load_params_yaml(str(contrato(t))), "modulo_06_consolidar_distritos", "step6_export_final")
        f = Path(s6.get("out_composition_csv") or "")
        if f.is_file():
            return f
    finally:
        if viejo is None:
            os.environ.pop("DDD_RUN_ID", None)
        else:
            os.environ["DDD_RUN_ID"] = viejo
    return next(cache.glob("*_m06_composicion_distritos.csv"), None)


def validar_y_resumir(t: str, p: str, run_id: str, dest: Path, res: dict, cache: Path, log: Path, env: dict) -> dict:
    """M06 ya ejecutado: validación de producción, reglas, métricas y comparación con lo publicado."""
    rc, s = _run([sys.executable, "motor/herramientas/validar_ejecucion.py", "--params", p, "--run-id", run_id], log, env)
    res["tiempos"]["validacion"] = s
    comp = _composicion_m06(t, run_id, cache)
    if comp:  # antes de borrar ejecuciones/<run>: algunos contratos (Aragón) dejan ahí la composición
        shutil.copy2(comp, dest / comp.name)
        res["composicion_sha256"] = sha256(comp)
        comp = dest / comp.name
    vpath = ROOT / "ejecuciones" / run_id / "VALIDACION.json"
    val = json.loads(vpath.read_text(encoding="utf-8")) if vpath.is_file() else {"estado": "FAIL", "failures": ["sin VALIDACION"]}
    shutil.rmtree(ROOT / "ejecuciones" / run_id, ignore_errors=True)
    (dest / "VALIDACION.json").write_text(json.dumps(val, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    res["validacion"] = val.get("estado")
    res["fallos"] = val.get("failures") or []
    res["reglas"] = _reglas(val) if val.get("estado") in ("PASS", "FAIL") and "districts_found" in val else {r: False for r in REGLAS}
    res["K"] = val.get("districts_found")
    res["K_esperado"] = val.get("expected_districts")
    for informe, clave in (("_m04_informe.json", "m04"), ("_m05_informe.json", "m05_informe")):
        f = next(cache.glob(f"*{informe}"), None)
        if f:
            d = json.loads(f.read_text(encoding="utf-8"))
            res[clave] = {k: d.get(k) for k in ("version", "engine_version", "seed", "population_baseline_status")}
    res["metricas"] = metricas(t, comp, val)
    res["publicado"] = _comparar_publicado(t, comp) if comp else {"igual": None}
    (dest / "RESULTADO.json").write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return res


def motor_uno(t: str, out: Path, version: str) -> dict:
    res: dict = {"territorio": t, "m05": version, "tiempos": {}}
    cache = restaurar(t, out)
    if cache is None:
        res["estado"] = "SIN_ENTRADAS"
        return res
    dest = out / "motor" / version / t
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    log = dest / "log.txt"
    run_id = f"bateria-{t}-{version}"
    env = dict(os.environ, DDD_RUN_ID=run_id, PYTHONHASHSEED="0", DDD_OPTIMIZATION_ALGORITHM="Canónico")
    p = str(contrato(t).relative_to(ROOT))
    pasos = pasos_m04(p, run_id, dest) + [
             ("M05", [sys.executable, "motor/modulos/05_optimizar_distritos.py", "--params", p] if version == "7.4.4"
              else [sys.executable, "-c", M05_PARCHE, str(M05_BASE[version]), "--params", p]),
             ("M06", [sys.executable, "motor/modulos/06_consolidar_distritos.py", "--params", p])]
    res["estado"] = "OK"
    for nombre, cmd in pasos:
        rc, s = _run(cmd, log, env)
        res["tiempos"][nombre] = s
        if rc != 0:
            res.update(estado=f"FALLO_{nombre}", rc=rc)
            break
    return validar_y_resumir(t, p, run_id, dest, res, cache, log, env)


def motor(args) -> int:
    out = Path(args.out)
    fallos = 0
    for t in (territorios() if args.todos else args.territorios):
        r = motor_uno(t, out, args.m05)
        malas = [k for k, v in (r.get("reglas") or {}).items() if not v]
        print(f"{t} [{args.m05}]: {r['estado']} validación={r.get('validacion')} FAIL={malas} "
              f"publicado={r.get('publicado', {}).get('igual')} t={sum(r['tiempos'].values()):.1f}s", flush=True)
        fallos += r.get("validacion") != "PASS"
    return 1 if fallos else 0


# --------------------------------------------------------------------------- matriz
def matriz(args) -> int:
    out = Path(args.out)
    filas = []
    versiones = sorted(p.name for p in (out / "motor").iterdir()) if (out / "motor").is_dir() else []
    por_t: dict = {}
    for v in versiones:
        for f in sorted((out / "motor" / v).glob("*/RESULTADO.json")):
            r = json.loads(f.read_text(encoding="utf-8"))
            comp = next(f.parent.glob("*_m06_composicion_distritos.csv"), None)
            if comp is not None:  # siempre contra el M06 vigente del visor, aunque el resultado sea anterior
                r["publicado"] = _comparar_publicado(r["territorio"], comp)
                if not r.get("metricas"):
                    vf = f.parent / "VALIDACION.json"
                    r["metricas"] = metricas(r["territorio"], comp, json.loads(vf.read_text(encoding="utf-8")) if vf.is_file() else {})
            por_t.setdefault(r["territorio"], {})[v] = r
    for t in sorted(por_t):
        for v, r in sorted(por_t[t].items()):
            reglas = r.get("reglas") or {}
            otras = {w: x.get("composicion_sha256") == r.get("composicion_sha256") for w, x in por_t[t].items() if w != v}
            filas.append({
                "territorio": t, "m05": v, "estado": r.get("estado"), "validacion": r.get("validacion"),
                **{f"regla_{k}": "PASS" if reglas.get(k) else "FAIL" for k in REGLAS},
                "K": r.get("K"), "K_esperado": r.get("K_esperado"),
                "semilla": (r.get("m05_informe") or {}).get("seed"),
                "tiempo_s": round(sum((r.get("tiempos") or {}).values()), 1),
                "igual_publicado": (r.get("publicado") or {}).get("igual"),
                "run_publicado": (r.get("publicado") or {}).get("run_publicado"),
                "desvio_max": (r.get("metricas") or {}).get("desvio_max"),
                "fuera_tolerancia": (r.get("metricas") or {}).get("fuera_tolerancia"),
                "municipios_partidos": (r.get("metricas") or {}).get("municipios_partidos"),
                "distritos_iguales_publicado": (r.get("publicado") or {}).get("distritos_iguales"),
                "igual_otras_versiones": json.dumps(otras, sort_keys=True),
                "fallos": " | ".join(r.get("fallos") or []),
            })
    if not filas:
        print("sin resultados")
        return 1
    with open(out / "MATRIZ.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    lineas = ["| territorio | M05 | " + " | ".join(REGLAS) + " | K | s | = publicado |", "|" + "---|" * (len(REGLAS) + 5)]
    for f in filas:
        lineas.append(f"| {f['territorio']} | {f['m05']} | " + " | ".join("✓" if f[f'regla_{k}'] == "PASS" else "✗" for k in REGLAS)
                      + f" | {f['K']}/{f['K_esperado']} | {f['tiempo_s']} | {f['igual_publicado']} |")
    for v in versiones:
        sub = [f for f in filas if f["m05"] == v]
        lineas.append(f"\n{v}: PASS {sum(f['validacion'] == 'PASS' for f in sub)}/{len(sub)}; "
                      f"igual al publicado {sum(f['igual_publicado'] is True for f in sub)}/{sum(f['igual_publicado'] is not None for f in sub)}")
    (out / "MATRIZ.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print(lineas[-len(versiones):] if versiones else "")
    return 0


# --------------------------------------------------------------------------- motor 2 en Actions (T-208)
# --------------------------------------------------------------------------- huella real ampliada (M-A3-09, auditoría del 18-12)
# P80 exige repetibilidad (la competición del motor 2 dos veces, misma huella_resultado: criterio a de T-194) en los territorios de
# HUELLA_REAL: tres pequeños (Soria K=1, Álava K=3, Melilla K=25 en autonómicas), los que ejecuta el workflow vigente. H-A3-09 pidió K variado,
# un territorio con exención de suelo y una segunda pila: las fichas lo miden y HUELLA_REAL_PROPUESTA es la lista que P80 exigiría si el
# propietario adopta el presupuesto de abajo (ver «PARA ADOPTARLA»). Cada ficha lleva: K (el del contrato), si el contrato declara exención de suelo, el motivo de
# estar en la lista, las huellas de referencia (sha256 del CONTENIDO de M04, M05 y M06, no del zip, que lleva fecha) medidas con
# esta herramienta en la pila `lock`, lo que costó medirlas y el comando que las reproduce. Valen solo con las fuentes locales de
# `entradas --desde-fuente` (no con el paquete P10 de producción) y se regeneran, con una medición y nunca a mano, cuando cambia
# M04, M05, M06, la política de fuentes o el lock. `sin_referencia` declara, con motivo, el territorio que no se puede medir en local.
# EL CORTE: HUELLA_REAL_PROPUESTA son las fichas con `p80` (por defecto sí); una ficha con `p80: False` y su `corte` sigue siendo
# reproducible en local con `huella-referencia`, pero repetir su competición en P80 no cabe en PRESUPUESTO_HUELLA_REAL (se entra por coste
# creciente mientras la suma quepa). Para entrar en la propuesta, mide su competición, comprueba que cabe y quita `p80: False`.
# PARA ADOPTARLA (decisión del propietario: presupuesto y corte; ninguna de las dos está tomada): (1) `HUELLA_REAL = HUELLA_REAL_PROPUESTA`;
# (2) el workflow de P80 lee `lista --con-huella` (propuesta_p80_repetibilidad.diff; con HUELLA_REAL = los tres actuales, el cambio de workflow
# no altera nada); (3) ACEPTACION_MOTOR2.md y DESLINDE_1_0.md dicen «cinco» en vez de «tres». Antes de (2), `aceptacion` con cinco pediría
# huellas que el workflow vigente no ejecuta (nac09 y nac11) y daría NO.
HUELLA_REAL_FICHAS = (
    {"t": "nac42", "provincia": "Soria", "k": 1, "exencion": False,
     "motivo": "K=1 (un solo distrito, 218 secciones): caso mínimo, ya en la lista de T-194.",
     "m04": "55c20bf6fac65f1b60e00e09352fa5c4517fde7c5fe9e8a8e8a514855de6533f",
     "m05": "796efa92244a3c41ca9b13332f8d699fcc35105578764e9dec5cbe2bcb272b74",
     "m06": "2a502ed8263e6ce62ec1b3d42cf6f723db340b84f20a347e765d8d3a0f2743a1",
     "coste_s": {"motor": 5.1, "competicion": 8},
     "comando": "PYTHONPATH=motor python motor/herramientas/bateria_motor.py entradas --desde-fuente nac42 && PYTHONPATH=motor python motor/herramientas/bateria_motor.py motor nac42 && PYTHONPATH=motor python motor/herramientas/bateria_motor.py huella-referencia nac42"},
    {"t": "nac01", "provincia": "Álava", "k": 3, "exencion": False,
     "motivo": "K=3 con 240 secciones, ya en la lista de T-194; la prueba con el exhaustivo y el exacto cerrados.",
     "m04": "afef44563fd0958c4ac4db664e4872787785b198c8dd9ed6c9277161fae69141",
     "m05": "6c41f69a72578c6db339c218eaba50d0cca9ea405684593576ee045fd66f1850",
     "m06": "7462a4a8df2d730590bb2317e64ff5bd74fa3af04869ea4dbe1739730b202ec3",
     "coste_s": {"motor": 25.4, "competicion": 40},
     "comando": "PYTHONPATH=motor python motor/herramientas/bateria_motor.py entradas --desde-fuente nac01 && PYTHONPATH=motor python motor/herramientas/bateria_motor.py motor nac01 && PYTHONPATH=motor python motor/herramientas/bateria_motor.py huella-referencia nac01"},
    {"t": "nac09", "provincia": "Burgos", "k": 3, "exencion": False,
     "motivo": "K=3 con 577 secciones: mismo K que Álava con más del doble de secciones (propuesta de M-A3-09).",
     "m04": "28a174bfa3e0833c76130869d4337825d3a55a93de4c07139cc42df2c8ff127a",
     "m05": "9e6dc6a2a67959380a178cdae7b3e40b3d93b1d4b8881bedae72c97d9ed615b1",
     "m06": "b08f14495cd87b536b541f6ff87030b5e6c702028f46b5f43b0fafcb81b198dd",
     "coste_s": {"motor": 10.1, "competicion": 118},
     "comando": "PYTHONPATH=motor python motor/herramientas/bateria_motor.py entradas --desde-fuente nac09 && PYTHONPATH=motor python motor/herramientas/bateria_motor.py motor nac09 && PYTHONPATH=motor python motor/herramientas/bateria_motor.py huella-referencia nac09"},
    {"t": "nac47", "provincia": "Valladolid", "k": 4, "exencion": False,
     "motivo": "K=4, el mayor K con el que aplica el candidato exacto de Deslinde sin condición de tamaño (propuesta de M-A3-09).",
     "m04": "c59d4712b3a3b6a8ed355377fc2d9b14ec66fe1a423f4b0cb5b9d91a94757c31",
     "m05": "aa14e7bf48f645114ae322544294def89de63df677f36733e0dfd13d1e29a468",
     "m06": "d13279096ccc2d340304b7789b45d8a6a0e893ce03919dc59e696c4ea9e75263",
     "coste_s": {"motor": 7.4, "competicion": None},
     "p80": False, "corte": "la competición no había terminado a los ≈570 s de medirla (se cortó a mano): pasa de los 300 s por territorio y con K=4 aplica el candidato exacto con OR-Tools",
     "comando": "PYTHONPATH=motor python motor/herramientas/bateria_motor.py entradas --desde-fuente nac47 && PYTHONPATH=motor python motor/herramientas/bateria_motor.py motor nac47 && PYTHONPATH=motor python motor/herramientas/bateria_motor.py huella-referencia nac47"},
    {"t": "nac11", "provincia": "Cádiz", "k": 11, "exencion": True,
     "motivo": "K=11 con exención de suelo municipal (San Fernando, 11031): el exacto no aplica con exenciones y M05 cierra con un exento.",
     "m04": "4896eb3c8e56c2cc43f82ec9b48fb48ebeab4ba5884a50e55891d3f27044f234",
     "m05": "48de21a629f26be9c9993a4d6c9fc615a5e232b3799d3cdf5687ccb606d5c8e0",
     "m06": "f81abb2e75bb334a91a2c38b1a8095a861a3a0641ef348b59e0b91a55aed0104",
     "coste_s": {"motor": 15.1, "competicion": 148},
     "comando": "PYTHONPATH=motor python motor/herramientas/bateria_motor.py entradas --desde-fuente nac11 && PYTHONPATH=motor python motor/herramientas/bateria_motor.py motor nac11 && PYTHONPATH=motor python motor/herramientas/bateria_motor.py huella-referencia nac11"},
    {"t": "nac30", "provincia": "Murcia", "k": 13, "exencion": True,
     "motivo": "K=13 con exención de suelo municipal (Águilas, 30003) y la formación de M04 más lenta de la lista: es el caso caro.",
     "m04": "e5887baf5d1b6fdabf7bdf9fa946d7e994f25678579a46eed24a072b2508a39e",
     "m05": "3f09f8e6c2b562bc237c2a9e59d0ca97ba13ac8aeb135ee28a60fc5bb03eee75",
     "m06": "b68dad0e9a1dcf38e082df3a5c7e874cecbd6d7b68e34ee00c41e3962fb56a5c",
     "coste_s": {"motor": 129.8, "competicion": None},
     "p80": False, "corte": "la competición no había terminado a los 346 s de medirla (se cortó): pasa de los 300 s por territorio",
     "comando": "PYTHONPATH=motor python motor/herramientas/bateria_motor.py entradas --desde-fuente nac30 && PYTHONPATH=motor python motor/herramientas/bateria_motor.py motor nac30 && PYTHONPATH=motor python motor/herramientas/bateria_motor.py huella-referencia nac30"},
    {"t": "nac41", "provincia": "Sevilla", "k": 16, "exencion": False,
     "motivo": "K=16 con 1.377 secciones, sin exenciones: cadenas largas (propuesta de M-A3-09).",
     "m04": "a15499c412c52f7e52af7dcd30c01bf4c5a03540c095ae50b1dc2455e36c105b",
     "m05": "d1fca2c5e9448ad3672f47cbd132831587bc9a716378e721b6ad04c6f6876e0f",
     "m06": "c89ce89cea460ab6d1b77ca0e2d6dd9d97cd128c4e367729c768c4dc1fb17455",
     "coste_s": {"motor": 18.9, "competicion": None},
     "p80": False, "corte": "la competición no había terminado a los 619 s de medirla (se cortó): pasa de los 300 s por territorio",
     "comando": "PYTHONPATH=motor python motor/herramientas/bateria_motor.py entradas --desde-fuente nac41 && PYTHONPATH=motor python motor/herramientas/bateria_motor.py motor nac41 && PYTHONPATH=motor python motor/herramientas/bateria_motor.py huella-referencia nac41"},
    {"t": "nac03", "provincia": "Alicante", "k": 17, "exencion": False,
     "motivo": "K=17 con 1.238 secciones, sin exenciones: el K más alto medido en local junto a Sevilla.",
     "m04": "0b877ef9c634908ec7a692de1fefc65c98be6ad1bbd95ac44028e55881f96b2f",
     "m05": "7a89edbe51aa3ac26e45f69ce038ccc260fc65f56c39a3c7761a37af4da76b6c",
     "m06": "e3e944579802d368a4e4c854a724f49f61682d2c62346271ad05be7d8c25b53d",
     "coste_s": {"motor": 15.8, "competicion": None},
     "p80": False, "corte": "la competición no se llegó a medir (M04 a M06 solos cuestan 15.8 s): no se pide en P80 hasta medirla",
     "comando": "PYTHONPATH=motor python motor/herramientas/bateria_motor.py entradas --desde-fuente nac03 && PYTHONPATH=motor python motor/herramientas/bateria_motor.py motor nac03 && PYTHONPATH=motor python motor/herramientas/bateria_motor.py huella-referencia nac03"},
    {"t": "aut19", "provincia": "Melilla (autonómicas)", "k": 25, "exencion": False,
     "motivo": "K=25 en las elecciones autonómicas, ya en la lista de T-194.", "sin_referencia": "usa seccionado 2023/2024, que no está en motor/inputs: no se mide en local; su repetibilidad solo se comprueba en P80 con el paquete P10 de R2",
     "comando": "python motor/herramientas/bateria_motor.py huella aut19 --out bateria (P80, con el paquete P10 de R2)"},
)
HUELLA_REAL = ("nac42", "nac01", "aut19")  # criterio a de T-194: lo que P80 exige hoy (nombres de territorio de la batería); M-A3-09 no lo cambia
HUELLA_REAL_PROPUESTA = tuple(f["t"] for f in HUELLA_REAL_FICHAS if f.get("p80", True))  # M-A3-09: la lista ampliada que cabe en el presupuesto propuesto

# Pilas en las que se declara la repetibilidad. `siguiente` es la que sustituirá al lock (pandas 3). Medido con esta herramienta: M04 sale
# idéntico en todos los territorios medidos (`m04_igual_medido_en`: es la fase obligatoria de esa pila); M05 y M06 salen idénticos donde M05
# corre (`m05_m06_iguales_medidos_en`) y M05 falla cerrado en otros (`m05_falla_cerrado_en`: «una unidad territorial llega partida entre
# distritos»; M-A3-06 lo arregla o lo declara). Por eso `huella-referencia --pila siguiente` exige M04 y, si M05 o M06 existen, que coincidan.
PILAS = {
    "lock": {"descripcion": "operacion/requirements.lock: CPython 3.11, pandas 2.3.2, geopandas 1.1.1, shapely 2.1.1, pyogrio 0.11.1",
             "fases": ("m04", "m05", "m06"), "si_corre": ()},
    "siguiente": {"descripcion": "como el lock con pandas 3.0.5, geopandas 1.1.4, shapely 2.1.2 y pyogrio 0.13.0",
                  "fases": ("m04",), "si_corre": ("m05", "m06"), "m04_igual_medido_en": ('nac42', 'nac01', 'nac09', 'nac47', 'nac11', 'nac30', 'nac41', 'nac03'), "m05_m06_iguales_medidos_en": ('nac42', 'nac47', 'nac30', 'nac41'), "m05_falla_cerrado_en": ('nac01', 'nac09', 'nac11', 'nac03')},
}

# Presupuesto de CI PROPUESTO para HUELLA_REAL_PROPUESTA (pendiente de decisión del propietario): segundo `competir` de cada territorio de la
# lista (D8, 10 cadenas), en segundos de reloj de un runner de 4 núcleos, y suma de todos. La medición de cada ficha (`coste_s`) es la
# competición de la herramienta en local, con la máquina cargada: cota superior de un runner dedicado, no una medición en CI.
PRESUPUESTO_HUELLA_REAL = {
    "por_territorio_s": 300,
    "total_s": 600,
    "medido_en": "máquina de 4 núcleos con carga 5-6 (segundos de reloj: cota superior de un runner dedicado)"
}

HUELLA_REAL_MIN_TERRITORIOS = 8   # M-A3-09: de 3 a ≥ 8 territorios con huella medida
HUELLA_REAL_MIN_P80 = 5           # tras el corte por presupuesto quedan en la propuesta al menos cinco
HUELLA_REAL_K_DISTINTOS = 5       # K variado: al menos cinco valores distintos…
HUELLA_REAL_K_MAXIMO = 10         # …y alguno con K ≥ 10 (cadenas largas), además de K=1
_FASES_HUELLA = ("m04", "m05", "m06")


def _sha256_hex(x) -> bool:
    return isinstance(x, str) and len(x) == 64 and all(c in "0123456789abcdef" for c in x)


def validar_huella_real(fichas=None, presupuesto=None) -> list[str]:
    """Problemas de la lista de huella real; vacía si cumple (M-A3-09). Sin motor ni red. Exige: ≥ 8 territorios con huella medida; K
    variado (incluido K=1); al menos uno con exención de suelo; motivo y comando de reproducción en cada ficha; ningún territorio sin
    huella de M04, M05 y M06 (salvo `sin_referencia` con motivo) ni huella repetida; que el coste medido de la propuesta quepa en el presupuesto
    propuesto; y que HUELLA_REAL (lo que P80 exige hoy) esté en las fichas y dentro de la propuesta."""
    fichas = HUELLA_REAL_FICHAS if fichas is None else fichas
    presupuesto = PRESUPUESTO_HUELLA_REAL if presupuesto is None else presupuesto
    mal: list[str] = []
    ids = [f.get("t") for f in fichas]
    mal += [f"territorio repetido en la lista: {t}" for t in sorted({t for t in ids if ids.count(t) > 1})]
    medidas = [f for f in fichas if not f.get("sin_referencia")]
    en_p80 = [f for f in medidas if f.get("p80", True)]
    mal += [f"{f.get('t')}: fuera de P80 sin `corte` que lo explique" for f in medidas
            if not f.get("p80", True) and len(str(f.get("corte") or "").split()) < 3]
    if len(medidas) < HUELLA_REAL_MIN_TERRITORIOS:
        mal.append(f"solo {len(medidas)} territorios con huella medida (mínimo {HUELLA_REAL_MIN_TERRITORIOS})")
    ks = sorted({f.get("k") for f in fichas if isinstance(f.get("k"), int)})
    if len(ks) < HUELLA_REAL_K_DISTINTOS or ks[:1] != [1] or ks[-1] < HUELLA_REAL_K_MAXIMO:
        mal.append(f"K poco variado {ks}: se piden ≥ {HUELLA_REAL_K_DISTINTOS} valores, K=1 y alguno ≥ {HUELLA_REAL_K_MAXIMO}")
    if not any(f.get("exencion") for f in fichas):
        mal.append("ningún territorio con exención de suelo")
    p80 = [f for f in fichas if f.get("p80", True)]  # la propuesta: también K variado, un exento y K ≥ 10
    if len(p80) < HUELLA_REAL_MIN_P80 or not any(f.get("exencion") for f in p80) or max([f.get("k") or 0 for f in p80] or [0]) < HUELLA_REAL_K_MAXIMO:
        mal.append(f"el corte deja {len(p80)} territorios en la propuesta: se piden ≥ {HUELLA_REAL_MIN_P80}, uno con exención de suelo y uno con K ≥ {HUELLA_REAL_K_MAXIMO}")
    mal += [f"HUELLA_REAL: {t} no está en las fichas de la propuesta" for t in HUELLA_REAL if t not in {f.get("t") for f in p80}]
    vistas: dict[str, list[str]] = {}
    for f in fichas:
        t = f.get("t")
        if len(str(f.get("motivo") or "").split()) < 3:
            mal.append(f"{t}: sin motivo")
        cmd = str(f.get("comando") or "")
        if "bateria_motor.py" not in cmd or str(t) not in cmd:
            mal.append(f"{t}: sin comando de reproducción que nombre la herramienta y el territorio")
        if f.get("sin_referencia"):
            if len(str(f["sin_referencia"]).split()) < 3:
                mal.append(f"{t}: `sin_referencia` sin motivo")
            continue
        for fase in _FASES_HUELLA:
            h = f.get(fase)
            if not _sha256_hex(h):
                mal.append(f"{t}: sin huella {fase}")
            else:
                vistas.setdefault(h, []).append(f"{t}.{fase}")
    mal += [f"huella duplicada {h[:12]}…: {', '.join(d)}" for h, d in sorted(vistas.items()) if len(d) > 1]
    costes = [(f.get("t"), (f.get("coste_s") or {}).get("competicion")) for f in en_p80]
    mal += [f"{t}: sin coste medido de la competición" for t, c in costes if not isinstance(c, (int, float))]
    por, total = presupuesto["por_territorio_s"], presupuesto["total_s"]
    mal += [f"{t}: la competición cuesta {c:g} s y el tope por territorio es {por:g} s" for t, c in costes
            if isinstance(c, (int, float)) and c > por]
    suma = sum(c for _, c in costes if isinstance(c, (int, float)))
    if suma > total:
        mal.append(f"la suma de costes medidos ({suma:g} s) supera el presupuesto total ({total:g} s)")
    p = PILAS["siguiente"]
    for clave in ("m04_igual_medido_en", "m05_m06_iguales_medidos_en", "m05_falla_cerrado_en"):
        mal += [f"pila siguiente, {clave}: {t} no está en la lista" for t in p[clave] if t not in ids]
    mal += [f"pila siguiente: {t} figura a la vez con M05 igual y con M05 que falla" for t in p["m05_m06_iguales_medidos_en"]
            if t in p["m05_falla_cerrado_en"]]
    return mal


def ficha_huella_real(t: str) -> dict | None:
    return next((f for f in HUELLA_REAL_FICHAS if f["t"] == t), None)


def huellas_de_contenido(t: str) -> dict:
    """sha256 del contenido de M04 (semillas), M05 (distritos) y M06 (composición CSV) de la caché de ``t`` (la que deja `motor`); un
    zip se compara por su primer miembro, no por sus bytes (llevan fecha). Falta un fichero: esa fase no consta."""
    cache = _cache(t)
    res: dict = {}
    for fase, patron in (("m04", "*_m04_semillas.geojson.zip"), ("m05", "*_m05_distritos_optimizados.geojson.zip"),
                         ("m06", "*_m06_composicion_distritos.csv")):
        f = next(iter(sorted(cache.glob(patron))), None)
        if f is None:
            continue
        h = hashlib.sha256()
        if f.suffix == ".zip":
            with zipfile.ZipFile(f) as z, z.open(next(n for n in z.namelist() if not n.endswith("/"))) as fh:
                for bloque in iter(lambda: fh.read(1 << 20), b""):
                    h.update(bloque)
        else:
            h.update(f.read_bytes())
        res[fase] = h.hexdigest()
    return res


def huella_referencia(args) -> int:
    """M-A3-09: compara las huellas de contenido que dejó `motor <t>` con las de su ficha de HUELLA_REAL_FICHAS (pila `lock`; con
    `--pila siguiente`, M04 y, si existen, M05 y M06). Sale 1 si alguna difiere o falta."""
    ficha = ficha_huella_real(args.territorio)
    if ficha is None or ficha.get("sin_referencia"):
        print(f"::error::BATERIA_SIN_HUELLA_DE_REFERENCIA {args.territorio}: no está en HUELLA_REAL_FICHAS con huella medida")
        return 2
    pila = PILAS[args.pila]
    obtenidas = huellas_de_contenido(args.territorio)
    # fases obligatorias (siempre) y las de «si corre» (solo si existen: en la pila siguiente M05 puede fallar cerrado, pero nunca salir distinto)
    fases = [*pila["fases"], *[f for f in pila["si_corre"] if f in obtenidas]]
    res = {f: {"esperada": ficha[f], "obtenida": obtenidas.get(f), "igual": obtenidas.get(f) == ficha[f]} for f in fases}
    print(json.dumps({"territorio": args.territorio, "pila": args.pila, "fases": res}, ensure_ascii=False))
    return 0 if all(v["igual"] for v in res.values()) else 1


def lista(args) -> int:
    todos = territorios()
    pedidos = args.territorios or todos
    desconocidos = [t for t in pedidos if t not in todos]
    if desconocidos:
        print(f"::error::BATERIA_TERRITORIO_DESCONOCIDO {' '.join(desconocidos)}")
        return 2
    con = getattr(args, "con_huella", False)  # M-A3-09: la matriz de P80 marca los territorios de la huella real (sin la bandera, igual que antes)
    print(json.dumps({"include": [{"t": t, "huella": t in HUELLA_REAL} if con else {"t": t} for t in pedidos]}))
    return 0


def huella(args) -> int:
    from ddd_motor2.competir import competir_territorio
    out = Path(args.out)
    t = args.territorio
    primera = json.loads((out / "competicion" / t / "RESUMEN.json").read_text(encoding="utf-8"))["territorios"][0]
    sombra = out / "_huella2"
    sombra.mkdir(parents=True, exist_ok=True)
    if not (sombra / "entradas").exists():
        (sombra / "entradas").symlink_to((out / "entradas").resolve(), target_is_directory=True)
    segunda = competir_territorio(t, sombra, args.cadenas, funcion=args.funcion)
    h1, h2 = primera.get("huella_resultado"), segunda.get("huella_resultado")
    res = {"territorio": t, "huella_1": h1, "huella_2": h2, "igual": bool(h1) and h1 == h2,
           "funcion": args.funcion, "cadenas": args.cadenas, "estado_2": segunda.get("estado")}
    (out / "competicion" / t / "HUELLA_REAL.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(res))
    return 0 if res["igual"] else 1


# --------------------------------------------------------------------------- indicadores frente al vigente (T-212)
def peor_que(g: dict, ref: dict) -> list[str]:
    """Causas por las que el plan `g` es peor que `ref` en el recuento BRUTO de distritos fuera de tolerancia (la del contrato).
    Es la vara que bloquea frente al vigente (Planificador, T-212); el desvío máximo va aparte (`aviso_desvio`) y no bloquea."""
    if g["fuera_tolerancia"] > ref["fuera_tolerancia"]:
        return [f"más distritos fuera de tolerancia ({g['fuera_tolerancia']} > {ref['fuera_tolerancia']})"]
    return []


def aviso_desvio(g: dict, ref: dict) -> list[str]:
    """Desvío máximo mayor que el de `ref` (informa; D8 puede cambiarlo por naturalidad dentro de la tolerancia)."""
    if g["desvio_max"] > ref["desvio_max"]:
        return [f"mayor desvío máximo ({g['desvio_max'] * 100:.2f} % > {ref['desvio_max'] * 100:.2f} %)"]
    return []


def _composicion_de(carpeta: Path) -> Path | None:
    return next(iter(sorted(carpeta.glob("*_m06_composicion_distritos.csv"))), None) if carpeta.is_dir() else None


def _forma(comp: Path, plan: dict, col: dict, grafo_dir: Path) -> dict:
    """Polsby-Popper medio y mínimo de los distritos (geometrías de la M01 de las entradas, EPSG:3035). Solo informa: si no
    se puede calcular, devuelve el motivo."""
    import tempfile
    from ddd_motor2 import naturalidad as nat, naturalidad_mapas as nm
    from ddd_motor2.adaptadores import leer_composicion
    try:
        import geopandas as gpd
        zips = sorted(grafo_dir.glob("*_m01_secciones_poblacion.geojson.zip"))
        if not zips:
            return {"pp_error": "sin M01 (geometrías) en las entradas"}
        with tempfile.TemporaryDirectory() as td, zipfile.ZipFile(zips[0]) as z:
            n = next(x for x in z.namelist() if x.endswith((".geojson", ".json")))
            z.extract(n, td)
            g = gpd.read_file(Path(td) / n)
        clave = next((c for c in (col["seccion"], "CUSEC_KEY", "CUSEC") if c in g.columns), None)
        if clave is None or g.crs is None:
            return {"pp_error": "la M01 no trae identificador de sección o CRS"}
        sec_u = {str(f[col["seccion"]]).strip(): str(f.get(col["unidad"]) or f[col["seccion"]]).strip()
                 for f in leer_composicion(comp, col)}
        g = g.assign(_d=[plan.get(sec_u.get(str(s).strip())) for s in g[clave]]).dropna(subset=["_d"]).to_crs(nm.CRS)
        f = nat.forma({str(d): geo for d, geo in g.dissolve(by="_d").geometry.items()})
        v = [x["polsby_popper"] for x in f.values() if x["polsby_popper"] is not None]
        return {"pp_medio": sum(v) / len(v), "pp_min": min(v)} if v else {"pp_error": "sin geometrías"}
    except Exception as exc:  # solo informa
        return {"pp_error": f"{type(exc).__name__}: {exc}"}


def recuento_contrato(nat, plan: dict) -> dict:
    """Fuera de tolerancia y desvío máximo como el contrato, el núcleo y el M04 (objetivo regional): el mismo recuento que
    el primer término de la clave D8 de la competición (Natural.fuera_regional, T-211). Por circunscripción solo informa."""
    from fractions import Fraction
    tol = nat.tol / nat.objetivo
    circ = [abs(Fraction(p) - o) / o for p, o in nat.desvios(plan).values()]
    reg = [abs(Fraction(p) - nat.objetivo) / nat.objetivo for p, _ in nat.desvios(plan).values()]
    return {"distritos": len(reg), "fuera_tolerancia": nat.fuera_regional(plan), "desvio_max": float(max(reg)),
            "fuera_tolerancia_circunscripcion": sum(1 for x in circ if x > tol), "desvio_max_circunscripcion": float(max(circ))}


def _indicadores_plan(comp: Path, cfg: dict, grafo: Path, referencia: Path | None, atributos: Path | None) -> dict:
    from ddd_motor2.adaptadores import columnas_de_contrato, problema_y_plan
    from ddd_motor2.naturalidad_clave import corte_km, natural_desde_m06, partidas
    from ddd_motor2.reglas import Criterio, Reglas, evaluar
    crit = Criterio()
    reglas = Reglas.desde_contrato(cfg, crit)
    problema, plan, _ = problema_y_plan(comp, grafo, cfg, referencia_nucleos=referencia, atributos_secciones=atributos,
                                        respaldo_municipio_cusec=crit.respaldo_municipio_cusec)
    nat = natural_desde_m06(problema, reglas, comp, grafo, cfg)
    r = {**recuento_contrato(nat, plan),
         "partidos_judiciales_partidos": partidas(plan, (nat.pj,)), "comarcas_partidas": partidas(plan, (nat.ca,)),
         "frontera_cortada_km": corte_km(plan, nat.largo), "valido_reglas_actuales": evaluar(problema, reglas, plan).valido}
    r.update(_forma(comp, plan, columnas_de_contrato(cfg), grafo.parent))
    return r


def _vigente_sobre(canonico: Path, vigente: Path, destino: Path, col: dict) -> Path:
    """Composición del canónico (con unidades, municipio y provincia) con el distrito de cada sección tomado del vigente."""
    with open(vigente, encoding="utf-8", newline="") as fh:
        v = {str(r["seccion"]).strip(): r["distrito"] for r in csv.DictReader(fh)}
    with open(canonico, encoding="utf-8", newline="") as fh:
        rd = csv.DictReader(fh)
        filas = list(rd)
        campos = rd.fieldnames
    sec = {str(f[col["seccion"]]).strip() for f in filas}
    if sec != set(v):
        raise ValueError(f"secciones distintas: {len(sec - set(v))} solo en el canónico, {len(set(v) - sec)} solo en el vigente")
    for f in filas:
        f[col["distrito"]] = v[str(f[col["seccion"]]).strip()]
    destino.mkdir(parents=True, exist_ok=True)
    out = destino / "vigente_m06_composicion_distritos.csv"
    with open(out, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)
    return out


def _vigente_de_la_competicion(carpeta: Path, d: dict, can: Path, pub: Path, col: dict) -> Path | None:
    """T-229: composición que escribió el generador `vigente` (piezas finas; la publicada, no la reparada) si el bloque
    «vigente» del COMPETICION.json viene del mismo fichero publicado (sha256) y reproduce su distrito en cada sección."""
    import hashlib
    bloque = d.get("vigente") or {}
    f = carpeta / "vigente" / can.name
    if not f.is_file() or bloque.get("sha256_origen") != hashlib.sha256(pub.read_bytes()).hexdigest():
        return None
    with open(pub, encoding="utf-8", newline="") as fh:
        v = {str(r["seccion"]).strip(): str(r["distrito"]).strip() for r in csv.DictReader(fh)}
    with open(f, encoding="utf-8", newline="") as fh:
        m = {str(r[col["seccion"]]).strip(): str(r[col["distrito"]]).strip() for r in csv.DictReader(fh)}
    return f if m == v else None


def indicadores_territorio(t: str, out: Path, *, cfg: dict | None = None, grafo: Path | None = None,
                           vigente: tuple[Path | None, str | None] | None = None) -> dict:
    """Indicadores del vigente, el canónico y el ganador de `t` (lee <out>/competicion/<t>/COMPETICION.json). Estado:
    OK | PEOR | UN_DISTRITO (el único plan posible; sin vigente se anota) | SIN_VIGENTE | NO_EVALUABLE (con motivo).
    Escribe INDICADORES.json y .md junto al COMPETICION.json. `cfg`, `grafo` y `vigente` se pueden inyectar (pruebas)."""
    from ddd_motor2.adaptadores import columnas_de_contrato
    out = Path(out)
    carpeta = out / "competicion" / t
    res: dict = {"territorio": t, "estado": "NO_EVALUABLE", "motivo": ""}
    try:
        cfg = cfg if cfg is not None else _cfg(t)
        grafo = grafo or next((out / "entradas" / t).glob("*_m03_grafo.json"))
        if vigente is not None:
            (pub, run), motivo_sin = vigente, "sin composición vigente publicada (datos/composicion)"
        else:
            from ddd_motor2.vigente import vigente_publicado
            v = vigente_publicado(t, raiz_motor(ROOT))
            pub, run, motivo_sin = v.ruta, v.run, f"sin composición vigente publicada: {v.motivo}"
        res.update(run_vigente=run, fichero_vigente=str(pub.relative_to(raiz_motor(ROOT))) if pub and pub.is_relative_to(raiz_motor(ROOT)) else (str(pub) if pub else None))
        d = json.loads((carpeta / "COMPETICION.json").read_text(encoding="utf-8"))
        cands = {c["id"]: c for c in d["candidatos"]}

        def donde(cid: str) -> tuple[Path, Path | None]:
            c = cands[cid]
            p = Path(c.get("composicion") or "")
            if not p.is_file():
                p = _composicion_de(carpeta / cid) or p
            if not p.is_file():
                raise FileNotFoundError(f"sin composición del candidato {cid}")
            # T-229: sin GeoJSON propio (el vigente se monta sobre las filas del canónico) valen los atributos del canónico
            return p, next(iter(sorted((carpeta / cid).glob("*_m06_secciones.geojson*"))), attrs_canonico)
        attrs_canonico = None
        can, attrs = donde(d["canonico"])
        attrs_canonico = attrs
        res["ganador"], res["canonico_id"] = d["ganador"], d["canonico"]
        try:  # comprobación 1: clave de elección del ganador frente a la del canónico (la calcula la competición)
            res["clave_frente_canonico"] = json.loads((carpeta / "RESUMEN.json").read_text(encoding="utf-8"))["territorios"][0].get("frente_al_canonico")
        except (OSError, ValueError, KeyError, IndexError):
            res["clave_frente_canonico"] = None
        res["canonico"] = _indicadores_plan(can, cfg, grafo, can, attrs)
        if d["ganador"] == d["canonico"]:
            gan = res["canonico"]
        else:
            comp_g, attrs_g = donde(d["ganador"])
            gan = _indicadores_plan(comp_g, cfg, grafo, can, attrs_g)
        res["ganador_indicadores"] = gan
        bloque = d.get("vigente") or {}
        if pub is None:
            k = int(((cfg.get("validation") or {}).get("expected_districts")) or 0)
            res["estado"], res["motivo"] = ("UN_DISTRITO", "un solo distrito: el único plan posible; sin composición vigente") \
                if k == 1 else ("SIN_VIGENTE", motivo_sin)
            if bloque.get("sha256_origen"):  # T-258: la competición juzgó un vigente que no es el publicado
                res["estado"], res["motivo"] = "NO_EVALUABLE", "la competición juzgó un vigente y no hay mapa publicado"
            return res
        if bloque:  # T-258: un único vigente; la competición y la comprobación 2 miden el mismo fichero publicado
            import hashlib
            if bloque.get("estado") == "VIGENTE_OTRO_SECCIONADO":  # T-224: sin vigente comparable, consta y no bloquea
                res["estado"], res["motivo"] = "SIN_VIGENTE", bloque.get("detalle") or "vigente excluido: otro seccionado"
                return res
            if bloque.get("sha256_origen") != hashlib.sha256(pub.read_bytes()).hexdigest():
                res["estado"], res["motivo"] = "NO_EVALUABLE", (
                    f"vigente distinto del publicado: la competición juzgó {bloque.get('origen') or bloque.get('estado')} "
                    f"(sha256 {str(bloque.get('sha256_origen'))[:12]}) y el visor publica {res['fichero_vigente']}")
                return res
        from ddd_motor2.adaptadores import ErrorDatos
        vig = _vigente_sobre(can, pub, carpeta / "vigente", columnas_de_contrato(cfg))
        try:
            res["vigente"] = _indicadores_plan(vig, cfg, grafo, can, attrs)
        except ErrorDatos as exc:  # T-229: el vigente reparte unidades M04 → el de la competición, con piezas finas
            fino = _vigente_de_la_competicion(carpeta, d, can, pub, columnas_de_contrato(cfg)) if "atomicidad" in str(exc) else None
            if fino is None:
                raise
            res["vigente"] = _indicadores_plan(fino, cfg, grafo, can, attrs)
            res["vigente_lectura"] = f"piezas finas de la competición ({exc})"
        causas = peor_que(gan, res["vigente"])
        res["estado"], res["motivo"] = ("PEOR", "; ".join(causas)) if causas else ("OK", "")
        res["aviso_desvio"] = aviso_desvio(gan, res["vigente"])
    except Exception as exc:
        res["estado"], res["motivo"] = "NO_EVALUABLE", f"{type(exc).__name__}: {exc}"
    return res


def _celda(v) -> str:
    return "—" if v is None else (f"{v:.2f}" if isinstance(v, float) else str(v))


def tabla_indicadores(r: dict) -> list[str]:
    clave = r.get("clave_frente_canonico")
    lin = [f"### {r['territorio']}",
           f"- Comprobación 1 · clave de elección frente al canónico: **{clave or 'sin dato'}** ("
           f"{'peor: NO' if clave == 'empeora' else ('sin dato en este paso; la puerta final usa el RESUMEN de la competición' if clave is None else 'no es peor')}).",
           f"- Comprobación 2 · distritos fuera de tolerancia (recuento bruto) frente al vigente: **{r['estado']}**"
           + (f" ({r['motivo']})" if r.get("motivo") else "") + ".",
           f"- Aviso (no bloquea) · desvío máximo frente al vigente: {'; '.join(r['aviso_desvio']) if r.get('aviso_desvio') else 'no es mayor'}.", "",
           f"Vigente: run {r.get('run_vigente') or '—'} · `{r.get('fichero_vigente') or 'sin composición'}`.", "",
           "| Plan | Fuera de tol. | Desvío máx. % | Part. judiciales | Comarcas | Frontera km | PP medio | PP mín. | Válido (reglas actuales) |",
           "|---|---|---|---|---|---|---|---|---|"]
    notas: list[str] = []
    for nombre, k in (("Vigente", "vigente"), (f"Canónico ({r.get('canonico_id', '')})", "canonico"),
                      (f"Ganador ({r.get('ganador', '')})", "ganador_indicadores")):
        x = r.get(k)
        if x is None:
            lin.append(f"| {nombre} | sin dato | | | | | | | |")
            continue
        pp = x.get("pp_medio"), x.get("pp_min")
        lin.append(f"| {nombre} | {x['fuera_tolerancia']} | {x['desvio_max'] * 100:.2f} | {x['partidos_judiciales_partidos']} | "
                   f"{x['comarcas_partidas']} | {_celda(x['frontera_cortada_km'])} | {_celda(pp[0] and round(pp[0], 3))} | "
                   f"{_celda(pp[1] and round(pp[1], 3))} | {x['valido_reglas_actuales']} |")
        if x.get("pp_error"):
            notas.append(f"Polsby-Popper de {nombre.split(' ')[0].lower()} no calculado: {x['pp_error']}")
    return lin + ([""] + notas if notas else [])


def escribir_indicadores(r: dict, out: Path) -> str:
    """INDICADORES.json y .md junto al COMPETICION.json del territorio; devuelve el markdown (resumen del paso)."""
    carpeta = Path(out) / "competicion" / r["territorio"]
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "INDICADORES.json").write_text(json.dumps(r, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md = "\n".join(tabla_indicadores(r)) + "\n"
    (carpeta / "INDICADORES.md").write_text(md, encoding="utf-8")
    return md


def indicadores(args) -> int:
    print(escribir_indicadores(indicadores_territorio(args.territorio, Path(args.out)), Path(args.out)))
    return 0  # el veredicto lo da `aceptacion`; aquí solo se deja constancia


def cadenas_de(carpeta: Path) -> dict | None:
    """Candidatos de un COMPETICION.json: el canónico, el vigente (T-217) y el exhaustivo no son cadenas; el resto sí.
    `vigente_compite`: el bloque «vigente» dice que compite Y está entre los candidatos (si no cuadran, `vigente_incoherente`);
    `vigente_excluido`: motivo por el que no compite (también si el COMPETICION.json no trae bloque «vigente»; None si compite)."""
    try:
        d = json.loads((carpeta / "COMPETICION.json").read_text(encoding="utf-8"))
        todos = d["candidatos"]
        info = d.get("vigente") or {}
        en_lista = any(c["id"] == "vigente" for c in todos)
        dice = bool(info.get("compite"))
        excluido = None
        if not info and not en_lista:
            excluido = "sin bloque «vigente» en COMPETICION.json (función A o competición anterior a T-217)"
        elif info and not dice and not en_lista:
            excluido = "; ".join(x for x in (info.get("estado") or "sin estado", info.get("detalle")) if x)
        cs = [c for c in todos if c["id"] not in (d["canonico"], "vigente") and c["generador"] not in ("exhaustivo", "exacto")]
        return {"candidatos": len(todos), "exhaustivo": any(c["generador"] == "exhaustivo" for c in todos), "cadenas": len(cs),
                "exacto": any(c["generador"] == "exacto" for c in todos),
                "vigente_compite": dice and en_lista, "vigente_incoherente": dice != en_lista, "vigente_excluido": excluido,
                "evaluables": sum(1 for c in cs if c["estado"] in ("VALIDO", "INVALIDO")),
                "fallos_generador": sum(1 for c in todos if c["estado"] == "FALLO_GENERADOR"),
                "no_evaluados": sorted(c["id"] for c in todos if c["estado"] not in ("VALIDO", "INVALIDO")),
                "invalidas_sin_motivo": sorted(c["id"] for c in cs if c["estado"] == "INVALIDO"
                                               and not (c.get("violaciones") or c.get("detalle")))}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def criterio_aceptacion(filas: list[dict], huellas: dict, esperados: list[str], cadenas: dict | None = None,
                       n_cadenas: int | None = None, vigentes: dict | None = None) -> dict:
    """Criterio T-194 sobre los resultados reales: sin red ni motor. `huellas` = {territorio: HUELLA_REAL.json};
    `cadenas` = {territorio: cadenas_de(...)}. T-181: sin cadena evaluable, con FALLO_GENERADOR, con candidatos sin evaluar,
    con un número de candidatos distinto de 1 + N (+1 si hay exhaustivo, +1 si compite el vigente, T-222) o con una cadena inválida sin motivo, no hay aceptación.
    T-212: `vigentes` = {territorio: INDICADORES.json}; PEOR que el vigente = NO; sin indicadores o NO_EVALUABLE
    = sin aceptación y constan por nombre (nunca verde por omisión); UN_DISTRITO sin vigente consta aparte y vale.
    T-224/T-258: SIN_VIGENTE (sin vigente comparable: otro seccionado o sin mapa publicado) consta con su motivo en
    «vigente_no_comparable» y no bloquea; un vigente de la competición distinto del publicado es NO_EVALUABLE."""
    cadenas = cadenas or {}
    vigentes = vigentes or {}
    est = {t: (vigentes.get(t) or {}).get("estado") for t in esperados}
    vig_peor = sorted(t for t in esperados if est[t] == "PEOR")
    vig_sin = sorted(t for t in esperados if est[t] not in ("OK", "PEOR", "UN_DISTRITO", "SIN_VIGENTE"))
    vig_no_comp = sorted(t for t in esperados if est[t] == "SIN_VIGENTE")  # T-224: consta con su motivo, no bloquea
    vig_un = sorted(t for t in esperados if est[t] == "UN_DISTRITO")
    vig_aviso = sorted(t for t in esperados if (vigentes.get(t) or {}).get("aviso_desvio"))
    por_t = {f["territorio"]: f for f in filas}
    faltan = [t for t in esperados if t not in por_t]
    no_validos = sorted(t for t in esperados if t in por_t and por_t[t].get("estado") != "VALIDO")
    peores = sorted(t for t in esperados if t in por_t and por_t[t].get("frente_al_canonico") == "empeora")
    def mal(c: dict) -> bool:
        esperado = None if n_cadenas is None else (1 + n_cadenas + (1 if c["exhaustivo"] else 0) + (1 if c.get("exacto") else 0)
                                                   + (1 if c.get("vigente_compite") else 0))
        return bool(not c["evaluables"] or c["fallos_generador"] or c["no_evaluados"] or c["invalidas_sin_motivo"]
                    or c.get("vigente_incoherente") or (esperado is not None and c["candidatos"] != esperado))
    sin_cadenas = sorted(t for t in esperados if not (cadenas.get(t) or {}).get("evaluables"))
    fallo_gen = sorted(t for t in esperados if (cadenas.get(t) or {}).get("fallos_generador"))
    incompletos = sorted(t for t in esperados if t in cadenas and cadenas[t] and mal(cadenas[t]) and t not in sin_cadenas + fallo_gen)
    h_pedidas = [t for t in HUELLA_REAL if t in esperados]
    h_mal = sorted(t for t in h_pedidas if not (huellas.get(t) or {}).get("igual"))
    por_huella: dict[str, list[str]] = {}  # M-A3-09: dos territorios distintos nunca dan la misma huella; si coincide (vacía, constante) no prueba nada
    for t in h_pedidas:
        if h := (huellas.get(t) or {}).get("huella_1"):
            por_huella.setdefault(h, []).append(t)
    h_dup = sorted(t for ts in por_huella.values() if len(ts) > 1 for t in ts)
    return {"esperados": len(esperados), "faltan": faltan, "no_validos": no_validos, "empeoran": peores,
            "sin_cadenas": sin_cadenas, "fallo_generador": fallo_gen, "candidatos_incompletos": incompletos,
            "vigente_excluido": {t: c["vigente_excluido"] for t in esperados if (c := cadenas.get(t)) and c.get("vigente_excluido")},
            "vigente_peor": vig_peor, "vigente_sin": vig_sin, "vigente_un_distrito": vig_un, "vigente_aviso_desvio": vig_aviso,
            "vigente_no_comparable": {t: (vigentes.get(t) or {}).get("motivo") or "" for t in vig_no_comp},
            "vigente_motivos": {t: (vigentes.get(t) or {}).get("motivo") or "sin INDICADORES.json" for t in vig_peor + vig_sin},
            "huella_real": {t: (huellas.get(t) or {}).get("huella_1") for t in h_pedidas}, "huella_real_mal": h_mal,
            "huella_real_duplicada": h_dup,
            "parcial": len(h_pedidas) < len(HUELLA_REAL),
            "aceptacion": bool(esperados) and not (faltan or no_validos or peores or h_mal or h_dup or sin_cadenas or fallo_gen or incompletos or vig_peor or vig_sin) and len(h_pedidas) == len(HUELLA_REAL)}


def aceptacion(args) -> int:
    from ddd_motor2.competir import escribir_resumen
    out = Path(args.out)
    filas, huellas = [], {}
    for f in sorted(out.rglob("RESUMEN.json")):
        if f.parent.parent.name == "competicion" and f.parent.name != "_huella2":
            filas.extend(json.loads(f.read_text(encoding="utf-8"))["territorios"])
    for f in sorted(out.rglob("HUELLA_REAL.json")):
        h = json.loads(f.read_text(encoding="utf-8"))
        huellas[h["territorio"]] = h
    esperados = args.territorios or territorios()
    vigentes = {}
    for f in sorted(out.rglob("INDICADORES.json")):
        if f.parent.parent.name == "competicion":
            i = json.loads(f.read_text(encoding="utf-8"))
            vigentes[i["territorio"]] = i
    filas = sorted({x["territorio"]: x for x in filas}.values(), key=lambda x: x["territorio"])
    tot = escribir_resumen(filas, out / "competicion") if filas else {}
    cadenas = {t: c for t in esperados if (c := cadenas_de(out / "competicion" / t)) is not None}
    res = criterio_aceptacion(filas, huellas, esperados, cadenas, args.cadenas, vigentes)
    res["totales"] = tot
    (out / "ACEPTACION.json").write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    fallos = bool(res["faltan"] or res["no_validos"] or res["empeoran"] or res["huella_real_mal"] or res["huella_real_duplicada"] or res["sin_cadenas"]
              or res["fallo_generador"] or res["candidatos_incompletos"] or res["vigente_peor"] or res["vigente_sin"]
              or not esperados)
    veredicto = "NO" if fallos else (f"PARCIAL (sin las {len(HUELLA_REAL)} huellas reales: no es aceptación)" if res["parcial"] else "SÍ")
    md = [f"# Aceptación del motor 2 · {veredicto}", "",
          f"- Territorios esperados: {res['esperados']}; faltan: {res['faltan'] or 'ninguno'}.",
          f"- No válidos: {res['no_validos'] or 'ninguno'}; peores que el canónico: {res['empeoran'] or 'ninguno'}.",
          f"- Sin ninguna cadena evaluable: {res['sin_cadenas'] or 'ninguno'}; con FALLO_GENERADOR: {res['fallo_generador'] or 'ninguno'}; "
          f"candidatos sin evaluar o fuera de 1 + N (+1 exhaustivo, +1 exacto, +1 vigente que compite): {res['candidatos_incompletos'] or 'ninguno'}.",
          f"- Vigente excluido de la competición (no cuenta como candidato): {', '.join(res['vigente_excluido']) or 'ninguno'}.",
          *[f"  - {t}: {m}" for t, m in res["vigente_excluido"].items()],
          f"- Comprobación 1 · clave de elección peor que la del canónico: {res['empeoran'] or 'ninguno'}.",
          f"- Comprobación 2 · más distritos fuera de tolerancia (recuento bruto) que el mapa vigente publicado: {res['vigente_peor'] or 'ninguno'}; sin vigente comparable (no cuentan como verde): "
          f"{res['vigente_sin'] or 'ninguno'}; un distrito sin composición vigente (único plan posible): {res['vigente_un_distrito'] or 'ninguno'}.",
          f"- Sin vigente comparable (T-224: otro seccionado, sin mapa publicado en el visor o el run publicado sin composición versionada; SIN_VIGENTE consta y NO bloquea la aceptación): {', '.join(res['vigente_no_comparable']) or 'ninguno'}.",
          *[f"  - {t}: {m}" for t, m in res["vigente_no_comparable"].items()],
          f"- Aviso (no bloquea) · desvío máximo mayor que el del vigente: {res['vigente_aviso_desvio'] or 'ninguno'}.",
          *[f"  - {t}: {m}" for t, m in res["vigente_motivos"].items()],
          f"- Huella real ({', '.join(HUELLA_REAL)}; dos ejecuciones iguales y distinta en cada territorio): "
          f"{'fallan ' + ', '.join(res['huella_real_mal']) if res['huella_real_mal'] else 'correcta'}; "
          f"huella repetida entre territorios: {res['huella_real_duplicada'] or 'ninguna'}; {res['huella_real']}."]
    if vigentes:
        md += ["", "## Frente al vigente (fuera de tolerancia · desvío máx. %)", "",
               "| Territorio | Estado | Vigente | Canónico | Ganador |", "|---|---|---|---|---|"]
        for t in esperados:
            i = vigentes.get(t) or {}
            c = lambda k: (f"{i[k]['fuera_tolerancia']} · {i[k]['desvio_max'] * 100:.2f}" if i.get(k) else "—")  # noqa: E731
            md.append(f"| {t} | {i.get('estado', 'sin INDICADORES.json')} | {c('vigente')} | {c('canonico')} | {c('ganador_indicadores')} |")
    (out / "ACEPTACION.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    return 1 if fallos else 0  # PARCIAL sale 0 (sin fallos) pero nunca cuenta como aceptación: `aceptacion` es false


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("nacionales")
    for nombre in ("entradas", "motor"):
        p = sub.add_parser(nombre)
        p.add_argument("territorios", nargs="*")
        p.add_argument("--todos", action="store_true")
        p.add_argument("--out", default=str(OUT))
        if nombre == "entradas":
            p.add_argument("--desde-r2", action="store_true", help="obsoleto (T-298): R2 es la vía por defecto")
            p.add_argument("--desde-fuente", action="store_true", help="solo diagnóstico local: reconstruye desde las fuentes, no desde R2")
            p.add_argument("--seccionado", default="shapefile", choices=("ogc", "shapefile"),
                           help="solo --desde-fuente. shapefile (por defecto): copia nacional verificada, sin red; ogc: OGC del INE (exige --permitir-red-ine)")
            p.add_argument("--permitir-red-ine", action="store_true",
                           help="solo diagnóstico local con --desde-fuente --seccionado ogc: permite ir al OGC del INE; la batería nunca lo usa")
        if nombre == "motor":
            p.add_argument("--m05", default="7.4.4", choices=sorted(M05_BASE))
    sub.add_parser("matriz").add_argument("--out", default=str(OUT))
    p = sub.add_parser("indicadores")
    p.add_argument("territorio")
    p.add_argument("--out", default=str(OUT))
    p = sub.add_parser("archivar-p10")
    p.add_argument("territorio")
    p.add_argument("--paquete", required=True)
    p.add_argument("--run", default="")
    p.add_argument("--out", default=str(OUT))
    p = sub.add_parser("lista")
    p.add_argument("territorios", nargs="*")
    p.add_argument("--con-huella", action="store_true", help="marca en cada fila si el territorio es de la huella real (M-A3-09)")
    p = sub.add_parser("huella")
    p.add_argument("territorio")
    p.add_argument("--out", default=str(OUT))
    p.add_argument("--funcion", default="D8")
    p.add_argument("--cadenas", type=int, default=10)
    p = sub.add_parser("huella-referencia")
    p.add_argument("territorio")
    p.add_argument("--pila", choices=sorted(PILAS), default="lock")
    p = sub.add_parser("aceptacion")
    p.add_argument("--cadenas", type=int, default=10)
    p.add_argument("territorios", nargs="*")
    p.add_argument("--out", default=str(OUT))
    a = ap.parse_args(argv)
    return {"lista": lista, "huella": huella, "huella-referencia": huella_referencia, "indicadores": indicadores, "aceptacion": aceptacion, "nacionales": nacionales, "archivar-p10": archivar_p10, "entradas": entradas, "motor": motor, "matriz": matriz}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
