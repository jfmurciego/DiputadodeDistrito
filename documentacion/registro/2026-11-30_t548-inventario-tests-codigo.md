## 2026-11-30 — T-548 — Inventario de tests clasificados y código sin cita (solo informe)

**Causa.** T-548 (D-217, bloque 6) pide, antes de cambiar nada, saber cuántos tests comprueban texto, cuáles leen estado vivo y qué código no tiene cita ni uso; el informe de T-509 (D-3, D-6) lo estimó sin lista ni guion reproducible.

**Cambio.** Solo `docs/`: informe `docs/ESTUDIOS/T-548_TESTS_Y_CODIGO_SIN_USO_2026-11-30.md` (con el guion en el apéndice) y los CSV `docs/ESTUDIOS/T-548_inventario/`. Cifras sobre `origin/main` @ 906d6ba, base `git ls-files`: 3.034 de 16.306 aserciones (18,6 %) son de texto; 102 tests en 72 ficheros leen estado vivo; 104 de 398 ficheros de código sin cita viva (77 solo test, 11 solo documentos, 15 solo históricos, 1 ninguna). No se borra ni mueve nada.

**Pruebas.** Guion ejecutado dos veces con el mismo resultado (~20 s); `comprobar_guardian_main.py todo` y los tests de cabeceras y renombrado.

**Riesgos.** Clasificación estática por AST (el 6 % de las funciones queda indeterminado; posibles falsos positivos de estado vivo en `territorios/`); «sin cita» no es «sin uso». Sin efecto en motor, huellas ni workflows.
