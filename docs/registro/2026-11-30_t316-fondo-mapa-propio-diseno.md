## 2026-11-30 — T-316 — Diseño del fondo de mapa propio servido desde Cloudflare (solo informe)

**Causa.** T-316 (D-104) estaba PENDIENTE para después del 29-11, sin diseño. D-216 exige criterios aprobados antes de implementar.

**Cambio.** Solo `docs/`: `docs/ESTUDIOS/T-316_DISENO_FONDO_MAPA_PROPIO.md` (qué pasa hoy, por qué, qué recibe el propietario, qué pasa si no, opciones con coste y licencia, tamaño por medir, impacto en la V4 y criterio de aceptación). Hallazgo: la V4 no carga fondo alguno (`styleInit()` sin fuentes); las teselas de OSM solo están en V1, nacional y Congreso. Licencias citadas de los ficheros oficiales de `protomaps/basemaps`, `openmaptiles` y `planetiler`; lo que el proxy bloqueó (OSM, Geofabrik, Natural Earth, IGN, Cloudflare) queda marcado como no verificado.

**Pruebas.** Sin código; `comprobar_guardian_main.py todo` y los tests de cabeceras y renombrado.

**Riesgos.** Ninguno de ejecución; la decisión (¿fondo en V4? ¿se mantienen los visores antiguos?) es del propietario.
