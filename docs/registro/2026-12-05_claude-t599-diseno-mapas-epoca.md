## 2026-12-05 — T-599 — Diseño de los mapas por época 2011-2019 (solo documento)

Causa: el tema 9 de `docs/ESTADO.md` (mapas por época) lleva 🔴 desde el 17-11 sin criterio de aceptación único; los diseños T-393, T-395 y T-599a están sueltos y parte de ellos ha quedado desfasada (P00 histórico es hoy el paso A, R2, visor v4).
Cambio: `docs/ESTUDIOS/T599_MAPAS_POR_EPOCA/DISENO_MAPAS_POR_EPOCA.md` 1.0.0: qué hay hoy, qué se recibe (188 de 260 provincias-elección generables, medido en los contratos), qué pasa si no, criterio de aceptación A1-A8, fuentes con sha256, riesgos y plan por PR (0 a 6+). Sin código, workflows ni datos.
Pruebas: ninguna (documento); GovernanceHeaders, `test_t220_renombrado` y guardián. Cifras y sha256 leídos de `configuracion/historico_epoca/*` y `orchestracion/fuentes_r2.json` en `origin/main` 3ff200cb; el estado del release del Censo 2011 se consultó con la API el 05-12.
Riesgos: ninguno en ejecución; no cambia huellas. La implementación espera a B (T-598b) y al Censo 2011 en R2. `no-automerge`.
