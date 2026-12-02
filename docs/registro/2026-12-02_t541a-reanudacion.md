## 2026-12-02 — T-541a — Reanudar por clave y huella: diseño y librería (D-262)

**Causa.** Hoy el operador elige a mano el modo de la 00 («Reutilizar», «Generar desde fuente», «Desde el principio») y la reutilización de checkpoints M04 no ve cambios de contrato (`.claude/rules/ejecucion-00-visor.md`). Criterio T-509 (apartado 4, T-541): relanzar sin cambios ejecuta 0 etapas; cambiar un byte de M02 invalida M02 en adelante y no M01.

**Cambio.** `herramientas/reanudacion.py` 1.0.0 (nuevo; sin red, sin enganche): clave por territorio + edición + huella del contrato + etapa + huella encadenada de la etapa (código con su cierre de `ddd_core` y lo cargado de forma dinámica —`m04_*`, `m04_engine.json`, `m05_gerrychain_*`—, parámetros de ejecución por etapa con esquema cerrado —nombres conocidos con su valor por defecto de P20; lo desconocido falla y lo que no tiene defecto es obligatorio—, y en M01 el `package_sha256` del paquete P11, obligatorio y nunca el del contrato, y el sha256 de `requirements.lock`); plan en seco. Para T-541b, saltar exige identidad verificada y run en success, no solo que la clave exista (revisión de #1209). El enganche a P20 y a la cadena de P00 es T-541b, tras T-598b (#1205).

**Pruebas.** `tests/test_t541a_reanudacion.py` (23; omitido = defecto declarado, defecto ≠ declarado distinto, sin `--fuentes` falla; sin cambios 0 etapas; un byte de M02, GerryChain, algoritmo, semilla, fuente con la misma ruta y `requirements.lock` invalidan lo que deben; identidad igual a la de `producto_r2` de #1205, probada en local; plan en seco de nac43).

**Riesgos.** Ninguno en ejecución: nadie la llama todavía. Sin 00.
