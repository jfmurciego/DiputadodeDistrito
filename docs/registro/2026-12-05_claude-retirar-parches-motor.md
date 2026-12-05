## 2026-12-05 — Tarea A (tema 2) — Inventario de retirada de parches

- **Causa.** El tema 2 de `docs/ESTADO.md` pide retirar los parches que absorbe el motor general. T-666c ya retiró P20, P08 y el reparto 8/1/1 de Las Palmas; quedaba el inventario de lo pendiente.
- **Cambio.** Solo documentación: `docs/ESTUDIOS/TA_RETIRADA_PARCHES/INVENTARIO.md` (qué parche queda, qué lo absorbe, riesgo y por qué no se retira ya). P58 y P59 (configuración muerta de aut02, aut07, aut12 y aut17) quedan aplazadas a la regeneración de esas autonómicas: cambiar su contrato cambia el sha256 y rompe el linaje durable (`DURABLE_LINEAGE_INCOMPATIBLE`).
- **Pruebas.** Guardián, `test_r015_invariantes.GovernanceHeaders` y `test_t220_renombrado`. Sin código ni contratos tocados.
- **Riesgos.** Ninguno.
