## 2026-12-06 — T-752 — clasificación de `docs/` para la mudanza (T-750) y lista de ramas «REVISAR»

**Causa.** D-293: T-750 moverá la documentación a `documentacion/` y lo histórico a `archivo/`; antes hace falta saber qué es vigente, qué es histórico y qué
citan workflows, `.claude/rules` o tests. Además, el propietario no borra las 93 ramas «REVISAR» y pidió una lista con guion para borrarlas él.

**Cambio.** Solo ficheros nuevos en `docs/ESTUDIOS/T752_CLASIFICACION_DOCS_Y_RAMAS/`: `mapa_docs.tsv` (363 filas, 3166 ficheros sobre la base `e94e4ad`: clase, confianza, estado
`mover_con_T750`/`mover`/`anclado`, destino y anclas por tipo), `ramas_revisar.tsv`, `borrar_ramas_revisar.sh` (ensayo por defecto; etiqueta `archive/<rama>`
y borra solo si hay trabajo no integrado) y `LEEME.md` (lo que T-750 debe reescribir antes de mover). No se mueve ni se borra nada; las ramas y etiquetas las toca el
propietario.

**Pruebas.** Inventario con `gh api` REST (365 ramas, 1323 PR) y git local (`merge-base`, `merge-tree`, comparación de blobs contra `origin/main`);
`bash -n` y ensayo del guion sin cambios en origen. Sin tests: es un inventario.

**Riesgos.** Salen 83 ramas con el criterio del encargo (no 93; 11 más con PR cerrada sin fusionar van en un bloque aparte) y 9 se retienen (8 recientes y `lanzadores-mac`,
citada por una regla). La clase vigente/histórica es mi criterio: las filas de confianza `media` piden un vistazo. No toca motor, política, huellas ni workflows.
