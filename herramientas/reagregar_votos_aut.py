#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regenera los votos de una autonómica vigente sobre el run M08 vigente, con las fuentes del INE bajadas de R2 por sha256 (T-747a).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.0 · FECHA: 2026-12-06 · ESTADO: candidato
CAMBIOS: 1.1.0 (T-747b): (1) vías de procedencia oficial con fuente en el repositorio (sha256 verificado por sus adaptadores): aut03 (SADEI, con el total oficial, su fuente, la excepción CERA de T-736 y `procedencia: oficial`, que la CLI no escribe) y aut18/aut19 (Interior, CERA derivado ≤ 2 % y cuadre con el total oficial, D-274); sin INE y sin R2. Sin cuadre válido, fallo cerrado, sin forzar. (2) P77 ya NO es todo o nada: cada par sale con su resultado y se instala si cuadra (instalación atómica por par: sustitución limpia con restauración del `.viejo`); el rc es 1 si falla alguno, sin bloquear a los demás. Se retiran `conservar` y `revertir`.
CAMBIOS: 1.0.2 (T-747a 2/2, revisor de #1412): `aut:run` se valida estricto en ASCII (`aut[0-9]{2}:[0-9]+`; `isdigit()` aceptaba dígitos Unicode).
CAMBIOS: 1.0.1 (T-747a 2/2, menores del revisor de #1411): `instalar` restaura el `.<aut>.viejo` si falta el destino antes de borrar nada (muerte del proceso entre los dos renames); `procesar` hace rollback de las comunidades ya instaladas si falla la instalación de otra (TODO O NADA también en la instalación).
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: legacy/herramientas/reagregar_votos_aut_v1.0.2_20261206.py
MOTIVO: tras cada P00 que cambia el run M08 vigente de una autonómica, los votos de `datos/resultados/doble_vuelta_autonomicas/<aut>/` quedan
  sobre el mapa anterior (`VOTOS_DE_OTRO_MAPA`, T-746). Reagregar exige el seccionado INE (2025 y el de la elección) y el padrón 65034, que la nube
  no puede bajar del INE (falta el intermedio FNMT): salen de R2 con el sha256 de `orchestracion/fuentes_r2.json`, nunca del INE directo.
QUÉ HACE: por cada `aut:run`, de forma independiente: (A) aut02, aut07 (Observatorio, secundaria) y aut12 (Xunta, oficial): baja de R2 (`fuente_r2.bajar`, sha256
  verificado) el seccionado de cada año necesario, el de 2025 y el padrón y ejecuta `reagregacion_autonomicas.py --mapa-vigente` o `reagregacion_autonomicas_oficial.py`
  en una carpeta temporal; (B) aut03 (SADEI) y aut18/aut19 (Interior): fuente del repositorio con su sha256 (sin R2 ni INE) y su adaptador; aut03 lleva el total oficial,
  su fuente, la excepción CERA de T-736 y `procedencia: oficial` (la CLI no los escribe), y el MANIFEST de comunidad derivado; (C) FALLA CERRADO si el cuadre oficial
  (`doble_vuelta_votos_aut.evaluar_eleccion`: D-17, D-274, total oficial con fuente) o `cuadre.ok` no son válidos, si el `run_m08` no es el pedido (o no es el vigente del
  registro del visor en la vía B), o si hay siglas sin homologar: no copia nada de ese par, sin forzar; (D) si cuadra, sustituye `<aut>/` de
  `datos/resultados/doble_vuelta_autonomicas/` por la salida (copia a un directorio de paso y renombra: un fichero viejo no sobrevive, un fallo no deja mezcla y se restaura el
  `.viejo` si murió entre los renames). Cada par sale con su resultado; el rc es 1 si falla alguno, sin bloquear a los demás. No escribe en R2 ni publica.
  Una comunidad con procedencia oficial sin vía aquí (gencat, etc.) → VIA_NO_SOPORTADA.
USO: python herramientas/reagregar_votos_aut.py --items aut02:47557396352 aut07:47557396352 aut12:47557396352 --trabajo DIR
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "herramientas"))
SALIDA = "datos/resultados/doble_vuelta_autonomicas"
FUENTES = "orchestracion/fuentes_r2.json"
INDICE_OBSERVATORIO = "fuentes/observatorio_autonomicas/index.json"
CALENDARIO = "configuracion/calendario_autonomicas.csv"
OFICIALES = {"aut12": "herramientas/reagregacion_autonomicas_oficial.py"}  # vías oficiales con adaptador propio aquí
# T-747b: vías oficiales cuya fuente está en el repositorio (el adaptador verifica su sha256): no bajan nada de R2 ni del INE.
FIJAS = {"aut03": "sadei", "aut18": "interior", "aut19": "interior"}
ELECCION_FIJA = "202305"
SADEI_FUENTE = "fuentes/sadei_asturias_2023/190426_votos_2023.csv"
# Decisión del propietario 05-12 (T-736): Asturias se acepta sin la evidencia del CERA. Solo condiciones de EVIDENCIA; el tope del 2 % y D-17 no se exceptúan.
EXCEPCION_CERA_ASTURIAS = {
    "condiciones": ["exclusion_documentada", "no_negativo", "participacion_menor_que_mesas"],
    "referencia": "decisión del propietario 05-12, aceptar Asturias sin la evidencia del CERA (docs/registro/2026-12-05_coordinador-estado-lecciones.md, PR #1349)",
}
OBSERVATORIO = "herramientas/reagregacion_autonomicas.py"


