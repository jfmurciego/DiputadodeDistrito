## 2026-11-30 — T-594 — Elección de 2026 con «datos oficiales pendientes» y las 52 provincias del Congreso con población y seccionado de 2025

Recoge el trabajo de T-586 (misma rama y PR) e implementa el diseño aprobado de T-593 (D-237, opción A) sobre D-236.
Decisión del propietario: los mapas de 2026 no se publican solos; la web sigue con 2023 hasta tener los resultados oficiales.

- **Causa.** Con la elección del 29-11-2026 registrada sin datos oficiales fallaban cuatro comprobaciones de la CI
  (ruta técnica a la carga de resultados, validación del catálogo, proyección viva y plan del Gestor), que trataban esa
  elección como si tuviera datos: el Gestor ofrecía «reutilizar» los mapas de 2023 e incorporar y publicar bajo la clave de 2026.
- **Cambio.**
  - Registro electoral: las 52 filas del Congreso llevan `datos_oficiales: PENDIENTES` (`vigente_congreso_2026.py --solo-filas`
    la pone; `--escribir`, con los contratos, la quita en el mismo cambio).
  - Regla de la ruta a la carga de resultados (`resolver_eleccion_vigente.errores_ruta_03`): toda elección con datos tiene ruta;
    sin ruta solo pasa marcada; marca y contrato a la vez fallan (un contrato de ensayo no cuenta como ruta).
  - Tres cerrojos: el Gestor (`legislatura_vigente.py` 1.6.0) da a las 52 el estado PENDIENTE_DATOS_OFICIALES y una sola acción,
    `solo_mapas` («desde el principio», solo territorial, sin cadena electoral y sin publicar, aunque se pida publicar o forzar);
    la carga de resultados (`fuente_infoelectoral_mesas.py`) se para con DATOS_OFICIALES_PENDIENTES (código 4) sin leer contratos,
    descargar ni escribir; la publicación (`evaluar_publicacion_visor.py`) rechaza el producto de un territorio pendiente.
  - Catálogo de preparación regenerado: sale la evidencia electoral de 2023 de las 52 (fuente, par y producto electoral);
    la versión anterior queda en `legacy/configuracion/catalogo_preparacion_pre_t594_20261130.yaml`.
  - Legislatura vigente regenerada con `herramientas/legislatura_vigente.py generar` tras la última edición.
- **Pruebas.** `tests/test_t594_datos_oficiales_pendientes.py` (nuevo): un test por cerrojo, plan en seco de «solo los mapas» en
  Soria, Cádiz y Madrid (2025/2025, sin parte electoral) y la tolerancia aprobada del contraste (suma por secciones = total
  provincial del INE 2025 exacto; diferencia con el decreto ≤ 1,5 % por provincia y ≤ 0,1 % en España).
  `tests/test_registro_electoral_comun.py`: la ruta a la carga de resultados con la regla nueva y dos casos de fallo.
  `tests/test_t572_plan_vigente.py` (1.1.0): el registro de 2023 congelado sigue dando 52 «nada» y 19 «nada»; el vivo, 52 pendientes.
  Ningún caso borrado. `test_generar_provincias_congreso` y `_350` comprueban la vigente de 2026 (pendiente, sin contrato) y la
  de 2023 sobre el registro congelado (sus 52 declaraciones y la clave de la elección entera siguen válidas).
  Con el mismo criterio (2023 sobre la copia congelada, 2026 sobre la viva): `test_clave_eleccion`,
  `test_temporal_source_preflight_contract`, `test_gestor_campanas_2` y `test_visor_v4_mapa` (2.3.1: huella nueva de
  `visor/v3/index.html`, cuyo único cambio es la nota aprobada). La parte de `test_t206` que lee la V4 pasa a
  `tests/test_visor_v4_texto_padron_2026.py` (job web). Suite completa en local comparada por nombre con `origin/main`.
- **Riesgos.** Herramientas compartidas (Gestor, carga de resultados, publicación). El ensayo de la noche electoral de Huesca
  (contrato de ensayo) también se para mientras la elección esté pendiente (D-236 dejó la ficha de la noche sin objeto).
  La clave por defecto de «Activación por elección» (`ES-NAC-20230723`) ya no resuelve con el registro vivo y se para
  («Elección no registrada»): la legislatura de 2023 está cerrada (D-80).
  Cambiar la fuente territorial invalida puntos de control y huellas de las 52: «solo los mapas» va desde el principio.

### Antecedente T-586 (misma PR)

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
- **Pruebas.** `tests/test_t586_decisiones_territoriales.py` (nuevo: las 52 filas validan con 2025/2025, plan en seco de
  Soria, Cádiz y Madrid, contrato por provincia, el par se mantiene aunque la evidencia ofrezca 2026, sin la decisión en la
  política se rechaza, la 03 se para sin contrato). Tests modificados, sin debilitar nada:
  `tests/test_preparacion_legislatura_vigente.py` amplía el conjunto esperado de filas de 2026 (las tres comunidades más las
  52 provincias) y sigue comprobando, una a una y con los mismos literales, la pareja F10 de las tres comunidades;
  `tests/test_t225_congreso_2025.py` (1.0.2) pasa a esperar el estado aprobado de la decisión del Congreso;
  `tests/test_t568_vigente_2026.py` (1.1.0) prueba la misma transición desde el estado de 2023 congelado; el control de 2023
  se hace sobre esa raíz y la aserción `run_generate=False` desaparece porque ahora los mapas sí se regeneran.
  `test_t206` fija el texto nuevo y veta el antiguo. En local, dos tests de T-225 piden geopandas y shapely.
- **Riesgos.** Cambio en una herramienta compartida de la preparación; no toca el motor de distritos ni las huellas.

#### Vía b (Planificador, misma PR)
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
