## 2026-11-30 — T-586 — La comprobación de años lee las decisiones registradas del propietario

- **Causa.** La comprobación de años de la preparación (`validate_matrix` en `herramientas/resolver_preparacion_legislatura.py`)
  solo admitía una excepción al par población/seccionado, con tres comunidades escritas en el código (Andalucía, Aragón y
  Castilla y León). Las 52 provincias del Congreso no podían usar el par 2025/2025 que decidió el propietario (D-231, D-236),
  porque la evidencia temporal ya incluye el seccionado de 2026 y la comprobación exigía ese año.
- **Cambio.** La comprobación de años deja de tener tres comunidades escritas a mano y lee tus decisiones registradas:
  territorios y años salen de cada fichero de `configuracion/decisiones/` citado en la política (`territorial_2025_pair_decision`
  y la lista nueva `territorial_reference_decisions`). Con una decisión, el par lo fija ella y no la fecha de la evidencia
  temporal (D-236 C). Ninguna decisión puede acreditar la equivalencia electoral. La decisión del Congreso pasa a aprobada
  (cita D-231 y D-236 del plan 1.0.88). Se añade el contraste de población de 2025 (D-236 B) de las 52 provincias:
  `configuracion/contraste_poblacion_seccion_2025_rd1117.csv`.
- **Sin cambios todavía.** Las 52 filas de la matriz, la configuración de fuentes y los textos de la web: entran cuando la
  elección vigente pase a 2026. En seco, con la elección de 2023 la decisión no valida; con la de 2026, sí.
- **Pruebas.** `tests/test_t586_decisiones_territoriales.py` (Soria: valida con 2025/2025 y su plan «desde el principio» no se
  bloquea; el par se mantiene aunque la evidencia ofrezca 2026; sin la decisión en la política se rechaza). Siguen en verde,
  sin tocarlos, los tests de las tres comunidades (`tests.test_preparacion_legislatura_vigente`), `tests.test_t568_vigente_2026`
  y `tests.test_t225_congreso_2025` (salvo dos que piden geopandas y shapely, ausentes en local).
- **Riesgos.** Cambio en una herramienta compartida de la preparación; no toca el motor de distritos ni las huellas.
