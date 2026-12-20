#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Publicador de la doble vuelta de los territorios del Congreso para la V4: baja de R2 el resultado de P75, lo verifica y lo deja en el sitio (T-409/T-418).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.11.0 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS: 1.11.0 (M-A6-01): cada `distritos.geojson` simplificado pasa por la puerta geométrica `validar_geojson_publico` SOLO COMO AVISO: `publicar` imprime por la
  salida de error líneas `::warning::` con lo que encuentra (polígonos inválidos, solape por encima de la línea base medida) y una línea de resumen, y no cambia
  nada más: ni lo que se escribe, ni el INDEX.json, ni la salida estándar, ni se bloquea la publicación. Cualquier fallo de la puerta (shapely ausente, excepción) es otro aviso.
  Hoy la versión simplificada tiene 84 de 407 polígonos inválidos y 674 pares solapados (14,5 km², H-A6-04): endurecer el aviso a fallo exige antes la simplificación que
  conserva la topología (M-A6-08) y la decisión de quien manda sobre la publicación existente.
ANTERIOR: archivo/legacy/herramientas/publicar_doble_vuelta_v1.10.0_20261218.py
CAMBIOS: 1.10.0 (T-785, decisión del propietario 11-12, opción A): la entrada AUT lleva `excepcion` {tipo: `sin_cuadre_oficial`, referencia: motivo} cuando el MANIFEST de la elección declara `cuadre.sin_cuadre_oficial` {motivo}; se publica marcada con su hueco, sin relajar D-17. FALLA CERRADO (`EXCEPCION_INVALIDA`) si el motivo falta o no es texto. Si hay también `excepcion_cera`, gana `sin_cuadre_oficial`.
CAMBIOS: 1.9.2 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR (1.10.0): archivo/legacy/herramientas/publicar_doble_vuelta_v1.9.2_20261212.py
CAMBIOS: 1.9.1 (T-742c): un fijado `autonomicas` con `intermedio: true` (informe parcial, p. ej. 17/19) NO se publica ni se promueve: `publicar_aut` y `_promover_ambito` fallan con `PIN_INTERMEDIO` antes de leer R2. Sirve para fijar el sha256 vivo (y no bloquear al P75) sin que una P40 lo publique.
  1.9.0 (T-736): la entrada AUT del INDEX lleva `excepcion` {tipo: `cera_sin_evidencia`, referencia} cuando el MANIFEST de la elección trae `cuadre.excepcion_cera` válida (decisión del propietario: CERA aceptado sin la evidencia D-274); sin ella, la clave se omite. Una excepción mal formada falla cerrado (`EXCEPCION_INVALIDA`). El visor la muestra como aviso.
  1.8.3 (T-692): `SIN_BLOQUES` (la tabla de bloques no trae filas de la elección; la aparta la P75 1.4.3) entra en ESTADOS_APARTADA: se salta con aviso y las demás se publican (antes: INFORME_INCOMPLETO / APARTADA_EN_ESTADO_DESCONOCIDO).
  1.8.2 (T-682c): `_promover_ambito` (P40) aplica también `_sin_publicar_si_apartada`: una fila con `apartada_en` no se copia a `mapas/` aunque diga OK y traiga `clave_r2` (simetría con `publicar_aut`; informe antiguo o editado a mano).
  1.8.1 (T-682b): defensa en profundidad: una fila con `apartada_en` se trata como apartada (no publicable: se salta con `::warning` y va a `sin_doble_vuelta`) aunque diga OK y traiga `clave_r2`; si su `apartada_en` no es un estado apartado o no trae motivo, INFORME_INCOMPLETO.
  1.8.0 (T-682, D-266/D-270): una comunidad APARTADA por la P75 (`CUADRE_NO_OK`, `DATOS_ILEGIBLES`, `SIN_ELECCION_VIGENTE`, `COBERTURA_BAJA`, `DISTRITOS_NO_CASAN`,
  `SIN_CSV_M07`, `VARIOS_CSV_M07`, `VOTOS_DE_OTRO_MAPA`; con motivo y sin ZIP) ya no rechaza todo el informe: se salta con `::warning` y su motivo en `sin_doble_vuelta`, y se publican
  las OK. Un fallo de infraestructura, un estado desconocido o una apartada sin motivo siguen rechazando todo.
  1.7.0 (T-676): FALLA CERRADO también si el MANIFEST de la comunidad no trae `cuadre.ok` (o `cuadre.exacto`) verdadero (`CUADRE_NO_OK`): ninguna comunidad con el cuadre D-17 roto se publica, aunque la P75 la dé por OK. Mismo criterio que `p75_doble_vuelta_r2.votos_aut`.
  1.6.0 (T-649, D-259): el INDEX lleva `procedencia` (oficial | secundaria | archivo) en cada entrada AUT, leída del MANIFEST, y sustituye al `oficial` bool de la 1.5.0; FALLA CERRADO (`PROCEDENCIA_AUSENTE`) si un AUT no la trae válida.
  1.5.0 (T-646): cada entrada AUT del INDEX lleva `oficial` (bool) copiado de `fuentes.fuente.oficial` del MANIFEST de la comunidad
  (datos/resultados/doble_vuelta_autonomicas/<aut>/<AAAAMM>/MANIFEST.json); sin MANIFEST único o sin bool, la clave se omite (el visor avisa solo con `oficial` explícitamente false).
  1.4.0 (T-582, diseño T-535): `promover --comprobar` hace toda la validación de `promover` (informe fijado y su sha256, run, ZIP OK
  con su sha256) sin escribir nada en R2; P40 lo corre ANTES de desplegar, para que un `INFORME_SHA256_DISTINTO` (caso del 26-11) pare
  antes de tocar lo público. Sin `--comprobar`, idéntico a la 1.3.0.
  1.3.0 (T-443, D-198: `mapas/` solo lo escribe la publicación): (a) subcomando `promover` (P40, tras el despliegue): del fijado (nac y
  `autonomicas`) copia cada ZIP OK a `mapas/…/<territorio>/doble-vuelta.zip` (rutas_r2.ruta_mapa) y el informe a `mapas/…/informe-doble-vuelta.json`
  (rutas_r2.ruta_informe_doble_vuelta) TAL CUAL (mismos bytes y sha256, metadatos `sha256` y `run`), solo si en `mapas/` falta o tiene otro sha256;
  tras subir vuelve a bajar el objeto y exige el sha256; rehace el `manifiesto.json` de cada carpeta tocada (conserva las entradas de otros ficheros).
  No reescribe el fijado. (b) Lector: prueba primero la clave de `mapas/` y, si falta o su sha256 no es el del informe fijado (aún no promovido), la
  clave fijada (`interno/` y su `_anterior`), con la verificación de siempre.
  1.2.0 (T-443, D-188): transición al árbol nuevo de R2. El fijado admite `informe_clave_anterior` y cada fila del informe `clave_r2_anterior`
  (ruta vieja): se prueba solo si falta el objeto de la clave principal; sha256 distinto sigue rechazando. Sin ellos, todo igual que en 1.1.0.
  1.1.0 (T-427): los `aut` con su autonómica vigente. El fijado admite `autonomicas` (run_p75, informe_clave, informe_sha256 del P75 de los aut,
  `doble_vuelta/autonomicas/<run>/INFORME.json`); sin él, todo igual que en 1.0.1. Con él: informe con su sha256 y `eleccion = autonomicas`; cada fila
  `autNN` una vez; OK (ZIP con su sha256, mismas comprobaciones que un nac), o declarada sin doble vuelta (`NO_APLICA`, `SIN_VOTOS_AUTONOMICOS` o apartada por la P75, T-682) con
  su motivo en `sin_doble_vuelta` del INDEX; cualquier otro estado, o ningún OK, rechaza todo (nada se escribe). Las entradas aut llevan `ambito`
  AUT, `eleccion`, `clave_visor` (id del visor), `aproximado_en_distrito` y `nivel`, sin geometría (el visor pinta el M08 del registro). Esquema 1.1
  (`ambito` en todas las entradas; los nac, idénticos).
  1.0.1: T-422, ids de distrito normalizados a entero (M07 puede escribir «0.0»/espacios) y diagnóstico por territorio, fichero, línea y valor exacto. 1.0.0: fichero nuevo (con la geometría: decisión del Planificador, opción A).
