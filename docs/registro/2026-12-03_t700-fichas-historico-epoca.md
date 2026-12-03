## 2026-12-03 — T-700 — Fichas del histórico por época (cinco elecciones, solo documentación)

- Causa: rehacer desde `main` las fichas de la PR #842 (cerrada por antigua), para tenerlas listas cuando el propietario suba el espejo del Censo 2011 (T-691, #1260).
- Cambio: `docs/ESTUDIOS/T700_FICHAS_HISTORICO_EPOCA/` con un índice y una ficha por elección (2011-11, 2015-12, 2016-06, 2019-04, 2019-11): época, fuentes oficiales con URL y sha256 (de los contratos `configuracion/historico_epoca/` y de `orchestracion/fuentes_r2.json`), estado en el espejo o en R2 (según T-599a §1.2) y qué falta para generar. No son fichas de autorización D-52 y no autorizan nada.
- Hallazgo: en las cinco falta en R2 el Censo 2011 por sección; en 2011-11 también su cartografía. Las piezas del Observatorio siguen «pendiente de subir» en el índice y T-599a no las confirma.
- Pruebas: solo documentación; guardián de marcas, `GovernanceHeaders` y `test_t220_renombrado` en local.
- Riesgos: ninguno; no se lanza ni se publica nada.
