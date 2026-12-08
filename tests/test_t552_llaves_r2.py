"""Custodia de llaves de R2 en los workflows (T-552, D-217; D-287: propietario 05-12, chat del Coordinador).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-05 · ESTADO: candidato
CAMBIOS 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: criterio de T-552 aprobado por el propietario: las llaves de R2 no llegan a quien no las necesita y las PR no las ven.
  El test recorre los workflows sin tocarlos y hace dos cosas: (1) la lista de jobs con llaves
  (`motor/configuracion/llaves_r2_jobs.tsv`) solo puede encoger: un job nuevo con llaves falla hasta que el propietario lo apruebe
  en esa lista; (2) en los workflows que se disparan con `pull_request`, un job con llaves de R2 (salvo las del bucket de
  pruebas, `R2_PRUEBAS_*`) debe declarar entorno o excluir el evento `pull_request` en su `if`; las excepciones actuales
  están nombradas aquí con su motivo y no pueden crecer.
No mira valores de secretos ni los lee: solo qué jobs los nombran.
"""
from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
LISTA = ROOT / "motor/configuracion" / "llaves_r2_jobs.tsv"
# Llaves de verdad: R2_* salvo el identificador de cuenta, y AWS_*. `vars.*` no son secretos.
LLAVE = re.compile(r"secrets\.((?:R2_(?!ACCOUNT_ID)|AWS_)[A-Z0-9_]+)")
PRUEBAS = "R2_PRUEBAS_"
# Jobs de workflows con `pull_request` que nombran llaves de R2 sin entorno ni exclusión del evento en su `if`. Hoy el
# único control es el `if` que depende de `comprobar.outputs.lanzar` (no excluye `pull_request` por escrito). No crece:
# cerrarlos (entorno o `github.event_name != 'pull_request'`) es trabajo de T-554/T-550 y toca workflows.
EXCEPCIONES_PR = {
    ("p00-campana.yml", "cierre_rama"): "lo gobierna `comprobar.outputs.lanzar`; revisar que no corra en PR con llaves",
    ("p00-campana.yml", "resultado"): "agrega resultados con `!cancelled()`; revisar qué lee de R2 en PR",
    ("p00-campana.yml", "recuperar"): "depende de `recuperacion`, que sí excluye `pull_request`; falta decirlo en su propio `if`",
}
SOLO_FUERA_DE_PR = re.compile(r"github\.event_name\s*(!=\s*'pull_request'|==\s*'(push|workflow_dispatch|schedule)')")


def _workflows():
    for f in sorted(WORKFLOWS.glob("*.yml")):
        yield f.name, yaml.safe_load(f.read_text(encoding="utf-8"))


def _eventos(d) -> set[str]:
    on = d.get(True) if True in d else d.get("on")
    if isinstance(on, dict):
        return set(on)
    return {on} if isinstance(on, str) else set(on or [])


def _entorno(job) -> str | None:
    e = job.get("environment")
    return e.get("name") if isinstance(e, dict) else e


def _jobs_con_llaves():
    """(workflow, job) -> (llaves, entorno, `if`, eventos del workflow)."""
    out = {}
    for nombre, d in _workflows():
        for j, v in (d.get("jobs") or {}).items():
            llaves = sorted(set(LLAVE.findall(json.dumps(v, default=str))))
            heredadas = v.get("secrets") == "inherit"
            if llaves or heredadas:
                out[(nombre, j)] = (llaves, _entorno(v), str(v.get("if") or ""), _eventos(d), heredadas)
    return out


def _pasos_con_llaves_controlados(nombre_job) -> bool:
    """Todos los pasos que nombran llaves excluyen `pull_request` (en su `if` o dejando la llave vacía en PR)."""
    wf, job = nombre_job
    pasos = (yaml.safe_load((WORKFLOWS / wf).read_text(encoding="utf-8"))["jobs"][job].get("steps") or [])
    con_llaves = [p for p in pasos if LLAVE.search(json.dumps(p, default=str))]
    if not con_llaves:
        return False  # las llaves están en el entorno del job: solo vale su `if` o su entorno
    return all(SOLO_FUERA_DE_PR.search(str(p.get("if") or "")) or "event_name != 'pull_request' && secrets." in json.dumps(p, default=str)
               for p in con_llaves)


def _lista():
    filas = set()
    for linea in LISTA.read_text(encoding="utf-8").splitlines():
        if linea.strip() and not linea.startswith("#"):
            filas.add(tuple(linea.split("\t")[:2]))
    return filas


class LlavesDeR2(unittest.TestCase):
    def test_la_lista_de_jobs_con_llaves_solo_encoge(self):
        reales = set(_jobs_con_llaves())
        nuevos = sorted(reales - _lista())
        self.assertEqual(nuevos, [], "job nuevo que nombra llaves de R2 (o hereda secretos): no se añade a "
                                     "motor/configuracion/llaves_r2_jobs.tsv sin aprobación del propietario")
        quitados = sorted(_lista() - reales)
        self.assertEqual(quitados, [], "ya no leen llaves: quita su fila de motor/configuracion/llaves_r2_jobs.tsv (la lista solo encoge)")

    def test_en_los_workflows_con_pull_request_las_llaves_van_con_entorno_o_sin_pr(self):
        sin_control = set()
        for (wf, job), (llaves, entorno, cond, eventos, heredadas) in _jobs_con_llaves().items():
            if "pull_request" not in eventos:
                continue
            if not [k for k in llaves if not k.startswith(PRUEBAS)] and not heredadas:
                continue  # solo llaves del bucket de pruebas
            if entorno or SOLO_FUERA_DE_PR.search(cond) or _pasos_con_llaves_controlados(nombre_job=(wf, job)):
                continue
            sin_control.add((wf, job))
        self.assertEqual(sorted(sin_control - set(EXCEPCIONES_PR)), [],
                         "job con llaves de R2 en un workflow con pull_request, sin entorno ni exclusión del evento")
        self.assertEqual(sorted(set(EXCEPCIONES_PR) - sin_control), [],
                         "ya está controlado: quita la excepción de EXCEPCIONES_PR (no puede crecer)")

    def test_la_prueba_de_humo_de_p00_no_recibe_las_llaves(self):
        """T-677 (T-552): el paso «Semáforo por territorio» recibe vacías las llaves de R2 en `pull_request`."""
        texto = (WORKFLOWS / "p00-campana.yml").read_text(encoding="utf-8")
        self.assertIn("pull_request", texto)
        for esperado in (
            "AWS_ACCESS_KEY_ID: ${{ github.event_name != 'pull_request' && secrets.R2_ACCESS_KEY_ID || '' }}",
            "AWS_SECRET_ACCESS_KEY: ${{ github.event_name != 'pull_request' && secrets.R2_SECRET_ACCESS_KEY || '' }}",
            "R2_BUCKET: ${{ github.event_name != 'pull_request' && vars.R2_BUCKET || '' }}",
        ):
            self.assertIn(esperado, texto)


if __name__ == "__main__":
    unittest.main()