MOTIVO: D-172/D-178: el mapa V4 muestra la doble vuelta de los 52 nac sin regenerar; P75 la calcula y la archiva en R2 (objetos con run e intento);
  P40 la baja al construir el sitio, con el mismo patrón que los GeoJSON M06 (bajar de origen y verificar sha256), sin datos en git.
QUÉ HACE: lee `motor/configuracion/doble_vuelta_publicada.json` (el run de P75 FIJADO en el repo: elección, `run_p75`, clave y sha256 del INFORME.json). Sin ese fichero no
  hace nada (sale 0). Con él: (1) baja el INFORME.json de R2 y exige su sha256; exige 52/52 OK (todos los del informe, sin excepciones); (2) por territorio baja el ZIP
  de `clave_r2` y exige el `sha256_salida` del informe; (3) lee `doble_vuelta.csv` y `detalle.csv`, exige distritos 0..K-1 sin huecos y los pasa a públicos 1..K
  (numeracion_publica.numero_publico; el interno no se toca); (4) añade el escenario `primero` (la candidatura con más votos en primera vuelta, derivada del detalle de dv_base;
  empate → orden alfabético y `empate=true`) y exige que coincida con los votos de dv_base; (5) escribe en el destino (`<sitio>/v4/mapa/datos/`):
  `INDEX.json` (cabecera: elección, run de P75, sha256 del informe, bloques y alias, y por territorio id, nombre, etiqueta, distritos y sha256 de cada fichero) y, por territorio
  `nacNN`, `resultados_doble_vuelta.csv` (14 columnas), `detalle.csv` (7) y `distritos.geojson`, UTF-8, coma, punto decimal. Todo se valida en memoria antes de escribir nada: o 52/52 o nada.
  GEOMETRÍA (opción A): reutiliza el GeoJSON de distritos que P40 ya materializa en `<sitio>/datos/<nacNN>/distritos.geojson` (derivado del M06 con sha256, EPSG:4326, propiedad `distrito`
  1..K) y comprueba su sha256 contra `<sitio>/datos/INDEX.json`; lo SIMPLIFICA con Douglas-Peucker por anillo (tolerancia fija `TOLERANCIA_GRADOS` = 0,0005° ≈ 55 m, coordenadas a
  5 decimales; sin topología compartida: entre distritos vecinos puede quedar un hueco o solape de hasta la tolerancia, invisible a la escala del mapa), deja solo `district_id` (entero
  público 1..K) y exige que los distritos de la geometría sean EXACTAMENTE los del CSV (ni uno sin geometría ni uno sin dato). En INDEX.json: `geometria` (ruta, sha256, sha256_origen).
  PUERTA GEOMÉTRICA (M-A6-01, solo aviso): sobre cada geometría simplificada corre `validar_geojson_publico.validar_geojson` (propiedad `district_id`, K = distritos del CSV) y avisa; no bloquea.
USO: python motor/herramientas/publicar_doble_vuelta.py promover [--fijado F]   (P40, después del despliegue)
     python motor/herramientas/publicar_doble_vuelta.py promover --comprobar      (P40, antes del despliegue: valida sin escribir)
     python motor/herramientas/publicar_doble_vuelta.py --sitio /tmp/site-candidate --destino /tmp/site-candidate/v4/mapa/datos [--fecha AAAA-MM-DD] [--fijado motor/configuracion/doble_vuelta_publicada.json]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
import sys as _sys_t754  # noqa: E402
from pathlib import Path as _Path_t754  # noqa: E402
if str(_Path_t754(__file__).resolve().parents[1]) not in _sys_t754.path:  # T-754: los paquetes viven en motor/
    _sys_t754.path.insert(0, str(_Path_t754(__file__).resolve().parents[1]))
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fuente_r2  # noqa: E402
import rutas_r2  # noqa: E402
from numeracion_publica import numero_publico  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
FIJADO = Path("motor/configuracion/doble_vuelta_publicada.json")
PUBLICACIONES = Path("orchestracion/publicaciones_visor.json")
ESCENARIOS = ("dv_base", "dv_A", "dv_B")
COLUMNAS = ["district_id", "escenario", "vuelta_decisiva", "candidatura_ganadora", "bloque_ganador", "votos_1v", "cuota_1v",
            "finalista_a", "finalista_b", "votos_a_2v", "votos_b_2v", "cuota_ganador_2v", "votos_abstencion", "empate"]
COLUMNAS_DETALLE = ["district_id", "escenario", "candidatura", "partido", "bloque", "votos_1v", "votos_candidatura"]
AVISO = "Simulación sin valor oficial"
MAX_DESCOMPRIMIDO = 64 * 1024 * 1024  # un CSV de un territorio pesa ≈ 0,5 MB: más de 64 MB descomprimidos es un ZIP anómalo
ESPERADOS = 52  # territorios del Congreso (nac): el informe fijado debe traerlos todos
TERRITORIO = re.compile(r"^nac\d{2}$")
TERRITORIO_AUT = re.compile(r"^aut\d{2}$")
ESTADOS_APARTADA = ("CUADRE_NO_OK", "DATOS_ILEGIBLES", "SIN_ELECCION_VIGENTE", "COBERTURA_BAJA", "DISTRITOS_NO_CASAN", "SIN_CSV_M07", "VARIOS_CSV_M07",
                    "VOTOS_DE_OTRO_MAPA", "SIN_BLOQUES")  # T-682: apartadas por la P75 (p75_doble_vuelta_r2.APARTADAS menos SIN_VOTOS_AUTONOMICOS, que ya era declarada)
ESTADOS_SIN_DV = ("NO_APLICA", "SIN_VOTOS_AUTONOMICOS", *ESTADOS_APARTADA)  # declarados con motivo: se publican como «sin doble vuelta», nunca en silencio
TOLERANCIA_GRADOS = 0.0005  # Douglas-Peucker; ≈ 55 m en latitudes españolas
DECIMALES = 5  # ≈ 1 m
PREFIJO_ETIQUETA = "Congreso "


class DobleVueltaError(Exception):
    """Fallo de verificación con causa en el mensaje (`CODIGO: detalle`)."""


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _csv(filas: list[dict], columnas: list[str]) -> bytes:
    b = io.StringIO()
    w = csv.DictWriter(b, fieldnames=columnas, lineterminator="\n")
    w.writeheader()
    w.writerows(filas)
    return b.getvalue().encode("utf-8")


def _leer(datos: bytes, columnas: list[str], nombre: str) -> list[dict]:
    filas = list(csv.DictReader(io.StringIO(datos.decode("utf-8"))))
    if not filas or any(c not in filas[0] for c in columnas):
        raise DobleVueltaError(f"CSV_INVALIDO: {nombre} sin filas o sin las columnas {columnas}")
    return filas


