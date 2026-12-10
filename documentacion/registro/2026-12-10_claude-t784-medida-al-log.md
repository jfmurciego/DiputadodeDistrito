## 2026-12-10 — T-784 — La medida de trozos sueltos llega también al log del ensayo

**Causa.** El ensayo en seco 48550527808 de nac03 (2011-11) ejecutó el paso «medir trozos sueltos» en verde, pero su salida va solo a `GITHUB_STEP_SUMMARY`, que la API de GitHub no devuelve: la medida no se puede leer desde la nube.

**Cambio.** `motor/herramientas/medir_trozos_municipio.py` 1.1.1: con `--provincia` imprime además una línea `MEDIDA_TROZOS {json}` por stderr, que el paso (que solo redirige la salida estándar al resumen) deja en el log del job; se lee con `gh api repos/<r>/actions/jobs/<id>/logs`. Copia de la 1.1.0 en `archivo/legacy/herramientas`. Sin tocar `p00-campana.yml` (ni versión, ni workflow, ni job, ni llaves). Arregla también el `\n` literal de la cabecera CAMBIOS. Test nuevo `test_cli_provincia_deja_la_medida_en_stderr` con un seccionado sintético real en ZIP.

**Pruebas.** `test_t784_medir_trozos` (4). No toca contrato, M04, M05, huellas ni política.

**Siguiente.** El Operador repite el ensayo en seco de nac03 2011-11; con la medida del log, `topology_bridge` en `puentes_epoca.json` si es la isla de Tabarca.