class VotosError(Exception):
    pass


def _procedencia_vigente(aut: str, raiz: Path) -> str | None:
    for f in sorted((raiz / SALIDA / aut).glob("[0-9]*/MANIFEST.json")):
        return json.loads(f.read_text(encoding="utf-8")).get("procedencia")
    return None


def _años(aut: str, raiz: Path) -> list[int]:
    """Años de seccionado histórico de la elección vigente de `aut` (como los calcula reagregacion_autonomicas)."""
    import csv
    indice = json.loads((raiz / INDICE_OBSERVATORIO).read_text(encoding="utf-8"))["sekzioak"]
    with open(raiz / CALENDARIO, encoding="utf-8", newline="") as f:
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


def _run_vigente(aut: str, raiz: Path) -> str:
    """Run del canonical_m08 vigente de `aut` en el registro del visor (el más reciente), sin tocar nada."""
    prods = json.loads((raiz / "orchestracion/publicaciones_visor.json").read_text(encoding="utf-8"))["products"]
    runs = [int(p["run_id"]) for p in prods if p.get("kind") == "canonical_m08" and p.get("id", "").startswith(f"m08-{aut}-") and str(p.get("run_id", "")).isdigit()]
    if not runs:
        raise VotosError(f"SIN_ELECCION_VIGENTE {aut}: sin canonical_m08 en el registro del visor")
    return str(max(runs))


