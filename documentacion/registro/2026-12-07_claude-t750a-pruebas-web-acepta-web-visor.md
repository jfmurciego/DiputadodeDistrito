## 2026-12-07 — T-750a — `pruebas_web_r2.py` acepta `web/visor/` y `visor/`

Causa: el job `pruebas_web` de P90 ejecuta el script de `main` contra el árbol de la PR; con la mudanza de la raíz (T-750, #1427) el visor está en `web/visor/` y el script de `main` buscaba `visor/`, de modo que esa PR veía el paso «Publicar la vista de pruebas» en rojo.

Cambio: `herramientas/pruebas_web_r2.py` 1.1.0: `montar` busca `web/visor` primero y `visor` si no existe (v4); `v2/vendor` y `v2/galeria` se buscan en `visor/v2` y después en `web/visor/v2` (`visor/v2` se queda en la raíz hasta la fase 2). Sin `v4` falla cerrado. Copia de la 1.0.1 en `legacy/herramientas/`. Test nuevo en `tests/test_t430_pruebas_web.py` (monta un repositorio sintético con cada disposición).

Pruebas: `python -m unittest tests.test_t430_pruebas_web`.
