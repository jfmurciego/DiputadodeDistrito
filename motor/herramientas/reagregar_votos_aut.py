#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regenera los votos de una autonómica vigente sobre el run M08 vigente, con las fuentes del INE bajadas de R2 por sha256 (T-747a).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.9 · FECHA: 2026-12-12 · ESTADO: candidato
CAMBIOS: 1.0.9 (T-785): vía de ÁRBOL también para aut03, aut08 y aut14 (`adaptadores_arbol_autonomicas.construir`: SADEI, copia archivada de la Junta y CREM, versionadas en datos/fuentes/); aut08 entra con procedencia `archivo`. Mismos controles (run pedido, cuadre.ok, composición presente); sin R2 ni red. aut01 (SIEL, release `fuente-siel-andalucia-202605`) entra en SECCIONES; aut09 (Generalitat) entra en OFICIALES con `reagregacion_autonomicas_gencat.py` (mismos argumentos que aut12; baja el CSV oficial y el espejo y exige la misma huella).
CAMBIOS: 1.0.8 (T-747i): vía oficial por secciones para aut04, aut06, aut10, aut15 y aut16: si su release `fuente-<organismo>-<AAAAMM>` existe, `preparar` convierte la fuente con `adaptador_oficial_autonomicas` y reagrega con `reagregacion_autonomicas_secciones.py` (procedencia oficial); si el release no existe (404) sigue la vía del Observatorio sin cambios; otro error de bajada falla cerrado. `preparar`/`regenerar` aceptan `fuente_oficial` (inyectable en tests).
CAMBIOS: 1.0.7 (T-785): (1) `preparar` estampa `homologacion_sha256` (sha256 de datos/homologacion_siglas/homologacion_siglas_autonomicas.csv vigente al generar) en el MANIFEST de cada elección que produce; (2) AL_DIA (decisión del Planificador): una comunidad oficial sin vía NO falla solo si se cumplen LAS TRES condiciones —run_m08 del MANIFEST == run pedido; procedencia oficial con sha256 de fuente registrado; `homologacion_sha256` del MANIFEST == el de la tabla vigente—; entonces no regenera ni instala (`AL_DIA`). Si falta o difiere cualquiera, `VIA_NO_SOPORTADA` con el motivo. Nunca se escribe un sha a mano.
CAMBIOS: 1.0.6 (T-785): vía de ÁRBOL para aut18 y aut19 (Asambleas de Ceuta y Melilla): `preparar` las regenera con `adaptador_infoelectoral_asambleas_2023.construir(aut, run=…)` desde los recortes oficiales versionados (sha256 verificado), sin R2, sin seccionado ni padrón y sin red. Mismos controles: cuadre.ok, run pedido y composición del run presente; cualquier fallo es VotosError y no se instala nada.
CAMBIOS: 1.0.5 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
CAMBIOS: 1.0.4 (T-747d, D-198 y D-291; y a petición del Operador, las siglas sin homologar se IMPRIMEN en el log —comunidad, elección, sigla, votos— antes de fallar): la vía del Observatorio (aut02, aut07) trabaja SIEMPRE con la copia fijada en R2 por sha256 (`fuentes/nazioenbehatokia/data/autonomikoak/<ruta>`; los ficheros son los que lista `fuentes.observatorio` del MANIFEST vigente) y la reagregación corre en modo solo-caché (`DDD_OBS_SOLO_CACHE=1`). Una copia de R2 con otro sha256 que el MANIFEST, un fallo de R2 que no es «no existe» o un MANIFEST sin huellas: `OBSERVATORIO_COPIA_NO_FIJADA` (fallo cerrado). PRIMERA VEZ (decisión del propietario 06-12 vía D-291): si el objeto NO existe en R2 se toma la versión ACTUAL del sitio y solo se FIJA en R2 (con su sha256, sin pisar nada) DESPUÉS de superar cuadre, siglas y control: un rechazo no deja objetos nuevos que bloqueen el reintento; el MANIFEST recoge la huella nueva. Un objeto de R2 que difiere del MANIFEST se acepta solo si coincide con la versión actual (intento anterior sin instalar). El informe con distritos sensibles se acepta con una decisión registrada en `motor/configuracion/observatorio_aceptado.json` (sha256 del informe); sin ella, o sin lo publicado para comparar, fallo cerrado. Cada par escribe `DIFERENCIAS_OBSERVATORIO_<AAAAMM>.md` (huellas nuevas y votos por partido antes → ahora) y pasa un CONTROL de sensibilidad: si la distancia entre dos partidos consecutivos de los cuatro primeros de un distrito no supera lo que sus votos regionales han cambiado, los votos nuevos podrían cambiar el ganador o el escaño: `CAMBIO_DE_RESULTADO_POSIBLE`, fallo cerrado con informe, nada se instala.
CAMBIOS: 1.0.3 (T-747b): P77 ya NO es todo o nada (también ante una excepción inesperada de un par: `ERROR_INESPERADO`, se cuenta y se sigue): cada par sale con su resultado y se instala si cuadra (instalación atómica por par: sustitución limpia con restauración del `.viejo`); el rc de `main` es 1 si falla alguno, sin bloquear a los demás. Se retiran `conservar` y `revertir`.
CAMBIOS: 1.0.2 (T-747a 2/2, revisor de #1412): `aut:run` se valida estricto en ASCII (`aut[0-9]{2}:[0-9]+`; `isdigit()` aceptaba dígitos Unicode).
CAMBIOS: 1.0.1 (T-747a 2/2, menores del revisor de #1411): `instalar` restaura el `.<aut>.viejo` si falta el destino antes de borrar nada (muerte del proceso entre los dos renames); `procesar` hace rollback de las comunidades ya instaladas si falla la instalación de otra (TODO O NADA también en la instalación).
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: archivo/legacy/herramientas/reagregar_votos_aut_v1.0.8_20261212.py
MOTIVO: tras cada P00 que cambia el run M08 vigente de una autonómica, los votos de `datos/resultados/doble_vuelta_autonomicas/<aut>/` quedan
  sobre el mapa anterior (`VOTOS_DE_OTRO_MAPA`, T-746). Reagregar exige el seccionado INE (2025 y el de la elección) y el padrón 65034, que la nube
  no puede bajar del INE (falta el intermedio FNMT): salen de R2 con el sha256 de `motor/orchestracion/fuentes_r2.json`, nunca del INE directo.
QUÉ HACE: por cada `aut:run` (1) baja de R2 (`fuente_r2.bajar`, sha256 verificado) el seccionado de cada año necesario, el de 2025 y el padrón;
  (2) ejecuta `reagregacion_autonomicas.py --mapa-vigente` (Observatorio, procedencia secundaria) o `reagregacion_autonomicas_oficial.py` (aut12,
  Xunta) en una carpeta temporal; (3) FALLA CERRADO si el MANIFEST de la elección no trae `cuadre.ok` verdadero o su `run_m08` no es el pedido, o si
  aparecen siglas sin homologar: no copia nada; (4) cada par sale con su resultado: si cuadra, sustituye su `<aut>/` de `datos/resultados/doble_vuelta_autonomicas/` por la salida (copia a un directorio de paso y renombra: un fichero viejo no sobrevive, un fallo no deja mezcla y se restaura el `.viejo` si murió entre los renames); un par que falla no bloquea a los demás y el rc es 1. No fuerza el cuadre
  (D-17/D-274) y no publica; solo escribe en R2 (sin pisar nada) la copia fijada del Observatorio, la primera vez y tras superar cuadre, siglas y control de sensibilidad. Una comunidad con procedencia oficial distinta de aut12 (Interior, SADEI, gencat…) no tiene vía aquí.
USO: python motor/herramientas/reagregar_votos_aut.py --items aut02:47557396352 aut07:47557396352 aut12:47557396352 --trabajo DIR
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
import sys as _sys_t754  # noqa: E402
from pathlib import Path as _Path_t754  # noqa: E402
if str(_Path_t754(__file__).resolve().parents[1]) not in _sys_t754.path:  # T-754: los paquetes viven en motor/
    _sys_t754.path.insert(0, str(_Path_t754(__file__).resolve().parents[1]))
from herramientas.rutas_logicas import raiz_motor  # noqa: E402  (T-754: rutas del motor contra motor/)

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
SALIDA = "datos/resultados/doble_vuelta_autonomicas"
FUENTES = "orchestracion/fuentes_r2.json"
INDICE_OBSERVATORIO = "datos/fuentes/observatorio_autonomicas/index.json"
HOMOLOGACION = "datos/homologacion_siglas/homologacion_siglas_autonomicas.csv"
CALENDARIO = "configuracion/calendario_autonomicas.csv"
OFICIALES = {"aut12": "herramientas/reagregacion_autonomicas_oficial.py", "aut09": "herramientas/reagregacion_autonomicas_gencat.py"}  # vías oficiales con adaptador propio aquí
SECCIONES = {  # T-747i, T-785 (aut01): aut -> (release, ficheros del release en el orden del adaptador); la fuente oficial la sube el Operador (SUBIR_RELEASES.sh)
    "aut01": ("fuente-siel-andalucia-202605", ["manifest.json", "andalucia_2026_siel_secciones.csv", "andalucia_2026_siel_cera_provincias.csv"]),
    "aut16": ("fuente-hauteskundeak-euskadi-202404", ["euskadi_P24_c.zip"]),
    "aut15": ("fuente-navarra-datos-abiertos-202305", ["navarra_escrutinio_parlamento_mesas_2023.csv"]),
    "aut10": ("fuente-gva-datos-abiertos-202305", ["resultados-elecciones-autonomicas-1-2023.csv"]),
    "aut06": ("fuente-cantabria-es-202305", ["cantabria_mesas.csv", "cantabria_municipios.csv"]),
    "aut04": ("fuente-ibestat-202305", ["ibestat_baleares_autonomicas_2023_canonico.csv"]),
}
HERRAMIENTA_SECCIONES = "herramientas/reagregacion_autonomicas_secciones.py"
OBSERVATORIO = "herramientas/reagregacion_autonomicas.py"
ARBOL = ("aut18", "aut19", "aut03", "aut08", "aut14")  # vía de ÁRBOL (T-785): fuente oficial versionada en el repositorio, sin R2 ni reagregación: adaptador_infoelectoral_asambleas_2023
PREFIJO_OBS_R2 = "fuentes/nazioenbehatokia/data/autonomikoak/"  # copia fijada del Observatorio en R2: prefijo `copia_r2_prefijo` de motor/orchestracion/fuente_nazioenbehatokia.json + ruta del sitio


class VotosError(Exception):
    pass


def _manifest_vigente(aut: str, raiz: Path) -> dict:
    for f in sorted((raiz / SALIDA / aut).glob("[0-9]*/MANIFEST.json")):
        return json.loads(f.read_text(encoding="utf-8"))
    return {}


def _procedencia_vigente(aut: str, raiz: Path) -> str | None:
    return _manifest_vigente(aut, raiz).get("procedencia")


def _sha_homologacion(raiz: Path) -> str:
    """sha256 de la tabla de homologación de siglas vigente (T-785). Sin tabla no hay votos homologables: falla cerrado."""
    f = raiz / HOMOLOGACION
    if not f.is_file():
        raise VotosError(f"HOMOLOGACION_AUSENTE: no existe {HOMOLOGACION}")
    return hashlib.sha256(f.read_bytes()).hexdigest()


def _shas_fuente(fuentes: object) -> list[str]:
    """sha256 (64 hex) de las fuentes del MANIFEST, sin contar la composición del run (que no es una fuente electoral)."""
    if isinstance(fuentes, dict):
        return [h for k, v in fuentes.items() if k != "composicion" for h in _shas_fuente(v)]
    if isinstance(fuentes, list):
        return [h for v in fuentes for h in _shas_fuente(v)]
    return [fuentes] if isinstance(fuentes, str) and re.fullmatch(r"[0-9a-f]{64}", fuentes) else []


def _motivo_no_al_dia(aut: str, run: str, raiz: Path) -> str | None:
    """None si se cumplen las TRES condiciones de AL_DIA (T-785); si no, el motivo de la primera que falla."""
    m = _manifest_vigente(aut, raiz)
    if str(m.get("run_m08")) != str(run):
        return f"el MANIFEST vigente es del run {m.get('run_m08')} y se pidió {run}"
    if m.get("procedencia") != "oficial" or not _shas_fuente(m.get("fuentes")):
        return "el MANIFEST no es oficial con el sha256 de su fuente registrado"
    registrado = m.get("homologacion_sha256")
    if not registrado:
        return "el MANIFEST no registra homologacion_sha256 (se generó antes de T-785)"
    vigente = _sha_homologacion(raiz)
    if registrado != vigente:
        return f"homologacion_sha256 del MANIFEST ({registrado[:12]}…) distinto del de la tabla vigente ({vigente[:12]}…)"
    return None


def _años(aut: str, raiz: Path) -> list[int]:
    """Años de seccionado histórico de la elección vigente de `aut` (como los calcula reagregacion_autonomicas)."""
    import csv
    indice = json.loads((raiz / INDICE_OBSERVATORIO).read_text(encoding="utf-8"))["sekzioak"]
    with open(raiz_motor(raiz) / CALENDARIO, encoding="utf-8", newline="") as f:
        filas = [r for r in csv.DictReader(f) if r["en_alcance"] == "si" and r["comunidad"] == aut and r.get("vigente") == "si"]
    años = sorted({y for r in filas if (y := indice.get(f"{r['cod_ine']}-{r['mes'].replace('-', '')}"))})
    if not años:
        raise VotosError(f"SIN_ANIO {aut}: sin seccionado histórico declarado para su elección vigente")
    return [int(y) for y in años]


def _bajar_r2(nombre: str, destino: Path) -> int:
    import fuente_r2
    destino.parent.mkdir(parents=True, exist_ok=True)
    return fuente_r2.bajar(nombre, destino)


def _correr(cmd: list[str]) -> int:
    return subprocess.run(cmd, cwd=ROOT).returncode


def _fuente_oficial_release(aut: str, destino: Path) -> Path | None:
    """T-747i: carpeta con `secciones.csv` + `MANIFEST.json` del adaptador oficial de `aut`, o None si su release no existe (404). Otro fallo: VotosError."""
    tag, nombres = SECCIONES[aut]
    repo = os.environ.get("GITHUB_REPOSITORY", "jfmurciego/DiputadodeDistrito")
    r = subprocess.run(["gh", "api", f"repos/{repo}/releases/tags/{tag}"], capture_output=True, text=True)
    if r.returncode != 0:
        if "404" in r.stderr or "Not Found" in r.stderr:
            return None
        raise VotosError(f"FUENTE_OFICIAL {aut}: no se pudo consultar el release {tag}: {r.stderr.strip()[:200]}")
    ids = {a["name"]: a["id"] for a in json.loads(r.stdout).get("assets", [])}
    raw = destino / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    for n in nombres:
        if n not in ids:
            raise VotosError(f"FUENTE_OFICIAL {aut}: el release {tag} no trae {n}")
        d = subprocess.run(["gh", "api", f"repos/{repo}/releases/assets/{ids[n]}", "-H", "Accept: application/octet-stream"], capture_output=True)
        if d.returncode != 0:
            raise VotosError(f"FUENTE_OFICIAL {aut}: no se pudo bajar {n} de {tag}")
        (raw / n).write_bytes(d.stdout)
    sys.path.insert(0, str(ROOT / "motor/herramientas"))
    try:
        import adaptador_oficial_autonomicas as ad
        import siel_a_secciones as siel
    finally:
        sys.path.pop(0)
    salida = destino / "secciones"
    if aut == "aut01":  # T-785: el snapshot SIEL (manifest + secciones + CERA) se valida y se traduce al formato común
        try:
            siel.convertir(raw, salida)
        except (OSError, ValueError, KeyError) as exc:
            raise VotosError(f"FUENTE_OFICIAL {aut}: el snapshot SIEL no vale: {type(exc).__name__}: {exc}") from exc
        return salida
    try:
        ad.construir(aut, raw / nombres[0], salida, (raw / nombres[1]) if len(nombres) > 1 else None)
    except (OSError, ValueError, KeyError) as exc:
        raise VotosError(f"FUENTE_OFICIAL {aut}: el adaptador rechazó la fuente: {type(exc).__name__}: {exc}") from exc
    return salida


def _huellas_observatorio(aut: str, raiz: Path) -> dict[str, str]:
    """{ruta: sha256} de los ficheros del Observatorio que usó la reagregación vigente de `aut` (su MANIFEST de elección, `fuentes.observatorio`)."""
    for f in sorted((raiz / SALIDA / aut).glob("[0-9]*/MANIFEST.json")):
        obs = ((json.loads(f.read_text(encoding="utf-8")).get("fuentes") or {}).get("observatorio")) or {}
        if obs:
            return dict(obs)
    raise VotosError(f"OBSERVATORIO_COPIA_NO_FIJADA {aut}: el MANIFEST vigente no lista los ficheros del Observatorio con su sha256; no se usa la copia viva (D-198)")


BASE_OBS = "https://nazioenbehatokia.eus/data/autonomikoak/"
ACEPTADOS = "configuracion/observatorio_aceptado.json"  # decisiones registradas del Planificador sobre informes con distritos sensibles
RC_AUSENTE_R2 = 4  # `bajar_obs`: el objeto no existe en R2 (primera vez: se permite fijar la versión actual); cualquier otro rc ≠ 0 es fallo (no se fija nada)


def _r2():
    """(bucket, endpoint) de R2 desde el entorno, o None si faltan las credenciales."""
    bucket, cuenta = os.environ.get("R2_BUCKET"), os.environ.get("R2_ACCOUNT_ID")
    return (bucket, f"https://{cuenta}.r2.cloudflarestorage.com") if bucket and cuenta else None


def _head_obs_r2(ruta: str):
    """None si no existe (404); dict {bytes, sha256} si existe; VotosError ante cualquier otro fallo (403, red): no se interpreta como «ausente»."""
    import aws_r2
    r2 = _r2()
    if r2 is None:
        raise VotosError("FUENTE_R2 observatorio: faltan R2_BUCKET o R2_ACCOUNT_ID")
    p = aws_r2.ejecutar(["s3api", "head-object", "--bucket", r2[0], "--key", PREFIJO_OBS_R2 + ruta], r2[1], capture_output=True, text=True)
    if p.returncode != 0:
        err = (p.stderr or "") + (p.stdout or "")
        if re.search(r"(?i)\b404\b|not\s*found|NoSuchKey", err):
            return None
        raise VotosError(f"FUENTE_R2 observatorio {ruta}: head-object rc={p.returncode}: {err.strip()[:200]}")
    j = json.loads(p.stdout or "{}")
    meta = {str(k).lower(): v for k, v in (j.get("Metadata") or {}).items()}
    return {"bytes": int(j.get("ContentLength", -1)), "sha256": meta.get("sha256")}


def _bajar_obs_r2(ruta: str, destino: Path) -> int:
    """Copia fijada del Observatorio en R2: 0 si bajó; RC_AUSENTE_R2 (4) si NO existe; 3 si no se puede saber (credenciales, 403, red)."""
    import aws_r2
    destino.parent.mkdir(parents=True, exist_ok=True)
    try:
        h = _head_obs_r2(ruta)
    except VotosError:
        return 3
    if h is None:
        return RC_AUSENTE_R2
    r2 = _r2()
    p = aws_r2.ejecutar(["s3", "cp", f"s3://{r2[0]}/{PREFIJO_OBS_R2}{ruta}", str(destino), "--only-show-errors"], r2[1], capture_output=True, text=True)
    return 0 if p.returncode == 0 and destino.is_file() else 3


def _bajar_obs_vivo(ruta: str, destino: Path) -> int:
    """Baja la versión ACTUAL del sitio a `destino` SIN escribir en R2 (la fijación en R2 es un paso aparte, después de superar el control)."""
    import urllib.request
    req = urllib.request.Request(BASE_OBS + ruta, headers={"User-Agent": "ddd-p77-observatorio"})
    with urllib.request.urlopen(req, timeout=120) as r:
        datos = r.read()
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(datos)
    return 0


def _subir_obs_r2(ruta: str, origen: Path) -> int:
    """Fija en R2 el fichero con su sha256 como metadato, SOLO si la clave no existe (nunca pisa) y lo comprueba. 0 si quedó fijado."""
    import aws_r2
    r2 = _r2()
    if r2 is None or _head_obs_r2(ruta) is not None:
        return 3
    datos = origen.read_bytes()
    sha = hashlib.sha256(datos).hexdigest()
    p = aws_r2.ejecutar(["s3", "cp", str(origen), f"s3://{r2[0]}/{PREFIJO_OBS_R2}{ruta}", "--metadata", f"sha256={sha}", "--only-show-errors"], r2[1], capture_output=True, text=True)
    if p.returncode != 0:
        return 3
    h = _head_obs_r2(ruta)
    return 0 if h and h["sha256"] == sha and h["bytes"] == len(datos) else 3


def _reunir_observatorio(aut: str, tr: Path, raiz: Path, bajar_obs, vivo_obs) -> tuple[list[dict], list[str]]:
    """Deja en `tr/obs/` los ficheros del Observatorio SIN escribir en R2. Cada uno: (1) si está en R2, ESA copia, y su sha256 debe ser el del MANIFEST vigente; si no lo es, solo se acepta
    si coincide con la versión actual del sitio (un intento anterior que fijó los objetos y no llegó a instalar); si no, fallo cerrado (D-198); (2) si NO está en R2 (rc 4) es la primera
    vez (D-291): se toma la versión actual del sitio y queda PENDIENTE de fijar en R2; (3) cualquier otro fallo de R2 es fallo cerrado, nunca «primera vez».
    Devuelve (huellas nuevas [{ruta, antes, ahora}], rutas pendientes de fijar en R2)."""
    nuevas, pendientes = [], []
    for ruta, sha in _huellas_observatorio(aut, raiz).items():
        destino = tr / "obs" / ruta
        try:
            rc = bajar_obs(ruta, destino)
        except Exception as exc:  # noqa: BLE001
            raise VotosError(f"OBSERVATORIO_COPIA_NO_FIJADA {aut}: la bajada de {ruta} lanzó {type(exc).__name__}") from exc
        if rc == RC_AUSENTE_R2:
            try:
                rc2 = vivo_obs(ruta, destino)
            except Exception as exc:  # noqa: BLE001
                raise VotosError(f"OBSERVATORIO_COPIA_NO_FIJADA {aut}: no se pudo bajar la versión actual de {ruta}: {type(exc).__name__}: {exc}") from exc
            if rc2 != 0 or not destino.is_file():
                raise VotosError(f"OBSERVATORIO_COPIA_NO_FIJADA {aut}: no se pudo bajar la versión actual de {ruta}")
            pendientes.append(ruta)
            ahora = hashlib.sha256(destino.read_bytes()).hexdigest()
            if ahora != sha:
                nuevas.append({"ruta": ruta, "antes": sha, "ahora": ahora})
            continue
        if rc != 0 or not destino.is_file():
            raise VotosError(f"OBSERVATORIO_COPIA_NO_FIJADA {aut}: {ruta} no se pudo leer de R2 (rc {rc}); no se usa la copia viva (D-198)")
        real = hashlib.sha256(destino.read_bytes()).hexdigest()
        if real != sha:
            vivo = destino.with_name(destino.name + ".vivo")
            try:
                vivo_obs(ruta, vivo)
                coincide = vivo.is_file() and hashlib.sha256(vivo.read_bytes()).hexdigest() == real
            except Exception:  # noqa: BLE001
                coincide = False
            vivo.unlink(missing_ok=True)
            if not coincide:
                destino.unlink(missing_ok=True)
                raise VotosError(f"OBSERVATORIO_COPIA_NO_FIJADA {aut}: {ruta} en R2 tiene sha256 {real} y el MANIFEST fija {sha}; no se usa (D-198)")
            print(f"OBSERVATORIO_YA_FIJADA {aut}: {ruta} ya estaba en R2 con la versión actual (intento anterior sin instalar)")
            nuevas.append({"ruta": ruta, "antes": sha, "ahora": real})
    return nuevas, pendientes


def _aceptado(aut: str, eleccion: str, sha_informe: str, raiz: Path) -> str | None:
    """Decisión registrada (en el repositorio) que acepta un informe con distritos sensibles: `motor/configuracion/observatorio_aceptado.json`
    {"aceptados": [{"aut", "eleccion", "informe_sha256", "decision"}]}. Devuelve el texto de la decisión o None."""
    f = raiz_motor(raiz) / ACEPTADOS
    if not f.is_file():
        return None
    for x in (json.loads(f.read_text(encoding="utf-8")).get("aceptados") or []):
        if (x.get("aut"), x.get("eleccion"), x.get("informe_sha256")) == (aut, eleccion, sha_informe) and str(x.get("decision", "")).strip():
            return str(x["decision"])
    return None


def _leer_csv(ruta: Path) -> list[dict]:
    import csv
    with ruta.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _comparar(aut: str, eleccion: str, viejo: Path, nuevo: Path) -> dict:
    """Diferencias frente a lo publicado y CONTROL de sensibilidad (D-291): el mapa vigente cambia los distritos, así que no se compara el ganador distrito a distrito con lo publicado,
    sino lo que los VOTOS nuevos pueden mover: el voto de un partido en un distrito no cambia más que su diferencia regional total (Δp = |votos nuevos − votos publicados| del partido
    en toda la comunidad). Un distrito es SENSIBLE si, en el reparto nuevo, la distancia entre dos partidos consecutivos de los cuatro primeros (ganador y los que suelen repartir
    escaño) no supera Δ del uno + Δ del otro: ahí los votos nuevos podrían cambiar el ganador o el orden. Sin distritos sensibles, ni el ganador ni el escaño dependen de la versión nueva."""
    def leer(d: Path):
        porp, por_distrito = {}, {}
        for r in _leer_csv(d / f"{aut}_partidos.csv"):
            v = int(float(r["votos"]))
            porp[r["partido"]] = porp.get(r["partido"], 0) + v
            por_distrito.setdefault(r["distrito"], {})[r["partido"]] = v
        return porp, por_distrito
    pv, _ = leer(viejo)
    pn, dn = leer(nuevo)
    delta = {p: abs(pn.get(p, 0) - pv.get(p, 0)) for p in set(pv) | set(pn)}
    sensibles = []
    for dis, x in sorted(dn.items(), key=lambda kv: (len(kv[0]), kv[0])):
        orden = sorted(x.items(), key=lambda kv: (-kv[1], kv[0]))[:4]
        for (p1, v1), (p2, v2) in zip(orden, orden[1:]):
            if v1 - v2 <= delta[p1] + delta[p2]:
                sensibles.append({"distrito": dis, "partidos": [p1, p2], "diferencia": v1 - v2, "delta_posible": delta[p1] + delta[p2]})
    ganador = lambda d: {r["distrito"]: r["ganador"] for r in _leer_csv(d / f"{aut}.csv")}  # noqa: E731
    gv, gn = ganador(viejo), ganador(nuevo)
    return {"votos_por_partido": {p: (pv.get(p, 0), pn.get(p, 0)) for p in sorted(set(pv) | set(pn)) if pv.get(p, 0) != pn.get(p, 0)},
            "sensibles": sensibles, "distritos_con_otro_ganador_por_el_mapa": sorted(d for d in set(gv) & set(gn) if gv[d] != gn[d]) if len(gv) == len(gn) else "mapa con otro número de distritos"}


def _informe(aut: str, eleccion: str, nuevas: list[dict], dif: dict) -> str:
    l = [f"# Observatorio de {aut} {eleccion}: versión actual fijada en R2 (decisión D-291)", "",
         "Huellas nuevas respecto al MANIFEST anterior:", ""]
    l += [f"- `{n['ruta']}`: {n['antes']} → {n['ahora']}" for n in nuevas] or ["- (ninguna)"]
    l += ["", "Votos por partido frente a lo publicado (antes → ahora):", ""]
    l += [f"- {p}: {a} → {b}" for p, (a, b) in dif["votos_por_partido"].items()] or ["- (sin diferencias)"]
    l += ["", f"Distritos sensibles a los votos nuevos (ganador u orden de los cuatro primeros): {len(dif['sensibles'])}."]
    l += [f"- distrito {x['distrito']}: {x['partidos'][0]} − {x['partidos'][1]} = {x['diferencia']} ≤ {x['delta_posible']}" for x in dif["sensibles"]]
    l += ["", f"Distritos con otro ganador por el cambio de mapa (no por los votos): {dif['distritos_con_otro_ganador_por_el_mapa']}."]
    return "\n".join(l) + "\n"


def _imprimir_siglas_sin_homologar(aut: str, salida: Path) -> str:
    """Imprime en el log cada sigla sin homologar (comunidad, elección, sigla, votos) ANTES de fallar: el fichero queda en el runner temporal y se perdería. Devuelve ` (sigla n, …)`."""
    try:
        lista = json.loads((salida / "siglas_sin_homologar.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        lista = []
    votos: dict = {}
    for csvp in (salida / aut).glob("[0-9]*/*_partidos.csv"):
        for r in _leer_csv(csvp):
            k = (csvp.parent.name, r["partido"])
            votos[k] = votos.get(k, 0) + int(float(r["votos"]))
    partes = []
    for item in lista:
        com, ele, sigla = (list(item) + ["?", "?", "?"])[:3] if isinstance(item, (list, tuple)) else ("?", "?", str(item))
        n = votos.get((str(ele), str(sigla)))
        print(f"SIGLA_SIN_HOMOLOGAR comunidad={com} eleccion={ele} sigla={sigla} votos={n if n is not None else '?'}")
        partes.append(f"{sigla} ({n if n is not None else '?'})")
    return f": {', '.join(partes)}" if partes else ""


def _preparar_arbol(aut: str, run: str, trabajo: Path, raiz: Path) -> dict:
    """aut18/aut19 (Interior) y aut03/aut08/aut14 (SADEI, copia archivada de la Junta, CREM): construye `<trabajo>/<aut>/salida/<aut>/202305/` con el adaptador de Interior sobre el run pedido. Sin red; falla cerrado."""
    sys.path.insert(0, str(raiz_motor(raiz) / "herramientas"))
    try:
        import adaptador_infoelectoral_asambleas_2023 as ad
        import adaptadores_arbol_autonomicas as arb
    finally:
        sys.path.pop(0)
    salida = trabajo / aut / "salida"
    shutil.rmtree(salida, ignore_errors=True)
    salida.mkdir(parents=True)
    if not (raiz_motor(raiz) / f"datos/composicion/runs/{aut}_{run}.csv").is_file():
        raise VotosError(f"COMPOSICION_AUSENTE {aut}: no existe datos/composicion/runs/{aut}_{run}.csv")
    try:
        m = arb.construir(aut, run, salida, raiz) if aut in arb.ARBOL else ad.construir(aut, raiz / ad.ORIGEN_DIR, salida, raiz, run)
    except (OSError, ValueError, KeyError) as exc:
        raise VotosError(f"FUENTE_ARBOL {aut}: {type(exc).__name__}: {exc}") from exc
    if str(m.get("run_m08")) != str(run):
        raise VotosError(f"RUN_NO_ES_EL_VIGENTE {aut}: la reagregación usó el run {m.get('run_m08')} y se pidió {run}")
    if m.get("cuadre", {}).get("ok") is not True:
        raise VotosError(f"CUADRE_NO_OK {aut}: cuadre.ok no es verdadero")
    return {"aut": aut, "run": str(run), "eleccion": arb.ELECCION if aut in arb.ARBOL else ad.ELECCION, "procedencia": m.get("procedencia"), "origen": salida / aut}


def preparar(aut: str, run: str, trabajo: Path, raiz: Path = ROOT, *args, **kw) -> dict:
    """Reagrega `aut` sobre `run` y estampa `homologacion_sha256` en su MANIFEST; o, si es una comunidad oficial sin vía pero AL_DIA, devuelve `origen: None`
    (no hay nada que instalar). Una oficial sin vía que no está AL_DIA es `VIA_NO_SOPORTADA` con el motivo."""
    if _procedencia_vigente(aut, raiz) == "oficial" and aut not in OFICIALES and aut not in ARBOL and aut not in SECCIONES:
        motivo = _motivo_no_al_dia(aut, run, raiz)
        if motivo is not None:
            raise VotosError(f"VIA_NO_SOPORTADA {aut}: procedencia oficial sin adaptador en esta herramienta; no está AL_DIA: {motivo}")
        return {"aut": aut, "run": str(run), "eleccion": next(iter(sorted((raiz / SALIDA / aut).glob("[0-9]*"))), Path("?")).name,
                "procedencia": "oficial", "origen": None, "al_dia": True}
    r = _preparar(aut, run, trabajo, raiz, *args, **kw)
    mf = r["origen"] / r["eleccion"] / "MANIFEST.json"
    m = json.loads(mf.read_text(encoding="utf-8"))
    m["homologacion_sha256"] = _sha_homologacion(raiz)
    mf.write_text(json.dumps(m, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return r


def _preparar(aut: str, run: str, trabajo: Path, raiz: Path = ROOT, bajar=_bajar_r2, correr=_correr, bajar_obs=None, vivo_obs=None, subir_obs=None, fuente_oficial=None) -> dict:
    """Reagrega `aut` sobre `run` en la carpeta de trabajo y comprueba; NO toca `raiz`. Devuelve {aut, run, eleccion, procedencia, origen}."""
    proc = _procedencia_vigente(aut, raiz)
    if aut in ARBOL and (proc == "oficial" or (aut == "aut08" and proc == "archivo")):
        return _preparar_arbol(aut, run, trabajo, raiz)
    tr = trabajo / aut
    carpeta_oficial = None
    if aut in SECCIONES:  # T-747i: la fuente oficial manda si su release existe; si no, vía del Observatorio (solo si el MANIFEST vigente no es ya oficial)
        carpeta_oficial = (fuente_oficial or _fuente_oficial_release)(aut, tr / "fuente_oficial")
        if carpeta_oficial is None and proc == "oficial":
            motivo = _motivo_no_al_dia(aut, run, raiz)
            if motivo is not None:
                raise VotosError(f"VIA_NO_SOPORTADA {aut}: procedencia oficial y su release de fuente no existe; no está AL_DIA: {motivo}")
            return {"aut": aut, "run": str(run), "eleccion": next(iter(sorted((raiz / SALIDA / aut).glob("[0-9]*"))), Path("?")).name,
                    "procedencia": "oficial", "origen": None, "al_dia": True}
    vias_oficial = aut in OFICIALES or carpeta_oficial is not None
    if proc == "oficial" and not vias_oficial:
        raise VotosError(f"VIA_NO_SOPORTADA {aut}: procedencia oficial sin adaptador en esta herramienta")
    herramienta = OFICIALES.get(aut) or (HERRAMIENTA_SECCIONES if carpeta_oficial is not None else OBSERVATORIO)
    fuentes = [(f"seccionado_{año}.zip", tr / "historicos" / f"seccionado_{año}.zip") for año in _años(aut, raiz)]
    fuentes += [("seccionado_2025.zip", tr / "seccionado_2025.zip"), ("65034.csv.zip", tr / "65034.csv.zip")]
    for nombre, destino in fuentes:
        try:
            rc = bajar(nombre, destino)
        except Exception as exc:  # noqa: BLE001 - sin red o sin llaves: cualquier fallo de la bajada es fallo cerrado
            raise VotosError(f"FUENTE_R2 {nombre}: la bajada lanzó {type(exc).__name__}") from exc
        if rc != 0:
            raise VotosError(f"FUENTE_R2 {nombre}: sin copia verificada en R2 (rc {rc}{'; sha256 distinto' if rc == 53 else ''})")
    nuevas: list[dict] = []
    pendientes: list[str] = []
    if not vias_oficial:  # vía del Observatorio: copia FIJADA de R2 (D-198); la primera vez (D-291) se toma la versión actual SIN escribir en R2 hasta superar el control
        nuevas, pendientes = _reunir_observatorio(aut, tr, raiz, bajar_obs or _bajar_obs_r2, vivo_obs or _bajar_obs_vivo)
    salida = tr / "salida"
    shutil.rmtree(salida, ignore_errors=True)
    salida.mkdir(parents=True)
    cmd = [sys.executable, str(raiz_motor(raiz) / herramienta), "--comunidad", aut, "--trabajo", str(tr), "--seccionado", str(tr / "seccionado_2025.zip"),
           "--padron", str(tr / "65034.csv.zip"), "--salida", str(salida)]
    if carpeta_oficial is not None:
        cmd += ["--fuente", str(carpeta_oficial), "--seccionado-historico", str(_años(aut, raiz)[0])]
    if not vias_oficial:
        cmd.append("--mapa-vigente")
    previo = os.environ.get("DDD_OBS_SOLO_CACHE")
    if not vias_oficial:
        os.environ["DDD_OBS_SOLO_CACHE"] = "1"  # la reagregación no descarga del Observatorio: un fichero fuera de la copia fijada es error
    try:
        rc = correr(cmd)
    except Exception as exc:  # noqa: BLE001
        raise VotosError(f"CUADRE_NO_OK {aut}: la reagregación lanzó {type(exc).__name__}") from exc
    finally:
        if previo is None:
            os.environ.pop("DDD_OBS_SOLO_CACHE", None)
        else:
            os.environ["DDD_OBS_SOLO_CACHE"] = previo
    if rc != 0:
        raise VotosError(f"CUADRE_NO_OK {aut}: la reagregación terminó con error o el cuadre no es válido (no se fuerza)")
    if (salida / "siglas_sin_homologar.json").exists():
        resumen = _imprimir_siglas_sin_homologar(aut, salida)
        raise VotosError(f"SIGLAS_SIN_HOMOLOGAR {aut}: hay siglas sin homologar{resumen}; no se copia nada")
    mans = sorted((salida / aut).glob("[0-9]*/MANIFEST.json"))
    if len(mans) != 1:
        raise VotosError(f"SIN_ELECCION_VIGENTE {aut}: {len(mans)} MANIFEST de elección en la salida (debe haber 1)")
    m = json.loads(mans[0].read_text(encoding="utf-8"))
    if str(m.get("run_m08")) != str(run):
        raise VotosError(f"RUN_NO_ES_EL_VIGENTE {aut}: la reagregación usó el run {m.get('run_m08')} y se pidió {run}")
    if m.get("cuadre", {}).get("ok") is not True:
        raise VotosError(f"CUADRE_NO_OK {aut}: cuadre.ok no es verdadero")
    if not vias_oficial:  # votos nuevos del Observatorio: informe de diferencias y control de sensibilidad (D-291); el informe viaja con la salida
        eleccion = mans[0].parent.name
        publicado = raiz / SALIDA / aut / eleccion
        if not ((publicado / f"{aut}_partidos.csv").is_file() and (publicado / f"{aut}.csv").is_file()):
            raise VotosError(f"SIN_PUBLICADO_PARA_COMPARAR {aut}: faltan {aut}_partidos.csv o {aut}.csv publicados en {SALIDA}/{aut}/{eleccion}; sin ellos no hay informe de diferencias ni control (fallo cerrado)")
        dif = _comparar(aut, eleccion, publicado, mans[0].parent)
        informe = _informe(aut, eleccion, nuevas, dif)
        (salida / aut / f"DIFERENCIAS_OBSERVATORIO_{eleccion}.md").write_text(informe, encoding="utf-8")
        print(informe)
        if dif["sensibles"]:
            sha_informe = hashlib.sha256(informe.encode("utf-8")).hexdigest()
            decision = _aceptado(aut, eleccion, sha_informe, raiz)
            if decision is None:
                raise VotosError(f"CAMBIO_DE_RESULTADO_POSIBLE {aut}: {len(dif['sensibles'])} distrito(s) donde los votos nuevos del Observatorio podrían cambiar el ganador o el escaño; "
                                 f"no se instala ni se fija nada en R2: decide el Planificador (informe arriba, informe_sha256={sha_informe}; para aceptarlo, regístralo en {ACEPTADOS})")
            print(f"ACEPTADO por decisión registrada ({ACEPTADOS}): {decision}")
    # FIJAR en R2 (solo la primera vez y solo ahora, tras cuadre, siglas y control): nunca antes, para que un rechazo no deje objetos nuevos que bloqueen el reintento
    for ruta in pendientes:
        try:
            rc = (subir_obs or _subir_obs_r2)(ruta, tr / "obs" / ruta)
        except Exception as exc:  # noqa: BLE001
            raise VotosError(f"OBSERVATORIO_COPIA_NO_FIJADA {aut}: no se pudo fijar {ruta} en R2: {type(exc).__name__}: {exc}") from exc
        if rc != 0:
            raise VotosError(f"OBSERVATORIO_COPIA_NO_FIJADA {aut}: no se pudo fijar {ruta} en R2 ({PREFIJO_OBS_R2}{ruta}); no se instala nada")
    return {"aut": aut, "run": str(run), "eleccion": mans[0].parent.name, "procedencia": m.get("procedencia"), "origen": salida / aut}


def instalar(aut: str, origen: Path, raiz: Path = ROOT) -> None:
    """Sustituye `<raiz>/<SALIDA>/<aut>/` por `origen` entero: copia a un directorio de paso del mismo disco, aparta el viejo, renombra y borra el viejo.
    Un fichero del destino anterior que `origen` ya no trae NO sobrevive; si la copia falla, el destino queda como estaba. Si una ejecución anterior murió
    entre los dos renames (hay `.<aut>.viejo` y falta el destino), restaura primero el viejo."""
    base = raiz / SALIDA
    destino, paso, viejo = base / aut, base / f".{aut}.nuevo", base / f".{aut}.viejo"
    if viejo.exists() and not destino.exists():
        viejo.rename(destino)
    shutil.rmtree(paso, ignore_errors=True)
    shutil.rmtree(viejo, ignore_errors=True)
    shutil.copytree(origen, paso)  # si falla aquí, el destino no se ha tocado
    try:
        if destino.exists():
            destino.rename(viejo)
        paso.rename(destino)
    except OSError:
        if viejo.exists() and not destino.exists():
            viejo.rename(destino)
        shutil.rmtree(paso, ignore_errors=True)
        raise
    shutil.rmtree(viejo, ignore_errors=True)


def regenerar(aut: str, run: str, trabajo: Path, raiz: Path = ROOT, bajar=_bajar_r2, correr=_correr, bajar_obs=None, vivo_obs=None, subir_obs=None, fuente_oficial=None) -> dict:
    """Una comunidad: `preparar` + `instalar`. Lanza VotosError sin tocar `raiz` si algo no está en regla."""
    r = preparar(aut, run, trabajo, raiz, bajar, correr, bajar_obs, vivo_obs, subir_obs, fuente_oficial)
    origen = r.pop("origen")
    if origen is not None:  # AL_DIA: nada que instalar
        instalar(aut, origen, raiz)
    return r


def procesar(pares: list[tuple[str, str]], trabajo: Path, raiz: Path = ROOT, bajar=_bajar_r2, correr=_correr, bajar_obs=None, vivo_obs=None, subir_obs=None) -> tuple[list[dict], list[str]]:
    """CADA PAR SU RESULTADO (T-747b): cada comunidad se prepara y, si cuadra, se instala (atómicamente: sustitución limpia con restauración del `.viejo`);
    un par que falla (cuadre, fuente, run, o cualquier excepción inesperada) no bloquea a los demás. Devuelve (instalados, fallos); el rc de `main` es 1 si hay algún fallo."""
    hechos, fallos = [], []
    for aut, run in pares:
        try:
            r = preparar(aut, run, trabajo, raiz, bajar, correr, bajar_obs, vivo_obs, subir_obs)
            origen = r.pop("origen")
            if origen is not None:  # AL_DIA: nada que instalar
                instalar(aut, origen, raiz)
            hechos.append(r)
        except VotosError as e:
            fallos.append(str(e))
        except OSError as exc:
            fallos.append(f"INSTALACION_FALLIDA {aut}: {type(exc).__name__}: {exc}")
        except Exception as exc:  # noqa: BLE001 - JSON o calendario ilegibles, clave ausente…: ese par falla y los siguientes se procesan
            fallos.append(f"ERROR_INESPERADO {aut}: {type(exc).__name__}: {exc}")
    return hechos, fallos


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--items", nargs="+", required=True, help="aut:run, p. ej. aut02:47557396352")
    ap.add_argument("--trabajo", type=Path, required=True)
    a = ap.parse_args(argv)
    pares = []
    for it in a.items:
        aut, _, run = it.partition(":")
        if not re.fullmatch(r"aut[0-9]{2}:[0-9]+", it):  # ASCII estricto (isdigit() acepta dígitos Unicode)
            ap.error(f"elemento no válido: {it!r} (aut:run)")
        pares.append((aut, run))
    hechos, fallos = procesar(pares, a.trabajo)
    for r in hechos:
        print(f"VOTOS_AUT {r['aut']} run={r['run']} eleccion={r['eleccion']} procedencia={r['procedencia']} {'AL_DIA (sin cambios)' if r.get('al_dia') else 'ok'}")
    for f in fallos:
        print(f"::error::{f}")
    return 1 if fallos else 0

if __name__ == "__main__":
    raise SystemExit(main())
