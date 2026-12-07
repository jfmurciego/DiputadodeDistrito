## 2026-11-30 — T-238 — El informe de la 00 lee `publicacion_visor_<run>.json` del lote

**Causa.** La P40 escribe `publicacion_visor_<run>.json` por run cuando publica un lote (T-237), pero el informe de la 00 solo leía `publicacion_visor.json`: el estado de publicación de un lote no aparecía.

**Cambio.** `herramientas/generar_informe_ejecucion.py`: nueva `lote_publicacion` y campo `publicacion_y_visor.lote` en el inventario; el informe añade la tabla «Publicación del lote» (run, estado, despliegue, misma ejecución, mapas nuevos) y el paso «Publicación y visor» cuenta como alcanzado con esos ficheros. Sin ficheros del lote, el informe es idéntico al anterior. No cambia la decisión final. Test nuevo `tests/test_t238_informe_publicacion_lote.py`. Ni el script ni los tests llevan cabecera VERSIÓN, por lo que no hay versión que subir.

**Pruebas.** `test_t238_informe_publicacion_lote`, `test_informe_ejecucion_sintetico`, `test_t237_publicacion_lotes`.

**Riesgos.** Ninguno en motor, huellas ni workflows.