def _publicada(cp, bucket: str, clave: str | None, esperado: str) -> bytes | None:
    """Copia promovida en `mapas/` (D-198) si existe y trae el sha256 fijado; si falta o es otra (fijado aún sin promover), None."""
    if not clave:
        return None
    with tempfile.TemporaryDirectory() as td:
        dest = Path(td) / "objeto"
        try:
            cp(f"s3://{bucket}/{clave}", str(dest))
        except Exception:  # noqa: BLE001 - sin objeto en mapas/: se lee la clave fijada
            return None
        datos = dest.read_bytes()
    return datos if sha256_bytes(datos) == esperado else None


def _clave_mapa(t: str, eleccion: str | None) -> str | None:
    try:
        return rutas_r2.ruta_mapa(t, "doble-vuelta.zip", eleccion)
    except rutas_r2.RutaInvalida:
        return None


def _clave_informe(ambito: str, eleccion: str | None) -> str | None:
    try:
        return rutas_r2.ruta_informe_doble_vuelta(ambito, eleccion)
    except rutas_r2.RutaInvalida:
        return None


def _bajar(cp, bucket: str, clave, esperado: str, codigo: str, publicada: str | None = None) -> bytes:
    """`clave`: una clave o la lista de `fuente_r2.claves` (nueva y, de respaldo si falta el objeto, la vieja; T-443). `publicada`: la clave de
    `mapas/`, que se prueba antes y solo se usa si trae el sha256 esperado (T-443, D-198)."""
    datos = _publicada(cp, bucket, publicada, esperado)
    if datos is not None:
        return datos
    lista = [clave] if isinstance(clave, str) else list(clave)
    with tempfile.TemporaryDirectory() as td:
        dest = Path(td) / "objeto"
        try:
            clave = fuente_r2.cp_primera(cp, bucket, lista, str(dest))
        except Exception as exc:  # noqa: BLE001 - clave ausente o R2 no disponible
            raise DobleVueltaError(f"CLAVE_AUSENTE: {' ni '.join(lista)} ({exc})") from exc
        datos = dest.read_bytes()
    real = sha256_bytes(datos)
    if real != esperado:
        raise DobleVueltaError(f"{codigo}: {clave} sha256 {real} != {esperado}")
    return datos


def _extraer(zip_bytes: bytes, nombres: tuple[str, ...]) -> dict[str, bytes]:
    out = {}
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        presentes = {i.filename: i for i in z.infolist()}
        for n in nombres:  # solo nombres exactos: nada de rutas del ZIP (zip-slip)
            if n not in presentes or presentes[n].is_dir():
                raise DobleVueltaError(f"ZIP_INCOMPLETO: falta {n}")
            if presentes[n].file_size > MAX_DESCOMPRIMIDO:
                raise DobleVueltaError(f"ZIP_DEMASIADO_GRANDE: {n} descomprime {presentes[n].file_size} B (tope {MAX_DESCOMPRIMIDO})")
            out[n] = z.read(presentes[n])
    return out


def _primero(detalle_base: list[dict], res_base: dict[str, dict]) -> tuple[list[dict], list[dict]]:
    """Escenario `primero` desde el detalle de dv_base: el máximo de votos_1v por distrito (empate: alfabético, `empate=true`)."""
    por_distrito: dict[str, list[dict]] = {}
    for d in detalle_base:
        por_distrito.setdefault(d["district_id"], []).append(d)
    filas = []
    for dist in sorted(por_distrito, key=int):
        cand = sorted(por_distrito[dist], key=lambda d: (-int(d["votos_1v"]), d["partido"]))
        total = sum(int(d["votos_1v"]) for d in cand)
        top = cand[0]
        if int(top["votos_1v"]) != int(res_base[dist]["votos_1v"]):
            raise DobleVueltaError(f"PRIMERO_INCOHERENTE: distrito {dist}: {top['votos_1v']} != votos_1v de dv_base {res_base[dist]['votos_1v']}")
        empate = len(cand) > 1 and int(cand[1]["votos_1v"]) == int(top["votos_1v"])
        filas.append({"district_id": dist, "escenario": "primero", "vuelta_decisiva": "1", "candidatura_ganadora": top["partido"],
                      "bloque_ganador": top["bloque"], "votos_1v": top["votos_1v"], "cuota_1v": f"{int(top['votos_1v']) / total:.6f}",
                      "finalista_a": "", "finalista_b": "", "votos_a_2v": "", "votos_b_2v": "", "cuota_ganador_2v": "",
                      "votos_abstencion": "0", "empate": "true" if empate else "false"})
    det = [{**d, "escenario": "primero"} for d in detalle_base]
    return filas, det


def _publico(filas: list[dict]) -> list[dict]:
    return [{**f, "district_id": str(numero_publico(int(f["district_id"])))} for f in filas]


_ID_ENTERO = re.compile(r"^\+?(\d+)(?:\.0+)?$")


def _normalizar_ids(t: str, filas: list[dict], fichero: str) -> list[dict]:
    """Normaliza `district_id` a entero interno canónico («0», « 1 », «2.0», «02» → «0», «1», «2», «2»; T-422). M07 puede escribir el id
    como real (pandas, «0.0») o con espacios. Solo se admiten enteros no negativos con esa forma: lo demás se rechaza con los
    valores concretos (`ID_FUERA_DE_RANGO: <territorio>/<fichero>: ...`), sin adivinar."""
    malos: list[tuple[int, str]] = []  # (nº de línea en el fichero, repr exacto)
    out = []
    for n, r in enumerate(filas, start=2):  # la línea 1 es la cabecera
        m = _ID_ENTERO.match(str(r["district_id"]).strip())
        if m is None:
            malos.append((n, repr(r["district_id"])))
            continue
        out.append({**r, "district_id": str(int(m.group(1)))})
    if malos:
        ej = ", ".join(f"línea {n}: {v}" for n, v in malos[:6])
        raise DobleVueltaError(f"ID_FUERA_DE_RANGO: {t}/{fichero}: district_id no numérico en {len(malos)} de {len(filas)} filas "
                               f"({ej}); se rechaza (no se excluye en silencio: votos sin distrito no son un distrito); se admiten enteros ('0', '2.0', ' 1 ')")
    return out


