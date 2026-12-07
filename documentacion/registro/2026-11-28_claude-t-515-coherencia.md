## 2026-11-28 — T-515 — Una sola regla por asunto entre skills y CLAUDE.md

- Causa: la auditoría C-7 halló contradicciones entre skills, `CLAUDE.md` y plan (quién edita el plan, a quién se avisa, quién fusiona, estados en inglés, residentes, Mac).
- Cambio:
  - Skills: `planificador` (el plan solo lo edita el planificador), `publicar-visor` y `implementador` (avisan al Coordinador), `cierre-sesion` (invocada por el Coordinador devuelve texto, sin PR), `revisar-pr` (fusión como en `operador`), `presupuesto` (modelo según la ficha del rol), `disenar-agente` (estados en español, chats de rol residentes aceptados), `operador` y `diagnosticar-run` (sin el Mac).
  - `CLAUDE.md` pasa de 10,8 KB a 7,8 KB: las secciones «Ejecución 00» y «Visor y dashboard» se mueven sin cambios a `.claude/rules/ejecucion-00-visor.md` (carga por `paths`).
  - `tests/test_skills_coherencia.py`: frases vetadas/únicas y topes de tamaño (`CLAUDE.md` 8 KB, reglas 12 KB; `workflows.md` y `contratos.md` ya los superaban y quedan congeladas en su tamaño actual).
- Pruebas: `tests.test_skills_coherencia`, `tests.test_t403_relevo_skills`, `GovernanceHeaders`, `tests.test_t220_renombrado`, guardián `todo`: en verde.
- Riesgos: ninguno de motor ni de huellas; no amplía autoridad de ningún rol. Pendiente fuera de alcance: bloque Relevo copiado en 5 skills (lo fija `test_t403`) y partir `workflows.md`/`contratos.md`.
