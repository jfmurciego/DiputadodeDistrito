## 2026-12-08 — T-765 — Guía de carpetas en lenguaje claro

**Causa.** El README de la raíz empezaba con una línea técnica de versión y no explicaba las carpetas; el propietario lo considera un fallo grave para quien no es técnico.

**Cambio.** README raíz: sin cabecera técnica al principio (pasa a un comentario HTML al final, con su ANTERIOR en `archivo/legacy/docs/README_v5.0.0-r4.md`), nueva sección «Qué hay en cada carpeta» tras el primer párrafo y retirada la tabla «Mapa de carpetas», que describía una mudanza ya terminada. README.md corto en `archivo`, `datos`, `documentacion`, `motor`, `operacion`, `pruebas` y `web`. `test_r015_invariantes` 1.2.5: el «Anterior:» del README se busca en todo el fichero (copia 1.2.4 en legacy); el resto de comprobaciones no cambia.

**Pruebas.** `GovernanceHeaders`, `test_t127_metadatos_zenodo`, `test_t751_readme_sin_estado`, `test_mudanza`, guardián.

**Riesgos.** Ninguno en motor ni huellas. Pendiente: la convención de títulos (código de tarea al final) en las skills `implementador` y `coordinador` no se aplicó porque el control de seguridad bloqueó la edición de `.claude/skills/`.
