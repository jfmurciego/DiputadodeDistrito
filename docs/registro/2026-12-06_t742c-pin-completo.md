## 2026-12-06 — T-742c — Pin de autonómicas al informe completo 18/19

- Causa: el pin de la PR #1402 era intermedio (17/19, no publicable); el P75 de autonómicas terminó completo: run 47595174772 (intento 1), «[p75] 18/19 OK» (aut03 OK con run 47542153579; aut11 NO_APLICA).
- Cambio: `configuracion/doble_vuelta_publicada.json` → `autonomicas.run_p75 47595174772-1`, `informe_sha256 4a2c952588d7c70763ecf306c06bd1fa317d233ed0fbec755c572a6f1dc372c9` (leído del log del job del P75, `INFORME_SHA256=`, y coincide con el del Operador), sin `intermedio` ni nota. P40 de autonómicas vuelve a ser publicable.
- Pruebas: `test_t427_publicar_aut` 1.5.0 (pin completo; control negativo «otro informe falla cerrado» intacto), `test_t742c_pin_intermedio`, T-418/419/443, gobernanza y renombrado.
- Riesgos: ninguno en M04/M05/huellas; si otro P75 reescribe la clave antes de la P40, la guarda T-742 lo detecta.
