## 2026-11-30 — T-581 — Diseño: año de población y seccionado de los distritos del Congreso de 2026

- **Causa:** los mapas de distritos de las 52 provincias siguen con población y seccionado INE 2023/2023, y con la
  elección de 2026 la ejecución completa «desde el principio» da `TEMPORAL_CONTRACT_BLOCK` (T-570): la matriz exige que
  los años requeridos sean el año electoral.
- **Cambio (solo documentación):** `docs/DISENO_T581_POBLACION_SECCIONADO_2026.md` 1.0.0. El RD 806/2026 no cita
  población; el reparto usa las cifras oficiales del RD 1117/2025 (1-1-2025), así que, con D-231, el año es 2025. Se
  inventaría lo que hay y lo que falta: población por sección 2025 (INE 65034) y `seccionado_2025.zip` (sha256 55c9da7e…),
  los dos accesibles desde la nube. Se listan los cambios de configuración, los cuatro textos de la web, el efecto en los
  52 mapas, las dudas A-E del propietario y el criterio de aceptación.
- **Hallazgo:** la suma por secciones de 65034 no coincide con la cifra oficial del RD en ninguna de las 14 provincias
  comprobadas (Barcelona −23.384, Baleares +12.364). El criterio «coincide con el decreto» necesita la decisión B.
- **Pruebas:** XML del BOE descargado y con la huella del repositorio; descargas parciales del INE el 30-11. Sin código.
- **Riesgos:** ninguno en `main`: solo documentación.
