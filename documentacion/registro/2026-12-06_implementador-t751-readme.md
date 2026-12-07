## 2026-12-06 — T-751 — README nuevo para el público y portada de la documentación

**Causa.** D-293 (decisión del propietario): el README arrastraba el estado operativo por territorio, pasos y jerga; no explicaba el proyecto a quien llega por primera vez.

**Cambio.**
- `README.md` (rev. 5.0.0-r4): qué es, para quién, cómo leer el visor, el método sin tecnicismos, fuentes, datos abiertos, licencia, cómo citar y mapa de carpetas del árbol final (destinos fijados por el Planificador para T-750). Sin estados ni territorios en verde. Conserva lo que vigilan los tests: DOIs y distintivo, PolyForm Strict 1.0.0, «desde el 28-11-2026». Copia anterior en `legacy/docs/README_v5.0.0-r3.md`.
- `documentacion_publica/docs/index.md` 1.3.0: portada al mismo nivel (qué es, para quién, por dónde empezar). Copia anterior en `legacy/documentacion_publica/docs/index_v1.2.0_20261206.md` (ruta de `legacy/`, que no se mudó).
- `herramientas/generar_estado_operativo.py` 2.4.0: `update_readme` no hace nada si el README no tiene marcadores (antes lanzaba `ValueError`); `persistir_estado_operativo_compartido.py` deja de tratar `README.md` como ruta compartida. El estado sigue en `docs/ESTADO.md` y el dashboard; P40 («Regenerar promoción compartida») ya no reescribe el README.
- Prueba nueva `tests/test_t751_readme_sin_estado.py`.

**Pruebas.** `test_t751_readme_sin_estado`, `test_estado_operativo_*`, `test_t231_estado_carrera`, `test_dashboard_pages`, `test_t557_licencia_polyform`, `test_t127_metadatos_zenodo`, `test_r015_invariantes` (salvo `M05Determinism`, que necesita geopandas ausente en este entorno), `test_t220_renombrado`, `test_t428_v4_raiz`, `test_visor_v4_base`.

**Riesgos.** Las rutas del mapa de carpetas describen el destino final: la PR se fusiona en la misma ventana que T-750, sin ejecuciones en marcha. Sin efecto en huellas, motor ni publicación.
