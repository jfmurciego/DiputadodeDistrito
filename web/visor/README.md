# Visor público MapLibre

Versión: 1.4.0
Anterior: archivo/legacy/visor/README_v1.3.0_20261218.md
Cambios 1.4.0 (M-A6-05): el registro que lee el visor es el real (`data/viewer-results.json`, generado desde `publicaciones_visor.json`); `productos_publicos.json` es solo el catálogo histórico.

El visor lee `data/viewer-results.json`, que la publicación (P40, `motor/herramientas/preparar_visor_ejecucion.py`) genera desde el registro `motor/orchestracion/publicaciones_visor.json`. Cada producto indica fuente canónica, cardinalidad, ruta y estado de publicabilidad. Si ese fichero no está, cae al catálogo histórico `data/public-products.json`, que P90 genera desde `motor/orchestracion/productos_publicos.json` (hoy solo Aragón y Castilla y León, ambos `BLOCKED`). El navegador transforma EPSG:25830 a WGS84 sólo para dibujar. No recalcula M01–M06 ni modifica geometrías.

Los mapas visibles son vistas técnicas auditables. `PASS` acredita geometría y empaquetado; no equivale a autorización de publicación política. La decisión se rige por `documentacion/POLITICA_PUBLICABILIDAD.md`.

Estado de publicabilidad de cada producto del registro (`motor/orchestracion/publicaciones_visor.json`), desde la 1.3.0 y con el código de `motor/herramientas/registro_publicaciones_visor.py` (`derivar_estado_publicabilidad`):

- `publication_status` (`PUBLICABLE` o `BLOCKED`) es la promoción: lo fija la certificación técnica, no la política, y los visores v3 y v4 lo usan para decidir qué mapa muestran.
- `policy_evaluation` (campo nuevo y opcional) dice cuánto de la política P01–P09 y G01–G04 está evidenciado: `NO_EVALUADA`, `P01_P04_EVALUADOS` (solo P01–P04 tienen código; P05 solo se mide; P06–P09 y G01–G04 no se evalúan) o `COMPLETA` (matriz firmada con todo en PASS, de ese territorio y run). Lo acompañan `policy_evidence` (texto) y, solo con `COMPLETA`, `policy_matrix_sha256`. Las entradas anteriores no lo traen y se leen como `NO_EVALUADA`.
- El visor técnico (`app.js`) solo muestra «autorizado para publicación según la política vigente» con `COMPLETA`; sus frases están juntas en `TEXTOS_PUBLICABILIDAD`.

Añadir un territorio certificado exige incorporarlo al registro y superar el contrato del manifiesto; no exige reescribir el visor.
