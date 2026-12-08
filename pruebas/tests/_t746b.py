"""T-746b (P40 1.15.0): deshace en memoria SOLO el `exit 1  # T-746b` del resumen de la subida a R2 (paso «Resumen de la subida a R2 (T-510)»).

Sirve a los tests de equivalencia con copias anteriores de P40 (la 1.12.1 y anteriores): quita del `run` de los pasos la línea marcada. Si no está
exactamente una vez, falla (control negativo). El detalle lo fija pruebas/tests/test_t510_p40_r2_publicacion.py (el resumen sale 1 cuando la subida falla)."""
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


# --- P00 1.5.2 (job `resultado`): el estado se registra antes de salir por la publicación fallida ---
PUB_VIEJA = '[[ "$PUBLICAR" != failure ]] || { echo "::error::La publicación falló."; exit 1; }\n'
CIERRE = '[[ "$CIERRE_MAIN" == success || "$CIERRE_RAMA" == success ]] \\\n  || echo "::error::El cierre no terminó en verde (main: $CIERRE_MAIN, rama: $CIERRE_RAMA)."\n'
ESTADO_VIEJO = 'python3 motor/herramientas/campana_estado.py resultado --almacen r2 --campana "$GITHUB_RUN_ID"\n'
INI_NUEVO, FIN_NUEVO = "rc_estado=0\n", '(( rc_estado == 0 )) || exit "$rc_estado"\n'


def deshacer_campana(doc: dict) -> dict:
    """Devuelve el job `resultado` de P00 al texto de la 1.5.1 (la publicación fallida sale ANTES de registrar el estado). Falla si no encuentra el bloque."""
    d = copy.deepcopy(doc)
    paso = next(x for x in d["jobs"]["resultado"]["steps"] if x.get("name") == "Resultado de la campaña")
    run = paso["run"]
    i, j = run.index(INI_NUEVO), run.index(FIN_NUEVO) + len(FIN_NUEVO)
    assert CIERRE in run[:i], "falta el aviso del cierre antes del estado (P00 1.5.2)"
    run = run[:i] + ESTADO_VIEJO + run[j:]
    k = run.index(CIERRE)
    paso["run"] = run[:k] + PUB_VIEJA + run[k:]
    return d
