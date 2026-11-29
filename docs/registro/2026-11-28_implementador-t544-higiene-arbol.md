## 2026-11-28 — T-544 — Higiene inmediata del árbol: `.ignore` y guardia de tamaño

Causa: informe T-509 (D-4, D-7). Una búsqueda de `production_run_id` daba 1.069 resultados, casi todos en zonas congeladas
(`legacy/`, registro, auditorías, fixtures), y nada impedía que entraran ficheros de más de 1 MB.
Cambio: `.ignore` en la raíz (ripgrep y la herramienta Grep no leen legacy, `docs/REGISTRO_DE_CAMBIOS.md`, `docs/AUDITORIAS`,
`docs/SALIDAS_CHATGPT`, `resultados/lotes_autonomos` ni `tests/fixtures`; se readmiten los ficheros de legacy que ya
readmite `.dockerignore`; no borra nada). `configuracion/excepciones_tamano_ficheros.tsv` (109 ficheros de más de 1 MB, el
estado de hoy) y `tests/test_t544_tamano_ficheros.py`: falla si un fichero versionado supera 1.000.000 bytes fuera de la lista,
si una excepción crece, o si su línea sobrevive al fichero (la lista solo encoge).
Pruebas: `rg -c production_run_id` suma 41 (antes 1.069); con `--no-ignore` y con `git grep` sigue dando el total; un fichero
de 2 MB añadido al índice deja el test en rojo; `GovernanceHeaders`, `test_t220_renombrado` y el guardián en verde.
Imagen de CI: sin `.git` ni los ficheros que `.dockerignore` excluye, el test mide solo los presentes y no da por borrada una excepción ausente (esa comprobación exige el índice de git).
Riesgos: la búsqueda de los agentes ya no ve legacy ni fixtures (usar `rg --no-ignore` o `git grep`). No toca motor,
workflows, huellas M05 ni `legacy/`. Siguiente: T-545 (lista de legacy con carga), T-546 (retirar binarios y vaciar la lista).
