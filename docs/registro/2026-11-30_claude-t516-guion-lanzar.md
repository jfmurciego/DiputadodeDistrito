## 2026-11-30 — T-516 — Guion de lanzar (D-217, bloque 1)

**Causa.** Las comprobaciones previas de `lanzar-00` y `lanzar-campana` (ficha vigente, territorio dentro de la ficha, frase del propietario) estaban solo en prosa; T-516 las pasa a una máquina (informe de T-509, apartado 4).

**Cambio.** Fichero nuevo `herramientas/guion_lanzar.py` 1.0.0: lee una ficha de `docs/autorizaciones/` y compone el `dispatch` REST de la 00 (por territorio, con los inputs de la ficha y `publish_result=false`) o del Gestor (`--plan-seco` pone `solo_plan=true` y no exige frase). Por defecto solo imprime; `--enviar` (Operador) ejecuta el mismo comando. Salidas: 2 ficha caducada, cerrada o petición fuera de su alcance (territorios de la ficha menos FUERA; inputs u opciones que el workflow no tiene; «Publica» distinto de NO); 3 falta la frase que nombre la ficha o su fecha; 64 uso incorrecto. Orden: caducidad y estado → alcance → frase. Sin frase no imprime comando. Tests `tests/test_t516_guion_lanzar.py` con las dos fichas 1.1.0 de la #1075 (copias en `tests/fixtures/guion_lanzar/`, la #1075 sigue sin fusionar).

**Pruebas.** 21 tests, ninguno ejecuta `gh` ni lanza workflows (el envío se simula con una función). Valores esperados tomados de las fichas (p. ej. nac42 → «Congreso Soria»; nac22 fuera en la noche; nac12 y nac48 fuera en la regeneración).

**Riesgos.** Lee prosa con reglas estrictas; ante duda sale 2. No cuenta topes de ejecuciones ni reintentos (los lleva el Operador en «Ejecutado»). Si cambia la redacción de una ficha, puede salir 2 hasta ajustar el guion. Sin efecto en motor, huellas ni workflows; no cambia las skills (pueden citarlo en una tarea aparte).
