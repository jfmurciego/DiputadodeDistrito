#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Comparación de huellas del motor entre dos árboles y frente a los checkpoints de R2 (T-754, D-295).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Puerta de huellas de la mudanza del motor
FECHA: 2026-12-07
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: condición (c) del Coordinador para el paso 2 de T-754: la comparación con el worktree de origin/main (las 615
  salidas del paso 1) y con los checkpoints reales de R2 se versiona y la ejecuta el Operador con un job de solo lectura
  (P80, alcance «huellas del motor») ANTES de fusionar la mudanza.
QUÉ HACE:
  volcar --arbol DIR [--salida F]  con el código y los ficheros de DIR (antes o después de mover: la raíz del motor es
      DIR/motor si existe, si no DIR), para cada contrato de los 71 territorios (nac01-52, aut01-19): sha256 del texto que
      escribiría p20 en compatibility/m05.json y motor.json (m05 y motor2) y del plan de reanudación (motor2 y m05); y la
      huella de ddd_motor2.produccion.huella_motor() (global) y huella_motor(territorio=t) (la de P30.json, por
      territorio). Cada cálculo corre en un proceso aparte con la raíz del motor como cwd y sys.path.
  comparar A B                     sale con 1 si algún valor difiere o falta (imprime cuántas y cuáles).
  r2 --volcado A [--volcado B] [--dias 14]   lee de R2 (solo lectura: list-objects y el `.indice` de cada producto)
      los checkpoints ddd-state-<run>-M04/M05/M06 de los últimos `--dias`; del índice toma el sha256 guardado de
      compatibility/motor.json y m05.json y el contrato (territorio y edición); dice MATCH si coincide con el del volcado.
      Con dos volcados, sale con 1 si el veredicto de algún checkpoint difiere entre ellos.
NO HACE: escribir en R2 ni en el repositorio; decidir la fusión.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

TERRITORIOS = [f"nac{i:02d}" for i in range(1, 53)] + [f"aut{i:02d}" for i in range(1, 20)]
_CALCULO = r'''
import hashlib, json, sys
from pathlib import Path
root = Path.cwd()
from herramientas import huella_checkpoint_m05 as m05, huella_checkpoint_motor as motor, reanudacion as r
from ddd_motor2 import produccion
def sha(d):
    return hashlib.sha256((json.dumps(d, ensure_ascii=False, indent=2) + "\n").encode("utf-8")).hexdigest()
out = {"produccion.huella_motor": {"sha256": sha(produccion.huella_motor()), "fingerprint": produccion.huella_motor()["fingerprint"]}}
for t in sys.argv[1:]:
    p30 = produccion.huella_motor(territorio=t)
    out[f"{t}:p30_motor2"] = {"sha256": sha(p30), "fingerprint": p30["fingerprint"]}
    for c in sorted((root / "territorios" / t / "config").glob(f"{t}_*.yaml")):
        rel, ed = c.relative_to(root), c.stem.rsplit("_", 1)[1]
        for nombre, d in (("m05", m05.build_fingerprint(params=rel, root_dir=root)),
                          ("motor_m05", motor.build_fingerprint(params=rel, root_dir=root, motor="m05")),
                          ("motor_motor2", motor.build_fingerprint(params=rel, root_dir=root, motor="motor2")),
                          ("reanudacion_motor2", r.plan(root, t, ed, r.AlmacenMemoria(), fuentes="0" * 64)),
                          ("reanudacion_m05", r.plan(root, t, ed, r.AlmacenMemoria(), fuentes="0" * 64,
                                                     parametros={"M05": {"motor": "m05"}}))):
            out[f"{t}_{ed}:{nombre}"] = {"sha256": sha(d), "fingerprint": d.get("fingerprint") or
                                         "|".join(e["huella"] for e in d.get("etapas", []))}
print(json.dumps(out, sort_keys=True))
'''


def raiz_motor(arbol: Path) -> Path:
    arbol = Path(arbol).resolve()
    return arbol / "motor" if (arbol / "motor" / "herramientas" / "huella_checkpoint_motor.py").is_file() else arbol


def volcar(arbol: Path, territorios: list[str] = TERRITORIOS) -> dict:
    root = raiz_motor(arbol)
    env = dict(os.environ, PYTHONPATH=str(root), PYTHONHASHSEED="0")
    p = subprocess.run([sys.executable, "-c", _CALCULO, *territorios], cwd=root, env=env, capture_output=True, text=True)
    if p.returncode != 0:
        raise SystemExit(f"HUELLAS_VOLCADO_FALLO ({root}): {p.stderr.strip()[-2000:]}")
    return json.loads(p.stdout)


