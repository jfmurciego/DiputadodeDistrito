# Entradas

**Versión del documento:** 2.0.1 — 2026-12-18

Las entradas oficiales deben identificarse por nombre, origen, fecha y SHA-256 en `MANIFEST.sha256`.

La fuente INE 65034 dispone de descarga oficial estable. La cartografía censal se controla igualmente por versión y hash. Las fuentes no deben actualizarse silenciosamente durante una ejecución.

Los módulos 01-03 generan una base preparada cacheable. La caché se invalida si cambia una fuente, la configuración o cualquiera de esos tres módulos.

M-A1-09 (18-12-2026): este directorio ya no lleva las partes del seccionado y del padrón (`partes/`, `reconstruir_fuentes.sh`): están solo en `motor/inputs/partes/`. `MANIFEST.sha256` y `rtve_aragon_2026_secciones.json` son la evidencia congelada del Run #9 y son un subconjunto exacto de `motor/inputs/MANIFEST.sha256` (lo comprueba `pruebas/tests/test_arbol_fuentes_unico_origen.py`).
