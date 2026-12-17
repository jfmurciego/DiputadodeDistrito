## 2026-12-16 — T-309 — inventario de usos de `mismo_territorio` y test de congelación (fase 1)

- **Causa.** `mismo_territorio` acepta ids legacy y 88 usos en `motor/` dependen de ello; el endurecimiento espera a `LECTURAS_LEGACY` a cero un ciclo y cambia huellas, así que no cabe en una PR segura (triage 16-12).
- **Cambio.** `documentacion/INVENTARIO_MISMO_TERRITORIO_T309.tsv` (88 usos por fichero y riesgo: 6 ALTO, 43 MEDIO, 39 BAJO), `pruebas/tests/test_t309_mismo_territorio.py` (un uso nuevo o mayor que el inventariado falla; el inventario solo encoge) y `documentacion/T309_PLAN_POR_FASES.md` (cuatro fases).
- **Pruebas.** `tests.test_t309_mismo_territorio` (4) en verde; catálogo y tiempos con la prueba nueva.
- **Riesgos.** Ninguno de motor: no cambia lógica ni huellas. Quien añada un uso nuevo verá fallar la prueba y deberá usar comparación estricta.