def comparar(a: dict, b: dict) -> list[str]:
    return [f"{k}: {a.get(k, {}).get('sha256', 'FALTA')[:12]} != {b.get(k, {}).get('sha256', 'FALTA')[:12]}"
            for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]


_CONTRATO = re.compile(r"(?:^|/)((?:nac|aut)\d{2})_(\d{4})_m0\d")
_CHECKPOINT = re.compile(r"/ddd-state-(\d+)-(M0[456])(?:-[\w.-]+)?\.tar\.gz\.indice$")


def checkpoints_r2(dias: int) -> list[dict]:
    """Checkpoints M04-M06 de R2 de los últimos `dias` (solo lectura): run, etapa, contrato y sha256 guardados."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from herramientas.producto_ci_r2 import _aws, _config  # noqa: PLC0415
    cfg = _config()
    p = _aws(["s3api", "list-objects-v2", "--bucket", cfg["bucket"], "--prefix", "ci-productos/territorial/",
              "--output", "json"], cfg)
    limite = time.time() - dias * 86400
    salida = []
    for obj in (json.loads(p.stdout or "{}").get("Contents") or []):
        m = _CHECKPOINT.search(obj["Key"])
        if not m or time.mktime(time.strptime(obj["LastModified"][:19], "%Y-%m-%dT%H:%M:%S")) < limite:
            continue
        texto = _aws(["s3", "cp", f"s3://{cfg['bucket']}/{obj['Key']}", "-"], cfg).stdout
        guardado, contrato = {}, None
        for linea in texto.splitlines():
            sha, _, rel = linea.partition("  ")
            if rel in ("compatibility/motor.json", "compatibility/m05.json"):
                guardado[rel.split("/")[1][:-5]] = sha
            c = _CONTRATO.search(rel)
            contrato = contrato or (c and f"{c.group(1)}_{c.group(2)}")
        salida.append({"clave": obj["Key"], "run": m.group(1), "etapa": m.group(2), "contrato": contrato, **guardado})
    return salida


def veredicto(cp: dict, volcado: dict) -> str:
    if not cp.get("contrato") or "motor" not in cp:
        return "SIN_HUELLA"
    motor_ok = cp["motor"] in {(volcado.get(f"{cp['contrato']}:motor_{m}") or {}).get("sha256") for m in ("m05", "motor2")}
    m05_ok = "m05" not in cp or cp["m05"] == (volcado.get(f"{cp['contrato']}:m05") or {}).get("sha256")
    return "MATCH" if motor_ok and m05_ok else "DISTINTA"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    v = sub.add_parser("volcar")
    v.add_argument("--arbol", required=True, type=Path)
    v.add_argument("--salida", type=Path)
    v.add_argument("--territorios", default="", help="códigos separados por comas (vacío = los 71)")
    c = sub.add_parser("comparar")
    c.add_argument("a", type=Path)
    c.add_argument("b", type=Path)
    r = sub.add_parser("r2")
    r.add_argument("--volcado", action="append", required=True, type=Path)
    r.add_argument("--dias", type=int, default=14)
    a = ap.parse_args(argv)
    if a.orden == "volcar":
        ts = [t for t in a.territorios.split(",") if t] or TERRITORIOS
        d = volcar(a.arbol, ts)
        texto = json.dumps(d, indent=1, sort_keys=True) + "\n"
        (a.salida.write_text(texto, encoding="utf-8") if a.salida else print(texto, end=""))
        print(f"HUELLAS_VOLCADO {raiz_motor(a.arbol)} salidas={len(d)}", file=sys.stderr)
        return 0
    if a.orden == "comparar":
        malas = comparar(json.loads(a.a.read_text(encoding="utf-8")), json.loads(a.b.read_text(encoding="utf-8")))
        for m in malas[:50]:
            print(f"HUELLA_DISTINTA {m}")
        print(f"HUELLAS_COMPARADAS distintas={len(malas)}")
        return 1 if malas else 0
    volcados = [json.loads(p.read_text(encoding="utf-8")) for p in a.volcado]
    cps = checkpoints_r2(a.dias)
    distintos = 0
    for cp in cps:
        vs = [veredicto(cp, vol) for vol in volcados]
        distintos += len(set(vs)) > 1
        print(f"CHECKPOINT {cp['run']} {cp['etapa']} {cp.get('contrato') or '—'} " + " ".join(vs))
    print(f"HUELLAS_R2 checkpoints={len(cps)} veredictos_distintos={distintos}")
    return 1 if distintos else 0


if __name__ == "__main__":
    raise SystemExit(main())
