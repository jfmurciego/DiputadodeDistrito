## 2026-12-08 — T-774 — Histórico 2019-11: la participación aparta las secciones que M07 declara no asignadas

**Causa.** Run 48166640465 (P00 Campaña, histórico 2019-11): nac12, nac14, nac27, nac32, nac49 y nac50 caían con `KeyError` en
`historico_m07m08.py` `participacion()`. Las secciones 1205002001, 1405504002, 2702001002, 3205101002, 4925002001 y 5029703058
están en el CSV de participación y no en la asignación. `ANIO_SECCIONADO["201911"]` es 2020 y la tabla 2020→2023 no las lista
(la 2019→2023 sí: `contenida`), así que `paquete_2023` las deja con su código y M07 7.4.0 no las mueve: van a
`ddd_unassigned_votes` (M07 `PASS_WITH_DECLARED_EXCEPTIONS`; nac12 523, nac14 756, nac49 289, nac50 1019).

**Cambio.** `historico_m07m08.py` 1.1.2: `participacion_y_fuera()` aparta de los distritos las secciones fuera de la asignación que
M07 declara en `result_only_sections` de su reconciliación (genérico, sin lista cableada) y las anota con censo y votantes en
`reconciliacion.json` (`participacion_no_asignada`). Una sección fuera de la asignación y no declarada por M07 falla cerrado
(`PARTICIPACION_SECCION_NO_DECLARADA`). `participacion()` sigue siendo estricta. Si en nac27/nac32 M07 no declarase alguna, falla
cerrado y decide el Planificador. Copia 1.1.1 en `archivo/legacy`.

**Pruebas.** `test_t774_participacion_no_asignada` (valores a mano; control negativo; mutación comprobada: sin la comprobación de
declaradas fallan 2 de 5); `test_t83a_historico_m07` sin cambios.

**Deuda de datos (fuera de esta PR, no tocada).** La tabla 2020→2023 no cubre esas 6 secciones y la 2019→2023 sí: M07 pierde esos
votos y la participación los declara aparte. Sin M04, M05 ni huellas. El Operador relanza solo esas 6 provincias.
