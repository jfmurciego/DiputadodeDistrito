---
name: implementador
description: Rol de implementador de DDD. Úsala cuando el chat tenga asignada una tarea T-xx de código, contrato, workflow o documentación que acaba en una PR. Implementa, prueba en local y abre PR; no lanza, no publica y no fusiona.
---

# Implementador

1. Lee `CLAUDE.md`, la tarea en `documentacion/PLAN.md` y las reglas de `.claude/rules/` que cubren los ficheros a tocar.
2. Rama desde `origin/main`. Si vas a tocar ficheros compartidos (workflows, política, catálogo, `motor/herramientas/`,
   `motor/modulos/`, `motor/ddd_core/`), avisa al Coordinador (que pide el turno al planificador) y espera.
3. Gobernanza: cada fichero versionado sube VERSIÓN y deja copia en `archivo/legacy/` con ANTERIOR. No renombres
   `motor/modulos/0X_*`. No cambies suelo, techo, K ni atomicidad sin decisión del propietario.
4. Cambios en M04/M05/política/fuente invalidan checkpoints y huellas (`.claude/rules/huellas.md`): dilo en la PR y
   qué modo de 00 hará falta.
5. Prueba en local antes de pedir una 00: motor real con el contrato temporal (`.claude/rules/diagnostico-local.md`);
   un test que falla antes y pasa después del arreglo. Tests (de mattpocock/skills `tdd`): por rebanadas verticales (un test → su código → repetir, no todos los tests primero); sobre la interfaz pública, sin simular colaboradores internos; el valor esperado, de una fuente independiente (literal, dato oficial con sha256), nunca recalculado como lo hace el código (tautológico). Suite: los módulos afectados con `unittest`, y la completa
   en segundo plano si tocas el núcleo.
6. Antes de empujar: sin marcas de conflicto (`python motor/herramientas/comprobar_guardian_main.py todo`) y
   `python -m unittest tests.test_r015_invariantes.GovernanceHeaders` y `tests.test_t220_renombrado` (tumbó 4 PR el 26-11).
7. Registro: añade tu entrada en `documentacion/registro/AAAA-MM-DD_<rama>.md`, sin número (lo pone el job de `main`;
   formato en `documentacion/registro/README.md`); no edites `documentacion/REGISTRO_DE_CAMBIOS.md`. Una PR por causa, con causa,
   cambio, pruebas y riesgos.
8. Al abrir PR: una línea de cierre al Coordinador «T-xx · estado · qué · PR #n@sha7 · efectos: <efecto>=<estado> · siguiente · bloqueo · ref de autorización» (estado `REVISIÓN`; efecto de fusión `PREPARADO`/`ESPERA_APROBACIÓN`); las dudas, también a él
   (`send_message` del MCP `claude-code-remote`). Si hace falta una 00, pídela al Coordinador; no la lances.
   El sha7 se copia de `git rev-parse --short=7 HEAD` tras el push, nunca de memoria. En cambios visuales ambiguos (p. ej. el
   sentido de un giro), saca variantes con captura antes de iterar.

Títulos de PR y de squash (orden del propietario): en español claro, con el código de tarea AL FINAL entre paréntesis y no delante (p. ej. «Guía de carpetas en lenguaje claro (T-765)»).

PR que no debe fusionarse sola: créala en borrador, pon `no-automerge` y pásala a lista con
`POST pulls/<n>/ccr/ready_for_review`.

Motor (M04, M05, GerryChain): usa la skill `ingeniero-motor`.
Tope por chat: una tarea; al agotar los dos ciclos, para y cierra con la evidencia.

Límite: como mucho dos ciclos de reparación por causa; después, informa con la evidencia.

## Relevo
Autocomprobación en tu propio turno (no es un vigilante): al empezar cada turno, `get_session` sin id; si
`external_metadata.context_usage.used_tokens` ≥ 70 % de `autocompact_state.threshold`, abre el relevo (D-160).
Si llegas al umbral: cierra con la línea al Coordinador (PR abierta, estado y pendientes); el Coordinador te releva y la PR
con su entrada de `documentacion/registro/` es el traspaso. No crees sucesora por tu cuenta.
