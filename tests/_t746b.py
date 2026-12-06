"""T-746b (P40 1.15.0): deshace en memoria SOLO el `exit 1  # T-746b` del resumen de la subida a R2 (paso «Resumen de la subida a R2 (T-510)»).

Sirve a los tests de equivalencia con copias anteriores de P40 (la 1.12.1 y anteriores): quita del `run` de los pasos la línea marcada. Si no está
exactamente una vez, falla (control negativo). El detalle lo fija tests/test_t510_p40_r2_publicacion.py (el resumen sale 1 cuando la subida falla)."""
import copy

MARCA = "# T-746b"


def deshacer(jobs: dict) -> dict:
    d = copy.deepcopy(jobs)
    quitadas = 0
    for job in d.values():
        for paso in job.get("steps", []):
            run = paso.get("run")
            if run and MARCA in run:
                lineas = run.split("\n")
                resto = [l for l in lineas if MARCA not in l]
                quitadas += len(lineas) - len(resto)
                paso["run"] = "\n".join(resto)
    assert quitadas == 1, f"debe haber exactamente una línea de T-746b en P40, hay {quitadas}"
    return d
