## 2026-12-08 — T-773 — Los bajadores autonómicos del seccionado INE usan R2 antes que www.ine.es

**Causa.** El INE no manda el intermedio FNMT desde runners y nube (`CERTIFICATE_VERIFY_FAILED`); T-772 lo resolvió en el Paso A del histórico de generales. Quedaban tres bajadores del mismo ZIP que irían directos al sitio: el paso A autonómico (`historico_autonomico`, vía Gestor), `reagregacion_autonomicas` (solo con caché vacía) y el script manual de Cataluña (`reagregacion_autonomicas_gencat`, además sin sha256).

**Cambio.** `historico_autonomico` 1.2.0, `reagregacion_autonomicas` 1.7.0 (`bajar_seccionado_ine`) y `reagregacion_autonomicas_gencat` 1.1.0 (`bajar_seccionado`) bajan con `historico_campana._bajar_seccionado`: R2 por clave y sha256 de `fuentes_r2.json` (en el paso A, el sha del MANIFEST del paso B), el sitio solo con ese sha256, y `ESPEJO_SIN_COPIA_VALIDA` con URL y clave si no hay copia válida. No se toca la verificación TLS. Blob de GitHub y Observatorio, idénticos. `naturalidad_mapas` y `equivalencia_seccionados` no descargan (la URL es texto del manifiesto): sin cambios.

**Pruebas.** `test_t773_seccionados_r2_primero_autonomicas`: TLS roto + espejo bueno → espejo; espejo con otro sha → falla cerrado; sin espejo con sitio distinto o TLS roto → falla cerrado con URL y clave; sin huella → falla cerrado; sin desactivar TLS. Volver al `_bajar` directo hace fallar 12 de 18.

**Riesgos / anotado.** P77 (`reagregar_votos_aut`) ya bajaba de R2: el síntoma «P77 cae por TLS» no se reproduce en main; el beneficio real es el paso A autonómico del Gestor y los scripts manuales. Años sin clave/sha en el índice (2010, 2011, 2013, 2014, 2017, 2018, 2026) fallan cerrado; ningún MANIFEST usa `seccionado_historico` en esos años (solo 2012, 2015, 2016, 2019, 2020, 2024).
