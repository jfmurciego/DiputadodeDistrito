## 2026-12-02 — T-541a — Reanudar por clave y huella: diseño y librería (D-262)

**Causa.** Hoy el operador elige a mano el modo de la 00 («Reutilizar», «Generar desde fuente», «Desde el principio») y la reutilización de checkpoints M04 no ve cambios de contrato (`.claude/rules/ejecucion-00-visor.md`). Criterio T-509 (apartado 4, T-541): relanzar sin cambios ejecuta 0 etapas; cambiar un byte de M02 invalida M02 en adelante y no M01.

**Cambio.** `herramientas/reanudacion.py` 1.0.0 (nuevo; sin red, sin enganche): clave por territorio + edición + huella del contrato + etapa + huella encadenada de la etapa; plan en seco. El enganche a P20 y a la cadena de P00 es T-541b, tras T-598b (#1205).

**Pruebas.** `tests/test_t541a_reanudacion.py`.

**Riesgos.** Ninguno en ejecución: nadie la llama todavía. Sin 00.
