#!/usr/bin/env python3
"""Huella del motor para checkpoints reutilizables (T-51).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.6.0
NOMBRE DE VERSIÓN: Huella de motor, contrato y política · por nombre lógico
FECHA: 2026-12-07
ESTADO: candidato
CAMBIOS: 1.6.0 (T-754) — las claves de engine_files (capas M04, M05 y motor2) son NOMBRES LÓGICOS
  (herramientas/rutas_logicas.py; hoy = la ruta de siempre) y cada fichero se lee en su ruta física; la política
  también se resuelve por nombre lógico. La capa motor2 se calcula aquí (`huella_motor2`, misma fórmula y mismas
  constantes que ddd_motor2.produccion.huella_motor, que no se toca porque su propio código entra en la huella motor2).
  Con el mapa identidad la salida es byte a byte la de 1.5.0 (tests/test_t754_huellas_nombre_logico.py).
  1.5.0 (T-687) — la capa M04 incluye ddd_core/escalera_d268.py: M04 escribe con él el certificado de la
  escalera junto a su salida y decide con él qué plan es la salida (la capa M05 ya lo incluye por el cierre de imports
  de modulos/05). Sin cambios en el resto de capas.
  1.4.0 (T-666b, PR-2) — la capa M04 incluye deslinde/componentes.py (clases insulares y reparto exacto de K que
  la formación global usa). Sin cambios en el resto de capas.
  1.3.0 (T-666b) — la capa M04 incluye deslinde/entradas.py (validación con código que la formación ejecuta
  antes de formar). Sin cambios en el resto de capas.
  1.2.0 (T-666) — la capa M04 incluye la formación global de Deslinde 1.4: deslinde/__init__.py,
  deslinde/formacion.py, todo deslinde/reglas/*.py (el núcleo que juzga la formación rápida y valida el plan),
  deslinde/exenciones.py y ddd_core/population_cap_exemptions.py (exenciones de techo que lee el núcleo). La sonda
  de la optimización NO entra: su código ya es la capa M05, y meterlo aquí invalidaría todos los checkpoints de
  formación con cada cambio de la optimización aunque la formación no cambie (solo decide en las provincias cuya
  formación rápida es inválida, y la optimización que se reutiliza encima se rehace igualmente al cambiar la M05).
  Sin cambios en el resto de capas.
  1.1.0 (T-216) — capa `motor2` solo con `--motor motor2` (o DDD_MOTOR=motor2): huella de ddd_motor2
  (ddd_motor2/produccion.huella_motor: código, tablas de naturalidad, función y N) y `motor: motor2`; la huella total la
  incluye. Con `m05` (por defecto) la salida es byte a byte la de 1.0.0. `comparar` en la etapa 6: si la capa motor2
  difiere (o una está y la otra no), CHECKPOINT_ENGINE_MISMATCH desde M05: un M06 de un modo no se reutiliza en el otro;
  los checkpoints M04/M05 valen en los dos modos (el canónico es el mismo).
  1.0.0 — versión inicial.
MOTIVO 1.6.0: T-754 / D-295: mover carpetas del motor (D-293) no debe cambiar ninguna huella ni invalidar checkpoints.
MOTIVO 1.5.0: T-687: un cambio del certificado de la escalera debe invalidar el M04, no solo el M05.
MOTIVO 1.4.0: T-666b: la formación global de las islas depende de deslinde.componentes.
MOTIVO 1.3.0: T-666b: modulos/04 valida sus entradas con Deslinde; un cambio de esa validación debe invalidar el M04.
MOTIVO 1.2.0: T-666: la formación (modulos/04) llama a Deslinde; sin esto un M04 de otra formación se reutilizaría.
MOTIVO 1.1.0: T-216, corte 5.0.0 paso 3: el motor 2 como P30 detrás del interruptor `motor: m05|motor2`.
MOTIVO: «Reutilizar progreso existente» restauraba checkpoints M04/M05/M06 hechos con otro motor, otro contrato u
  otra política (causa raíz nº 1 del catálogo: Las Palmas, run 41432561787; Murcia, CHECKPOINT_RUN_ID antiguo).
QUÉ HACE: calcula una huella por capas y la compara con la guardada en el checkpoint (compatibility/motor.json):
  - capa M04: sha256 del motor M04 (modulos/04_generar_semillas.py, ddd_core/m04_*.py, configuracion/m04_engine.json),
    de las secciones del contrato materializado que gobiernan M04 (meta.territory_id, territory_contract, validation,
    modulos.modulo_04_generar_semillas) y de los population_limits del territorio en la política;
  - capa M05: la huella de herramientas/huella_checkpoint_m05.py (ENGINE_FILES y configuración M05).
  `comparar` devuelve MATCH, CHECKPOINT_ENGINE_MISMATCH (con la etapa desde la que hay que rehacer: M04 o M05 y qué
  componente cambió) o CHECKPOINT_ENGINE_UNVERIFIED (checkpoint anterior a esta huella).
NO HACE: decidir qué checkpoint se usa (lo hace seleccionar_checkpoint_productivo.py).
ANTERIOR: legacy/herramientas/huella_checkpoint_motor_v1.5.0_20261207.py

Uso: python herramientas/huella_checkpoint_motor.py --params CONTRATO [--root-dir .] [--output compatibility/motor.json]
     [--motor m05|motor2]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath

import yaml

from herramientas.huella_checkpoint_m05 import build_fingerprint as build_m05_fingerprint
from herramientas.rutas_logicas import glob_logico, logico, ruta

ESQUEMA = "ddd.checkpoint-engine/1.0"
POLITICA = "configuracion/politica_generacion_territorial_2025.yaml"
M04_FICHEROS_FIJOS = ("modulos/04_generar_semillas.py", "configuracion/m04_engine.json",
                      "paquetes/deslinde/src/deslinde/__init__.py",
                      "paquetes/deslinde/src/deslinde/formacion.py",
                      "paquetes/deslinde/src/deslinde/entradas.py",
                      "paquetes/deslinde/src/deslinde/componentes.py",
                      "paquetes/deslinde/src/deslinde/exenciones.py",
                      "ddd_core/population_cap_exemptions.py",
                      "ddd_core/escalera_d268.py")
# T-666: todo el núcleo de reglas que importa la formación global (modelo, evaluar, criterios, __init__…)
M04_GLOB_DESLINDE = "paquetes/deslinde/src/deslinde/reglas/*.py"
M04_GLOB = "ddd_core/m04_*.py"
MATCH = "MATCH"
MISMATCH = "CHECKPOINT_ENGINE_MISMATCH"
UNVERIFIED = "CHECKPOINT_ENGINE_UNVERIFIED"
MOTORES = ("m05", "motor2")


def motor_pedido(motor: str | None = None) -> str:
    """Interruptor de P30: argumento, si no DDD_MOTOR, si no m05. Un valor desconocido falla cerrado."""
    m = (motor or os.environ.get("DDD_MOTOR") or "m05").strip()
    if m not in MOTORES:
        raise ValueError(f"motor desconocido: {m!r} (uno de {MOTORES})")
    return m


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canon(data) -> bytes:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")


def ficheros_motor_m04(root_dir: Path) -> list[str]:
    """Nombres lógicos de los ficheros de la capa M04 (fijos en su orden, después cada glob ordenado)."""
    rels = [r for r in M04_FICHEROS_FIJOS if ruta(root_dir, r).is_file()]
    rels += sorted(glob_logico(root_dir, M04_GLOB))
    rels += sorted(glob_logico(root_dir, M04_GLOB_DESLINDE))
    return rels


def _limites_politica(root_dir: Path, territory_id: str | None, politica: str) -> dict | None:
    fichero = ruta(root_dir, politica)
    if not territory_id or not fichero.is_file():
        return None
    datos = yaml.safe_load(fichero.read_text(encoding="utf-8")) or {}
    return ((datos.get("territories") or {}).get(territory_id) or {}).get("population_limits")


def build_fingerprint(*, params: Path, root_dir: Path = Path("."), politica: str = POLITICA,
                      motor: str | None = None) -> dict:
    root_dir = root_dir.resolve()
    params_path = params if params.is_absolute() else root_dir / params
    cfg = yaml.safe_load(params_path.read_text(encoding="utf-8")) or {}
    tid = (cfg.get("meta") or {}).get("territory_id")
    contrato_m04 = {
        "territory_id": tid,
        "territory_contract": cfg.get("territory_contract") or {},
        "validation": cfg.get("validation") or {},
        "modulo_04_generar_semillas": (cfg.get("modulos") or {}).get("modulo_04_generar_semillas") or {},
    }
    m04 = {
        "engine_files": {rel: _sha(ruta(root_dir, rel).read_bytes()) for rel in ficheros_motor_m04(root_dir)},
        "contract_sha256": _sha(_canon(contrato_m04)),
        "policy_population_limits_sha256": _sha(_canon(_limites_politica(root_dir, tid, politica))),
    }
    m04["fingerprint"] = _sha(_canon(m04))
    m05 = build_m05_fingerprint(params=params, root_dir=root_dir)
    payload = {"schema": ESQUEMA, "territory_id": tid, "m04": m04,
               "m05": {"fingerprint": m05["fingerprint"], "engine_files": m05["engine_files"],
                       "m05_config_sha256": m05["m05_config_sha256"]}}
    if motor_pedido(motor) == "motor2":
        payload["motor"] = "motor2"
        payload["motor2"] = huella_motor2(root_dir)
        payload["fingerprint"] = _sha(_canon({"m04": m04["fingerprint"], "m05": m05["fingerprint"],
                                              "motor2": payload["motor2"]["fingerprint"]}))
        return payload
    payload["fingerprint"] = _sha(_canon({"m04": m04["fingerprint"], "m05": m05["fingerprint"]}))
    return payload


def huella_vigente(t: str, root_dir: Path) -> dict:
    """= ddd_motor2.produccion.huella_vigente con la ruta del vigente como nombre lógico."""
    from ddd_motor2.vigente import vigente_publicado  # noqa: PLC0415  (solo en el modo motor2)
    root_dir = Path(root_dir)
    v = vigente_publicado(t, root_dir)
    return {"territorio": t, "run": v.run,
            "ruta": logico(v.ruta.relative_to(root_dir).as_posix()) if v.ruta else None,
            "sha256": _sha(v.ruta.read_bytes()) if v.ruta else None, **({"motivo": v.motivo} if v.motivo else {})}


def huella_motor2(root_dir: Path, territorio: str | None = None, funcion: str | None = None,
                  cadenas: int | None = None) -> dict:
    """Capa motor2 (= ddd_motor2.produccion.huella_motor, misma fórmula, constantes y orden) con nombres lógicos.
    produccion.py no se modifica: su propio contenido entra en esta huella."""
    from ddd_motor2 import produccion as p2  # noqa: PLC0415  (solo en el modo motor2)
    root_dir = Path(root_dir)
    funcion = p2.FUNCION if funcion is None else funcion
    cadenas = p2.CADENAS if cadenas is None else cadenas
    rels = sorted((r for d in ("ddd_motor2", p2.DESLINDE) for r in glob_logico(root_dir, d + "/*.py", recursivo=True)
                   if "__pycache__" not in PurePosixPath(r).parts), key=PurePosixPath)
    for patron in p2.DATOS_NATURALIDAD:
        rels += sorted(glob_logico(root_dir, patron), key=PurePosixPath)
    engine = {r: _sha(ruta(root_dir, r).read_bytes()) for r in rels}
    payload = {"motor": "motor2", "funcion": funcion, "cadenas": int(cadenas), "engine_files": engine}
    if territorio:
        payload["vigente"] = huella_vigente(territorio, root_dir)
    payload["fingerprint"] = _sha(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8"))
    return payload


def _diferencias_m04(guardada: dict, actual: dict) -> list[str]:
    g, a = guardada.get("m04") or {}, actual["m04"]
    out = []
    if (g.get("engine_files") or {}) != a["engine_files"]:
        cambiados = sorted(set(g.get("engine_files") or {}) ^ set(a["engine_files"]) | {
            k for k in a["engine_files"] if (g.get("engine_files") or {}).get(k) not in (None, a["engine_files"][k])})
        out.append("motor M04 (" + ", ".join(cambiados[:6]) + ")")
    if g.get("contract_sha256") != a["contract_sha256"]:
        out.append("contrato materializado")
    if g.get("policy_population_limits_sha256") != a["policy_population_limits_sha256"]:
        out.append("population_limits de la política")
    return out or ["huella M04"]


def comparar(guardada: dict | None, actual: dict, etapa: int) -> dict:
    """Compara la huella guardada en un checkpoint de la etapa `etapa` (4, 5 o 6) con la actual."""
    if etapa < 4:
        return {"status": MATCH, "detail": "checkpoint anterior a M04: sin huella de motor"}
    if not guardada or guardada.get("schema") != ESQUEMA:
        return {"status": UNVERIFIED, "invalidate_from": None,
                "detail": "checkpoint sin compatibility/motor.json (anterior a T-51): motor no verificable"}
    if (guardada.get("m04") or {}).get("fingerprint") != actual["m04"]["fingerprint"]:
        return {"status": MISMATCH, "invalidate_from": "M04", "differences": _diferencias_m04(guardada, actual),
                "detail": "M04 hecho con otro motor, contrato o política: se rehace desde M04"}
    if etapa >= 5 and (guardada.get("m05") or {}).get("fingerprint") != actual["m05"]["fingerprint"]:
        return {"status": MISMATCH, "invalidate_from": "M05", "differences": ["motor o configuración M05"],
                "detail": "M05/M06 hechos con otro motor M05: se reutiliza M04 y se rehace desde M05"}
    if etapa >= 6 and (guardada.get("motor2") or {}).get("fingerprint") != (actual.get("motor2") or {}).get("fingerprint"):
        return {"status": MISMATCH, "invalidate_from": "M05",
                "differences": [f"P30 {guardada.get('motor') or 'm05'} → {actual.get('motor') or 'm05'}"],
                "detail": "M06 hecho con otro P30 (m05 o motor 2 distinto): se reutiliza M04/M05 y se rehace M06"}
    return {"status": MATCH, "invalidate_from": None}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--params", required=True, type=Path)
    ap.add_argument("--root-dir", default=".", type=Path)
    ap.add_argument("--output", type=Path)
    ap.add_argument("--motor", default=None, help="m05 (por defecto) | motor2; si falta, DDD_MOTOR")
    a = ap.parse_args()
    from herramientas.rutas_logicas import raiz_motor  # el flujo pasa la raíz del repositorio; el motor vive en motor/ (T-754)
    raiz = raiz_motor(a.root_dir)
    params = a.params
    if not params.is_absolute() and not (raiz / params).is_file() and params.is_file():
        params = params.resolve()  # `--params` ya relativo al directorio actual (motor/territorios/...)
    texto = json.dumps(build_fingerprint(params=params, root_dir=raiz, motor=a.motor), ensure_ascii=False,
                       indent=2) + "\n"
    if a.output:
        a.output.parent.mkdir(parents=True, exist_ok=True)
        a.output.write_text(texto, encoding="utf-8")
    else:
        print(texto, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
