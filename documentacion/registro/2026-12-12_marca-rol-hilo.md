## 2026-12-12 — T-518 — Marca de rol por hilo en `rol_herramientas.py` 1.2.0

**Causa.** Todos los hilos del proyecto comparten un solo entorno, así que `DDD_ROL` no distingue Operador ni Planificador y el hook 1.1.0 bloquea a todos el lanzamiento y la edición del plan.

**Cambio.** Si no hay `--rol`, `agent_type` ni `DDD_ROL`, el hook lee la primera línea de `.claude/rol_hilo/<session_id>` (una marca por hilo; solo `operador` o `planificador`; ignorado por git; `DDD_ROL_FICHERO` para pruebas). Las skills Operador y Planificador la escriben al empezar. `DDD_ROL` manda sobre la marca. Cuatro tests nuevos.

**Autorización.** Decisión del propietario (Jesus) en el hilo «Activar roles y permisos», tarjeta «Marca de rol por hilo» (12-12), tras confirmar que los hilos comparten entorno. Sin ella, el hook 1.1.0 bloquea al Operador.

**Riesgos.** La marca la declara el propio hilo: frena errores, no un engaño. Sigue valiendo lo ya dicho de `curl`, python y heredocs.
