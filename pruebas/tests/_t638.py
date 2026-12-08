"""T-638 (p00-campana.yml 1.4.0): deshace en memoria SOLO lo que añadió la comprobación de la batería de main.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
Quita el paso «CI de main (T-638)», el argumento `--ci-main` del paso de hechos y devuelve el tope del job a 20 minutos, para que
las equivalencias con versiones congeladas (test_t379_3c_manifiesto) sigan comparando el resto. Se aplica el primero (la más nueva).
"""
from __future__ import annotations

PASO = "CI de main (T-638)"
HECHOS = ('ci_main=()\n'  # el YAML ya quitó la sangría del bloque
          'if [[ -s .ddd-p00/ci_main.json ]]; then ci_main=(--ci-main .ddd-p00/ci_main.json); fi\n')


def deshacer_campana(d: dict) -> dict:
    """Devuelve p00-campana.yml como en la 1.3.0 (modifica `d`)."""
    job = d["jobs"]["comprobar"]
    antes = len(job["steps"])
    job["steps"] = [p for p in job["steps"] if p.get("name") != PASO]
    assert len(job["steps"]) == antes - 1, "falta el paso de T-638"
    assert job["timeout-minutes"] == 25
    job["timeout-minutes"] = 20
    p = next(p for p in job["steps"] if str(p.get("name", "")).startswith("Hechos de campaña"))
    assert HECHOS in p["run"] and '"${ci_main[@]}"' in p["run"], "falta `--ci-main` en los hechos"
    p["run"] = p["run"].replace(HECHOS, "").replace(' "${ci_main[@]}"', "")
    return d
