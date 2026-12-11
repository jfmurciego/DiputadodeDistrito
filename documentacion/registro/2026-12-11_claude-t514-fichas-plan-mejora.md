## 2026-12-11 — T-514 — fichas de 16 acciones del plan de mejora del 28-11

- **Causa.** El inventario D1 (05-12) lista 27 acciones pendientes; 16 tienen criterio público y no tenían ficha.
- **Cambio.** Fichas en `archivo/docs/tareas/` para T-517, 518, 520–526, 532, 535, 539, 541, 542, 545 y 547, con criterio del informe T-509 (apartado 4) y estado verificado en el inventario (T-545 HECHA; T-535 y T-547 REVISION; T-518 RETENIDA por D-238). Se quitan de `SIN_FICHA.txt` y se regenera `TABLERO.md`. Sin T-550, 551, 552 y 554 (criterio privado) ni 521a y 541a.
- **Pruebas.** `test_t514_fichas` (7) en verde; `generar_tablero --comprobar`.
- **Riesgos.** Solo documentación. El plan no se toca: las filas desfasadas (T-518, T-535, T-545, T-547) las reetiqueta el Planificador. Las que piden motor, cómputo o decisión quedan anotadas para el sábado y no se lanzan.
