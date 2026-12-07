## 2026-12-05 — T-509 — D1: inventario de las acciones pendientes del plan del 28-11

- **Causa.** ESTADO (tema 15) da 18 de 44 acciones hechas, pero el plan va por detrás del registro (T-518, T-535, T-545, T-547 y T-532 figuran pendientes con código ya en `main`) y los criterios solo están en la rama `investigacion/2026-11-28`.
- **Cambio.** Solo `docs/`: `docs/ESTUDIOS/D1_INVENTARIO_INVESTIGACION_2026-12-05.md` 1.0.0 con las 27 acciones pendientes (T-548 incluida), su criterio del informe T-509 (apartado 4), su estado verificado contra `origin/main`, riesgo y clase (hacer, motor, decisión, criterio privado, estudio, medida), y el orden de los lotes D1.
- **Pruebas.** `comprobar_guardian_main.py todo`, `GovernanceHeaders` y `test_t220_renombrado`.
- **Riesgos.** Ninguno funcional: no toca código, workflows, motor ni huellas. T-520, T-521, T-524 y T-525 (motor) no se implementan.
