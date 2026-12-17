## 2026-12-11 — T-523 — estudio de cota y certificado

- **Causa.** Ficha T-523 (D-217, bloque 2): cota ≤ óptimo en 4 territorios y certificado de Sevilla con segundo resolutor.
- **Cambio.** Estudio interno en `documentacion/ESTUDIOS/T523_COTA_CERTIFICADO/` (informe, dos guiones y resultados). Sin tocar motor ni huellas.
- **Resultado.** Cota ≤ óptimo en Burgos, Valladolid, Lugo y Sevilla; HiGHS certifica Burgos, Valladolid y Lugo; Sevilla (óptimo 9, no 6) sin cerrar por HiGHS en 25 min. La Rioja bloqueada por la puerta de geometría.
- **Pruebas.** Cálculo en local; sin tests nuevos.
- **Riesgos.** Solo documentación y guiones de estudio.
