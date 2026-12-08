"""T-696: construye una copia de la raíz con las 52 circunscripciones del Congreso en estado final.

VERSIÓN: 1.0.1 · FECHA: 2026-12-02
CAMBIOS: 1.0.1 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/_catalogo_estado_final_v1.0.0_20261207.py
ANTERIOR (1.0.0): — (nuevo; test auxiliar, sin copia en archivo/legacy/)
CAMBIOS 1.0.0: simula lo que escribe una P10 con paquete nuevo y un cierre de P00 (57d95a62): catálogo (run, sha,
receipt, checkpoint M06, generation_enabled), receipt, producto territorial y su manifiesto M06, evaluación
pre-generación (ENABLED) y catálogo de procedencia regenerado. Los ficheros se enlazan (hardlink) y se reescriben
sin tocar el original.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
EXCLUIR = {".git", "__pycache__", ".pytest_cache"}


def _enlazar(origen: Path, destino: Path) -> None:
    destino.mkdir(parents=True, exist_ok=True)
    for e in os.scandir(origen):
        if e.name in EXCLUIR:
            continue
        d = destino / e.name
        if e.is_dir(follow_symlinks=False):
            _enlazar(Path(e.path), d)
        else:
            try:
                os.link(e.path, d)
            except OSError:
                shutil.copy2(e.path, d)


def _escribir(ruta: Path, texto: str) -> None:
    if ruta.exists():
        ruta.unlink()  # rompe el enlace: nunca se modifica el original
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")


def _sustituir_dir(src: Path, dst: Path, pares: list[tuple[str, str]]) -> None:
    for f in src.rglob("*"):
        if f.is_file():
            rel = f.relative_to(src)
            try:
                s = f.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            for a, b in pares:
                s = s.replace(a, b)
            _escribir(dst / rel, s)


def _json(ruta: Path) -> dict:
    return json.loads(ruta.read_text(encoding="utf-8"))


def aplicar_estado_final(raiz: Path) -> list[str]:
    """Pone nac01..nac52 preparadas (paquete nuevo) y cerradas (mapa M06 nuevo). Devuelve los ids tocados."""
    m = raiz / "motor" if (raiz / "motor").is_dir() else raiz  # T-754: las rutas del catálogo son relativas a motor/
    if Path(raiz).resolve().is_relative_to(ROOT.resolve()):  # T-754: nunca sobre el repositorio vivo (escribe datos de prueba)
        raise ValueError(f"aplicar_estado_final sobre el repositorio: {raiz}")
    cp = m / "configuracion/catalogo_preparacion.yaml"
    cat = yaml.safe_load(cp.read_text(encoding="utf-8"))
    tocados = []
    for t in cat["territories"]:
        tid = t["territory_id"]
        if not tid.startswith("nac"):
            continue
        i = int(tid[3:])
        ed = t["editions"]["2025"]
        prep = ed.get("preparation_evidence")
        if not prep:
            continue
        old, new = str(prep["run_id"]), str(46990000000 + i)
        old_sha, new_sha = prep["artifact_sha256"], hashlib.sha256(f"{tid}-paquete".encode()).hexdigest()
        pares = [(old, new), (old_sha, new_sha)]
        rp = prep.get("receipt_path")
        if rp and (m / rp).exists():
            _sustituir_dir((m / rp).parent, Path(str((m / rp).parent).replace(old, new)), pares)
            prep["receipt_path"] = rp.replace(old, new)
        prep["run_id"] = int(new) if isinstance(prep["run_id"], int) else new
        prep["artifact_sha256"] = new_sha
        if prep.get("artifact_name"):
            prep["artifact_name"] = prep["artifact_name"].replace(old, new)
        # contrato territorial (nac08_2025.yaml en 57d95a62): estado, habilitación y pre-M04
        cr = m / ed["contract_path"]
        c = yaml.safe_load(cr.read_text(encoding="utf-8"))
        c["meta"]["status"] = "generation_ready"
        c["territory_contract"]["status"] = "generation_ready"
        c["generation_state"].update(generation_enabled=True, pre_m04_run_id=int(new),
                                     pre_m04_source_commit="0" * 40,
                                     pre_m04_artifact_sha256=hashlib.sha256(f"{tid}-m03u".encode()).hexdigest())
        _escribir(cr, yaml.safe_dump(c, allow_unicode=True, sort_keys=False))
        # producto territorial + manifiesto M06 (lo que escribe el cierre de la P00)
        ev = ed.setdefault("evidence", {})
        prod_rel = ev.get("territorial_product")
        if prod_rel and (m / prod_rel).exists():
            prod = _json(m / prod_rel)
            viejo_m06 = str(prod["run_id"])
            man_old = m / prod["producer_manifest_path"]
            man_new_rel = f"territorios/{tid}/evidencia/generaciones_m06/{new}.json"
            s = man_old.read_text(encoding="utf-8").replace(viejo_m06, new).replace(old, new).replace(old_sha, new_sha)
            man = json.loads(s)
            if isinstance(man.get("inputs"), dict) and isinstance(man["inputs"].get("source_package_artifact"), dict):
                man["inputs"]["source_package_artifact"].update(run_id=int(new), artifact_sha256=new_sha,
                                                                artifact_name=prep.get("artifact_name"))
            if isinstance(man.get("contract"), dict):  # el manifiesto liga el SHA del contrato materializado
                man["contract"]["sha256"] = hashlib.sha256(cr.read_bytes()).hexdigest()
            if "manifest_sha256" in man:  # constancia autoverificable: se vuelve a sellar
                cuerpo = {k: v for k, v in man.items() if k != "manifest_sha256"}
                man["manifest_sha256"] = hashlib.sha256(json.dumps(
                    cuerpo, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
            _escribir(m / man_new_rel, json.dumps(man, indent=2, ensure_ascii=False) + "\n")
            prod.update(run_id=int(new), artifact_name=man["artifacts"]["m06"]["artifact_name"],
                        artifact_sha256=man["artifacts"]["m06"]["artifact_sha256"],
                        producer_manifest_path=man_new_rel)
            _escribir(m / prod_rel, json.dumps(prod, indent=2, ensure_ascii=False) + "\n")
        pf_rel = ev.setdefault("generation_preflight", f"territorios/{tid}/evidencia/catalogo/generation_preflight_2025.json")
        pf_path = m / pf_rel
        if pf_path.exists():
            pf = json.loads(pf_path.read_text(encoding="utf-8").replace(old, new).replace(old_sha, new_sha))
        else:
            pf = {"schema": "ddd.catalog-evidence/1.0", "kind": "generation_preflight", "territory_id": tid,
                  "edition": "2025", "source": {}}
        pf.update(run_id=int(new), decision="READY_FOR_FIRST_GENERATION", evaluation_status="ENABLED", stage="M03U")
        pf["source"].update(run_id=int(new), artifact_sha256=new_sha)
        pf["effective_gate"] = {"allowed": True, "route": "validated_pre_m04_topology"}
        _escribir(pf_path, json.dumps(pf, indent=2, ensure_ascii=False) + "\n")
        ed["last_valid_checkpoint"] = {"run_id": int(new), "stage": "M06"}
        ed["generation_enabled"] = True
        tocados.append(tid)
    _escribir(cp, yaml.safe_dump(cat, allow_unicode=True, sort_keys=False))
    return tocados


def construir(destino: Path) -> Path:
    _enlazar(ROOT, destino)
    aplicar_estado_final(destino)
    prov = destino / "motor/orchestracion/catalogo_procedencia.json"
    datos = prov.read_bytes()
    prov.unlink()  # rompe el enlace antes de que el generador lo reescriba en el sitio
    prov.write_bytes(datos)
    subprocess.run([sys.executable, "motor/herramientas/catalogo_procedencia.py", "--raiz", str(destino)],
                   cwd=destino, check=True, capture_output=True)
    return destino
