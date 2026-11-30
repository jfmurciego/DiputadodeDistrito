## 2026-11-30 — T-339 — `--help` de todos los entrypoints en subproceso limpio

- **Causa:** `tests/test_t339_smoke_entrypoints.py` solo cubría los scripts que invocan `procedimiento.sh` y los workflows
  (107); quedaban 188 scripts con guarda `__main__` en `herramientas/`, `ddd_core/`, `ddd_ensemble/`, `ddd_motor2/`,
  `modulos/`, `orchestracion/`, `infraestructura/` y `scripts/` sin ninguna comprobación de arranque.
- **Cambio:** nuevo test `test_resto_de_scripts_con_main_arrancan`: cada script restante se ejecuta en subproceso limpio
  (4 en paralelo, timeout 180 s). Con argparse, `--help`; sin él, carga con `runpy` sin ejecutar el main (nunca se ejecuta
  el cuerpo). Dentro de paquetes se usa `-m`/`import_module`. Se excluyen las copias de `legacy/`. Falta de dependencia de
  terceros (shapely, pyproj, geopandas…) = SKIP visible, no rojo; un import propio roto, sintaxis o Traceback = fallo.
  Comprueba además que el árbol git no cambia.
- **Hallazgo:** `ddd_core/m04_seed_engine_v7412.py --help` sale con rc=2 (`add_help=False`, `--params` obligatorio): no es
  fallo de carga; se declara en `HELP_RC_DISTINTO_DE_0` con su motivo. Es motor M04: no se toca. Ningún otro script falla.
- **Pruebas:** 6 tests en ~11 s (con y sin geopandas/pyproj/shapely instalados; sin ellos, los scripts afectados salen como SKIP y el test pasa).
- **Efectos:** solo test; sin motor, workflows ni huellas.
