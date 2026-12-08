"""Comparación de la fuente que habilita la puerta de generación de P20 con el paquete SOURCE_PACKAGE_* del run.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
FECHA: 2026-12-03
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: T-686. Sin artefacto de evidencia explícito, la puerta («Validar puerta efectiva antes de Formación inicial»)
  tomaba la fuente del propio catálogo (`preparation_evidence`) y la validaba contra el contrato del mismo catálogo: se
  comparaba consigo misma (nac43: catálogo con evidencia 2023 y paquete 2025 del run, puerta en verde). Ahora la fuente
  del catálogo se compara con SOURCE_PACKAGE_RUN_ID / _ARTIFACT_NAME / _ARTIFACT_SHA256 del territorio y la edición.
"""
from __future__ import annotations


def _sha(valor: object) -> str:
    return str(valor or "").strip().lower().removeprefix("sha256:")


def motivo_paquete(preparation_evidence: dict | None, *, run_id: str, artifact_name: str, artifact_sha256: str) -> str | None:
    """None si la fuente del catálogo coincide con el paquete declarado; si no, el motivo del rojo."""
    run_id, artifact_name, sha = str(run_id or "").strip(), str(artifact_name or "").strip(), _sha(artifact_sha256)
    if not (run_id and artifact_name and sha):
        return "sin paquete territorial declarado (SOURCE_PACKAGE_RUN_ID/ARTIFACT_NAME/ARTIFACT_SHA256 incompletos)"
    prep = preparation_evidence or {}
    if str(prep.get("run_id") or "") != run_id:
        return f"run de la fuente del catálogo ({prep.get('run_id')}) distinto del paquete ({run_id})"
    if str(prep.get("artifact_name") or "") != artifact_name:
        return f"artefacto de la fuente del catálogo ({prep.get('artifact_name')}) distinto del paquete ({artifact_name})"
    if _sha(prep.get("artifact_sha256")) != sha:
        return "sha256 de la fuente del catálogo distinto del paquete"
    return None
