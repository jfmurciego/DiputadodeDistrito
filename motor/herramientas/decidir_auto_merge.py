#!/usr/bin/env python3
"""Decide si una PR se fusiona automáticamente (T-54b).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.2.3
NOMBRE DE VERSIÓN: Fusión solo con `pruebas` en success sobre el HEAD exacto y sin rutas protegidas
FECHA: 2026-12-08
ESTADO: candidato
CAMBIOS: 1.2.3 (T-762, D-293 fase 3): los tests protegidos pasan a `pruebas/tests/`; RUTAS_PROTEGIDAS lleva la ruta nueva y
  conserva la vieja (sin `pruebas/`), mismo criterio.
CAMBIOS 1.2.2 (T-550, revisor de #1392): `pruebas/tests/test_t550_enganche_revisor.py` (el test del enganche del revisor en P90) pasa a RUTAS_PROTEGIDAS.
CAMBIOS 1.2.1 (T-550): `motor/herramientas/exigir_revision.py` y su test pasan a RUTAS_PROTEGIDAS (aprobado por el propietario el 05-12).
CAMBIOS 1.2.0 (T-677, T-550): con --ficheros (GET pulls/<n>/files), NO si la PR toca una ruta protegida (RUTAS_PROTEGIDAS:
  workflows, ganchos y ajustes de agentes, esta herramienta y sus tests, controles obligatorios) o si la lista no
  cuadra con `changed_files` (o la PR no lo trae). Esas PR las fusiona el propietario.
MOTIVO 1.2.0: la fusión automática no debe aplicarse a los cambios que gobiernan la propia fusión y la CI.
CAMBIOS 1.1.0 (T-54c): con --suite solo cuenta el check-run `pruebas` de la check suite del run de «Pruebas de la
  Plataforma» que disparó la fusión (workflow_run.check_suite_id); un job `pruebas` de otro workflow no vale.
  Caso #458: lo fusionó la 1.0.0 del workflow, ejecutada por un `pull_request` con la referencia de merge anterior a #457;
  a la hora de la fusión (18:14:04) no existía `pruebas` para b833188c, y el que llegó (18:14:09) acabó en failure.
MOTIVO: auto-merge.yml 1.0.0 fusionó #453 y #454 sin `pruebas`: con el token de la app ddd-registro (actor exento del
  ruleset) la PR salía «clean» al instante y la rama «si ya está clean, fusiona» se saltaba el check obligatorio.
QUÉ HACE: con el JSON de la PR (GET pulls/<n>) y el de los check-runs `pruebas` del SHA (GET commits/<sha>/check-runs
  ?check_name=pruebas), devuelve FUSIONAR solo si la PR está abierta, no es borrador, va a main, sale del propio
  repositorio, no lleva `no-automerge`, su HEAD es el SHA evaluado y el último check-run `pruebas` de ese SHA está
  completed/success. Pendiente → ESPERAR; failure o cualquier otra cosa → NO. Nunca mira mergeable_state.
ANTERIOR: archivo/legacy/herramientas/decidir_auto_merge_v1.2.2_20261208.py
ANTERIOR (1.2.2): archivo/legacy/herramientas/decidir_auto_merge_v1.2.1_20261206.py
ANTERIOR (1.2.1): archivo/legacy/herramientas/decidir_auto_merge_v1.2.0_20261203.py

Uso: python motor/herramientas/decidir_auto_merge.py --pr pr.json --checks checks.json --sha SHA --repo owner/repo [--ficheros f.json]
Salida: una línea JSON {"decision": "FUSIONAR|ESPERAR|NO", "motivo": "..."}; código 0 siempre.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

CHECK = "pruebas"
ETIQUETA = "no-automerge"
# Prefijos (o rutas exactas) que nunca se fusionan solos: los cambia el propietario.
RUTAS_PROTEGIDAS = (".github/", ".claude/hooks/", ".claude/settings", ".claude/agents/", "CODEOWNERS",
                    "motor/herramientas/decidir_auto_merge.py", "motor/herramientas/exigir_revision.py",
                    "motor/configuracion/controles_obligatorios.yaml", "pruebas/tests/test_controles_obligatorios.py", "pruebas/tests/test_auto_merge.py",
                    "pruebas/tests/test_t596_paut.py", "pruebas/tests/test_t550_exigir_revision.py", "pruebas/tests/test_t550_enganche_revisor.py",
                    # T-762: rutas viejas conservadas  mudanza:vieja
                    "tests/test_controles_obligatorios.py", "tests/test_auto_merge.py", "tests/test_t596_paut.py",  # mudanza:vieja
                    "tests/test_t550_exigir_revision.py", "tests/test_t550_enganche_revisor.py")  # mudanza:vieja


def protegidas(ficheros: list) -> list:
    rutas = set()
    for f in ficheros:
        for clave in ("filename", "previous_filename"):
            if f.get(clave):
                rutas.add(f[clave])
    return sorted(r for r in rutas if r.startswith(RUTAS_PROTEGIDAS))


def decidir(pr: dict, checks: dict, sha: str, repo: str, suite: int | None = None,
            ficheros: list | None = None) -> dict:
    def r(decision, motivo):
        return {"decision": decision, "motivo": motivo}

    if pr.get("state") != "open" or pr.get("merged"):
        return r("NO", "la PR no está abierta")
    if pr.get("draft"):
        return r("NO", "borrador")
    if (pr.get("base") or {}).get("ref") != "main":
        return r("NO", "no va a main")
    if ((pr.get("head") or {}).get("repo") or {}).get("full_name") != repo:
        return r("NO", "sale de un fork")
    if ETIQUETA in {l.get("name") for l in pr.get("labels") or []}:
        return r("NO", f"etiqueta {ETIQUETA}")
    if (pr.get("head") or {}).get("sha") != sha:
        return r("NO", "el HEAD de la PR ya no es el SHA evaluado")
    if ficheros is not None:
        if not isinstance(pr.get("changed_files"), int) or len(ficheros) != pr["changed_files"]:
            return r("NO", f"lista de ficheros incompleta ({len(ficheros)} de {pr.get('changed_files')})")
        tocadas = protegidas(ficheros)
        if tocadas:
            return r("NO", "toca rutas protegidas (la fusiona el propietario): " + ", ".join(tocadas[:5]))
    runs = [c for c in (checks.get("check_runs") or [])
            if c.get("name") == CHECK and c.get("head_sha") == sha
            and (suite is None or (c.get("check_suite") or {}).get("id") == suite)]
    if not runs:
        return r("ESPERAR", f"sin check-run {CHECK} para {sha[:10]}" + (f" en la suite {suite}" if suite else ""))
    ultimo = max(runs, key=lambda c: (c.get("started_at") or "", c.get("id") or 0))
    if ultimo.get("status") != "completed":
        return r("ESPERAR", f"{CHECK} {ultimo.get('status')} en {sha[:10]}")
    if ultimo.get("conclusion") != "success":
        return r("NO", f"{CHECK} {ultimo.get('conclusion')} en {sha[:10]}")
    return r("FUSIONAR", f"{CHECK} success en {sha[:10]}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pr", type=Path, required=True)
    ap.add_argument("--checks", type=Path, required=True)
    ap.add_argument("--sha", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--suite", type=int, help="check_suite_id del run de «Pruebas de la Plataforma» que dispara")
    ap.add_argument("--ficheros", type=Path, help="JSON de GET pulls/<n>/files (lista completa)")
    a = ap.parse_args(argv)
    ficheros = json.loads(a.ficheros.read_text(encoding="utf-8")) if a.ficheros else None
    res = decidir(json.loads(a.pr.read_text(encoding="utf-8")), json.loads(a.checks.read_text(encoding="utf-8")),
                  a.sha, a.repo, a.suite, ficheros)
    print(json.dumps(res, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
