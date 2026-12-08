## 2026-12-08 — T-771 — Observatorio autonómico: R2 primero y control de provincia

**Causa:** el Observatorio republicó todo `data/` (otro sha). `historico_autonomico` bajaba `sekzioa/<cca>-<AAAAMM>/<cpro>.json` del sitio con el sha del MANIFEST (falla cerrado, pero sin mirar R2) y `reagregacion_autonomicas` no comprobaba que el fichero fuera de la provincia pedida.
**Cambio:** `historico_autonomico` 1.1.0: copia fijada de R2 antes que el sitio; objeto de R2 con otro sha → `OBSERVATORIO_R2_HUELLA_DISTINTA`; sin objeto y sitio distinto → `OBSERVATORIO_SIN_COPIA_VALIDA`. `reagregacion_autonomicas` 1.6.0: control de provincia (`historico_campana._comprobar_provincia`, T-769). Ningún sha ni workflow cambia. Hoy solo 16 de las 240 rutas de los MANIFEST están en R2: las otras 224 siguen fallando cerradas si el sitio republicó.
**Pruebas:** `test_t771b_obs_autonomikoak`.
