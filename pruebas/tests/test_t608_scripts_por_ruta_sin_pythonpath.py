"""T-608 — los scripts que los workflows ejecutan por ruta (`python motor/herramientas/x.py`) importan `herramientas` sin PYTHONPATH.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.1 · FECHA: 2026-12-01 · ESTADO: candidato
CAMBIOS: 1.0.1 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t608_scripts_por_ruta_sin_pythonpath_v1.0.0_20261207.py
ANTERIOR (1.0.0): ninguna (fichero nuevo)
QUÉ PRUEBA: ejecutado por ruta, `sys.path[0]` es `motor/herramientas/` y no la raíz: `from herramientas import …` falla con
  ModuleNotFoundError salvo que el script ponga la raíz en `sys.path` (patrón `ROOT = Path(__file__).resolve().parents[2]`
  + `sys.path.insert(0, str(ROOT))`). Lo vio el segundo intento de Tarragona (run 46612238390, job 142521255569, paso
  «Paquete P10 desde R2»). (1) `p10_desde_r2.py preparar` por subprocess desde la raíz y sin PYTHONPATH sale con 0 y sin
  ModuleNotFoundError; (2) todo script que un job sin PYTHONPATH ejecuta por ruta pone la raíz en `sys.path` si él o un módulo hermano que
  importa usan `herramientas`, `ddd_core`, `ddd_ensemble` o `modulos` fuera de un `try … except ImportError`
  (caso de `promover_catalogo_operacional.py` → `persistir_estado_operativo_compartido`, p10-fuentes y p20-distritos).
"""
from __future__ import annotations

import ast
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
PAQUETES = {"herramientas", "ddd_core", "ddd_ensemble", "modulos"}
POR_RUTA = re.compile(r"\bpython3?\s+(?:-[A-Za-z]+\s+)*((?:motor/)?(?:herramientas|orchestracion)/[A-Za-z0-9_]+\.py)\b")  # T-754: motor/


def _entorno_limpio() -> dict:
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    for k in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "R2_BUCKET", "R2_ACCOUNT_ID", "GITHUB_OUTPUT"):
        env.pop(k, None)
    return env


def _scripts_por_ruta_sin_pythonpath() -> dict[str, str]:
    """script -> workflow:job, solo de los jobs (o pasos) de los workflows sin PYTHONPATH."""
    out: dict[str, str] = {}
    for wf in sorted((ROOT / ".github" / "workflows").glob("*.yml")):
        datos = yaml.safe_load(wf.read_text(encoding="utf-8")) or {}
        for nombre, job in (datos.get("jobs") or {}).items():
            if not isinstance(job, dict) or "PYTHONPATH" in (job.get("env") or {}):
                continue
            for paso in job.get("steps") or []:
                if "PYTHONPATH" in (paso.get("env") or {}):
                    continue
                for ruta in POR_RUTA.findall(paso.get("run") or ""):
                    out.setdefault(ruta, f"{wf.name}:{nombre}")
    return out


def _importa_sin_raiz(ruta: str, vistos: set[str] | None = None) -> list[str]:
    """Imports de paquetes de la raíz que fallarían por ruta; sigue los módulos hermanos (`import x` con motor/herramientas/x.py),
    porque por ruta `motor/herramientas/` sí está en sys.path y sus imports diferidos también corren."""
    vistos = vistos if vistos is not None else set()
    if ruta in vistos or not (ROOT / ruta).is_file():
        return []
    vistos.add(ruta)
    src = (ROOT / ruta).read_text(encoding="utf-8")
    if re.search(r"\.path\.(insert|append)|sys\.path\[", src):
        return []
    arbol = ast.parse(src)
    protegidas: set[int] = set()
    for n in ast.walk(arbol):
        if isinstance(n, ast.Try) and any(
            h.type is not None and re.search(r"ImportError|ModuleNotFound", ast.unparse(h.type)) for h in n.handlers
        ):
            for b in n.body:
                protegidas.update(x.lineno for x in ast.walk(b) if hasattr(x, "lineno"))
    malos = []
    for n in ast.walk(arbol):
        nombres = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""] if isinstance(n, ast.ImportFrom) and not n.level else []
        for nombre in nombres:
            top = nombre.split(".")[0]
            if top in PAQUETES and n.lineno not in protegidas:
                malos.append(f"{ruta}:{n.lineno} import {nombre}")
            hermano = (ROOT / ruta).parent / f"{top}.py"
            if top not in PAQUETES and hermano.is_file():
                malos += _importa_sin_raiz(str(hermano.relative_to(ROOT)), vistos)
    return malos


class ScriptsPorRutaSinPythonpath(unittest.TestCase):
    def test_p10_desde_r2_por_ruta_como_el_workflow(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run(
                [sys.executable, "motor/herramientas/p10_desde_r2.py", "preparar", "--territory", "territorio-inexistente-t608",
                 "--edition", "2025", "--population-year", "2025", "--section-year", "2025", "--out", str(Path(tmp) / "paquete")],
                cwd=ROOT, env=_entorno_limpio(), capture_output=True, text=True, timeout=120,
            )
        self.assertNotIn("ModuleNotFoundError", r.stderr, r.stderr)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("P10_R2_SIN_CONTRATO", r.stdout)

    def test_workflows_ejecutan_por_ruta_scripts_que_resuelven_la_raiz(self):
        scripts = _scripts_por_ruta_sin_pythonpath()
        self.assertIn("motor/herramientas/p10_desde_r2.py", scripts)  # la detección ve el paso que falló
        malos = [m for s in sorted(scripts) if (ROOT / s).is_file() for m in _importa_sin_raiz(s)]
        self.assertEqual(malos, [], "scripts ejecutados por ruta que importan paquetes de la raíz sin ponerla en sys.path")


if __name__ == "__main__":
    unittest.main()
