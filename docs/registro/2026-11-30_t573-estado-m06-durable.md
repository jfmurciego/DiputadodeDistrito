## 2026-11-30 — T-573 — Estado M06 completo y durable en R2 (diseño)

- Causa: el estado M06 y su auditoría solo viven 14 días en Actions (`p20-distritos.yml:1302`); P71 archiva el paquete mínimo, que la
  puerta 02 rechaza, y P30 solo baja de Actions. El 29-11 caducaron 52 provincias.
- Cambio: `docs/ESTUDIOS/T573_ESTADO_M06_DURABLE_2026-11-30.md`, solo diseño. Copia en el cierre de la 00 a `arc-p/m06/` con clave
  determinista y sha256; lectura en el localizador, la puerta 02 y P30; encaje con T-528/T-529; cuatro PR en orden; criterio verificable.
  Tamaño medido: 6,26 GB para 71 territorios (74,5-146,5 MB), ≈0,09-0,19 USD/mes con la tarifa de T-528, cifra no acreditada.
- Pruebas: no aplica (documentación); guardas de gobernanza en local.
- Riesgos: ninguno en ejecución; la implementación espera la aprobación del propietario.
