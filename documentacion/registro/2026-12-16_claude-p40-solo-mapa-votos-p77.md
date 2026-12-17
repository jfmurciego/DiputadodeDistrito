## 2026-12-16 — P40 — El registro admite el M06 de aut08 y aut14 sin M08 si los votos P77 son de ese run

**Causa.** La P40 real 49682341419 (aut08 y aut14, 00 49326090287) cayó en «Construir candidato» con `PAR_INCOMPLETO`: el M08 vigente (43745006294 y 43752744562) no es del linaje del M06 49326090287, porque esa campaña solo regeneró el mapa (sin puerta 04). Los `PRODUCTO_AUSENTE` de `ddd-state-…-M08` y `ddd-audit-electoral` que salen antes son avisos admitidos («solo el mapa») y no paran la P40.

**Cambio.** `herramientas/linaje_m06_m08.py` 1.1.0 (opción A del propietario): `pares_incompletos` deja pasar un aut cuyo M06 vigente es de una 00 sin puerta 04 validada si sus votos P77 son de ese run (misma comprobación que el resolutor 1.4.0: run_m08, sha256 de la composición, cuadre ok, aunque `sin_cuadre_oficial`). Se registra solo el M06; el visor sigue pintando el último M08 de cada territorio hasta que exista uno nuevo. Con puerta 04 propia, sin votos del run, con votos de otro run, con cuadre no ok o en un nac, el cierre sigue siendo estricto. Copia anterior en `legacy/`. Sin cambios en workflows.

**Pruebas.** `tests/test_linaje_solo_mapa_votos_p77.py` 1.0.0 (7 casos); con el registro real, `pares_incompletos` da `[]` para aut08 y aut14 con el M06 49326090287 y sigue dando el error sin los votos.

**Riesgos.** Hasta que haya una 04 real, la doble vuelta publicada de aut08 y aut14 sigue siendo la del M08 vigente. Datos abiertos solo recoge los nac.