def procesar_territorio(fila_informe: dict, zip_bytes: bytes) -> tuple[bytes, bytes, int]:
    """(resultados.csv, detalle.csv, K) públicos y validados de un territorio."""
    t = fila_informe["territorio"]
    f = _extraer(zip_bytes, ("doble_vuelta.csv", "detalle.csv"))
    res = _leer(f["doble_vuelta.csv"], COLUMNAS, f"{t}/doble_vuelta.csv")
    det = _leer(f["detalle.csv"], COLUMNAS_DETALLE, f"{t}/detalle.csv")
    res, det = _normalizar_ids(t, res, "doble_vuelta.csv"), _normalizar_ids(t, det, "detalle.csv")
    ids = sorted({int(r["district_id"]) for r in res})
    k = len(ids)
    if ids != list(range(k)):
        raise DobleVueltaError(f"ID_FUERA_DE_RANGO: {t}: los distritos internos deben ser 0..K-1 sin huecos, son {ids[:6]}…")
    for esc in ESCENARIOS:
        n = {r["district_id"] for r in res if r["escenario"] == esc}
        if len(n) != k:
            raise DobleVueltaError(f"ESCENARIO_INCOMPLETO: {t}: {esc} tiene {len(n)} de {k} distritos")
    desconocidos = {r["escenario"] for r in res} - set(ESCENARIOS)
    if desconocidos:
        raise DobleVueltaError(f"ESCENARIO_DESCONOCIDO: {t}: {sorted(desconocidos)}")
    base = {r["district_id"]: r for r in res if r["escenario"] == "dv_base"}
    det_base = [d for d in det if d["escenario"] == "dv_base"]
    p_res, p_det = _primero(det_base, base)
    faltan = sorted(set(base) - {r["district_id"] for r in p_res}, key=int)
    if faltan:  # un distrito sin votos por partido en dv_base se quedaría sin fila `primero`
        raise DobleVueltaError(f"PRIMERO_INCOMPLETO: {t}: sin detalle de dv_base en los distritos {faltan[:8]}")
    todas = sorted(res + p_res, key=lambda r: (int(r["district_id"]), (*ESCENARIOS, "primero").index(r["escenario"])))
    todo_det = sorted(det + p_det, key=lambda d: (int(d["district_id"]), (*ESCENARIOS, "primero").index(d["escenario"])))
    return _csv(_publico(todas), COLUMNAS), _csv(_publico(todo_det), COLUMNAS_DETALLE), k


def _dist_punto_segmento(p, a, b) -> float:
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return ((px - ax) ** 2 + (py - ay) ** 2) ** 0.5
    u = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return ((px - (ax + u * dx)) ** 2 + (py - (ay + u * dy)) ** 2) ** 0.5


def douglas_peucker(puntos: list, tol: float) -> list:
    """Douglas-Peucker iterativo (sin recursión: los anillos tienen decenas de miles de puntos); conserva siempre el primero y el último."""
    n = len(puntos)
    if n < 3:
        return list(puntos)
    mantener = [False] * n
    mantener[0] = mantener[-1] = True
    pila = [(0, n - 1)]
    while pila:
        i, j = pila.pop()
        maxd, k = 0.0, -1
        for m in range(i + 1, j):
            d = _dist_punto_segmento(puntos[m], puntos[i], puntos[j])
            if d > maxd:
                maxd, k = d, m
        if k != -1 and maxd > tol:
            mantener[k] = True
            pila.append((i, k))
            pila.append((k, j))
    return [p for p, m in zip(puntos, mantener) if m]


def _anillo(anillo: list) -> list:
    pts = []
    for x, y, *_ in anillo:
        q = [round(x, DECIMALES), round(y, DECIMALES)]
        if not pts or pts[-1] != q:
            pts.append(q)
    s = douglas_peucker(pts, TOLERANCIA_GRADOS)
    if len(s) >= 4 and s[0] == s[-1]:
        return s
    return pts if len(pts) >= 4 and pts[0] == pts[-1] else anillo  # anillo minúsculo: se conserva tal cual (nunca se pierde un distrito)


def _geometria(g: dict) -> dict:
    if g.get("type") == "Polygon":
        return {"type": "Polygon", "coordinates": [_anillo(a) for a in g["coordinates"]]}
    if g.get("type") == "MultiPolygon":
        return {"type": "MultiPolygon", "coordinates": [[_anillo(a) for a in poli] for poli in g["coordinates"]]}
    raise DobleVueltaError(f"GEOMETRIA_NO_SOPORTADA: {g.get('type')}")