def _escribir(ruta: Path, m: dict) -> None:
    ruta.write_text(json.dumps(m, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def _preparar_fija(aut: str, run: str, trabajo: Path, raiz: Path) -> dict:
    """Vías oficiales con la fuente en el repositorio (aut03 SADEI, aut18/aut19 Interior). Mismo contrato que `preparar`; sin cuadre válido, VotosError."""
    import doble_vuelta_votos_aut as dv
    if str(run) != _run_vigente(aut, raiz):
        raise VotosError(f"RUN_NO_ES_EL_VIGENTE {aut}: se pidió {run} y el vigente del registro es {_run_vigente(aut, raiz)}")
    tr = trabajo / aut
    salida = tr / "salida"
    shutil.rmtree(tr, ignore_errors=True)
    salida.mkdir(parents=True)
    destino = salida / aut / ELECCION_FIJA
    try:
        if FIJAS[aut] == "sadei":
            import adaptador_sadei_asturias_2023 as sadei
            ad = tr / "adaptador"
            m_ad = sadei.construir(raiz / SADEI_FUENTE, ad)
            fu = {"fuente": m_ad["fuente"]}
            fuera = {"votos_ausentes_no_repartidos": m_ad["votos_ausentes_no_repartidos"]}
            destino.mkdir(parents=True)
            m = dv.construir(aut, ELECCION_FIJA, run, ad / "municipios.csv", "municipio", destino, fu, fuera, raiz)
            m["procedencia"] = "oficial"
            m["cuadre"]["total_oficial"] = sum(m_ad["total_oficial"].values())
            m["cuadre"]["total_oficial_fuente"] = {"fichero": SADEI_FUENTE, "sha256": m_ad["fuente"]["sha256"]}
            m["cuadre"]["excepcion_cera"] = EXCEPCION_CERA_ASTURIAS
            _escribir(destino / "MANIFEST.json", m)
        else:
            import adaptador_infoelectoral_asambleas_2023 as interior
            m = interior.construir(aut, raiz / interior.ORIGEN_DIR, salida, raiz, run=run)
        ev = dv.evaluar_eleccion(m, raiz)
        if not ev["ok"]:
            raise VotosError(f"CUADRE_NO_OK {aut}: {ev.get('motivo', 'el cuadre oficial no es válido')} (no se fuerza)")
        if FIJAS[aut] == "sadei":  # el MANIFEST de comunidad de aut03 se deriva de su elección (aut18/aut19 no lo llevan)
            _escribir(salida / aut / "MANIFEST.json", dv.manifest_comunidad(salida / aut, raiz))
    except VotosError:
        raise
    except Exception as exc:  # noqa: BLE001 - fuente alterada, cuadre que no sale, composición ausente…: fallo cerrado
        raise VotosError(f"CUADRE_NO_OK {aut}: {type(exc).__name__}: {exc}") from exc
    return {"aut": aut, "run": str(run), "eleccion": ELECCION_FIJA, "procedencia": m.get("procedencia"), "origen": salida / aut}


def preparar(aut: str, run: str, trabajo: Path, raiz: Path = ROOT, bajar=_bajar_r2, correr=_correr) -> dict:
    """Reagrega `aut` sobre `run` en la carpeta de trabajo y comprueba; NO toca `raiz`. Devuelve {aut, run, eleccion, procedencia, origen}."""
    proc = _procedencia_vigente(aut, raiz)
    if aut in FIJAS:
        return _preparar_fija(aut, run, trabajo, raiz)
    if proc == "oficial" and aut not in OFICIALES:
        raise VotosError(f"VIA_NO_SOPORTADA {aut}: procedencia oficial sin adaptador en esta herramienta")
    herramienta = OFICIALES.get(aut, OBSERVATORIO)
    tr = trabajo / aut
    fuentes = [(f"seccionado_{año}.zip", tr / "historicos" / f"seccionado_{año}.zip") for año in _años(aut, raiz)]
    fuentes += [("seccionado_2025.zip", tr / "seccionado_2025.zip"), ("65034.csv.zip", tr / "65034.csv.zip")]
    for nombre, destino in fuentes:
        try:
            rc = bajar(nombre, destino)
        except Exception as exc:  # noqa: BLE001 - sin red o sin llaves: cualquier fallo de la bajada es fallo cerrado
            raise VotosError(f"FUENTE_R2 {nombre}: la bajada lanzó {type(exc).__name__}") from exc
        if rc != 0:
            raise VotosError(f"FUENTE_R2 {nombre}: sin copia verificada en R2 (rc {rc}{'; sha256 distinto' if rc == 53 else ''})")
    salida = tr / "salida"
    shutil.rmtree(salida, ignore_errors=True)
    salida.mkdir(parents=True)
    cmd = [sys.executable, str(raiz / herramienta), "--comunidad", aut, "--trabajo", str(tr), "--seccionado", str(tr / "seccionado_2025.zip"),
           "--padron", str(tr / "65034.csv.zip"), "--salida", str(salida)]
    if aut not in OFICIALES:
        cmd.append("--mapa-vigente")
    try:
        rc = correr(cmd)
    except Exception as exc:  # noqa: BLE001
        raise VotosError(f"CUADRE_NO_OK {aut}: la reagregación lanzó {type(exc).__name__}") from exc
    if rc != 0:
        raise VotosError(f"CUADRE_NO_OK {aut}: la reagregación terminó con error o el cuadre no es válido (no se fuerza)")
    if (salida / "siglas_sin_homologar.json").exists():
        raise VotosError(f"SIGLAS_SIN_HOMOLOGAR {aut}: hay siglas sin homologar; no se copia nada")
    mans = sorted((salida / aut).glob("[0-9]*/MANIFEST.json"))
    if len(mans) != 1:
        raise VotosError(f"SIN_ELECCION_VIGENTE {aut}: {len(mans)} MANIFEST de elección en la salida (debe haber 1)")
    m = json.loads(mans[0].read_text(encoding="utf-8"))
    if str(m.get("run_m08")) != str(run):
        raise VotosError(f"RUN_NO_ES_EL_VIGENTE {aut}: la reagregación usó el run {m.get('run_m08')} y se pidió {run}")
    if m.get("cuadre", {}).get("ok") is not True:
        raise VotosError(f"CUADRE_NO_OK {aut}: cuadre.ok no es verdadero")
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


def regenerar(aut: str, run: str, trabajo: Path, raiz: Path = ROOT, bajar=_bajar_r2, correr=_correr) -> dict:
    """Una comunidad: `preparar` + `instalar`. Lanza VotosError sin tocar `raiz` si algo no está en regla."""
    r = preparar(aut, run, trabajo, raiz, bajar, correr)
    instalar(aut, r.pop("origen"), raiz)
    return r


def procesar(pares: list[tuple[str, str]], trabajo: Path, raiz: Path = ROOT, bajar=_bajar_r2, correr=_correr) -> tuple[list[dict], list[str]]:
    """CADA PAR SU RESULTADO (T-747b): cada comunidad se prepara y, si cuadra, se instala (atómicamente: sustitución limpia con restauración del `.viejo`);
    un par que falla (cuadre, fuente, run) no bloquea a los demás. Devuelve (instalados, fallos); el rc de `main` es 1 si hay algún fallo."""
    hechos, fallos = [], []
    for aut, run in pares:
        try:
            r = preparar(aut, run, trabajo, raiz, bajar, correr)
            instalar(aut, r.pop("origen"), raiz)
            hechos.append(r)
        except VotosError as e:
            fallos.append(str(e))
        except OSError as exc:
            fallos.append(f"INSTALACION_FALLIDA {aut}: {type(exc).__name__}: {exc}")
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
        print(f"VOTOS_AUT {r['aut']} run={r['run']} eleccion={r['eleccion']} procedencia={r['procedencia']} ok")
    for f in fallos:
        print(f"::error::{f}")
    return 1 if fallos else 0

if __name__ == "__main__":
    raise SystemExit(main())
