## 2026-12-03 — T-706c — Arreglo de `test_t696`: sha256 desfasado de un módulo tras una carrera de fusiones

- Causa: #1279 (T-699b) cambió `test_doble_vuelta_votos_aut` y entró en `main` antes que #1292, cuya rama llevaba un `main` anterior a #1279; al fusionarse #1292, `tests/catalogo_vivo_modulos.json` quedó con el sha256 viejo y `test_t696` cae en `main`.
- Cambio: JSON regenerado con `python herramientas/modulos_catalogo_vivo.py --nuevos` (solo cambia la clave de ese módulo; la clasificación no varía: 62 `leen`, 23 `mencionan_sin_leer`) y el mensaje de fallo de `test_t696` (1.1.1) nombra cada módulo desfasado y el comando exacto que lo arregla.
- Pruebas: `test_t696`, `test_t706_pesos_ci`, `GovernanceHeaders`, `test_t220_renombrado` y el guardián en local.
- Riesgos: ninguno; solo test y datos de test. Mientras dos PR que toquen módulos de test se fusionen en carrera, esta clase de fallo puede repetirse, y ahora el mensaje dice cómo arreglarlo.
