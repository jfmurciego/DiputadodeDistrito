# Entradas

**Versión del documento:** 2.0.1 — 2026-12-18

Las entradas oficiales deben identificarse por nombre, origen, fecha y SHA-256 en `MANIFEST.sha256`.

La fuente INE 65034 dispone de descarga oficial estable. La cartografía censal se controla igualmente por versión y hash. Las fuentes no deben actualizarse silenciosamente durante una ejecución.

`COMARCAS.csv` contiene la correspondencia utilizada por el motor alternativo
de Aragón: 731 municipios, 33 comarcas y cobertura municipal completa. Su
identidad queda fijada también en `MANIFEST.sha256`.

Los módulos 01-03 generan una base preparada cacheable. La caché se invalida si cambia una fuente, la configuración o cualquiera de esos tres módulos.

**Un solo origen de huellas (M-A1-09, 18-12-2026).** `MANIFEST.sha256` es la huella de cada fichero completo, incluidos los dos ZIP nacionales del INE y `cyl_2026_secciones_partidos.csv`; `partes/MANIFEST_PARTES.sha256` es la de cada parte (menos de 100 MB cada una, sin LFS) y `partes/reconstruir_fuentes.sh` verifica la unión contra `MANIFEST.sha256` sin copiar ninguna huella. Las partes existen solo aquí (ningún territorio las duplica) y `pruebas/tests/test_arbol_fuentes_unico_origen.py` comprueba que el paso de P40 y `motor/orchestracion/fuentes_r2.json` concuerdan con estos manifiestos.
