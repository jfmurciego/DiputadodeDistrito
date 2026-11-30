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

### Vía b (Planificador, misma PR)
- **Elección de 2026 sin contratos.** `herramientas/vigente_congreso_2026.py --solo-filas` (1.1.0) escribe las 104 filas y la
  legislatura vigente sin contratos 2026. `--escribir` sigue saliendo con código 3 si faltan.
- **Las 52 filas territoriales** con población y seccionado INE 2025 (referencia 1-1-2025), con la decisión del Congreso en
  la política (`territorial_reference_decisions`) y la conciliación acotada D-236 D. Las 120 filas validan.
- **Fuentes de las 52 provincias** (`fuentes_oficiales.yaml`) en 2025, con `inputs/seccionado_2025.zip`.
- **Textos de la web** (cuatro sitios) con el texto aprobado; `tests/test_t206_texto_padron_2026.py` los fija y veta el antiguo.
  Se publican con los mapas nuevos, no antes.
- **Contrato de cada provincia:** el catálogo y la adquisición usan `nacNN_2025.yaml` (edición del proyecto) y la preparación
  lo rematerializa con las fuentes 2025. Los `nacNN_2026.yaml` de T-225 no los lee la ejecución. Lo fija un test.
- **Plan en seco «desde el principio»** de Soria, Cádiz y Madrid (Cádiz y Madrid cambian de escaños): 2025/2025, preparación
  territorial y generación sin bloqueo. En «solo territorial», la 00 desactiva la preparación electoral y la incorporación.
- **Parte electoral sin contratos:** el preflight electoral marca la elección de 2023 como «ELECCION_DISTINTA» (no
  reutilizable). Si se lanza la 03, `fuente_infoelectoral_mesas.resolve` (1.1.0) se para con
  `CONTRATO_INFOELECTORAL_AUSENTE` antes de descargar o escribir nada.
- **Tests de T-568** (1.1.0): parten del estado de 2023 congelado en `tests/fixtures/t568_2023`.
- **Huellas:** cambiar la fuente territorial invalida los puntos de control y las huellas de las 52 provincias; hace falta
  «Generar desde fuente» o «desde el principio», no «Reutilizar».
