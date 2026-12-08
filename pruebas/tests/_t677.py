"""T-677 (p00-campana.yml 1.4.3): deshace en memoria SOLO lo que quita las claves de R2 a la prueba de humo.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-03 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
Devuelve el entorno del paso «Semáforo por territorio» a la 1.4.2 para que las equivalencias con versiones congeladas
(test_t379_3c_manifiesto) sigan comparando el resto. Se aplica el primero (la más nueva).
"""
from __future__ import annotations

PR = "github.event_name != 'pull_request' && "
ANTES = {
    "AWS_ACCESS_KEY_ID": "${{ secrets.R2_ACCESS_KEY_ID }}",
    "AWS_SECRET_ACCESS_KEY": "${{ secrets.R2_SECRET_ACCESS_KEY }}",
    "R2_ACCOUNT_ID": "${{ vars.R2_ACCOUNT_ID || secrets.R2_ACCOUNT_ID }}",
    "R2_BUCKET": "${{ vars.R2_BUCKET }}",
}


def deshacer_campana(d: dict) -> dict:
    """Devuelve p00-campana.yml como en la 1.4.2 (modifica `d`)."""
    paso = next(p for p in d["jobs"]["comprobar"]["steps"] if p.get("name") == "Semáforo por territorio")
    for clave, valor in ANTES.items():
        assert paso["env"][clave].startswith("${{ " + PR) and paso["env"][clave].endswith(" || '' }}"), f"falta la guarda de {clave}"
        paso["env"][clave] = valor
    return d
