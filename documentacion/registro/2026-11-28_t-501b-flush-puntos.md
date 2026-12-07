## 2026-11-28 — T-501b — `flush` de la prueba de puntos espera a los fetch pendientes

**Causa.** `tests/test_visor_v4_puntos.js` (T-500) tenía el mismo `flush` de vueltas fijas (60 al arrancar, 40 después) que T-501 (#1026) sustituyó en las pruebas del Explorar; expuesto a la misma intermitencia.

**Cambio.** `test_visor_v4_puntos.js` 1.1.0 (copia anterior en `legacy/tests/`): el navegador simulado cuenta cada `fetch` pendiente y `flush` (también el del arranque) espera a que no quede ninguno durante 10 vueltas seguidas; si no se estabiliza en 15 s, falla con un mensaje claro. No se salta ni se pone en cuarentena ningún test y no cambia ningún valor esperado.

**Pruebas.** 200 ejecuciones seguidas en local de `node tests/test_visor_v4_puntos.js`: 200 correctas, 0 fallos. Pasan además todos los `tests/test_visor_v4*.js`, `tests.test_t220_renombrado`, `tests.test_r015_invariantes.GovernanceHeaders` y `comprobar_guardian_main.py todo`.

**Riesgos.** Ninguno de producto (solo tests).