def procesar_geometria(t: str, geojson: bytes, ids_datos: set[int]) -> bytes:
    """GeoJSON público del territorio (`distrito` 1..K) → simplificado con solo `district_id`; sus distritos deben ser exactamente los del CSV."""
    gj = json.loads(geojson.decode("utf-8"))
    feats, vistos = [], []
    for f in gj["features"]:
        n = int(f["properties"]["distrito"])
        if not f.get("geometry") or not f["geometry"].get("coordinates"):
            raise DobleVueltaError(f"DATO_SIN_GEOMETRIA: {t} distrito {n} sin geometría")
        vistos.append(n)
        feats.append({"type": "Feature", "properties": {"district_id": n}, "geometry": _geometria(f["geometry"])})
    if len(set(vistos)) != len(vistos):
        raise DobleVueltaError(f"GEOMETRIA_DUPLICADA: {t} repite distritos")
    sin_geom, sin_dato = sorted(ids_datos - set(vistos)), sorted(set(vistos) - ids_datos)
    if sin_geom:
        raise DobleVueltaError(f"DATO_SIN_GEOMETRIA: {t} distritos con dato y sin geometría: {sin_geom[:8]}")
    if sin_dato:
        raise DobleVueltaError(f"GEOMETRIA_SIN_DATO: {t} distritos con geometría y sin dato: {sin_dato[:8]}")
    feats.sort(key=lambda f: f["properties"]["district_id"])
    return (json.dumps({"type": "FeatureCollection", "features": feats}, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def _puerta_geometrica(geo: bytes, k: int) -> dict:
    """M-A6-01: resultado de la puerta geométrica sobre el GeoJSON simplificado de un territorio. SOLO AVISO: nunca lanza ni bloquea."""
    try:
        import validar_geojson_publico as vgp
        return vgp.validar_geojson(geo, k, propiedad_id="district_id", exigir_shapely=False)
    except Exception as exc:  # noqa: BLE001 - la puerta no puede romper la publicación existente
        return {"ok": True, "errores": [], "avisos": [f"puerta geométrica no ejecutada ({type(exc).__name__}: {exc})"], "invalidos": [],
                "solapes": None, "shapely": None}


def _avisar_geometria(resultados: dict[str, dict]) -> None:
    """M-A6-01: `::warning::` (salida de error) por cada problema que la puerta ve en la geometría simplificada y una línea de resumen."""
    con_problemas = [t for t, r in sorted(resultados.items()) if r["errores"]]
    for t in con_problemas:
        for m in resultados[t]["errores"]:
            print(f"::warning::[doble_vuelta] {t}: geometría simplificada: {m}", file=sys.stderr)
    otros = sorted({m for r in resultados.values() for m in r["avisos"] if m.startswith(("shapely", "puerta geométrica no ejecutada"))})
    for m in otros:
        print(f"::warning::[doble_vuelta] {m}", file=sys.stderr)
    inval = sum(len(r["invalidos"]) for r in resultados.values())
    pares = sum((r["solapes"] or {}).get("pares", 0) for r in resultados.values())
    print(f"[doble_vuelta] puerta geométrica (solo aviso): {len(con_problemas)} de {len(resultados)} territorios con problemas, "
          f"{inval} polígonos inválidos, {pares} pares de distritos solapados", file=sys.stderr)


def nombres(root: Path) -> dict[str, tuple[str, str]]:
    """id → (nombre, etiqueta) del registro del visor (territory_label; el nombre sin el prefijo «Congreso »)."""
    out = {}
    for p in json.loads((raiz_motor(root) / PUBLICACIONES).read_text(encoding="utf-8"))["products"]:
        if p.get("kind") == "canonical_m08" and p.get("territory_label"):
            e = str(p["territory_label"])
            out[p["territory_id"]] = (e[len(PREFIJO_ETIQUETA):] if e.startswith(PREFIJO_ETIQUETA) else e, e)
    return out


def _id_visor(t: str) -> str:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from ddd_core import territorio_ids
    return territorio_ids.id_legacy(t)


PROCEDENCIAS = ("oficial", "secundaria", "archivo")


def _manifest_aut(root: Path | None, t: str, eleccion: str | None) -> tuple[dict, Path]:
    """MANIFEST de la comunidad (datos/resultados/doble_vuelta_autonomicas/<aut>/<AAAAMM>/MANIFEST.json). FALLA CERRADO (`PROCEDENCIA_AUSENTE`)
    sin raíz, sin MANIFEST único o ilegible."""
    base = None if root is None else root / "datos" / "resultados" / "doble_vuelta_autonomicas" / t
    if base is None:
        raise DobleVueltaError(f"PROCEDENCIA_AUSENTE: {t} sin raíz del repositorio para leer su MANIFEST")
    exacto = base / str(eleccion or "").replace("-", "") / "MANIFEST.json"
    cand = [exacto] if exacto.is_file() else sorted(base.glob("*/MANIFEST.json"))
    if len(cand) != 1:
        raise DobleVueltaError(f"PROCEDENCIA_AUSENTE: {t} sin un MANIFEST único en {base} ({len(cand)} encontrados)")
    try:
        man = json.loads(cand[0].read_text(encoding="utf-8"))
        man.get("procedencia")
    except (OSError, ValueError, AttributeError) as exc:
        raise DobleVueltaError(f"PROCEDENCIA_AUSENTE: {t}: MANIFEST ilegible ({exc!r})") from exc
    return man, cand[0]


def _procedencia(root: Path | None, t: str, eleccion: str | None) -> str:
    """T-649 (D-259): `procedencia` del MANIFEST de la comunidad, una de oficial | secundaria | archivo.
    FALLA CERRADO: sin MANIFEST único, sin el campo o con otro valor para la publicación (`PROCEDENCIA_AUSENTE`)."""
    man, ruta = _manifest_aut(root, t, eleccion)
    v = man.get("procedencia")
    if v not in PROCEDENCIAS:
        raise DobleVueltaError(f"PROCEDENCIA_AUSENTE: {t}: `procedencia` es {v!r} en {ruta}; debe ser una de {PROCEDENCIAS}")
    return v


EXCEPTUABLES_CERA = ("no_negativo", "participacion_menor_que_mesas", "exclusion_documentada")  # = doble_vuelta_votos_aut.EXCEPTUABLES; el 2 % nunca


def _excepcion(root: Path | None, t: str, eleccion: str | None) -> dict | None:
    """T-736: `cuadre.excepcion_cera` del MANIFEST de la elección → {tipo, referencia} para el INDEX; None si no hay. FALLA CERRADO si está mal formada."""
    man, ruta = _manifest_aut(root, t, eleccion)
    cu = man.get("cuadre") if isinstance(man.get("cuadre"), dict) else {}
    if "sin_cuadre_oficial" in cu:  # T-785: publicada marcada, con el hueco declarado
        m = cu["sin_cuadre_oficial"]
        motivo = m.get("motivo") if isinstance(m, dict) else None
        if not isinstance(motivo, str) or not motivo.strip():
            raise DobleVueltaError(f"EXCEPCION_INVALIDA: {t}: `cuadre.sin_cuadre_oficial` sin `motivo` en {ruta}")
        return {"tipo": "sin_cuadre_oficial", "referencia": motivo}
    x = cu.get("excepcion_cera")
    if x is None:
        return None
    ref = x.get("referencia") if isinstance(x, dict) else None
    cond = x.get("condiciones") if isinstance(x, dict) else None
    if not isinstance(ref, str) or not ref.strip() or not isinstance(cond, list) or not cond or set(cond) - set(EXCEPTUABLES_CERA):
        raise DobleVueltaError(f"EXCEPCION_INVALIDA: {t}: `cuadre.excepcion_cera` sin referencia o con condiciones que no son de evidencia del CERA {EXCEPTUABLES_CERA} en {ruta}")
    return {"tipo": "cera_sin_evidencia", "referencia": ref}


def _exigir_cuadre(root: Path | None, t: str, eleccion: str | None) -> None:
    """T-676: FALLA CERRADO (`CUADRE_NO_OK`) si el MANIFEST de la comunidad no trae `cuadre.ok` (reagregación, T-426) o `cuadre.exacto` verdadero."""
    man, ruta = _manifest_aut(root, t, eleccion)
    cu = man.get("cuadre")
    if not isinstance(cu, dict) or not (cu.get("ok") is True or cu.get("exacto") is True):
        raise DobleVueltaError(f"CUADRE_NO_OK: {t}: el cuadre del MANIFEST {ruta} no es correcto ({cu.get('motivo') if isinstance(cu, dict) else 'sin cuadre'}); no se publica")


def _sin_publicar_si_apartada(x: dict) -> dict:
    """T-682b: una fila con `apartada_en` es de una comunidad que el último run de la P75 apartó: nunca se publica, diga lo que diga su `estado`."""
    a = x.get("apartada_en")
    if not a:
        return x
    a = a if isinstance(a, dict) else {}
    y = {k: v for k, v in x.items() if k not in ("clave_r2", "sha256_salida", "apartada_en")}
    y["estado"] = a.get("estado") if a.get("estado") in ESTADOS_APARTADA else "APARTADA_EN_ESTADO_DESCONOCIDO"  # este último rechaza todo, como cualquier estado desconocido
    y["motivo"] = a.get("motivo") or None
    return y


def _rechazar_intermedio(pin: dict) -> None:
    """T-742c: un fijado marcado `intermedio` solo ancla el sha256 vivo de R2; no es publicable."""
    if pin.get("intermedio"):
        raise DobleVueltaError(f"PIN_INTERMEDIO: el fijado autonomicas (run_p75 {pin.get('run_p75')}) está marcado intermedio ({pin.get('nota', 'sin nota')}); "
                               f"fija el informe completo en {FIJADO} antes de publicar")


def publicar_aut(pin: dict, cp, bucket: str, nom: dict, root: Path | None = None) -> tuple[dict[str, bytes], list[dict], list[dict], dict]:
    """(ficheros, entradas, sin_doble_vuelta, cabecera) de los aut del P75 fijado; todo validado en memoria."""
    _rechazar_intermedio(pin)
    for k in ("run_p75", "informe_clave", "informe_sha256"):
        if not pin.get(k):
            raise DobleVueltaError(f"FIJADO_INVALIDO: falta autonomicas.{k} en {FIJADO}")
    inf = json.loads(_bajar(cp, bucket, fuente_r2.claves(pin, "informe_clave"), pin["informe_sha256"], "INFORME_SHA256_DISTINTO",
                           _clave_informe("aut", None)))
    if inf.get("eleccion") != "autonomicas" or str(inf.get("run_p75")) != str(pin["run_p75"]):
        raise DobleVueltaError(f"INFORME_NO_ES_EL_FIJADO: {inf.get('eleccion')}/{inf.get('run_p75')} != autonomicas/{pin['run_p75']}")
    filas = [_sin_publicar_si_apartada(x) for x in inf.get("territorios") or []]
    ids = [x.get("territorio") for x in filas]
    malos_ids = [i for i in ids if not isinstance(i, str) or not TERRITORIO_AUT.match(i)]
    if malos_ids:
        raise DobleVueltaError(f"TERRITORIO_INVALIDO: {malos_ids[:5]}")
    if len(set(ids)) != len(ids) or inf.get("total") != len(ids):
        raise DobleVueltaError(f"INFORME_INCOMPLETO: aut duplicados o total {inf.get('total')} != {len(ids)}")
    malos = [x for x in filas if x.get("estado") not in ("OK", *ESTADOS_SIN_DV) or (x.get("estado") != "OK" and not x.get("motivo"))]
    if malos or not any(x.get("estado") == "OK" for x in filas):
        raise DobleVueltaError("INFORME_INCOMPLETO: " + (", ".join(f"{x['territorio']}={x.get('estado')}" for x in malos) or "ningún aut OK"))
    try:
        cab = {"p75_run": pin["run_p75"], "informe_sha256": pin["informe_sha256"],
               "bloques_sha256": inf["entradas"]["bloques"]["sha256"], "alias_sha256": inf["entradas"]["alias"]["sha256"]}
    except (KeyError, TypeError) as exc:
        raise DobleVueltaError(f"INFORME_SIN_ENTRADAS: el informe de los aut no trae entradas.bloques/alias.sha256 ({exc!r})") from exc
    ficheros, entradas, sin = {}, [], []
    for x in sorted(filas, key=lambda x: x["territorio"]):
        t = x["territorio"]
        nombre, etiqueta = nom.get(t) or nom.get(_id_visor(t)) or (t, t)
        if x["estado"] != "OK":
            if x["estado"] in ESTADOS_APARTADA:
                print(f"::warning title=DOBLE_VUELTA_APARTADA_{x['estado']}::{t} apartada por la P75, no se publica: {x['motivo']}")
            sin.append({"id": t, "nombre": nombre, "clave_visor": _id_visor(t), "estado": x["estado"], "motivo": x["motivo"]})
            continue
        if not x.get("clave_r2") or not x.get("sha256_salida") or not x.get("eleccion"):
            raise DobleVueltaError(f"CLAVE_AUSENTE: {t} sin clave_r2/sha256_salida/eleccion en el informe")
        res, det, k = procesar_territorio(x, _bajar(cp, bucket, fuente_r2.claves(x, "clave_r2"), x["sha256_salida"], "ZIP_SHA256_DISTINTO",
                                                   _clave_mapa(t, None)))
        ficheros[f"{t}/resultados_doble_vuelta.csv"], ficheros[f"{t}/detalle.csv"] = res, det
        procedencia = _procedencia(root, t, x["eleccion"])
        _exigir_cuadre(root, t, x["eleccion"])
        excepcion = _excepcion(root, t, x["eleccion"])
        entradas.append({"id": t, "ambito": "AUT", "nombre": nombre, "etiqueta": etiqueta, "clave_visor": _id_visor(t), "eleccion": x["eleccion"],
                         "distritos": k, "run_m08": x["run"], "sin_casar_pct": x.get("sin_casar_pct"),
                         "aproximado_en_distrito": bool(x.get("aproximado_en_distrito")), "nivel": x.get("nivel"),
                         "sha256_paquete_p75": x["sha256_salida"],
                         "resultados": {"ruta": f"{t}/resultados_doble_vuelta.csv", "sha256": sha256_bytes(res)},
                         "detalle": {"ruta": f"{t}/detalle.csv", "sha256": sha256_bytes(det)},
                         "procedencia": procedencia, **({"excepcion": excepcion} if excepcion else {})})
    return ficheros, entradas, sin, cab


def publicar(root: Path, destino: Path, cp=fuente_r2._cp, bucket: str = "", fecha: str = "", fijado: Path | None = None, sitio: Path | None = None) -> dict | None:
    f = root / (fijado or FIJADO)
    if not f.is_file():
        print("[doble_vuelta] sin doble vuelta fijada (motor/configuracion/doble_vuelta_publicada.json): nada que publicar")
        return None
    pin = json.loads(f.read_text(encoding="utf-8"))
    for k in ("eleccion", "run_p75", "informe_clave", "informe_sha256"):
        if not pin.get(k):
            raise DobleVueltaError(f"FIJADO_INVALIDO: falta {k} en {FIJADO}")
    inf_bytes = _bajar(cp, bucket, fuente_r2.claves(pin, "informe_clave"), pin["informe_sha256"], "INFORME_SHA256_DISTINTO",
                       _clave_informe("nac", pin["eleccion"]))
    inf = json.loads(inf_bytes)
    if inf.get("eleccion") != pin["eleccion"] or str(inf.get("run_p75")) != str(pin["run_p75"]):
        raise DobleVueltaError(f"INFORME_NO_ES_EL_FIJADO: {inf.get('eleccion')}/{inf.get('run_p75')} != {pin['eleccion']}/{pin['run_p75']}")
    malos = [x for x in inf["territorios"] if x.get("estado") != "OK"]
    if malos or inf.get("ok") != inf.get("total") or not inf["territorios"]:
        detalle = ", ".join(f"{x['territorio']}={x.get('estado')}" for x in malos) or f"{inf.get('ok')}/{inf.get('total')} OK"
        raise DobleVueltaError(f"INFORME_INCOMPLETO: {detalle}")
    if sitio is None:
        raise DobleVueltaError("GEOMETRIA_AUSENTE: falta --sitio (el sitio candidato con datos/<nacNN>/distritos.geojson de P40)")
    try:
        indice_datos = json.loads((sitio / "datos/INDEX.json").read_text(encoding="utf-8"))["territorios"]
    except (OSError, KeyError, ValueError) as exc:
        raise DobleVueltaError(f"GEOMETRIA_AUSENTE: sin {sitio}/datos/INDEX.json ({exc})") from exc
    try:
        bloques_sha, alias_sha = inf["entradas"]["bloques"]["sha256"], inf["entradas"]["alias"]["sha256"]
    except (KeyError, TypeError) as exc:
        raise DobleVueltaError(f"INFORME_SIN_ENTRADAS: el informe no trae entradas.bloques/alias.sha256 ({exc!r})") from exc
    ids = [x["territorio"] for x in inf["territorios"]]
    malos_ids = [i for i in ids if not isinstance(i, str) or not TERRITORIO.match(i)]
    if malos_ids:  # el id entra en rutas de salida: solo nacNN
        raise DobleVueltaError(f"TERRITORIO_INVALIDO: {malos_ids[:5]}")
    if len(set(ids)) != len(ids):
        raise DobleVueltaError(f"TERRITORIO_DUPLICADO: {sorted({i for i in ids if ids.count(i) > 1})}")
    if len(ids) != ESPERADOS or inf.get("total") != ESPERADOS:
        raise DobleVueltaError(f"INFORME_INCOMPLETO: {len(ids)} territorios (total {inf.get('total')}), se esperan {ESPERADOS}")
    nom = nombres(root)
    ficheros: dict[str, bytes] = {}
    entradas = []
    fallos_id: list[str] = []
    puerta: dict[str, dict] = {}  # M-A6-01: territorio → resultado de la puerta geométrica (solo aviso)
    for x in sorted(inf["territorios"], key=lambda x: x["territorio"]):
        t = x["territorio"]
        if not x.get("clave_r2") or not x.get("sha256_salida"):
            raise DobleVueltaError(f"CLAVE_AUSENTE: {t} sin clave_r2/sha256_salida en el informe")
        try:
            res, det, k = procesar_territorio(x, _bajar(cp, bucket, fuente_r2.claves(x, "clave_r2"), x["sha256_salida"], "ZIP_SHA256_DISTINTO",
                                                       _clave_mapa(t, pin["eleccion"])))
        except DobleVueltaError as exc:
            if str(exc).startswith("ID_FUERA_DE_RANGO"):  # diagnóstico por territorio: se siguen recorriendo los 52 y se informa de todos a la vez
                fallos_id.append(str(exc))
                continue
            raise
        ficheros[f"{t}/resultados_doble_vuelta.csv"], ficheros[f"{t}/detalle.csv"] = res, det
        origen = sitio / "datos" / t / "distritos.geojson"
        try:
            gbytes = origen.read_bytes()
            esperado = indice_datos[t]["geojson"]["sha256"]
        except (OSError, KeyError) as exc:
            raise DobleVueltaError(f"GEOMETRIA_AUSENTE: {t} sin {origen} o sin entrada en datos/INDEX.json") from exc
        if sha256_bytes(gbytes) != esperado:
            raise DobleVueltaError(f"GEOMETRIA_SHA256_DISTINTO: {t} {sha256_bytes(gbytes)} != {esperado}")
        geo = procesar_geometria(t, gbytes, {int(r["district_id"]) for r in csv.DictReader(io.StringIO(res.decode("utf-8")))})
        ficheros[f"{t}/distritos.geojson"] = geo
        puerta[t] = _puerta_geometrica(geo, k)
        nombre, etiqueta = nom.get(t, (t, t))
        entradas.append({"id": t, "ambito": "NAC", "nombre": nombre, "etiqueta": etiqueta, "distritos": k, "run_m08": x["run"],
                         "sin_casar_pct": x.get("sin_casar_pct"), "sha256_paquete_p75": x["sha256_salida"],
                         "resultados": {"ruta": f"{t}/resultados_doble_vuelta.csv", "sha256": sha256_bytes(res)},
                         "detalle": {"ruta": f"{t}/detalle.csv", "sha256": sha256_bytes(det)},
                         "geometria": {"ruta": f"{t}/distritos.geojson", "sha256": sha256_bytes(geo), "sha256_origen": esperado}})
    if fallos_id:
        raise DobleVueltaError(f"{len(fallos_id)} territorios con ids de distrito inválidos: " + " | ".join(fallos_id))
    _avisar_geometria(puerta)
    sin_dv, cab_aut = [], None
    if pin.get("autonomicas"):
        f_aut, e_aut, sin_dv, cab_aut = publicar_aut(pin["autonomicas"], cp, bucket, nom, root)
        ficheros.update(f_aut)
        entradas += e_aut
    indice = {"schema": "ddd.v4-doble-vuelta/1.1", "eleccion": pin["eleccion"], "aviso": AVISO, "p75_run": pin["run_p75"],
              "informe_sha256": pin["informe_sha256"], "bloques_sha256": bloques_sha, "alias_sha256": alias_sha,
              "generado": fecha or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
              "simplificacion": {"algoritmo": "Douglas-Peucker por anillo", "tolerancia_grados": TOLERANCIA_GRADOS, "decimales": DECIMALES, "crs": "EPSG:4326"},
              "territorios": entradas,
              **({"autonomicas": cab_aut, "sin_doble_vuelta": sin_dv} if cab_aut else {})}
    # todo validado: ahora se escribe (o 52/52 o nada)
    for ruta, datos in ficheros.items():
        p = destino / ruta
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(datos)
    (destino / "INDEX.json").write_text(json.dumps(indice, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[doble_vuelta] {len(entradas)} territorios en {destino}")
    return indice


# --------------------------------------------------------------------------- promoción a mapas/ (T-443, D-198)

def _subir_verificado(cp, subir, cab, bucket: str, clave: str, datos: bytes, run: str) -> None:
    """Sube `datos` a `clave` (put condicional: If-Match del objeto leído o If-None-Match si no existe), vuelve a bajarlo y exige el sha256."""
    h = sha256_bytes(datos)
    previo = cab(clave)
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "objeto"
        f.write_bytes(datos)
        try:
            subir(clave, f, h, run, (previo or {}).get("etag") or "*")
        except RuntimeError as exc:  # 412/409: otro escribió entre la lectura y la escritura; vale solo si dejó este mismo objeto
            if "R2_ESCRITURA_CONCURRENTE" not in str(exc) or (cab(clave) or {}).get("sha256") != h:
                raise DobleVueltaError(f"PROMOCION_CONCURRENTE: {clave} ({exc})") from exc
        vuelta = Path(td) / "vuelta"
        try:
            cp(f"s3://{bucket}/{clave}", str(vuelta))
        except Exception as exc:  # noqa: BLE001
            raise DobleVueltaError(f"PROMOCION_SIN_VERIFICAR: {clave} no se pudo volver a bajar ({exc})") from exc
        if sha256_bytes(vuelta.read_bytes()) != h:
            raise DobleVueltaError(f"PROMOCION_SHA256_DISTINTO: {clave} no quedó en R2 con sha256 {h}")


def _manifiesto(cp, bucket: str, carpeta: str) -> dict:
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "m.json"
        try:
            cp(f"s3://{bucket}/{carpeta}/manifiesto.json", str(f))
        except Exception:  # noqa: BLE001 - carpeta sin manifiesto todavía
            return {}
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except ValueError as exc:
            raise DobleVueltaError(f"MANIFIESTO_INVALIDO: {carpeta}/manifiesto.json ({exc})") from exc


def _promover_ambito(pin: dict, ambito: str, cp, cab, subir, bucket: str, fecha: str, carpetas: dict, comprobar: bool = False) -> dict:
    """Copia a `mapas/` los ZIP OK y el informe del P75 fijado de un ámbito; devuelve el resumen. Todo se valida antes de escribir."""
    aut = ambito == "aut"
    if aut:
        _rechazar_intermedio(pin)
    eleccion = None if aut else pin["eleccion"]
    for k in ("run_p75", "informe_clave", "informe_sha256"):
        if not pin.get(k):
            raise DobleVueltaError(f"FIJADO_INVALIDO: falta {'autonomicas.' if aut else ''}{k} en {FIJADO}")
    inf_bytes = _bajar(cp, bucket, fuente_r2.claves(pin, "informe_clave"), pin["informe_sha256"], "INFORME_SHA256_DISTINTO")
    inf = json.loads(inf_bytes)
    if str(inf.get("run_p75")) != str(pin["run_p75"]) or (aut and inf.get("eleccion") != "autonomicas") or (not aut and inf.get("eleccion") != pin["eleccion"]):
        raise DobleVueltaError(f"INFORME_NO_ES_EL_FIJADO: {inf.get('eleccion')}/{inf.get('run_p75')} != {pin.get('eleccion', 'autonomicas')}/{pin['run_p75']}")
    patron = TERRITORIO_AUT if aut else TERRITORIO
    copias = []  # (clave en mapas/, bytes, fila)
    for x in sorted(inf.get("territorios") or [], key=lambda x: str(x.get("territorio"))):
        t = x.get("territorio")
        if not isinstance(t, str) or not patron.match(t):
            raise DobleVueltaError(f"TERRITORIO_INVALIDO: {t!r}")
        x = _sin_publicar_si_apartada(x)  # T-682c: una fila con `apartada_en` no se promueve aunque diga OK
        if x.get("estado") != "OK":
            continue
        if not x.get("clave_r2") or not x.get("sha256_salida"):
            raise DobleVueltaError(f"CLAVE_AUSENTE: {t} sin clave_r2/sha256_salida en el informe")
        try:
            destino = rutas_r2.ruta_mapa(t, "doble-vuelta.zip", eleccion)
        except rutas_r2.RutaInvalida as exc:
            raise DobleVueltaError(f"SIN_CARPETA_DE_MAPA: {t} ({exc})") from exc
        if (cab(destino) or {}).get("sha256") == x["sha256_salida"]:
            copias.append((destino, None, x))  # ya promovido
            continue
        copias.append((destino, _bajar(cp, bucket, fuente_r2.claves(x, "clave_r2"), x["sha256_salida"], "ZIP_SHA256_DISTINTO"), x))
    if not copias:
        raise DobleVueltaError(f"INFORME_INCOMPLETO: ningún territorio OK en el informe fijado ({ambito})")
    res = {"ambito": ambito, "run_p75": pin["run_p75"], "copiados": [], "ya_promovidos": []}
    if comprobar:  # T-582: todo validado; no se escribe nada
        res["por_copiar"] = [d for d, datos, _ in copias if datos is not None]
        return res
    for destino, datos, x in copias:
        if datos is None:
            res["ya_promovidos"].append(destino)
        else:
            _subir_verificado(cp, subir, cab, bucket, destino, datos, str(pin["run_p75"]))
            res["copiados"].append(destino)
        carpetas.setdefault(destino.rsplit("/", 1)[0], {})["doble-vuelta.zip"] = {
            "sha256": x["sha256_salida"], "bytes": len(datos) if datos is not None else (cab(destino) or {}).get("bytes"),
            "run_p75": str(pin["run_p75"]), "run_m08": str(x.get("run") or ""), "origen": fuente_r2.claves(x, "clave_r2")[0], "fecha": fecha}
    informe = rutas_r2.ruta_informe_doble_vuelta(ambito, eleccion)
    if (cab(informe) or {}).get("sha256") == pin["informe_sha256"]:
        res["ya_promovidos"].append(informe)
    else:  # el informe va el último: es el índice de lo promovido
        _subir_verificado(cp, subir, cab, bucket, informe, inf_bytes, str(pin["run_p75"]))
        res["copiados"].append(informe)
    carpetas.setdefault(informe.rsplit("/", 1)[0], {})[informe.rsplit("/", 1)[1]] = {
        "sha256": pin["informe_sha256"], "bytes": len(inf_bytes), "run_p75": str(pin["run_p75"]), "origen": fuente_r2.claves(pin, "informe_clave")[0], "fecha": fecha}
    return res


def promover(root: Path, cp, cab, subir, bucket: str, fecha: str = "", fijado: Path | None = None, comprobar: bool = False) -> dict | None:
    """D-198: P40, tras desplegar, copia a `mapas/` lo fijado (nac y autonómicas) tal cual y rehace los manifiestos. No toca el fijado."""
    f = root / (fijado or FIJADO)
    if not f.is_file():
        print("[doble_vuelta] sin doble vuelta fijada: nada que promover")
        return None
    pin = json.loads(f.read_text(encoding="utf-8"))
    if not pin.get("eleccion"):
        raise DobleVueltaError(f"FIJADO_INVALIDO: falta eleccion en {FIJADO}")
    fecha = fecha or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    carpetas: dict[str, dict] = {}
    res = [_promover_ambito(pin, "nac", cp, cab, subir, bucket, fecha, carpetas, comprobar)]
    if pin.get("autonomicas"):
        res.append(_promover_ambito(pin["autonomicas"], "aut", cp, cab, subir, bucket, fecha, carpetas, comprobar))
    if comprobar:
        print(json.dumps({"comprobado": True, "por_copiar": sum(len(r["por_copiar"]) for r in res)}, ensure_ascii=False))
        return {"ambitos": res, "manifiestos": []}
    manifiestos = []
    for carpeta, ficheros in sorted(carpetas.items()):
        previo = _manifiesto(cp, bucket, carpeta)
        todos = {**(previo.get("ficheros") or {}), **ficheros}
        if previo and all({k: v for k, v in (previo.get("ficheros") or {}).get(n, {}).items() if k != "fecha"} == {k: v for k, v in e.items() if k != "fecha"}
                          for n, e in ficheros.items()):
            continue  # nada cambió en esta carpeta
        man = rutas_r2.manifiesto(todos, run=str(pin["run_p75"]), fecha=fecha, extra={"carpeta": carpeta, "escrito_por": "P40 (promover)"})
        _subir_verificado(cp, subir, cab, bucket, f"{carpeta}/manifiesto.json",
                          (json.dumps(man, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8"), str(pin["run_p75"]))
        manifiestos.append(f"{carpeta}/manifiesto.json")
    out = {"ambitos": res, "manifiestos": manifiestos}
    print(json.dumps({"promovidos": sum(len(r["copiados"]) for r in res), "ya_promovidos": sum(len(r["ya_promovidos"]) for r in res),
                      "manifiestos": len(manifiestos)}, ensure_ascii=False))
    return out


def main_promover(argv) -> int:
    ap = argparse.ArgumentParser(description="P40: promueve a mapas/ la doble vuelta fijada (T-443, D-198)")
    ap.add_argument("--fijado", default="")
    ap.add_argument("--fecha", default="")
    ap.add_argument("--comprobar", action="store_true", help="T-582: valida todo sin escribir nada (P40, antes de desplegar)")
    a = ap.parse_args(argv)
    bucket, cuenta = os.environ.get("R2_BUCKET", ""), os.environ.get("R2_ACCOUNT_ID", "")
    if (ROOT / (a.fijado or FIJADO)).is_file() and (not bucket or not cuenta):
        print("::error title=DOBLE_VUELTA_SIN_CREDENCIALES::faltan R2_BUCKET/R2_ACCOUNT_ID")
        return 3
    try:
        if not bucket:  # solo sin fijado (con fijado y sin credenciales ya salió con 3)
            print("[doble_vuelta] sin doble vuelta fijada: nada que promover")
            return 0
        from archivar_artefactos_r2 import r2_cabecera, r2_cliente
        if a.comprobar:
            def subir(*_a, **_k):
                raise DobleVueltaError("COMPROBAR_NO_ESCRIBE: --comprobar no sube nada")
        else:
            _, subir = r2_cliente(bucket, cuenta)
        promover(ROOT, fuente_r2._cp, r2_cabecera(bucket, cuenta), subir, bucket, fecha=a.fecha, fijado=Path(a.fijado) if a.fijado else None,
                 comprobar=a.comprobar)
    except DobleVueltaError as exc:
        print(f"::error title=DOBLE_VUELTA_PROMOCION::{exc}")
        return 1
    return 0


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == ["promover"]:
        return main_promover(argv[1:])
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sitio", default="/tmp/site-candidate", help="sitio candidato con datos/<nacNN>/distritos.geojson (P40)")
    ap.add_argument("--destino", required=True)
    ap.add_argument("--fecha", default="")
    ap.add_argument("--fijado", default="")
    a = ap.parse_args(argv)
    bucket = os.environ.get("R2_BUCKET", "")
    if (ROOT / (a.fijado or FIJADO)).is_file() and (not bucket or not os.environ.get("R2_ACCOUNT_ID")):
        print("::error title=DOBLE_VUELTA_SIN_CREDENCIALES::faltan R2_BUCKET/R2_ACCOUNT_ID")
        return 3
    try:
        publicar(ROOT, Path(a.destino), bucket=bucket, fecha=a.fecha, fijado=Path(a.fijado) if a.fijado else None, sitio=Path(a.sitio))
    except DobleVueltaError as exc:
        print(f"::error title=DOBLE_VUELTA::{exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
