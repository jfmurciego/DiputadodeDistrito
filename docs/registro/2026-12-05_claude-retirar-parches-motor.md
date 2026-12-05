## 2026-12-05 — Tarea A (tema 2) — Inventario de retirada de parches y retirada de la configuración muerta (P58, P59)

- **Causa.** El tema 2 de `docs/ESTADO.md` pide retirar los parches que absorbe el motor general. T-666c ya retiró P20, P08 y el reparto 8/1/1 de Las Palmas; quedaba el inventario de lo pendiente.
- **Cambio.** (1) `docs/ESTUDIOS/TA_RETIRADA_PARCHES/INVENTARIO.md`: qué parche queda, qué lo absorbe, riesgo y por qué no se retira ya (T-687, huella M05, criterio del propietario). (2) P58 (`municipality_min/max_districts_rule`, aut02) y P59 (`require_closed_core_province_residual_feasibility`, aut07, aut12, aut17) fuera de los cuatro contratos: ningún código las lee.
- **Pruebas.** Tests de los módulos que citan esos contratos, `test_r015_invariantes`, `test_t220_renombrado` y `test_exenciones_gobernadas`. Los contratos de las 52 provincias (nacXX) y los de los gemelos `congreso350_*` no cambian byte a byte, así que su huella tampoco.
- **Riesgos.** Cambia el contrato de cuatro autonómicas: puede que su preparación previa deba rehacerse en la próxima P00 de esas comunidades; los mapas no cambian. No toca M04, M05 ni `ddd_core`.
