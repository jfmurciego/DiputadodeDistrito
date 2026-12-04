## 2026-12-03 — T-677 — P00 Campaña: la prueba de humo sin claves de R2 (T-552)

- Causa: revisión de seguridad T-677 de la custodia de llaves. La prueba de humo de «P00 Campaña» (`pull_request`) usa un almacén local y no necesita las claves de R2.
- Cambio: `p00-campana.yml` 1.4.1: en `pull_request`, el paso «Semáforo por territorio» recibe vacíos `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `R2_ACCOUNT_ID` y `R2_BUCKET`. En «Solo comprobar» y «Comprobar y lanzar», idéntico.
- Pruebas: los tests que leen `p00-campana.yml`, `GovernanceHeaders` y `test_t220_renombrado` en local; la prueba de humo, en la CI de la PR.
- Riesgos: ninguno fuera de la prueba de humo. Sin cambios en el motor ni en la cadena; no se lanza ni se publica nada.
