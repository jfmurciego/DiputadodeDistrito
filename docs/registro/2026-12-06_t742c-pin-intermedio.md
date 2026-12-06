## 2026-12-06 — T-742c — Pin de autonómicas al informe intermedio 17/19 (no publicable)

- Causa: el P75 47589937830 se negaba (`P75_PIN_ATRASADO`, T-742): en R2 vive el informe `ef074dfb…` (17/19, P75 47576125121, escrito antes de T-742) y el fijado decía `94e14514…` (P75 47049146822-1).
- Cambio: `configuracion/doble_vuelta_publicada.json` → `autonomicas.run_p75 47576125121-1`, `informe_sha256 ef074dfbb4e8c6491af7206de694ab841897ea56f3f404cedc8843713a4f93c3` (leído del log del job del P75 47576125121, `INFORME_SHA256=`), con `intermedio: true` y `nota` «intermedio 17/19, no publicar». `publicar_doble_vuelta.py` 1.9.1: `publicar_aut` y `_promover_ambito` (aut) fallan con `PIN_INTERMEDIO` antes de leer R2, así que ninguna P40 (publicar ni promover) usa un pin intermedio. La guarda T-742 del P75 no cambia y lee el sha del pin.
- Pruebas: `tests/test_t742c_pin_intermedio.py` (nuevo), T-418, T-419, T-443, gobernanza y renombrado.
- Riesgos: hasta la PR 2 (pin al informe completo 18/19, sin `intermedio`) cualquier P40 que lleve autonómicas falla con `PIN_INTERMEDIO` (a propósito). Sin cambio en M04/M05/huellas.
- Corrección (CI): `tests/test_t427_publicar_aut.py` 1.4.0 espera el pin intermedio (run 47576125121-1, sha `ef074dfb…`, `intermedio`); su control negativo «otro informe falla cerrado» usa el pin sin la marca y sigue dando `INFORME_SHA256_DISTINTO`.
