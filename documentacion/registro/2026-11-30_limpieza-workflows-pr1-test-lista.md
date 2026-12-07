## 2026-11-30 — T-585 — Test de gobernanza con la lista aprobada de workflows (limpieza, PR 1 de 4)

**Causa.** El diseño aprobado de la limpieza (PR #1110, seis botones, D-235) fija qué workflows quedan, cuáles son
internos y cuáles tienen botón. Nada lo comprobaba: un workflow nuevo, un nombre repetido o un botón en un paso
interno pasaban la CI.

**Cambio.** `tests/test_t585_lista_workflows.py` (solo tests; no se toca ningún workflow). Lista aprobada de 13
ficheros con nombre final y botón sí/no. Falla si aparece un workflow fuera de la lista, si falta uno aprobado, si dos
tienen el mismo nombre visible, si el botón (`workflow_dispatch`) no coincide con el diseño o si un nombre no sigue
«P…» con botón y «_…» sin él. Lista de transición explícita: retirados o fundidos (`ejecucion-completa-proyecto`
y `preparacion-legislatura-vigente`: PR 7b; `gestor-campanas`: PR 7a; `activacion-por-eleccion`: PR 3), renombres de
los pasos internos (PR 5) y botones de P20 y P30 por quitar (PR 4). El par repetido «P00 Campaña» es la única excepción
de nombre, hasta la PR 7b. Cada PR posterior acorta la lista en su commit. Controles negativos incluidos.

**Pruebas.** `python -m unittest tests.test_t585_lista_workflows` (7 tests, en verde sobre `main`).

**Riesgos.** Ninguno en producción. No exige cambios de motor ni una 00.
